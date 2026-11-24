// Tier-1 On-Chip Static Profiling & Bit-Parity Harness for ESP32-S3 (v15_qfriendly QAT INT8)
// Build: pio run -e esp32s3_parity
// Measures separately:
//   1) Model contract & AllocateTensors() time + exact arena_used_bytes()
//   2) Invoke() latency distribution (warm-up + N_BENCH iterations: min/max/mean/std)
//   3) Output numerical parity on 6 real spectrograms (Normal/Cough/Wheeze) vs Python LiteRT/TFLite
#include <Arduino.h>
#include <math.h>
#include <string.h>
#include "esp_heap_caps.h"

#include "ai_config.h"
#include "Asthma_Model.h"
#include "Static_Parity_Tensors.h"

#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#if __has_include("tensorflow/lite/schema/schema_generated.h")
#include "tensorflow/lite/schema/schema_generated.h"
#else
#include "tensorflow/lite/micro/schema/schema_generated.h"
#endif
#include "../main/ai_fc_per_channel.h"

#define PARITY_ARENA_BYTES  (512u * 1024u)
#define PARITY_WARMUP_RUNS  2
#define PARITY_BENCH_RUNS   20
#define PARITY_MAX_ERR_TOL  0.012f  // ~3 LSB of INT8 1/256 output scale across 38-op ESP-NN graph

static float platt_scale(float pw) {
    if (pw < 0.0f) pw = 0.0f;
    if (pw > 1.0f) pw = 1.0f;
    const float eps = 1e-4f;
    float q = pw < eps ? eps : (pw > 1.0f - eps ? 1.0f - eps : pw);
    float z = logf(q / (1.0f - q));
    return 1.0f / (1.0f + expf(-(AI_PLATT_A * z + AI_PLATT_B)));
}

static void load_sample_to_tensor(int idx, float *dst) {
    for (int i = 0; i < PARITY_TENSOR_LEN; i++) {
        uint8_t b = pgm_read_byte(&PARITY_INPUTS_U8[idx][i]);
        dst[i] = (float)b * (1.0f / 255.0f);
    }
}

