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
static TfLiteTensor *s_out = nullptr;      // softmax 3 lop [1,3] (Normal/Cough/Wheeze cu)
static TfLiteTensor *s_out_wz = nullptr;   // sigmoid wheeze [1,1] (model 2 dau ra v4/v5)
static uint32_t s_lat = 0;
static size_t s_used = 0;
static const char *s_err = "";
// 06/11/2026: co bao Invoke() THANH CONG hay khong. Truoc day Invoke() loi van
// tra true tu ai_tflm_run*/nen 1/3 di thang vao median -> fail-soft tham lang.
static bool s_invoke_ok = false;

static void ai_tflm_f32_real(const float *in, float *prob_out) {
    s_invoke_ok = false;
    if (!s_interp || !s_in || !s_out || !s_out_wz) {
        prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
        return;
    }
    memcpy(s_in->data.f, in, sizeof(float) * AI_N_MELS * 129);
    uint32_t t0 = millis();
    if (s_interp->Invoke() != kTfLiteOk) {
        prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
        return;  // s_invoke_ok van = false
    }
    s_invoke_ok = true;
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

#if !AI_USE_FLOAT_MODEL
static void ai_tflm_int8_real(const int8_t *in, float *prob_out) {
    s_invoke_ok = false;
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
    s_invoke_ok = true;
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
    resolver.AddLogistic();  // dau sigmoid wheeze cua model 2 dau ra (v4/v5)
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
    s_invoke_ok = false;
#endif
    // 06/11/2026: tra CA s_interp != null VA Invoke() thanh cong. Truoc day chi xet
    // s_interp -> Invoke() loi van tra true -> 1/3 di vao ai_decide (0.333 > AI_UNCERTAIN_THR
    // 0.10, gan T_ALERT 0.34) ma khong co canh bao nao.
    return s_interp != nullptr && s_invoke_ok;
}

uint32_t ai_tflm_last_latency_ms(void) { return s_lat; }
size_t ai_tflm_arena_used(void) { return s_used; }
int ai_tflm_model_bytes(void) { return (int)model_data_len; }
const char *ai_tflm_error(void) { return s_err; }

// 06/11/2026: CRC32 (IEEE) cua toan bo model_data — de boot log doi chieu duoc voi
// docs/release/model_manifest.json ma khong can SHA-256 (nang 140KB + thu vien).
static uint32_t s_crc32 = 0;
static bool s_crc_done = false;
static uint32_t ai_crc32(const uint8_t *p, size_t n) {
    uint32_t c = 0xFFFFFFFFu;
    size_t i;
    for (i = 0; i < n; i++) {
        c ^= p[i];
        for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (uint32_t)(-(int32_t)(c & 1u)));
    }
    return ~c;
}
uint32_t ai_tflm_model_crc32(void) {
    if (!s_crc_done) {
        s_crc32 = ai_crc32((const uint8_t *)model_data, (size_t)model_data_len);
        s_crc_done = true;
    }
    return s_crc32;
}

bool ai_tflm_is_ready(void) { return s_interp != nullptr; }

bool ai_tflm_run_float(const float *in, float *prob_out) {
#if AI_USE_FLOAT_MODEL
    ai_tflm_f32_real(in, prob_out);
#else
    (void)in;
    prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
    s_invoke_ok = false;
#endif
    return s_interp != nullptr && s_invoke_ok;  // xem ghi chu o ai_tflm_run()
}

bool ai_tflm_run_int8(const int8_t *in, float *prob_out) {
#if AI_USE_FLOAT_MODEL
    (void)in;
    prob_out[0] = prob_out[1] = prob_out[2] = 1.0f / 3.0f;
    s_invoke_ok = false;
#else
    ai_tflm_int8_real(in, prob_out);
#endif
    return s_interp != nullptr && s_invoke_ok;  // xem ghi chu o ai_tflm_run()
}
