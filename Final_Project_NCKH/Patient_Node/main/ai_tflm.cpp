// Glue TFLM cho model float32 CLEAN (khong SpecAugment -> khong Flex op).
// Arena + DSP buffer dat PSRAM (float32 can ~1MB, SRAM 512KB khong du).
#include <Arduino.h>
#include <math.h>

#include "ai_tflm.h"
#include "ai_config.h"
#include "ai_infer.h"
#include "Asthma_Model.h"

#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/schema/schema_generated.h"

// Peak in+out ~644KB + overhead TFLM -> lay 1400KB cho chac (PSRAM 8MB).
#define AI_ARENA_BYTES (1400u * 1024u)

static uint8_t *s_arena = nullptr;
static tflite::MicroInterpreter *s_interp = nullptr;
static TfLiteTensor *s_in = nullptr;
static TfLiteTensor *s_out = nullptr;
static uint32_t s_lat = 0;
static size_t s_used = 0;
static const char *s_err = "";

static void ai_tflm_f32_real(const float *in, float *prob_out) {
    if (!s_interp || !s_in || !s_out) {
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
    float raw[3];
    raw[0] = s_out->data.f[0];
    raw[1] = s_out->data.f[1];
    raw[2] = s_out->data.f[2];
    ai_temp_renorm(raw, AI_TEMPERATURE);
    prob_out[0] = raw[0];
    prob_out[1] = raw[1];
    prob_out[2] = raw[2];
}

#if !AI_USE_FLOAT_MODEL
static void ai_tflm_int8_real(const int8_t *in, float *prob_out) {
    if (!s_interp || !s_in || !s_out) {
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
    // INT8 them Quantize/Dequantize o bien. Neu thieu op, AllocateTensors se bao
    // ten op tren Serial -> bo sung vao day.
    static tflite::MicroMutableOpResolver<12> resolver;
    resolver.AddDepthwiseConv2D();
    resolver.AddConv2D();
    resolver.AddMean();
    resolver.AddFullyConnected();
    resolver.AddSoftmax();
    resolver.AddMaxPool2D();
    resolver.AddReshape();
    resolver.AddRelu();
    resolver.AddMul();  // Dropout de lai phep nhan scale o inference (log: opcode MUL)
    resolver.AddAdd();  // Bias cong rieng chua fuse (log: opcode ADD)
#if !AI_USE_FLOAT_MODEL
    resolver.AddQuantize();
    resolver.AddDequantize();
#endif
    static tflite::MicroInterpreter interp(model, resolver, s_arena, AI_ARENA_BYTES);
    s_interp = &interp;
    if (s_interp->AllocateTensors() != kTfLiteOk) {
        s_err = "AllocateTensors fail (thieu op hoac arena nho - xem log)";
        s_interp = nullptr;  // that bai phai null de ai_tflm_run bao that bai
        return false;
    }
    s_in = s_interp->input(0);
    s_out = s_interp->output(0);
#if AI_USE_FLOAT_MODEL
    if (!s_in || !s_out || s_in->type != kTfLiteFloat32 || s_out->type != kTfLiteFloat32) {
        s_err = "IO khong phai float32 (sai model?)";
        s_interp = nullptr;
        s_in = s_out = nullptr;
        return false;
    }
#else
    if (!s_in || !s_out || s_in->type != kTfLiteInt8 || s_out->type != kTfLiteInt8) {
        s_err = "IO khong phai int8 (sai model QAT?)";
        s_interp = nullptr;
        s_in = s_out = nullptr;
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
const char *ai_tflm_error(void) { return s_err; }
