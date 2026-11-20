# Asthma AIoT — Edge AI + IoT hỗ trợ theo dõi hen suyễn

Hệ edge-first: Patient Node (ESP32-S3 + TinyML INT8) → Gateway (ESP32 + MQTT)
→ Dashboard (Qt6/QML). Chi tiết: `Docs_NCKH/NCKH_PRODUCT_DEFINITION.md`.
Mã hóa link: `Docs_NCKH/Encrypt_AES-128-GCM.md`.

```
Patient Node --AES-128-GCM/ESP-NOW--> Gateway --MQTT--> Dashboard Qt6
```

## Repo map

- `train_pipeline.py`, `dsp_utils.py` — train DS-CNN + DSP contract.
- `make_colab_notebook.py` → `Asthma_AI_Training_Colab.ipynb` — pipeline Colab.
- `Train_last/` — freeze v2.0 + QAT INT8 (89.4%, delta 0.71%, Wheeze R 60.3%).
- `ASTHMA_AIOT/firmware/main/` — Patient Node (`pio run -e esp32dev`).
- `ASTHMA_AIOT/gateway/` — Gateway (`pio run -e esp32gw` trong thư mục đó).
- `ASTHMA_AIOT/tools/dsp_parity/` — host tests (`g++ -Werror`, xem README).
- `dashboard/` — Qt6 dashboard (`dashboard/README.md`).
- `tests/` — pytest guards (venv: `report_build/.venv/bin/python -m pytest tests/`).
- `docs/superpowers/{specs,plans}/` — spec + 4 plan thực thi + ledger.

## Quickstart

1. Train/QAT: upload notebook lên Colab (T4 + Kaggle key) → chép `.tflite` +
   `qat_report.json` vào `Train_last/models/` → `tools/verify_qat.py`.
2. Node: `pio run -e esp32dev` trong `ASTHMA_AIOT/firmware/`, nạp
   `.pio/build/esp32dev/firmware.bin`. DEV-01 CHECK, DEV-02 MONITOR/SLEEP.
3. Gateway: `pio run -e esp32gw` trong `ASTHMA_AIOT/gateway/`, điền
   `src/config/secrets.h` từ `.example`. DEV-GW01 boot/mask, DEV-GW02
   replay/DUP, DEV-GW03 E2E qua mosquitto.
4. Dashboard: `pip install PySide6 paho-mqtt` →
   `GW_MQTT_HOST=<pc-ip> python3 dashboard/app.py`.

## Plans (đã thực thi)

- Plan 1 QAT INT8: `docs/superpowers/plans/2026-10-11-qat-int8.md`
- Plan 2 Patient Node: `docs/superpowers/plans/2026-10-12-patient-node.md`
- Plan 3 Gateway: `docs/superpowers/plans/2026-10-12-gateway.md`
- Plan 4 Dashboard: `docs/superpowers/plans/2026-10-12-dashboard.md`
- Plan 5 Ops hardening: `docs/superpowers/plans/2026-10-16-ops-hardening.md`

## Kết quả đánh giá chuẩn 5-fold ICBHI sạch + phân tầng (2026-11-21)

Đánh giá trên **118 bệnh nhân ICBHI (11.196 cửa sổ sạch 1×, 0 overlap, tỷ lệ wheeze đều 27.0%–27.2%/fold)** bằng `tools/train_kfold_patient.py`:

| Phiên bản | Kích thước ESP32 | Wheeze AUC (5-fold) | Normal recall | Precision @.3132 | Board cough recall |
|---|---:|---:|---:|---:|---:|
| Baseline (cấu hình v9/v11) | 104 KB | 0.6932 ± 0.0781 | 73.93% ± 9.44% | 48.06% ± 8.87% | ~88.0% |
| `v12_reg` (Mixup + Jitter + L2 + Cosine) | 104.6 KB | 0.7192 ± 0.1155 | 84.18% ± 6.69% | 55.09% ± 14.98% | 89.14% ± 4.24% |
| `v12_arch_final` (`3×5` + SE + Res + DualPool) | 175.5 KB | 0.7545 ± 0.0836 | 66.39% ± 27.77% | 57.50% ± 15.75% | 88.00% ± 4.70% |
| `v13_m1` (+ Patient-balance + Joint ckpt + Focal) | 175.5 KB | 0.7650 ± 0.0870 | 81.57% ± 13.70% | 56.60% ± 13.09% | 90.29% ± 2.56% |
| `v13_kd` (+ MobileNetV2 KD, chỉ ICBHI) | 175.5 KB | 0.7723 ± 0.0803 | 86.32% ± 12.77% | 56.81% ± 9.29% | 90.86% ± 2.39% |
| `v14_hflung` (+ HF_Lung_V1 + KD, FP32) | 175.5 KB | 0.7856 ± 0.0924 | 90.10% ± 6.87% | 61.62% ± 12.76% | 90.86% ± 3.73% |
| **`v15_qfriendly` INT8 (BN-fold + ReLU6 + QAT — Đang deploy)** | **78.3 KB** | **0.8188 ± 0.0811** | **87.61% ± 6.98%** | **65.71% ± 15.57%** | **88.57% ± 4.04%** |

