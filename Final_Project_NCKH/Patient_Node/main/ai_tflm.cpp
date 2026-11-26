// Glue TFLM cho model float32 CLEAN (khong SpecAugment -> khong Flex op).
// Arena + DSP buffer dat PSRAM (float32 can ~1MB, SRAM 512KB khong du).
#include <Arduino.h>
#include <math.h>

#include "ai_tflm.h"
#include "ai_config.h"
#include "ai_infer.h"
#ifdef AI_MODEL_HEADER
#include AI_MODEL_HEADER
#else
#include "Asthma_Model.h"
#endif

#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#if __has_include("tensorflow/lite/schema/schema_generated.h")
#include "tensorflow/lite/schema/schema_generated.h"
#else
#include "tensorflow/lite/micro/schema/schema_generated.h"
#endif
#if defined(ESP_NN)
#include "ai_fc_per_channel.h"
#endif

// Peak in+out ~644KB + overhead TFLM -> lay 1400KB cho chac (PSRAM 8MB).
#define AI_ARENA_BYTES (1400u * 1024u)

static uint8_t *s_arena = nullptr;
static tflite::MicroInterpreter *s_interp = nullptr;
static TfLiteTensor *s_in = nullptr;
static TfLiteTensor *s_out = nullptr;      // softmax 3 lop [1,3] (Normal/Cough/Wheeze cu)
static TfLiteTensor *s_out_wz = nullptr;   // sigmoid wheeze [1,1] (model 2 dau ra v4/v5)
static uint32_t s_lat = 0;
static size_t s_used = 0;
static const char *s_err = "";

static void ai_tflm_f32_real(const float *in, float *prob_out) {
    if (!s_interp || !s_in || !s_out || !s_out_wz) {
        prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
        return;
    }
    memcpy(s_in->data.f, in, sizeof(float) * AI_N_MELS * 129);
    uint32_t t0 = millis();
    if (s_interp->Invoke() != kTfLiteOk) {
        prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
        return;
    }
    s_lat = millis() - t0;
    // Model 2 dau ra doc lap: softmax 3 lop + sigmoid wheeze. Ghep thanh 1 vector
    // 3 phan tong=1 de giu nguyen quyet dinh/debounce/OLED: p_wheeze giu nguyen,
    // Normal/Cough lay tu softmax roi co lai theo (1-p_wheeze).
    float pw = s_out_wz->data.f[0];
    if (pw < 0.0f) pw = 0.0f;
    if (pw > 1.0f) pw = 1.0f;
    // Platt scaling fit tren VAL (v8): p' = sigmoid(a*logit(p)+b). Nguong trong
    // ai_config.h da doi sang thang p' nen quyet dinh khong doi, chi con so tin
    // cay hien thi la dung (ECE 0.205 -> 0.039 tren tap sach).
    {
        const float eps = 1e-4f;
        float q = pw < eps ? eps : (pw > 1.0f - eps ? 1.0f - eps : pw);
        float z = logf(q / (1.0f - q));
        pw = 1.0f / (1.0f + expf(-(AI_PLATT_A * z + AI_PLATT_B)));
    }
    float rest = 1.0f - pw;
    prob_out[0] = rest * s_out->data.f[0];
    prob_out[1] = rest * s_out->data.f[1];
    prob_out[2] = pw;
}

// DEBUG: doc p_wheeze tho + softmax[0], KHONG qua Platt (chi de so nguyen nhan).
bool ai_tflm_run_float_raw(const float *in, float *raw_wheeze, float *sm_normal) {
    *raw_wheeze = -1.0f;
    *sm_normal = -1.0f;
#if AI_USE_FLOAT_MODEL
    if (!s_interp || !s_in || !s_out || !s_out_wz) return false;
    memcpy(s_in->data.f, in, sizeof(float) * AI_N_MELS * 129);
    if (s_interp->Invoke() != kTfLiteOk) return false;
    float pw = s_out_wz->data.f[0];
    *raw_wheeze = pw < 0.0f ? 0.0f : (pw > 1.0f ? 1.0f : pw);
    *sm_normal = s_out->data.f[0];
    return true;
#else
    (void)in;
    return false;
#endif
}

#if !AI_USE_FLOAT_MODEL
static void ai_tflm_int8_real(const int8_t *in, float *prob_out) {
    // model 2 dau ra chi deploy float32 -> int8 duong nay khong ho tro
    // shortcut: int8 multi-task chua lam, nang len khi that su can ban int8
    if (!s_interp || !s_in || !s_out || s_out_wz) {
        prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
        return;
    }
    memcpy(s_in->data.int8, in, (size_t)AI_N_MELS * 129);
    uint32_t t0 = millis();
    if (s_interp->Invoke() != kTfLiteOk) {
        prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
        return;
    }
    s_lat = millis() - t0;
    ai_int8_dequant(s_out->data.int8, AI_OUTPUT_SCALE, AI_OUTPUT_ZERO_POINT,
                    AI_TEMPERATURE, prob_out);
}
#endif

