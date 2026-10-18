# NCKH Product Definition — Edge AI + IoT hỗ trợ theo dõi hen suyễn

## Goal

Hệ thống edge-first: Patient Node thu + suy luận âm thanh hô hấp ngay trên
ESP32-S3; Gateway bổ sung môi trường + uplink; Dashboard hiển thị phiên đo,
sự kiện, lịch sử. Suy luận cốt lõi không phụ thuộc Internet; raw audio không
rời Node. Nguyên mẫu nghiên cứu hỗ trợ sàng lọc kỹ thuật — KHÔNG phải thiết
bị chẩn đoán y khoa.

## Blocks and ownership

- **Patient Node** (ESP32-S3): INMP441, MAX30102 (HR), OLED, 3 nút
  CHECK/MONITOR/SLEEP, DSP Mel 64x129, DS-CNN float32 (TFLM), AES-128-GCM/ESP-NOW,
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

## Ba lớp và quy tắc cảnh báo

Model phân loại 3 lớp trên mỗi cửa sổ 5 giây: `NORMAL` (thở bình thường),
`COUGH` (ho), `WHEEZE` (khò khè). Dashboard gộp lại thành 2 mức cảnh báo:

| Event | Nhãn hiển thị | Cảnh báo |
|---|---|---|
| 1 NORMAL | `NON_ASTHMA` | không |
| 2 COUGH | `ASTHMA_LIKE` | `watch` |
| 3 SUSPECTED_WHEEZE | `ASTHMA_LIKE` | `watch` |
| 4 WHEEZE | `ASTHMA_LIKE` | `high` |
| 5 UNCERTAIN, 6 BAD_AUDIO | hiện màu xám | không |

Cảnh báo chỉ được ghi khi độ tin cậy ≥ 30% và cách lần báo trước ≥ 30 giây.

## Acceptance numbers (measured)

- Bản đang chạy trên mạch: **float32** (`AI_USE_FLOAT_MODEL=1`), accuracy **91.0**%,
  macro F1 **0.829**; Normal F1 0.910 / Ho F1 0.996 / Khò khè F1 **0.581**
  (test n=58 cửa sổ Wheeze, PR-AUC 0.415), 100% dữ liệu thật
  (`Train_last/models/test_results.json`).
- QAT INT8 (không triển khai): acc **89.4**%, delta **0.71**% so với float —
  giữ lại làm ghi nhận mất mát do lượng tử hoá.
- Ngưỡng (VAL): t_alert 0.05, t_confirm 0.45, temperature 0.783 (float32 đang chạy;
  QAT int8 dùng 0.315).
- Đo thực địa: `normal_001.wav` (300 s, mic INMP441, chưa qua train) cắt 60 cửa sổ
  5 s → Normal đúng 50/60 (83.3%), domain-gap ~7 điểm so với Normal F1 trên test
  ICBHI (`Train_last/EXTERNAL_VALIDATION_SELFREC.txt`).
- DSP parity C++ vs Python: mean < 0.5 dB (tool sẵn, chạy trước nghiệm thu).
- Firmware: TFLM arena + latency in trên Serial mỗi inference (DEV-01).

## Non-goals (v1)

- Không chứng nhận thực địa LTE/GPS (driver + lab test).
- Không stream raw audio lên cloud.
- Không kết luận y khoa (output = mẫu gợi ý).
