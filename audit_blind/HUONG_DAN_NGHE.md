# Hướng dẫn nghe audit nhãn mù

Thư mục: `/home/nht/Downloads/AI_Train/audit_blind/`
60 file, mỗi file 5 giây, đặt tên `001.wav` … `060.wav`. **Thứ tự đã bị trộn ngẫu nhiên.**

---

## Nguyên tắc duy nhất cần nhớ

**KHÔNG mở `order.csv`.** File đó chứa đáp án. Mở là mất giá trị của cả bài audit.

Các file khác trong thư mục:

| File | Được làm gì |
|---|---|
| `001.wav` … `060.wav` | ✅ nghe |
| `answers.csv` | ✅ ghi câu trả lời |
| `order.csv` | ❌ **KHÔNG mở** |

---

## Quy ước

Mỗi file chọn **một** trong:

| Ký tự | Nghĩa |
|---|---|
| `n` | bình thường — không có tiếng bất thường |
| `w` | có tiếng **rít / khò khè liên tục** (wheeze) |
| `c` | có tiếng **ho** |
| `u` | **không chắc** / không nghe rõ |
| `s` | bỏ qua file này *(không tính vào điểm)* |

**"Không chắc" (`u`) là dữ liệu thật, đừng ép thành n hay w.** Nếu bản ghi quá kém
để chấm thì đó cũng là một phát hiện đáng ghi.

Wheeze là tiếng rít **cao, đều, liên tục** khi thở ra — khác với crackle (tiếng
lách tách rời rạc) hay tiếng thở bình thường.

---

## Cách nghe

Mở thư mục bằng trình quản lý file, sắp xếp theo tên, bấm lần lượt `001` → `060`.
Hoặc mở bằng VLC: `VLC → Media → Open Folder → audit_blind`, rồi bấm file kế tiếp.

**Gợi ý tai nghe:** Redmi Buds đang nối máy — dùng tai nghe dễ nghe wheeze hơn loa.
Không cần chỉnh âm lượng lớn; wheeze nằm ở dải 100–500 Hz nên vừa đủ nghe là được.

---

## Ghi câu trả lời

Ghi vào `answers.csv`, cột `answer`. Mở bằng bất kỳ trình bảng tính nào:

```
seq,file,answer,note
1,001.wav,n,
2,002.wav,n,
3,003.wav,w,tiếng rít rõ khi thở ra
...
```

Hoàn toàn có thể ghi theo lô — nghe 10 file rồi mới điền một lần.
Nếu mỏi thì dừng giữa chừng; phần đã ghi vẫn dùng được.

---

## Sau khi nghe xong

Bảo tôi, tôi sẽ chạy:

```
/home/nht/.venv-ai/bin/python bin/audit_crosscheck.py --dir audit_blind
```

Lệnh này in ra:

1. Bảng chéo **nhãn gốc × người nghe** theo từng lớp và từng bệnh nhân
2. Bao nhiêu cửa sổ nhãn gốc "Normal" thực ra **có wheeze** — đây là câu hỏi chính:
   nếu tỉ lệ cao thì các ca model báo nhầm (FP) là **model đúng, nhãn ICBHI sai**,
   và FPR thật thấp hơn con số 16,5% đang ghi trong báo cáo
3. FPR hiệu chỉnh theo tỉ lệ đó (kèm cảnh báo mẫu nhỏ)

---

## Đọc kết quả thế nào

| Hiện tượng | Kết luận |
|---|---|
| Nhãn gốc `Normal` mà nhiều `w` | Nhãn ICBHI **sai** → model báo FP là đúng → FPR thật **thấp hơn** |
| Nhãn gốc `Wheeze` mà nhiều `n` | Cửa sổ bị **cắt mất** đoạn wheeze khi chia dữ liệu |
| Nhiều `u` | Bản ghi quá kém để chấm — cũng là phát hiện |

**Không được sửa nhãn dựa trên dự đoán của model.** Chỉ sửa dựa trên người nghe.

---

## Giới hạn cần nhớ

Mẫu chỉ có **60 cửa sổ**, nên tỉ lệ đo được có khoảng tin cậy rất rộng
(ví dụ 3/30 = 10% sẽ có KTC khoảng 3–26%). Kết quả dùng để **định hướng**,
chưa đủ để thay số chính thức trong báo cáo. Muốn thay được số thì phải
mở rộng, ưu tiên đúng các cửa sổ model báo FP.
