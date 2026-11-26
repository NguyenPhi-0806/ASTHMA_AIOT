# PHÂN TÍCH MA TRẬN DỮ LIỆU & RÀNG BUỘC MIỀN (DATA CONVOLUTION & DOMAIN BIAS)

> Tài liệu này mổ xẻ cấu trúc dữ liệu chi tiết của đề tài, vạch rõ **vấn đề cốt lõi nhất (Root Cause)** khiến mô hình gặp khó khăn khi tổng quát hóa: **Sự bất đối xứng dữ liệu (Confounding) và Lệch miền âm học (Acoustic Domain Shift)**.

---

## 1. BẢNG PHÂN BỐ DỮ LIỆU MÔ HÌNH HIỆN TẠI (v9)

Kiểm tra trực tiếp trên cache đặc trưng `trainV9/features.npz` (11,803 cửa sổ 5 giây):

### 1.1 Thống kê theo Tập phân chia (Split) và Nguồn (Source)

| Tập | Nguồn dữ liệu | Cảm biến vật lý | Số bệnh nhân / file | Normal (0) | Cough (1) | Wheeze (2) | Tổng cửa sổ |
|---|---|---|---|---|---|---|---|
| **TRAIN** | `board` | Micro INMP441 (phòng) | 260 | 244 | 294 | **0** | 538 |
| | `icbhi` | Ống nghe bệnh viện | 76 | 6,033 | **0** | 1,593 | 7,626 |
| **VAL** | `icbhi` | Ống nghe bệnh viện | 18 | 645 | **0** | 297 | 942 |
| | `board` | Micro INMP441 (phòng) | 0 | 0 | 0 | 0 | **0** |
| **TEST** | `board` | Micro INMP441 (phòng) | 65 | 35 | 34 | **0** | 69 |
| | `icbhi` | Ống nghe bệnh viện | 24 | 1,482 | **0** | 1,146 | 2,628 |
| **TỔNG** | | | **443** | **8,439** | **328** | **3,036** | **11,803** |

### 1.2 Đánh giá tính độc lập của việc phân chia (Data Leakage Audit)
- **Rò rỉ giữa các tập:**
  - `train ∩ test`: **0 bệnh nhân trùng lặp** ✅
  - `val ∩ test`: **0 bệnh nhân trùng lặp** ✅
  - `train ∩ val`: **0 bệnh nhân trùng lặp** ✅
- Tập test được khóa cứng 100% độc lập, không dùng để điều chỉnh bất kỳ siêu tham số nào.

---

## 2. VẤN ĐỀ NGUY HIỂM: SỰ BẤT ĐỐI XỨNG DỮ LIỆU (DATA CONFOUNDING)

Nhìn vào ma trận ở trên, ta thấy ngay một nghịch lý thực nghiệm nghiêm trọng:

```
                      ┌──────────────────┬──────────────────┐
                      │    Lớp COUGH     │    Lớp WHEEZE    │
┌─────────────────────┼──────────────────┼──────────────────┤
│ Micro Board INMP441 │ 100% dữ liệu     │   0% dữ liệu     │
├─────────────────────┼──────────────────┼──────────────────┤
│ Ống nghe ICBHI      │   0% dữ liệu     │ 100% dữ liệu     │
└─────────────────────┴──────────────────┴──────────────────┘
```

### Hậu quả tai hại của sự bất đối xứng này:
1. **Mô hình có nguy cơ cao học đặc trưng của thiết bị thay vì đặc trưng bệnh lý:**
   - Khi gặp một âm thanh thu từ **micro INMP441**, mô hình nhận ra đáp ứng tần số của INMP441 + nhiễu phòng $\rightarrow$ dự đoán nó là `Normal` hoặc `Cough`. Do trong tập train **chưa từng có mẫu Wheeze nào thu bằng INMP441**, xác suất dự đoán Wheeze trên micro Board bị đè xuống cực thấp (p trung vị trên board là 0.0014).
   - Khi gặp một âm thanh thu từ **ống nghe ICBHI**, mô hình nhận ra đáp ứng tần số của ống nghe bệnh viện $\rightarrow$ xu hướng thiên vị gán nhãn `Wheeze` tăng vọt.
2. **Giải thích hiện tượng 27.6% Normal ICBHI bị báo nhầm Wheeze:**
   - Ống nghe y tế khi áp vào ngực sẽ thu được tiếng tim đập, tiếng cọ da và tiếng vang lồng ngực (chest resonance). Mô hình dễ nhầm lẫn các đặc trưng buồng âm này với tiếng rít hen suyễn, dẫn đến **409 / 1,482 cửa sổ Normal của ICBHI bị gán nhầm là Wheeze**!
3. **Nghịch lý "Không báo nhầm trên Board":**
   - Trên Board thật, mô hình đạt thành tích 0/325 báo nhầm. Thành tích này một phần phản ánh mô hình tốt, nhưng một phần là do **mô hình chưa bao giờ thấy Wheeze xuất hiện cùng với "chất âm" của INMP441**, nên nó rất dè dặt kích hoạt Wheeze trên thiết bị này.

