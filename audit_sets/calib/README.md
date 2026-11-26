# Bài kiểm chứng tai nghe — 6 file

## Mục đích

Trước khi tin kết quả audit, cần biết **tai bạn phân biệt wheeze được tới đâu**.
Bộ này có wheeze **rõ ràng thật** (ghi bằng ống nghe AKGC417L, năng lượng 1–2 kHz
chiếm ~40%) nên nếu bạn nghe ra được thì biết tai bạn ổn; nếu nghe không ra thì
vấn đề là khả năng nghe, không phải nhãn dữ liệu.

**Đây là bài kiểm tra, không phải bài thi.** Kết quả dùng để quyết định có nên tin
kết quả audit hay không — nên trả lời thật có giá trị hơn trả lời đúng.

## Cách làm

Mở lần lượt `01.wav` → `06.wav` từ thư mục `audit_sets/calib/`.

Với **mỗi file**, nghe 2 lần rồi ghi vào bảng dưới đây:

- `n` = chỉ có tiếng thở, không nghe thấy gì lạ
- `w` = nghe thấy tiếng **rít** — cao, liên tục, dạng như xì hơi / huýt sáo yếu
- `c` = nghe thấy tiếng **ho** hoặc tiếng bật
- `u` = không phân biệt được

| File | Lần 1 nghe | Lần 2 nghe | Ghi chú (nghe thấy gì?) |
|---|---|---|---|
| 01.wav | | | |
| 02.wav | | | |
| 03.wav | | | |
| 04.wav | | | |
| 05.wav | | | |
| 06.wav | | | |

## Mẹo nghe

1. **Dùng tai nghe**, không dùng loa laptop. Wheeze là âm cao, loa laptop cắt mất.
2. **Âm lượng vừa phải.** To quá không giúp nghe rõ hơn, chỉ làm mỏi tai.
3. Nghe **cả file**, không chỉ 1 giây đầu — wheeze có thể chỉ xuất hiện ở đoạn nào đó.
4. Nếu không phân biệt được, ghi `u`. Đó là câu trả lời có giá trị nhất cho việc này.

## Trả lời ở đâu

Ghi thẳng vào bảng trên, hoặc gõ cho tôi:
`01=n 02=w 03=u ...`

Đáp án nằm ở `audit_sets/calib/_dapan.json` — **mở sau khi đã ghi xong**.

## Sau khi có kết quả

Sẽ tính được **độ nhạy thật của tai người** trên bài 6 file này:

- Nếu bạn nhận ra 3/3 wheeze và 3/3 normal → tai bạn ổn, kết quả audit p104 **đáng tin**,
  và khi đó "đa số là c và w" là phát hiện thật về dữ liệu.
- Nếu bạn nhận ra 0/3 wheeze → tai chưa phân biệt được wheeze trong bản ghi ống nghe.
  Khi đó kết quả audit p104 **không dùng được**, phải nhờ người có kinh nghiệm hơn
  (bác sĩ, hoặc người đã nghe nhiều ca hô hấp) hoặc dùng cách khác (đo phổ tự động).

## Điều đáng chú ý

Ba file wheeze trong bộ này có 1–2 kHz chiếm **~40%** năng lượng. Wheeze trong bộ
audit p104 chỉ có **0,8%**. Nghĩa là wheeze trong p104 **yếu hơn ~50 lần** về mặt
năng lượng dải cao.

Nếu bạn nghe ra 3 file trong bài này nhưng **không** nghe ra file nào trong p104 — đó
không phải lỗi của bạn. Đó là bằng chứng rằng bản ghi Litt3200 trong p104 **mất phần
lớn thông tin wheeze** so với AKGC417L.
