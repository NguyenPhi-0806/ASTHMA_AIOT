# Kế hoạch việc song song — trong lúc audit nhãn mù chạy

Cập nhật: 2026-11-06 10:17. Trạng thái trước file này: 7 bước lộ trình + lộ trình §4 đã xong.

---

## 0. Phát hiện mới khi rà: lỗi tái lập của `train_v9_clean.py`

`AI_REVIEW_PACKAGE_ASTHMA_AI/source_code/train_v9_clean.py:118`

```python
rng = np.random.default_rng(SEED + int(np.frombuffer(os.urandom(2), np.uint16)[0]))
```

Dòng này nằm trong `context_stems()`, hàm cắt cửa sổ cho **mọi file ICBHI và SPRSound**.
`os.urandom(2)` sinh số ngẫu nhiên từ hệ điều hành, **bỏ qua hoàn toàn** `SEED = 42`.

**Hệ quả đo được** (chạy 5 lần cùng một file):

| Lần | `lead_in` |
|---|---|
| 1 | 2666 mẫu (0.167 s) |
| 2 | 1806 mẫu (0.113 s) |
| 3 | 13045 mẫu (0.815 s) |
| 4 | 3543 mẫu (0.221 s) |
| 5 | 12152 mẫu (0.759 s) |

Nếu bỏ `os.urandom`, cùng seed 42 luôn cho `lead_in = 11434 mẫu (0.715 s)`.

**Vì sao đáng lo:**

1. Tài liệu `AI_REVIEW_PACKAGE_ASTHMA_AI/03_*.md` ghi *"Có thể tái lập bằng
   `tools/train_v9_clean.py` với seed 42"* — **câu này hiện không đúng**.
2. Mỗi file ICBHI được cắt thành 3 cửa sổ; cách chèn im lặng đầu/cuối thay đổi
   ngẫu nhiên → nội dung từng cửa sổ thay đổi → kết quả huấn luyện thay đổi.
   `trainV9/features.npz` trên máy là **một lần chạy cụ thể, không tái tạo được**.
3. Nếu có thành viên chạy lại script rồi báo "được 0.72 chứ không phải 0.70",
   sẽ mất thời gian truy xét — trong khi nguyên nhân là dòng này.
4. Không ảnh hưởng đến tính đúng của model đang chạy trên chip (dùng `features.npz`
   và `asthma_v9_f32.tflite` có sẵn). Chỉ ảnh hưởng **khả năng tái lập**.

**Cách sửa (chưa làm, chờ quyết định):** thay bằng seed tiền định theo chỉ số file:

```python
rng = np.random.default_rng(SEED * 100003 + file_index)
```

Sửa xong phải **huấn luyện lại** để có `features.npz` tái lập được — tức là sinh ra
một model v9' khác v9 hiện tại. Chỉ nên làm nếu có thời gian và nếu báo cáo cần
khẳng định "tái lập được".

**Khuyến nghị:** không train lại ngay. Chỉ cần **đổi một câu trong báo cáo**, từ
"có thể tái lập với seed 42" thành "kết quả thu được trên một lần sinh cửa sổ có
thành phần ngẫu nhiên; script hiện chưa cố định seed trong hàm cắt cửa sổ". Đó là
cách trung thực và không tốn thời gian.

---

## 1. Việc TÔI làm được, không cần ai

Xếp theo mức hữu ích cho đồ án.

| # | Việc | Thời gian | Vì sao đáng làm |
|---|---|---|---|
| **A1** | Viết file `TRA_LOI_HOI_DONG.md` — 25–30 câu hỏi hội đồng hay hỏi kèm câu trả lời đúng số, dẫn nguồn tới `bin/*.json` | ~30 phút | Dùng trực tiếp khi bảo vệ. Câu hỏi kiểu "Sao 0/325 mà vẫn bảo vệ?", "Recall 88% hay 70%?", "INT8 đâu?" |
| **A2** | Sinh biểu đồ PNG từ `replay_v9_metrics.json` + `fpr_patient_ci.json`: (a) FPR/recall theo ngưỡng, (b) KTC theo patient vs theo cửa sổ, (c) top-5 FP theo patient | ~20 phút | Báo cáo có hình thay vì bảng chữ. Hội đồng nhìn hình hiểu nhanh hơn |
| **A3** | Mở rộng `consistency_scan.py` quét cả file `.docx` (hiện chỉ quét `.json` + `.md`) | ~40 phút | Bắt được số cũ còn sót trong 4 báo cáo Word |
| **A4** | Viết `bin/reproduce_all.sh` — chạy 1 lệnh sinh lại toàn bộ số trong `BANG_SO_LIEU_CHUAN.md` | ~15 phút | Người chấm gõ 1 lệnh là kiểm được hết |
| **A5** | Kiểm tra 3 báo cáo vừa sửa có số nào mâu thuẫn nhau lần nữa (đọc chéo) | ~20 phút | Tôi đã sửa từng file riêng, chưa đối chiếu chéo |
| **A6** | Viết mục "Hạn chế và hướng phát triển" chuẩn cho báo cáo NCKH | ~25 phút | Đây là phần hội đồng chấm điểm nhiều |
| **A7** | Dọn `audit_blind/order.csv` khỏi chỗ dễ bấm nhầm sau khi audit xong | 2 phút | An toàn thao tác |

## 2. Việc CẦN NGƯỜI làm (không phải tôi)

