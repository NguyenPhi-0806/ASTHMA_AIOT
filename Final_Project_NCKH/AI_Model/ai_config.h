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

// v3.0: deploy QAT INT8 (89.4%, delta 0.71%, Wheeze R 60.3%, 100% data that).
// Scales do truc tiep tu file .tflite (khong doan). Model 44,016 bytes.
#ifndef AI_USE_FLOAT_MODEL
#define AI_USE_FLOAT_MODEL       0
#endif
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
#define AI_VAD_THRESH            0.03f // RMS trigger MONITOR (phong that ~0.01, ho 0.14-0.25)
#define AI_TEMPERATURE           0.315f  // fit VAL-only (run Colab hien tai)

#endif // AI_CONFIG_H
