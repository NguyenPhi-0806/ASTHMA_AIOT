# 🫁 HƯỚNG DẪN HUẤN LUYỆN AI NHẬN DIỆN ÂM THANH HÔ HẤP TRÊN GOOGLE COLAB

File **[Asthma_AI_Training_Colab.ipynb](Asthma_AI_Training_Colab.ipynb)** đã được rà soát và sửa các lỗi về phương pháp ML (data leakage, augmentation sai số lượng, dead-code loader, thiếu chỉ số y tế).

---

### 🚀 Cách Chạy Ngay:

1. **Tải lên Colab:** Mở [Google Colab](https://colab.research.google.com/) → **Upload** → chọn file `.ipynb`.
2. **Chọn phần cứng:** **Runtime → Change runtime type → T4 GPU** (không bắt buộc, CPU cũng train được).
3. **Run all** (`Ctrl + F9`).

### 📥 Nguồn Dữ Liệu — QUAN TRỌNG:

| Chế độ | Dữ liệu | Kết quả có ý nghĩa khoa học? |
|---|---|---|
| Có Kaggle Key (`kaggle.json` hoặc điền form Bước 3) | **ICBHI thật** (Wheeze + Normal) + Coswara nếu điền slug | ✅ Có |
| Không Key | **Synthetic** (tổng hợp mô phỏng) | ⚠️ Chỉ chứng minh pipeline chạy, KHÔNG thay thế đánh giá lâm sàng |

- Notebook tự parse annotation ICBHI (bỏ đoạn < 0.5s, nhóm theo bản ghi gốc).
- Lớp nào thiếu dữ liệu thật sẽ được top-up bằng synthetic (in cảnh báo `TỔNG HỢP - SYNTHETIC`).

### 🛡️ Các điểm đã sửa so với bản cũ:

- **Group-split theo bản ghi gốc**: các đoạn/biến thể cùng bệnh nhân không còn rơi vào cả train lẫn test (chống data leakage, có assert kiểm tra).
- **Augmentation chỉ trên tập Train, in-memory**: đúng số lượng, bỏ `np.roll` wrap-around, không ghi đè file.
- **Model DS-CNN dùng GlobalAveragePooling2D**: ~23KB INT8 (bản cũ ~543KB) — nhẹ hơn ~20 lần cho ESP32-S3.
- **Butterworth dạng SOS**: ổn định số với bậc 5, dễ port C++ (chuỗi biquad).
- **Đánh giá y tế đầy đủ**: Sensitivity/Specificity từng lớp (Wheeze = lớp cảnh báo, quan trọng nhất), ROC-AUC one-vs-rest.
- EarlyStopping/ModelCheckpoint theo `val_loss` (ít nhiễu hơn `val_accuracy` với val set nhỏ).
- Bộ lọc `lfilter(b,a)` bậc 5 → `sosfilt` (chống instability).

### 📤 Output:

- `esp32_headers/Asthma_Model.h` — mảng C mô hình INT8
- `esp32_headers/ai_config.h` — DSP params + scale/zero-point + GLOBAL_MIN/MAX
- `models/Asthma_3Class_Int8.tflite`, `reports/training_log.csv`, PNG đánh giá
- Tất cả đóng trong `Asthma_AI_ESP32_Package.zip`
