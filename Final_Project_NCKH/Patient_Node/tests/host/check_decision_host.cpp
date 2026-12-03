// Host test cho ai_check_decide (quyet dinh 1 lan CHECK tu 3 cua so). Logic thuan.
// Build & chay:
//   g++ -std=c++17 -I main -I ../AI_Model tests/host/check_decision_host.cpp -o /tmp/chk && /tmp/chk
#include <math.h>
#include <stdio.h>

#include "ai_decision.h"

static int g_fail = 0;
#define EXPECT(cond, msg)                         \
  do {                                            \
    if (!(cond)) {                                \
      printf("FAIL: %s (line %d)\n", msg, __LINE__); \
      g_fail++;                                   \
    }                                             \
  } while (0)

static bool near(float a, float b) { return fabsf(a - b) < 1e-4f; }

int main() {
  const float TA = AI_WHEEZE_T_ALERT, TC = AI_WHEEZE_T_CONFIRM;
  float out[3];

  // Lan do that 01/12/2026 23:22 (e0000000260): ho ro ca 3 cua so -> truoc day ra NORMAL.
  {
    const float sm[3][3] = {{0.12f, 0.84f, 0.001f}, {0.10f, 0.87f, 0.0006f}, {0.1054f, 0.8553f, 0.0006f}};
    EXPECT(ai_check_decide(sm, 3, TA, TC, out) == AI_OUT_COUGH, "ho ro -> COUGH");
    EXPECT(out[AI_CLASS_COUGH] > 0.8f && out[AI_CLASS_NORMAL] < 0.15f, "so hien thi = trung binh");
  }
  // Ho chi trong 1/3 cua so, 2 cua so yen tinh -> NORMAL (trung binh nghieng ve binh thuong).
  {
    const float sm[3][3] = {{0.90f, 0.08f, 0.02f}, {0.15f, 0.83f, 0.02f}, {0.88f, 0.10f, 0.02f}};
    EXPECT(ai_check_decide(sm, 3, TA, TC, out) == AI_OUT_NORMAL, "ho 1/3 cua so -> NORMAL");
  }
  // Ho trong 2/3 cua so (cua so 0 va 1 chong nhau 2.5s) -> COUGH.
  {
    const float sm[3][3] = {{0.20f, 0.78f, 0.02f}, {0.25f, 0.73f, 0.02f}, {0.85f, 0.13f, 0.02f}};
    EXPECT(ai_check_decide(sm, 3, TA, TC, out) == AI_OUT_COUGH, "ho 2/3 cua so -> COUGH");
  }
  // Binh thuong ro -> NORMAL.
  {
    const float sm[3][3] = {{0.64f, 0.13f, 0.05f}, {0.60f, 0.22f, 0.02f}, {0.6381f, 0.1261f, 0.0502f}};
    EXPECT(ai_check_decide(sm, 3, TA, TC, out) == AI_OUT_NORMAL, "binh thuong -> NORMAL");
  }
  // Kho khe van uu tien hon ho: trung vi p_wheeze >= T_CONFIRM -> WHEEZE du p_cough cao.
  {
    const float sm[3][3] = {{0.05f, 0.40f, 0.50f}, {0.04f, 0.50f, 0.40f}, {0.10f, 0.80f, 0.05f}};
    EXPECT(ai_check_decide(sm, 3, TA, TC, out) == AI_OUT_WHEEZE, "kho khe uu tien -> WHEEZE");
    EXPECT(near(out[AI_CLASS_WHEEZE], 0.40f), "p_wheeze = trung vi");
  }
  // Trung vi giua T_ALERT va T_CONFIRM -> SUSPECTED.
  {
    const float sm[3][3] = {{0.5f, 0.3f, 0.20f}, {0.5f, 0.3f, 0.25f}, {0.5f, 0.3f, 0.01f}};
    EXPECT(ai_check_decide(sm, 3, TA, TC, out) == AI_OUT_SUSPECTED_WHEEZE, "-> SUSPECTED");
  }
  // 1 cua so xau (p_wheeze cao) nhung trung vi thap -> khong bao kho khe.
  {
    const float sm[3][3] = {{0.7f, 0.1f, 0.60f}, {0.8f, 0.1f, 0.03f}, {0.8f, 0.1f, 0.02f}};
    EXPECT(ai_check_decide(sm, 3, TA, TC, out) == AI_OUT_NORMAL, "1 cua so kho khe -> NORMAL");
  }
  // Chi 1 / 2 cua so hop le (cac cua so khac BAD_AUDIO).
  {
    const float sm1[1][3] = {{0.1f, 0.85f, 0.01f}};
    EXPECT(ai_check_decide(sm1, 1, TA, TC, out) == AI_OUT_COUGH, "1 cua so ho -> COUGH");
    const float sm2[2][3] = {{0.9f, 0.05f, 0.01f}, {0.8f, 0.15f, 0.02f}};
    EXPECT(ai_check_decide(sm2, 2, TA, TC, out) == AI_OUT_NORMAL, "2 cua so binh thuong");
  }
  // T_CONFIRM tat (-1): khong bao gio WHEEZE xac nhan, chi SUSPECTED.
  {
    const float sm[3][3] = {{0.1f, 0.1f, 0.9f}, {0.1f, 0.1f, 0.9f}, {0.1f, 0.1f, 0.9f}};
    EXPECT(ai_check_decide(sm, 3, TA, -1.0f, out) == AI_OUT_SUSPECTED_WHEEZE, "T_CONFIRM<0");
  }
  // Khong co cua so nao -> UNCERTAIN (app_state xu ly BAD_AUDIO truoc khi goi).
  EXPECT(ai_check_decide((const float(*)[3])out, 0, TA, TC, out) == AI_OUT_UNCERTAIN, "n_win=0");

  if (g_fail == 0) printf("PASS check_decision (%s)\n", "ai_check_decide");
  return g_fail == 0 ? 0 : 1;
}
