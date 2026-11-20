# Bộ 18 Câu Hỏi Phản Biện Hội Đồng & Khung Trả Lời Chuẩn

> **Nguyên tắc trả lời:** luôn đi theo đúng 4 bước **Kết luận → Số liệu → Minh chứng → Giới hạn**.

---

## Nhóm A — Dữ liệu, Chống rò rỉ & Đánh giá khoa học

### Q01. Nhóm không có bệnh nhân hen thật thì làm sao chứng minh AI nhận diện đúng?
- **Kết luận:** Đánh giá khách quan bằng 5-fold chia tách hoàn toàn theo bệnh nhân trên dữ liệu lâm sàng công khai (ICBHI), kết hợp kiểm thử phần cứng vòng kín qua mic INMP441.
- **Số liệu:** `AUC = 0.7856 ± 0.0924`, `Normal recall = 90.1% ± 6.9%`, `Precision @.3132 = 61.6% ± 12.8%`, `Board cough recall = 90.9%` trên 118 bệnh nhân ICBHI (11.196 cửa sổ sạch 1×).
- **Minh chứng:** `colab_v14_result/V14_REPORT.md`, `tools/train_kfold_patient.py`.
- **Giới hạn:** Chưa có thử nghiệm lâm sàng trực tiếp trên bệnh nhân hen bằng mic INMP441; đề tài định vị là nguyên mẫu hỗ trợ theo dõi/sàng lọc sơ bộ.

### Q02. Làm sao đảm bảo không có rò rỉ dữ liệu (data leakage) giữa train và test?
- **Kết luận:** Chia tách cứng ở cấp độ bệnh nhân (`patient-disjoint`), 0 bệnh nhân trùng lặp giữa train/val/test ở tất cả các nguồn; dữ liệu mở rộng HF_Lung_V1 chỉ đưa vào tập train.
- **Số liệu:** 118 bệnh nhân ICBHI chia 5 fold phân tầng (23–24 bn/fold, 2.238–2.241 cửa sổ/fold, tỷ lệ wheeze đều `27.0–27.2%`, `overlap = 0`).
- **Minh chứng:** `tools/train_kfold_patient.py` (từ chối chạy nếu thiếu cờ `is_noisy`), `colab_kfold_clean_result/KFOLD_CLEAN_REPORT.md`.
- **Giới hạn:** Nếu sau này thu replay `replay_clips/` đưa vào train, bắt buộc giữ đúng mã bệnh nhân gốc (`pat103` → `p103`) để kế thừa đúng split.

### Q03. Tại sao trước đây có bản v10 ghi AUC 0.832, k-fold cũ ghi 0.628, còn bản cuối lại báo 0.786?
- **Kết luận:** Nhóm chủ động kiểm toán lại và phát hiện 2 sai lệch đo lường cũ, sau đó chuẩn hóa lại toàn bộ trên cùng 1 thước đo 5-fold sạch + phân tầng.
- **Số liệu:** K-fold cũ (`0.628`) bị lỗi tái sử dụng `features.npz` chứa cửa sổ trộn nhiễu 2× lọt vào test và lệch tỷ lệ wheeze `5%–48%`; khi sửa sạch, cùng cấu hình baseline tăng lên `0.6932 ± 0.0781`. Từ mốc nền đó, các cải tiến kiến trúc + KD + HF_Lung_V1 nâng đều lên `0.7856 ± 0.0924`.
- **Minh chứng:** `colab_kfold_clean_result/KFOLD_CLEAN_REPORT.md`, `colab_v14_result/V14_REPORT.md`.
- **Giới hạn:** Mọi so sánh đáng tin phải dựa trên `mean ± std` qua 5 fold, không so 1 split đơn lẻ.

### Q04. Tại sao bỏ SPRSound (nhi khoa 8 kHz) mà lại thêm HF_Lung_V1 (người lớn)?
- **Kết luận:** Dựa hoàn toàn trên thực nghiệm A/B có kiểm soát, không đoán cảm tính.
- **Số liệu:** A/B cùng split `795886c19817c241` chứng minh SPRSound (nhi khoa 8 kHz) cho `ΔAUC = -0.0018` (không có lợi). Ngược lại, thêm 5.000 cửa sổ người lớn HF_Lung_V1 (CC BY 4.0, 279 bệnh nhân, ống nghe Littmann 3200 + patch đeo) kéo 5-fold ICBHI tăng từ `0.7723 → 0.7856` và `Normal recall` từ `86.3% → 90.1%`.
- **Minh chứng:** `colab_ab_result/AB_REPORT.md`, `colab_v14_result/V14_REPORT.md`.
- **Giới hạn:** HF_Lung_V1 chỉ lọc 5.000 cửa sổ thuần wheeze/normal sạch, bỏ crackle/rhonchi/stridor.

