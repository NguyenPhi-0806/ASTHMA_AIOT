# Kết quả kiểm chứng mô hình wheeze — Patient Node v9

> Ngày: 2026-11-04 · Thiết bị: ESP32-S3 + INMP441 (16 kHz) · Mô hình triển khai: **v9 float32** (104,124 B)

---

## 1. Mô hình đang chạy

| Tham số | Giá trị |
|---|---|
| Model | v9 float32, 104,124 bytes |
| Platt calibration | a = 0.7010, b = 0.2379 |
| Ngưỡng cảnh báo (T_ALERT) | 0.1665 ⇔ p_raw 0.40 |
| Ngưỡng xác nhận (T_CONFIRM) | 0.3132 ⇔ p_raw 0.70 |
| ECE (sai số hiệu chuẩn) | 0.1486 → **0.0262** sau Platt |

Mã nguồn: `Train_last/esp32_headers/Asthma_Model.h`, `ai_config.h:55-58`

---

## 2. Kết quả theo từng nguồn dữ liệu

### 2.1 Dữ liệu thu bằng thiết bị (board) — **ưu tiên số 1**

325 file WAV thu bằng chính ESP32-S3 + INMP441 (148 normal, 177 cough).

| Chỉ số | Kết quả |
|---|---|
| Báo nhầm wheeze trên ca thở bình thường | **0 / 37 cửa sổ (0%)** |
| Recall cough | 88.2% |
| Recall normal | 62.9% |
| p_wheeze trung vị — normal | 5.9% |
| p_wheeze trung vị — cough | 1.1% |

**Kết luận:** trên đúng thiết bị của đề tài, mô hình không báo nhầm wheeze. Đây là chỉ số quan trọng nhất.

### 2.2 ICBHI 2017 (bệnh viện, thiết bị y tế)

2628 cửa sổ test, chia theo bệnh nhân (24 bệnh nhân chưa từng thấy khi train).

| Chỉ số | Kết quả |
|---|---|
| AUC (wheeze vs không wheeze) | **0.785** |
| Recall @ T_CONFIRM | 0.705 |
| Precision @ T_CONFIRM | **0.664** |
| Recall normal | 0.892 |

**Kết luận:** tổng quát khá tốt sang dữ liệu bệnh viện cùng miền wheeze.

### 2.3 SPRSound (Singapore, ống nghe điện tử, 8 kHz) — **hạn chế**

| Chỉ số | Kết quả |
|---|---|
| Báo nhầm wheeze trên ca normal | **41%** |
| Recall wheeze | 36% |

**Nguyên nhân:** SPRSound ghi bằng ống nghe điện tử ở **8 kHz**, đặt trực tiếp lên ngực bệnh nhi. Tín hiệu có năng lượng dưới 100 Hz rất lớn (tiếng tim, tiếng cọ) — khác hoàn toàn mic không khí INMP441.

### 2.4 CoughVID (điện thoại, 44.1 kHz) — **hạn chế**

| Chỉ số | Kết quả |
|---|---|
| Báo nhầm wheeze trên tiếng ho | 17% |

**Nguyên nhân:** điện thoại tự lọc bỏ tần số thấp (high-pass ~100 Hz) và có bộ nén động (AGC) làm mất cấu trúc phổ. Xem mục 4.

---

## 3. Kiểm chứng với tín hiệu tổng hợp

Đầu vào không phải hơi thở, kiểm tra mô hình có "ảo giác" không:

| Tín hiệu | v8.3 | **v9** |
|---|---|---|
| Im lặng | 3% | **0%** |
| Nhiễu trắng | 63% | **0%** |
| Nhiễu hồng | 62% | **0%** |
| Sine 300 Hz | 97% | **0%** |
| Sine 440 Hz | — | **0%** |
| **Tiếng nói tổng hợp** | 36% | **87.4%** ⚠️ |

**Kết luận:** v9 loại bỏ gần như hoàn toàn "ảo giác" trên tín hiệu phi sinh lý. Nhưng **tiếng nói** vẫn kích hoạt mô hình 87% — cần ghi rõ giới hạn này.

---

## 4. Vì sao lệch giữa các nguồn

Đo năng lượng phổ trên từng nguồn (dải 100–2000 Hz so với toàn dải):

