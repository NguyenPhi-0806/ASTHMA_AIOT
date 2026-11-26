# Báo cáo `v15_qfriendly` INT8 — BN-Folded + ReLU6 + Per-Channel Weight & Activation QAT (21/11/2026)

## 1. Bối cảnh & Nguyên nhân gốc của lỗi sụt `PTQ INT8` đa miền trên `v14_hflung`

Ở bản `v14_hflung` cũ (`tools/train_v12_final.py`), khi lượng tử hóa `PTQ INT8` trên tập đa miền `ICBHI + 5.000 HF_Lung_V1`, độ chính xác tụt mạnh (`Val AUC 0,8984 → 0,8093`, `Normal Recall 92,4% → 52,0%`), trong khi `PTQ INT16x8` giữ nguyên **100%** (`0,8986`). Phân tích đồ thị tensor từng tầng bằng `ai_edge_litert` chỉ ra **2 nguyên nhân gốc**:

1. **BatchNorm không fold được vào `CONV_2D`:** Kiến trúc cũ đặt `SeparableConv2D(..., activation="relu")` **trước** `BatchNormalization()`, khiến TFLite phải giữ lại **8 op `MUL`/`ADD` rời** (mỗi block bị lượng tử hóa lại 3 lần liên tiếp và không chạy được trong kernel `ESP-NN` hợp nhất).
2. **Nổ dải động kích hoạt đa miền (`max = 47,07`):** `ReLU` không chặn đẩy đầu ra Stage 3 lên `37,48` và Stage 4 lên `47,07`, ép `scale` INT8 phình lên `0,1914`. Tầng `SE MEAN` phía sau có tín hiệu thật chỉ trong `[-1,37; 3,23]` nên bị nén xuống còn ~25 mức lượng tử.

---

## 2. Giải pháp `v15_qfriendly` (`tools/train_v15_qfriendly_int8.py`)

1. **Kiến trúc thân thiện INT8 (`BN → ReLU6`):** Đổi toàn bộ 4 tầng sang `SeparableConv2D(use_bias=False, activation=None) → BatchNormalization() → ReLU(max_value=6.0)`, cùng `ReLU6` trên SE squeeze, Residual Add và Dense(128).
   - Toàn bộ 6 tầng BatchNorm được **fold chính xác** vào trọng số `CONV_2D` (đã xác minh `max|diff| = 2,4e-7 .. 4,8e-7` so với bản chưa fold).
   - Mọi `ReLU6` được TFLite **fuse 100%** vào `CONV_2D` / `ADD` / `FULLY_CONNECTED` → **0 op TFLM mới** (`38 ops` tổng cộng, giảm 8 op so với `46 ops` của `v14`).
   - `max_act_scale` giảm một nửa từ `0,1914 → 0,073–0,094` (mọi tầng ReLU6 khóa cứng `scale = 0,0235`, mịn hơn **8×**).
2. **Per-Channel Weight + Activation STE QAT (tương thích Keras 3):** Fake-quant đối xứng INT8 khớp đúng trục per-channel của TFLite (`Depthwise axis=2`, `Conv2D axis=3`, `Dense axis=1`) + fake-quant kích hoạt (`[0,1]`, `[0,6]`, EMA shortcut, `[0,12]`), **chọn checkpoint tốt nhất bằng chính `tf.lite.Interpreter` INT8 thật** trên tập Val.
3. **Hiệu chuẩn lại Platt scaling** riêng cho từng file `.tflite` trên `val_icbhi`.

---

## 3. Kết quả chuẩn 5-fold ICBHI sạch + phân tầng (118 bệnh nhân, 11.196 cửa sổ, 0% rò rỉ)

Đánh giá trực tiếp bằng `tf.lite.Interpreter` thật (tắt delegate XNNPACK), cùng 5 fold với `v14_hflung` (`colab_v15_result/v15_cv_summary.json`):

