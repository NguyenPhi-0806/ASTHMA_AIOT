# Trả lời câu hỏi hội đồng — Asthma AIoT

Mọi con số dưới đây đều có lệnh tái lập. Nguồn: `bin/replay_v9_metrics.json`,
`bin/fpr_patient_ci.json`, `trainV9/features.npz`, `docs/release/model_manifest.json`.

**Nguyên tắc khi trả lời:** dùng số đúng, nói rõ giới hạn, không bịa. Nếu bị hỏi mà
không chắc, trả lời "phần này chúng em chưa đo, đây là giới hạn của đồ án" — an toàn
hơn là đoán.

---

## Nhóm 1 — Về con số độ chính xác

### Q1. "Độ chính xác của mô hình là bao nhiêu?"

Trả lời theo **hai ngữ cảnh khác nhau**, đừng gộp:

| Ngữ cảnh | Số | Ý nghĩa |
|---|---|---|
| Phân loại 3 lớp (argmax) trên tập test nội bộ 566 mẫu | **90,99%** (515/566) | Đây là số "đẹp" của mô hình nhưng **không phải** số dùng để bảo vệ |
| Phát hiện wheeze trên ICBHI test (n=2628) | recall **59,7%** @T_CONFIRM, FPR **16,5%** | Đây mới là số trung thực cho bài toán phát hiện |

**Câu nên nói:**

> "Với bài toán phân loại ba lớp trên tập nội bộ, mô hình đạt 91,0% (515/566 mẫu).
> Nhưng mục tiêu thực của hệ thống là phát hiện wheeze trên bệnh nhân mới, và trên
> tập ICBHI test độc lập mô hình đạt recall 59,7% với tỉ lệ báo nhầm 16,5%. Hai con
> số này đo hai việc khác nhau — em xin trình bày rõ để không gây hiểu nhầm."

**Tại sao phải nói vậy:** nếu chỉ đưa 91,0% và hội đồng biết ICBHI test kém hơn,
bạn sẽ mất điểm tin cậy cho toàn bộ phần còn lại. Chủ động nêu ra thì ngược lại.

---

### Q2. "Trước đây tài liệu ghi recall 88%, giờ 59,7% — số nào đúng?"

**Số 59,7% đúng cho bản đang chạy trên chip.**

Lịch sử đổi số:

| Bản | Ngưỡng | Recall test | FPR |
|---|---|---|---|
| Bản cũ (v8.x) | 0,1665 / 0,3132 | 81,8% / 70,5% | 47,6% / 27,6% |
| **Bản đang chạy (v9, 04/11)** | **0,3400 / 0,4650** | **67,7% / 59,7%** | **24,8% / 16,5%** |

Recall 88% là con số **trên tập validation** của bản cũ, không phải test. Nó được
chép vào tài liệu mà không ghi rõ tập nào — đây là lỗi tài liệu đã phát hiện và
sửa trong `BANG_SO_LIEU_CHUAN.md`.

Ngưỡng được nâng vì ngưỡng cũ có FPR 47,6% — tức cứ 2 cửa sổ bình thường thì báo
nhầm 1, không dùng được cho thiết bị đeo.

---

### Q3. "Tại sao recall giảm từ 70,5% xuống 59,7% mà lại coi là tốt hơn?"

Vì **lợi ích và chi phí phải cân nhau**. Đây là đánh đổi có chủ đích:

| Ngưỡng | Recall | Precision | FPR | Báo nhầm mỗi 100 cửa sổ |
|---|---|---|---|---|
| 0,3132 (cũ) | 70,5% | 66,4% | 27,6% | 28 lần |
| 0,4650 (nay) | 59,7% | 73,7% | 16,5% | 17 lần |

Mỗi 10,8 điểm recall đổi lấy 11,1 điểm FPR và 7,3 điểm precision.

**Với thiết bị theo dõi liên tục tại nhà**, báo nhầm nhiều làm người dùng bỏ thiết bị
— đó là thất bại thực tế, không phải vấn đề kỹ thuật. Ngưỡng được chọn theo tiêu chí
"precision wheeze ≥ 70%", không phải "recall cao nhất".

**Nếu hội đồng hỏi "sao không để recall cao":** trả lời "em có cả hai cấu hình trong
tài liệu, chọn 0,4650 vì thiết bị dùng tại nhà; nếu dùng trong phòng khám có bác sĩ
xác nhận lại thì chọn 0,3400 hợp lý hơn."

