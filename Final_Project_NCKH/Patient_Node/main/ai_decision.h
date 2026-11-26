#ifndef AI_DECISION_H
#define AI_DECISION_H
// Quy tac quyet dinh Wheeze — mirror test_ai_model.py (argmax default + debounce 2/3).
// SUSPECTED_WHEEZE chi khi >=AI_DEBOUNCE_K/AI_DEBOUNCE_N cua so lien tiep p_wheeze>=t_alert.
// WHEEZE xac nhan chi khi AI_WHEEZE_T_CONFIRM >= 0 (VAL dat Precision>=80%), hien tai = -1 => KHONG dung.
#include "ai_config.h"

typedef enum {
  AI_OUT_NORMAL = 0,
  AI_OUT_COUGH = 1,
  AI_OUT_WHEEZE = 2,
  AI_OUT_SUSPECTED_WHEEZE = 3,
  AI_OUT_UNCERTAIN = -1
} ai_decision_t;

static float ai_debounce_buf[3] = {0, 0, 0};
static int ai_debounce_pos = 0;
static int ai_debounce_filled = 0;

static inline void ai_decision_reset(void) {
  for (int i = 0; i < AI_DEBOUNCE_N; i++) ai_debounce_buf[i] = 0;
  ai_debounce_pos = 0;
  ai_debounce_filled = 0;
}

// p[3]: xac suat sau temperature scaling + softmax.
// Debounce truoc UNCERTAIN: cua so yeu (max<0.4) nhung p_wheeze>=t_alert
// van duoc dem vao 2/3 -> SUSPECTED, khong bi nuot mat (tang recall sang loc).
static inline ai_decision_t ai_decide(const float p[3], float t_alert, float t_confirm) {
  ai_debounce_buf[ai_debounce_pos] = (p[AI_CLASS_WHEEZE] >= t_alert) ? 1.0f : 0.0f;
  ai_debounce_pos = (ai_debounce_pos + 1) % AI_DEBOUNCE_N;
  if (ai_debounce_filled < AI_DEBOUNCE_N) ai_debounce_filled++;

  if (ai_debounce_filled == AI_DEBOUNCE_N) {
    float s = 0;
    for (int i = 0; i < AI_DEBOUNCE_N; i++) s += ai_debounce_buf[i];
    if (s >= (float)AI_DEBOUNCE_K) {
      if (t_confirm >= 0 && p[AI_CLASS_WHEEZE] >= t_confirm) return AI_OUT_WHEEZE;
      return AI_OUT_SUSPECTED_WHEEZE;
    }
  }
  float mx = p[0] > p[1] ? p[0] : p[1];
  mx = mx > p[2] ? mx : p[2];
  if (mx < AI_UNCERTAIN_THR) return AI_OUT_UNCERTAIN;
  int arg = 0;
  if (p[1] > p[arg]) arg = 1;
  if (p[2] > p[arg]) arg = 2;
  // Khong co muc confirm (t_confirm<0) hoac chua dat nguong confirm: chi SUSPECTED.
  if (arg == AI_CLASS_WHEEZE && (t_confirm < 0.0f || p[AI_CLASS_WHEEZE] < t_confirm))
    return AI_OUT_SUSPECTED_WHEEZE;
  return (ai_decision_t)arg;
}
#endif
