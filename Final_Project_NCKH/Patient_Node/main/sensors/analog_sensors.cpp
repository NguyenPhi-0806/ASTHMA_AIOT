#include "analog_sensors.h"

#include <Preferences.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

// ---- Hang so phan cung (khop so do) -------------------------------------------
static const float VBAT_DIV = 2.0f;   // 100k / 100k
static const float DUST_DIV = 1.5f;   // 10k tren, 20k duoi

// ---- Pin ----------------------------------------------------------------------
static const uint32_t BAT_PERIOD_MS = 5000;
static const float BAT_MIN_V = 2.8f;   // duoi muc nay: khong phai dang chay pin
static const float BAT_MAX_V = 4.35f;  // tren muc nay: dang nhan ~5 V

// ---- Bui (datasheet GP2Y1014AU0F) ---------------------------------------------
// Do nhay 0,5 V moi 0,1 mg/m3 = 0,005 V moi ug/m3 (o nguon 5 V). Ban noi thang pin
// (3,0-4,2 V) cho so thap hon that -> so PM2.5 la UOC TINH, du de bao xu huong.
static const float DUST_V_PER_UG = 0.005f;
static const int DUST_PULSES = 50;                 // 50 xung x 10 ms = 0,5 s moi lan do
static const uint32_t DUST_PERIOD_MS = 10000;      // do 10 s/lan
static const uint32_t DUST_WARMUP_MS = 60000;      // bo 1 phut dau (tu 220 uF, cam bien on dinh)
static const float DUST_LED_MIN_DELTA_V = 0.03f;   // Vo sang - Vo tat
static const float DUST_SAT_V = 3.4f;              // Vo ~3,5-3,7 V la tran
// 01/12/2026: day long lam Vo cham tran -> so 604 / 643 ug/m3 va bao dong sai, xen ke luc
// mat tin hieu. Nay chi dung so do sau 6 lan do tot LIEN TIEP (1 phut), bo so ngoai dai do.
static const int DUST_OK_STREAK = 6;
static const float DUST_PM_MAX = 500.0f;           // dai tuyen tinh cua GP2Y ~0,5 mg/m3
// Muc "khong khi sach" bam theo Vo thap nhat da gap, va troi len rat cham (bu nhiet do,
// ap nguon pin thay doi) de khong ket mai o 1 gia tri qua thap.
static const float DUST_BASE_DRIFT_V_PER_H = 0.02f;

static portMUX_TYPE s_mux = portMUX_INITIALIZER_UNLOCKED;

static float s_bat_k = 1.0f;     // he so hieu chinh (NVS ana/batk)
static float s_bat_raw = 0.0f;   // V chua hieu chinh (de batcal)
static float s_bat_v = 0.0f;     // V da hieu chinh + loc
static bool s_bat_have = false;

static dust_info_t s_dust = {};
static float s_cal_base = -1.0f;  // muc sach do nguoi dung hieu chinh (pmcal), <0 = khong co
static float s_base = -1.0f;      // muc sach dang dung, <0 = chua co
static float s_pm_hist[3];
static int s_pm_n = 0;
static int s_dust_ok_n = 0;       // so lan do tot lien tiep

static float read_mv_avg(int pin, int n) {
  uint32_t sum = 0;
  for (int i = 0; i < n; i++) {
    sum += analogReadMilliVolts(pin);
    delayMicroseconds(100);
  }
  return (float)sum / (float)n;
}

// ---------------------------------------------------------------------------------
static void bat_sample(void) {
  float raw = read_mv_avg(ANALOG_PIN_VBAT, 32) / 1000.0f * VBAT_DIV;
  portENTER_CRITICAL(&s_mux);
  float v = raw * s_bat_k;
  s_bat_raw = raw;
  // Doi trang thai (bat/tat cong tac) -> nhay thang, con lai loc trung binh truot.
  if (!s_bat_have || fabsf(v - s_bat_v) > 0.3f) s_bat_v = v;
  else s_bat_v += 0.2f * (v - s_bat_v);
  s_bat_have = true;
  portEXIT_CRITICAL(&s_mux);
}

static int bat_curve_pct(float v) {
  // Duong xa Li-ion 18650 gan dung (tai ~100 mA)
  static const float pts[][2] = {{4.20f, 100}, {4.10f, 90}, {4.00f, 80}, {3.90f, 68},
                                 {3.80f, 55},  {3.70f, 40}, {3.60f, 22}, {3.50f, 10},
                                 {3.40f, 4},   {3.30f, 0}};
  if (v >= pts[0][0]) return 100;
  for (int i = 1; i < 10; i++) {
    if (v >= pts[i][0]) {
      float t = (v - pts[i][0]) / (pts[i - 1][0] - pts[i][0]);
      return (int)(pts[i][1] + t * (pts[i - 1][1] - pts[i][1]) + 0.5f);
    }
  }
  return 0;
}