---

### Q4. "Khoảng tin cậy của các con số?"

Đây là câu hỏi **khó nhất** và là điểm mạnh nếu trả lời được.

**Sai lầm thường gặp:** tính KTC theo *cửa sổ* (n=2628) → KTC rất hẹp, không trung thực
vì các cửa sổ của cùng một bệnh nhân tương quan mạnh với nhau.

**Cách đúng:** cluster bootstrap theo *bệnh nhân* (22 bệnh nhân có nhãn Normal).

| Ngưỡng | Recall | KTC 95% (theo BN) | FPR | KTC 95% (theo BN) |
|---|---|---|---|---|
| 0,3400 | 67,7% | **48,0 – 85,3%** | 24,8% | **13,8 – 38,8%** |
| 0,4650 | 59,7% | **39,2 – 79,8%** | 16,5% | **7,2 – 29,6%** |

So với KTC nếu tính sai theo cửa sổ:

| Ngưỡng | KTC theo BN | KTC (sai) theo cửa sổ | Rộng hơn |
|---|---|---|---|
| 0,3400 | 25,0 điểm | 4,4 điểm | **5,7×** |
| 0,4650 | 22,4 điểm | 3,8 điểm | **5,9×** |

**Câu nên nói:**

> "Khoảng tin cậy đúng phải tính theo bệnh nhân, không phải theo cửa sổ, vì 2628 cửa
> sổ chỉ đến từ 22 bệnh nhân. Tính đúng thì KTC rộng hơn gần 6 lần: FPR là 16,5% với
> KTC 7,2–29,6%. Em báo cáo cả hai để hội đồng thấy mức độ không chắc chắn thật."

**Hàm ý phải chấp nhận:** với 22 bệnh nhân, các con số này **chưa đủ để khẳng định
thiết bị dùng được**. Đó là lý do đồ án định vị là *nghiên cứu tiền khả thi*.

---

### Q5. "AUC 0,7849 có tốt không?"

AUC 0,785 là mức **trung bình**, không phải tốt (thường cần ≥0,85).

Quan trọng hơn: AUC là chỉ số **độc lập ngưỡng**, nghĩa là nó không cho biết hệ thống
có dùng được không. Một model AUC 0,785 vẫn có thể dùng nếu chọn ngưỡng tốt, hoặc
không dùng được nếu ngưỡng tệ.

**Câu nên nói:** "AUC 0,785 ở mức trung bình. Chỉ số em quan tâm hơn là recall 59,7%
ở FPR 16,5% — vì thiết bị phải chọn một ngưỡng cụ thể mới chạy được."

Có thể bổ sung: trên validation AUC là 0,878 — cao hơn test 0,785. Chênh lệch này
chính là **domain shift** và là nội dung chính của đồ án.

---

## Nhóm 2 — Về "0/325 không báo nhầm"

### Q6. "Nghe nói 325 file không báo nhầm lần nào, sao lại nói FPR 16,5%?"

Đây là **câu hỏi bẫy phổ biến nhất**. Phải tách rõ.

| | 325 file board (thu bằng INMP441) | ICBHI test |
|---|---|---|
| Nội dung | 148 Normal + 177 Cough | có wheeze thật |
| Có wheeze thật không? | **Không có mẫu nào** | Có 1146 mẫu |
| Model báo nhầm | 0/325 (max p=0,096) | 244/1482 = 16,5% |

**Câu nên nói:**

> "Hai con số này đo hai thứ khác nhau. 0/325 là **tỉ lệ báo nhầm trên dữ liệu thu
> bằng chính mic của thiết bị**, và nó chỉ chứng minh mô hình không quá nhạy tới mức
> báo wheeze khi không có gì. Nó **không** chứng minh mô hình phát hiện được wheeze,
> vì trong 325 file không có file wheeze nào. Muốn chứng minh độ nhạy phải có wheeze
> thật — đó là thiếu sót lớn nhất của đồ án và em ghi rõ trong phần hạn chế."

