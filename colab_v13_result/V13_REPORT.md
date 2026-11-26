# Báo cáo `v13_kd` (Mức 1 + Mức 2 Knowledge Distillation)

Chạy ngày 20/11/2026 trên Colab T4 (`v13exp` / `v13fin`), script `tools/train_v13_m1_kd.py`.

## 1. So sánh 5-fold sạch + phân tầng (118 bệnh nhân ICBHI, 27.1% wheeze/fold)

| Phiên bản | Kích thước ESP32 | Wheeze AUC | Normal recall | Precision @.1665 | Precision @.3132 | Head mismatch | Board cough recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline (v11/v9 recipe) | 104 KB | 0.6932 ± 0.0781 | 0.7393 ± 0.0944 | 0.3349 ± 0.0547 | 0.4806 ± 0.0887 | — | ~0.88 |
| `v12_reg` | 104.6 KB | 0.7192 ± 0.1155 | 0.8418 ± 0.0669 | 0.3775 ± 0.0835 | 0.5509 ± 0.1498 | — | 0.8914 ± 0.0424 |
| `v12_arch_final` | 175.5 KB | 0.7545 ± 0.0836 | 0.6639 ± 0.2777 | 0.3699 ± 0.0733 | 0.5750 ± 0.1575 | 358 | 0.8800 ± 0.0470 |
| `v13_m1` (Mức 1) | 175.5 KB | 0.7650 ± 0.0870 | 0.8157 ± 0.1370 | 0.3508 ± 0.0354 | 0.5660 ± 0.1309 | 332 | 0.9029 ± 0.0256 |
| *Teacher MobileNetV2 (~9 MB)* | *(chỉ Colab)* | *0.7669 ± 0.0791* | — | — | — | — | — |
| **`v13_kd` (Mức 1 + 2)** | **175.5 KB** | **0.7723 ± 0.0803** | **0.8632 ± 0.1277** | **0.3936 ± 0.0803** | **0.5681 ± 0.0929** | **175** | **0.9086 ± 0.0239** |

## 2. Bản final sẵn sàng nạp (`asthma_v13_final_f32.tflite`)

- **Kích thước:** `175,500 bytes` (~171 KB, float32, **0 op TFLM mới**)
- **Best epoch:** 32
- **Platt:** `a = 1.8582`, `b = -0.5310`
- **Val ICBHI (23 bn / 2.241 mẫu):** `AUC = 0.8825`, `normal_recall = 0.9394`, `wheeze_recall = 0.7541`, `recall @.3132 = 0.7723`, `precision @.3132 = 0.7919`, `head_mismatch = 44`
- **Test Board ESP32 (69 mẫu):** `normal_recall = 0.7059`, `cough_recall = 0.8857`, **`n_flag @.3132 = 0`**, `head_mismatch = 0`
- **Test CoughVID (99 mẫu):** `cough_recall = 0.9596`, `head_mismatch = 0`

## File
- `asthma_v13_final_f32.tflite` (175,500 bytes)
- `Asthma_Model_v13.h` (C header sẵn sàng thay vào `Train_last/esp32_headers/Asthma_Model.h`)
- `v13_cv_summary.json`, `v13_final_metrics.json`
