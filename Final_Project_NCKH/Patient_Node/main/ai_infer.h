#ifndef AI_INFER_H
#define AI_INFER_H
// Glue session: quality gate -> DSP -> TFLM -> debounce -> vote3 -> event.
// TFLM chua link o day: nguoi dung gan ai_tflm_invoke = ham goi TensorFlow Lite Micro
// (input INT8 [1,64,129,1], output INT8 [1,3], scale/zero trong ai_config.h).
// De trong ham gia lap cho host-test ( Bard / g++ ).
#include "ai_dsp.h"
#include "ai_decision.h"
#include "ai_vad.h"
#include "ai_tflm.h"  // runner chung ai_tflm_run_float/int8 (dinh nghia 1 lan o .cpp)

typedef void (*ai_tflm_invoke_fn)(const int8_t *in, float *prob_out);
typedef void (*ai_tflm_invoke_f32_fn)(const float *in, float *prob_out);

// Mac dinh: tra ve phan bo deu (an toan, khong bao gia) cho den khi gan TFLM that.
static void ai_tflm_stub(const int8_t *in, float *prob_out) {
    (void)in;
    prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
}
static void ai_tflm_f32_stub(const float *in, float *prob_out) {
    (void)in;
    prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
}
static ai_tflm_invoke_fn ai_tflm_invoke __attribute__((unused)) = ai_tflm_stub;
static ai_tflm_invoke_f32_fn ai_tflm_f32_invoke __attribute__((unused)) = ai_tflm_f32_stub;
#ifndef AI_USE_FLOAT_MODEL
#define AI_USE_FLOAT_MODEL 0
#endif
#ifndef AI_COOLDOWN_SUSPECT_SEC
#define AI_COOLDOWN_SUSPECT_SEC 15
#endif

typedef enum {
    AI_EV_NONE = 0,
    AI_EV_NORMAL = 1,
    AI_EV_COUGH = 2,
    AI_EV_SUSPECTED_WHEEZE = 3,
    AI_EV_WHEEZE = 4,
    AI_EV_UNCERTAIN = 5,
    AI_EV_BAD_AUDIO = 6
} ai_event_t;

typedef struct {
    int votes[3];      // 3 quyet dinh don-cua-so gan nhat
    int n_votes;
    float last_prob[3];// xac suat cua lan inference gan nhat (cho OLED/packet)
    ai_quality_t last_quality;          // ma chat luong cua so gan nhat
    ai_quality_metrics_t last_qmetrics; // chi so gate (RMS, active_ratio, clip_ratio)
    unsigned long last_alert_ms;
    unsigned long now_ms;  // firmware gan millis() truoc moi lan goi
} ai_session_t;

static inline void ai_session_init(ai_session_t *s) {
    s->votes[0] = s->votes[1] = s->votes[2] = -1;
    s->n_votes = 0;
    s->last_prob[0] = s->last_prob[1] = s->last_prob[2] = 1.0f / 3.0f;
    s->last_quality = AI_Q_OK;
    memset(&s->last_qmetrics, 0, sizeof(s->last_qmetrics));
    // Tru cooldown de alert dau tien o boot khong bi chan (unsigned wrap dung nhu millis()).
    s->last_alert_ms = 0UL - (unsigned long)AI_COOLDOWN_SEC * 1000UL;
    s->now_ms = 0;
}

