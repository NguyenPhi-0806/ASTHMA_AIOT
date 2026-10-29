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

## Acceptance numbers (measured 10/2026 — model v8 float32)

Ba bộ số dưới đây khác nhau, **không được trộn**:

| Bộ đo | n | v5 (cũ) | **v8 (đang chạy)** |
|---|---|---|---|
| Test nội bộ, split theo bệnh nhân | 1392 / 1134 | acc 82.3%, AUC 0.907 | acc **88.5%**, AUC **0.969** |
| External SPRSound Detection — toàn bộ | 664 | AUC 0.892 (bị thổi phồng: 351/664 file trùng byte, 180/266 bệnh nhân trùng train) | — (bỏ, không dùng) |
| External SPRSound Detection — **sạch** (bệnh nhân không có trong train) | 232 (38 wheeze) | AUC 0.865; @T=0.40 **92.1 / 64.4 / F1 0.758** | AUC **0.883**; @T=0.40 **97.4 / 71.6 / F1 0.826** |

- Recall tại cùng specificity (tập sạch): spec 60% → v5 94.7% vs v8 **100%**;
  spec 70% → 84.2% vs **97.4%**; spec 80% → 81.6% vs 81.6%.
- ΔAUC v8−v5 = +0.018 (bootstrap 95% CI −0.023…+0.064, P(v8>v5)=0.79) → AUC chưa
  khác biệt có ý nghĩa, nhưng **điểm làm việc tốt hơn rõ** (cùng spec 70%, recall
  +13 điểm). Đây là lý do chọn v8, không phải AUC.
- Nguyên nhân gốc đã sửa (v8): `wheeze_windows()` so sánh **mili-giây với sample**,
  nên từ v5→v7 cửa sổ "canh theo event" luôn rơi vào ~0.1 s đầu file, không phải
  chỗ có wheeze; nhãn wheeze vì thế phần lớn là nhiễu. v8 lấy đúng đơn vị và dùng
  annotation sự kiện ICBHI (1845 file .txt) để cắt cửa sổ + sinh hard negative ngay
  trong bản ghi có wheeze.
- Spec theo loại âm nền (tập sạch, T=0.40): Normal 73.8% (n=172), crackle 64.7% (n=17),
  rhonchi 20% (n=5) — đều tăng so với v5 (68.0 / 41.2 / 20.0). Điểm yếu còn lại:
  rhonchi và crackle.
- ICBHI trong test nội bộ: Normal spec 16.7% @0.40 (v5: 10.8%) — vẫn kém vì ICBHI
  thu 4 kHz (lệch miền thiết bị). SPRSound nội bộ: 94.2%. Không dùng số ICBHI để
  nghiệm thu; ghi rõ là hạn chế đã biết.
- Calibration: **Platt scaling** fit trên VAL (a=0.7169, b=−1.9913) áp trong firmware;
  ECE trên tập sạch giảm **0.205 → 0.039** (VAL: 0.174 → 0.020). Ngưỡng đã quy đổi
  sang thang đã hiệu chỉnh: `T_ALERT` 0.093 ⇔ p_raw 0.40; `T_CONFIRM` 0.200 ⇔ p_raw 0.70.
  (Temperature-only đã thử và **không** sửa được: ECE 0.174 → 0.190 — lỗi là lệch nền,
  không phải quá tự tin.)
- Quy tắc quyết định: bỏ **vote3 lặp** sau debounce (trước đây 2 lớp 2/3 nối tiếp).
  Đo trên tập sạch với cửa sổ trượt 2.5 s: recall **86.8% → 92.1%**, spec 57.7% → 56.7%.
  Debounce 2/3 giữ nguyên (nó đáng giá: bỏ hẳn debounce thì spec rơi 56.7% → 44.8%).
- ICBHI: AUC 0.805 nhưng **lệch thang xác suất** (71% ca âm có p>0.5), không phải lỗi
  xếp hạng. Hiệu chỉnh theo miền (Platt riêng cho ICBHI) → tại T=0.30: recall **76%** /
  spec **75%** / F1 0.755. Firmware chỉ dùng 1 bộ calibration (mic ESP32), nên số ICBHI
  chỉ dùng để kết luận "xếp hạng tổng quát hoá được, thang xác suất thì không".
- Đã loại: augmentation băng hẹp (lowpass 2 kHz) để "chữa" ICBHI — **vô nghĩa** vì mel
  đã giới hạn `fmax = 2000 Hz`; ICBHI 4 kHz sau resample cũng chỉ tới 2 kHz.
- Miền thiết bị khác (mic điện thoại): 2029 clip ho Coswara **chưa dùng khi train** →
  v5 báo nhầm WHEEZE **4.5%**, v8 **0.3%** (15× ít hơn), COUGH 95.6%. Dùng làm bằng
  chứng tổng quát hoá sang thiết bị khác, không dùng để tính recall.
- Test set công khai **không** dùng được: Kaggle "Asthma Detection Dataset v2" gán nhãn
  theo *bệnh* (Asthma/COPD/Pneumonia), không phải wheeze, và 212 mẫu lấy từ ICBHI →
  rò rỉ. Các bộ khác (HF_Lung, KAUH, COVID-19 Sounds) cũng thiếu nhãn wheeze.
- Đã thử và loại: v7a/b/c (thêm hard negative, split theo bệnh nhân, cân bằng lớp
  nhưng **chưa sửa bug đơn vị**) → AUC 0.797 / 0.838 / 0.848, không hơn v5.
- Giới hạn: tập sạch chỉ 38 ca wheeze → bootstrap 10.000 lần (seed 20261029): AUC
  **0.883** (CI 95% 0.837–0.923), recall@T=0.40 **97.4%** (91.4–100), spec **71.6%**
  (65.5–77.9). Cần tự thu thêm clip bằng chính mạch ESP32 để chốt ngưỡng trên mic thật.
- QAT INT8 (không triển khai): giữ lại làm ghi nhận mất mát do lượng tử hoá.
- Ngưỡng đang dùng (thang **đã hiệu chỉnh**): `AI_WHEEZE_T_ALERT` **0.093** ⇔ p_raw 0.40,
  `AI_WHEEZE_T_CONFIRM` **0.200** ⇔ p_raw 0.70. Không còn temperature; xem mục Calibration.
  Báo cáo nộp kèm: `Bao_cao_Asthma_AI_v8.0.docx` (sinh bằng
  `report_build/generate_v8.js`, đọc `report_v8_ci.json`).
- Đo thực địa: `normal_001.wav` (300 s, mic INMP441, chưa qua train) cắt 60 cửa sổ
  5 s → Normal đúng 50/60 (83.3%), domain-gap ~7 điểm so với Normal F1 trên test
  ICBHI (`Train_last/EXTERNAL_VALIDATION_SELFREC.txt`).
- DSP parity C++ vs Python: mean < 0.5 dB (tool sẵn, chạy trước nghiệm thu).
- Firmware: TFLM arena + latency in trên Serial mỗi inference (DEV-01).

## Non-goals (v1)

- Không chứng nhận thực địa LTE/GPS (driver + lab test).
- Không stream raw audio lên cloud.
- Không kết luận y khoa (output = mẫu gợi ý).
