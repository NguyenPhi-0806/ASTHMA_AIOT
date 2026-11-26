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

// Chon model trien khai: 0 = QAT INT8 (44,016 bytes), 1 = FLOAT32.
// FLOAT32 la ban DEPLOY; header Asthma_Model.h = float32 **v9, 104,124 bytes**
// (sha256 b6da6ff7..., 03/11/2026; 2 dau ra, contract input [1,64,129,1] /
//  output softmax[1,3] + sigmoid[1,1]). Canon: docs/release/model_manifest.json.
// Bat bang build flag: -DAI_USE_FLOAT_MODEL=1
#ifndef AI_USE_FLOAT_MODEL
#define AI_USE_FLOAT_MODEL       0
#endif
// Scales INT8 do truc tiep tu file .tflite (khong doan); khong dung khi FLOAT32.
#define AI_INPUT_SCALE         0.0039216f
#define AI_INPUT_ZERO_POINT    -128
#define AI_OUTPUT_SCALE        0.00390625f
#define AI_OUTPUT_ZERO_POINT   -128

// Nguong quyet dinh Wheeze cho model 2 dau ra (v8 float32), TINH TREN p DA CALIB.
// Calibration Platt fit tren VAL v8 (calibration_v8.json): a=0.7169, b=-1.9913.
// Tren tap ngoai sach (232 file / 38 wheeze), quy doi nguong:
//   p_raw 0.40 -> p_cal 0.093 : recall 97.4%, spec 71.6%, F1 0.826
//   p_raw 0.70 -> p_cal 0.200 : dung cho CONFIRM
//   p_raw 0.50 -> p_cal 0.128 : recall 89.5%, spec 74.2%
// (v5 cu: 92.1 / 64.4 / 0.758 tai T=0.40.)
// CAN fit lai tren clip thu bang ESP32 truoc khi dung that (nguong lech theo mic).
// Platt cua MODEL v8.1 (fit val 1570, 31/10/2026): a=0.6883 b=-1.6924 (ECE 0.160 -> 0.011)
// v8.3 (2026-11-02): 3 lop + du lieu thu tai phong (INMP441), Platt a=0.6587 b=-1.3435
// v9   (2026-11-03): train lai tu audio that, chia theo benh nhan, Platt a=0.7010 b=0.2379
// (ECE 0.1486 -> 0.0262, val 2051). Tren 162 cua so normal phong (cheo buoi):
// bao nham 0%, baseline v8.2 la 63.0%.
// NGUONG (04/11/2026): FIT LAI cho Platt v9, khong con ke thua v8.x.
// Truoc: 0.1665/0.3132 (quy doi tu p_raw 0.40/0.70 qua Platt v8.3). Duoi Platt v9
// hai nguong do tuong duong p_raw 0.067/0.189 -> bao dong som hon thiet ke.
// Moi: chon tren tap VAL cua v9 (942 cua so, 297 wheeze) theo yeu cau coverage:
//   T_ALERT  = diem thap nhat co precision >= 0.50  -> 0.3400 (p_raw 0.217)
//              val: recall 0.805 / precision 0.655 / spec 0.805
//   T_CONFIRM= diem thap nhat co precision >= 0.70  -> 0.4650 (p_raw 0.368)
//              val: recall 0.677 / precision 0.703 / spec 0.868
// [SUA 06/11/2026] Dong cu ghi "Kiem tren TEST: ICBHI @CONFIRM recall 0.761 / FPR 0.083,
// board bao nham 0/70" -> KHONG TAI LAP DUOC. Chay lai TFLite v9 tren trainV9/features.npz
// (bin/replay_v9_metrics.py) duoc: TEST ICBHI @0.4650 recall 0.5969 / precision 0.7371 /
// FPR 0.1646; board test n=69 (KHONG phai 70) FPR 0.0000. Moi so cong bo phai lay tu
// bin/replay_v9_metrics.json, KHONG trich comment.
// v14_hflung (2026-11-20): ICBHI + 5,000 HF_Lung_V1 + M1 + MobileNetV2 KD, 175,500 B FP32.
//   5-fold ICBHI sach: AUC 0.7856 +/- 0.0924; Platt a=2.1993 b=-0.4706.
// v15_qfriendly (2026-11-21 — DANG DEPLOY): BN-folded + ReLU6 + Per-Channel/Activation QAT INT8
//   (float32 I/O boundary -> giu nguyen -DAI_USE_FLOAT_MODEL=1, 78,312 bytes, 38 ops, 0 op TFLM moi).
//   5-fold ICBHI sach+phan tang: AUC 0.8188 +/- 0.0811 (dAUC +0.0002 vs FP32, vuot Teacher 0.7989;
//   Normal recall 87.6%, Prec@.3132 65.7%, Board cough 88.6%).
//   ESP32-S3 (ESP_TF 2.1.2 + ESP-NN S3 SIMD): Lat 303 ms (12.76x), Arena 217,196 B (4.92x), blk_cham 6.1 s.
//   Platt a=2.2071 b=-0.0797 (fit tren val_icbhi 2241 mau):
//   - T_ALERT   = 0.1665 (p_raw 0.333): val AUC 0.9155, Normal R 94.2%
//   - T_CONFIRM = 0.3132 (p_raw 0.421): val recall 80.7% / prec 72.4%, CoughVID 97.0%
#ifndef AI_PLATT_A
#define AI_PLATT_A               2.2071f
#endif
#ifndef AI_PLATT_B
#define AI_PLATT_B               -0.0797f
#endif
#define AI_WHEEZE_T_ALERT        0.1665f
#define AI_WHEEZE_T_CONFIRM      0.3132f
#define AI_UNCERTAIN_THR         0.10f
#define AI_DEBOUNCE_K            2
#define AI_DEBOUNCE_N            3
#define AI_COOLDOWN_SEC          30
#define AI_COOLDOWN_SUSPECT_SEC  15  // SUSPECTED bao lap nhanh hon WHEEZE (nhay hon, can theo doi sat)
#define AI_VAD_THRESH            0.035f // RMS trigger MONITOR (nang 0.02->0.035 vi nen phong yen tinh do that 0.013-0.026)
// 01/11/2026: ha 0.015 -> 0.006 — mic hien tai ambient RMS ~0.005-0.010
// (thap hon phong hieu chuan 10/2026). Do lai khi doi phong/mic.
#define AI_Q_MIN_RMS             0.006f
// Temperature cu fit cho model 3 lop; model 2 dau ra (v5) KHONG dung temperature
// (ai_tflm.cpp ghep truc tiep prob tu 2 head). Giu define de build int8 cu khong vo.
#if AI_USE_FLOAT_MODEL
#define AI_TEMPERATURE           0.783f  // float32 v2.0 (models/temperature.json)
#else
#define AI_TEMPERATURE           0.315f  // QAT int8 v3.0 (models/qat_report.json)
#endif

#endif // AI_CONFIG_H