| Mô hình | Kích thước | Wheeze AUC (5-fold) | ΔAUC vs FP32 | Normal Recall | Recall @.3132 | Precision @.3132 | Board Cough |
|---|---:|---:|---:|---:|---:|---:|---:|
| Teacher MobileNetV2 (tham chiếu) | ~9,4 MB | 0,7989 ± 0,0805 | — | — | — | — | — |
| `v14_hflung` FP32 *(trước đó)* | 175,5 KB | 0,7856 ± 0,0924 | — | 90,10% ± 6,87% | — | 61,62% ± 12,76% | 90,86% |
| **`v15_qf` FP32** *(BN-fold + ReLU6)* | 170,4 KB | **0,8186 ± 0,0811** | 0,0000 | 87,66% ± 7,16% | 66,32% ± 9,70% | **65,84% ± 15,66%** | 88,00% |
| **`v15_qf` PTQ INT8** *(BN-fold + ReLU6)* | **78,3 KB** | **0,8188 ± 0,0811** | **`+0,0002 ± 0,0004`** | 87,61% ± 6,98% | **66,55% ± 9,61%** | 65,71% ± 15,57% | **88,57%** |
| **`v15_qf` QAT INT8** *(Per-Ch + Act STE)* | **78,3 KB** | **0,8188 ± 0,0811** | **`+0,0002 ± 0,0004`** | 87,61% ± 6,98% | **66,55% ± 9,61%** | 65,71% ± 15,57% | **88,57%** |

### Chi tiết từng fold (`FP32` vs `INT8`)

| Fold | Teacher AUC | `v15_qf` FP32 AUC | `v15_qf` INT8 AUC | ΔAUC (INT8−FP32) | INT8 Normal R | INT8 Prec @.3132 | INT8 Mismatch |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0,9268 | 0,8828 | **0,8831** | `+0,0003` | 81,04% | 64,56% | 29 |
| 1 | 0,7385 | 0,8305 | **0,8313** | `+0,0008` | 92,59% | 68,60% | 114 |
| 2 | 0,8124 | 0,8267 | **0,8269** | `+0,0002` | 89,07% | 79,45% | 84 |
| 3 | 0,7232 | 0,6805 | **0,6806** | `+0,0001` | 79,78% | 39,93% | 305 |
| 4 | 0,7937 | 0,8723 | **0,8720** | `−0,0003` | 95,59% | 76,03% | 123 |
| **Mean ± Std** | **0,7989 ± 0,0805** | **0,8186 ± 0,0811** | **0,8188 ± 0,0811** | **`+0,0002 ± 0,0004`** | **87,61% ± 6,98%** | **65,71% ± 15,57%** | — |

**Phát hiện khoa học nổi bật:**
1. Việc sửa đúng thứ tự **`SeparableConv2D → BN → ReLU6`** không chỉ triệt tiêu hoàn toàn suy hao INT8 (`ΔAUC = +0,0002 ± 0,0004` trên đủ 5 fold) mà còn giúp **AUC 5-fold tăng vọt +3,32 điểm** so với `v14_hflung` (`0,7856 → 0,8188`) và **vượt cả Teacher MobileNetV2 9,4 MB (`0,7989`) tới +1,99 điểm** nhờ chặn các outlier đa miền trong quá trình huấn luyện.
2. Trên cả 5 fold CV, `PTQ INT8` sau khi fold BN + ReLU6 đã đạt suy hao bằng 0 ngay ở epoch 0 (nên cơ chế chọn checkpoint thực của QAT giữ nguyên epoch 0); trên tập train 80/20 lớn hơn (`v15_final_metrics.json`), QAT fine-tune (epoch 8) cải thiện thêm độ cân bằng: `Normal Recall 92,23% → 94,19%`, `Prec @.3132 70,39% → 72,44%`, `CoughVID 94,95% → 96,97%` (`Val AUC = 0,9155`, `Δ = −0,0003`, `Platt a=2,2071, b=−0,0797`).

---

## 4. So sánh bản Final 80/20 đa miền (`v14_hflung` vs `v15_qf`)