**Nếu bị hỏi tiếp "vậy 0/325 có nghĩa gì không":** có — nó là bằng chứng về **tính
ổn định trên domain riêng** (thiết bị + mic + phòng thật). Nếu model báo nhầm nhiều
trên chính dữ liệu nhà thì không dùng được gì. Nhưng đó là điều kiện *cần*, không
phải điều kiện *đủ*.

---

### Q7. "Vậy mô hình có phát hiện được wheeze thật không?"

Trả lời trung thực: **chỉ biết trên ICBHI, chưa biết trên mic của thiết bị**.

- Trên ICBHI (ghi bằng ống nghe): recall 59,7% — mô hình **có** học được đặc trưng wheeze
- Trên INMP441: **chưa có dữ liệu wheeze nào để kiểm** — đây là lỗ hổng

Nỗ lực lấp lỗ hổng bằng phát lại qua loa **không thành công về mặt phương pháp**, và
lý do đã được chứng minh (xem Q12).

---

## Nhóm 3 — Về thí nghiệm thất bại (replay 0/38)

### Q8. "Nghe nói phát lại 38 clip wheeze mà không phát hiện được clip nào?"

Đúng, và **đây không phải kết quả về mô hình**. Phải nói rõ ngay câu đầu.

Ba phép kiểm chứng minh **lỗi nằm ở đường truyền âm thanh, không ở firmware hay model**:

| Phép kiểm | Kết quả |
|---|---|
| (a) Lấy đúng đoạn PCM board thu được, đưa vào lại Python | board 0,0625 vs Python 0,06253 — **khớp 4 chữ số** |
| (b) Đưa file gốc (không qua loa) vào Python | clip 03: p=0,954 → **phát hiện được** |
| (c) Đo năng lượng mic thu | tiếng bíp 1 kHz RMS 0,165; clip wheeze chỉ 0,0137 ≈ **nền phòng 0,011–0,015** |

Phép (a) chứng minh firmware tính đúng. Phép (b) chứng minh model đúng. Phép (c)
chứng minh **âm thanh không tới được mic**.

---

### Q9. "Tại sao âm thanh không tới được mic?"

Đo phổ file gốc:

| Clip | 20–100 Hz | **100–500 Hz** | 500–1000 Hz | 1–2 kHz |
|---|---|---|---|---|
| 03_pat107 | 0,7% | **99,1%** | 0,1% | 0,0% |
| 13_pat133 | 19,2% | **58,6%** | 13,7% | 8,0% |

Wheeze trong ICBHI ghi bằng **ống nghe áp trực tiếp lên thành ngực**. Dải 100–500 Hz
truyền qua da và mô — nó **không truyền qua không khí tới một micro cách xa 5–20 cm**.
Loa laptop cũng không tái tạo được dải đó ở công suất đủ.

Đây là **domain shift về vật lý**, không phải lỗi lập trình.

---

### Q10. "Vậy thí nghiệm replay có vô ích không?"

Không. Nó cho ba thứ có giá trị:

1. **Chứng minh firmware khớp Python** trên dữ liệu thật (phép kiểm a)
2. **Phát hiện 3 lỗi thực nghiệm** sẽ tái phạm nếu không ghi lại: tai nghe Bluetooth
   chiếm đầu ra âm thanh, biến `peakValue` bị ghi đè bằng 0, âm lượng bị nâng ngoài ý muốn
3. **Định lượng giới hạn vật lý**: không thể kiểm tra mô hình bằng cách phát lại
   wheeze qua loa — biết điều này để **không ai làm lại và mất thời gian**

Và nó sinh ra một phát hiện kỹ thuật **quan trọng hơn cả thí nghiệm**: lỗi padding
trong DSP (xem Q11).

---

### Q11. "Có lỗi gì trong quá trình làm không?"

Có, và nên **chủ động nêu** — hội đồng đánh giá cao việc tự tìm ra lỗi.

**Lỗi 1 — lệch DSP giữa Python và C++ (nghiêm trọng nhất, đã sửa):**

Firmware đệm **512 mẫu số 0 ở đầu** tín hiệu rồi cắt khung tại `f × 625`. Python dùng
`librosa` với `center=True` (đệm nửa cửa sổ ở cả hai phía).

Kết quả: **12/129 khung đầu có năng lượng bằng 0** — gần 9,3% tensor đưa vào model
trên thiết bị là "im lặng giả", và mọi khung lệch pha 512 mẫu so với lúc huấn luyện.

