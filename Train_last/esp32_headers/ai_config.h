#ifndef AI_CONFIG_H
#define AI_CONFIG_H

// Cấu hình DSP & Quantization đồng bộ 100% với Colab AI Training
#define AI_SAMPLE_RATE         16000
#define AI_AUDIO_DURATION_SEC  5.0f
#define AI_TOTAL_SAMPLES       80000

#define AI_FILTER_LOW_CUT      100.0f
#define AI_FILTER_HIGH_CUT     2000.0f
#define AI_FILTER_ORDER        5
#define AI_PRE_EMPHASIS_COEF   0.97f

#define AI_N_MELS              64
#define AI_N_FFT               1024
#define AI_HOP_LENGTH          625
#define AI_SPECTROGRAM_FRAMES  129

#define AI_NUM_CLASSES         3
#define AI_CLASS_NORMAL        0
#define AI_CLASS_COUGH         1
#define AI_CLASS_WHEEZE        2

#define AI_GLOBAL_MIN_DB       -80.0000f
#define AI_GLOBAL_MAX_DB       0.0000f

// Chon model trien khai: 0 = QAT INT8 (44,016 bytes), 1 = FLOAT32 (103,132 bytes).
// FLOAT32 la ban DEPLOY da chot trong MODEL_v2.0_FREEZE.txt; QAT INT8 (v3.0) de
// so sanh — do tren audio that 11/2026 no do hon: 0/4 cua so ho nhan dung
// (float32: 1/4) va tao 2 bao gia ma float32 khong tao.
// Bat bang build flag: -DAI_USE_FLOAT_MODEL=1
#ifndef AI_USE_FLOAT_MODEL
#define AI_USE_FLOAT_MODEL       0
#endif
// Scales INT8 do truc tiep tu file .tflite (khong doan); khong dung khi FLOAT32.
#define AI_INPUT_SCALE         0.0039216f
#define AI_INPUT_ZERO_POINT    -128
#define AI_OUTPUT_SCALE        0.00390625f
#define AI_OUTPUT_ZERO_POINT   -128

// Nguong quyet dinh Wheeze (chot tren VAL run Colab hien tai, T fit VAL-only)
#define AI_WHEEZE_T_ALERT        0.05f
#define AI_WHEEZE_T_CONFIRM      0.45f
#define AI_UNCERTAIN_THR         0.40f
#define AI_DEBOUNCE_K            2
#define AI_DEBOUNCE_N            3
#define AI_COOLDOWN_SEC          30
#define AI_COOLDOWN_SUSPECT_SEC  15  // SUSPECTED bao lap nhanh hon WHEEZE (nhay hon, can theo doi sat)
#define AI_VAD_THRESH            0.02f // RMS trigger MONITOR (do tren mach 10/2026: nen phong 0.013-0.025, ho o khoang cach thuong 0.03-0.09, di sat mic 0.24)
#define AI_Q_MIN_RMS             0.015f  // gate 5s thap hon VAD: burst kich VAD nhung pha loang pre-trigger van qua
// Temperature phai khop model dang chay: moi model duoc fit rieng tren VAL-only.
#if AI_USE_FLOAT_MODEL
#define AI_TEMPERATURE           0.783f  // float32 v2.0 (models/temperature.json)
#else
#define AI_TEMPERATURE           0.315f  // QAT int8 v3.0 (models/qat_report.json)
#endif

#endif // AI_CONFIG_H