bat_state_t bat_state(void) {
  portENTER_CRITICAL(&s_mux);
  bool have = s_bat_have;
  float v = s_bat_v;
  portEXIT_CRITICAL(&s_mux);
  if (!have) return BAT_UNKNOWN;
  if (v < BAT_MIN_V) return BAT_NONE;
  if (v > BAT_MAX_V) return BAT_EXTERNAL;
  return BAT_OK;
}

float bat_voltage(void) {
  portENTER_CRITICAL(&s_mux);
  float v = s_bat_v;
  portEXIT_CRITICAL(&s_mux);
  return v;
}

int bat_percent(void) {
  if (bat_state() != BAT_OK) return -1;
  return bat_curve_pct(bat_voltage());
}

const char *bat_state_name(bat_state_t s) {
  switch (s) {
    case BAT_NONE: return "khong chay pin (cong tac TAT / USB)";
    case BAT_OK: return "dang chay pin";
    case BAT_EXTERNAL: return "nguon ngoai ~5V";
    default: return "chua do";
  }
}

bool bat_calibrate(float actual_v) {
  portENTER_CRITICAL(&s_mux);
  float raw = s_bat_raw;
  portEXIT_CRITICAL(&s_mux);
  if (!(actual_v >= 2.5f && actual_v <= 4.5f) || !(raw >= 2.5f && raw <= 4.5f)) return false;
  float k = actual_v / raw;
  if (k < 0.8f || k > 1.25f) return false;  // lech qua 20%: sai day / sai dien tro, khong bu
  Preferences p;
  if (!p.begin("ana", false)) return false;
  p.putFloat("batk", k);
  p.end();
  portENTER_CRITICAL(&s_mux);
  s_bat_k = k;
  s_bat_v = raw * k;
  portEXIT_CRITICAL(&s_mux);
  return true;
}

// ---------------------------------------------------------------------------------
// 1 lan do = DUST_PULSES xung theo dung datasheet: chu ky 10 ms, LED sang 0,32 ms,
// lay mau 0,28 ms sau khi bat. Task uu tien cao nhat tren core 1 nen loop/audio
// khong chen vao giua xung; giua cac xung thi nhuong CPU (vTaskDelay).
static void dust_measure(float *on_v, float *off_v) {
  uint32_t s_on = 0, s_off = 0;
  for (int i = 0; i < DUST_PULSES; i++) {
    s_off += analogReadMilliVolts(ANALOG_PIN_DUST_VO);
    uint32_t t0 = micros();
    digitalWrite(ANALOG_PIN_DUST_LED, HIGH);
    while (micros() - t0 < 280) {
    }
    uint32_t mv = analogReadMilliVolts(ANALOG_PIN_DUST_VO);
    while (micros() - t0 < 320) {
    }
    digitalWrite(ANALOG_PIN_DUST_LED, LOW);
    s_on += mv;
    vTaskDelay(pdMS_TO_TICKS(10));
  }
  *on_v = (float)s_on / DUST_PULSES / 1000.0f * DUST_DIV;
  *off_v = (float)s_off / DUST_PULSES / 1000.0f * DUST_DIV;
}

static float median3(const float *a, int n) {
  if (n <= 1) return n ? a[0] : 0.0f;
  if (n == 2) return 0.5f * (a[0] + a[1]);
  float x = a[0], y = a[1], z = a[2];
  if (x > y) { float t = x; x = y; y = t; }
  if (y > z) { y = z; }
  return x > y ? x : y;
}