Đo mức lệch trước và sau khi sửa:

| Tầng | Trước | Sau |
|---|---|---|
| Mel dB — sai khác trung bình | **3,133 dB** | 0,00014 dB |
| Mel dB — sai khác lớn nhất | **21,57 dB** | 0,0032 dB |
| Tương quan | 0,95978 | **1,00000** |
| Số clip đạt | — | **40/40** |

Sửa 1 dòng `AI_PAD` + cách cấp phát buffer. Kiểm tra thêm: 6/7 tầng còn lại **đã đúng
từ đầu**; sai khác bộ lọc C++ so với `scipy.butter` chỉ 1,9×10⁻⁷ — đúng ở mức nhiễu
số thực dấu phẩy động.

**Lỗi 2 — bảng precision 100% trong báo cáo v8.0 (đã sửa):**

Cột precision ghi 100% cho cả 3 lớp, nhưng ma trận cùng chỗ cho thấy Wheeze được báo
229 lần với chỉ 111 đúng → precision thật 48,47%. Số nghiệm thu đúng là **35,0% ± 4,0**
(trung bình 5 fold). Đã sửa và đánh dấu trong manifest.

**Lỗi 3 — script chưa tái lập được (phát hiện hôm nay, đã ghi tài liệu):**

`train_v9_clean.py` có dòng `os.urandom` khiến mỗi lần chạy tạo tập dữ liệu khác, dù
tài liệu ghi "seed 42". Không ảnh hưởng model đang chạy, chỉ ảnh hưởng khả năng tái
lập. Đã ghi trong `KE_HOACH_VIEC_SONG_SONG.md` §0.

---

## Nhóm 4 — Về phương pháp và so sánh

### Q12. "Sao không hỏi bệnh viện lấy dữ liệu wheeze?"

Đã xem xét. Rào cản: thời gian xin phép (thường 3–6 tháng), yêu cầu đạo đức đối với
dữ liệu bệnh nhân, và đồ án chạy trong học kỳ. Đây là hướng phát triển, không phải
thiếu sót về kỹ thuật.

Nguồn thay thế đã dùng: ICBHI 2017 (công khai, có nhãn), SPRSound (công khai),
CoughVID (công khai). Điểm chung: **không nguồn nào thu bằng INMP441**.

---

### Q13. "Sao không dùng bộ dữ liệu lớn hơn?"

Đã dùng: ICBHI 2017 (11.196 cửa sổ), SPRSound, CoughVID. Tổng 11.803 cửa sổ.

Vấn đề không phải số lượng mà **domain**: mọi nguồn công khai đều ghi bằng ống nghe
áp thành ngực, không ghi bằng mic MEMS trong không khí. Thêm dữ liệu cùng domain
không giải quyết được domain shift.

---

### Q14. "Mô hình chạy trên chip chưa? Có đúng thật không?"

Có. Boot log đọc trực tiếp từ board:

```
[TFLM] OK: model 104124 bytes crc32=b45f9136 arena 1063016 bytes
```

- Model thật: **104.124 byte**, float32, 23.709 tham số
- CRC32 trong firmware khớp CRC32 của file `.tflite` (tính độc lập)
- RAM dùng 49,8%, Flash 30,4%
- Thời gian suy luận ~1,6 s cho cửa sổ 5 giây, cộng DSP ~0,82 s

**Nếu bị hỏi "sao không dùng INT8 cho nhanh":** đã thử PTQ INT8 và **loại** — độ
chính xác sụt 11–17%. QAT giảm còn 0,71% nhưng chưa đủ làm cơ sở để đổi với thời gian
còn lại. Ghi rõ trong báo cáo.

---

### Q15. "So với công trình khác thì sao?"

Không nên so trực tiếp nếu khác tập dữ liệu và khác cách chia. Cách so trung thực:

- ICBHI 2017, chia theo bệnh nhân, 3 lớp → phần lớn công trình công bố accuracy 60–80%
  trên cùng bộ dữ liệu. Nhưng **họ có wheeze thật ở tập test và đánh giá phân loại**;
  đồ án này đánh giá **phát hiện nhị phân** ở một ngưỡng, khác bản chất.