- **Bản đang deploy mặc định (`v15_qfriendly` QAT INT8, 78,312 bytes, 38 ops, 0 op TFLM mới):** Đảo `SeparableConv2D → BN → ReLU6` + analytical BN folding + per-channel/activation QAT, triệt tiêu hoàn toàn suy hao INT8 đa miền (`ΔAUC = +0.0002 ± 0.0004` so với FP32, vượt cả Teacher MobileNetV2 9.4 MB `0.7989 ± 0.0805`). Platt `a=2.2071, b=-0.0797`, `T_ALERT=0.1665`, `T_CONFIRM=0.3132`, `AI_VAD_THRESH=0.035`.
- **Hiệu năng đo thực tế trên ESP32-S3 (`[env:esp32dev]`, `ESP_TF 2.1.2` + `ESP-NN` PIE 128-bit SIMD):** Suy luận `Lat = 303 ms` (nhanh **12,76×** so với FP32 `3.865 ms` và **2,59×** so với v14 INT8 `784 ms`), `ARENA = 217.196 B` (giảm **4,92×** so với `1,07 MB`), `blk_cham = 6,1 s` (từ `16,8 s`), Flash `30,2%`. Chi tiết: `colab_v15_result/V15_REPORT.md`.
- **Các A/B kiểm chứng trước đó:** bỏ SPRSound (`colab_ab_result/AB_REPORT.md`), `BOARD_REPEAT=2` vs `8` (`colab_board_result/BOARD_REPORT.md`), tắt `noise_pool` (`colab_noise_result/NOISE_REPORT.md`), bác bỏ DSP C4 (`colab_c4_result/C4_REPORT.md`).
- **Báo cáo phiên đo 2 tầng:** `dashboard/session_tracker.py` tự tổng hợp phiên 15 phút (`SESSION_WINDOW_SEC=900`, đổi `60` khi demo), tính `Wheeze Burden %` + SpO2 + ngữ cảnh PM2.5/độ ẩm, đẩy Firestore `sessions/` + FCM và hiển thị biểu đồ + xuất PDF/CSV trên `web/`.

## Vận hành thực tế (sau audit 2026-10-16)

Provision trước khi nạp bản hiện trường:

1. Node `firmware/main/config/secrets.h` + Gateway `gateway/src/config/secrets.h`
   (copy từ `.example`): cùng PSK riêng mỗi cặp, GATEWAY_MAC thật
   (không broadcast), WIFI_CHANNEL = kênh cố định của AP, xoay Blynk token
   đã từng lộ trong repo.
2. AP nên cố định 1 kênh: ESP-NOW dùng chung radio với WiFi STA, khác kênh
   là mất link (firmware tự đồng bộ lại kênh theo AP mỗi 60s).

Ngữ nghĩa đo:

- CHECK = snapshot 1 capture 5s (3 votes nội bộ để ra event ngay).
  MONITOR = VAD trigger → capture → debounce 2/3 → vote3 → event.
- Ngưỡng: VAD RMS 0.03 (khối 100ms), quality gate 5s 0.015 (burst kích VAD
  nhưng pha loãng pre-trigger vẫn qua, cửa sổ im thật vẫn loại).
- Cooldown: WHEEZE 30s, SUSPECTED 15s, NORMAL/COUGH không cooldown.
  Cơn kéo dài vẫn có alert lặp. MONITOR 30 phút không event → tự STOP (tắt mic).
- Nút SLEEP là STOP logic (về IDLE), không phải light/deep-sleep.
- MAX30102 hỏng → chạy audio-only (không vitals). OLED hỏng → vẫn halt
  (kênh báo động chính). AI hỏng (DSP/TFLM) → màn hình giữ "AI OFFLINE",
  không bao giờ báo READY giả.
- Blynk đẩy 60s/lần (không phải 1s).

Đường truyền:

- Queue Node 32 + Gateway pend 32 + uplink MQTT 32 bản tin; tràn có đếm
  (`drops`/`qdrop` hiện lên Dashboard + log Serial). MQTT QoS0 (PubSubClient
  mặc định, Dashboard subscribe QoS0): đủ cho LAN, rớt đúng lúc publish là
  mất — ra Internet thì bật TLS + user/pass (đã có `GW_MQTT_USER/PASS`).
- Seq đơn điệu qua reboot (NVS), dedup theo (node_id, seq) ở cả Gateway
  (64 mục) và Dashboard (1000 khóa). Gateway reboot có thể gây báo lặp
  nếu Node retry đúng lúc cạn trí nhớ — Dashboard dedup chạn lại.
- Gateway học tối đa 4 MAC Node. JSON có `node_id`, `gw_epoch` + `time_ok`
  (NTP, fallback uptime millis khi chưa sync). Lệnh serial `replay` mặc
  định tắt (bật `GW_DEBUG_REPLAY` khi test DEV-GW02).

Dashboard (`dashboard/requirements.txt` pin PySide6/paho-mqtt):

- Lịch sử lưu `dashboard_store.json` (~5s/lần + khi thoát), restart không mất.
- Alert khi event 3/4 + conf ≥ 30 + qua cooldown 30s mỗi node.
  UNCERTAIN/BAD_AUDIO hiện xám riêng, không hiểu là âm tính.
- `drops` (tin hỏng/topic lạ/trùng) hiện ở ô trạng thái.
