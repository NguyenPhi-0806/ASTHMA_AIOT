# Hạn chế và hướng phát triển

Viết cho mục cuối báo cáo NCKH. Mỗi hạn chế nêu **bằng chứng đo được** và **hướng
khắc phục cụ thể**, không nói chung chung kiểu "cần thu thập thêm dữ liệu".

---

## 1. Hạn chế về dữ liệu

### 1.1 Không có mẫu wheeze nào thu bằng chính micro của thiết bị

**Đây là hạn chế nghiêm trọng nhất.**

- Toàn bộ dữ liệu wheeze dùng để huấn luyện và kiểm thử lấy từ ICBHI 2017, ghi bằng
  **ống nghe điện tử áp trực tiếp lên thành ngực** (Littmann, AKGC417L, Meditron).
- Micro INMP441 của thiết bị là micro MEMS thu **qua không khí**, cách nguồn âm 5–20 cm.
- Toàn bộ 607 cửa sổ thu bằng INMP441 trong đồ án ** không có một mẫu wheeze nào**.

**Hệ quả đã đo được:**

| Chỉ số | Giá trị | Ý nghĩa |
|---|---|---|
| Recall trên ICBHI test | 59,7% | Đo được, nhưng trên domain ống nghe |
| Recall trên INMP441 | **Chưa đo được** | Không có mẫu dương tính |
| FPR trên dữ liệu board | 0/69 | Chỉ chứng minh tính ổn định, không chứng minh độ nhạy |

Thí nghiệm phát lại qua loa đã thử và **thất bại vì lý do vật lý**: wheeze ICBHI có
99,1% năng lượng ở 100–500 Hz (clip 03), dải này truyền qua da/mô khi áp ống nghe
nhưng không truyền được qua không khí tới micro ở khoảng cách 5–20 cm.

**Hướng khắc phục (ưu tiên 1):**
1. Thu mẫu wheeze trực tiếp bằng INMP441 với bệnh nhân có đồng thuận (qua bệnh viện
   hoặc người quen có bệnh hen/COPD) — cần ít nhất 20–30 cửa sổ wheeze để bắt đầu đánh giá
2. Nếu không có bệnh nhân: thu mẫu **ho, thở, nói chuyện, tiếng phòng** bằng INMP441
   để mở rộng tập âm tính — hiện chỉ có 607 cửa sổ, cần thêm để biết FPR trên domain thật
3. Trước khi có dữ liệu wheeze thật: **không tuyên bố** thiết bị phát hiện được wheeze

### 1.2 Nhãn ICBHI có sai, đã chứng minh nhưng chưa định lượng được

Bệnh nhân 110 và 151 mang nhãn "Normal" nhưng nghe lại có tiếng rít rõ, mô hình báo
wheeze 90–99%. Lỗi nhiễm **cả tập train lẫn test**.

Ảnh hưởng: FPR 16,5% có thể **cao hơn** FPR thật, vì một phần "báo nhầm" là model đúng.

**Chưa định lượng được:** đang tiến hành audit nhãn mù 60 cửa sổ. Mẫu nhỏ nên chỉ
định hướng được, chưa đủ thay số chính thức.

**Hướng khắc phục:**
1. Audit mù mở rộng, ưu tiên đúng các cửa sổ model báo FP — 5 bệnh nhân chiếm 75% FP
2. Không sửa nhãn dựa trên dự đoán model — chỉ sửa dựa trên người nghe độc lập
3. Nếu tỉ lệ nhãn sai > 20%: báo cáo FPR kèm **hai** con số (thô và hiệu chỉnh)

### 1.3 Số bệnh nhân quá ít để kết luận thống kê

Chỉ **22 bệnh nhân** có nhãn Normal trong tập test ICBHI (2628 cửa sổ).

**Hệ quả:** khoảng tin cậy đúng (cluster bootstrap theo bệnh nhân) rộng hơn gần 6 lần
so với tính sai theo cửa sổ:

| Ngưỡng | Recall [KTC 95%] | FPR [KTC 95%] |
|---|---|---|
| 0,3400 | 67,7% [48,0 – 85,3%] | 24,8% [13,8 – 38,8%] |
| 0,4650 | 59,7% [39,2 – 79,8%] | 16,5% [7,2 – 29,6%] |

**Hướng khắc phục:** mở rộng tập test với bệnh nhân mới; báo cáo luôn dùng KTC theo
bệnh nhân; không so sánh chênh lệch < 10 điểm giữa hai mô hình khi KTC chồng lấn.

### 1.4 Báo nhầm tập trung vào vài bệnh nhân

5 bệnh nhân chiếm **75%** toàn bộ FP ở ngưỡng đang chạy:

