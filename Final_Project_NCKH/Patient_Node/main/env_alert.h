#ifndef ENV_ALERT_H
#define ENV_ALERT_H
// Logic THUAN C (khong Arduino): danh gia moi truong trong phong cho nguoi bi hen
// (BME280: nhiet do / do am / ap suat + bui PM2.5 GP2Y1014) va quyet dinh khi nao:
//   - gui CANH BAO (ENV_ALERT) ngay khi moi truong bat loi / thoi tiet xau di,
//   - gui BAO CAO DINH KY (ENV_REPORT) khi moi thu binh thuong,
//   - bao PIN YEU (BATTERY_LOW) 1 lan moi dot xa.
// Test host: tests/test_env_alert.py (bien dich Patient_Node/tests/host/env_alert_host.cpp).
//
// Nguong la muc THAM KHAO trong nha cho nguoi hen, khong phai chan doan:
//   PM2.5  >= 35,5 ug/m3 chu y, >= 55,5 nguy co cao (moc US AQI cho nhom nhay cam)
//   Do am  > 70 % chu y (nam moc, mat bui), > 85 % cao; < 30 % chu y (khong khi kho)
//   Nhiet  > 32 C chu y, > 37 C cao; < 18 C chu y, < 12 C cao (khi lanh gay co that)
//   Nhiet do doi >= 5 C trong 1 gio: chu y (thay doi dot ngot)
//   Ap suat giam >= 3 hPa trong 3 gio: chu y, >= 5 hPa: cao (thoi tiet chuyen xau, giong)
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define ENV_R_PM25 (1u << 0)
#define ENV_R_HUMID_HIGH (1u << 1)
#define ENV_R_HUMID_LOW (1u << 2)
#define ENV_R_TEMP_HIGH (1u << 3)
#define ENV_R_TEMP_LOW (1u << 4)
#define ENV_R_TEMP_SWING (1u << 5)
#define ENV_R_PRESS_DROP (1u << 6)
#define ENV_R_COUNT 7

#define ENV_LV_OK 0
#define ENV_LV_WATCH 1
#define ENV_LV_HIGH 2

#define ENV_PM_WATCH 35.5f
#define ENV_PM_HIGH 55.5f
#define ENV_RH_HIGH_WATCH 70.0f
#define ENV_RH_HIGH_HIGH 85.0f
#define ENV_RH_LOW_WATCH 30.0f
#define ENV_T_HIGH_WATCH 32.0f
#define ENV_T_HIGH_HIGH 37.0f
#define ENV_T_LOW_WATCH 18.0f
#define ENV_T_LOW_HIGH 12.0f
#define ENV_T_SWING 5.0f
#define ENV_DP_WATCH (-3.0f)
#define ENV_DP_HIGH (-5.0f)
// Tre (hysteresis): da vuot nguong thi phai tro lai qua nguong 1 khoang moi coi la het,
// de so dao dong quanh nguong khong bat/tat canh bao lien tuc.
#define ENV_PM_HYST 5.0f
#define ENV_RH_HYST 3.0f
#define ENV_T_HYST 1.0f
#define ENV_DP_HYST 0.5f

#define ENV_STEP_MS 60000u                 // goi env_monitor_step moi 60 s
#define ENV_HIST_EVERY_MS 600000u          // luu lich su 10 phut/lan
#define ENV_P_HIST 19                      // 18 khoang x 10 phut = 3 gio
#define ENV_T_HIST 7                       // 6 khoang x 10 phut = 1 gio
#define ENV_P_MIN_SAMPLES 7                // can >= 1 gio lich su ap suat
#define ENV_T_MIN_SAMPLES 4                // can >= 30 phut lich su nhiet do
#define ENV_CONFIRM_STEPS 3                // xau lien tiep 3 phut moi bao (bo so nhieu)
#define ENV_CLEAR_STEPS 10                 // tot lien tiep 10 phut moi ket thuc dot canh bao
#define ENV_REALERT_MS (3UL * 3600000UL)   // van xau sau 3 gio: nhac lai 1 lan
#define ENV_REPORT_DEFAULT_MIN 120
#define ENV_REPORT_MIN_MIN 5
#define ENV_REPORT_MAX_MIN 1440
#define ENV_BAT_LOW_PCT 15
#define ENV_BAT_RESET_PCT 25
#define ENV_BAT_CONFIRM_STEPS 3

