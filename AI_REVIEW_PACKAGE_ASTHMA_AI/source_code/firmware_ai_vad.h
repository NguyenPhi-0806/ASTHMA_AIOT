#ifndef AI_VAD_H
#define AI_VAD_H
// VAD nang luong + pre-trigger + lap 3 chu ky bo phieu (theo repo mau):
// - Khoi 1600 mau (100ms @16kHz); trigger khi >=4 khoi lien tiep vuot nguong.
// - Vong dem pre-trigger 1s (16000 mau); capture = 1s pre + 4s post = 5s = 80000 mau.
// - Bo phieu 3 lan capture lien tiep (majority) moi ra event (chong bao gia).
// Hoa phan cung (doc I2S) nam ngoai file nay; day la logic thuan de test host duoc.
#include <stdint.h>
#include <string.h>
#include <math.h>
#include "ai_config.h"

#define AI_VAD_BLOCK 1600
#define AI_VAD_NEED 4
#define AI_PRE_SEC 1
#define AI_PRE_SAMPLES (AI_SAMPLE_RATE * AI_PRE_SEC)
#define AI_POST_SAMPLES (AI_TOTAL_SAMPLES - AI_PRE_SAMPLES)

typedef struct {
    float thresh;                 // nguong RMS (mac dinh 0.02, hieu chinh theo moi truong)
    int hot_run;                  // so khoi vuot nguong lien tiep
    int16_t ring[AI_PRE_SAMPLES]; // vong pre-trigger
    int ring_pos;
    int16_t cap[AI_TOTAL_SAMPLES];// capture dang ghep
    int cap_fill;                 // 0 = dang cho trigger; >0 = dang ghep post-trigger
} ai_vad_t;

static inline void ai_vad_init(ai_vad_t *v, float thresh) {
    memset(v, 0, sizeof(*v));
    v->thresh = thresh;
}

// Nap 1 khoi 1600 mau PCM16. Tra ve 1 khi vua ghep xong 1 capture 5s (san sang inference).
// Tra ve 0 khi chua xong, -1 khi khoi vao kich thuoc sai.
static inline int ai_vad_feed(ai_vad_t *v, const int16_t *blk) {
    double sum = 0.0;
    int i;
    for (i = 0; i < AI_VAD_BLOCK; i++) {
        float x = (float)blk[i] / 32768.0f;
        sum += (double)x * (double)x;
    }
    float rms = sqrtf((float)(sum / AI_VAD_BLOCK));
    int hot = (rms >= v->thresh) ? 1 : 0;

    if (v->cap_fill == 0) {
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