| Bệnh nhân | Cửa sổ Normal | FP | FPR riêng |
|---|---|---|---|
| p104 | 90 | 59 | 65,6% |
| p185 | 111 | 40 | 36,0% |
| p151 | 150 | 39 | 26,0% |
| p157 | 186 | 26 | 14,0% |
| p136 | 21 | 19 | 90,5% |

Bỏ riêng từng người chỉ giảm FPR xuống 13,3–16,8% (từ 16,5%) → **không phải do một cá
nhân bất thường**, mà do cả nhóm.

Hai giả thuyết chưa phân biệt được: nhãn sai ở nhóm đó, hoặc đặc trưng giọng của nhóm
đó kích hoạt model.

**Hướng khắc phục:** audit mù đúng 5 bệnh nhân này (phủ 75% FP, ~560 cửa sổ); nếu là
nhãn sai → cải thiện được; nếu là đặc trưng giọng → cần thêm dữ liệu đa dạng giọng.

---

## 2. Hạn chế về phương pháp

### 2.1 Tính tái lập của quá trình sinh cửa sổ

`train_v9_clean.py:118` gọi `os.urandom(2)` trong hàm `context_stems()` — bỏ qua
`SEED = 42`. Hệ quả đo được: `lead_in` dao động 0,113–0,815 s giữa các lần chạy.

Tài liệu cũ ghi "có thể tái lập với seed 42" là **không đúng**. Script đã được ghi
nhãn để sửa; `trainV9/features.npz` trên máy là **một lần chạy cụ thể, không tái tạo
được**.

**Không ảnh hưởng model đang chạy trên chip** (model và features có sẵn, đã kiểm CRC32).

**Hướng khắc phục:** thay `os.urandom` bằng seed tiền định theo chỉ số file; huấn luyện
lại để có bộ dữ liệu tái lập; nếu thời gian không cho phép thì nói rõ trong báo cáo.

### 2.2 Lỗi DSP giữa Python và C++ — đã sửa nhưng đáng ghi lại

Firmware đệm 512 mẫu số 0 ở đầu tín hiệu rồi cắt khung tại `f×625`, trong khi Python dùng
`librosa` với `center=True` (đệm nửa cửa sổ hai phía). Kết quả: **12/129 khung đầu
bằng 0** — 9,3% tensor đưa vào model là "im lặng giả", và mọi khung lệch 512 mẫu.

Đã sửa; kiểm tra lại toàn bộ cho kết quả khớp ở mức nhiễu float32:

| Tầng | Trước khi sửa | Sau khi sửa |
|---|---|---|
| Mel dB — sai khác trung bình | 3,133 dB | 0,00014 dB |
| Mel dB — sai khác lớn nhất | 21,57 dB | 0,0032 dB |
| Tương quan | 0,95978 | 1,00000 |
| Số clip đạt | — | 40/40 |

**Bài học:** 6/7 tầng DSP còn lại đúng ngay từ đầu. Nếu kiểm tra từng tầng (thay vì so
toàn chuỗi) thì lỗi đã được định vị trong vài phút thay vì vài giờ.

### 2.3 Không có baseline máy học đơn giản để so sánh

Chưa so mô hình DS-CNN với baseline thuyết phục như: logistic regression trên đặc trưng
phổ thủ công, hoặc SVM trên MFCC. Không có baseline thì không chứng minh được **học sâu
cần thiết** cho bài toán này — có thể một mô hình đơn giản 1–2 KB cho kết quả tương đương.

**Hướng khắc phục:** huấn luyện logistic regression trên 10–20 đặc trưng phổ (năng
lượng dải, spectral centroid, zero-crossing rate) cùng cách chia bệnh nhân. Việc này
mất khoảng 1 buổi và **tăng sức nặng rất lớn** cho phần đóng góp.

### 2.4 Chưa có kiểm định thống kê giữa các phiên bản mô hình

Các so sánh v8 → v9 → v10 dựa trên chênh lệch điểm, chưa dùng kiểm định (McNemar, DeLong
với dữ liệu cặp). Với KTC rộng như trên, nhiều chênh lệch có thể không có ý nghĩa.

**Hướng khắc phục:** dùng McNemar trên cặp dự đoán từng cửa sổ (dữ liệu đã có sẵn trong
`features.npz` + model).

---

## 3. Hạn chế về hệ thống

### 3.1 Thời gian đo cố định 10 giây

3 cửa sổ 5 giây chồng lấp. Nếu người bệnh không có chu kỳ wheeze trong 10 giây đó, hệ
thống bỏ sót. Tổng thời gian thao tác khoảng 26 giây gồm hướng dẫn.

**Hướng khắc phục:** chế độ theo dõi liên tục với VAD, hiện tại đã có phần cứng nhưng
chưa đánh giá độ chính xác.

### 3.2 Không có phản hồi cho người dùng về chất lượng tín hiệu

