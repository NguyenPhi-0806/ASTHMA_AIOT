#ifndef AI_VAD_H
#define AI_VAD_H
// VAD nang luong thich nghi nen (adaptive noise floor + SNR) + pre-trigger + vote3:
// - Khoi 1600 mau (100ms @16kHz); trigger khi >=4 khoi lien tiep vuot nguong hieu dung.
// - Nguong hieu dung = max(thresh, noise_floor * AI_VAD_SNR_MULT), giup loc tieng quat/
//   dieu hoa on dinh vao ban dem trong khi van bat duoc tieng ho/kho khe vuot nen.
// - Vong dem pre-trigger 1s (16000 mau); capture = 1s pre + 4s post = 5s = 80000 mau.
// - Bo phieu 3 lan capture lien tiep (majority) moi ra event (chong bao gia).
// Logic thuan C++ (khong Arduino) de test host duoc.
#include <stdint.h>
#include <string.h>
#include <math.h>
#include "ai_config.h"

#define AI_VAD_BLOCK 1600
#define AI_VAD_NEED 4
#define AI_PRE_SEC 1
#define AI_PRE_SAMPLES (AI_SAMPLE_RATE * AI_PRE_SEC)
#define AI_POST_SAMPLES (AI_TOTAL_SAMPLES - AI_PRE_SAMPLES)

#ifndef AI_VAD_SNR_MULT
#define AI_VAD_SNR_MULT 1.5f
#endif
#ifndef AI_VAD_ADAPT_MAX
#define AI_VAD_ADAPT_MAX 0.08f  // tran nen thich nghi: loc quat/AC 0.01-0.08, khong nuot burst lon
#endif
#ifndef AI_VAD_STEADY_MIN_BLOCKS
#define AI_VAD_STEADY_MIN_BLOCKS 15  // 1.5s am on dinh -> coi la nen phong/quat
#endif

typedef struct {
    float thresh;                 // nguong RMS toi thieu (mac dinh 0.035)
    int hot_run;                  // so khoi vuot nguong lien tiep
    int16_t ring[AI_PRE_SAMPLES]; // vong pre-trigger
    int ring_pos;
    int16_t cap[AI_TOTAL_SAMPLES];// capture dang ghep
    int cap_fill;                 // 0 = dang cho trigger; >0 = dang ghep post-trigger
    // Adaptive noise floor (loc tieng quat/dieu hoa on dinh ban dem)
    float noise_floor;
    float prev_rms;
    int steady_blocks;
    int adaptive;                 // 1 = bat thich nghi nen (mac dinh), 0 = chi so thresh co dinh
} ai_vad_t;

static inline void ai_vad_init(ai_vad_t *v, float thresh) {
    memset(v, 0, sizeof(*v));
    v->thresh = thresh;
    v->adaptive = 1;
}

static inline float ai_vad_eff_thresh(const ai_vad_t *v) {
    if (!v) return 0.0f;
    float thr = v->thresh;
    if (v->adaptive && v->noise_floor > 0.0f) {
        float a = v->noise_floor * AI_VAD_SNR_MULT;
        if (a > thr) thr = a;
    }
    return thr;
}

// Nap 1 khoi 1600 mau PCM16. Tra ve 1 khi vua ghep xong 1 capture 5s (san sang inference).
// Tra ve 0 khi chua xong.
static inline int ai_vad_feed(ai_vad_t *v, const int16_t *blk) {
    double sum = 0.0;
    int i;
    const float inv_32768 = 1.0f / 32768.0f;
    for (i = 0; i < AI_VAD_BLOCK; i++) {
        float x = (float)blk[i] * inv_32768;
        sum += (double)x * (double)x;
    }
    float rms = sqrtf((float)(sum / (double)AI_VAD_BLOCK));

    // Theo doi do on dinh cua tin hieu (tieng quat/AC co RMS it bien thien giua cac khoi 100ms).
    float ref_r = (rms > 0.005f) ? rms : 0.005f;
    if (fabsf(rms - v->prev_rms) <= 0.15f * ref_r && rms > 0.002f && rms <= AI_VAD_ADAPT_MAX) {
        if (v->steady_blocks < 1000) v->steady_blocks++;
    } else {
        v->steady_blocks = 0;
    }
    v->prev_rms = rms;

    float eff_thr = ai_vad_eff_thresh(v);
    int hot = (rms >= eff_thr) ? 1 : 0;

    if (v->cap_fill == 0) {
        // Cap nhat nen am thich nghi khi dang nghe cho:
        // - Duoi nguong: cap nhat EMA cham.
        // - Tren nguong nhung on dinh >= 1.5s (<= AI_VAD_ADAPT_MAX): hoc nen quat/AC de ngung kich gia.
        if (v->adaptive) {
            if (!hot) {
                float capped = (rms > AI_VAD_ADAPT_MAX) ? AI_VAD_ADAPT_MAX : rms;
                float alpha = (capped < v->noise_floor) ? 0.08f : 0.02f;
                v->noise_floor += alpha * (capped - v->noise_floor);
            } else if (v->steady_blocks >= AI_VAD_STEADY_MIN_BLOCKS && rms <= AI_VAD_ADAPT_MAX) {
                v->noise_floor += 0.15f * (rms - v->noise_floor);
                if (v->noise_floor > AI_VAD_ADAPT_MAX) v->noise_floor = AI_VAD_ADAPT_MAX;
                eff_thr = ai_vad_eff_thresh(v);
                hot = (rms >= eff_thr) ? 1 : 0;
            }
        }

        // Che do cho: nap vong pre-trigger + dem hot lien tiep
        for (i = 0; i < AI_VAD_BLOCK; i++) {
            v->ring[v->ring_pos] = blk[i];
            v->ring_pos = (v->ring_pos + 1) % AI_PRE_SAMPLES;
        }
        v->hot_run = hot ? v->hot_run + 1 : 0;
        if (v->hot_run >= AI_VAD_NEED) {
            // Trigger: copy pre-trigger (cu nhat -> moi nhat) vao dau capture
            for (i = 0; i < AI_PRE_SAMPLES; i++)
                v->cap[i] = v->ring[(v->ring_pos + i) % AI_PRE_SAMPLES];
            v->cap_fill = AI_PRE_SAMPLES;
            v->hot_run = 0;
        }
        return 0;
    }

    // Dang ghep post-trigger
    int space = AI_TOTAL_SAMPLES - v->cap_fill;
    int take = (AI_VAD_BLOCK < space) ? AI_VAD_BLOCK : space;
    memcpy(v->cap + v->cap_fill, blk, (size_t)take * sizeof(int16_t));
    v->cap_fill += take;
    if (v->cap_fill >= AI_TOTAL_SAMPLES) {
        v->cap_fill = 0;  // san sang chu ky tiep theo
        // Neu ca 5s deu la nen on dinh (<= AI_VAD_ADAPT_MAX), nang nhanh noise_floor de tranh lap kich
        if (v->adaptive && v->steady_blocks >= AI_VAD_STEADY_MIN_BLOCKS && rms <= AI_VAD_ADAPT_MAX) {
            if (rms > v->noise_floor) v->noise_floor = rms;
        }
        return 1;
    }
    return 0;
}

// Bo phieu 3 lan: event chot = majority 3 quyet dinh lien tiep (UNCERTAIN tinh la phieu trang).
static inline int ai_vote3(int d0, int d1, int d2) {
    if (d0 == d1 || d0 == d2) return d0;
    return d1 == d2 ? d1 : -1;
}
#endif
