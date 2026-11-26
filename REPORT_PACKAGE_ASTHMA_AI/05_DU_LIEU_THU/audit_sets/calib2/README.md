# Bài kiểm chứng tai nghe — bản 2 (đã sửa lỗi chọn mẫu)

## Vì sao làm lại

Bản 1 có 3 lỗi chọn mẫu:

1. **02 và 05 là cùng một bệnh nhân** (`rec_178_1b6_Ll`), hai cửa sổ **chồng nhau 5 giây**
   (7–12s và 5–10s) → nghe ra một file thì gần như chắc chắn ra file kia, không đo được gì.
2. **Wheeze ở 1112 Hz** — cao bất thường. Wheeze thực tế thường 100–1000 Hz.
3. **3 file normal có tạp âm tần thấp rất mạnh** (91%, 57%, 90% năng lượng dưới 100 Hz,
   RMS 0,29–0,57) → nghe như tiếng gió/quạt, không phải "normal sạch".

## Bản 2 — tiêu chí chọn

**Wheeze:** đỉnh cộng hưởng trong **300–900 Hz** (dải wheeze điển hình), năng lượng
250–1200 Hz > 25%, **6 bệnh nhân khác nhau**.
**Normal:** năng lượng dưới 100 Hz **< 40%** (không có tiếng ồn tần thấp), RMS 0,02–0,25,
năng lượng 1–2 kHz < 8% (không có gì rít).

## 6 file — lần này đúng là 3 wheeze + 3 normal

| File | Gốc | Đỉnh wheeze | Ghi chú |
|---|---|---|---|
| 01.wav | normal | — | 16,7% dưới 100 Hz — **thở sạch** |
| 02.wav | wheeze | 621 Hz | wheeze trầm, rõ |
| 03.wav | wheeze | 467 Hz | cùng dải nói chuyện |
| 04.wav | wheeze | 326 Hz | wheeze **rất trầm** |
| 05.wav | normal | — | 25,3% dưới 100 Hz — thở sạch |
| 06.wav | normal | — | 12,7% dưới 100 Hz — sạch nhất |

Không có cặp nào cùng bệnh nhân. Tất cả ghi cùng thiết bị AKGC417L (trừ 05 là Meditron,
06 là AKGC).

## Cách làm

Nghe `01.wav` → `06.wav` (thư mục `audit_sets/calib2/`), mỗi file 2 lần.

| File | Lần 1 | Lần 2 | Nghe thấy gì? |
|---|---|---|---|
| 01.wav | | | |
| 02.wav | | | |
| 03.wav | | | |
| 04.wav | | | |
| 05.wav | | | |
| 06.wav | | | |

Gõ `n`, `w`, `c`, `u` — như lần trước.

## Điều đáng chú ý

Bạn nghe **06 trong bản 1** là wheeze rõ nhất. File đó có đỉnh **634 Hz**.
Ba file wheeze bản 2 nằm ở **326 / 467 / 621 Hz** — cùng vùng tần số với 06.

Nếu bạn nghe ra bản 2 tốt hơn bản 1 nhiều, thì khẳng định được: **tai bạn ổn, vấn đề
trước đó là do tần số wheeze quá cao (1112 Hz) và tạp âm quá mạnh**, không phải khả năng
nghe.

## Nếu vẫn không nghe ra

Thì đó là kết luận có giá trị cho báo cáo: **wheeze trong ICBHI ở dải tần thấp, rất khó
phân biệt bằng tai nghe thường** — cần bác sĩ hoặc người đã nghe nhiều ca hô hấp. Không
phải ai cũng nghe được, và điều đó không làm nhãn dữ liệu sai hay đúng.
