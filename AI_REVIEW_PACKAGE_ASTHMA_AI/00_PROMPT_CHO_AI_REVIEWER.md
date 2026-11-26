# PROMPT DÀNH CHO AI REVIEWER & CHUYÊN GIA PHÂN TÍCH

> **Dành cho bạn (AI Reviewer / Chuyên gia TinyML & Bioacoustics):**
> Bạn đang đóng vai trò là một **Chuyên gia Cấp cao về TinyML, Xử lý Tín hiệu Âm thanh Sinh học (Bioacoustics) và Edge AI**.
> Bạn được cung cấp toàn bộ tài liệu, dữ liệu phân tích, cấu trúc dữ liệu, mã nguồn và kết quả đo đạc thực tế của đề tài nghiên cứu khoa học: **"Hệ thống Edge AIoT phát hiện tiếng thở khò khè (Wheeze) và tiếng ho (Cough) trên vi điều khiển ESP32-S3"**.

---

## 1. BỐI CẢNH DỰ ÁN & RÀNG BUỘC PHẦN CỨNG (TINYML)

1. **Phần cứng triển khai:** Vi điều khiển **ESP32-S3** (Xtensa dual-core @ 240MHz, 512KB SRAM, 8MB PSRAM, 16MB Flash) kết hợp micro I2S MEMS **INMP441** (thu âm không khí, sample rate 16 kHz).
2. **Khuôn khổ mô hình:** Chạy on-device bằng **TensorFlow Lite for Microcontrollers (TFLM)**. Toàn bộ tiền xử lý DSP (Lọc dải, Mel spectrogram) và suy luận mô hình diễn ra 100% trên chip, không gửi audio lên Cloud.
3. **Mục tiêu phân loại:** 3 lớp âm thanh hô hấp:
   - `0`: **Normal** (Thở bình thường / Yên tĩnh)
   - `1`: **Cough** (Tiếng ho)
   - `2`: **Wheeze** (Tiếng thở rít, khò khè hen suyễn)
4. **Kiến trúc mô hình hiện tại (v9):** DS-CNN (Depthwise Separable CNN, 4 blocks: 16→32→64→96), GAP, Dense 128, gồm 2 đầu ra:
   - Head 1: Softmax 3 lớp (`output_softmax`, [1, 3])
   - Head 2: Sigmoid wheeze (`output_wheeze`, [1, 1])
   - Kích thước: **23,709 tham số (~92.6 KB weights)**. File `.tflite` float32 nặng **104,124 bytes**.
   - Thời gian chạy trên ESP32-S3: **~1.6 giây / cửa sổ 5 giây** (chưa tính DSP ~820ms).
5. **Cơ chế ra quyết định trên Firmware:**
   - **Chế độ CHECK (Chủ động đo):** Ghi âm 10 giây (160,000 mẫu), trích xuất 3 cửa sổ trượt (bước 2.5s), tính xác suất và lấy **TRUNG VỊ (Median)** của 3 cửa sổ để so sánh với ngưỡng `T_ALERT = 0.1665` và `T_CONFIRM = 0.3132`. Tổng thời gian đo và phân tích mất ~26 giây.
   - **Chế độ MONITOR (Thụ động theo dõi):** Dùng RMS VAD (ngưỡng 0.006) kích hoạt capture 5s, áp dụng Debounce $K/N = 2/3$ cửa sổ liên tiếp, Cooldown 30s giữa các lần cảnh báo.

---

## 2. KẾT QUẢ THỰC NGHIỆM ĐÃ ĐO ĐƯỢC (MODEL v9 ĐANG DEPLOY)

