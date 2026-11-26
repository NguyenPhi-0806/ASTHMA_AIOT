# Bộ 18 Câu Hỏi Phản Biện Hội Đồng & Khung Trả Lời Chuẩn

> **Nguyên tắc trả lời:** luôn đi theo đúng 4 bước **Kết luận → Số liệu → Minh chứng → Giới hạn**.

---

## Nhóm A — Dữ liệu, Chống rò rỉ & Đánh giá khoa học

### Q01. Nhóm không có bệnh nhân hen thật thì làm sao chứng minh AI nhận diện đúng?
- **Kết luận:** Đánh giá khách quan bằng 5-fold chia tách hoàn toàn theo bệnh nhân trên dữ liệu lâm sàng công khai (ICBHI), kết hợp kiểm thử phần cứng vòng kín qua mic INMP441.
- **Số liệu:** Bản triển khai `v15_qfriendly` INT8 (`78.3 KB`) đạt `AUC = 0.8188 ± 0.0811`, `Normal recall = 87.6% ± 7.0%`, `Precision @.3132 = 65.7% ± 15.6%`, `Board cough recall = 88.6%` trên 118 bệnh nhân ICBHI (11.196 cửa sổ sạch 1×), vượt bản `v14_hflung` FP32 trước đó (`0.7856 ± 0.0924`).
- **Minh chứng:** `colab_v15_result/V15_REPORT.md`, `colab_v14_result/V14_REPORT.md`, `tools/train_kfold_patient.py`.
- **Giới hạn:** Chưa có thử nghiệm lâm sàng trực tiếp trên bệnh nhân hen bằng mic INMP441; đề tài định vị là nguyên mẫu hỗ trợ theo dõi/sàng lọc sơ bộ.

### Q02. Làm sao đảm bảo không có rò rỉ dữ liệu (data leakage) giữa train và test?
- **Kết luận:** Chia tách cứng ở cấp độ bệnh nhân (`patient-disjoint`), 0 bệnh nhân trùng lặp giữa train/val/test ở tất cả các nguồn; dữ liệu mở rộng HF_Lung_V1 chỉ đưa vào tập train.
- **Số liệu:** 118 bệnh nhân ICBHI chia 5 fold phân tầng (23–24 bn/fold, 2.238–2.241 cửa sổ/fold, tỷ lệ wheeze đều `27.0–27.2%`, `overlap = 0`).
- **Minh chứng:** `tools/train_kfold_patient.py` (từ chối chạy nếu thiếu cờ `is_noisy`), `colab_kfold_clean_result/KFOLD_CLEAN_REPORT.md`.
- **Giới hạn:** Nếu sau này thu replay `replay_clips/` đưa vào train, bắt buộc giữ đúng mã bệnh nhân gốc (`pat103` → `p103`) để kế thừa đúng split.

### Q03. Tại sao trước đây có bản v10 ghi AUC 0.832, k-fold cũ ghi 0.628, còn bản chốt v15 đạt 0.8188?
- **Kết luận:** Nhóm chủ động kiểm toán lại và phát hiện 2 sai lệch đo lường cũ, sau đó chuẩn hóa toàn bộ lộ trình (`Baseline → v12 → v13 → v14 → v15_qfriendly INT8`) trên cùng 1 thước đo 5-fold sạch + phân tầng.
- **Số liệu:** K-fold cũ (`0.628`) bị lỗi tái sử dụng `features.npz` chứa cửa sổ trộn nhiễu 2× lọt vào test và lệch tỷ lệ wheeze `5%–48%`; khi sửa sạch, cùng cấu hình baseline đạt `0.6932 ± 0.0781`. Từ mốc nền đó, các cải tiến kiến trúc + KD + HF_Lung_V1 đưa `v14_hflung` FP32 lên `0.7856 ± 0.0924`, và chuẩn hóa `SeparableConv2D → BN → ReLU6` + QAT INT8 nâng bản chốt `v15_qfriendly` lên **`0.8188 ± 0.0811`** (`+12.56` điểm AUC).
- **Minh chứng:** `colab_kfold_clean_result/KFOLD_CLEAN_REPORT.md`, `colab_v14_result/V14_REPORT.md`, `colab_v15_result/V15_REPORT.md`.
- **Giới hạn:** Mọi so sánh đáng tin phải dựa trên `mean ± std` qua 5 fold, không so 1 split đơn lẻ.