---

## 3. LỆCH MIỀN ÂM HỌC GIỮA CÁC THIẾT BỊ (ACOUSTIC DOMAIN SHIFT)

Đo năng lượng phổ thực tế trên các nguồn âm thanh (dải dưới 100 Hz so với toàn dải tần):

| Nguồn âm thanh | Cảm biến & Cơ chế thu | Năng lượng dải < 100 Hz | Đặc điểm âm học |
|---|---|---|---|
| **ESP32 + INMP441** | Micro MEMS không khí (Free-field) | **−0.4 dB** | Rất nhiều âm trầm (tiếng gió điều hòa, tiếng ồn phòng, tiếng thở vào micro). |
| **ICBHI 2017** | Ống nghe áp ngực (AKG C417L, WelchAllyn) | **−14.5 dB** | Mức trầm trung bình, dải trung từ 200–1000Hz nổi rõ do dẫn truyền qua mô cơ thể. |
| **Điện thoại (CoughVID)** | Micro smartphone cầm tay | **−28.2 dB** | Phần cứng điện thoại tự động kích hoạt lọc High-Pass cắt bỏ < 100Hz và AGC (Auto Gain Control). |
| **SPRSound** | Ống nghe điện tử chuyên dụng (8 kHz) | Khác biệt lớn | Lấy mẫu chỉ 8 kHz (mất toàn bộ phổ trên 4 kHz). Dải tần dưới 80 Hz rất mạnh do tiếng tim bệnh nhi. |

### Vì sao v9 sụp đổ trên SPRSound (AUC 0.552)?
- SPRSound lấy mẫu ở 8 kHz. Dù có nội suy (resample) lên 16 kHz, các thông tin hài âm bậc cao của tiếng rít không tồn tại.
- Ống nghe điện tử đặt trực tiếp lên ngực trẻ em thu tiếng tim đập bùm bụp rất lớn ở tần số thấp. Bộ lọc Bandpass 100–2000Hz cắt ở 100Hz nhưng độ dốc của bộ lọc không triệt tiêu hết sườn năng lượng khổng lồ này, làm biến dạng hoàn toàn Mel Spectrogram.

---

## 4. VÌ SAO THỬ NGHIỆM v10 THẤT BẠI?

Trong nỗ lực khắc phục điểm yếu của v9, phiên bản v10 đã thử gộp thêm **SPRSound** và **CoughVID** vào tập huấn luyện:

| Cấu hình huấn luyện | Wheeze recall | Normal recall | Báo nhầm trên Board | ICBHI AUC |
|---|---|---|---|---|
| **v9 (Chỉ dùng Board + ICBHI)** | **0.880** | **0.892** | **0 / 37 (0%)** ✅ | **0.785** |
| v10 — Thêm SPRSound + CoughVID (Cap normal 10k) | 0.435 | 0.906 | **11 / 72** ❌ | 0.704 |
| v10 — Bỏ bớt, chỉ giữ ICBHI + Board | 0.000 | 1.000 | **5 / 72** ❌ | 0.626 |
| v10 — Cap normal 3k | 0.745 | 0.235 | **11 / 72** ❌ | 0.568 |
| v10 — Cap normal 6k | 0.613 | 0.307 | **24 / 72** ❌ | 0.496 |

### Bài học rút ra từ thất bại của v10:
1. **Hiện tượng "Ô nhiễm miền" (Domain Contamination):** Khi đưa dữ liệu ống nghe 8kHz (SPRSound) và micro điện thoại đã bị lọc mất dải trầm (CoughVID) vào chung mạng nơ-ron nhỏ (23k tham số), mô hình bị phân tán dung lượng biểu diễn (Capacity). Thay vì học được đặc trưng Wheeze tổng quát, các trọng số bị kéo lệch, dẫn đến **phá hủy luôn khả năng nhận diện xuất sắc trên Board** (từ 0 báo nhầm nhảy vọt lên 11 đến 24 ca báo nhầm).
2. **Không thể giải quyết bằng cách dò siêu tham số đơn thuần:** Việc recall nhảy từ 0.745 xuống 0.000 rồi lên 0.613 khi chỉ tinh chỉnh tham số chứng minh đây là **bài toán xung đột miền dữ liệu (Domain Shift Conflict)**, không phải bài toán tinh chỉnh epoch hay learning rate.

---

## 5. TỔNG KẾT VẤN ĐỀ CẦN AI REVIEWER GIẢI QUYẾT

1. Làm sao để mô hình học được đặc trưng Wheeze mà **không bị bám dính vào âm sắc của ống nghe ICBHI**?
2. Có thể tạo ra dữ liệu Wheeze cho micro Board bằng các phương pháp tổng hợp (Synthetic Data / Acoustic Augmentation) nào khả thi?
3. Khi triển khai trên ESP32-S3 với micro INMP441, làm thế nào để chuẩn hóa tín hiệu đầu vào để triệt tiêu sự khác biệt phần cứng giữa các loại micro khác nhau?