| Môi trường / Nguồn dữ liệu | Kết quả đo đạc thực tế | Đánh giá |
|---|---|---|
| **Board thật (ESP32-S3 + INMP441)** | **325 file test thực tế (148 normal + 177 cough): 0/325 báo nhầm wheeze.** Tỷ lệ báo nhầm 0.0%. Xác suất Wheeze cao nhất chỉ 0.0964 (cách xa T_ALERT = 0.1665). | ✅ Xuất sắc trên thiết bị mục tiêu |
| **Bệnh viện ICBHI 2017 (Test tách bệnh nhân độc lập)** | **2,628 cửa sổ test (89 bệnh nhân độc lập):** AUC = 0.785, Recall Wheeze @ T_CONFIRM = 70.5%, Precision = 66.4%. Tuy nhiên, **27.6% ca Normal bị báo nhầm Wheeze**. | ⚠️ Khá, nhưng dương tính giả trên dữ liệu lâm sàng còn cao |
| **SPRSound (Ống nghe điện tử, 8 kHz)** | **96 file test độc lập: AUC = 0.552 (ngang đoán ngẫu nhiên).** FPR lên tới 59.0%. | ❌ Thất bại hoàn toàn do Domain Shift |
| **CoughVID (Micro điện thoại)** | Báo nhầm Wheeze trên tiếng ho: 17%. | ⚠️ Lệch phân bố phổ do điện thoại lọc cao tần và nén động |
| **Tín hiệu nhân tạo (Nhiễu, Sine, Gió)** | Im lặng (0.01%), Nhiễu trắng (0.09%), Nhiễu hồng (0.07%), Sine 100Hz-3kHz (< 5.2%), Tiếng gió (2.98%). Không bị ảo giác. | ✅ Khắc phục triệt để lỗi của v8.3 |
| **Tiếng nói người (Speech)** | **Tiếng nói người kích hoạt nhầm Wheeze lên tới ~87.4%!** | ❌ Vấn đề nghiêm trọng trong đời thực |
| **Hiệu chuẩn xác suất (Platt Scaling)** | ECE trên Validation: 0.0281 (rất tốt). ECE trên Test độc lập: 0.0771 (tăng gấp 2.7 lần). | ⚠️ Platt bị overfit vào tập Validation |

---

## 3. CÁC THỬ NGHIỆM ĐÃ LÀM VÀ THẤT BẠI (ĐỪNG ĐỀ XUẤT LẠI NẾU KHÔNG CÓ CẢI TIẾN MỚI)

1. **Thử nghiệm v10 (Gộp thêm SPRSound + CoughVID vào train):** Đã thử 5 cấu hình (thay đổi số lượng normal 3k, 6k, 10k, đổi lặp, bỏ bớt tập). **Kết quả:** Không cấu hình nào tốt hơn v9! Nghiêm trọng hơn, mô hình mất khả năng bất biến trên Board (báo nhầm trên Board từ 0/325 vọt lên 11/72 hoặc 24/72).
2. **Cổng lọc phổ DSP (Spectral Gating, Band Ratio, Spectral Flatness):** Đã thử chặn tín hiệu lệch phổ trước khi vào AI. Kết quả chặn nhầm 30-90% tiếng ho thật và bỏ sót wheeze lâm sàng.
3. **Thêm lớp thứ 4 `other_abnormal` (crackle, rhonchi - bản v8.2):** 80% trường hợp dự đoán `other_abnormal` thực chất là Normal, làm Normal recall sụp xuống 44.1%.
4. **Post-Training Quantization (PTQ) INT8:** Suy giảm độ chính xác từ 11% đến 17% do mô hình có các lớp SeparableConv nhạy cảm và phân bố trọng số khó ép dải động.

---

## 4. NHIỆM VỤ CỦA BẠN (CÁC CÂU HỎI TRỌNG TÂM CẦN GIẢI QUYẾT)

Xin hãy nghiên cứu các tài liệu đính kèm trong thư mục này và cung cấp bài đánh giá chuyên sâu, khách quan, kèm các giải pháp kỹ thuật cụ thể theo các câu hỏi sau:

### Câu hỏi 1: Vấn đề Bất đối xứng Dữ liệu & Domain Entanglement
Trong tập dữ liệu hiện tại:
- Lớp **Wheeze** chỉ có từ ống nghe lâm sàng ICBHI (đặt sát ngực).
- Lớp **Cough** chỉ có từ micro Board và CoughVID.
- Lớp **Normal** có từ cả hai.
- Thiết bị thật (Board) **chưa từng có một mẫu Wheeze thật nào được ghi lại**!
👉 **Hỏi:** Mô hình có đang học "âm sắc của ống nghe bệnh viện = Wheeze" và "âm sắc của micro phòng = Cough" không? Làm thế nào để giải quyết triệt để sự ràng buộc miền (Domain Confounding) này khi nhóm nghiên cứu không có điều kiện tiếp cận bệnh nhân hen thực tế để thu âm trên mạch?

