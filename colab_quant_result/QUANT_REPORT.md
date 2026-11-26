# Khảo sát lượng tử hóa có hệ thống (FP32 vs PTQ INT8 vs PTQ INT16x8 vs QAT INT8)

- **Ngày thực nghiệm:** 2026-11-20 (Colab T4, phiên `quantv14`, script `tools/quant_study_v14.py`)
- **Kiến trúc mục tiêu:** `v14_hflung` Student (`Asthma_v12_arch_final` — kernel `3×5` + SE `Conv2D(1×1)` + Residual + Dual Avg/Max Pool, `175,500 B` FP32, `9` TFLM ops)
- **Giao thức đánh giá:**
  - Huấn luyện chuẩn trên tập Fold 0 (Teacher MobileNetV2 3 kênh train-only `AUC = 0.8757` → Student FP32 KD).
  - Tập đại diện hiệu chuẩn lượng tử hóa (`representative_dataset`): **300 mẫu phân tầng** (`100 Normal + 100 Cough + 100 Wheeze`) lấy **tuyệt đối chỉ từ tập TRAIN** (0% rò rỉ Val/Test).
  - Đầu vào / đầu ra giữ biên `float32` (`inference_input_type = float32`, `inference_output_type = float32`) để tương thích hoàn toàn hợp đồng 2 đầu ra (`softmax [1,3]` + `wheeze [1,1]` + Platt scaling) trong `ASTHMA_AIOT/firmware/main/ai_tflm.cpp`.
  - Đánh giá **trực tiếp bằng `tf.lite.Interpreter` thật** (tắt XNNPACK delegate — `BUILTIN_WITHOUT_DEFAULT_DELEGATES`) trên:
    - **2.241 cửa sổ ICBHI sạch** (23 bệnh nhân tách biệt — Fold 0)
    - **69 mẫu board ESP32-S3** (INMP441)
    - **99 mẫu CoughVID**

---

## 1. Bảng kết quả đối chứng (đo trực tiếp trên file `.tflite`)

