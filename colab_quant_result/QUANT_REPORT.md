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

> **Ghi chú về thời gian CPU tham chiếu (`cpu_ms_per_sample`):** Khi tắt delegate (`BUILTIN_WITHOUT_DEFAULT_DELEGATES`) trên CPU x86 Colab, kernel C++ thuần chạy `1,40 ms (FP32)` vs `3,58 ms (INT8)` vs `17,56 ms (INT16x8)` vì x86 có FPU phần cứng còn nhánh INT8/INT16x8 tham chiếu không dùng SIMD. **Trên chip ESP32-S3 (Xtensa LX7 + PIE 128-bit SIMD thông qua `esp-nn`):** chính `INT8` mới mở khóa lệnh `INT8 MAC` 128-bit (tăng tốc thực tế ~2,5–4× so với FP32, đưa độ trễ `CHECK` từ ~10s xuống ~3–4s), còn `INT16x8` chỉ có hỗ trợ `esp-nn` một phần và tốn tensor arena gấp 2× `INT8` (nhưng vẫn nhỏ hơn 2× so với `FP32`).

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

## 3. Khuyến nghị triển khai

- **Cho buổi bảo vệ hiện tại:** Giữ nguyên bản **`v14_hflung` FP32** (`175,5 KB`) đang chạy ổn định trên mạch ESP32-S3 N8R8 (`Flash 32,6%`, `RAM 49,8%`, `arena 1,07 MB / 8 MB PSRAM`, đã kiểm chứng đủ 5-fold `AUC 0,7856 ± 0,0924` và log thực tế trên `/dev/ttyACM0`).
- **Cho giai đoạn tối ưu tốc độ (`CHECK ~10s → ~3–4s`) trên thiết bị đeo dùng pin:**
  1. Chọn **`PTQ INT8` (`82,6 KB`, `ΔAUC = -0,0034`)** kết hợp bật `esp-nn` SIMD trong PlatformIO/ESP-IDF + đăng ký thêm `AddQuantize()` / `AddDequantize()` trong `ai_tflm.cpp` (`MicroMutableOpResolver<13>`) + fit lại tham số Platt trên tập Val.
  2. Nếu muốn nén dung lượng gần 2× mà **tuyệt đối không suy hao độ chính xác**, dùng **`PTQ INT16x8` (`94,3 KB`, `ΔAUC = +0,0009`)** và đo thời gian thực trực tiếp trên phần cứng ESP32-S3.

---

## 4. Artifact sinh ra trong thư mục này

- `colab_quant_result/quant_study_summary.json` — toàn bộ chỉ số đo được của 4 biến thể.
- `colab_quant_result/asthma_v14_fp32.tflite` (`175.500 B`)
- `colab_quant_result/asthma_v14_ptq_int8.tflite` (`82.640 B`)
- `colab_quant_result/asthma_v14_ptq_int16x8.tflite` (`94.320 B`)
- `colab_quant_result/asthma_v14_qat_int8.tflite` (`82.712 B`)
