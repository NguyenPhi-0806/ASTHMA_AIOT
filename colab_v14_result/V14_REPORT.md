# Báo cáo `v14_hflung` — Mở rộng dữ liệu người lớn bằng HF_Lung_V1 (CC BY 4.0)

Chạy ngày 20/11/2026 trên Colab T4 (`v14hf`), script `tools/train_v14_hflung.py`.
Bổ sung **5.000 cửa sổ sạch (2.500 wheeze + 2.500 normal)** từ bộ dữ liệu mở **HF_Lung_V1** (279 bệnh nhân người lớn, chỉ đưa vào tập **train**), chấm điểm trên **đúng 5-fold ICBHI sạch + phân tầng (118 bệnh nhân, 0 rò rỉ)**.

## 1. Bảng tiến hóa đầy đủ trên 5-fold ICBHI sạch + phân tầng

| Phiên bản | Kích thước ESP32 | Wheeze AUC | Normal recall | Recall @.3132 | Precision @.3132 | Precision @.1665 | Board cough |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline (cấu hình v9/v11) | 104 KB | 0.6932 ± 0.0781 | 0.7393 ± 0.0944 | — | 0.4806 ± 0.0887 | 0.3349 ± 0.0547 | ~0.88 |
| `v12_reg` (Mixup+Jitter+L2+Cosine) | 104.6 KB | 0.7192 ± 0.1155 | 0.8418 ± 0.0669 | — | 0.5509 ± 0.1498 | 0.3775 ± 0.0835 | 0.8914 |
| `v12_arch_final` (`3×5`+SE+Res+DualPool) | 175.5 KB | 0.7545 ± 0.0836 | 0.6639 ± 0.2777 | 0.5939 | 0.5750 ± 0.1575 | 0.3699 ± 0.0733 | 0.8800 |
| `v13_m1` (+ Patient-balance + Joint + Focal) | 175.5 KB | 0.7650 ± 0.0870 | 0.8157 ± 0.1370 | 0.6366 | 0.5660 ± 0.1309 | 0.3508 ± 0.0354 | 0.9029 |
| `v13_kd` (+ MobileNetV2 KD, chỉ ICBHI) | 175.5 KB | 0.7723 ± 0.0803 | 0.8632 ± 0.1277 | 0.6290 | 0.5681 ± 0.0929 | 0.3936 ± 0.0803 | 0.9086 |
| *Teacher MobileNetV2 (ICBHI + HF_Lung_V1)* | *(chỉ Colab)* | ***0.8056 ± 0.0763*** | — | — | — | — | — |
| **`v14_hflung` (+ HF_Lung_V1 + KD)** | **175.5 KB** | **0.7856 ± 0.0924** | **0.9010 ± 0.0687** | **0.6425** | **0.6162 ± 0.1276** | **0.4091 ± 0.0923** | **0.9086** |

## 2. Chi tiết 5 fold của `v14_hflung`
- **Fold 0:** AUC `0.8822` (Teacher `0.9041`), `normal_recall = 94.4%`, `prec @.3132 = 66.9%`, `board_cough = 94.3%`
- **Fold 1:** AUC `0.8489` (Teacher `0.8270`), `normal_recall = 94.6%`, `prec @.3132 = 69.3%`, `board_cough = 91.4%`
- **Fold 2:** AUC `0.7596` (Teacher `0.7848`), `normal_recall = 95.6%`, `prec @.3132 = 71.1%`, `board_cough = 88.6%`
- **Fold 3:** AUC `0.6439` (Teacher `0.6937`), `normal_recall = 80.0%`, `prec @.3132 = 39.9%`, `board_cough = 85.7%`
- **Fold 4:** AUC `0.7932` (Teacher `0.8182`), `normal_recall = 85.9%`, `prec @.3132 = 60.9%`, `board_cough = 94.3%`

## 3. Bản final sẵn sàng nạp (`asthma_v14_hflung_f32.tflite`)
- **Kích thước:** `175,500 bytes` (float32, **0 op TFLM mới**)
- **Platt:** `a = 2.1993`, `b = -0.4706`
- **Val ICBHI (23 bn / 2.241 mẫu):** `AUC = 0.8804`, `normal_recall = 93.6%`, `wheeze_recall = 76.2%`, `recall @.3132 = 79.0%`, `precision @.3132 = 77.1%`
- **Test Board (69 mẫu):** `normal_recall = 70.6%`, `cough_recall = 88.6%`, `head_mismatch = 0`

## File
- `asthma_v14_hflung_f32.tflite`, `Asthma_Model_v14.h`
- `v14_cv_summary.json`, `v14_final_metrics.json`, `fold0..4.json`
