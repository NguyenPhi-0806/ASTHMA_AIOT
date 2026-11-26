# Giao thức: replay qua loa (tube/loa → không khí → mic)

Mục đích: kiểm tra riêng **đường truyền âm** của nguyên mẫu, tách khỏi chất lượng mô hình.
Đây là thí nghiệm **đã từng chạy** (2026-11-05) và cho kết quả: **0/76 cảnh báo**.

## 1. Vật tư
- Board + loa máy tính (hoặc loa bluetooth có dây), thước, phòng yên tĩnh.
- 40 clip trong `replay_clips/` + `manifest.csv`.

## 2. Cấu hình đã dùng
| Đợt | Khoảng cách | Âm lượng | File |
|---|---|---|---|
| D20 | 20 cm | không ghìm | `bin/replay_results_D20.csv` |
| D5_vol15 | 5 cm | 15 % | `bin/replay_results_D5_vol15.csv` |

## 3. Kết quả đã ghi (đọc lại từ CSV, không phải đo mới)

| | D20 | D5_vol15 |
|---|---|---|
| số clip | 38 | 38 |
| sự kiện WHEEZE | **0** | **0** |
| `q = OK` | 38 | 35 (3 dòng `q=1` = TOO_QUIET) |
| `p_wheeze` min / trung vị / max | 0.0089 / 0.0513 / 0.2593 | 0.0067 / 0.0482 / 0.3333* |
| `pcm_peak` lớn nhất | 32768 (6 clip chạm đỉnh) | 3002 |
| cột `lat_ms` | **trống toàn bộ** | **trống toàn bộ** |

\* 0.3333 ở dòng cuối là **giá trị khởi tạo 1/3**, không phải đầu ra mô hình (dòng đó có `q=1`,
DSP/TFLM không chạy). Với 2 đợt này: giá trị `p` **lớn nhất thật** là 0.2593.

## 4. Diễn giải đúng
1. **Đo trực tiếp** (`bin/audit/offline_vs_board.py` → `evidence/offline_vs_board.json`), cùng 38 clip:
   | | D20 | D5_vol15 |
   |---|---|---|
   | offline `p` trung vị | 0.689 | 0.689 |
   | offline ≥ T_ALERT (0.34) | **31/38** | **31/38** |
   | offline ≥ T_CONFIRM (0.465) | **28/38** | **28/38** |
   | board `p` trung vị (q=OK) | **0.0513** | **0.0480** |
   | board ≥ T_ALERT | **0/38** | **0/38** |
   | chênh trung vị | **0.638** | **0.641** |
   ⇒ Cùng một nội dung âm thanh, mô hình offline phát hiện 31/38, board phát hiện 0/38.
   **Mất mát nằm ở kênh âm/phần cứng, không nằm ở mô hình.** (Lưu ý: offline `p` ở đây = Platt;
   trên 2628 cửa sổ test ICBHI con số tương ứng là 684/1146 = 0.5969.)
2. Mức âm trên clip không phải nguyên nhân: RMS của 0.5 s to nhất trong mọi clip là 0.040–0.418,
   đều vượt ngưỡng VAD 0.02 và cổng chất lượng 0.006 (`evidence/replay_board_summary.json`); và
   63–99 % năng lượng clip nằm trong dải 100–2000 Hz mà mô hình dùng (`evidence/inband_energy.json`).
3. Nhiều clip bị ghi ở mức **chạm đỉnh 32768** (D20) ⇒ micro bị bão hoà, méo dạng sóng. Đây là lỗi
   tổ chức thí nghiệm, cần sửa ở lần đo sau.
4. **Không được** dùng 0/76 để nói "recall trên board = 0". Phải nói: "với cách phát qua loa và
   khoảng cách đó, nguyên mẫu không nhận ra wheeze nào; nguyên nhân nằm ở kênh âm".

## 5. Sửa ở lần đo sau
1. Đặt loa cách mic **10–15 cm**, âm lượng sao cho `pcm_peak` nằm trong 10 000–20 000 (không chạm đỉnh).
2. Kiểm tra `--sink-check` trước (p phát vs p im).
3. **Ghi lại audio bằng chính thiết bị** (lệnh `dump`) và kiểm tra phổ: nếu năng lượng 1–2 kHz
   giảm > 10 dB so với file gốc thì kết luận nguyên nhân nằm ở loa/mic — không đo tiếp.
4. Trước khi thành lập recall: phải chạy lại `bin/replay_board.py` (đã sửa cooldown 06/11/2026).
5. Nếu vẫn 0 sự kiện: chuyển sang **phương án B**: đưa tín hiệu vào mic INMP441 bằng **dây**
   (rút loa khỏi đường truyền) để tách lỗi kênh âm khỏi lỗi mô hình — đây là kiểm tra đáng tin
   nhất cho "mô hình chạy đúng trên board" nếu wheeze qua không khí không thể tái tạo.

## 6. Trạng thái
Đã chạy 2026-11-05 (2 đợt), **kết quả âm tính**. Không chạy lại trong đợt kiểm toán này (không có
board). Ghi `BLOCKED` cho "replay qua loa đạt được độ nhạy".
