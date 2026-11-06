# Giao thức thử nghiệm board đầu-cuối

Mục đích: tạo **bằng chứng thô** cho các mục đang BLOCKED. Nguyên tắc: **không suy đoán số**;
mọi ô "kết quả" để trống cho đến khi điền từ log thật.

## A. Chuẩn bị (10 phút)

| # | Việc | Lệnh / cách | Kết quả (điền) |
|---|---|---|---|
| A1 | Ghi commit đang build | `git rev-parse HEAD` + `git status --short` | |
| A2 | Kiểm tra model bytes/CRC trước khi nạp | `python bin/audit/model_header.py` → sha256 `b6da6ff7…`, CRC32 `b45f9136` | |
| A3 | Build | `pio run -e esp32-s3devkitc-1` (theo `platformio.ini`) | app.elf: … |
| A4 | Nạp + mở Serial 115200 | `pio run -t upload -t monitor` | |
| A5 | **Bắt dòng boot** `[TFLM] …` và `[DSP] …` | copy nguyên văn | |

Dòng boot cần có (nguyên văn). **Đọc kỹ**: bản ở git HEAD in `[TFLM] OK: model <B> bytes, arena <N> bytes`
**không có crc32**; bản working tree (chưa commit) mới in `crc32=`. Vì vậy dòng thực tế của bạn
phải ghi đúng như máy in, không được chép theo mẫu:
```
[TFLM] FAIL: …     ← nếu có dòng này thì DỪNG, mọi thử nghiệm sau vô nghĩa
hoặc
[DSP] OK: buffer PSRAM
[SYSTEM] Heap: <H> WiFi: <S>
```
Trích dòng `[TFLM] OK` nguyên văn vào bảng C.
Hai cách xác minh tương đương khi không có crc32 trong log: (a) in `n` byte rồi so sha256 với
`b6da6ff7…`; (b) nếu dòng có `crc32=` thì so với `b45f9136`.
Kiểm tra: `crc32` phải bằng `b45f9136`; `arena N` phải < 1 433 600.

## B. Các thử nghiệm

### B1. Một lần suy luận có đúng là chạy mô hình không?  (`BLOCKED` → chờ log)
- Gửi `check` (cần môi trường yên tĩnh), đợi.
- Bắt dòng `[Q] i=… CODE=… EV=… PW=… PN=… PC=…` và `[AI] EV=… CONF=… LAT=… ARENA=… Q=… D=…`.
- Điều kiện hợp lệ: `Q=0` (chất lượng OK) → `PW` **không** được bằng 0.3333 (giá trị khởi tạo).

### B2. Độ trễ (20 lần ≥ 31 s cách nhau)
- Lý do 31 s: cooldown WHEEZE 30 s. Nếu có cảnh báo mà chạy lại sớm hơn, sự kiện bị chặn.
- Ghi tất cả `LAT=` → tính trung vị, min, max, p90.
- **Không điền nếu không có ≥ 20 giá trị thật.**

### B3. Kiểm tra đường phát (`--sink-check` / `dump`)
- Ghi cả file gốc (`replay_clips/*.wav`) và file thiết bị ghi (`dump`).
- Tính: `mean|Δ|` phổ so với tín hiệu gốc; **dải 1–2 kHz** riêng biệt (đây là dải bị mất theo tài liệu).
- Điều kiện: nếu 1–2 kHz giảm > 10 dB so với 100–1000 Hz thì kênh âm đã mất wheeze — **dừng**, không cần đo recall.

### B4. Replay qua loa (chạy lại với script đã sửa cooldown)
- `python bin/replay_board.py --dist 10 --vol 0.5` (14 clip hoặc toàn bộ 40).
- Kiểm tra: log phải có dòng chờ cooldown (không còn dồn clip liên tục).

### B5. Wheeze thật
- Theo `protocols/THU_AM_WHEEZE_THUC.md`.

## C. Bảng kết quả (để trống — điền từ log)

| Hạng mục | Giá trị | Trích dẫn log (số dòng) |
|---|---|---|
| commit build | | |
| `[TFLM] OK` crc32 | | |
| `arena_all` (cấp phát) | 1 433 600 (từ mã) | `ai_tflm.cpp:16` |
| `arena_used` | | |
| số mẫu `Lat=` | | |
| Lat trung vị / p90 / max (ms) | | |
| số lần `Q≠0` | | |
| số lần `EV=WHEEZE` | | |
| số lần `PW=0.3333` (dấu hiệu BAD_AUDIO) | | |

## D. Quy tắc (bắt buộc)
1. **Cấm** tự điền số. Nếu chưa chạy: ghi `NOT RUN`.
2. **Cấm** bỏ mẫu xấu: kể cả `Q≠0` cũng phải ghi và báo cáo tỉ lệ.
3. Log phải lưu nguyên thành tệp (ví dụ `AUDIT_DELIVERABLES/evidence/board_log_YYYYMMDD.txt`) — dòng này là **bằng chứng duy nhất** được phép trích.
4. Nếu kết quả âm tính, vẫn phải nạp vào tài liệu và báo cáo là âm tính.
