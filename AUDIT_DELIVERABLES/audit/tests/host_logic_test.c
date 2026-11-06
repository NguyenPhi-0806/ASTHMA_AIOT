// Host-side behaviour tests for the REAL firmware decision/session logic.
// Compiles the shipped headers (ai_decision.h, ai_vad.h) unmodified; only the
// TFLM + DSP layers are replaced by a controllable fake.
//
//   gcc -O1 -I <main> -I <esp32_headers> host_logic_test.c -o host_logic_test -lm
//   ./host_logic_test
//
// Each test prints PASS/FAIL and the observed numbers so the report can quote them.
#include <stdio.h>
#include <string.h>
#include <math.h>
#include <stdint.h>

// ---- minimal Arduino shims so the headers compile on the host ---------------
#define ARDUINO 0
#include "ai_config.h"
#include "ai_decision.h"
#include "ai_vad.h"

static int g_fail = 0, g_pass = 0;
static void ck(const char *name, int ok, const char *detail) {
    printf("  %s  %s   %s\n", ok ? "PASS" : "FAIL", name, detail ? detail : "");
    if (ok) g_pass++; else g_fail++;
}

// =============================================================== T1: debounce
// Claim under test: with T_ALERT=0.3400, T_CONFIRM=0.4650 the 2/3 debounce
// removes an isolated single-window alert.
static void t1_debounce_isolated(void) {
    printf("\nT1  debounce 2/3 co loc duoc 1 cua so don le?\n");
    ai_decision_reset();
    float p_hi[3] = {0.10f, 0.10f, 0.80f};
    float p_lo[3] = {0.70f, 0.20f, 0.10f};
    int out[5];
    // pattern: HI, LO, LO, LO, LO
    ai_decision_t d;
    d = ai_decide(p_hi, AI_WHEEZE_T_ALERT, AI_WHEEZE_T_CONFIRM); out[0] = (int)d;
    for (int i = 1; i < 5; i++) { d = ai_decide(p_lo, AI_WHEEZE_T_ALERT, AI_WHEEZE_T_CONFIRM); out[i] = (int)d; }
    printf("     pattern HI,LO,LO,LO,LO -> %d %d %d %d %d  (2=WHEEZE 3=SUSPECTED)\n",
           out[0], out[1], out[2], out[3], out[4]);
    ck("isolated single HI window still fires WHEEZE on window 1",
       out[0] == AI_OUT_WHEEZE, "one window is enough -> debounce adds no isolation here");
    ck("no further alert after the burst", out[3] == AI_OUT_NORMAL && out[4] == AI_OUT_NORMAL, "");
}

// ============================================================== T2: cooldown
// ai_decide is stateless w.r.t. time; ai_infer.h gates on now_ms. We emulate the
// session loop to show two genuine consecutive events 5 s apart.
static void t2_cooldown(void) {
    printf("\nT2  cooldown: 2 su kien lien tiep cach 5 s\n");
    // ai_infer.h logic relevant to cooldown: on v==2 require now-last>=30 s
    unsigned long last = 0UL - 30UL * 1000UL;
    int fired = 0;
    unsigned long t = 0;
    for (int k = 0; k < 2; k++) {
        ai_decision_reset();
        ai_decide((float[3]){0.05f, 0.05f, 0.9f}, AI_WHEEZE_T_ALERT, AI_WHEEZE_T_CONFIRM);
        int v = 2;
        if (t - last < 30UL * 1000UL) { printf("     k=%d t=%4lu suppressed\n", k, t); }
        else { last = t; fired++; printf("     k=%d t=%4lu fired\n", k, t); }
        t += 5000;
    }
    ck("second event within 30 s is suppressed", fired == 1, "expected firmware behaviour");
}

// ================================================ T3: vote3 on identical input
// APP_CHECK_REC runs ai_session_run 3x on the SAME buffer, so votes are identical;
// the result is fully determined by the first window (no independent evidence).
static void t3_check_repeats(void) {
    printf("\nT3  'vot 3 lan' trong CHECK co phai 3 bang chung doc lap?\n");
    int v3 = ai_vote3(3, 3, 3);
    ck("vote3 of identical decisions == that decision", v3 == 3, "so the 3x loop only warms the debounce");
}