static void dust_cycle(uint32_t now) {
  float on = 0.0f, off = 0.0f;
  dust_measure(&on, &off);
  bool led_ok = (on - off) > DUST_LED_MIN_DELTA_V;
  bool sat = on >= DUST_SAT_V;
  bool warm = now >= DUST_WARMUP_MS;

  if (warm && led_ok && !sat) {
    if (s_base < 0.0f) {
      // Chua hieu chinh: coi khong khi luc khoi dong la sach (dung lenh pmcal de chinh).
      s_base = s_cal_base > 0.0f ? s_cal_base : on;
    } else {
      s_base += DUST_BASE_DRIFT_V_PER_H * (float)DUST_PERIOD_MS / 3600000.0f;
      if (s_cal_base > 0.0f && s_base > s_cal_base) s_base = s_cal_base;
    }
    if (on < s_base) s_base = on;
  }

  float pm = 0.0f;
  if (s_base >= 0.0f) {
    pm = (on - s_base) / DUST_V_PER_UG;
    if (pm < 0.0f) pm = 0.0f;
    if (pm > 999.0f) pm = 999.0f;
  }
  const bool good = warm && led_ok && !sat && s_base >= 0.0f && pm <= DUST_PM_MAX;
  if (good) {
    if (s_dust_ok_n < DUST_OK_STREAK) s_dust_ok_n++;
    if (s_pm_n < 3) s_pm_hist[s_pm_n++] = pm;
    else {
      s_pm_hist[0] = s_pm_hist[1];
      s_pm_hist[1] = s_pm_hist[2];
      s_pm_hist[2] = pm;
    }
  } else {
    s_dust_ok_n = 0;  // 1 lan hong -> phai tot lai du 1 phut moi tin
    s_pm_n = 0;
  }

  dust_info_t d;
  d.valid = warm && s_base >= 0.0f;
  d.pm25 = median3(s_pm_hist, s_pm_n);
  d.vo = on;
  d.vo_dark = off;
  d.baseline = s_base;
  d.led_ok = led_ok;
  d.saturated = sat;
  d.usable = s_dust_ok_n >= DUST_OK_STREAK;
  portENTER_CRITICAL(&s_mux);
  s_dust = d;
  portEXIT_CRITICAL(&s_mux);
}

dust_info_t dust_info(void) {
  portENTER_CRITICAL(&s_mux);
  dust_info_t d = s_dust;
  portEXIT_CRITICAL(&s_mux);
  return d;
}

bool dust_calibrate_clean(void) {
  dust_info_t d = dust_info();
  if (!d.led_ok || d.saturated || d.vo <= 0.05f) return false;
  Preferences p;
  if (!p.begin("ana", false)) return false;
  p.putFloat("dbase", d.vo);
  p.end();
  // Task do (cung core 1, uu tien cao hon) khong chen vao giua 3 phep gan nay.
  portENTER_CRITICAL(&s_mux);
  s_cal_base = d.vo;
  s_base = d.vo;
  s_pm_n = 0;
  portEXIT_CRITICAL(&s_mux);
  return true;
}

// ---------------------------------------------------------------------------------
static void analog_task(void *arg) {
  (void)arg;
  uint32_t last_bat = 0, last_dust = 0;
  for (;;) {
    uint32_t now = millis();
    if (!last_bat || now - last_bat >= BAT_PERIOD_MS) {
      bat_sample();
      last_bat = now | 1u;
    }
    if (!last_dust || now - last_dust >= DUST_PERIOD_MS) {
      dust_cycle(now);
      last_dust = now | 1u;
    }
    vTaskDelay(pdMS_TO_TICKS(200));
  }
}

bool analog_sensors_init(void) {
  pinMode(ANALOG_PIN_DUST_LED, OUTPUT);
  digitalWrite(ANALOG_PIN_DUST_LED, LOW);  // LED GP2Y tat
  analogReadResolution(12);
  analogSetPinAttenuation(ANALOG_PIN_VBAT, ADC_11db);
  analogSetPinAttenuation(ANALOG_PIN_DUST_VO, ADC_11db);

  Preferences p;
  if (p.begin("ana", true)) {
    float k = p.getFloat("batk", 1.0f);
    float b = p.getFloat("dbase", -1.0f);
    p.end();
    if (k >= 0.8f && k <= 1.25f) s_bat_k = k;
    if (b > 0.05f && b < DUST_SAT_V) s_cal_base = b;
  }
  // Core 1, uu tien 3 (> audio 2 > loop 1): xung LED khong bi chen.
  if (xTaskCreatePinnedToCore(analog_task, "analog", 3072, NULL, 3, NULL, 1) != pdPASS) {
    Serial.println("[ANALOG] FAIL: create task");
    return false;
  }
  Serial.printf("[ANALOG] Pin GPIO%d (k=%.3f) + bui GP2Y GPIO%d/GPIO%d (muc sach %s)\n",
                ANALOG_PIN_VBAT, (double)s_bat_k, ANALOG_PIN_DUST_VO, ANALOG_PIN_DUST_LED,
                s_cal_base > 0.0f ? "da hieu chinh" : "tu hoc");
  return true;
}