void setup() {
    Serial.begin(115200);
    delay(1500);
    Serial.println("\n================ ESP32-S3 TIER-1 STATIC PROFILING & PARITY ================");
    Serial.printf("CPU=%uMHz Flash=%uB FreeHeap=%uB FreePSRAM=%uB\n",
                  (unsigned)getCpuFrequencyMhz(), (unsigned)ESP.getFlashChipSize(),
                  (unsigned)ESP.getFreeHeap(),
                  (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    Serial.printf("ModelBytes=%u ExpectedBytes=%u ExpectedSHA256=%s\n",
                  (unsigned)model_data_len, (unsigned)PARITY_MODEL_BYTES, PARITY_MODEL_SHA256);

    if ((uint32_t)model_data_len != PARITY_MODEL_BYTES) {
        Serial.println("[PARITY] FAIL: model_data_len != PARITY_MODEL_BYTES (regen Static_Parity_Tensors.h!)");
        return;
    }

    uint8_t *arena = (uint8_t *)heap_caps_malloc(PARITY_ARENA_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!arena) {
        Serial.println("[PARITY] FAIL: PSRAM arena malloc failed");
        return;
    }

    const tflite::Model *model = tflite::GetModel(model_data);
    if (model->version() != TFLITE_SCHEMA_VERSION) {
        Serial.printf("[PARITY] FAIL: schema mismatch (%u != %u)\n",
                      (unsigned)model->version(), (unsigned)TFLITE_SCHEMA_VERSION);
        return;
    }

    static tflite::MicroMutableOpResolver<13> resolver;
    resolver.AddDepthwiseConv2D();
    resolver.AddConv2D();
    resolver.AddMean();
    resolver.AddFullyConnected(ai_tflm_register_fc_per_channel());
    resolver.AddSoftmax();
    resolver.AddMaxPool2D();
    resolver.AddReshape();
    resolver.AddRelu();
    resolver.AddMul();
    resolver.AddAdd();
    resolver.AddLogistic();
    resolver.AddQuantize();
    resolver.AddDequantize();

    uint32_t t_alloc0 = micros();
    static tflite::MicroInterpreter interp(model, resolver, arena, PARITY_ARENA_BYTES);
    TfLiteStatus st = interp.AllocateTensors();
    uint32_t alloc_us = micros() - t_alloc0;

    if (st != kTfLiteOk) {
        Serial.println("[PARITY] FAIL: AllocateTensors() failed");
        return;
    }

    TfLiteTensor *t_in = interp.input(0);
    TfLiteTensor *t_sm = nullptr;
    TfLiteTensor *t_wz = nullptr;
    for (size_t i = 0; i < interp.outputs_size(); i++) {
        TfLiteTensor *t = interp.output(i);
        if (!t) continue;
        int last = t->dims->data[t->dims->size - 1];
        if (last == AI_NUM_CLASSES) t_sm = t;
        else if (last == 1) t_wz = t;
    }
    if (!t_in || !t_sm || !t_wz || t_in->type != kTfLiteFloat32 ||
        t_sm->type != kTfLiteFloat32 || t_wz->type != kTfLiteFloat32) {
        Serial.println("[PARITY] FAIL: IO tensor contract mismatch");
        return;
    }

    size_t arena_used = interp.arena_used_bytes();
    Serial.printf("[INIT] AllocateTensors_us=%lu ArenaUsed=%u/%u B (%.1f KiB)\n",
                  (unsigned long)alloc_us, (unsigned)arena_used, (unsigned)PARITY_ARENA_BYTES,
                  (double)arena_used / 1024.0);

    // 1) Warm-up + Latency Benchmark (separated from AllocateTensors)
    load_sample_to_tensor(0, t_in->data.f);
    for (int w = 0; w < PARITY_WARMUP_RUNS; w++) {
        if (interp.Invoke() != kTfLiteOk) {
            Serial.println("[PARITY] FAIL: warm-up Invoke failed");
            return;
        }
    }

    double lat_ms[PARITY_BENCH_RUNS];
    double sum_ms = 0.0, min_ms = 1e9, max_ms = 0.0;
    for (int r = 0; r < PARITY_BENCH_RUNS; r++) {
        uint32_t t0 = micros();
        if (interp.Invoke() != kTfLiteOk) {
            Serial.println("[PARITY] FAIL: bench Invoke failed");
            return;
        }
        double dt = (double)(micros() - t0) / 1000.0;
        lat_ms[r] = dt;
        sum_ms += dt;
        if (dt < min_ms) min_ms = dt;
        if (dt > max_ms) max_ms = dt;
        yield();
    }
    double mean_ms = sum_ms / (double)PARITY_BENCH_RUNS;
    double var_ms = 0.0;
    for (int r = 0; r < PARITY_BENCH_RUNS; r++) {
        double d = lat_ms[r] - mean_ms;
        var_ms += d * d;
    }
    double std_ms = sqrt(var_ms / (double)PARITY_BENCH_RUNS);
    Serial.printf("[BENCH] N=%d Invoke_ms: mean=%.3f std=%.3f min=%.3f max=%.3f\n",
                  PARITY_BENCH_RUNS, mean_ms, std_ms, min_ms, max_ms);

    // 2) Numerical Parity across all real reference spectrograms
    double global_max_err = 0.0;
    double global_sq_err = 0.0;
    int total_elems = 0;
    int argmax_match = 0;

    for (int s = 0; s < PARITY_N_SAMPLES; s++) {
        load_sample_to_tensor(s, t_in->data.f);
        if (interp.Invoke() != kTfLiteOk) {
            Serial.printf("[PARITY] FAIL: Invoke failed on sample %d\n", s);
            return;
        }
        const parity_ref_t &ref = PARITY_REFS[s];
        float raw_wz = t_wz->data.f[0];
        if (raw_wz < 0.0f) raw_wz = 0.0f;
        if (raw_wz > 1.0f) raw_wz = 1.0f;
        float cal_wz = platt_scale(raw_wz);
        float rest = 1.0f - cal_wz;
        float fused[3] = {rest * t_sm->data.f[0], rest * t_sm->data.f[1], cal_wz};
        int arg = 0;
        if (fused[1] > fused[arg]) arg = 1;
        if (fused[2] > fused[arg]) arg = 2;
        if (arg == ref.ref_argmax) argmax_match++;

        double sm_errs[4] = {
            fabs((double)t_sm->data.f[0] - (double)ref.ref_sm[0]),
            fabs((double)t_sm->data.f[1] - (double)ref.ref_sm[1]),
            fabs((double)t_sm->data.f[2] - (double)ref.ref_sm[2]),
            fabs((double)raw_wz - (double)ref.ref_raw_wz)
        };
        double sample_max = 0.0;
        for (int k = 0; k < 4; k++) {
            if (sm_errs[k] > sample_max) sample_max = sm_errs[k];
            if (sm_errs[k] > global_max_err) global_max_err = sm_errs[k];
            global_sq_err += sm_errs[k] * sm_errs[k];
            total_elems++;
        }
        Serial.printf("[SAMPLE %d] %s | sm=[%.4f,%.4f,%.4f](ref %.4f,%.4f,%.4f) raw_wz=%.5f(ref %.5f) max_err=%.6f arg=%d(ref=%d)\n",
                      s, ref.label,
                      (double)t_sm->data.f[0], (double)t_sm->data.f[1], (double)t_sm->data.f[2],
                      (double)ref.ref_sm[0], (double)ref.ref_sm[1], (double)ref.ref_sm[2],
                      (double)raw_wz, (double)ref.ref_raw_wz,
                      sample_max, arg, ref.ref_argmax);
        yield();
    }

    double rmse = sqrt(global_sq_err / (double)total_elems);
    bool pass = (global_max_err <= (double)PARITY_MAX_ERR_TOL) && (argmax_match == PARITY_N_SAMPLES);
    Serial.println("---------------- TARGET BENCHMARK SUMMARY ----------------");
    Serial.printf("ModelFlashBytes : %u\n", (unsigned)model_data_len);
    Serial.printf("TensorArenaUsed : %u B (%.1f KiB)\n", (unsigned)arena_used, (double)arena_used / 1024.0);
    Serial.printf("AllocateUs      : %lu us\n", (unsigned long)alloc_us);
    Serial.printf("InvokeMeanMs    : %.3f +/- %.3f ms (min=%.3f max=%.3f)\n", mean_ms, std_ms, min_ms, max_ms);
    Serial.printf("ParityMaxAbsErr : %.6f (tol=%.6f)\n", global_max_err, (double)PARITY_MAX_ERR_TOL);
    Serial.printf("ParityRMSE      : %.6f\n", rmse);
    Serial.printf("ArgmaxMatch     : %d/%d\n", argmax_match, PARITY_N_SAMPLES);
    Serial.printf("VERDICT         : %s\n", pass ? "PASS" : "FAIL");
    Serial.println("===========================================================================");
}

void loop() {
    delay(10000);
}
