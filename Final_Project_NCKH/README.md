# Final_Project_NCKH — bản gói nộp NCKH (mirror repo mẫu)

Bản snapshot ngày 2026-10-12. Nguồn sống vẫn ở `ASTHMA_AIOT/`,
`Train_last/`, `dashboard/` ngoài này; đây là bản copy để nộp/chấm.

## Bố cục

- `AI_Model/` — model QAT INT8 + header C + `ai_config.h` + reports
  (`qat_report.json`, `test_results.json`, `temperature.json`,
  `wheeze_threshold.json`). Số nghiệm thu: acc 89.4%, delta 0.71%,
  Wheeze recall 60.3% (100% dữ liệu thật).
- `Patient_Node/` — firmware ESP32-S3 (`pio run -e esp32dev` trong này).
  Nút CHECK/MONITOR/SLEEP, DSP Mel 64x129, DS-CNN INT8, AES-GCM/ESP-NOW.
- `Gateway/` — firmware ESP32 thường (`pio run -e esp32gw` trong này).
  Verify/decrypt + ACK, DHT22/BMP280/SGP30/GPS, MQTT uplink.
- `Dashboard_Qt6/` — Qt6/QML (`pip install PySide6 paho-mqtt`,
  `python3 app.py`). Xem `Dashboard_Qt6/README.md`.

## Điền secrets trước khi nạp

- `Patient_Node/main/config/secrets.h` — WiFi + Blynk + PSK (đang `REPLACE_ME`).
- `Gateway/src/config/secrets.h` — WiFi + MQTT + PSK (khớp PSK với Node).

## Tài liệu

- `../Docs_NCKH/NCKH_PRODUCT_DEFINITION.md` — định nghĩa sản phẩm.
- `../Docs_NCKH/Encrypt_AES-128-GCM.md` — đặc tả link bảo mật.
- `../README.md` — tổng quan + DEV checklists.
