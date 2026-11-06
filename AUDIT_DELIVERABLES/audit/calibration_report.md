# Hiệu chuẩn xác suất (calibration) — v9

Ngày kiểm toán: 2026-11-06. Trên `pc = sigmoid(A·logit(p_wheeze)+B)` (đúng như firmware dùng),
bins 15.

## 1. Chỉ số

| Tập | n | tỉ lệ wheeze | trung bình p | **ECE** |
|---|---|---|---|---|
| val ICBHI | 942 | 0.315 | 0.315 | **0.0254** (thô 0.0643) |
| test ICBHI | 2 628 | 0.436 | 0.369 | **0.0840** |

Platt fit trên val **đúng chỗ**: trên val, trung bình dự đoán = tần suất thực (0.315 = 0.315).
Trên test, mô hình **đánh giá thấp hệ thống** (0.369 vs 0.436 thực) ⇒ chênh lệch tỉ lệ wheeze
giữa val và test (0.315 → 0.436) là nguyên nhân chính của ECE xấu đi.

## 2. Bảng độ tin cậy trên test (test reliability)

| bin | n | p trung bình | tần suất thực |
|---|---|---|---|
| 0.00–0.07 | 448 | 0.037 | **0.181** |
| 0.07–0.13 | 402 | 0.097 | **0.224** |
| 0.13–0.20 | 256 | 0.166 | 0.246 |
| 0.20–0.27 | 195 | 0.232 | 0.318 |
| 0.27–0.33 | 160 | 0.299 | 0.388 |
| 0.33–0.40 | 127 | 0.365 | 0.394 |
| 0.40–0.47 | 115 | 0.432 | 0.487 |
| 0.47–0.53 | 123 | 0.497 | 0.577 |
| 0.53–0.60 | 121 | 0.568 | 0.529 |
| 0.60–0.67 | 107 | 0.630 | 0.598 |
| 0.67–0.73 | 112 | 0.699 | 0.580 |
| 0.73–0.80 | 107 | 0.765 | 0.776 |
| 0.80–0.87 | 100 | 0.833 | 0.830 |
| 0.87–0.93 | 100 | 0.903 | 0.970 |
| 0.93–1.00 | 155 | 0.970 | 1.000 |

**Đọc bảng**: vùng quan trọng nhất để báo động (`p ≥ 0.87`) hiệu chuẩn **tốt** (0.903 → 0.970;
0.970 → 1.000). Vùng nguy hiểm là **vùng thấp**: p ≈ 0.04 nhưng thực tế 18 % là wheeze — tức
trên test, "p thấp" **không** có nghĩa là "chắc chắn bình thường". Điều này khớp với FPR cao
(0.1646) và với việc 75 % FP đến từ 5 phiên ghi.
**Hệ quả an toàn**: không được diễn đạt "p < 0.1 → bình thường, yên tâm"; chỉ được nói
"không có bằng chứng âm thanh của wheeze trong cửa sổ này".

## 3. Con số 0.1486 → 0.0262 trong báo cáo cũ
Đó là ECE **trước/sau Platt của v8.3** (`trainV8.3/calibration_v83.json`), **không phải v9**.
Với v9, giá trị đúng là 0.0643 → 0.0254 trên val, và 0.0840 trên test. Đã ghi vào
`THAY_DOI_SO_VOI_BAO_CAO_CU.md`.

## 4. Hạn chế
- ECE phụ thuộc số bin; đã dùng 15 bins cố định cho mọi tập.
- Bootstrap 40 lần trên val (resample cặp (p, y) cùng chỉ số, seed 20261106) cho ECE trung bình 0.0437 ± SD 0.008 (so với 0.0254 điểm) ⇒ ECE trên 942 cửa sổ
  **bị chệch xuống**, con số thật nằm quanh 0.03–0.05.
- Không có hiệu chuẩn lại trên "domain board" (69 cửa sổ, không có wheeze) → không thể.


## Sinh lại bằng

```
/home/nht/.venv-ai/bin/python bin/audit/calibration.py
```

→ `AUDIT_DELIVERABLES/evidence/calibration_v9.json` (ECE, Brier, bảng reliability 15 bin từng tập).
Lưu ý: Platt fit trên val nên ECE val là **in-sample**; ECE test (0.0840) là con số phải báo cáo.
