# Giao thức đo trên thiết bị, đầu-cuối (board end-to-end)

Mục tiêu: tạo bằng chứng **BOARD_TESTED** cho (a) xác nhận mô hình/cấu hình đúng bản, (b) độ trễ,
(c) bộ nhớ, (d) đường âm loa→mic, và (e) **độ nhạy wheeze thật** (hiện đang trống).
Người thực hiện: có board + máy tính + loa. Thời gian ước tính: 2–3 giờ + 1 buổi thu wheeze thật.

## A. Chuẩn bị (10 phút)

1. `platformio.ini` đang trỏ `-I ../../Train_last/esp32_headers`; kiểm tra **chỉ có một**
   `ai_config.h` trong đường include:
   ```bash
   grep -rn "AI_PLATT_A\|T_ALERT" Train_last/esp32_headers/ai_config.h Final_Project_NCKH/AI_Model/ai_config.h
   ```
   Bản build phải là `0.7010 / 0.2379`, `0.3400 / 0.4650`.
2. Build + nạp firmware, **lưu nguyên log boot** vào file `evidence/board_boot.log`.
3. Bắt buộc thấy dòng:
   ```
   [TFLM] OK: model 104124 bytes crc32=b45f9136 arena <N> bytes
   ...(Platt 0.7010/0.2379, T_ALERT 0.3400 T_CONFIRM 0.4650)
   ```
   Nếu khác bất kỳ số nào → **DỪNG**, không đo tiếp.

## B. B1 — Suy luận chạy được (10 phút)
- Gõ `check` (hoặc bấm CHECK) trong phòng yên tĩnh, có nói to.
- Chụp log có dòng `[Q] i=0..2 CODE=… EV=… PW=…` và `[AI] EV=… Pwr=… Lat=…ms ARENA=… Q=…`.
- **Đạt** khi có `[AI] EV=` với `Q=0` và `Lat=` khác rỗng. Lưu vào `evidence/board_ai_log.txt`.
- Ghi lại `ARENA=` (đây là `arena_used_bytes()` thật, thay cho con số 1 400 000 khai báo).

## C. B2 — Độ trễ (30 phút)
- Chạy 20 lần CHECK liên tiếp, mỗi lần cách nhau > 31 s (để khỏi cooldown) → lưu 20 dòng `[AI]`.
- Báo cáo: trung vị, p95, max của `Lat`; thời gian từ kết thúc cửa sổ 5 s đến lúc in `[AI]`.

## D. B3 — Đường âm loa→mic (đã có, chạy lại để chắc)
```bash
/home/nht/.venv-ai/bin/python bin/replay_board.py --port /dev/ttyACM0 --sink-check
```
Đạt khi `p` lúc phát khác rõ p lúc im; nếu không, xử lý ALSA routing (script có cảnh báo).

## E. B4 — Replay 40 clip qua loa (45 phút) — **đo độ nhạy trong điều kiện thực**
```bash
/home/nht/.venv-ai/bin/python bin/replay_board.py --port /dev/ttyACM0 --dist 20 --volume 15 \
    --out bin/replay_results_D20_v2.csv
```
- Script đã được sửa (06/11/2026) để **chờ hết cooldown 30 s sau mỗi cảnh báo**; trước đó có thể
  nuốt tới 30/38 cảnh báo (`evidence/cooldown_sim.json`). Đây là lý do phải chạy lại nếu lần đo
  nào có > 0 sự kiện.
- Báo cáo **tách**: số clip `q=OK`; số clip ra WHEEZE; số clip ra SUSPECTED; số clip không tới AI.
  Không cộng chung.
- Nếu vẫn 0 sự kiện: **kết luận là "đường âm không truyền được wheeze ở mức này"**, không phải
  "mô hình kém". Ghi `BLOCKED`, không ghi recall = 0.

## F. B5 — Thu wheeze thật (CẦN THIẾT, ~2–3 giờ) → xem `protocols/THU_AM_WHEEZE_THUC.md`
Đây là **con đường duy nhất** để lấp lỗ hổng M16 (board_wheeze_recall = NOT MEASURED).

## G. Mẫu bảng kết quả (điền khi chạy)
| Mục | Giá trị | Ghi chú |
|---|---|---|
| boot model bytes / crc32 | | phải 104124 / b45f9136 |
| boot Platt / T | | phải 0.7010/0.2379, 0.3400/0.4650 |
| arena_used (B) | | từ dòng `[TFLM] OK … arena` |
| Lat median / p95 / max (ms) | | từ 20 lần CHECK |
| sink-check | | p phát vs p im |
| replay 40 clip: q=OK / WHEEZE / SUSPECTED / NONE | | `bin/replay_results_*.csv` |
| wheeze thật: n mẫu / n phát hiện / n bỏ sót | | từ B5 |

Mọi dòng để trống cho đến khi đo — **không được điền số ước lượng**.
