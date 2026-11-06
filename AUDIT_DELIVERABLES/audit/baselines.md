# Baseline so sánh — Asthma AIoT v9

Ngày kiểm toán: 2026-11-06. Script: `bin/audit/baselines.py` → `evidence/baselines.json`;
`bin/audit/head_correlation.py` → `evidence/head_correlation.json`.
Cùng split (`trainV9/features.npz`), cùng tập test ICBHI (2 628 cửa sổ, 1 146 wheeze).

| Baseline | AUROC val | AUROC test | Ghi chú |
|---|---|---|---|
| B0 hằng số (tiên nghiệm wheeze = 0.2089) | 0.500 | 0.500 | mức sàn |
| B1 softmax `p_wheeze` của chính v9 | 0.8784 | **0.7849** | không phải baseline độc lập |
| B2 logistic regression trên log 3 xác suất softmax | 0.8766 | **0.7844** | học 3 tham số; **không thua v9** |
| B3 logistic regression trên 8 đặc trưng mel (dB) | 0.8374 | **0.6160** | đặc trưng thủ công yếu hơn nhiều |
| v9 (đường firmware) | 0.8784 | **0.7849** | recall@confirm 0.5969, FPR 0.1646 |

## Kết luận có ý nghĩa khoa học

1. **B2 gần như trùng v9** (val 0.8766 vs 0.8784; test 0.7844 vs 0.7849) trong khi chỉ dùng
   3 con số do chính mạng sinh ra. Nói cách khác: khả năng phân biệt của v9 nằm ở **nhánh
   softmax 3 lớp**; nhánh sigmoid `p_wheeze` + Platt **không thêm khả năng phân biệt**, chỉ đổi
   *cách hiệu chuẩn* điểm.
2. Bằng chứng định lượng (`bin/audit/head_correlation.py` → `evidence/head_correlation.json`):
   Pearson(sigmoid, softmax-wheeze) = **0.9993** trên test ICBHI (0.9987 val; 0.9998 board);
   Spearman 0.9988. Hai đầu là **thông tin trùng lặp**, không phải hai nguồn bằng chứng.
   ⇒ Trong báo cáo/khi bảo vệ, không được trình bày "đầu wheeze riêng" như một nguồn thông tin độc
   lập; đóng góp thực của nó là *hiệu chuẩn ở đầu ra cuối*.
3. **B3 yếu hơn nhiều** (0.616) và với ngưỡng 0.5 chỉ đạt recall 2.4 % → đặc trưng thống kê đơn
   giản không thay được CNN trên phổ mel. Điều này biện minh cho hướng học sâu, đồng thời cho thấy
   mô hình phụ thuộc cấu trúc không-thời gian chi tiết chứ không chỉ "năng lượng hay băng tần".
4. Chênh lệch val→test ≈ 0.09 AUROC xuất hiện ở **mọi** phương pháp → khó khăn chính là chuyển
   miền/phân bố ca bệnh giữa các hồ sơ, không phải lựa chọn kiến trúc.

## Chưa làm được (ghi trong `blockers.md`)
- Baseline "cùng kiến trúc, bỏ nhánh wheeze" (retrain) cần TensorFlow + dữ liệu gốc
  SPRSound/CoughVID (không có trong repo).
- Nhãn ICBHI 4 lớp gốc (normal/crackle/wheeze/both) không có trong `features.npz`; cần dựng lại
  từ `Processed_Dataset` với nhãn crackle — ngoài phạm vi đợt này.