### Q04. Tại sao bỏ SPRSound (nhi khoa 8 kHz) mà lại thêm HF_Lung_V1 (người lớn)?
- **Kết luận:** Dựa hoàn toàn trên thực nghiệm A/B có kiểm soát, không đoán cảm tính.
- **Số liệu:** A/B cùng split `795886c19817c241` chứng minh SPRSound (nhi khoa 8 kHz) cho `ΔAUC = -0.0018` (không có lợi). Ngược lại, thêm 5.000 cửa sổ người lớn HF_Lung_V1 (CC BY 4.0, 279 bệnh nhân, ống nghe Littmann 3200 + patch đeo) kéo 5-fold ICBHI tăng từ `0.7723 → 0.7856` và `Normal recall` từ `86.3% → 90.1%`.
- **Minh chứng:** `colab_ab_result/AB_REPORT.md`, `colab_v14_result/V14_REPORT.md`.
- **Giới hạn:** HF_Lung_V1 chỉ lọc 5.000 cửa sổ thuần wheeze/normal sạch, bỏ crackle/rhonchi/stridor.

### Q05. Tại sao trên tập `val_icbhi` của bản final AUC là `0.9155` (`v15`) / `0.8804` (`v14`) nhưng nhóm chỉ báo cáo `0.8188` (`v15`) / `0.7856` (`v14`)?
- **Kết luận:** Giữ tính trung thực khoa học: số đo trên `val_icbhi` dùng để chọn `best_epoch` và fit Platt nên luôn lạc quan hơn; số báo cáo chính thức là trung bình out-of-fold trên cả 118 bệnh nhân chưa từng thấy.
- **Số liệu:**
  - Bản chốt `v15_qfriendly` INT8: 5 fold test đạt `0.8831, 0.8313, 0.8269, 0.6806, 0.8720` → **`0.8188 ± 0.0811`** (trên cả 5 fold, `PTQ INT8 == QAT INT8` vì BN-fold + ReLU6 đã đạt 0 suy hao ngay `ep 0`; ở bản Final 80/20 `val_icbhi = 0.9155`, QAT `ep 8` cải thiện thêm `Normal recall 92.2% → 94.2%`, `Prec @.3132 70.4% → 72.4%`).
  - Bản `v14_hflung` FP32 trước đó: 5 fold test đạt `0.8822, 0.8489, 0.7596, 0.6439, 0.7932` → `0.7856 ± 0.0924` (bản final `E10` `val = 0.8804`, còn bản train lại trong đợt khảo sát lượng tử hóa `v14_hflung_int8_metrics.json` `val = 0.8984` do khác seed).
- **Minh chứng:** `colab_v15_result/v15_cv_summary.json`, `colab_v15_result/v15_final_metrics.json`, `colab_v14_result/v14_cv_summary.json`.
- **Giới hạn:** Phương sai giữa nhóm bệnh nhân vẫn còn `±0.081` ở `v15` (fold 3 khó nhất `0.681`, cải thiện từ `0.644` ở `v14`).

---

## Nhóm B — Kiến trúc AI, TinyML & Huấn luyện