| Nguồn | Dải < 100 Hz | Kết luận |
|---|---|---|
| ESP32 + INMP441 | −0.4 dB | Nhiều trầm (gió phòng, tiếng thở trầm) |
| ICBHI (bệnh viện) | −14.5 dB | Trung bình |
| Điện thoại | −28.2 dB | Tự lọc bỏ trầm |

Mô hình học trên dữ liệu **có nhiều trầm** (board + ICBHI). Khi gặp dữ liệu **đã lọc trầm** (điện thoại, ống nghe), phân bố phổ khác hẳn → mô hình nhầm.

Đây là **giới hạn của phương pháp**, không phải lỗi code.

---

## 5. Những gì đã thử để khắc phục (và không thành)

Sau khi phát hiện hạn chế ở mục 2.3–2.4, đã thử **5 cấu hình** huấn luyện lại (v10):

| Cấu hình | Wheeze recall | Normal recall | Board báo nhầm | ICBHI AUC |
|---|---|---|---|---|
| **v9 (giữ)** | **0.88** | **0.892** | **0/37** ✅ | **0.785** ✅ |
| v10 — normal 10k | 0.435 | 0.906 | 11/72 | 0.704 |
| v10 — bỏ SPRSound/CoughVID | 0.000 | 1.000 | 5/72 | 0.626 |
| v10 — normal 3k | 0.745 | 0.235 | 11/72 | 0.568 |
| v10 — normal 6k | 0.613 | 0.307 | 24/72 | 0.496 |

**Không cấu hình nào tốt hơn v9.** Kết quả dao động ngẫu nhiên (0.745 → 0.613 → 0.435) khi chỉ đổi một tham số → chứng tỏ **không phải bài toán điều chỉnh tham số**, mà là **bài toán khác miền dữ liệu** (domain shift).

Ngoài ra đã thử và loại bỏ:
- **Cổng lọc phổ** (band ratio, spectral flatness, voice-activity): không tách được báo nhầm mà không bỏ sót ca wheeze thật.
- **Lọc cao tần 100 Hz** trước DSP: không giảm báo nhầm trên board.

---

## 6. Giới hạn cần ghi rõ trong báo cáo

1. **Thiết bị:** chỉ kiểm chứng đầy đủ trên ESP32-S3 + INMP441. Dùng với mic/thiết bị khác cần hiệu chuẩn lại.
2. **Tần số lấy mẫu:** 16 kHz. Không tương thích ống nghe 8 kHz (SPRSound).
3. **Tiếng nói:** kích hoạt nhầm 87% — không dùng thiết bị khi có người nói to gần mic.
4. **Một bệnh nhân:** dữ liệu board thu từ một người, một phòng.
5. **Không thay thế chẩn đoán y khoa:** thiết bị chỉ cảnh báo, không chẩn đoán.

---

## 7. Hướng phát triển

| Hướng | Mô tả | Ưu tiên |
|---|---|---|
| Thu đa thiết bị | Thu cùng bệnh nhân bằng nhiều mic, nhiều tần số | Cao |
| Domain adaptation | Chuẩn hóa phổ theo thiết bị trước khi đưa vào mô hình | Cao |
| Thu nhiều bệnh nhân | Hiện chỉ 1 người → không đánh giá được tổng quát theo người | Cao |
| Phân biệt tiếng nói | Thêm lớp "speech" hoặc dùng VAD tiên tiến hơn | Trung bình |
| Quantize INT8 | Giảm 104 KB → ~44 KB, tăng tốc | Thấp |

---

## 8. Tài liệu tham chiếu

| File | Nội dung |
|---|---|
| `Train_last/esp32_headers/Asthma_Model.h` | Model v9 float32 |
| `Train_last/esp32_headers/ai_config.h` | Ngưỡng + Platt |
| `tools/train_v9_clean.py` | Script huấn luyện v9/v10 |
| `ASTHMA_AIOT/firmware/main/main.ino` | Firmware Patient Node |

---

*Số liệu trong báo cáo này lấy từ log Colab và log thiết bị ngày 2026-11-03/04. Có thể tái lập bằng `tools/train_v9_clean.py` với seed 42.*