### Q05. Tại sao trên tập `val_icbhi` của bản final AUC là `0.8804` nhưng nhóm chỉ báo cáo `0.7856`?
- **Kết luận:** Giữ tính trung thực khoa học: `0.8804` đo trên tập `val` dùng để chọn `best_epoch` và fit Platt nên luôn lạc quan; `0.7856 ± 0.0924` là trung bình out-of-fold trên cả 118 bệnh nhân chưa từng thấy.
- **Số liệu:** 5 fold test của `v14_hflung`: `0.8822, 0.8489, 0.7596, 0.6439, 0.7932` → `0.7856 ± 0.0924`.
- **Minh chứng:** `colab_v14_result/v14_cv_summary.json`, `colab_v14_result/v14_final_metrics.json`.
- **Giới hạn:** Phương sai giữa nhóm bệnh nhân vẫn còn `±0.092` (fold 3 khó nhất `0.644`).

---

## Nhóm B — Kiến trúc AI, TinyML & Huấn luyện

### Q06. Tại sao model chỉ 175.5 KB lại đạt `0.7856`, tiệm cận MobileNetV2 ~9 MB (`0.8056`)?
- **Kết luận:** Nhờ thiết kế kiến trúc riêng cho hình thái phổ khò khè kết hợp Knowledge Distillation và cân bằng bệnh nhân.
- **Số liệu:** Tiến hóa trên cùng 5-fold sạch: Baseline DS-CNN (`0.6932`) → `+Mixup/L2/Cosine` (`0.7192`) → `+Kernel 3×5 + SE + Res + Dual Avg+Max Pool` (`0.7545`) → `+Patient-balance + Joint ckpt + Focal` (`0.7650`) → `+MobileNetV2 KD` (`0.7723`) → `+HF_Lung_V1` (`0.7856`).
- **Minh chứng:** `tools/train_v12_final.py`, `tools/train_v13_m1_kd.py`, `tools/train_v14_hflung.py`.
- **Giới hạn:** Vẫn kém Teacher 9 MB khoảng ~2 điểm AUC do giới hạn dung lượng trên vi điều khiển.

### Q07. Vì sao dùng Dual Pooling (Avg + Max) thay vì GlobalAveragePooling2D thông thường?
- **Kết luận:** Tiếng khò khè thường chỉ kéo dài 0.4–1.0 giây trong cửa sổ 5 giây; nếu chỉ lấy trung bình (`GAP`), 80% khoảng thở bình thường sẽ làm loãng tín hiệu khò khè.
- **Số liệu:** Khi chuyển từ `v12_reg` (chỉ GAP) sang `v12_arch_final` (thêm Dual Avg+Max + 3×5 + SE), 5-fold AUC nhảy từ `0.7192 → 0.7545` (+3.5 điểm).
- **Minh chứng:** `tools/train_v12_final.py` (`MaxPooling2D(4,8) → GAP`, không cần op `REDUCE_MAX` hay `RESHAPE`).
- **Giới hạn:** Không dùng được `GlobalMaxPooling2D` trực tiếp vì `REDUCE_MAX` chưa đăng ký trong TFLM firmware; đã thay tương đương bằng `MaxPool2D + GAP`.

### Q08. Vì sao chọn mô hình 2 đầu ra (3 lớp Softmax + Sigmoid Wheeze có Platt Calibration)?
- **Kết luận:** Tách rõ bài toán phân biệt 3 loại âm thanh (`Normal / Cough / Wheeze`) với bài toán phát hiện khò khè có xác suất hiệu chuẩn đáng tin cậy.
- **Số liệu:** Sau khi thêm Joint Checkpoint (`0.7·AUC + 0.3·bal_acc`) và KD, `head_mismatch` giảm hơn một nửa (từ `358 → 168`) và trên board test `head_mismatch = 0`.
- **Minh chứng:** `ASTHMA_AIOT/firmware/main/ai_tflm.cpp`, `colab_v14_result/v14_final_metrics.json`.
- **Giới hạn:** Hệ số Platt (`a=2.1993, b=-0.4706`) fit trên ống nghe ICBHI; khi triển khai dài hạn với vỏ mic INMP441 cần hiệu chuẩn lại trên mẫu thực địa.

