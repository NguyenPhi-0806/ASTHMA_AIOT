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

## Kết quả A/B ablation SPRsound (2026-11-19)

Chạy cùng tarball, cùng seed, cùng split (`SPLIT_HASH 795886c19817c241`,
24 bệnh nhân / 2028 mẫu test). Bỏ SPRsound **không đổi đáng kể** hiệu năng
ICBHI: wheeze AUC 0.6479 (giữ) vs 0.6461 (bỏ), wheeze recall 0.2454 cả hai.
Chi tiết + ngưỡng calibrate: `colab_ab_result/AB_REPORT.md`.

Lưu ý: các số AUC ~0.83 của bản v10 cũ đến từ split cấp recording (ID `cv...`),
không phải patient-disjoint — không dùng làm mốc so sánh.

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
