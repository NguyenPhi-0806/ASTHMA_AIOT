# TỔNG QUAN HỆ THỐNG & KIẾN TRÚC KỸ THUẬT

> Dự án: **Hệ thống Edge AIoT phát hiện tiếng thở bất thường (Wheeze / Cough) trên vi điều khiển ESP32-S3**  
> Phiên bản triển khai: **Patient Node v9 Float32**  
> Ngày cập nhật tài liệu: **2026-11-04**

---

## 1. THIẾT KẾ PHẦN CỨNG & RÀNG BUỘC BIÊN (EDGE CONSTRAINTS)

### 1.1 Phần cứng Patient Node
- **SoC trung tâm:** ESP32-S3 (Xtensa® Dual-core 32-bit LX7 @ 240 MHz).
- **Bộ nhớ:**
  - SRAM nội: 512 KB (dùng cho stack, task freertos, biến hệ thống).
  - PSRAM ngoài (Octal SPI): 8 MB (dùng cấp phát buffer âm thanh lớn `check_buf`, spectrogram buffer).
  - SPI Flash: 16 MB.
- **Cảm biến âm thanh:** INMP441 — Micro I2S MEMS đa hướng, dải động rộng, giao tiếp I2S trực tiếp (DMA), lấy mẫu 16-bit PCM @ 16,000 Hz.
- **Cảm biến sinh hiệu & Màn hình:** MAX30102 (Đo nhịp tim/SpO2 qua I2C), Màn hình OLED 0.96 inch SSD1306 (hiển thị trạng thái, tiến trình CHECK, nhãn dự đoán).
- **Kết nối truyền tin:** ESP-NOW mã hóa AES-128-GCM truyền bản tin sự kiện sang Gateway (không gửi âm thanh thô ra ngoài mạng).

### 1.2 Ràng buộc TinyML
- **Framework suy luận:** TensorFlow Lite for Microcontrollers (TFLM).
- **Mức bộ nhớ khả dụng cho TFLM Arena:** Khoảng 150 KB – 300 KB trong PSRAM/SRAM.
- **Thời gian suy luận chấp nhận được:** < 2.0 giây cho mỗi cửa sổ 5 giây.
- **Dung lượng mô hình Flash:** < 500 KB (hiện tại mô hình v9 float32 chiếm 104,124 bytes trong Flash).

---

## 2. CHUỖI TIỀN XỬ LÝ TÍN HIỆU ÂM THANH (DSP PIPELINE)

Chuỗi DSP được thiết kế đồng bộ toán học 100% giữa Python (`dsp_utils.py`) và Firmware C++ (`ai_dsp.h`):

```mermaid
flowchart LR
    A["Raw I2S PCM16<br/>(16kHz, 5s = 80k samples)"] --> B["Float Conversion &<br/>Peak Normalization"]
    B --> C["Butterworth Bandpass<br/>(100 - 2000 Hz, Order 5 SOS)"]
    C --> D["Pre-emphasis Filter<br/>(coef = 0.97)"]
    D --> E["Periodic Hann FFT<br/>(N_FFT=1024, Hop=625)"]
    E --> F["Slaney Mel Filterbank<br/>(64 bins, 100-2000 Hz)"]
    F --> G["Power-to-dB &<br/>Min-Max [0, 1] Scaling"]
    G --> H["Mel Tensor Output<br/>[1, 64, 129, 1]"]
```

### Các thông số DSP chi tiết:
1. **Lấy mẫu:** Tần số $F_s = 16,000\text{ Hz}$. Chiều dài cửa sổ $T = 5.0\text{ s} \rightarrow N = 80,000\text{ mẫu}$.
2. **Peak Normalization:**  
   $$y[n] = \frac{x[n]}{\max_{k} |x[k]| + \epsilon}$$
3. **Lọc dải thông (Bandpass Filter):**
   - Bộ lọc Butterworth bậc 5, dải thông $100\text{ Hz} - 2000\text{ Hz}$.
   - Triển khai dạng SOS (Second-Order Sections, Direct Form II Transposed) với 5 phân đoạn bậc 2 để đảm bảo độ ổn định số học trong C++.
4. **Lọc tăng cường tần số cao (Pre-emphasis):**  
   $$y[n] = x[n] - 0.97 \cdot x[n-1]$$
5. **Biến đổi STFT & Mel Spectrogram:**
   - Cửa sổ phân tích: Cửa sổ Hann tuần hoàn (periodic Hann), chiều dài $N_{\text{FFT}} = 1024$.
   - Bước trượt: $\text{hop\_length} = 625\text{ mẫu}$ (tương đương $39.0625\text{ ms}$).
   - Số khung thời gian: $1 + \lfloor(80,000) / 625\rfloor = 129\text{ khung}$.
   - Ngân hàng bộ lọc Mel: Slaney-style Mel filterbank, $N_{\text{mels}} = 64$ dải tần phân bố từ $100\text{ Hz}$ đến $2000\text{ Hz}$.