### Q09. Tại sao không dùng `BOARD_REPEAT = 8` hay tăng mạnh trộn nhiễu để cứu `board_normal_recall`?
- **Kết luận:** Cả 2 giả thuyết đều đã được chạy A/B có kiểm soát và bị bác bỏ bằng số liệu.
- **Số liệu:** `BOARD_REPEAT=8` làm AUC ICBHI tụt `0.6461 → 0.5606` và `board_normal_recall` tụt `73.5% → 67.7%`; tắt `noise_pool` làm `head_mismatch` tăng từ `8 → 249`.
- **Minh chứng:** `colab_board_result/BOARD_REPORT.md`, `colab_noise_result/NOISE_REPORT.md`.
- **Giới hạn:** ~29% thở thường trên board nhầm sang `cough` (nhưng **không** báo nhầm `wheeze`); cần bổ sung thêm mẫu nhiễu phòng/tiếng nói đa dạng hơn từ INMP441 ở giai đoạn sau.

### Q10. Tại sao giữ model Float32 (175.5 KB) mà không ép lượng tử hóa INT8? Nhóm có đo thử INT8 / INT16x8 / QAT chưa?
- **Kết luận:** ESP32-S3 N8R8 có sẵn 8 MB PSRAM và 8–16 MB Flash nên bản Float32 chạy vừa khít và an toàn nhất cho đợt bảo vệ; đồng thời nhóm **đã khảo sát đầy đủ 4 biến thể** (`FP32`, `PTQ INT8`, `PTQ INT16x8`, `QAT INT8`) bằng `tf.lite.Interpreter` thật để sẵn sàng tối ưu tốc độ cho giai đoạn 2.
- **Số liệu:** Bản FP32 hiện tại chỉ dùng `32.6%` Flash, `49.8%` RAM nội, arena `1.07 MB / 8 MB` PSRAM. Trong thực nghiệm lượng tử hóa trên 2.241 mẫu ICBHI sạch (Fold 0):
  - `FP32`: `175.5 KB`, `AUC = 0.8735`, `Board cough = 91.4%`.
  - `PTQ INT16x8` (thuần): `94.3 KB` (`-46.3%`), **`AUC = 0.8744` (`Δ = +0.0009`)**, `Normal recall = 94.2%`, `Board cough = 91.4%`, `0` op lạ.
  - `PTQ INT8`: `82.6 KB` (`-52.9%`), **`AUC = 0.8701` (`Δ = -0.0034`)**, `Prec@.3132 = 67.1%` (sau fit lại Platt), `0` op lạ — là ứng viên số 1 để bật `esp-nn` SIMD rút độ trễ `CHECK` từ ~10s xuống ~3–4s.
  - `QAT INT8` (STE 10 ep): `82.7 KB`, `AUC = 0.8667` (`Δ = -0.0068`) — chứng minh `PTQ INT8` per-channel hiệu chuẩn bằng 300 mẫu train phân tầng đã đủ tốt và cần fit lại Platt khi đổi sang INT8.
- **Đo thực tế trực tiếp trên chip ESP32-S3 (240 MHz, `/dev/ttyACM0`):**
  - `FP32` (`tflite-micro`): `Lat = 3.865 ms`, `blk_cham (3 cửa sổ) = 16,78 s`, `ARENA = 1.067.964 B`.
  - `PTQ INT8` (chưa bật `ESP-NN`): `Lat = 4.373 ms` (chậm hơn 13% vì kernel C++ tham chiếu không dùng SIMD), `ARENA = 276.700 B`.
  - **`PTQ INT8 + ESP-NN S3 SIMD`** (`ESP_TF 2.1.2`, cờ `-DESP_NN=1 -DCONFIG_NN_OPTIMIZED=1 -DARCH_ESP32_S3=1`): **`Lat = 784 ms` (nhanh gấp 4,93×!)**, **`blk_cham = 7,54 s`**, **`ARENA = 275.644 B` (giảm 3,87×!)**, `EV=NORMAL 80,1%`, 0 crash.
