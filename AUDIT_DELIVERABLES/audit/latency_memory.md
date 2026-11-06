# Độ trễ và bộ nhớ (latency & memory) — Patient Node v3.1

Ngày: 2026-11-06. **Không có board trong đợt này** ⇒ mọi số về độ trễ trên thiết bị là
**BLOCKED**. Tài liệu này tách rõ: (a) những gì đọc được từ mã/khai báo (STATIC_VERIFIED),
(b) những gì đo được trên PC (tham chiếu, KHÔNG dùng cho board), (c) những gì phải đo.

## 1. Bộ nhớ — STATIC_VERIFIED (đọc mã + phân tích file model)

| Thành phần | Kích thước | Nguồn |
|---|---|---|
| Model (mảng C trong flash) | 104 124 B | `Asthma_Model.h` |
| Arena TFLM (PSRAM) | 1 400 × 1024 = **1 433 600 B** | `AI_ARENA_BYTES` trong `ai_tflm.cpp` |
| Tổng dung lượng tensor trong đồ thị (đo bằng interpreter) | 3 543 904 B (58 tensor) | `ai-edge-litert`, gồm cả hằng số song song với model |
| Buffer PCM để CHECK | 80 000 × 2 B = 160 000 B | `app_state.h` |
| `ai_frame_buf` (DSP) | (80 000 + 1024) × 4 B ≈ 324 KB | `ai_dsp.h` (working tree) |
| Ring pre-trigger VAD | 1 s × 16 kHz = 16 000 mẫu | `ai_vad.h` |

**Nhận xét quan trọng**: arena 1 400 KB là **lớn hơn** toàn bộ dung lượng tensor (3.5 MB không
phải tất cả đều nằm trong arena — hằng số có trong model, hành vi thật phụ thuộc cấp phát của
TFLM). Comment ghi "Peak in+out ~644KB + overhead → 1400KB". Con số **`arena_used_bytes()` thực
tế chưa từng được ghi lại trong repo** ⇒ không biết 1 400 KB thừa bao nhiêu. Boot log có in arena
nhưng không có file log nào trong repo chứa dòng `[TFLM] OK: model 104124 bytes crc32=… arena …`.
→ **BLOCKED**, cần chạy board một lần và lưu log.

## 2. Độ trễ — BLOCKED trên board, có số tham chiếu trên PC

| Đo | Giá trị | Ý nghĩa |
|---|---|---|
| Suy luận 1 cửa sổ trên PC (ai-edge-litert, XNNPACK, 20 lần) | **0.374 ms** | chỉ để so sánh tương đối; ESP32-S3 chậm hơn hàng trăm lần |
| Khối lượng phép tính | 4 khối conv 64 băng × 129 khung, FC 96→128, 2 đầu ra | ước tính ~10⁶–10⁷ MAC/cửa sổ |
| Thời gian ghi | 5 s (50 khối × 100 ms) | `CHECK` |
| DSP + TFLM | chưa đo | cần `[AI] … Lat=…ms` trên board |
| **Chu kỳ tổng** | ≥ 5 s/cảnh báo | do kiến trúc ghi 5 s; không phải "thời gian thực liên tục" |

Tài liệu cũ có nêu số `Lat=…ms` nhưng **không file log nào trong repo** chứa các dòng `[AI] EV=`
với trường `Lat=`; cột `lat_ms` trong `bin/replay_results_D20.csv` và `D5_vol15.csv` **để trống
toàn bộ** (38/38 dòng). ⇒ Mọi con số độ trễ trong báo cáo cũ là **UNVERIFIED**.

## 3. Những gì cần đo (đưa vào `protocols/TEST_BOARD_END_TO_END.md`)

1. Boot một lần, lưu nguyên log: cần dòng `[TFLM] OK: model 104124 bytes crc32=b45f9136 arena NNNNNN bytes`
   → lấy `arena_used_bytes()` thật.
2. Một lần CHECK với âm thanh thật → lưu dòng `[AI] EV=… Pwr=… Lat=…ms ARENA=… Q=…`.
3. 20 lần CHECK liên tiếp → phân bố `Lat` (trung vị, p95, max).
4. Đo thời gian trễ từ lúc kết thúc cửa sổ 5 s đến lúc in `[AI]` (phải < 1 s để còn ý nghĩa hỗ trợ phân tích).
5. Đo khi pin yếu (nếu có điều kiện) — ESP32-S3 có thể giảm xung.

## 4. Kết luận
- Không có bằng chứng độ trễ/bộ nhớ **trên thiết bị** ⇒ không được công bố con số nào.
- Bộ nhớ **khai báo** là 1 400 KB PSRAM cho arena + ~324 KB cho buffer DSP + 160 KB PCM; cần xác
  nhận PSRAM có đủ và không bị phân mảnh sau nhiều lần CHECK.
- Về mặt kiến trúc: hệ thống là **phân tích theo yêu cầu 5 giây**, không phải giám sát liên tục
  theo thời gian thực. Điều này phải nêu đúng trong phần giới hạn của báo cáo khoa học.
