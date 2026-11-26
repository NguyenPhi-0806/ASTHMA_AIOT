# A/B ablation SPRsound — cùng split, cùng pipeline

Chạy ngày 19/11/2026 trên Colab T4 (`trainab2`), script `retrain_ab_colab.sh`,
cùng một tarball `retrain_ab.tar.gz` (6044 file ICBHI + 1949 file SPRSound),
cùng seed 42, 40 epoch / patience 8.

| Nhánh | Tag | `V11_DROP_SPR` | Output |
|---|---|---|---|
| A — giữ SPRsound | `v9same` | 0 | `trainV9same/` |
| B — bỏ SPRsound | `v11same` | 1 | `trainV11same/` |

## Kiểm tra split

```
SPLIT_HASH v9same  795886c19817c241 n_patient=24 n_sample=2028
SPLIT_HASH v11same 795886c19817c241 n_patient=24 n_sample=2028
```

Hai nhánh dùng **đúng cùng 24 bệnh nhân / 2028 mẫu test**. Đây là điều kiện
cần để so sánh; các lần chạy trước (v10 vs v11) không thoả vì khác dataset/split.

## Kết quả test ICBHI

| Chỉ số | Keep (A) | Drop (B) | Δ (B−A) |
|---|---|---|---|
| Wheeze AUC | 0.6479 | 0.6461 | −0.0018 |
| Recall @ T0.1665 | 0.3736 | 0.4359 | +0.0623 |
| Precision @ T0.1665 | 0.2394 | 0.2164 | −0.0230 |
| Recall @ T0.3132 | 0.2198 | 0.2454 | +0.0256 |
| Precision @ T0.3132 | 0.4380 | 0.3252 | −0.1128 |
| Wheeze recall | 0.2454 | 0.2454 | 0 |
| Normal recall | 0.9373 | 0.9162 | −0.0211 |

Các nguồn khác: CoughVID cough recall 0.9192 → 0.8889; board normal recall
0.6765 → 0.7353. Platt: A `[0.4653, −0.9654]`, B `[0.6322, −0.8023]`.

## Kết luận

Bỏ SPRsound **không cải thiện cũng không làm xấu đáng kể** hiệu năng trên test
ICBHI: AUC gần như y hệt (−0.0018), wheeze recall y hệt. Ở ngưỡng thấp T0.1665
nhánh bỏ có recall cao hơn nhưng precision thấp hơn — tráo đổi ngưỡng, không
phải cải tiến mô hình. Ngưỡng cao T0.3132 precision giảm rõ (−0.113), nên nếu
chọn v11 thì nên calibrate lại ngưỡng.

Cú tụt AUC 0.832 → 0.646 từng thấy khi so v10 với v11 là do **đổi tập dữ liệu
và cách split**, không phải do bỏ SPRSound. Kết luận cũ cần được rút lại.

## File

- `v9same_metrics.json`, `v11same_metrics.json`, `asthma_<tag>_f32.tflite`
- Script: `../retrain_ab_colab.sh`, `../bin/compare_ab_metrics.py`
- Dashboard theo dõi: `../tools/colab_monitor/`
