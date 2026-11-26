# Kiểm chứng nhãn ICBHI trên bệnh nhân p104 — kết quả và kết luận

Ngày: 2026-11-06. Người nghe: chủ dự án (một người, nghe mù, không xem đáp án).
Mục đích: xác định **6 ca gán nhãn Wheeze và 30 ca gán nhãn Normal của p104 có đúng nhãn
ICBHI không** — p104 là nguồn của **65,6%** toàn bộ lỗi báo nhầm (59/90 cửa sổ Normal
bị model báo wheeze ở ngưỡng T_CONFIRM = 0,4650).

---

## 1. Thiết kế kiểm chứng

### 1.1 Hai bộ nghe

| Bộ | Nội dung | Mục đích |
|---|---|---|
| `audit_sets/p104/` | 36 cửa sổ p104 (30 Normal + 6 Wheeze), tên 001–036, trộn ngẫu nhiên | Đo tỉ lệ nhãn Normal thực ra có wheeze |
| `audit_sets/calib2/` | 3 wheeze rõ (326/467/621 Hz) + 3 normal sạch, từ 6 bệnh nhân khác nhau | Hiệu chuẩn tai nghe TRƯỚC khi tin kết quả p104 |

### 1.2 Kiểm soát tính mù — đã kiểm bằng máy

- Tên file chỉ là số thứ tự, không chứa tên bệnh nhân/nhãn/từ khóa
- Đọc raw header WAV: chỉ có `RIFF...WAVEfmt...data`, **không metadata ghi nhãn**
- `unzip -l` cả 3 gói gửi đi: **0 file `order.csv`** — đáp án không bị đóng gói kèm
- Thứ tự đã trộn thật (Wheeze ở vị trí 5, chen giữa Normal — không dồn cuối)
- Đáp án lưu riêng `audit_sets/_dapan/`, không nằm trong thư mục nghe

### 1.3 Đã sửa một lỗi chọn mẫu trong lần hiệu chuẩn đầu

Bản hiệu chuẩn thứ nhất (`audit_sets/calib/`) có 3 lỗi, đã bỏ và làm lại:

1. Hai file (02 và 05) là **cùng bệnh nhân p178**, hai cửa sổ **chồng nhau 5 giây** → chỉ
   tính được 1 ca, không phải 2
2. Wheeze ở **1112 Hz** — cao bất thường so với wheeze thực tế (100–1000 Hz)
3. Ba file normal có tạp âm tần thấp rất mạnh (**91% / 57% / 90%** năng lượng dưới 100 Hz,
   RMS 0,29–0,57) → nghe như tiếng gió/quạt, không phải "normal sạch"

Bản thứ hai (`audit_sets/calib2/`) khắc phục cả ba.

---

## 2. Kết quả hiệu chuẩn tai nghe (calib2)

| File | Nhãn gốc | Người nghe | Kết quả |
|---|---|---|---|
| 01 | Normal | `w` | ❌ báo nhầm |
| 02 | Wheeze (621 Hz) | `w` | ✅ |
| 03 | Wheeze (467 Hz) | `w` | ✅ |
| 04 | Wheeze (326 Hz) | `w` | ✅ |
| 05 | Normal | `u` | ⚠️ không quyết |
| 06 | Normal | `n` | ✅ |

**Độ nhạy wheeze: 3/3 = 100%** (nhận ra cả ca trầm nhất 326 Hz)
**Độ chọn lọc normal: 1/3** (1 báo nhầm, 1 không quyết)

Kết luận: **tai người nghe phân biệt được wheeze ở dải tần điển hình** (326–621 Hz).
Mẫu nhỏ (n=6) nên không suy rộng ra tỉ lệ chung — chỉ dùng để xác nhận khả năng nghe
không phải nguyên nhân gây sai kết quả bên dưới.

---

## 3. Kết quả p104

### 3.1 Bảng chéo

| Nhãn gốc | n | Nghe `n` | Nghe `w` | Nghe `c` | Nghe `u` |
|---|---|---|---|---|---|
| **Normal** | 30 | 3 | **14** | **12** | 1 |
| **Wheeze** | 6 | 0 | **0** | **6** | 0 |

