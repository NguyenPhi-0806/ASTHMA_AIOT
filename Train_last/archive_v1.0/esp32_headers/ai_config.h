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

#define AI_INPUT_SCALE         0.003922f
#define AI_INPUT_ZERO_POINT    -128
#define AI_OUTPUT_SCALE        0.003906f
#define AI_OUTPUT_ZERO_POINT   -128

// Ngưỡng quyết định Wheeze (chốt trên VAL 2026-09: t_alert=0.10, KHÔNG có t_confirm)
// Mặc định dùng argmax; SUSPECTED chỉ khi debounce 2/3 + cooldown 30s.
#define AI_WHEEZE_T_ALERT        0.10f
#define AI_WHEEZE_T_CONFIRM      -1.0f // -1 = KHONG co muc confirm (VAL max P=66% <80%)
#define AI_UNCERTAIN_THR         0.40f
#define AI_DEBOUNCE_K            2
#define AI_DEBOUNCE_N            3
#define AI_COOLDOWN_SEC          30
#define AI_TEMPERATURE           1.000f // cập nhật từ temperature.json sau khi fit trên VAL

#endif // AI_CONFIG_H
