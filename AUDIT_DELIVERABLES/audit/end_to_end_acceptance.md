# Nghiệm thu đầu-cuối (end-to-end acceptance) — trạng thái 2026-11-06

Bảng dưới dùng đúng 4 mức của pack 04. **Không mức nào được nâng cấp bằng suy luận.**

| # | Hạng mục | Mức | Bằng chứng cụ thể |
|---|---|---|---|
| 1 | Model trong firmware = model đã đánh giá | **STATIC_VERIFIED** | `Asthma_Model.h` payload ↔ `.tflite` byte-identical (104 124 B, sha256 b6da6ff7…), CRC32 boot `0xb45f9136` |
| 2 | Tiền xử lý DSP trên thiết bị khớp pipeline huấn luyện | **HOST_TESTED** (+ kiểm tra độc lập) | 40/40 clip: mean|Δ| ≤ 5.6e-3 dB, max|Δ| ≤ 0.2475 dB, corr 1.000000 (`evidence/dsp_independent_check.json`, `dsp_parity_result.json`) |
| 3 | Logic quyết định (debounce/cooldown/vote/gate) | **HOST_TESTED** | 8/8 test, `tests/host_logic_test.c` |
| 4 | Mô phỏng đúng chuỗi firmware trên dữ liệu offline | **HOST_TESTED** | `bin/firmware_equiv_metrics.py`: normal-giữ 0.7368, wheeze-confirmed 0.5969, wheeze-or-suspected 0.7086 |
| 5 | Build nguyên firmware (PlatformIO + TFLM) | **BLOCKED** | không có toolchain/thư viện trong môi trường; `platformio.ini` khai `sebastianregelmann/tflite-micro` |
| 6 | Suy luận chạy trên board (có log `[AI] EV=` mới) | **BLOCKED** | đợt này không nối board; không có file log `[AI]` nào trong repo |
| 7 | Độ trễ trên board | **BLOCKED** | cột `lat_ms` trong 2 file replay **trống 38/38** |
| 8 | Bộ nhớ arena thực tế | **BLOCKED** | chỉ có khai báo 1 400 KB; chưa có `arena_used_bytes()` trong log |
| 9 | Đường âm loa → mic truyền được wheeze | **BOARD_TESTED — ÂM TÍNH** | 0/38 cảnh báo ở 2 đợt; cùng 38 clip offline phát hiện 31/38 (chênh trung vị 0.638) |
| 10 | Phát hiện wheeze trên board với mẫu thật | **NOT MEASURED / BLOCKED** | board không có mẫu wheeze; `audit_blind` 60/60 trống |
| 11 | Kiểm tra giọng nói tiếng Việt trong nhiễu | **NOT RUN** | `protocols/TEST_GIONG_NOI_TV_NHIEU.md` |
| 12 | Kiểm tra nhãn bằng người nghe | **BLOCKED** | `audit_sets/p104` mã chẩn đoán sai nghĩa; p185/p136 = 0 câu trả lời; `audit_blind` trống |

## Kết luận nghiệm thu

- **ĐƯỢC PHÉP công bố** (đều có bằng chứng tái lập): mô hình/kích thước/CRC; DSP khớp pipeline
  huấn luyện tới ≤ 0.25 dB; hành vi logic firmware trên host; các con số trên ICBHI test
  (AUROC 0.7849; recall@0.465 = 0.5969; FPR 0.1646; CI theo cụm); hành vi offline mô phỏng
  firmware.
- **KHÔNG được phép công bố**: bất kỳ "recall/FPR của nguyên mẫu trên bệnh nhân", "độ trễ",
  "bộ nhớ arena trên thiết bị", "phát hiện wheeze qua loa", "kiểm tra với giọng nói", "nhãn ICBHI
  đã được kiểm tra bằng người nghe".
- Nguyên nhân gốc của điểm yếu hiện tại (theo thứ tự quan trọng):
  1. **Kênh âm** của nguyên mẫu không truyền được wheeze (chênh 0.64 xác suất so với offline).
  2. **Không có mẫu wheeze thật** thu bằng thiết bị ⇒ không thể đo độ nhạy của hệ.
  3. Ngưỡng không có quy trình sinh lại; debounce vô hiệu; hai đầu không độc lập.
  4. Kênh kiểm tra nhãn bằng người nghe chưa từng hoàn thành.

## Điều kiện để chuyển một dòng từ BLOCKED sang PASS
| Dòng | Cần |
|---|---|
| 5 | build được app.elf trên môi trường có PlatformIO + esp-idf + tflite-micro |
| 6 | một log boot thật chứa `[TFLM] OK: model 104124 bytes crc32=b45f9136 arena N` |
| 7 | ≥ 20 dòng `[AI] … Lat=…ms` |
| 8 | `ARENA=` từ dòng boot |
| 9 | chuyển sang **phương án B**: bơm tín hiệu bằng dây vào INMP441 (bỏ loa) — nếu vẫn thấp thì lỗi ở firmware; nếu cao thì lỗi chỉ ở loa/mic |
| 10 | chạy `protocols/THU_AM_WHEEZE_THUC.md` |
| 12 | hoàn thành `audit_blind` (≥ 30/60) hoặc làm lại bộ nghe mới |