6. **Chuyển đổi Log dB & Chuẩn hóa toàn cục:**
   $$S_{\text{dB}} = 10 \cdot \log_{10}\left(\frac{S_{\text{mel}}}{\max(S_{\text{mel}}) + 10^{-12}}\right)$$
   Áp dụng ngưỡng sàn `top_db = 80.0 dB`:
   $$S_{\text{norm}} = \text{clip}\left(\frac{S_{\text{dB}} + 80.0}{80.0}, 0.0, 1.0\right)$$
   Đầu ra là ma trận float32 kích thước `[64, 129, 1]` có giá trị chặt chẽ trong khoảng $[0.0, 1.0]$.

---

## 3. KIẾN TRÚC MÔ HÌNH DEEP LEARNING (DS-CNN)

Mô hình được tối ưu hóa theo phong cách Depthwise Separable CNN (MobileNet / DS-CNN cho keyword spotting) để giảm tối đa số phép tính nhân tích lũy (MACs) và số tham số.

### 3.1 Cấu trúc từng lớp
- **Đầu vào (Input):** `mel_input`, shape = `[None, 64, 129, 1]`
- **Block 1:**
  - `SeparableConv2D(16, kernel_size=3, padding='same', activation='relu')`
  - `BatchNormalization()`
  - `MaxPooling2D(pool_size=2)` $\rightarrow$ shape `[None, 32, 64, 16]`
- **Block 2:**
  - `SeparableConv2D(32, kernel_size=3, padding='same', activation='relu')`
  - `BatchNormalization()`
  - `MaxPooling2D(pool_size=2)` $\rightarrow$ shape `[None, 16, 32, 32]`
- **Block 3:**
  - `SeparableConv2D(64, kernel_size=3, padding='same', activation='relu')`
  - `BatchNormalization()`
  - `MaxPooling2D(pool_size=2)` $\rightarrow$ shape `[None, 8, 16, 64]`
- **Block 4:**
  - `SeparableConv2D(96, kernel_size=3, padding='same', activation='relu')`
  - `BatchNormalization()`
  - `MaxPooling2D(pool_size=2)` $\rightarrow$ shape `[None, 4, 8, 96]`
- **Cổ chai & Fully Connected:**
  - `SpatialDropout2D(0.15)`
  - `GlobalAveragePooling2D()` $\rightarrow$ shape `[None, 96]`
  - `Dense(128, activation='relu')`
  - `Dropout(0.25)` $\rightarrow$ shape `[None, 128]`
- **Đầu ra kép (Multi-Head Output):**
  - **Head 1 (`output_softmax`):** `Dense(3, activation='softmax')` $\rightarrow$ shape `[None, 3]` biểu diễn phân bố xác suất $[p_{\text{normal}}, p_{\text{cough}}, p_{\text{wheeze}}]$.
  - **Head 2 (`output_wheeze`):** `Dense(1, activation='sigmoid')` $\rightarrow$ shape `[None, 1]` biểu diễn trực tiếp xác suất có thở rít khò khè.

### 3.2 Thống kê tham số
- **Tổng số tham số:** 23,709 tham số.
- **Tham số huấn luyện:** 23,293 tham số.
- **Tham số phi huấn luyện (BatchNorm):** 416 tham số.
- **Kích thước bộ nhớ lý thuyết (Float32):** $23,709 \times 4 \approx 92.6\text{ KB}$.
- **Kích thước file `.tflite` sau đóng gói flatbuffer:** 104,124 bytes.

---

## 4. CHIẾN LƯỢC HUẤN LUYỆN (TRAINING PROTOCOL)

1. **Bộ tối ưu hóa & Hàm mất mát:**
   - Thuật toán tối ưu: Adam (learning rate = $5 \times 10^{-4}$).
   - Loss function đa mục tiêu:
     $$\mathcal{L} = w_{\text{softmax}} \cdot \mathcal{L}_{\text{SCCE}}(\mathbf{y}, \hat{\mathbf{y}}_{\text{softmax}}) + w_{\text{wheeze}} \cdot \mathcal{L}_{\text{BCE}}(y_{\text{wheeze}}, \hat{y}_{\text{wheeze}})$$
     Trong v9, trọng số được cân bằng đối xứng: $w_{\text{softmax}} = 1.0, w_{\text{wheeze}} = 1.0$.
2. **Chiến lược tăng cường dữ liệu (Data Augmentation):**
   - **SpecAugment:** Che ngẫu nhiên tối đa 6 dải tần số mel và 10 khung thời gian (thực hiện 2 lượt lặp).
   - **Trộn nhiễu âm thanh phòng (Noise Mixing):** Lấy tiếng ồn phòng thực tế thu từ board trộn với tín hiệu sạch ở dải SNR từ $5.0\text{ dB}$ đến $20.0\text{ dB}$. Quan trọng: Trong v9, việc trộn nhiễu được áp dụng đồng đều cho cả 3 lớp (Normal, Cough, Wheeze) để chống hiện tượng model học nhầm "có nhiễu là wheeze".
   - **Ngữ cảnh biên (Contextual lead-in):** Thêm $0.08\text{ s} - 0.9\text{ s}$ khoảng lặng vào đầu các cửa sổ wheeze của ICBHI để mô phỏng chuyển tiếp tự nhiên.