- **Minh chứng:** `colab_quant_result/QUANT_REPORT.md`, `colab_quant_result/quant_study_summary.json`, `Defense_Package/Hardware_Log_v14.txt`.
- **Giới hạn:** Khi mở rộng kiểm chứng lên bản `v14_hflung` đa miền (`ICBHI + 5.000 HF_Lung_V1`), `PTQ INT8` bị nén dải động kích hoạt (`val_AUC 0.8984 → 0.8093`, `Normal recall 92.4% → 52.0%`), trong khi `PTQ INT16x8` giữ nguyên **100%** độ chính xác (`val_AUC = 0.8986`, `Normal recall = 92.2%`, `Board flag = 0/69`) nhưng `ESP_TF 2.1.2` chưa hỗ trợ `FULLY_CONNECTED INT16×INT8` (`input=int16 != filter=int8`). Do đó giữ **`FP32 v14_hflung`** là quyết định tối ưu có đầy đủ bằng chứng phần cứng–phần mềm!

---

## Nhóm C — Phần cứng ESP32-S3, DSP & Độ tin cậy

### Q11. Làm sao đảm bảo khối SE và Dual Pooling chạy được trên TFLite Micro mà không lỗi op?
- **Kết luận:** Đã thiết kế lại SE bằng `GAP(keepdims=True) + Conv2D(1×1)` và Dual Pool bằng `MaxPool2D + GAP`, kiểm tra tự động tắt delegate XNNPACK ngay sau khi convert.
- **Số liệu:** Model chỉ dùng đúng **9 op chuẩn** (`ADD, CONV_2D, DEPTHWISE_CONV_2D, FULLY_CONNECTED, LOGISTIC, MAX_POOL_2D, MEAN, MUL, SOFTMAX`), `unsupported_tflm_ops = []`, `AllocateTensors()` thành công ngay lần nạp đầu.
- **Minh chứng:** `tools/train_v12_final.py` (`inspect_tflite_ops`), `Defense_Package/Hardware_Log_v14.txt`.
- **Giới hạn:** Cần giữ đúng phiên bản `tflite-micro` / guard `#if __has_include` cho `schema_generated.h`.

### Q12. Tại sao chọn dải lọc 100–2000 Hz? Có thử cấu hình DSP khác không?
- **Kết luận:** Dải 100–2000 Hz bao phủ hầu hết năng lượng tiếng khò khè (100–1600 Hz) và loại bỏ nhiễu 50 Hz điện lưới + nhiễu cao tần >2 kHz.
- **Số liệu:** DSP trên ESP32-S3 tốn `~844 ms` (`pcm+pad 12ms`, `gate 67ms`, `norm+sos+pre 92ms`, `mel 673ms`). Nhóm đã chạy A/B 5-fold giữa `F0` (`64 Mel / FFT 1024 / pre=0.97`) và `C4` (`40 Mel / FFT 2048 / pre=0`): trên cùng kiến trúc Student TinyML, `F0` vượt `C4` tới **+5.0 điểm AUC** (`0.7723` vs `0.7222`) và **+8.2 điểm Recall @.3132** (`62.9%` vs `54.7%`) vì `40 Mel` sau 4 tầng `MaxPool2D(2)` chỉ còn 2 hàng tần số.
- **Minh chứng:** `dsp_utils.py`, `ASTHMA_AIOT/firmware/main/ai_dsp.h`, `colab_c4_result/C4_REPORT.md`, `Defense_Package/Hardware_Log_v14.txt`.
- **Giới hạn:** Chưa tối ưu FFT bằng thư viện SIMD `esp-dsp` (tối ưu này có thể kéo `mel` từ 673 ms xuống <50 ms).

