#ifndef AI_TFLM_H
#define AI_TFLM_H
// Glue TensorFlow Lite Micro: nap model float32, arena PSRAM, do latency.
// Khong lam gi neu init that bai (stub uniform van bao ve, khong bao gia).
#include <stdint.h>
#include <stddef.h>
#include <math.h>

// Temperature + renorm giong het test_ai_model.py (clip -> norm -> temp -> norm).
// Chi dung 1 softmax tong (cua model); khong softmax lai sau dequant.
static inline void ai_temp_renorm(float prob[3], float temperature) {
    float sum = 0.0f;
    int i;
    for (i = 0; i < 3; i++) {
        float v = prob[i];
        if (v < 0.0f) v = 0.0f;
        if (v > 1.0f) v = 1.0f;
        prob[i] = v;
        sum += v;
    }
    if (sum > 0.0f) {
        prob[0] /= sum;
        prob[1] /= sum;
        prob[2] /= sum;
    }
    if (fabsf(temperature - 1.0f) > 1e-3f) {
        sum = 0.0f;
        for (i = 0; i < 3; i++) {
            float v = prob[i];
            if (v < 1e-7f) v = 1e-7f;
            v = powf(v, 1.0f / temperature);
            prob[i] = v;
            sum += v;
        }
        if (sum > 0.0f) {
            prob[0] /= sum;
            prob[1] /= sum;
            prob[2] /= sum;
        }
    }
}

// Giai quant output INT8 -> prob. Dung cho host-test va firmware.
static inline void ai_int8_dequant(const int8_t q[3], float scale, int zero_point,
                                  float temperature, float prob[3]) {
    int i;
    for (i = 0; i < 3; i++)
        prob[i] = ((float)q[i] - (float)zero_point) * scale;
    ai_temp_renorm(prob, temperature);
}

bool ai_tflm_init(void);
bool ai_tflm_run(const float *in585, float *prob_out);
uint32_t ai_tflm_last_latency_ms(void);
size_t ai_tflm_arena_used(void);
int ai_tflm_model_bytes(void);
const char *ai_tflm_error(void);
// Duong chay CHUNG cho moi TU (dinh nghia 1 lan trong ai_tflm.cpp):
// con tro ai_tflm_invoke/_f32_invoke la static theo TU nen TU khac khong
// thay duoc ham that sau init — session THAT phai goi 2 ham nay.
bool ai_tflm_is_ready(void);  // s_interp != null
bool ai_tflm_run_float(const float *in, float *prob_out);
bool ai_tflm_run_int8(const int8_t *in, float *prob_out);

// DEBUG (bat bang -DAI_DEBUG_PROBES=1, mac dinh TAT):
// Tra p_wheeze THO (chua Platt) + softmax[0] cua head 3 lop, de doi chieu voi
// nguong raw 0.40/0.70 ghi trong ai_config.h. raw thap ma cal cao => loi Platt/
// nguong; raw cao => loi model/du lieu (khop dung trieu chung doan 2026-11-03).
bool ai_tflm_run_float_raw(const float *in, float *raw_wheeze, float *sm_normal);

#endif
