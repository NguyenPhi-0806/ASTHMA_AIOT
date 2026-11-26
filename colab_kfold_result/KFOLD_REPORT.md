# K-fold theo bệnh nhân (5 fold) — ICBHI

Chạy 19/11/2026 trên Colab T4 (`kfold1`), script `tools/train_kfold_patient.py`.
Tái dùng `train()` gốc của `train_v9_clean.py`, **không trích lại feature** —
chỉ gán lại split ICBHI theo fold. Board/CoughVID giữ nguyên split gốc.
118 bệnh nhân ICBHI chia 5 fold (~24 bệnh nhân/fold), seed 42, 40 epoch/patience 8,
`V10_BOARD_REPEAT=2`, bỏ SPRsound.

## Kết quả từng fold (test ICBHI)

| Fold | AUC | wheeze recall | normal recall | recall @.1665 | precision @.1665 | precision @.3132 |
|---|---|---|---|---|---|---|
| 0 | 0.6730 | 0.1958 | 0.9269 | 0.7428 | 0.5895 | 0.6363 |
| 1 | 0.7150 | 0.3712 | 0.9727 | 0.8747 | 0.2478 | 0.3107 |
| 2 | 0.5488 | 0.2764 | 0.8645 | 0.0317 | 0.6835 | 0.0000 |
| 3 | 0.5156 | 0.4203 | 0.5910 | 0.7585 | 0.0508 | 0.0529 |
| 4 | 0.6891 | 0.4065 | 0.8237 | 0.9962 | 0.2755 | 0.2996 |
| **mean ± std** | **0.6283 ± 0.0898** | 0.3340 ± 0.0955 | 0.8358 ± 0.1483 | 0.6808 ± 0.3769 | 0.3694 ± 0.2609 | 0.2599 ± 0.2531 |

## Đọc kết quả

1. **AUC trung bình 0.628, dao động 0.516–0.715.** Con số 0.646 của split đơn
   nằm giữa phân bố này — không phải ngoại lệ, nhưng cũng không phải ước lượng
   đáng tin. Sai số chuẩn ~0.09 nghĩa là mọi so sánh chênh lệch < 0.1 AUC giữa
   các cấu hình đều **không có ý nghĩa** trên một split đơn.

2. **Precision cực kỳ bất ổn**: @.1665 từ 0.051 (fold 3) đến 0.684 (fold 2);
   @.3132 từ 0.000 đến 0.636. Fold 2 gần như không gắn cờ (recall 0.032) nên
   precision cao giả tạo; fold 3 gắn cờ tràn lan nên precision sụp.
   → Platt calibrate trên một tập val **không chuyển giao được** sang bệnh nhân
   khác. Đây chính là lý do val_precision 0.358 nhưng test chỉ 0.216.

3. **normal_recall fold 3 = 0.591** — gần 41% cửa sổ bình thường bị đoán sai.
   Rủi ro báo động giả tập trung ở một số nhóm bệnh nhân, không rải đều.

## Kết luận

Vấn đề cốt lõi là **tổng quát hoá giữa bệnh nhân**, không phải ngưỡng hay
trọng số board. Hai hệ quả thực tế:

- Mọi báo cáo hiệu năng từ đây phải kèm **mean ± std qua k-fold**, không dùng
  một con số test đơn lẻ.
- Calibrate ngưỡng phải làm **theo fold / theo bệnh nhân** hoặc dùng ngưỡng
  bảo thủ chung cuộc, và phải chấp nhận precision thấp ở một số nhóm.

Hướng cải thiện còn lại (theo tác động): thêm dữ liệu wheeze miền thiết bị bằng
replay (`replay_clips/`, `phone_test/`), chuẩn hoá miền thiết bị, và xem lại
nhãn các bệnh nhân khó (`p195`, nhóm recall 0). Chưa nên vội QAT INT8.

## File

- `fold0..4_metrics.json`, `kfold_summary.json`
- Script: `../tools/train_kfold_patient.py`
