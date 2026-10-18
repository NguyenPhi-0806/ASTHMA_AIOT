# NCKH Product Definition — Edge AI + IoT hỗ trợ theo dõi hen suyễn

## Goal

Hệ thống edge-first: Patient Node thu + suy luận âm thanh hô hấp ngay trên
ESP32-S3; Gateway bổ sung môi trường + uplink; Dashboard hiển thị phiên đo,
sự kiện, lịch sử. Suy luận cốt lõi không phụ thuộc Internet; raw audio không
rời Node. Nguyên mẫu nghiên cứu hỗ trợ sàng lọc kỹ thuật — KHÔNG phải thiết
bị chẩn đoán y khoa.

## Blocks and ownership

- **Patient Node** (ESP32-S3): INMP441, MAX30102 (HR), OLED, 3 nút
  CHECK/MONITOR/SLEEP, DSP Mel 64x129, DS-CNN INT8 (TFLM), AES-128-GCM/ESP-NOW,
  hàng đợi offline. Không làm MQTT/LTE/GPS/môi trường.
- **Gateway** (ESP32): ESP-NOW RX + verify/giải mã + ACK, DHT22/BMP280/SGP30,
  GPS NEO-M8N, LTE A7680C (stub v1), TFT, MQTT WiFi chính/LTE dự phòng.
  Không chạy lại model âm thanh.
- **Dashboard** (Qt6/QML): phiên đo, lịch sử, trạng thái, cảnh báo. Nhãn
  `ASTHMA_LIKE` / `NON_ASTHMA` là gợi ý mẫu âm thanh, không phải chẩn đoán.

## Use cases

1. Theo dõi tại nhà (Node→Gateway→WiFi→MQTT).
2. Mang theo độc lập (đo + hiển thị cục bộ, packet chờ đồng bộ).
3. Mang theo cả Gateway (LTE uplink + GPS tùy chọn).

## Acceptance numbers (measured)

- QAT INT8: acc **89.4**%, delta **0.71**% vs float, Wheeze recall **60.3**%
  (100% dữ liệu thật, calibrate train-only).
- Ngưỡng (VAL): t_alert 0.05, t_confirm 0.45, temperature 0.315.
- DSP parity C++ vs Python: mean < 0.5 dB (tool sẵn, chạy trước nghiệm thu).
- Firmware: TFLM arena + latency in trên Serial mỗi inference (DEV-01).

## Non-goals (v1)

- Không chứng nhận thực địa LTE/GPS (driver + lab test).
- Không stream raw audio lên cloud.
- Không kết luận y khoa (output = mẫu gợi ý).
