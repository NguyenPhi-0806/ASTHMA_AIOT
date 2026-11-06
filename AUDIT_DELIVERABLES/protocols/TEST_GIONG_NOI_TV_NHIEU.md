# Giao thức: kiểm thử giọng nói tiếng Việt trong nhiễu

Mục đích: trả lời câu hỏi phản biện "máy có báo nhầm khi người nói chuyện / tivi / quạt không?".
Trong đợt kiểm toán này **chưa có số đo** — tệp này là giao thức để chạy và điền.

## 1. Điều kiện thí nghiệm (ma trận 4 × 4)

| Yếu tố | Mức |
|---|---|
| Nguồn gây nhiễu | (N0) phòng yên tĩnh · (N1) nói chuyện bình thường ở 1 m · (N2) tivi/nhạc ở 2 m · (N3) quạt cây/điều hoà ở 1.5 m |
| Người nói | 3 người (nam/trung/nữ), cùng đọc 1 câu cố định tiếng Việt, ví dụ "Hôm nay trời đẹp, chúng ta đi dạo một chút nhé" |
| Khoảng cách | 0.5 m và 1 m (so với mic) |
| Lặp | 5 lần mỗi ô |

Tổng: 4 × 3 × 2 × 5 = 120 lần CHECK. Mỗi lần 5 s. **Chạy một mình trong phòng, cùng phòng với
các điều kiện thật sẽ gặp.**

## 2. Cách chạy
```bash
# với mỗi lần: ghi lại serial log
/home/nht/.venv-ai/bin/python bin/replay_board.py --port /dev/ttyACM0 --manual  # chỉ để nhớ checklist
# thực tế: gửi "check\n", đọc log, lưu vào results/voice_noise.csv
```
Cột CSV: `cond_id,n_cond,person,dist_m,trial,q,ev,pw,pcm_rms,pcm_peak,note`

## 3. Chỉ số cần báo cáo

| Chỉ số | Định nghĩa | Kỳ vọng (không phải mục tiêu để "chỉnh") |
|---|---|---|
| Tỉ lệ cờ wheeze trên **giọng nói không wheeze** | `#ev∈{WHEEZE,SUSPECTED}` / `#q=OK` | Càng thấp càng tốt; ≥ 10 % là vấn đề lớn cho sử dụng thật |
| Tỉ lệ **không tới AI** (q≠0) ở phòng yên tĩnh | `#q≠0` / `#tổng` | phải < 5 %; nếu cao là VAD/gate quá chặt |
| Ảnh hưởng theo khoảng cách | như trên theo `dist_m` | cho thấy "vùng sử dụng" |
| Ảnh hưởng theo nguồn nhiễu | như trên theo `n_cond` | |

## 4. Đọc kết quả như thế nào
- Nếu tỉ lệ cờ wheeze tăng mạnh với N1/N2/N3: kết luận **hạn chế về nhiễu giọng nói** — nguyên nhân
  gốc là bộ lọc 100–2000 Hz vẫn giữ dải tiếng nói cơ bản (F1 250–800 Hz) ⇒ **cùng dải tần với wheeze**.
  Đây là hạn chế cấu trúc, không sửa được bằng ngưỡng.
- **Không** được "chỉnh ngưỡng cho đến khi tỉ lệ đẹp" rồi báo cáo số đẹp: nếu đổi ngưỡng phải đổi
  trên tập val, ghi lại, và đánh giá lại trên ICBHI test (FPR sẽ tăng).

## 5. Kết quả hiện có (số ít, KHÔNG đại diện)
- `bin/replay_results_D20.csv`: 38 clip qua loa, **cảnh báo 0**, `p` max 0.2593.
- `bin/replay_results_D5_vol15.csv`: như trên, 0 cảnh báo.
- Hai file này **không phải** thí nghiệm giọng nói; chúng chỉ cho thấy trong điều kiện phòng đó
  máy không phản ứng mạnh với bất cứ gì.
- `audit_sets/*` từng được dùng để "nghe thủ công" nhưng dữ liệu trả lời **không đủ** (xem
  `reconcile_claims.md` C-07): p104 có 36 câu trả lời nhưng mã chẩn đoán sai nghĩa; p185/p136 = 0;
  `audit_blind` = 60/60 trống.

## 6. Trạng thái
**NOT RUN** (chưa có board trong đợt này). Ghi vào `blockers.md` với hạn chót đề xuất: tuần 1–2
của lộ trình trong `FINAL_SUMMARY.md`.