### Q06. Tại sao model chỉ 78.3 KB INT8 (`v15_qfriendly`) lại đạt `0.8188`, vượt cả Teacher MobileNetV2 ~9.4 MB (`0.7989` / `0.8056`)?
- **Kết luận:** Nhờ thiết kế kiến trúc riêng cho hình thái phổ khò khè kết hợp Knowledge Distillation, mở rộng dữ liệu người lớn HF_Lung_V1 và chuẩn hóa khối `SeparableConv2D → BN → ReLU6` thân thiện lượng tử hóa.
- **Số liệu:** Tiến hóa trên cùng 5-fold sạch: Baseline DS-CNN (`0.6932`) → `+Mixup/L2/Cosine` (`0.7192`) → `+Kernel 3×5 + SE + Res + Dual Avg+Max Pool` (`0.7545`) → `+Patient-balance + Joint ckpt + Focal` (`0.7650`) → `+MobileNetV2 KD` (`0.7723`) → `+HF_Lung_V1 v14 FP32` (`0.7856`, Teacher lượt v14 `0.8056 ± 0.0763`) → **`v15_qfriendly` BN-fold + ReLU6 INT8 (`0.8188 ± 0.0811`, `ΔAUC = +0.0002 ± 0.0004` vs FP32, vượt Teacher lượt v15 `0.7989 ± 0.0805` lẫn lượt v14 `0.8056`)**.
- **Minh chứng:** `tools/train_v12_final.py`, `tools/train_v13_m1_kd.py`, `tools/train_v14_hflung.py`, `tools/train_v15_qfriendly_int8.py`.
- **Giới hạn:** Phương sai giữa nhóm bệnh nhân vẫn còn `±0.081` (fold 3 khó nhất `0.681`, đã tăng từ `0.644` ở `v14`).

### Q07. Vì sao dùng Dual Pooling (Avg + Max) thay vì GlobalAveragePooling2D thông thường?
- **Kết luận:** Tiếng khò khè thường chỉ kéo dài 0.4–1.0 giây trong cửa sổ 5 giây; nếu chỉ lấy trung bình (`GAP`), 80% khoảng thở bình thường sẽ làm loãng tín hiệu khò khè.
- **Số liệu:** Khi chuyển từ `v12_reg` (chỉ GAP) sang `v12_arch_final` (thêm Dual Avg+Max + 3×5 + SE), 5-fold AUC nhảy từ `0.7192 → 0.7545` (+3.5 điểm).
- **Minh chứng:** `tools/train_v12_final.py` (`MaxPooling2D(4,8) → GAP`, không cần op `REDUCE_MAX` hay `RESHAPE`).
- **Giới hạn:** Không dùng được `GlobalMaxPooling2D` trực tiếp vì `REDUCE_MAX` chưa đăng ký trong TFLM firmware; đã thay tương đương bằng `MaxPool2D + GAP`.

### Q08. Vì sao chọn mô hình 2 đầu ra (3 lớp Softmax + Sigmoid Wheeze có Platt Calibration)?
- **Kết luận:** Tách rõ bài toán phân biệt 3 loại âm thanh (`Normal / Cough / Wheeze`) với bài toán phát hiện khò khè có xác suất hiệu chuẩn đáng tin cậy.
- **Số liệu:** Sau khi thêm Joint Checkpoint (`0.7·AUC + 0.3·bal_acc`) và KD, `head_mismatch` trung bình 5-fold giảm hơn một nửa (từ `358` → `168` ở `v14` → `131` ở `v15`); trên 69 mẫu board test, `head_mismatch = 1/69` ở `v15_qf QAT INT8` (`0/69` ở `v14`).
- **Minh chứng:** `ASTHMA_AIOT/firmware/main/ai_tflm.cpp`, `colab_v15_result/v15_final_metrics.json`, `Defense_Package/frozen_thresholds/classification_threshold.json`.
- **Giới hạn:** Hệ số Platt bản chốt `v15` (`a=2.2071, b=-0.0797`) fit trên `val_icbhi` (2.241 mẫu ống nghe); khi triển khai dài hạn với vỏ mic INMP441 cần hiệu chuẩn lại trên mẫu thực địa.

### Q09. Tại sao không dùng `BOARD_REPEAT = 8` hay tăng mạnh trộn nhiễu để cứu `board_normal_recall`?
- **Kết luận:** Cả 2 giả thuyết đều đã được chạy A/B có kiểm soát và bị bác bỏ bằng số liệu.
- **Số liệu:** `BOARD_REPEAT=8` làm AUC ICBHI tụt `0.6461 → 0.5606` và `board_normal_recall` tụt `73.5% → 67.7%`; tắt `noise_pool` làm `head_mismatch` tăng từ `8 → 249`.
- **Minh chứng:** `colab_board_result/BOARD_REPORT.md`, `colab_noise_result/NOISE_REPORT.md`.
- **Giới hạn:** ~29% thở thường trên board nhầm sang `cough` (nhưng **không** báo nhầm `wheeze`); cần bổ sung thêm mẫu nhiễu phòng/tiếng nói đa dạng hơn từ INMP441 ở giai đoạn sau.