typedef struct {
  bool bme_ok;
  float t_c, rh, p_hpa;
  bool pm_ok;
  float pm25;
} env_sample_t;

typedef struct {
  uint8_t level;     // ENV_LV_*
  uint16_t reasons;  // ENV_R_*
  bool has_dp3h;
  float dp3h;        // hPa: ap hien tai - ap cu nhat (toi da 3 gio truoc). Am = giam.
  bool has_dt1h;
  float dt1h;        // C: chenh nhiet lon nhat trong 1 gio
} env_eval_t;

typedef enum { ENV_ACT_NONE = 0, ENV_ACT_ALERT, ENV_ACT_REPORT } env_action_t;

typedef struct {
  uint32_t report_every_ms;
  float p_hist[ENV_P_HIST];
  uint8_t p_n, p_head;
  float t_hist[ENV_T_HIST];
  uint8_t t_n, t_head;
  bool hist_started;
  uint32_t hist_last_ms;
  uint16_t raw_reasons;  // ket qua lan danh gia truoc (cho hysteresis)
  uint8_t raw_level;
  uint8_t bad_steps, good_steps;
  bool active;           // dang trong 1 dot canh bao
  uint8_t sent_level;
  uint16_t sent_reasons;
  uint32_t last_alert_ms;
  bool report_started;
  uint32_t last_report_ms;
  bool force_report;
} env_monitor_t;

typedef struct {
  bool sent;
  uint8_t low_steps;
} env_batlow_t;

static inline uint32_t env_clamp_report_min(long minutes) {
  if (minutes < ENV_REPORT_MIN_MIN) return ENV_REPORT_MIN_MIN;
  if (minutes > ENV_REPORT_MAX_MIN) return ENV_REPORT_MAX_MIN;
  return (uint32_t)minutes;
}

static inline void env_monitor_set_report_min(env_monitor_t *m, long minutes) {
  m->report_every_ms = env_clamp_report_min(minutes) * 60000UL;
}

static inline void env_monitor_init(env_monitor_t *m, long report_min) {
  memset(m, 0, sizeof(*m));
  env_monitor_set_report_min(m, report_min);
}

// Gui bao cao o lan step ke tiep (lenh "envreport").
static inline void env_monitor_request_report(env_monitor_t *m) { m->force_report = true; }

static inline void env_ring_push(float *a, uint8_t cap, uint8_t *n, uint8_t *head, float v) {
  a[*head] = v;
  *head = (uint8_t)((*head + 1) % cap);
  if (*n < cap) (*n)++;
}

// Phan tu cu nhat trong vong (n > 0).
static inline float env_ring_oldest(const float *a, uint8_t cap, uint8_t n, uint8_t head) {
  return a[(head + cap - n) % cap];
}

// Luu ap suat + nhiet do vao lich su 10 phut/lan (lan dau luu ngay).
static inline void env_record_history(env_monitor_t *m, const env_sample_t *s, uint32_t now_ms) {
  if (!s->bme_ok) return;
  if (m->hist_started && now_ms - m->hist_last_ms < ENV_HIST_EVERY_MS) return;
  m->hist_started = true;
  m->hist_last_ms = now_ms;
  env_ring_push(m->p_hist, ENV_P_HIST, &m->p_n, &m->p_head, s->p_hpa);
  env_ring_push(m->t_hist, ENV_T_HIST, &m->t_n, &m->t_head, s->t_c);
}

static inline bool env_above(float v, float thr, bool was, float hyst) {
  return was ? v > thr - hyst : v > thr;
}
static inline bool env_below(float v, float thr, bool was, float hyst) {
  return was ? v < thr + hyst : v < thr;
}

