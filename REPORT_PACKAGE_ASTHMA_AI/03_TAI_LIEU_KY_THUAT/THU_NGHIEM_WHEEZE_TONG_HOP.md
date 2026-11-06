# KẾT QUẢ THỬ WHEEZE TỔNG HỢP — một phát hiện phải kể

Ngày: 2026-11-06. Người thực hiện: trợ lý. Chưa đưa vào báo cáo nộp.

---

## 1. Tôi đã thử cái gì, vì sao

Sau khi kết luận "không kiểm chứng được nhãn bằng tai", việc duy nhất còn lại để đánh giá
model là **có wheeze thật thu bằng INMP441** — mà hiện chưa thu được. Tôi thử một hướng
thay thế: **tổng hợp wheeze bằng tín hiệu sin có dao động tần số trong dải 420/560/690 Hz**,
trộn với nhiễu hồng lọc dải thở, rồi cho model dự đoán.

Ý tưởng: wheeze về bản chất là âm thanh **gần tuần hoàn, tần số cố định** — nếu model đã học
đúng đặc trưng âm học của wheeze thì phải nhận ra.

---

## 2. Kết quả

| File | Loại | f0 | p_wheeze (sau Platt) | Vượt T_CONFIRM 0,465? |
|---|---|---|---|---|
| 01.wav | wheeze tổng hợp | 420 Hz | **0,043** | không |
| 02.wav | wheeze tổng hợp | 560 Hz | **0,000** | không |
| 03.wav | wheeze tổng hợp | 690 Hz | **0,022** | không |
| 04.wav | normal (chỉ nhiễu thở) | — | 0,006 | không |
| 05.wav | normal | — | 0,006 | không |
| 06.wav | normal | — | 0,006 | không |

**0/3 wheeze tổng hợp được phát hiện.** Đối chứng: cùng đoạn mã, cùng model, chạy trên clip
ICBHI thật `03_pat107` cho **p = 0,954** → mã chạy đúng, không phải lỗi nạp dữ liệu.

---

## 3. Nguyên nhân: wheeze trong ICBHI không phải sin sạch

Đo phổ hai tín hiệu:

| | 3 đỉnh mạnh nhất (Hz) | Năng lượng ở đỉnh | mean/std mel (dB) |
|---|---|---|---|
| Wheeze ICBHI thật (p107) | 215 / 218 / 219 | 0,05% tổng | −53,7 / 14,1 |
| Wheeze tổng hợp (420 Hz) | 412 / 412 / 415 | 0,25% tổng | −24,2 / 7,6 |

Phân bố năng lượng theo dải mel (bin 0 = 100 Hz, bin 63 = 2000 Hz):

- **ICBHI thật**: 18,6% ở bin 0–7 (100–340 Hz), rồi giảm mạnh — 1,1% / 0,2% / 0,1% / 0
- **Tổng hợp**: 0 ở bin 0–7, năng lượng dàn đều 0,3–0,9% suốt dải

Hai khác biệt then chốt:

1. **Wheeze thật trong ICBHI gần như toàn bộ năng lượng nằm ở 100–350 Hz** — không phải
   dải 500–1500 Hz mà ta hay tưởng. Hài bạc cao hầu như biến mất (0,1–0,2%).
2. **Wheeze tổng hợp của tôi "quá sạch"** — phổ bằng phẳng, độ tương phản thấp (std 7,6 dB
   so với 14,1 dB), trong khi wheeze thật có độ tương phản cao giữa dải wheeze và nền.

Nói cách khác: **tôi tổng hợp sai loại tín hiệu**. Wheeze thật trong ICBHI không phải sin
điều tần sạch mà là tín hiệu có cấu trúc phổ tập trung ở dải trầm với điều biến biên độ mạnh.

---

## 4. Điều này nghĩa là gì — và KHÔNG nghĩa là gì

### Không được viết
- ❌ "Model không nhận ra wheeze" — chỉ chứng minh model không nhận **sin 420–690 Hz sạch**,
  là tín hiệu tôi tạo ra, không phải wheeze thật.
- ❌ "Model thất bại trên dữ liệu tự thu" — chưa thu được dữ liệu nào.

### Có thể viết (nếu muốn dùng làm hạn chế)
- ⚠️ Model **không bất biến với một dạng wheeze đơn giản hóa** (sin điều tần 420–690 Hz,
  phổ bằng phẳng). Đây là một dạng overfitting vào đặc trưng phổ của ICBHI; nhưng chưa đủ
  cơ sở để nói rộng hơn.

### Giá trị thật của thí nghiệm này

1. **Cảnh báo trước cho bạn**: nếu sau này ai đó bảo "cứ tổng hợp wheeze bằng sin để test",
   câu trả lời là **không dùng được** — model sẽ nói "không".
2. **Củng cố kết luận p104**: wheeze ICBHI thật nằm ở 100–350 Hz. Litt3200 là ống nghe điện
   tử có đặc tuyến thường tốt ở dải trầm... nhưng đo được wheeze p104 chỉ còn 0,84% năng lượng
   ở 1–2 kHz. Kết hợp hai điều: wheeze ICBHI vốn đã nghèo hài, Litt3200 lại làm nghèo thêm.
3. **Làm rõ một điểm hay bị hiểu sai**: khi báo cáo nói "lọc 100–2000 Hz", phần lớn thông tin
   wheeze thực tế chỉ nằm trong 100–500 Hz.

---

## 5. Nếu muốn thử tiếp (chưa làm)

Hướng tổng hợp đúng hơn sẽ phải tái tạo:
- Nền thở có điều biến biên độ theo nhịp hô hấp (0,2–0,5 Hz)
- Wheeze tập trung 100–500 Hz với điều biến biên độ mạnh
- Nhiễu ống nghe/stethoscope đặc trưng

Nhưng **tôi khuyên không làm**: dù tổng hợp khéo đến đâu, kết quả cũng không trả lời được câu
"thiết bị có dùng được trong thực tế không" — câu đó chỉ có **wheeze thật thu bằng INMP441**
mới trả lời được. Đừng đầu tư thêm vào tín hiệu nhân tạo.