### Q10. Nhóm đã lượng tử hóa INT8 thành công chưa? Kết quả so với Float32 và đo thực tế trên ESP32-S3 ra sao?
- **Kết luận:** **Đã lượng tử hóa INT8 thành công và chốt làm bản triển khai mặc định (`v15_qfriendly` QAT INT8, 78,3 KB)** sau khi khắc phục triệt để lỗi sụt đa miền của bản `v14` cũ, đạt tốc độ nhanh gấp **12,81×** và giảm RAM arena **4,89×** mà **không suy hao AUC (`Δ = +0,0002`)**.
- **Số liệu:** Trong khảo sát ban đầu trên kiến trúc `v14` cũ (đặt `ReLU` trước `BN`):
  - Trên miền đơn ICBHI (Fold 0): `FP32` `0,8735`, `PTQ INT16x8` `0,8744` (`+0,0009`), `PTQ INT8` `0,8701` (`-0,0034`), `QAT STE` cũ `0,8667`.
  - Khi mở rộng đa miền `ICBHI + 5.000 HF_Lung_V1`, `v14 PTQ INT8` tụt mạnh (`Val AUC 0,8984 → 0,8093`, `Normal recall 92,4% → 52,0%`) vì `ReLU → BN` không fold được 8 op `MUL/ADD` và kích hoạt vọt lên `47,1` (`scale = 0,1914`), trong khi `PTQ INT16x8` (`0,8986`) bị `ESP_TF 2.1.2` từ chối ở `FULLY_CONNECTED INT16×INT8`.
  - **Giải pháp `v15_qfriendly`:** Chuyển sang `SeparableConv2D(use_bias=False) → BN → ReLU6` + analytical BN folding + Per-Channel/Activation QAT + fit lại Platt (`a=2,2071, b=-0,0797`). Kết quả **5-fold ICBHI sạch đạt `AUC = 0,8188 ± 0,0811` (`Δ = +0,0002 ± 0,0004` so với FP32, vượt `v14` +3,32 điểm)**, 38 op chuẩn (0 op lạ).
- **Đo thực tế trực tiếp trên chip ESP32-S3 (240 MHz, `/dev/ttyACM0`):**
  - `v14_hflung` FP32 (`tflite-micro`): `Lat = 3.865 ms`, `blk_cham (3 cửa sổ) = 16,78 s`, `ARENA = 1.067.964 B`.
  - `v14` PTQ INT8 (chưa bật `ESP-NN`): `Lat = 4.373 ms` (chậm hơn 13% vì kernel C++ tham chiếu không dùng SIMD), `ARENA = 276.700 B`.
  - `v14` PTQ INT8 + `ESP-NN` S3 SIMD (`ESP_TF 2.1.2`): `Lat = 784 ms` (`4,93×`), `blk_cham = 7,54 s`, `ARENA = 275.644 B` (`3,87×`), nhưng bị sụt đa miền (`Val AUC 0,8984 → 0,8093`, `Normal recall 52%`) do `ReLU` đặt trước `BN` (không fold được 8 op `MUL/ADD`, kích hoạt vọt lên `47,1`).
  - **`v15_qfriendly` INT8 (BN-folded + ReLU6 + Per-Channel/Activation QAT + `ESP-NN` S3 SIMD + vá `ai_fc_per_channel.h` + bỏ trùng DSP `ai_session_run_mel`):** Khắc phục triệt để lỗi sụt đa miền — **5-fold ICBHI sạch đạt `AUC = 0,8188 ± 0,0811` (`ΔAUC = +0,0002 ± 0,0004` so với FP32, vượt `v14_hflung` +3,32 điểm và vượt cả Teacher MobileNetV2 9,4 MB `0,7989`)**, `Prec@.3132 = 65,7%`, **78.312 B** (`-55,4%`), **`Lat = 301,8 ± 0,5 ms` (nhanh 12,81× so với FP32!)**, **`ARENA = 218.232 B` (giảm 4,89×!)**, **`blk_cham = 3,79 s` (`3.785,7 ± 0,5 ms`, giảm 4,43× so với `16,78 s`)**, `8/8 NORMAL` (`p_normal = 88,0% ± 2,7%`, `p_wheeze = 0,73% ± 0,32%`), `0` I2S overrun, `0` crash.