// Danh gia 1 so do (dung lich su da luu). Cap nhat raw_reasons/raw_level cho hysteresis.
static inline void env_evaluate(env_monitor_t *m, const env_sample_t *s, env_eval_t *out) {
  memset(out, 0, sizeof(*out));
  const uint16_t was = m->raw_reasons;
  const bool was_high = m->raw_level == ENV_LV_HIGH;
  uint16_t r = 0;
  uint8_t lv = ENV_LV_OK;
#define ENV_RAISE(bit, lvl) \
  do {                      \
    r |= (bit);             \
    if ((lvl) > lv) lv = (lvl); \
  } while (0)

  if (s->pm_ok && env_above(s->pm25, ENV_PM_WATCH, (was & ENV_R_PM25) != 0, ENV_PM_HYST)) {
    bool hi = env_above(s->pm25, ENV_PM_HIGH, was_high && (was & ENV_R_PM25), ENV_PM_HYST);
    ENV_RAISE(ENV_R_PM25, hi ? ENV_LV_HIGH : ENV_LV_WATCH);
  }
  if (s->bme_ok) {
    if (env_above(s->rh, ENV_RH_HIGH_WATCH, (was & ENV_R_HUMID_HIGH) != 0, ENV_RH_HYST)) {
      bool hi = env_above(s->rh, ENV_RH_HIGH_HIGH, was_high && (was & ENV_R_HUMID_HIGH), ENV_RH_HYST);
      ENV_RAISE(ENV_R_HUMID_HIGH, hi ? ENV_LV_HIGH : ENV_LV_WATCH);
    }
    if (env_below(s->rh, ENV_RH_LOW_WATCH, (was & ENV_R_HUMID_LOW) != 0, ENV_RH_HYST))
      ENV_RAISE(ENV_R_HUMID_LOW, ENV_LV_WATCH);
    if (env_above(s->t_c, ENV_T_HIGH_WATCH, (was & ENV_R_TEMP_HIGH) != 0, ENV_T_HYST)) {
      bool hi = env_above(s->t_c, ENV_T_HIGH_HIGH, was_high && (was & ENV_R_TEMP_HIGH), ENV_T_HYST);
      ENV_RAISE(ENV_R_TEMP_HIGH, hi ? ENV_LV_HIGH : ENV_LV_WATCH);
    }
    if (env_below(s->t_c, ENV_T_LOW_WATCH, (was & ENV_R_TEMP_LOW) != 0, ENV_T_HYST)) {
      bool hi = env_below(s->t_c, ENV_T_LOW_HIGH, was_high && (was & ENV_R_TEMP_LOW), ENV_T_HYST);
      ENV_RAISE(ENV_R_TEMP_LOW, hi ? ENV_LV_HIGH : ENV_LV_WATCH);
    }
    if (m->p_n >= ENV_P_MIN_SAMPLES) {
      out->has_dp3h = true;
      out->dp3h = s->p_hpa - env_ring_oldest(m->p_hist, ENV_P_HIST, m->p_n, m->p_head);
      if (env_below(out->dp3h, ENV_DP_WATCH, (was & ENV_R_PRESS_DROP) != 0, ENV_DP_HYST)) {
        bool hi = env_below(out->dp3h, ENV_DP_HIGH, was_high && (was & ENV_R_PRESS_DROP), ENV_DP_HYST);
        ENV_RAISE(ENV_R_PRESS_DROP, hi ? ENV_LV_HIGH : ENV_LV_WATCH);
      }
    }
    if (m->t_n >= ENV_T_MIN_SAMPLES) {
      float lo = s->t_c, hi = s->t_c;
      for (uint8_t i = 0; i < m->t_n; i++) {
        float v = m->t_hist[i];
        if (v < lo) lo = v;
        if (v > hi) hi = v;
      }
      out->has_dt1h = true;
      out->dt1h = hi - lo;
      if (env_above(out->dt1h, ENV_T_SWING, (was & ENV_R_TEMP_SWING) != 0, ENV_T_HYST))
        ENV_RAISE(ENV_R_TEMP_SWING, ENV_LV_WATCH);
    }
  }
#undef ENV_RAISE
  out->reasons = r;
  out->level = lv;
  m->raw_reasons = r;
  m->raw_level = lv;
}