| Biến thể | Dung lượng (`.tflite`) | Nén vs FP32 | Wheeze AUC | ΔAUC vs FP32 | Normal Recall | Recall @.3132 (Platt FP32 / Tự fit) | Prec @.3132 (Platt FP32 / Tự fit) | Head Mismatch (FP32 / Tự fit) | Board Cough | CoughVID Cough | TFLM Ops (`unsup`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **FP32 (Baseline)** | **175.500 B** (171,4 KiB) | 1,00× | **0,8735** | `0,0000` | 93,39% | 80,53% / 80,53% | 65,95% / 65,95% | 201 / 201 | **91,43%** | 94,95% | 9 ops (`0` unsup) |
| **PTQ INT8** | **82.640 B** (80,7 KiB) | **2,12×** (-52,9%) | **0,8701** | **`-0,0034`** | 92,66% | 80,03% / 79,37% | 65,81% / **67,09%** | 210 / 190 | 88,57% | **95,96%** | 11 ops (+QUANT/DEQUANT, `0` unsup) |
| **PTQ INT16x8** *(thuần)* | **94.320 B** (92,1 KiB) | **1,86×** (-46,3%) | **0,8744** | **`+0,0009`** | **94,19%** | 79,70% / **81,02%** | **68,32%** / 65,73% | **191** / 231 | **91,43%** | 94,95% | 11 ops (+QUANT/DEQUANT, `0` unsup) |
| **QAT INT8** *(STE 10 ep)* | **82.712 B** (80,8 KiB) | **2,12×** (-52,9%) | 0,8667 | `-0,0068` | 91,13% | 81,52% / 77,39% | 58,05% / **68,77%** | 276 / **107** | 85,71% | 94,95% | 11 ops (+QUANT/DEQUANT, `0` unsup) |

> **Đo thực tế trên phần cứng ESP32-S3 (`MAC 80:b5:4e:e8:0b:cc`, 240 MHz, `/dev/ttyACM0`, ngày 20/11/2026):**
>
> | Cấu hình đo trực tiếp trên chip ESP32-S3 | Model | Flash | RAM Arena (PSRAM) | Suy luận 1 cửa sổ (`Lat`) | Tổng chấm 3 cửa sổ (`blk_cham`) | Tăng tốc AI |
> |---|---:|---:|---:|---:|---:|---:|
> | **FP32 `v14_hflung`** (`tflite-micro 1.26.44`) | 175.500 B | 32,6% (`1.088 KB`) | 1.067.964 B (`1,02 MB`) | 3.865 ms | 16.781 ms | 1,00× |
> | **PTQ INT8** (`tflite-micro`, chưa bật `ESP-NN`) | 82.640 B | 29,9% (`999 KB`) | 276.700 B (`270 KB`) | 4.373 ms | 18.304 ms | 0,88× |
> | **PTQ INT8 + `ESP-NN` S3 SIMD** (`ESP_TF 2.1.2`) | **82.640 B** | **30,3%** (`1.012 KB`) | **275.644 B** (`269 KB`) | **784 ms** *(0,78 s)* | **7.543 ms** *(7,5 s)* | **4,93×** |
>
> **Kết luận phần cứng:** Khi bật đủ 3 cờ `-DESP_NN=1 -DCONFIG_NN_OPTIMIZED=1 -DARCH_ESP32_S3=1` (liên kết trực tiếp assembly PIE 128-bit `esp_nn_conv_s8_esp32s3`, `esp_nn_depthwise_conv_s8_esp32s3`, `esp_nn_fully_connected_s8_esp32s3`), **`PTQ INT8` tăng tốc suy luận gấp 4,93× so với `FP32` (`3.865 ms → 784 ms`) và 5,58× so với `INT8` chưa bật `ESP-NN`, đồng thời giảm RAM arena tới 3,87× (`1.067.964 B → 275.644 B`)**. Tổng thời gian chấm 3 cửa sổ `CHECK` giảm từ `16,78 s → 7,54 s` (trong đó AI chỉ còn `3 × 0,78s = 2,35s`, nhanh hơn cả DSP!).

---

## 2. Phân tích kỹ thuật then chốt

1. **`PTQ INT16x8` (trọng số INT8 + kích hoạt INT16) bảo toàn 100% chất lượng (`ΔAUC = +0,0009`) và nén 46,3%:**
   - Chuyển đổi **thuần INT16x8 thành công** (`Pure INT16x8 conversion OK`, không rơi về float op), kích thước giảm từ `175,5 KB → 94,3 KB`, chỉ thêm `QUANTIZE` + `DEQUANTIZE` (cả 2 đã được viết sẵn trong `ai_tflm.cpp`).
   - Giữ nguyên `Board cough = 91,43%`, `CoughVID = 94,95%`, đồng thời tăng nhẹ `Normal recall` (`93,39% → 94,19%`) và `Prec @.3132` (`65,95% → 68,32%`).
   - Nguyên nhân: phổ log-mel + khối Squeeze-and-Excitation (`MUL` nhân hệ số cổng kênh) có dải động kích hoạt rộng; 16-bit kích hoạt giữ trọn cấu trúc dải hài của tiếng khò khè mà không bị nhiễu làm tròn 8-bit.

2. **`PTQ INT8` là ứng viên số 1 cho mục tiêu tăng tốc trên ESP32-S3 (`-52,9%` dung lượng, `ΔAUC = -0,0034`):**
   - Nén còn **`82,6 KB`** (`2,12×`), độ sụt AUC chỉ `-0,34` điểm phần trăm (`0,8735 → 0,8701`), không thêm op lạ nào ngoài `QUANTIZE` / `DEQUANTIZE`.
   - Khi tự hiệu chuẩn lại Platt trên tập Val (`platt_self = [0.9951, -0.2629]`), `Prec @.3132` tăng lên `67,09%` và `head_mismatch` giảm xuống `190` (thấp hơn cả FP32!).

3. **Tại sao `PTQ INT8` vượt bản STE `QAT INT8` (`0,8701` vs `0,8667`)?**
   - `PTQ INT8` dùng lượng tử hóa **theo từng kênh (per-channel)** của TFLite Converter trên trọng số đã hội tụ tối ưu, với 300 mẫu hiệu chuẩn phân tầng sạch.
   - Bản STE `QAT INT8` 10 epoch dùng fake-quantization **theo từng tensor (per-tensor symmetric)** khi fine-tune trên kiến trúc nhỏ `175 KB`, làm lệch phân bố logit nhẹ (`Platt b: -0,213 → -0,571`, `Board cough: 91,4% → 85,7%`).
   - **Bài học thực nghiệm quan trọng:** Bắt buộc phải hiệu chuẩn lại tham số Platt trên tập Val sau khi lượng tử hóa INT8 — minh chứng rõ ở `QAT INT8`, khi giữ Platt của FP32 thì `Prec @.3132` tụt `58,05%` (`head_mismatch = 276`), nhưng sau khi fit lại Platt riêng thì `Prec @.3132` hồi phục lên `68,77%` và `head_mismatch` giảm hơn một nửa còn `107`.

---

## 3. Kiểm chứng mở rộng trên bản `v14_hflung` đầy đủ (ICBHI + 5.000 `HF_Lung_V1`) & giới hạn `ESP_TF`

Khi áp dụng `PTQ INT8` và `PTQ INT16x8` lên bản `v14_hflung` đầy đủ (17.573 mẫu đa miền `ICBHI + HF_Lung_V1 + Board + CoughVID`, hiệu chuẩn bằng 400 mẫu train phân tầng — xem `colab_v14_result/v14_hflung_int8_metrics.json`):

| Biến thể `v14_hflung` (đa miền) | Dung lượng | Val AUC (2.241 mẫu) | Normal Recall | Prec @.3132 | Board Flag (69 mẫu) | Trạng thái trên ESP32-S3 (`ESP_TF 2.1.2`) |
|---|---:|---:|---:|---:|---:|---|
| **FP32 `v14_hflung`** *(triển khai)* | **175,5 KB** | **0,8984** | **92,4%** | **76,0%** | **0/69** | `OK` (`Lat 3.865 ms`, `Arena 1,02 MB`) |
| **PTQ INT8** *(bị sụt đa miền)* | 82,6 KB | 0,8093 (`-0,0891`) | 52,0% | 55,5% | 0/69 | Chạy nhanh (`784 ms`), nhưng **không đạt độ chính xác** |
| **PTQ INT16x8** *(thuần, 0 suy hao)* | **94,3 KB** | **0,8986** (`+0,0002`) | **92,2%** | **75,8%** | **0/69** | `ESP_TF 2.1.2` báo `FULLY_CONNECTED: Hybrid models are not supported` (`input=int16 != filter=int8`) |

### Kết luận tổng hợp (3 bằng chứng phần cứng–phần mềm khép kín)
1. **Tại sao giữ `FP32 v14_hflung` cho buổi bảo vệ:** Đạt độ chính xác cao nhất (`5-fold AUC 0,7856`, `Val AUC 0,8984`, `Normal recall 92,4%`, `Board flag 0/69`), chạy ổn định tuyệt đối trên ESP32-S3 N8R8 (`Flash 32,6%`, `RAM 49,8%`, `PSRAM 1,07/8 MB`).
2. **Tiềm năng tăng tốc phần cứng đã chứng minh thực đo:** Khi bật `ESP-NN` PIE 128-bit SIMD trên ESP32-S3, **`PTQ INT8` giảm thời gian suy luận từ `3.865 ms → 784 ms` (nhanh `4,93×`), `blk_cham` từ `16,78 s → 7,54 s`, và RAM arena từ `1,02 MB → 269 KB` (`3,87×`)**. Trên miền đơn `ICBHI`, `PTQ INT8` chỉ hụt `0,0034` AUC; nhưng trên dữ liệu đa miền `ICBHI + HF_Lung_V1`, kích hoạt 8-bit bị nén dải động (kéo `Normal recall` xuống `52%`).
3. **Hướng giải quyết triệt để cho giai đoạn 2:** Dùng **`PTQ INT16x8` (`94,3 KB`, bảo toàn `100%` độ chính xác đa miền `AUC 0,8986`)** trên bản TFLM/ESP-IDF mới hỗ trợ `FULLY_CONNECTED INT16×INT8`, hoặc dùng ReLU6 + QAT per-channel để ổn định dải động `INT8` đa miền mà vẫn tận dụng tốc độ `784 ms` của `ESP-NN`.

---

## 4. Artifact sinh ra trong thư mục này

- `colab_quant_result/quant_study_summary.json` — toàn bộ chỉ số đo được của 4 biến thể.
- `colab_quant_result/asthma_v14_fp32.tflite` (`175.500 B`)
- `colab_quant_result/asthma_v14_ptq_int8.tflite` (`82.640 B`)
- `colab_quant_result/asthma_v14_ptq_int16x8.tflite` (`94.320 B`)
- `colab_quant_result/asthma_v14_qat_int8.tflite` (`82.712 B`)