- Nếu hội đồng nêu một con số cụ thể: hỏi lại "con số đó là chia theo bệnh nhân hay
  chia ngẫu nhiên?" — chia ngẫu nhiên làm rò rỉ bệnh nhân, accuracy cao hơn nhiều.

Đây là cách trả lời an toàn và đúng.

---

## Nhóm 5 — Câu hỏi khó, cần chuẩn bị kỹ

### Q16. "Vậy có dùng được cho bệnh nhân chưa?"

**Chưa.** Trả lời thẳng.

Lý do: chưa có dữ liệu wheeze thật thu bằng thiết bị; mới 22 bệnh nhân có nhãn âm
tính trong tập test; FPR thật có thể tới 29,6% (cận trên KTC). Chưa được phép dùng
để chẩn đoán.

Định vị đúng: **nghiên cứu tiền khả thi về kiến trúc hệ thống** — chứng minh được
DS-CNN 23,7K tham số chạy được trên ESP32-S3 trong thời gian thực, với DSP khớp
chính xác giữa Python và C++. Phần khoa học dữ liệu (độ nhạy với wheeze thật trong
không khí) là việc của giai đoạn sau.

---

### Q17. "Hệ thống có bảo mật không?"

Có: AES-128-GCM (`Docs_NCKH/Encrypt_AES-128-GCM.md`). Nếu bị hỏi sâu hơn về quản lý
khóa — trả lời đây là bảo mật đường truyền, không phải toàn bộ hệ thống.

---

### Q18. "Tại sao 3 cửa sổ lấy trung vị mà không lấy trung bình?"

Trung vị **bền với 1 cửa sổ bất thường**. Nếu 1/3 cửa sổ có tiếng ho hoặc nhiễu, trung
bình bị kéo lệch; trung vị vẫn cho kết quả của 2 cửa sổ còn lại. Lý do trực tiếp: dữ
liệu board có 177 mẫu ho — ho gây đáp ứng mạnh, cần chống.

Kèm debounce 2/3 để tránh báo một lần rồi thôi.

---

### Q19. "Thời gian đo 10 giây có đủ không? Sao không dài hơn?"

Đánh đổi: dài hơn → nhiều cửa sổ hơn → chính xác hơn nhưng người dùng phải thở lâu
hơn. 10 giây chia 3 cửa sổ 5 giây (**chồng lấp**, bước 2,5 s) là cân bằng. Tổng thời
gian thao tác khoảng 26 giây gồm hướng dẫn.

**Nếu hỏi "sao không 3 cửa sổ rời":** cửa sổ chồng lấp làm tăng xác suất có một cửa
sổ chứa trọn một chu kỳ wheeze, vì wheeze không liên tục suốt 5 giây.

---

### Q20. "Nếu phần cứng lỗi thì sao? Có phát hiện không?"

Có, hai lớp:

1. **Kiểm tra chất lượng tín hiệu** trước khi suy luận: quá nhỏ (RMS < 0,006) hoặc
   bị cắt đỉnh (>0,5% mẫu |v| ≥ 0,99) → trả mã lỗi, không suy luận
2. **Suy luận thất bại** → trả mã `INFER_FAIL` riêng, **không** trả về giá trị mặc
   định (Bug cũ: trả 1/3 rồi đi tiếp, đã sửa)

---

## Nhóm 6 — Câu hỏi về thiếu sót (chuẩn bị chịu đựng)

### Q21. "Đồ án này yếu nhất ở đâu?"

Trả lời thẳng, đừng chống đỡ:

> "Yếu nhất là **chưa kiểm chứng được trên wheeze thật thu bằng thiết bị**. Toàn bộ
> kết luận về độ nhạy dựa trên ICBHI — dữ liệu ghi bằng ống nghe. Em đã thử phát lại
> qua loa và phát hiện đường truyền không mang được dải wheeze quan trọng (100–500 Hz).
> Đây là giới hạn em ghi rõ trong báo cáo, và hướng khắc phục là thu trực tiếp bằng
> INMP441 — việc của giai đoạn sau."

Nêu thiếu sót **trước khi** hội đồng nêu ra là cách tốt nhất.

---

### Q22. "Số liệu có bị chọn lọc (cherry-pick) không?"

Có bằng chứng ngược lại, nêu ra:

