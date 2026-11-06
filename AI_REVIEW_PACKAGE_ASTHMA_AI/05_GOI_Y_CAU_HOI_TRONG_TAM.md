# GỢI Ý CÁC CÂU HỎI TRỌNG TÂM & HƯỚNG CẢI THIỆN KỸ THUẬT

> Tài liệu này tổng hợp 7 câu hỏi và thách thức kỹ thuật lớn nhất của đề tài. Khi gửi gói này cho AI khác (như Claude, GPT-4o, DeepSeek, Gemini), bạn có thể dùng tài liệu này làm kim chỉ nam để yêu cầu AI trả lời sâu vào từng khía cạnh kỹ thuật cụ thể.

---

## 1. THÁCH THỨC 1: TRIỆT TIÊU KHẢ NĂNG BÁO NHẦM DO TIẾNG NÓI NGƯỜI (SPEECH REJECTION)

### Thực trạng:
- Trong kiểm chứng thực tế, tiếng nói người tổng hợp hoặc tiếng trò chuyện trong phòng kích hoạt nhầm sự kiện Wheeze lên tới **87.4%**!
- Nguyên nhân: Tiếng nói người (đặc biệt là các nguyên âm /a/, /u/, /i/, /e/) có cấu trúc dải điều hòa (Harmonic Stacks) và tính chu kỳ rất mạnh, tần số cơ bản $F_0$ từ $100\text{ Hz} - 400\text{ Hz}$, rất tương đồng với đặc tính "có tính nhạc" (musical sound) của tiếng thở rít khò khè (Wheeze).

### Câu hỏi cho AI:
1. **Giải pháp bằng DSP (Tiền xử lý nhẹ trên CPU):** Có đặc trưng DSP nào tính nhanh trên ESP32-S3 (như Harmonic-to-Noise Ratio (HNR), Spectral Flatness, Zero-Crossing Rate, Spectral Centroid) có thể tách biệt rõ ràng nguyên âm tiếng người với tiếng thở rít bệnh lý mà không làm mất wheeze thật không?
2. **Giải pháp thêm lớp thứ 4 "Speech/Voice":** Nếu bổ sung một tập dữ liệu tiếng người (tiếng nói tiếng Việt hoặc tiếng Anh bình thường trong phòng) làm lớp thứ 4, liệu mô hình DS-CNN có đủ dung lượng (capacity) để phân biệt không? Cần bao nhiêu mẫu và phân bố như thế nào?
3. **Giải pháp Bộ lọc 2 tầng (Cascaded Tiny VAD):** Có nên xây dựng một mô hình nơ-ron tí hon siêu nhẹ (< 2,000 tham số, ví dụ 1D CNN hoặc MLP) chỉ để nhận diện "Đây là tiếng người" và chặn lại ngay từ đầu (Stage 1), trước khi gọi mô hình chính (Stage 2)?

---

## 2. THÁCH THỨC 2: GIẢI QUYẾT BẤT ĐỐI XỨNG DỮ LIỆU & RÀNG BUỘC MIỀN (CONFOUNDING)

### Thực trạng:
- Toàn bộ mẫu Wheeze đều đến từ ống nghe bệnh viện (ICBHI).
- Toàn bộ mẫu Wheeze trên micro Board INMP441 hiện tại bằng 0.
- Kết quả: 27.6% ca thở bình thường trong bệnh viện bị mô hình gán nhầm là Wheeze (do buồng âm và tiếng vang ống nghe), trong khi trên Board thì đạt 0% báo nhầm.

### Câu hỏi cho AI:
1. **Domain-Adversarial Training (DANN / GRL):** Liệu có thể áp dụng Gradient Reversal Layer (GRL) để huấn luyện bộ trích xuất đặc trưng sao cho nó phân loại tốt bệnh lý nhưng KHÔNG THỂ phân biệt được âm thanh đến từ ICBHI hay đến từ Board không? Kiến trúc này có triển khai và xuất sang TFLite được không?
2. **Chuẩn hóa thích nghi miền (Domain Normalization):** Hiện tại đang dùng Log-mel chuẩn hóa Min-Max toàn cục `[-80, 0] dB`. Việc chuyển sang **PCEN (Per-Channel Energy Normalization)** hoặc Instance Normalization có giúp triệt tiêu đáp ứng tần số cố định của từng thiết bị thu không?

---

