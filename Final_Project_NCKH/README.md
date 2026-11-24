# Final_Project_NCKH — Gói nộp NCKH Asthma AIoT (v15_qfriendly QAT INT8)

Sinh tự động bằng `tools/refresh_final_bundle.py` từ bản chốt triển khai (`Defense_Package/deployment_manifest.json`).

## Bố cục

- `AI_Model/` — artifact AI chốt `v15_qfriendly` QAT INT8 (`Asthma_Model.h`, `ai_config.h`, `.tflite`, `deployment_manifest.json`, số liệu 5-fold & phần cứng).
- `Patient_Node/` — firmware ESP32-S3 (`pio run -e esp32dev`), tích hợp `ESP-NN` SIMD, bản vá `ai_fc_per_channel.h`, bỏ trùng DSP `ai_session_run_mel`, và uploader Supabase WAV 5s.
- `Gateway/` — firmware ESP32 (`pio run -e esp32gw`), AES-128-GCM / ESP-NOW → MQTT + cảm biến môi trường.
- `dashboard/` — Qt6/QML 4 trang Việt hóa, SQLite WAL HistoryDB, `service.py`, `telegram_sink.py`, `firebase_sink.py`.
- `web/` — trang Cloud Live Supabase (`supabase.html`, hỗ trợ SpO2 + phát `.wav` + cảnh báo trình duyệt) và PWA Firebase (`index.html`).

## Model đang triển khai (chốt mặc định)

| Hạng mục | Giá trị |
|---|---|
| Phiên bản | **v15_qfriendly_qat_int8** (DS-CNN 3x5 + SE(Conv1x1) + Residual + DualPool (BN-folded + ReLU6)) |
| Kích thước / SHA-256 | **78,312 B** (`78.3 KB`) · `1dc2003930c8dfac...` |
| Đồ thị TFLM | **11 loại op / 38 graph ops** (0 op lạ) |
| Contract I/O | in `[1, 64, 129, 1]` float32 `[0, 1]`, out `[1, 3]` softmax + `[1, 1]` wheeze |
| Platt calibration | `a = 2.2071`, `b = -0.0797` |
| Ngưỡng vận hành | `T_ALERT = 0.1665`, `T_CONFIRM = 0.3132`, `VAD = 0.035`, `Q_MIN_RMS = 0.006` |

## Số liệu kiểm định

| Bộ đo | Kết quả |
|---|---|
| 5-fold ICBHI sạch (118 bệnh nhân, 11.196 cửa sổ, 0 overlap) | Wheeze AUC **0.8188 ± 0.0811** (`ΔAUC = +0.0002 ± 0.0004` vs FP32) |
| Normal recall / Precision @0.3132 / Board cough | **87.61% ± 6.98%** / **65.71% ± 15.57%** / **88.57% ± 4.04%** |
| Benchmark phần cứng ESP32-S3 (`ESP_TF 2.1.2` + `ESP-NN`) | `Lat = 301.8 ± 0.5 ms`, `blk_cham (3 cửa sổ) = 3785.7 ± 0.5 ms`, `ARENA = 218,232 B` |
| Kiểm thử Tầng 3 mic thật INMP441 (8 CHECK / 24 cửa sổ) | **8/8 NORMAL**, `p_wheeze = 0.73% ± 0.32%` (max `1.3% << 16.65%`), `0` I2S overrun |

## Cách chạy nhanh

1. **Nạp Patient Node:** copy `Patient_Node/main/config/secrets.h.example` → `secrets.h` (điền WiFi, PSK, Supabase) rồi chạy:
   ```bash
   cd Patient_Node && pio run -e esp32dev -t upload
   ```
2. **Nạp Gateway:** copy `Gateway/src/config/secrets.h.example` → `secrets.h` (khớp PSK với Node) rồi chạy:
   ```bash
   cd Gateway && pio run -e esp32gw -t upload
   ```
3. **Mở Web Supabase (có SpO2 + thông báo trình duyệt + nghe lại `.wav`):**
   ```bash
   ./web/serve.sh 8080
   # mở http://localhost:8080/supabase.html
   ```
4. **Chạy Dashboard Qt6 & Bridge Telegram:**
   ```bash
   cd dashboard && python3 app.py              # hoặc python3 app.py --demo
   # Telegram: copy dashboard/telegram.env.example -> dashboard/telegram.env, điền token rồi chạy service.py
   ```

## Giới hạn

- Nguyên mẫu nghiên cứu hỗ trợ theo dõi/sàng lọc sơ bộ tại nhà, không thay thế chẩn đoán lâm sàng.
- Kiểm thử Tầng 3 mic thật hiện mới gồm yên tĩnh ngắn (`8` CHECK) và nền phòng nhẹ (`room_noise` `4` CHECK); chưa thử nghiệm lâm sàng trực tiếp trên bệnh nhân hen bằng mic INMP441.
- Hồ sơ lịch sử kiểm định ngoài phòng train (`AI_Model/new_room_1103_eval.json`, 23 clip normal v8.3) chỉ chứng minh không báo nhầm — chưa có wheeze thật thu ở phòng đó nên chưa chứng minh bắt được wheeze ngoài phòng train.
