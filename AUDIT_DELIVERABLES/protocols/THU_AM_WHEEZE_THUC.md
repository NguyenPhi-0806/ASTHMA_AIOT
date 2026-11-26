# Giao thức THU ÂM WHEEZE THỰC (phía thiết bị)

Mục đích: lấp lỗ hổng nghiêm trọng nhất của đề tài — **hiện không có bất kỳ mẫu wheeze thật nào được
ghi bằng chính thiết bị**, nên không có "recall wheeze trên board". Mọi kết luận về độ nhạy đều là
trên ICBHI (bệnh viện, ống nghe kỹ thuật số), không phải trên nguyên mẫu.

## 1. Ai được thu (rất quan trọng)
- **Ưu tiên bệnh nhân có wheeze được bác sĩ xác nhận** (đang nằm viện/khám), có chẩn đoán hen hoặc
  COPD, đang có triệu chứng khò khè khi nghe bằng ống nghe.
- **Thực hiện và xác nhận khò khè do nhân viên y tế**: bác sĩ/điều dưỡng nghe ống nghe tại chỗ,
  ghi 1 = có wheeze, 0 = không. **Đây là nhãn tham chiếu**, không phải nhãn do mô hình tạo.
- Người thuần khoẻ: ghi âm nền (thở bình thường) ở cùng phòng, cùng khoảng cách → mẫu âm.
- Nếu không có bệnh nhân: **DỪNG**, chỉ thu mẫu âm + mẫu "giả wheeze" bằng loa (ghi rõ là giả).
  Không được gán nhãn wheeze cho người khoẻ.

## 2. Cách thu
- 3 phiên khác nhau, cách nhau ≥ 1 ngày, cùng một người (để thấy được sự khác biệt giữa các phiên).
- Mỗi phiên: ≥ 5 lần thở sâu; mỗi lần bấm CHECK (5 s). Đồng thời **ghi song song** bằng:
  - thiết bị (INMP441, cố định khoảng cách 5 cm trước miệng, không chạm môi);
  - một bản ghi độc lập (điện thoại/recorder) để đối chiếu nếu thiết bị mất mẫu.
- Vị trí mic: 5 cm dưới cằm, lệch 30° so với trục miệng (tránh tiếng thở trực tiếp và tiếng gió).
- Ghi lại: nhiệt độ phòng, khoảng nền ồn, khoảng cách, thời gian, người ghi, người xác nhận nhãn.
- Ghi âm 5 s/lần là **rất ngắn** cho chu kỳ thở; nếu có thể nâng lên 10 s (thay `AI_TOTAL_SAMPLES`)
  thì tốt hơn — nhưng phải ghi rõ "cấu hình khác bản build" và **không** dùng số của cấu hình đó
  để kết luận cho bản build hiện tại.

## 3. Cách gán nhãn
- Mỗi lần ghi: 1 trong 3 nhãn, do **2 người độc lập** nghe bản ghi tham chiếu: `wheeze`, `không wheeze`,
  `không xác định`. Bất đồng → `không xác định` (loại khỏi mẫu số).
- Không dùng đầu ra của mô hình để định nhãn. Không nghe lại bằng loa điện thoại/loa ngoài để phán
  đoán wheeze (đã đo: loa máy mất năng lượng 1–2 kHz **14.5×** — xem `Docs_NCKH/KIEM_CHUNG_NHAN_P104.md`).

## 4. Cỡ mẫu tối thiểu
| | Số mẫu tối thiểu | Lý do |
|---|---|---|
| Người bệnh có wheeze | ≥ 10 người × 5 lần = 50 | để có ước lượng CI hẹp dưới ~±0.15 cho recall |
| Người khoẻ (âm) | ≥ 10 người × 5 lần = 50 | để ước lượng FPR **theo người**, không phải theo cửa sổ |
Ưu tiên dùng CI theo cụm người (bin/fpr_patient_ci.py) chứ không dùng CI theo cửa sổ.

## 5. Lưu trữ
```
data_wheeze_2026/
  P001/
    2026-11-10/sess1_ck01.wav    (ghi từ thiết bị, PCM16 16 kHz, mono)
    2026-11-10/sess1_ref01.m4a   (bản ghi tham chiếu)
  labels.csv
    file,label(n/w/u),label_source,annotator1,annotator2,session,room,dist_cm,time
```
- `labels.csv` phải có cột **nguồn nhãn** (bác sĩ / ống nghe / người khoẻ).
- Không đưa mẫu thật vào `trainV9/features.npz` cho đến khi tách được tập test riêng.

## 6. Phân tích
1. Chuyển WAV thật qua **đúng** pipeline C++ (không qua loa): `tools/dsp_parity/golden_dump` + TFLM
   (`bin/audit/replay_board_summary.py` cùng cách làm).
2. Tính recall/FPR theo **người** (không phải theo cửa sổ) + CI cụm.
3. Nếu recall < ngưỡng chấp nhận được thì kết luận **nguyên mẫu chưa dùng được cho sàng lọc** —
   đây vẫn là kết quả khoa học hợp lệ và phải báo cáo.

## 7. Đạo đức và pháp lý
- Cần giải thích rõ: đây là **nguyên mẫu nghiên cứu hỗ trợ phân tích âm thanh hô hấp**, **không
  phải** thiết bị chẩn đoán; kết quả không thay thế thăm khám.
- Có phiếu đồng ý thu thập dữ liệu âm thanh; nói rõ lưu trữ cục bộ, mã hoá người (P001…).
- Không thu ở nơi công cộng có thể ghi được người khác khi chưa có sự đồng ý.
