# Defense Package — Bộ tài liệu bảo vệ NCKH Asthma AIoT (2026)

Bộ tài liệu tổng hợp toàn bộ minh chứng thực nghiệm, số liệu truy vết trực tiếp đến file artifact gốc và bộ câu hỏi phản biện cho buổi bảo vệ đề tài **Asthma AIoT — Hệ thống AIoT hỗ trợ theo dõi hen suyễn chạy TinyML trên ESP32-S3**.

## Cấu trúc thư mục

| File | Mục đích |
|---|---|
| `Evidence_Index.csv` | Bảng chỉ mục truy vết `E01–E21` gắn mọi con số trong báo cáo về đúng file JSON/MD/log gốc |
| `Committee_QnA.md` | 18 câu hỏi phản biện hội đồng hay gặp nhất, trả lời theo khung **Kết luận → Số liệu → Minh chứng → Giới hạn** |
| `Hardware_Log_v14.txt` | Trích lục log biên dịch, nạp mạch và chạy thật trên ESP32-S3 (`v14_hflung` FP32 & bản chốt `v15_qfriendly` QAT INT8) |
| `tier3_hardware_eval.json` | Kết quả đo tầng 3 yên tĩnh ngắn trực tiếp qua mic INMP441 trên ESP32-S3 (`8/8 NORMAL`, `24` cửa sổ, `Lat 301.8 ± 0.5 ms`, `blk_cham 3,785.7 ± 0.5 ms`, `p_wheeze 0.73% ± 0.32%`, `0` I2S overrun) |
| `tier3_noise_stress_eval.json` | Kết quả stress nền phòng (`room_noise`, `4/4 NORMAL`, `12` cửa sổ, `0` báo giả) |
| `static_parity_reference.json` | Vector kiểm thử Tầng 1 on-chip (`[env:esp32s3_parity]`, 6 spectrogram thật, xác minh bản vá `ai_fc_per_channel.h`) |
| `BASELINE_STAT_REPORT.md` | Đối chứng 3 baseline MFCC/phổ kinh điển (`LogReg`/`LinearSVM`/`HistGBT`) + kiểm định thống kê 5-fold (`baseline_and_stat_tests.json`) |
| `deployment_manifest.json` | Manifest chốt bản triển khai mặc định (`SHA-256 1dc20039...`, `78,312 B`, `11` loại op / `38` graph ops, guard tự động) |
| `frozen_thresholds/` | 3 file JSON khóa cứng ngưỡng (`classification_threshold.json`, `vad_trigger.json`, `quality_gate.json`) khớp 100% `ai_config.h` |
| `figures/` | 4 biểu đồ 300 DPI sinh từ số liệu gốc (`tools/build_defense_assets.py`) dùng chung cho Word & Slide |

## Quy tắc minh chứng khi trình bày trước hội đồng

1. **Mọi con số AI công bố phải lấy từ 5-fold tách bệnh nhân (`mean ± std`)**, không dùng kết quả split đơn (`v9 = 0.785` hay `v10 = 0.832`) làm chuẩn so sánh.
2. **Tách bạch đánh giá dataset vs kiểm thử phần cứng:**
   - Hiệu năng AI bản chốt `v15_qfriendly` INT8 (`AUC = 0.8188 ± 0.0811`, `ΔAUC = +0.0002` vs FP32, `Normal recall = 87.6%`, `Precision @.3132 = 65.7%`, `Board cough = 88.6%`) đo trực tiếp qua `tf.lite.Interpreter` trên **118 bệnh nhân ICBHI (5-fold sạch + phân tầng, 0 rò rỉ)**.
   - Kiểm thử phần cứng thật trên ESP32-S3 (`[env:esp32dev]`, `ESP_TF 2.1.2` + `ESP-NN` S3 SIMD + vá per-channel FC `ai_fc_per_channel.h` + bỏ trùng DSP `ai_session_run_mel`: Flash `30.2%`, RAM `49.9%`, PSRAM arena `218,232 B` (`218 KB`), suy luận `301.8 ± 0.5 ms`, `blk_cham 3,785.7 ± 0.5 ms` (`3.79 s`), kiểm thử yên tĩnh ngắn 8 lượt CHECK / 24 cửa sổ: `8/8 NORMAL`, `p_wheeze = 0.73% ± 0.32%`, max `1.3% << 16.65%`, `0` I2S overrun) có log & JSON đo trực tiếp, khóa SHA-256 `1dc20039...`.
3. **Định vị đúng phạm vi y khoa:** Nguyên mẫu hỗ trợ theo dõi/sàng lọc sơ bộ tại nhà, **không** thay thế chẩn đoán lâm sàng hay chỉ định bác sĩ.

## Kịch bản demo 5 phút trước hội đồng

1. **Trước giờ G 15 phút:** Dùng hotspot điện thoại cố định; chạy backend chế độ demo 1 phút/phiên:
   ```bash
   SESSION_WINDOW_SEC=60 python3 dashboard/service.py
   ```
   Mở sẵn Web App / Qt6 Dashboard (đã kết nối + bật thông báo) và 2 clip khò khè đã kiểm tra trước trong `replay_clips/`.
2. **Bước 1 (30s):** Giới thiệu nhanh Patient Node ESP32-S3 (`v15_qfriendly` QAT INT8 `78.3 KB`, suy luận `302 ms` bằng `ESP-NN` không cần Internet) → AES-128-GCM / ESP-NOW → Gateway (PM2.5/nhiệt/ẩm) → MQTT → SQLite/Firebase/Telegram/Web App.
3. **Bước 2 (2 phút):** Test sống 3 tình huống với nút **CHECK** (~3.8 giây chấm xong 3 cửa sổ): (a) yên tĩnh + đặt tay MAX30102 → `NORMAL`, (b) ho thật → `COUGH`, (c) phát clip từ `replay_clips/` → `WHEEZE` + bật Cảnh báo tức thời (Tầng 1).
4. **Bước 3 (1 phút):** Sau 60 giây demo, chỉ **Thẻ Báo cáo phiên** (đèn 🟢/🟡/🔴, `Wheeze Burden %`, SpO2, ngữ cảnh PM2.5/độ ẩm, biểu đồ xu hướng SVG) và bấm **"In / Xuất PDF báo cáo"** cho bác sĩ.
5. **Bước 4 (30s):** Chốt bằng bảng tiến hóa khoa học 5-fold từ `0.6932 → 0.8188` (+12.56 điểm AUC) và tăng tốc phần cứng `3.865 ms → 302 ms` (**12,8×**).