- **Minh chứng:** `colab_quant_result/QUANT_REPORT.md`, `colab_v15_result/V15_REPORT.md`, `colab_v15_result/v15_cv_summary.json`, `Defense_Package/Hardware_Log_v14.txt`, `Defense_Package/tier3_hardware_eval.json`, `Defense_Package/tier3_noise_stress_eval.json`, `Defense_Package/deployment_manifest.json`.
- **Giới hạn:** Đã chốt `v15_qfriendly` QAT INT8 làm bản mặc định (SHA-256 `1dc20039...`), kiểm thử tầng 3 yên tĩnh ngắn (`8/8 NORMAL`, `24` cửa sổ, `0` I2S overrun, `E17`) và stress nền phòng ngắn (`room_noise`, `4/4 NORMAL`); cần mở rộng đo dài hạn theo nhiều môi trường phòng (FPR/giờ, recall 3 lớp qua loa theo khoảng cách và thời lượng pin).

---

## Nhóm C — Phần cứng ESP32-S3, DSP & Độ tin cậy

### Q11. Làm sao đảm bảo khối SE và Dual Pooling chạy được trên TFLite Micro mà không lỗi op?
- **Kết luận:** Đã thiết kế lại SE bằng `GAP(keepdims=True) + Conv2D(1×1)` và Dual Pool bằng `MaxPool2D + GAP`, kiểm tra tự động tắt delegate XNNPACK ngay sau khi convert.
- **Số liệu:** Bản chốt `v15_qfriendly` QAT INT8 dùng đúng **11 loại op chuẩn** (`38` graph ops: `ADD, CONV_2D, DEPTHWISE_CONV_2D, DEQUANTIZE, FULLY_CONNECTED, LOGISTIC, MAX_POOL_2D, MEAN, MUL, QUANTIZE, SOFTMAX`; bản FP32 trước đây là 9 loại op), `unsupported_tflm_ops = []`, `AllocateTensors()` thành công ngay lần nạp đầu.
- **Minh chứng:** `tools/train_v15_qfriendly_int8.py`, `Defense_Package/deployment_manifest.json`, `tests/test_deployment_manifest.py`.
- **Giới hạn:** Cần giữ đúng thư viện `ESP_TF@^2.1.2`, bản vá `ai_fc_per_channel.h` và cờ `-DESP_NN=1 -DCONFIG_NN_OPTIMIZED=1 -DARCH_ESP32_S3=1` để giữ tốc độ SIMD `302 ms` và độ khớp on-chip.

### Q12. Tại sao chọn dải lọc 100–2000 Hz? Có thử cấu hình DSP khác không?
- **Kết luận:** Dải 100–2000 Hz bao phủ hầu hết năng lượng tiếng khò khè (100–1600 Hz) và loại bỏ nhiễu 50 Hz điện lưới + nhiễu cao tần >2 kHz.
- **Số liệu:** DSP trên ESP32-S3 tốn `~844 ms` (`pcm+pad 12ms`, `gate 67ms`, `norm+sos+pre 92ms`, `mel 673ms`). Nhóm đã chạy A/B 5-fold giữa `F0` (`64 Mel / FFT 1024 / pre=0.97`) và `C4` (`40 Mel / FFT 2048 / pre=0`): trên cùng kiến trúc Student TinyML, `F0` vượt `C4` tới **+5.0 điểm AUC** (`0.7723` vs `0.7222`) và **+8.2 điểm Recall @.3132** (`62.9%` vs `54.7%`) vì `40 Mel` sau 4 tầng `MaxPool2D(2)` chỉ còn 2 hàng tần số.
- **Minh chứng:** `dsp_utils.py`, `ASTHMA_AIOT/firmware/main/ai_dsp.h`, `colab_c4_result/C4_REPORT.md`, `Defense_Package/Hardware_Log_v14.txt`.
- **Giới hạn:** Chưa tối ưu FFT bằng thư viện SIMD `esp-dsp` (tối ưu này có thể kéo `mel` từ 673 ms xuống <50 ms).

