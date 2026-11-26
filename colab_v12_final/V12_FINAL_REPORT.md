# Báo cáo chốt `v12_arch_final` — Sẵn sàng triển khai ESP32-S3

Chạy ngày 20/11/2026 trên Colab T4 (`v12final`), script `tools/train_v12_final.py`.
Đã khắc phục triệt để cả 2 lỗi của bản thử nghiệm `v12_arch`:
1. **0 phép toán TFLM mới:** Thay `Reshape` trong khối SE và Dual Pooling bằng `GAP(keepdims=True) + Conv2D(1×1)` và `MaxPool2D(4×8) → GAP`. Toàn bộ đồ thị chỉ dùng 9 op (`ADD`, `CONV_2D`, `DEPTHWISE_CONV_2D`, `FULLY_CONNECTED`, `LOGISTIC`, `MAX_POOL_2D`, `MEAN`, `MUL`, `SOFTMAX`) — đều đã đăng ký sẵn trong `ASTHMA_AIOT/firmware/main/ai_tflm.cpp`.
2. **Ổn định trên mọi fold:** Thêm `MIN_EPOCHS=10` trước khi chọn checkpoint / early stop, xử lý dứt điểm lỗi nhánh `cough` chưa hội tụ ở fold 0.

## 1. Kiểm chứng 5-fold ICBHI sạch + phân tầng (118 bệnh nhân, 27.1% wheeze/fold)

| Phiên bản | Kích thước | Wheeze AUC | Precision @.1665 | Recall @.3132 | Precision @.3132 | Board cough recall |
|---|---:|---:|---:|---:|---:|---:|
| Baseline (5-fold sạch) | 104 KB | 0.6932 ± 0.0781 | 0.3349 ± 0.0547 | — | 0.4806 ± 0.0887 | ~0.88 |
| `v12_reg` | 104.6 KB | 0.7192 ± 0.1155 | 0.3775 ± 0.0835 | — | 0.5509 ± 0.1498 | 0.8914 ± 0.0424 |
| **`v12_arch_final`** | **175.5 KB** | **0.7545 ± 0.0836** | **0.3699 ± 0.0733** | **0.5939 ± 0.0555** | **0.5750 ± 0.1575** | **0.8800 ± 0.0470** |

Chi tiết 5 fold của `v12_arch_final`:
- **Fold 0:** AUC `0.8320`, `prec@.3132 = 0.6878`, `board_cough = 0.9143`, `board_false_wz = 1`
- **Fold 1:** AUC `0.6955`, `prec@.3132 = 0.4740`, `board_cough = 0.8000`, `board_false_wz = 1`
- **Fold 2:** AUC `0.7875`, `prec@.3132 = 0.6990`, `board_cough = 0.8857`, `board_false_wz = 4`
- **Fold 3:** AUC `0.6392`, `prec@.3132 = 0.3463`, `board_cough = 0.8857`, `board_false_wz = 0`
- **Fold 4:** AUC `0.8184`, `prec@.3132 = 0.6681`, `board_cough = 0.9143`, `board_false_wz = 1`

## 2. Bản final sẵn sàng nạp (`asthma_v12_final_f32.tflite`)

Train 80% bệnh nhân ICBHI (95 bn) / 20% bệnh nhân val phân tầng (23 bn, 2.241 mẫu), dừng tốt nhất ở epoch 30:
- **Kích thước:** `175,500 bytes` (~171 KB, float32)
- **Contract I/O:** Input `[1, 64, 129, 1]`, Output `[1, 1]` sigmoid + `[1, 3]` softmax
- **Unsupported TFLM ops:** `[]` (0 op mới — chạy thẳng trên firmware `ai_tflm.cpp` hiện tại)
- **Platt calibration:** `a = 1.350503`, `b = -0.373060`
- **Val ICBHI (23 bn / 2.241 mẫu):** `AUC = 0.8581`, `normal_recall = 0.9052`, `wheeze_recall = 0.7112`, `recall@.3132 = 0.7442`, `precision@.3132 = 0.6762`
- **Test Board (69 mẫu):** `normal_recall = 0.7353`, `cough_recall = 0.8857`, **`n_flag@.3132 = 0` (0 báo động giả wheeze)**, `head_mismatch = 0`
- **Test CoughVID (99 mẫu):** `cough_recall = 0.9596`, `head_mismatch = 0`

## 3. Cách nạp lên ESP32-S3 (khi bạn muốn nâng cấp từ v9)
1. Thay `Train_last/esp32_headers/Asthma_Model.h` bằng `colab_v12_final/Asthma_Model_v12.h`.
2. Cập nhật 2 hệ số Platt trong `Train_last/esp32_headers/ai_config.h`:
   - `a = 1.350503f`
   - `b = -0.373060f`
3. Biên dịch & nạp: `cd ASTHMA_AIOT/firmware && pio run -e esp32dev -t upload`.
   *(Lưu ý: chưa đụng vào `Train_last/esp32_headers/` nên firmware v9 đang chạy của bạn vẫn nguyên vẹn.)*