Người dùng chỉ biết kết quả sau 26 giây, không biết mình đã đặt đúng vị trí chưa.

**Hướng khắc phục:** đèn/buzzer báo ngay khi tín hiệu yếu hoặc bị cắt đỉnh, trước khi
chạy suy luận.

### 3.3 Chưa đánh giá điện năng và độ bền

Chưa đo dòng tiêu thụ, thời lượng pin, độ ổn định khi chạy dài.

**Hướng khắc phục:** đo dòng ở chế độ chờ và chế độ đo; chạy liên tục 24 giờ để phát
hiện rò rỉ bộ nhớ.

### 3.4 Bảo mật chỉ ở mức đường truyền

AES-128-GCM bảo vệ dữ liệu truyền. Chưa có quản lý khóa, chưa có xác thực thiết bị,
chưa có cơ chế thu hồi.

**Hướng khắc phục:** nêu rõ phạm vi trong báo cáo; không tuyên bố "hệ thống bảo mật".

---

## 4. Những gì đã thử và thất bại (ghi lại để không ai làm lại)

Đây là phần nên có trong báo cáo — nó chứng minh tính nghiêm túc của phương pháp.

| Thí nghiệm | Kết quả | Kết luận |
|---|---|---|
| Lọc phổ (spectral gating, band ratio, spectral flatness) | Chặn nhầm 30–90% mẫu ho | Không dùng được |
| Thêm lớp thứ 4 `other_abnormal` (v8.2) | Normal recall sụp xuống 44,1% | Không dùng được |
| Lượng tử hóa PTQ INT8 | Sụt 11–17% độ chính xác | Loại |
| QAT INT8 | Sụt 0,71% (acc 0,894) | Giữ làm phương án dự phòng, chưa dùng |
| Phát lại wheeze qua loa laptop | 0/38 vượt ngưỡng | Không kết luận được — lỗi vật lý |

Riêng dòng cuối nên trình bày **đầy đủ ba phép kiểm** đã dùng để loại trừ lỗi firmware
(xem `Docs_NCKH/REPLAY_BOARD_KET_QUA.md` §2), vì nếu chỉ đưa "0/38" thì người đọc sẽ
hiểu sai là mô hình không hoạt động.

---

## 5. Hướng phát triển, xếp theo giá trị trên công sức

| # | Việc | Công sức | Giá trị |
|---|---|---|---|
| 1 | Thu wheeze thật bằng INMP441 (20–30 cửa sổ) | 1–2 buổi + xin phép | **Rất cao** — lấp lỗ hổng lớn nhất |
| 2 | Audit mù đúng 5 bệnh nhân chiếm 75% FP | 3–4 giờ (chia cho 2–3 người) | **Rất cao** — có thể cải thiện con số chính |
| 3 | Baseline logistic regression trên đặc trưng thủ công | 1 buổi | **Cao** — chứng minh học sâu cần thiết |
| 4 | Kiểm định McNemar giữa các phiên bản | 2 giờ | Cao — trả lời "chênh lệch có ý nghĩa không" |
| 5 | Sửa seed, huấn luyện lại để tái lập | 4–6 giờ (Colab) | Trung bình — quan trọng cho phản biện |
| 6 | Đo dòng tiêu thụ, chạy 24h | 1 buổi | Trung bình — câu hỏi chắc chắn bị hỏi |
| 7 | Phản hồi chất lượng tín hiệu cho người dùng | 1 ngày | Trung bình |
| 8 | Quản lý khóa cho AES-128-GCM | 2–3 ngày | Thấp với đồ án hiện tại |

---

## 6. Câu tổng kết nên viết trong báo cáo

> Đồ án xây dựng và kiểm chứng **kiến trúc hệ thống**: một mô hình DS-CNN 23.709 tham
> số chạy được trên ESP32-S3 trong thời gian thực (1,6 giây cho cửa sổ 5 giây), với
> chuỗi xử lý tín hiệu khớp chính xác giữa Python và C++ ở mức nhiễu số thực dấu phẩy
> động (sai khác ≤ 0,001 dB trên 40/40 clip).
>
> Về **độ nhạy lâm sàng**, kết quả hiện tại trên ICBHI test là recall 59,7% ở tỉ lệ báo
> nhầm 16,5% (KTC 95% theo bệnh nhân: 39,2–79,8% và 7,2–29,6%). Các con số này đo trên
> dữ liệu ghi bằng ống nghe, **không** đo trên mic của thiết bị. Việc xác nhận độ nhạy
> trong điều kiện thực tế đòi hỏi dữ liệu wheeze thu trực tiếp bằng micro của hệ thống —
> đây là hướng phát triển ưu tiên tiếp theo, không phải kết quả đã có.
>
> Hệ thống ở trạng thái **nghiên cứu tiền khả thi**, chưa phải thiết bị y tế.