// Chay TFLM + debounce + vote3 + cooldown tu mel_buf[64][129] DA tinh san
// (dung boi CHECK de khong phai chay lai DSP lan 2 cho cung mot cua so).
static inline ai_event_t ai_session_run_mel(ai_session_t *s,
                                            const float mel_buf[AI_N_MELS][129]) {
    float prob[3];
#if AI_USE_FLOAT_MODEL
    // Float deploy (v2.0): dua mel [0,1] float truc tiep, khong quantize input.
    // Cap 33KB trong PSRAM (qua AI_DSP_ALLOC) de nhuong internal DRAM cho TLS/WiFi.
    static float *tin_f = NULL;
    if (!tin_f) {
        tin_f = (float *)AI_DSP_ALLOC(sizeof(float) * AI_N_MELS * 129);
        if (!tin_f) return AI_EV_NONE;
    }
    {
        float range = AI_GLOBAL_MAX_DB - AI_GLOBAL_MIN_DB;
        int _i, _f;
        for (_f = 0; _f < 129; _f++)
            for (_i = 0; _i < AI_N_MELS; _i++) {
                float _v = (mel_buf[_i][_f] - AI_GLOBAL_MIN_DB) / range;
                if (_v < 0.0f) _v = 0.0f;
                if (_v > 1.0f) _v = 1.0f;
                tin_f[_i * 129 + _f] = _v;
            }
    }
#ifdef ARDUINO
    // Tren mach: con tro ai_tflm_f32_invoke la static theo TU (TU nay khong
    // thay duoc ham that sau init) -> goi runner chung trong ai_tflm.cpp.
    if (!ai_tflm_run_float(tin_f, prob)) ai_tflm_f32_invoke(tin_f, prob);
#else
    ai_tflm_f32_invoke(tin_f, prob);  // host-test tiem fake qua con tro
#endif
#else
    static int8_t tin[AI_N_MELS * 129];
    ai_mel_to_int8(mel_buf, AI_GLOBAL_MIN_DB, AI_GLOBAL_MAX_DB,
                   AI_INPUT_SCALE, AI_INPUT_ZERO_POINT, tin);
#ifdef ARDUINO
    if (!ai_tflm_run_int8(tin, prob)) ai_tflm_invoke(tin, prob);
#else
    ai_tflm_invoke(tin, prob);  // host-test tiem fake qua con tro
#endif
#endif
    s->last_prob[0] = prob[0];
    s->last_prob[1] = prob[1];
    s->last_prob[2] = prob[2];

    ai_decision_t d = ai_decide(prob, AI_WHEEZE_T_ALERT, AI_WHEEZE_T_CONFIRM);
    int single = (int)d;  // -1 UNCERTAIN, 0/1/2 argmax, 3 SUSPECTED (debounced)
    s->votes[0] = s->votes[1];
    s->votes[1] = s->votes[2];
    s->votes[2] = single;
    if (s->n_votes < 3) s->n_votes++;

    // Wheeze/suspected da qua debounce 2/3 trong ai_decide -> KHONG vote3 lan 2
    // (do tren tap sach: bo vote3 tang recall 86.8% -> 92.1%, spec 57.7% -> 56.7%).
    // Normal/Cough van qua vote3 de giam nhieu hien thi.
    int v;
    if (single == 2 || single == 3) {
        v = single;
    } else {
        if (s->n_votes < 3) return AI_EV_NONE;  // chua du 3 chu ky
        v = ai_vote3(s->votes[0], s->votes[1], s->votes[2]);
    }
    if (v == 2 || v == 3) {
        // Cooldown rieng: WHEEZE 30s, SUSPECTED 15s; NORMAL/COUGH khong cooldown.
        // Con keo dai van co alert lap + trace, khong im lang.
        unsigned long cd = (v == 2) ? (unsigned long)AI_COOLDOWN_SEC * 1000UL
                                    : (unsigned long)AI_COOLDOWN_SUSPECT_SEC * 1000UL;
        if (s->now_ms - s->last_alert_ms < cd)
            return AI_EV_NONE;  // cooldown chong bao don
        s->last_alert_ms = s->now_ms;
        return (v == 2) ? AI_EV_WHEEZE : AI_EV_SUSPECTED_WHEEZE;
    }
    if (v == 1) return AI_EV_COUGH;
    if (v == 0) return AI_EV_NORMAL;
    return AI_EV_UNCERTAIN;
}

// Chay 1 capture 5s PCM16 -> event (da debounce + vote3 + cooldown). mel_buf: float[64][129] tinh.
static inline ai_event_t ai_session_run(ai_session_t *s, const int16_t *pcm,
                                        float mel_buf[AI_N_MELS][129]) {
    ai_quality_t q = ai_process_pcm16_ex(pcm, mel_buf, &s->last_qmetrics);
    s->last_quality = q;
    if (q != AI_Q_OK) return AI_EV_BAD_AUDIO;
    return ai_session_run_mel(s, mel_buf);
}
#endif