| Biến thể Final 80/20 (`val_icbhi = 2.241`) | Dung lượng | Số op | Val AUC | ΔAUC vs FP32 | Normal Recall | Prec @.3132 | CoughVID | Board Flag @.3132 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `v14_hflung` FP32 *(cũ)* | 175,5 KB | 43 | 0,8984 | — | 92,42% | 75,99% | 93,94% | 0/69 |
| `v14_hflung` PTQ INT8 *(cũ — bị sụt)* | 82,6 KB | 46 | **0,8093** | **−0,0891** | **51,99%** | 55,50% | 93,94% | 0/69 |
| `v15_qf` FP32 | 170,4 KB | 35 | 0,9158 | 0,0000 | 92,11% | 69,99% | 94,95% | 1/69 |
| `v15_qf` PTQ INT8 | **78,3 KB** | **38** | **0,9157** | **−0,0001** | 92,23% | 70,39% | 94,95% | 1/69 |
| **`v15_qf` QAT INT8** *(đo mạch thật)* | **78,3 KB** | **38** | **0,9155** | **−0,0003** | **94,19%** | **72,44%** | **96,97%** | 1/69 |

---

## 5. Đo thực tế trực tiếp trên ESP32-S3 (`MAC 80:B5:4E:E8:0B:CC`, 240 MHz, `/dev/ttyACM0`)

Biên dịch và nạp qua PlatformIO env `[env:esp32dev]` (`nickjgniklu/ESP_TF@^2.1.2`, cờ `-DESP_NN=1 -DCONFIG_NN_OPTIMIZED=1 -DARCH_ESP32_S3=1`, vá per-channel FC `ai_fc_per_channel.h`, bỏ trùng DSP `ai_session_run_mel`, header `Train_last/esp32_headers/Asthma_Model.h`):

| Cấu hình trên ESP32-S3 240 MHz | Model | Flash | RAM Arena (PSRAM) | Suy luận 1 cửa sổ (`Lat`) | Tổng chấm 3 cửa sổ (`blk_cham`) | Tăng tốc AI |
|---|---:|---:|---:|---:|---:|---:|
| `v14_hflung` FP32 (`tflite-micro`) | 175.500 B | 32,6% (`1.088 KB`) | 1.067.964 B (`1.068 KB`) | 3.865 ms | 16.781 ms | 1,00× |
| `v14` PTQ INT8 + `ESP-NN` *(cũ)* | 82.640 B | 30,3% (`1.012 KB`) | 275.644 B (`276 KB`) | 784 ms | 7.543 ms | 4,93× |
| `v15_qf` QAT INT8 + `ESP-NN` *(trước vá FC / DSP dedup)* | 78.312 B | 30,2% (`1.008 KB`) | 217.196 B (`217 KB`) | 303 ms | 6.098 ms | 12,76× |
| **`v15_qf` QAT INT8 + `ESP-NN` + FC-fix + DSP-dedup *(chốt)*** | **78.312 B** | **30,2%** (`1.009 KB`) | **218.232 B** (`218 KB`) | **301,8 ± 0,5 ms** *(0,30 s)* | **3.785,7 ± 0,5 ms** *(3,79 s)* | **12,81×** |

Tổng hợp 8 lượt CHECK liên tiếp (24 cửa sổ) từ `Defense_Package/tier3_hardware_eval.json`:
```text
[AI] EV=NORMAL (8/8), p_normal=88.0% +/- 2.7%, p_wheeze=0.73% +/- 0.32% (max 1.3% << 16.65%)
[TIM] Lat=301.8 +/- 0.5 ms, blk_cham=3785.7 +/- 0.5 ms, ARENA=218232 B, I2S overruns=0
```

---

## 6. Danh sách artifact sinh ra

- `colab_v15_result/v15_cv_summary.json` & `fold{0..4}_v15.json` — toàn bộ kết quả 5-fold sạch phân tầng (`FP32`, `PTQ INT8`, `QAT INT8`).
- `colab_v15_result/v15_final_metrics.json` — kết quả bản Final 80/20 + bảng `quant_ranges` từng tầng.
- `colab_v15_result/asthma_v15_qf_fp32.tflite` (`170.420 B`)
- `colab_v15_result/asthma_v15_qf_ptq_int8.tflite` (`78.312 B`, SHA-256 `c55f707fc88ffe03...`)
- `colab_v15_result/asthma_v15_qf_qat_int8.tflite` (`78.312 B`, SHA-256 `1dc2003930c8dfac...`)
- `Train_last/esp32_headers/Asthma_Model_v15_qf_qat_int8.h` & `Asthma_Model_v15_qf_ptq_int8.h`
