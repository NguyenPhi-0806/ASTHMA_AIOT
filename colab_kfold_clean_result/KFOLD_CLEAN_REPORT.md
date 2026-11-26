# K-fold 5 fold theo bệnh nhân — SẠCH 1× + PHÂN TẦNG (ICBHI)

Chạy ngày 19–20/11/2026 trên Colab T4 (`noisekf2`), script `tools/train_kfold_patient.py`
đã sửa 2 lỗi của đợt k-fold cũ (`colab_kfold_result/`):
1. Chỉ dùng **11.196 cửa sổ ICBHI sạch 1×** (`is_noisy == False`), không còn bản trộn nhiễu 2× lọt vào val/test.
2. **Phân tầng theo bệnh nhân**: mỗi fold có đúng 23–24 bệnh nhân, 2.238–2.241 cửa sổ, tỷ lệ wheeze 27.0%–27.2%, 0 overlap.

## Kết quả từng fold (test ICBHI sạch)

| Fold | BN | Mẫu | Wheeze % | AUC | wheeze recall | normal recall | recall @.1665 | prec @.1665 | prec @.3132 |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 23 | 2241 | 27.04% | 0.7826 | 0.7261 | 0.6887 | 0.8861 | 0.3580 | 0.5159 |
| 1 | 24 | 2238 | 27.08% | 0.6781 | 0.5380 | 0.7120 | 0.9092 | 0.3085 | 0.4158 |
| 2 | 24 | 2238 | 27.21% | 0.6219 | 0.5123 | 0.6231 | 0.8539 | 0.2868 | 0.4845 |
| 3 | 23 | 2241 | 27.18% | 0.6171 | 0.3481 | 0.8382 | 0.7258 | 0.3011 | 0.3802 |
| 4 | 24 | 2238 | 27.08% | 0.7661 | 0.5809 | 0.8346 | 0.7178 | 0.4203 | 0.6067 |
| **mean ± std** | — | — | **27.12%** | **0.6932 ± 0.0781** | **0.5411 ± 0.1359** | **0.7393 ± 0.0944** | **0.8186 ± 0.0905** | **0.3349 ± 0.0547** | **0.4806 ± 0.0887** |

## So với K-fold cũ (bị bug trộn nhiễu 2× + không phân tầng)

| Chỉ số | K-fold cũ | K-fold sạch + phân tầng | Thay đổi |
|---|---|---|---|
| Wheeze AUC | 0.6283 ± 0.0898 (0.516–0.715) | **0.6932 ± 0.0781 (0.617–0.783)** | **+0.0649** |
| Wheeze recall | 0.3340 ± 0.0955 | **0.5411 ± 0.1359** | **+0.2071** |
| Recall @.1665 | 0.6808 ± 0.3769 (0.032–0.996) | **0.8186 ± 0.0905 (0.718–0.909)** | std giảm **4.2×** |
| Precision @.1665 | 0.3694 ± 0.2609 (0.051–0.684) | **0.3349 ± 0.0547 (0.287–0.420)** | std giảm **4.8×** |
| Precision @.3132 | 0.2599 ± 0.2531 (0.000–0.636) | **0.4806 ± 0.0887 (0.380–0.607)** | **+0.2207**, std giảm **2.9×** |

## Kết luận

1. **Hiệu năng thật trên ICBHI sạch là `AUC = 0.693 ± 0.078`** (dao động `0.617–0.783`),
   cao hơn đáng kể so với ước lượng cũ `0.628 ± 0.090` do không còn test bị trộn nhiễu 2×.
2. **Giải thích được con số `0.785` của v9:** nằm đúng đỉnh phân bố split bệnh nhân
   (`fold 0 = 0.7826`, `fold 4 = 0.7661`), còn split đơn của v11 (`0.646`, chỉ 13.5% wheeze)
   rơi vào nhóm split khó (`fold 2/3 = 0.617–0.622`).
3. **Platt calibration ổn định hơn rất nhiều so với báo cáo cũ:** `precision @.1665`
   nằm gọn trong `0.287–0.420` (std `0.055`), `precision @.3132` đạt `0.481 ± 0.089`
   (`0.380–0.607`), `recall @.1665` đạt `0.819 ± 0.091`. Độ bất ổn `0.051–0.684` trước đây
   phần lớn là lỗi phương pháp k-fold cũ.