| # | Việc | Ai | Thời gian | Vì sao cần người |
|---|---|---|---|---|
| **B1** | Nghe 60 file audit nhãn mù | bạn | ~12 phút | Đang làm. Tai người, không thay được |
| **B2** | **Audit nhãn mù mở rộng** — nghe riêng các cửa sổ model báo FP | 2–3 người | 2–3 giờ mỗi người | Xem §3 bên dưới. **Đây là việc giá trị nhất cho thành viên** |
| **B3** | Thu mẫu wheeze **thật bằng INMP441** (mic của hệ thống) | 1–2 người | 1 buổi | Không ai thay được. Xem §4 |
| **B4** | Đo đáp tuyến loa điện thoại/laptop trong phòng thật | 1 người | 30 phút | Cần ở cùng phòng với thiết bị |
| **B5** | Chạy thử toàn bộ hệ thống ở phòng khác (domain shift thật) | 1–2 người | 2 giờ | Cần mang thiết bị đi nơi khác |
| **B6** | Trả lời độc lập: "Model này có dùng được chưa?" trước khi xem kết quả | tất cả | 10 phút | Xem §5 — chống thiên lệch |

## 3. Việc giá trị nhất cho thành viên: audit FP mở rộng

Con số `FPR = 16.5%` (244 FP / 1482 cửa sổ Normal) là con số **dễ bị hội đồng chất
vấn nhất** và cũng là con số **có khả năng cải thiện thật** nếu nhãn ICBHI sai.

FP không rải đều: **5 bệnh nhân chiếm 75%** toàn bộ FP.

| Patient | Cửa sổ Normal | FP | FPR riêng |
|---|---|---|---|
| p104 | 90 | 59 | **65.6%** |
| p185 | 111 | 40 | **36.0%** |
| p151 | 150 | 39 | 26.0% |
| p157 | 186 | 26 | 14.0% |
| p136 | 21 | 19 | **90.5%** |

Chỉ cần nghe **90 file của p104** là đã kiểm được 24% toàn bộ FP. Nghe thêm p185 và
p136 là phủ được ~45%.

**Cách chia cho thành viên:**

- Người 1: nghe 90 cửa sổ của p104
- Người 2: nghe 111 của p185 + 21 của p136
- Người 3: nghe 150 của p151 (bệnh nhân này cũng có wheeze thật → nghe cả 2 loại)
- Người 4 (nếu có): 186 của p157

Bắt buộc: **mỗi người nghe mù** — tôi sinh file đã xáo trộn và ẩn tên, không ai
biết file nào là FP. Sau đó tôi mới đối chiếu. Nếu một người biết trước đáp án thì
kết quả vô giá trị.

**Quy ước:** một người nghe 100% file, hoặc hai người nghe độc lập 30–50 file chung
để đo độ đồng thuận (Cohen's kappa). Hai người nghe chung là cách chắc chắn hơn.

## 4. Việc không ai thay được: thu wheeze thật bằng INMP441

Đây là **lỗ hổng lớn nhất** của đồ án và là lý do replay 0/38 không kết luận được gì.

Hiện có: 0 file wheeze thu bằng INMP441. Mọi wheeze đều từ ICBHI ghi bằng ống nghe
áp thành ngực, dải 100–500 Hz.

Không cần bệnh nhân thật. Có thể thu:

1. **Người khỏe thở mạnh** qua mic đặt trước miệng/nhẹp cổ — không có wheeze thật
   nhưng có ích làm negative chuẩn (mục đích: kiểm tra model không báo nhầm)
2. **Bệnh nhân COPD/hen có sẵn trong gia đình/người quen** nếu có — đây là dữ liệu quý
3. **Nếu không có ai**: vẫn nên thu 20–30 file ho, thở, nói, nền phòng **bằng INMP441**
   — hiện board chỉ có 607 cửa sổ, đều từ nguồn khác

Lưu ý đạo đức: nếu thu người khác phải có đồng ý, và ghi rõ trong báo cáo.

## 5. Việc chống thiên lệch: trả lời trước khi xem

Trước khi ai đó thấy `audit_crosscheck.py` cho kết quả, hỏi **từng thành viên độc lập**:

> "Theo bạn, trong 244 cửa sổ ICBHI gán nhãn Normal mà model báo Wheeze, có bao
> nhiêu phần trăm thực sự có tiếng rít? Trả lời một con số, không cần giải thích."

Ghi các con số lại vào file, kèm ngày giờ. Sau khi có kết quả thật, so sánh.

Lý do: nếu ai đã thấy "FPR có thể thấp hơn", họ sẽ nghe ra wheeze ở mọi file.
Đây là mẹo nhỏ nhưng làm báo cáo đáng tin hơn nhiều.

## 6. Thứ tự ưu tiên nếu thời gian có hạn

1. B1 (đang làm) — audit 60 file, 12 phút, rẻ nhất
2. A1 — bộ câu hỏi hội đồng, dùng ngay khi bảo vệ
3. B2 — audit FP p104 (1 người, 90 file, 20 phút) — có thể thay đổi con số 16.5%
4. A2 — biểu đồ, cho báo cáo trông chuyên nghiệp
5. B4 — đo đáp tuyến loa, đóng lỗ hổng phương pháp replay
6. Phần còn lại

## 7. Ghi chú minh bạch

- Số trong file này lấy từ `bin/replay_v9_metrics.json`, `bin/fpr_patient_ci.json`,
  `trainV9/features.npz`. Tái lập: xem §6 của `BANG_SO_LIEU_CHUAN.md`.
- Lỗi seed ở §0 do tôi phát hiện hôm nay, chưa có trong bất kỳ báo cáo nào.
- Bảng FP theo patient ở §3 lấy từ `fpr_patient_ci.json`, ngưỡng T_CONFIRM = 0.4650.