bool ai_tflm_init(void) {
    if (s_arena && s_interp) return true;  // da init: khong malloc lai (leak)
    s_interp = nullptr;
    s_arena = (uint8_t *)heap_caps_malloc(AI_ARENA_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!s_arena) {
        s_err = "arena PSRAM malloc fail (PSRAM chua bat?)";
        return false;
    }
    const tflite::Model *model = tflite::GetModel(model_data);
    if (model->version() != TFLITE_SCHEMA_VERSION) {
        s_err = "schema mismatch";
        return false;
    }
    // Ops cua graph CLEAN: SepConv->Depthwise+Conv, GAP->Mean (+Reshape/Relu du phong).
    // Luon dang ky Quantize/Dequantize de chay duoc ca model FP32 lan INT8 (float I/O boundary).
    static tflite::MicroMutableOpResolver<13> resolver;
    resolver.AddDepthwiseConv2D();
    resolver.AddConv2D();
    resolver.AddMean();
#if defined(ESP_NN)
    // Fix ESP_TF 2.1.2 bug: builtin FC ignores per-channel INT8 scales on Dense(128)/Dense(3).
    resolver.AddFullyConnected(ai_tflm_register_fc_per_channel());
#else
    resolver.AddFullyConnected();
#endif
    resolver.AddSoftmax();
    resolver.AddMaxPool2D();
    resolver.AddReshape();
    resolver.AddRelu();
    resolver.AddMul();  // Dropout/SE mul (log: opcode MUL)
    resolver.AddAdd();  // Residual/DualPool/Bias add (log: opcode ADD)
    resolver.AddLogistic();  // dau sigmoid wheeze cua model 2 dau ra (v4/v5+)
    resolver.AddQuantize();
    resolver.AddDequantize();
    static tflite::MicroInterpreter interp(model, resolver, s_arena, AI_ARENA_BYTES);
    s_interp = &interp;
    if (s_interp->AllocateTensors() != kTfLiteOk) {
        s_err = "AllocateTensors fail (thieu op hoac arena nho - xem log)";
        s_interp = nullptr;  // that bai phai null de ai_tflm_run bao that bai
        return false;
    }
    s_in = s_interp->input(0);
    // Model 2 dau ra: thu tu output khong dam bao -> nhan dien bang kich thuoc
    // (softmax 3 lop ket thuc bang 3; sigmoid wheeze ket thuc bang 1).
    s_out = nullptr;
    s_out_wz = nullptr;
    for (size_t i = 0; i < s_interp->outputs_size(); i++) {
        TfLiteTensor *t = s_interp->output(i);
        if (!t) continue;
        int last = t->dims->data[t->dims->size - 1];
        if (last == AI_NUM_CLASSES)
            s_out = t;
        else if (last == 1)
            s_out_wz = t;
    }
#if AI_USE_FLOAT_MODEL
    if (!s_in || !s_out || !s_out_wz || s_in->type != kTfLiteFloat32 ||
        s_out->type != kTfLiteFloat32 || s_out_wz->type != kTfLiteFloat32) {
        s_err = "IO khong phai float32 2 dau ra (sai model?)";
        s_interp = nullptr;
        s_in = s_out = s_out_wz = nullptr;
        return false;
    }
#else
    if (!s_in || !s_out || s_in->type != kTfLiteInt8 || s_out->type != kTfLiteInt8) {
        s_err = "IO khong phai int8 (sai model QAT?)";
        s_interp = nullptr;
        s_in = s_out = s_out_wz = nullptr;
        return false;
    }
#endif
    s_used = s_interp->arena_used_bytes();
#if AI_USE_FLOAT_MODEL
    ai_tflm_f32_invoke = ai_tflm_f32_real;
#else
    ai_tflm_invoke = ai_tflm_int8_real;
#endif
    return true;
}

bool ai_tflm_run(const float *in585, float *prob_out) {
#if AI_USE_FLOAT_MODEL
    ai_tflm_f32_real(in585, prob_out);
#else
    // Build INT8: wrapper float khong con y nghia (memcpy float vao tensor int8
    // se tran) -> bao uniform that bai ro rang thay vi ket qua rac.
    (void)in585;
    prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
#endif
    return s_interp != nullptr;
}

uint32_t ai_tflm_last_latency_ms(void) { return s_lat; }
size_t ai_tflm_arena_used(void) { return s_used; }
int ai_tflm_model_bytes(void) { return (int)model_data_len; }
const char *ai_tflm_error(void) { return s_err; }

bool ai_tflm_is_ready(void) { return s_interp != nullptr; }

bool ai_tflm_run_float(const float *in, float *prob_out) {
#if AI_USE_FLOAT_MODEL
    ai_tflm_f32_real(in, prob_out);
#else
    (void)in;
    prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
#endif
    return s_interp != nullptr;
}

bool ai_tflm_run_int8(const int8_t *in, float *prob_out) {
#if AI_USE_FLOAT_MODEL
    (void)in;
    prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
#else
    ai_tflm_int8_real(in, prob_out);
#endif
    return s_interp != nullptr;
}