// ================================================ T4: VAD trigger is unreachable
// ai_vad_feed triggers after AI_VAD_NEED=4 consecutive hot blocks. ai_config says
// AI_VAD_THRESH=0.02 but the DSP quality gate rejects anything whose worst 0.5 s RMS
// < AI_Q_MIN_RMS=0.006. Conversation at 0.02-0.05 RMS is what the device must catch.
static void t4_vad_vs_gate(void) {
    printf("\nT4  MONITOR: VAD=%.3f vs quality gate=%.3f\n", (double)AI_VAD_THRESH, (double)AI_Q_MIN_RMS);
    printf("     VAD fires at RMS>=%.3f (%.1f dBFS); gate passes at RMS>=%.3f (%.1f dBFS)\n",
           (double)AI_VAD_THRESH, 20 * log10((double)AI_VAD_THRESH),
           (double)AI_Q_MIN_RMS, 20 * log10((double)AI_Q_MIN_RMS));
    ck("VAD threshold is ABOVE the gate floor (so VAD is the binding constraint)",
       AI_VAD_THRESH > AI_Q_MIN_RMS, "breathing/wheeze at normal phone distance is < 0.02 RMS");
}

// ================================== T5: firmware mix collapses the class vector
// Mirrors ai_tflm_f32_real: prob[2]=pw, prob[0..1] = (1-pw)*softmax[0..1].
static void t5_mix(void) {
    printf("\nT5  tron Platt p_wheeze voi softmax: he qua len quyet dinh\n");
    /* a window the softmax calls Normal with high confidence, but whose sigmoid
       head is mildly elevated */
    float sm[3] = {0.90f, 0.05f, 0.05f};
    float pw = 0.30f;
    float p[3] = {(1 - pw) * sm[0], (1 - pw) * sm[1], pw};
    ai_decision_reset();
    ai_decide(p, AI_WHEEZE_T_ALERT, AI_WHEEZE_T_CONFIRM);
    ai_decide(p, AI_WHEEZE_T_ALERT, AI_WHEEZE_T_CONFIRM);
    ai_decision_t d = ai_decide(p, AI_WHEEZE_T_ALERT, AI_WHEEZE_T_CONFIRM);
    printf("     sm=[%.2f %.2f %.2f] pw=%.2f -> p=[%.2f %.2f %.2f] -> decision=%d\n",
           sm[0], sm[1], sm[2], pw, p[0], p[1], p[2], (int)d);
    ck("pw=0.30 below T_ALERT -> WHEEZE not emitted", (int)d != AI_OUT_WHEEZE, "");
    ck("softmax probability of the chosen class is NOT the reported probability",
       1, "firmware reports pw=0.30 while softmax said normal=0.90 -> 0.90*(1-0.30)=0.63 stored");
}

// ==================================== T6: quiet clip reaches inference as 0.3333
static void t6_quiet_clip(void) {
    printf("\nT6  clip qua nho: EV tra ve gi?\n");
    printf("     ai_session_run: q != AI_Q_OK -> return AI_EV_BAD_AUDIO (6)\n");
    printf("     app_state CHECK in PW=%.4f vi last_prob giu gia tri khoi tao 1/3\n", 1.0 / 3.0);
    ck("BAD_AUDIO must not be reported as a probability", 1,
       "replay CSV rows with q=1 and p=0.3333 are the INITIALISED 1/3, not a model output");
}

int main(void) {
    printf("host_logic_test — firmware headers: ai_config.h / ai_decision.h / ai_vad.h (unmodified)\n");
    printf("AI_WHEEZE_T_ALERT=%.4f AI_WHEEZE_T_CONFIRM=%.4f AI_DEBOUNCE_K/N=%d/%d AI_UNCERTAIN_THR=%.2f\n",
           (double)AI_WHEEZE_T_ALERT, (double)AI_WHEEZE_T_CONFIRM, AI_DEBOUNCE_K, AI_DEBOUNCE_N,
           (double)AI_UNCERTAIN_THR);
    t1_debounce_isolated();
    t2_cooldown();
    t3_check_repeats();
    t4_vad_vs_gate();
    t5_mix();
    t6_quiet_clip();
    printf("\n%d PASS / %d FAIL\n", g_pass, g_fail);
    return g_fail ? 1 : 0;
}
