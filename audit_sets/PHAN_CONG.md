# Phân công audit nhãn mù — 3 người, 3 bộ riêng

Sinh ngày 2026-11-06. Ba bộ **độc lập nhau**, không trùng file.

## Gửi gì cho ai

| Người | File gửi | Số file | Thời gian | Thư mục |
|---|---|---|---|---|
| Người 1 | `audit_sets/audit_p104.zip` (4,9 MB) | **36** | ~35 phút | `audit_sets/p104/` |
| Người 2 | `audit_sets/audit_p185.zip` (4,9 MB) | **37** | ~35 phút | `audit_sets/p185/` |
| Người 3 | `audit_sets/audit_p136.zip` (1,0 MB) | **7** | ~10 phút | `audit_sets/p136/` |

Trong mỗi zip có: `001.wav`…`NNN.wav`, `answers.csv` (trống), `HUONG_DAN.txt`.

**Không gửi** thư mục `audit_sets/_dapan/` — đó là đáp án.

## Có gì trong mỗi bộ

| Bộ | Thành phần | Ghi chú |
|---|---|---|
| p104 | 30 Normal + **6 Wheeze** | Wheeze trộn vào để người nghe không đoán được |
| p185 | 37 Normal | Toàn Normal |
| p136 | 7 Normal | Toàn Normal, ít nên nghe nhanh |

Mỗi file là **một cửa sổ 5 giây**, 16 kHz, PCM 16-bit — đúng dạng dữ liệu model đã xử lý.

## Đã kiểm tra trước khi gửi

- ✅ Tên file là số thứ tự, **không chứa** tên bệnh nhân, nhãn, hay từ khóa
- ✅ File WAV **không có metadata** ghi nhãn (đã đọc raw header: chỉ có `RIFF...WAVEfmt...data`)
- ✅ Zip **không chứa** `order.csv` (đáp án) — đã kiểm bằng `unzip -l`, 0 file
- ✅ Thứ tự đã trộn thật (Wheeze nằm ở vị trí 5, không dồn về cuối)
- ✅ `answers.csv` trống hoàn toàn — người nghe tự điền

## Tại sao phải mù — để trả lời khi ai đó hỏi

Nếu file có tên `rec_104_..._n0-5_n.wav`, chữ `_n` nghĩa là nhãn gốc Normal. Người nghe
thấy chữ đó sẽ cố nghe ra sự bình thường, rồi báo "bình thường" — kết quả khi đó đo
**khả năng đoán đúng đáp án đã biết**, không đo **tai người nghe thấy gì**.

Có tên file thì con số luôn đẹp (thường 95–98% khớp), nhưng không trả lời được câu cần
trả lời: *"222 ca báo nhầm này thực sự có wheeze hay không?"*

Trộn 6 Wheeze vào bộ p104 vì lý do ngược lại: nếu người nghe biết chắc 100% đều Normal,
họ sẽ gán mọi tiếng lạ thành "tiếng nền". Có ca wheeze thật lẫn vào thì họ buộc phải
phân biệt thật.

## Sau khi 3 người gửi lại

Chạy để đối chiếu:

```bash
python bin/audit_crosscheck_set.py --patient p104   # hoặc chạy cả 3
```

*(script này sẽ viết khi có kết quả; hiện chưa tồn tại)*

Kết quả sẽ ra bảng:

| Bệnh nhân | n Normal | Nghe là "có wheeze" | % | KTC 95% |
|---|---|---|---|---|

Con số đó trả lời trực tiếp cho hội đồng khi hỏi:
> "244 ca báo nhầm là do model hay do nhãn ICBHI sai?"

## Kỳ vọng trước — ghi lại ngay bây giờ (quan trọng)

**Trước khi xem kết quả**, mỗi người ghi dự đoán của mình vào đây. Việc này nghe vụn vặt
nhưng làm báo cáo đáng tin hơn nhiều: nó chứng minh bạn không đổi cách giải thích sau khi
thấy số.

| Người | Dự đoán ban đầu (%) | Ghi chú |
|---|---|---|
| Bạn (chủ dự án) | | |
| Người 1 | | |
| Người 2 | | |
| Người 3 | | |

Lý lẽ: Đặng (UI) sẽ nói khác Khoa (firmware) — vì họ nhìn vấn đề từ góc khác nhau. Nếu
sau đó ai cũng "đoán đúng" thì biết nhau đang bị ảnh hưởng lẫn nhau.

## Nếu người nghe muốn bỏ giữa chừng

Vẫn dùng được — `answers.csv` điền tới đâu tính tới đó. Chỉ cần nói rõ đã nghe bao nhiêu
file trong tổng số.

## Việc cần nói rõ với người nghe

1. **Không mở `_dapan/`** — nếu vô tình mở, phải báo để loại khỏi kết quả.
2. Nghe bằng tai nghe, âm lượng vừa (to quá dễ nhầm tiếng nền thành wheeze).
3. Dùng `u` khi phân vân — "không chắc" có giá trị hơn một câu trả lời ép.
4. Nghỉ giữa các nhóm — tai mỏi thì bắt đầu "nghe thấy" wheeze giả.