### Q13. Phòng yên tĩnh tại sao mạch vẫn đo được `RMS ~ 0.009–0.025`? Có bị tự kích hoạt `MONITOR` không?
- **Kết luận:** Mic MEMS INMP441 rất nhạy với tiếng quạt/điều hòa/nhiễu USB; nhóm đã đo thực tế và chốt ngưỡng kích hoạt `AI_VAD_THRESH = 0.035` (`AI_Q_MIN_RMS = 0.006`).
- **Số liệu:** Trong bài kiểm thử tầng 3 sau vá FC & bỏ trùng DSP (`E17`, bản `v15_qfriendly` QAT INT8 trên `/dev/ttyACM0`): chạy `8` lượt `CHECK` liên tiếp (`24` cửa sổ 5s yên tĩnh) đều ra `NORMAL` (`8/8`, `p_normal = 88.0% ± 2.7%`, min `83.7%`, `p_wheeze = 0.73% ± 0.32%`, max `1.3% << T_ALERT 16.65%`, biên an toàn `12.8×`, `0` I2S overrun); thêm phiên stress nền phòng `room_noise` (`4` lượt `CHECK` / `12` cửa sổ, `RMS 0.0128–0.0207`) đạt `4/4 NORMAL` (`p_wheeze = 1.45% ± 1.63%`, max `3.9%`).
- **Minh chứng:** `Train_last/esp32_headers/ai_config.h`, `Defense_Package/tier3_hardware_eval.json`, `Defense_Package/tier3_noise_stress_eval.json`, `Defense_Package/frozen_thresholds/vad_trigger.json`.
- **Giới hạn:** Bài đo tầng 3 mới là yên tĩnh ngắn (`8` lượt); ở môi trường rất ồn (quán đông, ngoài đường), nên dùng chế độ `CHECK` chủ động thay vì `MONITOR` tự động.

### Q14. Khi mất WiFi/Internet thì mạch có ngừng hoạt động không?
- **Kết luận:** Không — thiết kế Edge-First: toàn bộ DSP + TinyML chạy cục bộ trên ESP32-S3, kết quả hiện ngay trên OLED và sự kiện được đệm trong hàng đợi 32 bản tin để gửi bù.
- **Số liệu:** Queue Node 32 + Gateway 32 + MQTT uplink 32, chống lặp bằng `(node_id, seq)` lưu bền qua NVS ở cả Gateway (64 mục) và Dashboard (1000 khóa).
- **Minh chứng:** `README.md`, `ASTHMA_AIOT/firmware/main/secure_link.cpp`, `dashboard/store.py`.
- **Giới hạn:** Khi dùng WiFi công cộng đổi kênh liên tục, ESP-NOW sẽ tự đồng bộ lại kênh theo AP mỗi 60s.

---

## Nhóm D — Hệ thống AIoT, Môi trường & Ứng dụng thực tế

