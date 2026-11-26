#ifndef MAX30102_SPO2_H
#define MAX30102_SPO2_H

// Non-blocking PPG Ratio-of-Ratios SpO2 estimator (pure C++, host-testable).
// Uses Maxim MAXREFDES117 empirical quadratic calibration:
//   SpO2 = -45.060 * R^2 + 30.354 * R + 94.845
// where R = (AC_red_rms / DC_red) / (AC_ir_rms / DC_ir).
// Motion-artifact rejection: requires finger threshold, physiological perfusion
// index (PI), and positive Red/IR AC Pearson correlation (r >= 0.70).

#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#ifndef SPO2_WIN_SAMPLES
#define SPO2_WIN_SAMPLES 50  // ~2.0s @ 25Hz effective FIFO rate
#endif

#ifndef SPO2_FINGER_MIN
#define SPO2_FINGER_MIN 50000u
#endif

#define SPO2_ABSENT_X100 0xFFFFu

typedef struct {
  uint32_t red_buf[SPO2_WIN_SAMPLES];
  uint32_t ir_buf[SPO2_WIN_SAMPLES];
  int head;
  int count;
  int since_eval;
  float spo2_ema;
  float last_r;
  float last_corr;
  bool valid;
} spo2_estimator_t;

static inline void spo2_estimator_init(spo2_estimator_t *s) {
  if (!s) return;
  memset(s, 0, sizeof(*s));
  s->spo2_ema = 0.0f;
  s->valid = false;
}

static inline void spo2_estimator_reset(spo2_estimator_t *s) {
  spo2_estimator_init(s);
}

// Push 1 paired (red, ir) sample at ~25Hz. Returns true if a fresh valid estimate
// was produced on this sample.
static inline bool spo2_estimator_push(spo2_estimator_t *s, uint32_t red, uint32_t ir) {
  if (!s) return false;
  if (ir < SPO2_FINGER_MIN || red < SPO2_FINGER_MIN) {
    if (s->count != 0 || s->valid) {
      spo2_estimator_reset(s);
    }
    return false;
  }

  s->red_buf[s->head] = red;
  s->ir_buf[s->head] = ir;
  s->head = (s->head + 1) % SPO2_WIN_SAMPLES;
  if (s->count < SPO2_WIN_SAMPLES) s->count++;
  s->since_eval++;

  // Re-evaluate every 10 samples (~0.4s @ 25Hz) once window is full.
  if (s->count < SPO2_WIN_SAMPLES || s->since_eval < 10) return false;
  s->since_eval = 0;

  double sum_r = 0.0, sum_i = 0.0;
  for (int k = 0; k < SPO2_WIN_SAMPLES; k++) {
    sum_r += (double)s->red_buf[k];
    sum_i += (double)s->ir_buf[k];
  }
  double dc_r = sum_r / (double)SPO2_WIN_SAMPLES;
  double dc_i = sum_i / (double)SPO2_WIN_SAMPLES;
  if (dc_r < (double)SPO2_FINGER_MIN || dc_i < (double)SPO2_FINGER_MIN) {
    return false;
  }

  double var_r = 0.0, var_i = 0.0, cov = 0.0;
  for (int k = 0; k < SPO2_WIN_SAMPLES; k++) {
    double dr = (double)s->red_buf[k] - dc_r;
    double di = (double)s->ir_buf[k] - dc_i;
    var_r += dr * dr;
    var_i += di * di;
    cov += dr * di;
  }
  if (var_r <= 0.0 || var_i <= 0.0) return false;

  double ac_r = sqrt(var_r / (double)SPO2_WIN_SAMPLES);
  double ac_i = sqrt(var_i / (double)SPO2_WIN_SAMPLES);
  double pi_r = ac_r / dc_r;
  double pi_i = ac_i / dc_i;

  // Reject flat signal (no pulse) or extreme motion artifact.
  if (pi_i < 0.0005 || pi_i > 0.25 || pi_r < 0.0003 || pi_r > 0.25) {
    return false;
  }

  // Real arterial pulsation moves Red & IR in phase; motion decorrelates them.
  double corr = cov / sqrt(var_r * var_i);
  s->last_corr = (float)corr;
  if (corr < 0.70) {
    return false;
  }

  double r_val = pi_r / pi_i;
  s->last_r = (float)r_val;
  if (r_val < 0.35 || r_val > 1.85) {
    return false;
  }

  // Maxim MAXREFDES117 quadratic curve.
  double spo2 = -45.060 * r_val * r_val + 30.354 * r_val + 94.845;
  if (spo2 > 100.0) spo2 = 100.0;
  if (spo2 < 70.0) spo2 = 70.0;

  if (!s->valid) {
    s->spo2_ema = (float)spo2;
    s->valid = true;
  } else {
    s->spo2_ema = 0.75f * s->spo2_ema + 0.25f * (float)spo2;
  }
  return true;
}

static inline uint16_t spo2_estimator_x100(const spo2_estimator_t *s) {
  if (!s || !s->valid) return (uint16_t)SPO2_ABSENT_X100;
  float v = s->spo2_ema * 100.0f + 0.5f;
  if (v < 7000.0f) v = 7000.0f;
  if (v > 10000.0f) v = 10000.0f;
  return (uint16_t)v;
}

#endif  // MAX30102_SPO2_H