## 3. THÁCH THỨC 3: TỔNG HỢP DỮ LIỆU WHEEZE NHÂN TẠO CHO MICRO BOARD

### Thực trạng:
- Không thể tự thu âm tiếng thở rít hen suyễn của bệnh nhân thật tại nhà bằng micro INMP441 do rào cản đạo đức y sinh và khó khăn tiếp cận lâm sàng.

### Câu hỏi cho AI:
1. **Ghép tín hiệu âm học (Acoustic Scene Composition):** Nếu lấy đoạn Wheeze sạch từ ICBHI, áp dụng bộ lọc mô phỏng truyền âm qua không khí (Air transmission filter) và ghép trực tiếp vào các đoạn thu âm tiếng thở bình thường / tiếng ồn phòng của Board INMP441, mô hình có học tốt hơn không? Cách tính toán SNR và đáp ứng xung phòng (RIR - Room Impulse Response) như thế nào cho thực tế?
2. **Mô hình hóa toán học tiếng Wheeze (Parametric Synthesis):** Theo y văn, Wheeze là âm thanh có tính nhạc liên tục kéo dài $> 100\text{ ms}$, dải tần từ $100\text{ Hz} - 1000\text{ Hz}$, có thể gồm một âm đơn (monophonic) hoặc nhiều âm (polyphonic) với độ lệch tần số nhỏ (vibrato). Liệu có thể viết script tổng hợp hàng nghìn đoạn Wheeze nhân tạo bằng các hàm sóng hình sin điều biến tần số/biên độ rồi trộn vào dữ liệu phòng để làm dữ liệu huấn luyện không?

---

## 4. THÁCH THỨC 4: LƯỢNG TỬ HÓA INT8 & GIẢM ĐỘ TRỄ SUY LUẬN TRÊN ESP32-S3

### Thực trạng:
- Hiện tại mô hình v9 đang chạy ở định dạng **Float32** (104 KB).
- Thử nghiệm PTQ (Post-Training Quantization) full-INT8 trước đây làm sụt giảm độ chính xác từ 11% đến 17%, nên tác giả buộc phải dùng Float32.
- Hậu quả: Thời gian suy luận trên ESP32-S3 mất **~1.6 giây / cửa sổ**. Chế độ CHECK chạy 3 cửa sổ mất tới **~26 giây** (tính cả thu âm 10s và DSP).

### Câu hỏi cho AI:
1. **Nguyên nhân cốt lõi khiến PTQ sụt giảm:** Có phải do các lớp `SeparableConv2D` có dải trọng số của Depthwise Conv quá nhỏ dẫn đến lỗi làm tròn khi lượng tử hóa đối xứng không?
2. **Thiết lập QAT (Quantization-Aware Training) đúng chuẩn:** Cần cấu hình TensorFlow / TensorFlow Model Optimization Toolkit (TF-MOT) như thế nào cho kiến trúc Multi-head này để khi chuyển sang INT8 độ lệch (Delta) đạt gần 0%?
3. **Tối ưu kiến trúc:** Có kiến trúc nào thay thế cho DS-CNN (ví dụ MobileNetV3 thu nhỏ, SqueezeNet, 1D ResNet, hoặc ConvNeXt-Tiny) giúp giảm số phép tính MACs xuống một nửa nhưng vẫn duy trì AUC $\ge 0.85$ không?

---

## 5. THÁCH THỨC 5: ĐỘ BỀN CỦA HIỆU CHUẨN XÁC SUẤT (CALIBRATION GENERALIZATION)

### Thực trạng:
- Hiệu chuẩn Platt Scaling fit trên tập Validation đạt sai số kỳ vọng ECE rất đẹp là **0.0281**.
- Nhưng khi đưa sang tập Test độc lập (bệnh nhân mới hoàn toàn), ECE vọt lên **0.0771** (tăng gấp 2.7 lần). Trên dữ liệu mới, con số hiển thị xác suất có thể bị lệch $\pm 8$ điểm phần trăm.

### Câu hỏi cho AI:
1. Phương pháp nào thay thế Platt Scaling giúp độ hiệu chuẩn ít bị phụ thuộc vào phân bố của tập Validation (Isotonic Regression, Temperature Scaling với Group-KFold, hay Dirichlet Calibration)?
2. Làm thế nào để tự động cập nhật hoặc hiệu chuẩn bù trừ ngưỡng trên thiết bị biên khi chuyển đổi qua các phòng hoặc môi trường khác nhau?
