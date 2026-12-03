#include "analog_sensors.h"
#include "dust_base.h"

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
// Doi Vo -> PM2.5, muc sach, loc so do hong: xem dust_base.h (logic thuan, co test).
static const int DUST_PULSES = 50;                 // 50 xung x 10 ms = 0,5 s moi lan do
static const uint32_t DUST_PERIOD_MS = 10000;      // do 10 s/lan
static const uint32_t DUST_WARMUP_MS = 60000;      // bo 1 phut dau (tu 220 uF, cam bien on dinh)

static portMUX_TYPE s_mux = portMUX_INITIALIZER_UNLOCKED;

static float s_bat_k = 1.0f;     // he so hieu chinh (NVS ana/batk)
static float s_bat_raw = 0.0f;   // V chua hieu chinh (de batcal)
static float s_bat_v = 0.0f;     // V da hieu chinh + loc
static bool s_bat_have = false;

static dust_info_t s_dust = {};
static dust_base_t s_db;          // muc sach + bo loc (chi task analog va pmcal dung)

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

static void dust_cycle(uint32_t now) {
  float on = 0.0f, off = 0.0f;
  dust_measure(&on, &off);
  const bool warm = now >= DUST_WARMUP_MS;
  const float rail = bat_voltage();  // nguon doi -> dust_base hoc lai muc sach
  float pm = 0.0f;
  portENTER_CRITICAL(&s_mux);
  const bool had_base = s_db.base >= 0.0f;
  const bool usable = db_step(&s_db, on, off, rail, warm, (float)DUST_PERIOD_MS / 3600000.0f, &pm);
  const bool relearn = had_base && s_db.base < 0.0f;
  s_dust.valid = warm && s_db.base >= 0.0f;
  s_dust.pm25 = pm;
  s_dust.vo = on;
  s_dust.vo_dark = off;
  s_dust.baseline = s_db.base;
  s_dust.led_ok = s_db.led_ok;
  s_dust.saturated = s_db.sat;
  s_dust.usable = usable;
  portEXIT_CRITICAL(&s_mux);
  if (relearn)
    Serial.printf("[DUST] Nguon doi (%.2fV) -> hoc lai muc khong khi sach\n", (double)rail);
}

dust_info_t dust_info(void) {
  portENTER_CRITICAL(&s_mux);
  dust_info_t d = s_dust;
  portEXIT_CRITICAL(&s_mux);
  return d;
}

bool dust_calibrate_clean(void) {
  dust_info_t d = dust_info();
  if (!d.usable || d.vo <= 0.05f) return false;
  const float rail = db_rail_class(bat_voltage());
  Preferences p;
  if (!p.begin("ana", false)) return false;
  p.putFloat("dbase", d.vo);
  p.putFloat("drail", rail);
  p.end();
  portENTER_CRITICAL(&s_mux);
  db_init(&s_db, d.vo, rail);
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

  float cal_base = -1.0f, cal_rail = -1.0f;
  Preferences p;
  if (p.begin("ana", true)) {
    float k = p.getFloat("batk", 1.0f);
    float b = p.getFloat("dbase", -1.0f);
    float r = p.getFloat("drail", -1.0f);
    p.end();
    if (k >= 0.8f && k <= 1.25f) s_bat_k = k;
    if (b > 0.05f && b < DB_SAT_V) {
      cal_base = b;
      cal_rail = r;
    }
  }
  db_init(&s_db, cal_base, cal_rail);
  // Core 1, uu tien 3 (> audio 2 > loop 1): xung LED khong bi chen.
  if (xTaskCreatePinnedToCore(analog_task, "analog", 3072, NULL, 3, NULL, 1) != pdPASS) {
    Serial.println("[ANALOG] FAIL: create task");
    return false;
  }
  Serial.printf("[ANALOG] Pin GPIO%d (k=%.3f) + bui GP2Y GPIO%d/GPIO%d (muc sach %s)\n",
                ANALOG_PIN_VBAT, (double)s_bat_k, ANALOG_PIN_DUST_VO, ANALOG_PIN_DUST_LED,
                cal_base > 0.0f ? "da hieu chinh" : "tu hoc");
  return true;
}