3. **Cân bằng lớp & Oversampling:**
   - Oversample lớp Wheeze lên $1.3 \times \text{CAP\_NORMAL}$.
   - Oversample lớp Cough lên $0.35 \times \text{CAP\_NORMAL}$.
   - Lặp lại dữ liệu Board để không bị pha loãng giữa hàng nghìn mẫu ICBHI.

---

## 5. HIỆU CHUẨN XÁC SUẤT (PLATT SCALING) & THRESHOLDING

Để chuyển đổi xác suất thô của mạng nơ-ron thành độ tin cậy thực tế, mô hình sử dụng kỹ thuật Platt Scaling trên tập Validation:

$$z = \ln\left(\frac{p_{\text{raw}}}{1 - p_{\text{raw}}}\right)$$
$$p_{\text{cal}} = \frac{1}{1 + e^{-(a \cdot z + b)}}$$

Trong mô hình v9:
- Hệ số hiệu chuẩn: $a = 0.7010, b = 0.2379$.
- Sai số hiệu chuẩn kỳ vọng (ECE): Giảm từ $0.1486$ (chưa hiệu chuẩn) xuống còn $0.0262$ trên tập Validation.
- Hai ngưỡng cảnh báo chốt trên Firmware:
  - **`T_ALERT = 0.1665`**: Ngưỡng nhạy báo động sớm (tương đương xác suất thô $p_{\text{raw}} \approx 0.067$). Dùng để kích hoạt trạng thái nghi ngờ `SUSPECTED_WHEEZE`.
  - **`T_CONFIRM = 0.3132`**: Ngưỡng xác nhận chắc chắn (tương đương xác suất thô $p_{\text{raw}} \approx 0.189$). Dùng để kích hoạt cảnh báo mức cao `WHEEZE`.

---

## 6. MÁY TRẠNG THÁI RA QUYẾT ĐỊNH TRÊN FIRMWARE (STATE MACHINE)

Firmware trên ESP32-S3 được tổ chức thành 2 chế độ chính để cân bằng giữa thời gian đáp ứng và độ tin cậy:

### 6.1 Chế độ CHECK (Bệnh nhân bấm nút kiểm tra chủ động)
- Mạch ghi âm một đoạn dài **10 giây (160,000 mẫu PCM16)** vào buffer PSRAM `check_buf`.
- Trích xuất **3 cửa sổ 5 giây** trượt với bước nhảy $2.5\text{ giây}$:
  - Cửa sổ 1: mẫu 0 đến 80,000 (0.0s – 5.0s)
  - Cửa sổ 2: mẫu 40,000 đến 120,000 (2.5s – 7.5s)
  - Cửa sổ 3: mẫu 80,000 đến 160,000 (5.0s – 10.0s)
- Chạy DSP và suy luận TFLM trên từng cửa sổ $\rightarrow$ thu được 3 giá trị $p_{\text{cal}}^{(1)}, p_{\text{cal}}^{(2)}, p_{\text{cal}}^{(3)}$.
- **Quyết định bằng TRUNG VỊ (Median):**
  $$p_{\text{median}} = \text{median}\left(p_{\text{cal}}^{(1)}, p_{\text{cal}}^{(2)}, p_{\text{cal}}^{(3)}\right)$$
  - Nếu $p_{\text{median}} \ge T_{\text{CONFIRM}}$: Sự kiện `WHEEZE` (Cảnh báo đỏ).
  - Nếu $p_{\text{median}} \ge T_{\text{ALERT}}$: Sự kiện `SUSPECTED_WHEEZE` (Theo dõi vàng).
  - Nếu không: Phân loại theo nhãn lớn nhất giữa Normal và Cough.
- *Lợi ích:* Đã chứng minh triệt tiêu hoàn toàn các cửa sổ nhiễu đơn lẻ bất thường (loại bỏ 100% false alarm trên 325 file board).
- *Chi phí:* Tổng thời gian thu âm và xử lý trên board mất **~26 giây**.

### 6.2 Chế độ MONITOR (Tự động theo dõi ban đêm)
- Chạy micro liên tục. Bộ kiểm tra năng lượng RMS VAD (`AI_VAD_THRESH = 0.006`) giám sát tiếng động trong phòng.
- Khi có âm thanh vượt ngưỡng, kích hoạt ghi âm cửa sổ 5 giây.
- Áp dụng bộ lọc chống rung (Debounce Filter) $K/N = 2/3$: Chỉ phát cảnh báo nếu có ít nhất 2 trong 3 cửa sổ liên tiếp vượt ngưỡng.
- Áp dụng thời gian hạ nhiệt (Cooldown):
  - Cooldown Wheeze: 30 giây.
  - Cooldown Suspected: 15 giây.