// Goi moi ENV_STEP_MS voi so do moi nhat. Tra ve hanh dong can lam (toi da 1 moi lan).
static inline env_action_t env_monitor_step(env_monitor_t *m, const env_sample_t *s,
                                            uint32_t now_ms, env_eval_t *out) {
  if (!m->report_started) {
    m->report_started = true;
    m->last_report_ms = now_ms;  // bao cao dau tien sau 1 chu ky (khong gui moi lan khoi dong)
  }
  env_record_history(m, s, now_ms);
  env_evaluate(m, s, out);

  if (out->level > ENV_LV_OK) {
    m->good_steps = 0;
    if (m->bad_steps < 255) m->bad_steps++;
  } else {
    m->bad_steps = 0;
    if (m->good_steps < 255) m->good_steps++;
  }
  if (m->active && m->good_steps >= ENV_CLEAR_STEPS) {
    m->active = false;
    m->sent_level = ENV_LV_OK;
    m->sent_reasons = 0;
  }

  if (out->level > ENV_LV_OK && m->bad_steps >= ENV_CONFIRM_STEPS) {
    bool escalate = out->level > m->sent_level;
    bool new_reason = (out->reasons & (uint16_t)~m->sent_reasons) != 0;
    bool remind = m->active && now_ms - m->last_alert_ms >= ENV_REALERT_MS;
    if (!m->active || escalate || new_reason || remind) {
      if (remind && !escalate && !new_reason) {
        m->sent_level = out->level;
        m->sent_reasons = out->reasons;
      } else {
        if (out->level > m->sent_level) m->sent_level = out->level;
        m->sent_reasons |= out->reasons;
      }
      m->active = true;
      m->last_alert_ms = now_ms;
      return ENV_ACT_ALERT;
    }
  }

  if ((s->bme_ok || s->pm_ok) &&
      (m->force_report || now_ms - m->last_report_ms >= m->report_every_ms)) {
    m->force_report = false;
    m->last_report_ms = now_ms;
    return ENV_ACT_REPORT;
  }
  return ENV_ACT_NONE;
}

// Pin yeu: bao 1 lan khi <= 15 % lien tiep 3 lan step; dat lai khi >= 25 % hoac het chay pin.
static inline bool env_batlow_step(env_batlow_t *b, bool on_battery, int pct) {
  if (!on_battery || pct < 0 || pct >= ENV_BAT_RESET_PCT) {
    b->sent = false;
    b->low_steps = 0;
    return false;
  }
  if (pct > ENV_BAT_LOW_PCT) {
    b->low_steps = 0;
    return false;
  }
  if (b->low_steps < 255) b->low_steps++;
  if (!b->sent && b->low_steps >= ENV_BAT_CONFIRM_STEPS) {
    b->sent = true;
    return true;
  }
  return false;
}

static inline const char *env_reason_name(int bit_index) {
  static const char *const names[ENV_R_COUNT] = {"PM25_HIGH",  "HUMID_HIGH", "HUMID_LOW",
                                                  "TEMP_HIGH",  "TEMP_LOW",   "TEMP_SWING",
                                                  "PRESSURE_DROP"};
  return (bit_index >= 0 && bit_index < ENV_R_COUNT) ? names[bit_index] : "";
}

// "PM25_HIGH,HUMID_HIGH" (rong neu khong co). Tra ve do dai, 0 neu khong vua bo dem.
static inline size_t env_reasons_str(uint16_t mask, char *out, size_t cap) {
  if (!out || cap == 0) return 0;
  out[0] = '\0';
  size_t n = 0;
  for (int i = 0; i < ENV_R_COUNT; i++) {
    if (!(mask & (1u << i))) continue;
    const char *nm = env_reason_name(i);
    size_t l = strlen(nm) + (n ? 1 : 0);
    if (n + l + 1 > cap) {
      out[0] = '\0';
      return 0;
    }
    if (n) out[n++] = ',';
    memcpy(out + n, nm, strlen(nm));
    n += strlen(nm);
    out[n] = '\0';
  }
  return n;
}

static inline const char *env_level_severity(uint8_t level) {
  return level >= ENV_LV_HIGH ? "high" : (level == ENV_LV_WATCH ? "watch" : "info");
}

#endif  // ENV_ALERT_H