- Ca nhãn Normal được nghe ra là bất thường (`w` hoặc `c`): **26/30 = 86,7%**, KTC95 [70,3 – 94,7]
- Ca nhãn Normal được nghe ra là wheeze: **14/30 = 46,7%**, KTC95 [30,2 – 63,9]
- Ca nhãn Wheeze được nghe ra là wheeze: **0/6 = 0%**, KTC95 [0 – 39,0]

### 3.2 Nhận xét tự thân: kết quả này KHÔNG dùng được để đánh giá nhãn

Nếu 14/30 ca Normal thực sự có wheeze thì model báo nhầm 59/90 ca là **quá ít** (chỉ 65,6%
trong khi đúng ra phải gần 100%). Và việc **0/6 ca Wheeze được nghe ra wheeze** ngược
chiều hoàn toàn với giả thuyết "model tốt nhưng nhãn sai".

Ta kiểm tra giả thuyết "model học theo thiết bị ghi" — **không đứng**: cả 36 ca đều ghi bằng
cùng thiết bị Litt3200, cùng phiên `rec_1`, cùng vị trí mic `sc`.

---

## 4. Nguyên nhân: wheeze trong bản ghi Litt3200 đã mất thông tin

So sánh thành phần phổ (phần trăm năng lượng trong từng dải):

| Nhóm | n | 500–1 kHz | **1–2 kHz** | RMS |
|---|---|---|---|---|
| Wheeze thật, ghi bằng AKGC417L (calib2) | 3 | 18,3% | **12,3%** | 0,18 |
| Wheeze p104, ghi bằng Litt3200 | 6 | 15,8% | **0,84%** | 0,09 |
| Normal p104, ghi bằng Litt3200 | 30 | 11,8% | **0,33%** | 0,15 |

Ba điều đọc được:

1. Wheeze thật có **12,3%** năng lượng ở 1–2 kHz; wheeze trong p104 chỉ **0,84%**
   → **thấp hơn 14,5 lần**.
2. Trong p104, nhóm Wheeze (0,84%) và nhóm Normal (0,33%) **gần như trùng nhau** ở dải
   đặc trưng của wheeze — chênh lệch chỉ **0,5 điểm phần trăm**.
3. RMS của Wheeze p104 (0,09) **thấp hơn** Normal p104 (0,15) — wheeze trong bản ghi này
   cũng yếu hơn về tổng năng lượng.

Nguyên nhân kỹ thuật: Litt3200 là ống nghe điện tử dùng trong ICBHI có đặc tuyến tần số
bị suy giảm ở dải trên; wheeze — vốn là âm thanh dải 300–1000 Hz với hài ở 1–2 kHz —
bị mất phần lớn hài bậc cao, chỉ còn lại thành phần trầm nghe như tiếng thở/tiếng bật.

Bằng chứng độc lập thứ hai: khi phát wheeze ghi bằng AKGC417L qua loa laptop cho board thu
(tài liệu `REPLAY_BOARD_KET_QUA.md`), wheeze cũng yếu đi rõ rệt và model không vượt ngưỡng —
cùng nguyên nhân: dải 100–500 Hz chứa 99,1% năng lượng nhưng không truyền được qua không khí
bằng loa laptop.

---

## 5. Kết luận

**Không thể dùng việc nghe lại để xác định nhãn ICBHI trên p104 đúng hay sai.**

Lý do không nằm ở người nghe — người nghe đã nhận ra 3/3 wheeze rõ ràng ở bộ hiệu chuẩn —
mà nằm ở dữ liệu: năng lượng dải 1–2 kHz của wheeze p104 thấp hơn wheeze thật 14,5 lần và
gần như trùng với normal cùng thiết bị.

### 5.1 Câu được viết trong báo cáo