- Báo cáo ghi cả **v10 thất bại** (5 cấu hình, recall 0,435/0,000/0,745/0,613)
- Ghi cả **3 thí nghiệm âm** (lọc phổ, lớp thứ 4, PTQ INT8)
- Ghi cả **replay 0/38 không thành công**
- Công bố **KTC rộng** (FPR 7,2–29,6%) thay vì chỉ số điểm

Đây là bằng chứng về tính trung thực — nên nói ra.

---

### Q23. "Vì sao chỉ 22 bệnh nhân có nhãn Normal trong test?"

Vì chia theo bệnh nhân và ICBHI chỉ có 126 bệnh nhân, sau khi chia train/val/test thì
phần test có 22 bệnh nhân có mẫu Normal. Đây là **giới hạn của bộ dữ liệu**, không phải
lựa chọn. Hệ quả là KTC rộng (Q4).

Không nên giảm số bệnh nhân test để "cân bằng" — làm vậy càng tệ.

---

### Q24. "FP tập trung ở 5 bệnh nhân — có phải model học vẹt không?"

Đây là câu hỏi rất hay, chuẩn bị sẵn:

FP @T_CONFIRM tập trung vào p104 (59/244), p185 (40), p151 (39), p157 (26), p136 (19)
— 5 người chiếm **75%**. Bỏ riêng từng người chỉ giảm FPR xuống 13,3–16,8% (từ 16,5%),
nghĩa là **không do một người** mà do cả nhóm.

Hai giải thích, chưa phân biệt được:
1. Nhãn ICBHI sai ở nhóm đó (đang kiểm bằng audit nhãn mù)
2. Đặc trưng giọng của nhóm đó kích hoạt model

Nói thẳng điều này — nêu ra **phân biệt được hai giả thuyết là công việc tiếp theo**,
và ta đang có công cụ để làm.

---

## Câu KHÔNG được nói

| Đừng nói | Vì sao | Nói thay bằng |
|---|---|---|
| "Độ chính xác 91%" (một mình) | Gây hiểu nhầm, không phải số phát hiện wheeze | "91% cho phân loại 3 lớp; 59,7% recall cho phát hiện wheeze trên ICBHI" |
| "Không báo nhầm lần nào" | Đúng với 325 file không wheeze, nhưng nghe như mô hình hoàn hảo | "0/325 trên dữ liệu không có wheeze; tỉ lệ báo nhầm thật trên ICBHI là 16,5%" |
| "Phát hiện wheeze chính xác 88%" | Số đó là validation bản cũ | "Recall test 59,7% ở ngưỡng đang chạy" |
| "Dùng được cho bệnh nhân" | Chưa có cơ sở | "Nghiên cứu tiền khả thi; cần thu wheeze thật bằng thiết bị" |
| "Replay chứng minh model kém" | Replay hỏng ở khâu truyền âm, không phải model | "Replay không kết luận được vì loa không tái tạo được dải 100–500 Hz" |
| "DSP đã khớp hoàn toàn từ đầu" | Có lỗi padding thật, đã sửa | "Sau khi sửa lỗi đệm khung, DSP khớp 40/40 clip ở mức nhiễu float32" |

---

## Ba câu mang theo nếu chỉ nhớ được ba

1. **"91% là phân loại 3 lớp; 59,7% là phát hiện wheeze trên ICBHI ở FPR 16,5% — em báo cáo cả hai."**
2. **"0/325 chứng minh mô hình ổn định trên dữ liệu của thiết bị, không chứng minh độ nhạy wheeze."**
3. **"Tính đúng thì FPR 16,5% có KTC 7,2–29,6% vì chỉ có 22 bệnh nhân; đồ án này là tiền khả thi, chưa phải thiết bị y tế."**

---

## Phụ lục: lệnh tái lập mọi số

```bash
# Số test/val/board + FP theo bệnh nhân
/home/nht/.venv-ai/bin/python bin/replay_v9_metrics.py

# Khoảng tin cậy theo bệnh nhân
/home/nht/.venv-ai/bin/python bin/fpr_patient_ci.py

# DSP khớp giữa C++ và Python
bash tools/dsp_parity/run_all.sh replay_clips

# Đối chiếu manifest với firmware thật
/home/nht/.venv-ai/bin/python docs/release/make_manifest.py

# Quét mâu thuẫn số liệu toàn dự án
/home/nht/.venv-ai/bin/python bin/consistency_scan.py
```