### Q13. Phòng yên tĩnh tại sao mạch vẫn đo được `RMS ~ 0.01–0.023`? Có bị tự kích hoạt `MONITOR` không?
- **Kết luận:** Mic MEMS INMP441 rất nhạy với tiếng quạt/điều hòa/nhiễu USB; nhóm đã đo thực tế và nâng ngưỡng kích hoạt `AI_VAD_THRESH` lên `0.035`.
- **Số liệu:** Nền phòng đo thật `0.009–0.026` < `AI_VAD_THRESH = 0.035`; chạy `CHECK` ra `normal = 75.9%`, `wheeze = 1.8%` (thấp hơn `T_ALERT = 16.65%` gần 10 lần).
- **Minh chứng:** `Train_last/esp32_headers/ai_config.h`, `Defense_Package/Hardware_Log_v14.txt`.
- **Giới hạn:** Ở môi trường rất ồn (quán đông, ngoài đường), nên dùng chế độ `CHECK` chủ động thay vì `MONITOR` tự động.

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
- **Minh chứng:** `dashboard/session_tracker.py`, `tests/test_session_tracker.py` (`38/38 passed`).
- **Giới hạn:** Ngưỡng phiên (`15%`, `SpO2 < 94%`) là ngưỡng tham khảo kỹ thuật, cần bác sĩ tinh chỉnh theo từng bệnh nhân nếu ứng dụng lâm sàng.

### Q16. Tại sao không train AI cho cảm biến môi trường (PM2.5, nhiệt độ, độ ẩm)?
- **Kết luận:** Áp dụng kiến trúc lai (Hybrid: TinyML cho âm thanh + Rule-based chuẩn EPA/WHO cho môi trường) là hợp lý và minh bạch nhất khi chưa có nhật ký dài hạn của bệnh nhân thật.
- **Số liệu:** Ngưỡng tích hợp sẵn trong `SessionTracker`: `PM2.5 >= 35 / 55 µg/m³`, độ ẩm `>= 80%` hoặc `<= 30%`, tự gắn cảnh báo tác nhân kích phát vào thẻ phiên & thông báo đẩy FCM.
- **Minh chứng:** `dashboard/session_tracker.py`, `dashboard/firebase_sink.py`.
- **Giới hạn:** Chưa cá nhân hóa trọng số tác nhân theo từng bệnh nhân (thuộc hướng phát triển tương lai).

### Q17. Bảo mật dữ liệu sức khỏe trên đường truyền được xử lý thế nào?
- **Kết luận:** Mã hóa xác thực đầu cuối giữa Node và Gateway bằng AES-128-GCM, chống phát lại (replay attack) bằng bộ đếm `seq` đơn điệu lưu NVS, và phân quyền đọc Firestore theo allowlist đăng nhập.
- **Số liệu:** PSK riêng mỗi cặp Node–Gateway, Firestore rules chỉ cho phép tài khoản nằm trong `/allowlist/{uid}` đọc dữ liệu (`allow write: if false` từ client).
- **Minh chứng:** `Docs_NCKH/Encrypt_AES-128-GCM.md`, `web/firestore.rules`, `ASTHMA_AIOT/firmware/main/secure_link.cpp`.
- **Giới hạn:** MQTT nội bộ LAN dùng QoS0; khi đưa ra Internet cần bật TLS + tài khoản MQTT và xoay token trước khi triển khai hiện trường.

### Q18. Muốn thương mại hóa / dùng hằng ngày ngoài đời thật cần nâng cấp gì tiếp theo?
- **Kết luận:** Ưu tiên 3 hướng kỹ thuật–lâm sàng thay vì chỉ ép thêm vài % trên tập ICBHI.
- **Số liệu / Hạng mục:** (1) Vỏ in 3D có chụp âm học cách âm phòng & thu thêm lớp tiếng ngáy/tiếng nói qua INMP441; (2) Thử nghiệm lâm sàng có hội đồng y đức để hiệu chuẩn ngưỡng trên bệnh nhân hen thật; (3) Tối ưu tốc độ bằng `esp-dsp` (giảm Mel từ 673 ms xuống <50 ms) và đánh giá lượng tử hóa INT8 cho bản đeo dùng pin.
- **Minh chứng:** Đã triển khai sẵn khung đánh giá 5-fold sạch, pipeline replay và bộ báo cáo PDF/CSV cho bác sĩ trên `web/`.
- **Giới hạn:** Sản phẩm hiện ở mức nguyên mẫu nghiên cứu TRL 4–5, chưa đạt chứng nhận thiết bị y tế.