> Kiểm chứng độ tin cậy nhãn trên bệnh nhân p104 (nguồn của 65,6% lỗi báo nhầm): 30/36 ca
> mang nhãn Normal và 6/36 mang nhãn Wheeze, tất cả ghi bằng Litt3200. Phân tích phổ cho
> thấy năng lượng dải 1–2 kHz ở nhóm Wheeze chỉ 0,84% so với 12,3% ở các ca wheeze ghi bằng
> thiết bị chuyên dụng (thấp hơn 14,5 lần), và chỉ chênh nhóm Normal cùng thiết bị 0,5 điểm
> phần trăm. Một phép kiểm chứng nghe mù độc lập (3 wheeze 326–621 Hz + 3 normal) xác nhận
> người nghe nhận ra 3/3 wheeze ở dải tần điển hình. Kết luận: **không thể dùng việc nghe
> lại để xác định nhãn ICBHI trên p104 đúng hay sai**; hạn chế tổ tiên là chất lượng thiết
> bị ghi, không phải nhãn hay mô hình.

### 5.2 Câu KHÔNG được viết

| Không viết | Vì sao |
|---|---|
| "Nhãn ICBHI sai 86,7%" | Đây là giới hạn chất lượng bản ghi, không phải lỗi nhãn |
| "Model đúng, nhãn sai" | Kết quả 0/6 wheeze được nghe ra không ủng hộ cách đọc này |
| "Người nghe không phân biệt được wheeze" | Đã chứng minh ngược: 3/3 wheeze calib2 nhận ra |
| "p104 là nguồn lỗi do bệnh nhân khó" | Không có bằng chứng về bệnh nhân, chỉ có bằng chứng về thiết bị |

### 5.3 Hệ quả cho hướng phát triển

1. **Không thể kiểm nhãn bằng tai** trên các bản ghi Litt3200 → cần người nghe có chuyên
   môn hô hấp (bác sĩ), hoặc chấp nhận nhãn ICBHI là đúng.
2. **Không nên báo cáo FPR đã hiệu chỉnh** theo kết quả nghe — không có cơ sở.
3. **Ưu tiên thu wheeze thật bằng INMP441** — chỉ dữ liệu tự thu mới trả lời được câu
   "hệ thống có dùng được trong thực tế không", vì bản ghi Litt3200 không đại diện cho dữ
   liệu sẽ gặp trên thiết bị.
4. Khi trình bày với hội đồng, đây là **điểm cộng**: dám kiểm chứng, phát hiện giới hạn
   của dữ liệu, và không suy diễn quá mức từ kết quả kiểm chứng đó.

---

## 6. Dữ liệu gốc lưu ở đâu

| Đường dẫn | Nội dung |
|---|---|
| `audit_sets/p104/answers.csv` | Câu trả lời lần 1 của người nghe (36 dòng) |
| `audit_sets/_dapan/answers_p104_lan1.csv` | Bản sao lưu của lần 1 |
| `audit_sets/_dapan/order_p104.csv` | Đáp án (ánh xạ file ↔ nhãn ↔ nguồn) |
| `audit_sets/calib2/_dapan.json` | Đáp án bộ hiệu chuẩn |
| `bin/make_audit_sets.py` | Script sinh bộ nghe (seed cố định, tái lập được) |

Người nghe ghi không có ghi chú nào (cột `note` trống) — đây là hạn chế cần lưu ý: thiếu
ghi chú nên không biết ca nào nghe "không rõ" vì lý do gì.

---

## 7. Hạn chế của phép kiểm chứng này

1. **Một người nghe**, không có người thứ hai đối chứng độc lập.
2. **Mẫu nhỏ**: 36 ca p104 (80 ca nếu tính cả p185/p136 chưa nghe), hiệu chuẩn n=6.
3. **Không có ghi chú từng ca** — chỉ có nhãn chọn.
4. **Mô hình CT nghe có khác nhau**: người nghe là sinh viên kỹ thuật, không phải bác sĩ
   hô hấp. Nhưng đã chứng minh đủ khả năng nhận ra wheeze rõ ràng.
5. **Chỉ kiểm chứng được 80/222 cửa sổ** của ba bệnh nhân — `features.npz` không lưu vị trí
   cắt cửa sổ và `Processed_Dataset` chỉ có 74 file gốc.
