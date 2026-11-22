# Đối chứng Baseline kinh điển & Kiểm định thống kê (5-Fold ICBHI sạch)

- **Tập đánh giá:** 118 bệnh nhân ICBHI (11,196 cửa sổ sạch 1×, 0 overlap, 5-fold phân tầng theo bệnh nhân — đồng nhất 100% với `v11..v15`).
- **Đặc trưng thủ công (141 chiều):** 13 MFCC-DCT (mean/std/p10/p50/p90) + ΔMFCC + 16 dải Mel + 3 tỷ số năng lượng dải + spectral centroid / bandwidth / flatness / contrast / temporal modulation.
- **Script tái lập:** `tools/eval_baselines_and_stats.py` · **Artifact JSON:** `Defense_Package/baseline_and_stat_tests.json`.

## 1. Bảng so sánh 5-fold: Baseline kinh điển vs Deep Learning TinyML

| Mô hình | Loại | Kích thước | Wheeze AUC (5-fold mean ± std) | Normal recall | Board cough | OOF 95% CI (theo bệnh nhân) |
|---|---|---:|---:|---:|---:|---|
| `LogReg_SpectralMFCC` | Classical ML | ~1.66 KB | **0.6716 ± 0.0819** | 65.8% | 92.0% | [0.6021, 0.7474] |
| `LinearSVM_SpectralMFCC` | Classical ML | ~1.66 KB | **0.6750 ± 0.0756** | 77.8% | 90.3% | [0.5787, 0.7240] |
| `HistGBT_SpectralMFCC` | Classical ML | ~180.0 KB | **0.6967 ± 0.1049** | 87.1% | 86.9% | [0.6310, 0.7655] |
| Baseline DS-CNN (v9/v11) | Deep Learning | 104.0 KB | 0.6932 ± 0.0781 | — | — | 5-fold CV |
| v12_reg | Deep Learning | 104.6 KB | 0.7192 ± 0.1155 | — | — | 5-fold CV |
| v12_arch_final | Deep Learning | 175.5 KB | 0.7545 ± 0.0836 | — | — | 5-fold CV |
| v13_m1 | Deep Learning | 175.5 KB | 0.7650 ± 0.0870 | — | — | 5-fold CV |
| v13_kd | Deep Learning | 175.5 KB | 0.7723 ± 0.0803 | — | — | 5-fold CV |
| v14_hflung (FP32) | Deep Learning | 175.5 KB | 0.7856 ± 0.0924 | — | — | 5-fold CV |
| Teacher MobileNetV2 (9.4 MB) | Deep Learning | 9.4 MB | 0.7989 ± 0.0805 | — | — | 5-fold CV |
| v15_qfriendly FP32 | Deep Learning | 166.4 KB | 0.8186 ± 0.0811 | — | — | 5-fold CV |
| **v15_qfriendly QAT INT8 (Deploy)** | Deep Learning | **78.3 KB** | **0.8188 ± 0.0811** | — | — | 5-fold CV |

## 2. Kiểm định cặp 5-fold (`v15_qfriendly QAT INT8` vs từng mô hình)

| Đối thủ | ΔAUC (v15 − đối thủ) | Thắng/5 fold | Paired t-stat | p-value (t) | Wilcoxon p | Cohen's $d_z$ |
|---|---:|---:|---:|---:|---:|---:|
| LogReg_SpectralMFCC | +0.1472 ± 0.0614 | 5/5 | +5.36 | 0.0058 * | 0.0625 | +2.40 |
| LinearSVM_SpectralMFCC | +0.1437 ± 0.0600 | 5/5 | +5.35 | 0.0059 * | 0.0625 | +2.39 |
| HistGBT_SpectralMFCC | +0.1221 ± 0.0555 | 5/5 | +4.92 | 0.0079 * | 0.0625 | +2.20 |
| Baseline DS-CNN (v9/v11) | +0.1256 ± 0.0546 | 5/5 | +5.14 | 0.0068 * | 0.0625 | +2.30 |
| v12_reg | +0.0996 ± 0.0832 | 5/5 | +2.68 | 0.0553 | 0.0625 | +1.20 |
| v12_arch_final | +0.0643 ± 0.0405 | 5/5 | +3.55 | 0.0238 * | 0.0625 | +1.59 |
| v13_m1 | +0.0538 ± 0.0319 | 5/5 | +3.77 | 0.0195 * | 0.0625 | +1.69 |
| v13_kd | +0.0464 ± 0.0374 | 5/5 | +2.78 | 0.0499 * | 0.0625 | +1.24 |
| v14_hflung (FP32) | +0.0332 ± 0.0415 | 4/5 | +1.79 | 0.1477 | 0.1875 | +0.80 |
| Teacher MobileNetV2 (9.4 MB) | +0.0199 ± 0.0646 | 3/5 | +0.69 | 0.5297 | 0.6250 | +0.31 |
| v15_qfriendly FP32 | +0.0002 ± 0.0004 | 4/5 | +1.24 | 0.2822 | 0.3750 | +0.56 |

## 3. Kiểm định DeLong & McNemar ghép cặp trên 11.196 cửa sổ OOF (Baseline kinh điển)

| Cặp mô hình (A vs B) | ΔAUC (DeLong) | 95% CI | DeLong z | DeLong p | McNemar (A đúng/B sai vs ngược lại) | McNemar p (exact) |
|---|---:|---|---:|---:|---|---:|
| `HistGBT_SpectralMFCC_vs_LogReg_SpectralMFCC` | +0.0231 | [+0.0132, +0.0329] | +4.61 | 4.101e-06 | 2811 vs 1250 | 9.523e-136 |
| `HistGBT_SpectralMFCC_vs_LinearSVM_SpectralMFCC` | +0.0448 | [+0.0343, +0.0552] | +8.37 | 5.901e-17 | 3414 vs 1321 | 4.107e-210 |
| `LogReg_SpectralMFCC_vs_LinearSVM_SpectralMFCC` | +0.0217 | [+0.0169, +0.0265] | +8.82 | 1.147e-18 | 784 vs 252 | 4.766e-64 |

## 4. Kết luận khoa học

- Baseline kinh điển mạnh nhất (`HistGBT_SpectralMFCC`) chỉ đạt **AUC 0.6967 ± 0.1049** trên cùng 5-fold ICBHI sạch.
- `v15_qfriendly QAT INT8` (`78.3 KB`) vượt baseline kinh điển mạnh nhất **+12.21 điểm AUC** (thắng **5/5 fold**, paired t-test `p = 0.0079`, Cohen's $d_z = 2.20$), chứng minh học sâu tích chập 2D thực sự cần thiết cho cấu trúc phổ-thời gian của tiếng khò khè thay vì đặc trưng phổ thủ công.
- So với mốc khởi điểm `Baseline DS-CNN (v9/v11)`, `v15_qfriendly` tăng **+12.56 điểm AUC** (thắng **5/5 fold**, `p = 0.0068`).