### Câu hỏi 2: Giải pháp cho vấn đề Tiếng nói người (Human Speech kích hoạt 87.4%)
Tiếng người nói (với các formant nguyên âm và tính tuần hoàn/harmonic) đang bị mô hình nhận diện nhầm là Wheeze.
👉 **Hỏi:** Trong giới hạn tài nguyên khắt khe của ESP32-S3 (SRAM 512KB, thời gian suy luận < 2s):
- Nên xử lý bằng DSP (Zero Crossing Rate, Harmonic-to-Noise Ratio, Pitch Tracking, Spectral Flatness)?
- Hay nên thêm lớp thứ 4 "Speech/Voice" vào mô hình deep learning?
- Hay xây dựng một bộ tiền phân loại (Tiny VAD / Speech Classifier) siêu nhẹ (dưới 5k tham số)?

### Câu hỏi 3: Thu hẹp khoảng cách miền âm học (Acoustic Domain Gap)
Micro INMP441 ghi âm trường tự do (Free-field air mic, dải trầm nhiều gió phòng), trong khi ICBHI là ống nghe áp ngực (Chest-piece acoustic coupler), còn SPRSound là ống nghe điện tử 8 kHz.
👉 **Hỏi:** Có kỹ thuật thích nghi miền (Domain Adaptation), chuẩn hóa phổ (Spectral Whitening / Equalization / PCEN), hoặc Augmentation âm học nào giúp mô hình học được đặc trưng bệnh lý độc lập với thiết bị thu không?

### Câu hỏi 4: Tổng hợp dữ liệu Wheeze nhân tạo (Synthetic Data Generation)
Vì không thể thu wheeze thật trên Board, liệu có thể dùng các phương pháp:
- Ghép Wheeze từ ICBHI vào nền phòng thu bởi Board (Acoustic Scene Mixing)?
- Mô hình hóa toán học Wheeze (Wheeze là các dải sin đơn hoặc đa âm từ 100-1000Hz kéo dài >100ms) để tổng hợp dữ liệu?
- Dùng Audio Diffusion / GAN để chuyển đổi kiểu âm học (Audio Domain Translation: Stethoscope Wheeze $\rightarrow$ Room Mic Wheeze)?

### Câu hỏi 5: Lượng tử hóa INT8 (Quantization-Aware Training - QAT) & Tối ưu hóa Tốc độ
Hiện tại chế độ CHECK mất ~26 giây (3 cửa sổ float32 tốn 3 x 1.6s inference + 3 x 0.8s DSP + 10s thu âm).
👉 **Hỏi:** Làm thế nào để thực hiện QAT thành công trên kiến trúc DS-CNN này mà không bị rớt độ chính xác như PTQ? Có thể tinh giản kiến trúc nào (ví dụ 1D CNN, SqueezeNet, hoặc tối ưu hóa Conv) để đưa thời gian suy luận trên ESP32-S3 xuống dưới 400ms/cửa sổ không?

### Câu hỏi 6: Hiệu chuẩn xác suất & Ngưỡng quyết định
Platt scaling đang bị overfitting vào tập Validation (ECE tăng từ 0.028 lên 0.077 khi sang bệnh nhân mới).
👉 **Hỏi:** Có phương pháp nào tốt hơn Platt scaling trong bài toán này (Isotonic Regression, Temperature Scaling với Cross-Validation, Focal Loss hiệu chuẩn trực tiếp, hay Conformal Prediction) để đưa ra khoảng tin cậy chắc chắn trên thiết bị edge?

---

*Vui lòng trả lời chi tiết, có phân tích toán học / kỹ thuật và đưa ra đề xuất code/cấu hình có thể thực hiện được ngay.*
