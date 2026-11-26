# Chẩn đoán sau A/B — vì sao mô hình còn yếu

Dữ liệu: `colab_result_v11/features.npz` (19.689 cửa sổ), model
`asthma_v11_f32.tflite`, calibrate chạy trên Colab `calibx` (T4), không train lại.

## 1. Không có rò rỉ bệnh nhân

| Nguồn | train | val | test | overlap train↔test |
|---|---|---|---|---|
| ICBHI | 76 | 18 | 24 | 0 |
| board | 260 | 0 | 65 | 0 |
| CoughVID | 220 | 51 | 68 | 0 |

Split patient-disjoint đúng. Các con số thấp là thật, không phải artefact.

## 2. Board: không có wheeze, và lỗi là normal→cough

Board chỉ có 2 lớp: normal (280) và cough (327), **không có mẫu wheeze nào**.
Confusion trên 69 mẫu test (softmax head):

```
normal→normal 25 | normal→cough 9 | cough→normal 3 | cough→cough 31 | cough→wheeze 1
```

9 ca `normal_recall` hụt đều là **normal bị đoán thành cough**, với
`p_wheeze` từ 0.0002 đến 0.0026 — tức **không tạo báo động wheeze giả**.
Đây là lỗi phân lớp phụ, không phải blocker an toàn như tưởng ban đầu.

Nguyên nhân domain gap: phổ board normal "phẳng" hơn ICBHI
(max frame energy 0.426 so với 0.746; mean 0.402 so với 0.618), dù đã
normalize per-file. Board chỉ chiếm 607/19.689 ≈ 3% dữ liệu train.

## 3. Calibrate ngưỡng không cứu được precision

Quét ngưỡng trên **val**, chọn theo precision ≥ 0.35:

| | T | recall | precision |
|---|---|---|---|
| val (chọn) | 0.16 | 0.7256 | 0.3578 |
| test (áp dụng) | 0.16 | 0.4542 | **0.2160** |
| test ngưỡng cũ | 0.1665 | 0.4359 | 0.2164 |
| test ngưỡng cũ | 0.3132 | 0.2454 | 0.3252 |

Precision rơi từ 0.358 (val) xuống 0.216 (test) ở cùng một ngưỡng →
**lệch phân bố giữa các bệnh nhân**, không phải lỗi chọn ngưỡng.
Đổi ngưỡng chỉ tráo recall/precision, không tăng chất lượng mô hình.

## 4. Bốn bệnh nhân bị bỏ sót hoàn toàn

Ở T=0.16, recall wheeze = 0 với `p103` (6 mẫu), `p117` (21), `p161` (18),
`p170` (15). Đặc trưng của p103/p117/p170 vẫn nằm trong phân bố chung
(mean 0.62/0.63/0.58 so với 0.595 toàn bộ) → mô hình không học được hình thái
wheeze của các bệnh nhân này. Riêng `p195` khác biệt rõ về âm học
(mean 0.228, max frame 0.502) — nhiều khả năng khác thiết bị thu hoặc wheeze rất nhỏ.

## 5. Việc nên làm tiếp (theo thứ tự tác động)

1. **Mở rộng board bằng replay, không thu wheeze thật** (không có nguồn wheeze
   bệnh nhân). Dùng `replay_clips/` (41 clip wheeze ICBHI) phát qua loa → mic
   ESP32, thêm biến thể gain như `phone_test/` đã làm, để có wheeze miền thiết bị.
2. ~~Cross-validation theo bệnh nhân~~ **đã chạy 5 fold**: AUC 0.628 ± 0.090
   (0.516–0.715), precision @.1665 dao động 0.051–0.684. Xác nhận vấn đề là
   tổng quát hoá giữa bệnh nhân; mọi so sánh < 0.1 AUC trên split đơn vô nghĩa.
   Xem `../colab_kfold_result/KFOLD_REPORT.md`.
3. ~~A/B `V10_BOARD_REPEAT`~~ **đã chạy, giả thuyết bị bác bỏ**: repeat 8 làm
   AUC ICBHI 0.646 → 0.561 và board normal_recall 0.735 → 0.677. Giữ repeat 2.
   Xem `../colab_board_result/BOARD_REPORT.md`.
4. **Kiểm tra p195 và các ca 0-recall** bằng nghe lại audio gốc, xác nhận
   nhãn và thiết bị thu trước khi đổ lỗi cho mô hình.
5. Chỉ sau khi (1)–(3) cải thiện mới quay lại QAT INT8 và nạp firmware.

## File

- `calibration_v11.json` — sweep val đầy đủ, confusion board, recall theo bệnh nhân.
- Script: `../tools/calibrate_threshold.py` (chạy Colab, không train lại).