### Q15. Nếu 1 cửa sổ 5 giây bị AI nhận nhầm thì hệ thống có spam báo động giả không?
- **Kết luận:** Hệ thống có 3 lớp lọc chống báo giả và thiết kế cảnh báo 2 tầng.
- **Số liệu:** (1) Debounce `2/3` + cooldown `30s` trên ESP32; (2) Tầng 1 chỉ push khẩn khi `wheeze` xác nhận hoặc `SpO2 < 92%`; (3) Tầng 2 tổng hợp **Wheeze Burden % theo phiên 15 phút** (nguy cơ cao khi `n_wheeze >= 3`, `burden >= 15%`, hoặc khò khè kèm `SpO2 < 94%`).
- **Minh chứng:** `dashboard/session_tracker.py`, `tests/test_session_tracker.py` (`5/5 passed`; toàn bộ `tests/`: `80 passed, 12 skipped` do không cài TF cục bộ).
- **Giới hạn:** Ngưỡng phiên (`15%`, `SpO2 < 94%`) là ngưỡng tham khảo kỹ thuật, cần bác sĩ tinh chỉnh theo từng bệnh nhân nếu ứng dụng lâm sàng.

### Q16. Tại sao không train AI cho cảm biến môi trường (PM2.5, nhiệt độ, độ ẩm)?
- **Kết luận:** Áp dụng kiến trúc lai (Hybrid: TinyML cho âm thanh + Rule-based chuẩn EPA/WHO cho môi trường) là hợp lý và minh bạch nhất khi chưa có nhật ký dài hạn của bệnh nhân thật.
- **Số liệu:** Ngưỡng tích hợp sẵn trong `SessionTracker`: `PM2.5 >= 35 / 55 µg/m³`, độ ẩm `>= 80%` hoặc `<= 30%`, tự gắn cảnh báo tác nhân kích phát vào thẻ phiên & thông báo đẩy FCM + Telegram Bot.
- **Minh chứng:** `dashboard/session_tracker.py`, `dashboard/firebase_sink.py`, `dashboard/telegram_sink.py`.
- **Giới hạn:** Chưa cá nhân hóa trọng số tác nhân theo từng bệnh nhân (thuộc hướng phát triển tương lai).

### Q17. Bảo mật dữ liệu sức khỏe trên đường truyền được xử lý thế nào?
- **Kết luận:** Mã hóa xác thực đầu cuối giữa Node và Gateway bằng AES-128-GCM, chống phát lại (replay attack) bằng bộ đếm `seq` đơn điệu lưu NVS, và phân quyền đọc Firestore theo allowlist đăng nhập.
- **Số liệu:** PSK riêng mỗi cặp Node–Gateway, Firestore rules chỉ cho phép tài khoản nằm trong `/allowlist/{uid}` đọc dữ liệu (`allow write: if false` từ client).
- **Minh chứng:** `Docs_NCKH/Encrypt_AES-128-GCM.md`, `web/firestore.rules`, `ASTHMA_AIOT/firmware/main/secure_link.cpp`.
- **Giới hạn:** MQTT nội bộ LAN dùng QoS0; khi đưa ra Internet cần bật TLS + tài khoản MQTT và xoay token trước khi triển khai hiện trường.

### Q18. Muốn thương mại hóa / dùng hằng ngày ngoài đời thật cần nâng cấp gì tiếp theo?
- **Kết luận:** Ưu tiên 3 hướng kỹ thuật–lâm sàng thay vì chỉ ép thêm vài % trên tập ICBHI.
- **Số liệu / Hạng mục:** (1) Vỏ in 3D có chụp âm học cách âm phòng & thu thêm lớp tiếng ngáy/tiếng nói qua INMP441; (2) Mở rộng kiểm thử tầng 3 dài hạn (FPR/giờ đa phòng, recall 3 lớp qua loa theo khoảng cách, đo pin) và thử nghiệm lâm sàng có hội đồng y đức để hiệu chuẩn Platt thực địa; (3) Tối ưu tốc độ DSP Mel bằng SIMD `esp-dsp` (giảm từ `673 ms → <50 ms`, kết hợp với AI INT8 `302 ms` đã triển khai để kéo tổng 1 cửa sổ xuống ~`0.4 s`).
- **Minh chứng:** Đã triển khai sẵn khung đánh giá 5-fold sạch, pipeline replay và bộ báo cáo PDF/CSV cho bác sĩ trên `web/`.
- **Giới hạn:** Sản phẩm hiện ở mức nguyên mẫu nghiên cứu TRL 4–5, chưa đạt chứng nhận thiết bị y tế.
