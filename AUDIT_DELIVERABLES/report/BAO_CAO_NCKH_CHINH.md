# BÁO CÁO NGHIÊN CỨU KHOA HỌC — BẢN KIỂM TOÁN KỸ THUẬT (CANONICAL)

**Đề tài:** Nguyên mẫu AIoT hỗ trợ phân tích âm thanh hô hấp (phát hiện dấu hiệu wheeze)
**Phạm vi báo cáo này:** kiểm toán kỹ thuật–khoa học độc lập, tái lập toàn bộ số liệu, sửa lỗi
có bằng chứng, ghi rõ điều chưa làm được.
**Ngày:** 2026-11-06 · **Người thực hiện:** kiểm toán viên độc lập (không phải nhóm tác giả)
**Mã nguồn được kiểm:** `git HEAD 9efdca7` + working tree (có 22 file sửa chưa commit)
**Model:** `trainV9/asthma_v9_f32.tflite` · 104 124 B · sha256 `b6da6ff70c4d5fccc0a483a1419f178b29755f57535eb32ac2b5c4e56b2f6d44` · CRC32 `0xb45f9136`

> **Từ chối trách nhiệm (bắt buộc giữ nguyên trong mọi trích dẫn):**
> Đây là **nguyên mẫu nghiên cứu hỗ trợ phân tích âm thanh hô hấp**. Hệ thống **không** chẩn đoán
> bệnh, **không** dự báo cơn hen, **không** thay thế ý kiến bác sĩ. Mọi kết quả trong báo cáo này
> là kết quả kỹ thuật trên cơ sở dữ liệu âm thanh đã thu sẵn hoặc trên bàn thử, không phải kết quả
> lâm sàng.

---

## 0. Tóm tắt cho người đọc nhanh (1 trang)

### 0.1 Đóng góp của đợt kiểm toán

1. **Tái lập được toàn bộ số liệu mô hình trên tập `features.npz`**: chạy lại 6 script, so JSON gốc
   — khớp từng chữ số (AUROC test **0.7849**; recall wheeze @0.465 = **0.5969**; FPR = **0.1646**).
2. **Phát hiện 7 lỗi có bằng chứng**, trong đó 3 lỗi P0 ảnh hưởng trực tiếp số liệu công bố:
   - KTC theo cụm tính **sai đại lượng** (dùng độ chính xác thay vì FPR) → đã sửa, có test.
   - Báo cáo dùng "normal recall 0.892" (softmax thuần) cho **hành vi firmware**, thực tế **0.7368**.
   - Ngưỡng 0.3400 **không sinh theo quy tắc đã ghi** (quy tắc cho 0.1432).
3. **Phát hiện điểm yếu chính của nguyên mẫu** bằng thí nghiệm so sánh trực tiếp: cùng 38 clip,
   mô hình offline phát hiện **31/38**, replay qua loa trên board **0/38** (trung vị p 0.689 vs 0.051).
   ⇒ Mất mát nằm ở **kênh âm của nguyên mẫu**, không phải ở mô hình.
4. **Chỉ ra rằng kết quả "không nhận sai" được tạo ra từ dữ liệu không tồn tại**: bộ nghe mù 60 file
   trống hoàn toàn; bộ "calib2" **có dữ liệu nhưng không có câu trả lời** của người nghe nên không kiểm
   lại được (và tần số 326 Hz ghi trong tài liệu không tái lập — đo được 219 Hz); thí nghiệm nghe p104
   dùng sai mã trả lời.
5. **Dựng bộ test mới** (8 test logic firmware trên host, 6 test metric, 12 test script, 8 test đối
   chứng âm, 40 clip DSP độc lập) để chặn lỗi tái phát.

### 0.2 Con số được dùng trong báo cáo (đã kiểm)

| Chỉ số | Giá trị | Điều kiện | Trạng thái |
|---|---|---|---|
| AUROC test ICBHI | **0.7849** | 2 628 cửa sổ, 1 482 normal / 1 146 wheeze | VERIFIED |
| AUROC val ICBHI | 0.8784 | 942 cửa sổ | VERIFIED |
| Recall wheeze @ T_CONFIRM 0.465 | **0.5969** (684/1146) | KTC cụm [0.4018, 0.7920] | VERIFIED |
| Precision @ 0.465 | 0.7371 (684/928) | | VERIFIED |
| FPR @ 0.465 | **0.1646** (244/1482) | KTC cụm [0.0764, 0.2904] | VERIFIED |
| Recall / FPR @ T_ALERT 0.34 | 0.6771 / 0.2483 | KTC FPR [0.1408, 0.3839] | VERIFIED |
| **Normal được giữ đúng theo đúng chuỗi firmware** | **0.7368** | offline, tái hiện `ai_tflm_f32_real` + `ai_decide` | NEW |
| Wheeze "có dấu hiệu" (WHEEZE hoặc SUSPECTED) | 0.7086 | như trên | NEW |
| Board test: cough / normal | 0.8824 / 0.6286 | 69 cửa sổ, **0 wheeze** | VERIFIED |
| Recall wheeze trên thiết bị | **chưa đo** | không có mẫu wheeze thu bằng thiết bị | NOT MEASURED |
| DSP firmware vs pipeline huấn luyện | mean ≤ 5.1e-3 dB, max ≤ 0.2475 dB | 40 clip, kiểm tra độc lập bằng librosa | VERIFIED |
| Replay qua loa | **0/38 cảnh báo** (2 đợt) | cùng clip offline 31/38 | VERIFIED (âm tính) |

### 0.3 Các tuyên bố **phải bỏ hoặc sửa** (chi tiết ở `audit/reconcile_claims.md`)

| Tuyên bố cũ | Vấn đề | Thay bằng |
|---|---|---|
| "normal recall 0.892" | chỉ đúng cho softmax thuần | **0.7368** (firmware) |
| "65,6 % lỗi báo nhầm (p104)" | 65.6 % là FPR của riêng p104 | **24.2 %** tổng FP (59/244) |
| "ECE 0.1486 → 0.0262" | số của v8.3 | v9: **0.0643 → 0.0254** (val), test 0.0840 |
| "ngưỡng 0.1665 / 0.3132" | ngưỡng v8.1 | **0.3400 / 0.4650** |
| "12/129 khung bị cắt" | không đúng với mã hiện tại | **không có khung nào bị cắt** |
| "23 709 tham số" | không tái lập | **~23.4k** |
| "3.133 dB trước khi sửa" | không có artifact tái tạo | **UNVERIFIED** — chỉ báo số hiện tại |
| "0/37 cửa sổ báo nhầm wheeze (board)" | không có file kết quả này | board test **69 cửa sổ, 0 vượt ngưỡng**, nhưng **không có wheeze** trong dữ liệu |
| "đã kiểm chứng nhãn bằng nghe mù" | 60/60 câu trả lời trống | **chưa làm được** |
| "calib2: 3/3 wheeze, 1/3 normal" | bộ dữ liệu có (6 wav + đáp án), **thiếu file câu trả lời**; tần số 326 Hz không tái lập (đo được 219 Hz) | chỉ dùng như "dữ liệu hiệu chuẩn có tồn tại", **không** trích 3/3 & 1/3 làm bằng chứng |

---

## 1. Đặt vấn đề và phương pháp kiểm toán

### 1.1 Câu hỏi nghiên cứu

1. Mô hình có thực sự phân biệt wheeze trên dữ liệu chưa thấy không, và **chính xác đến đâu**?
2. Các con số đã công bố có **tái lập được** không?
3. Chuỗi **tiền xử lý trên thiết bị có khớp** với lúc huấn luyện không?
4. Hành vi **ra quyết định** của firmware có đúng như tài liệu mô tả không?
5. **Nguyên mẫu** (thiết bị) có hoạt động như mô hình offline không?
6. Những kết luận nào **không còn bằng chứng** và phải rút lại?

### 1.2 Nguyên tắc

- **Không tin số cũ.** Mọi số phải do một lệnh trong `audit/commands_run.md` sinh ra, có JSON/log
  trong `AUDIT_DELIVERABLES/evidence/`.
- **Phân loại trạng thái** (pack 01): VERIFIED / PARTIAL / UNVERIFIED / CONTRADICTED, thêm
  NEW (đo mới) và NOT MEASURED (không có dữ liệu).
- **Thiết bị thật tách khỏi mô phỏng**: kết quả trên host không được viết là "trên board".
- **Không sửa dữ liệu/thí nghiệm**: thí nghiệm âm tính (replay 0/38) được giữ và công bố.

### 1.3 Phân tầng bằng chứng (dùng xuyên suốt báo cáo)

| Tầng | Định nghĩa | Ví dụ trong dự án |
|---|---|---|
| **STATIC_VERIFIED** | kiểm bằng đọc mã/hash | model header == tflite |
| **HOST_TESTED** | chạy mã nguồn trên máy tính | `ai_decision.h` biên dịch nguyên văn + 8 test |
| **OFFLINE_INFERRED** | chạy mô hình trên dữ liệu có sẵn | các con số ICBHI |
| **BOARD_TESTED** | chạy trên ESP32-S3 có log | chỉ có replay (âm tính); **không có log nào trong repo** |
| **BLOCKED** | không thể thực hiện | build, độ trễ, wheeze thật |

---

## 2. Dữ liệu và quy trình (những gì đã kiểm)

### 2.1 Nguồn dữ liệu

- ICBHI 2017 (đã tách trước): 118 hồ sơ ghi âm trong `.colab_local/Asthma_AI_Workspace/Processed_Dataset`
  (`0_Normal`, `2_Wheeze`). Chỉ dùng 2 lớp.
- Board (thiết bị tự thu): 325 file (normal/cough), không có wheeze.
- SPRSound, CoughVID: có trong pipeline huấn luyện nhưng **dữ liệu không có trong repo**.

Tập đặc trưng: `trainV9/features.npz` — 11 803 cửa sổ × (64 mel × 129 khung), float16 trong [0,1].

### 2.2 Phân chia tập và chống rò rỉ

| | train | val | test |
|---|---|---|---|
| ICBHI cửa sổ | 7 626 (6 033 normal / 1 593 wheeze) | 942 (645/297) | 2 628 (1 482/1 146) |
| Board cửa sổ | 538 (244/294 cough) | - | 69 (35/34 cough) |
| Nhãn hồ sơ ICBHI | 76 | 18 | 24 |

- Giao ba tập theo **hồ sơ** = ∅ (`bin/audit/leakage_check.py` → PASS).
- Board: 260 file train / 65 file test, **giao = 0**.
- 1 cặp cửa sổ trùng nhau (4153 ↔ 4154) **trong** train, không ảnh hưởng test.
- **Lưu ý trung thực:** "bệnh nhân" = **hồ sơ ghi âm**; một người có thể có nhiều hồ sơ ⇒ số người
  độc lập ≤ 118. Mọi KTC vì thế phải tính theo **cụm hồ sơ**, không theo cửa sổ.

### 2.3 Tiền xử lý (đọc trực tiếp từ mã)

`librosa.util.normalize` (đỉnh) → bandpass Butterworth bậc 5 [100, 2000] Hz (SOS) → pre-emphasis 0.97
→ mel 64 kênh Slaney 100–2000 Hz, n_fft 1024, hop 625, Hann → `power_to_db(ref=max, top_db=80)`
→ chuẩn hoá `(dB + 80)/80` → float16.

**Điểm quan trọng:** `top_db=80` và `ref=max` khiến giá trị dB **phụ thuộc chính cửa sổ đó** chứ
không phải một mức âm tuyệt đối. Điều này giải thích vì sao (i) đặc trưng board có 59 % ô ≈ 0
(vì board yên tĩnh/đơn điệu), và (ii) FPR phụ thuộc mạnh vào **tỉ số tín hiệu/nền trong cửa sổ**,
không phụ thuộc mức âm.

---

## 3. Mô hình: nhận diện và kiểm chứng

### 3.1 Nhận diện (STATIC_VERIFIED)

| | Giá trị |
|---|---|
| File TFLite | 104 124 B, sha256 `b6da6ff7…`, md5 `f666f860…`, CRC32 `b45f9136` |
| Header C (`Asthma_Model.h`) | 659 850 B; payload **byte-identical** với `.tflite` (`n_diff_bytes = 0`) |
| Serialization | không version field (created bằng TF cũ hơn 1.5) |
| Input | `serving_default_mel_input:0` [1, 64, 129, 1] float32 |
| Output | `[1,1]` sigmoid (wheeze) + `[1,3]` softmax [normal, cough, wheeze] |
| Phép toán | 27 (4 khối DWConv+Conv+Mul+Add+MaxPool, Mean, FC 96→128, FC 128→3+softmax, FC 128→1+Logistic) |
| Tham số | ~23 408 hằng số học được (KHÔNG phải 23 709 như tài liệu) |
| Kích thước tensor | 3 543 904 B / 58 tensor (bộ nhớ lý thuyết) |

Lệnh: `python bin/audit/model_header.py` → `evidence/model_identity.json`.

### 3.2 Hai đầu ra — có thực sự độc lập?

Pearson(sigmoid, softmax-wheeze) = **0.9993** (test), 0.9987 (val), 0.9998 (board); lệch argmax 0.61 %.
Và một bộ logistic trên vector softmax (fit trên train) cho AUROC test **0.7844** ≈ 0.7849 của hệ.

⇒ **Sức phân biệt nằm ở đầu softmax**; đầu sigmoid + Platt chủ yếu là **hiệu chuẩn**. Không được
trình bày hai đầu là "hai mô hình độc lập" — đó là **một** mô hình với hai lối ra.

### 3.3 Baseline

| Bộ | AUROC val | AUROC test |
|---|---|---|
| B0: đoán theo tỉ lệ lớp | 0.5 | 0.5 |
| B1: mô hình v9 (đầu sigmoid + Platt) | 0.8784 | 0.7849 |
| B2: logistic trên log-softmax (fit train) | 0.8766 | 0.7844 |
| B3: logistic trên 8 thống kê mel-dB | 0.8374 | 0.6160 |

B3 cho thấy **thông tin thô về phổ mức năng lượng** vẫn mang tín hiệu (AUROC 0.616 trên test) —
một phần quan trọng của khả năng phát hiện có thể đến từ "cửa sổ có tiếng bất thường", không riêng
hình dạng wheeze. Đây là điểm phải bàn trong phần hạn chế.

### 3.4 Tổng quát hoá theo hồ sơ (điểm yếu thật sự)

Trên test ICBHI, 5 hồ sơ đóng góp **69 % tổng FP**; bỏ p104: FPR 0.1646 → **0.1329**, AUROC → 0.7969.

| Hồ sơ | FP / số cửa sổ normal | FPR |
|---|---|---|
| p104 | 59 / 90 | **0.656** |
| p185 | 40 / 111 | 0.360 |
| p151 | 39 / 150 | 0.260 |
| p157 | 26 / 186 | 0.140 |
| p136 | 19 / 21 | **0.905** |

(5 hồ sơ này chiếm 69 % tổng FP; p104 một mình = 24.2 %.)

⇒ Hiệu năng của hệ **không đồng đều giữa các bệnh nhân**. Báo cáo trước đó mô tả nguyên nhân bằng
"sai nhãn" nhưng **chưa có chứng cứ nghe lại** nào hợp lệ. Vì vậy hiện tại phải nói:
"FPR có thể cao tới 0.66 ở một hồ sơ; chưa xác định được là do nhãn hay do đặc điểm âm của hồ sơ đó".

---

## 4. Số liệu trên tập test và khoảng tin cậy

### 4.1 Lỗi phương pháp phát hiện được (P0, đã sửa)

Hàm KTC cũ tính `(flagged_pos + flagged_neg)/(total)` — **tỉ lệ được đánh dấu**, không phải
`P(flag | negative)`. Ví dụ phân biệt: 5 FP/220 âm tính → FPR đúng 0.0227, hàm cũ cho 0.0271.
Đã thay bằng ước lượng tỉ số theo cụm hồ sơ (`ratio_cluster_boot`), thêm test đối chứng.

### 4.2 Kết quả sau sửa

| | Điểm | KTC cụm 95 % | KTC naive (sai) |
|---|---|---|---|
| FPR @0.34 | 0.2483 | [0.1408, 0.3839] | [0.2263, 0.2703] |
| FPR @0.465 | 0.1646 | [0.0764, 0.2904] | [0.1458, 0.1835] |
| Recall @0.34 | 0.6771 | [0.4961, 0.8466] | hẹp giả tạo |
| Recall @0.465 | 0.5969 | [0.4018, 0.7920] | hẹp giả tạo |

**Cách đọc đúng:** "Với dữ liệu này, FPR của hệ có thể là 8 % hoặc 29 %; chưa thể nói chính xác
hơn bằng 2 628 cửa sổ nhưng chỉ 24 hồ sơ." Đây là **hạn chế cố hữu** của việc đánh giá trên ICBHI.

### 4.3 Ngưỡng: nguồn gốc không tái lập được (P0, chỉ có công cụ)

`bin/fit_thresholds.py` áp đúng quy tắc trong `ai_config.h` trên val:

| Quy tắc | T sinh ra | recall | precision | FPR |
|---|---|---|---|---|
| precision ≥ 0.50 | **0.1432** | 0.9293 | 0.5000 | **0.4279** |
| precision ≥ 0.70 | **0.4619** | 0.6768 | 0.7003 | 0.1333 |
| Firmware đang dùng | 0.3400 / 0.4650 | 0.8047 / 0.6768 | 0.6548 / 0.7028 | 0.1953 / 0.1318 |

⇒ T_ALERT = 0.34 **không** sinh theo quy tắc đã ghi. **Khuyến nghị báo cáo trung thực:**
"0.34 là điểm vận hành được chọn trên val; quy tắc sinh ngưỡng đã được viết lại trong
`bin/fit_thresholds.py`, và nếu áp thuần precision ≥ 0.50 thì FPR test là 0.43, không phù hợp để
dùng — vì vậy 0.34 được giữ như một lựa chọn thực dụng, ghi rõ là thực dụng."

---

## 5. Hiệu chuẩn (calibration)

| Tập | ECE raw | ECE sau Platt |
|---|---|---|
| val | 0.0643 | **0.0254** (bootstrap 0.0437 ± 0.008) |
| test | — | **0.0840** |

Điểm đáng chú ý trên test: bin thấp **sai lệch nặng** (p ∈ [0, 0.07] có tỉ lệ thực **0.181**;
p ∈ [0.07, 0.13] → **0.224**) trong khi bin cao tốt (0.87–0.93 → 0.970; 0.93–1.00 → 1.000).
Nguyên nhân: Platt được fit trên val có tỉ lệ wheeze 0.315, test có 0.436 ⇒ hệ **đánh giá thấp**
xác suất trên test (trung bình 0.369 so với 0.436).

⇒ **Quy tắc ngôn ngữ bắt buộc:** không nói "p < 0.1 nghĩa là bình thường"; phải nói
"**không có bằng chứng âm học của wheeze trong cửa sổ này**".

---

## 6. DSP trên thiết bị (parity) — hai phép kiểm tra độc lập

Phép kiểm tra A (của dự án): `tools/dsp_parity/run_all.sh` — 40/40 PASS, mean 4.36e-4 dB,
max 0.2475 dB. **Hạn chế:** `compare.py` viết lại đúng công thức C++ nên có thể cùng sai.

Phép kiểm tra B (kiểm toán viên thêm): dùng **chính `dsp_utils.py` và librosa** của lúc huấn luyện,
so với đầu ra `ai_dsp.h` thật:
- mean|Δ|: 2.4e-05 … 5.12e-03 dB; max|Δ|: 3.0e-04 … 0.2475 dB; **corr = 1.000000** (40/40).
- Khung im lặng đầu và khung đầu tiên có tín hiệu **giống hệt** (13/15 khung cho cả hai phía).

⇒ **Firmware tính mel đúng pipeline huấn luyện.** Tuyên bố "12/129 khung bị cắt" là **sai với mã
hiện tại** (đúng với mã cũ `AI_PAD 512`). Nhưng bản sửa **chưa được commit** — nếu clone repo và
build, lỗi cũ quay lại (`issues.csv` P1-07).

---

## 7. Hành vi ra quyết định của firmware (HOST_TESTED)

Bằng cách biên dịch **nguyên văn** `ai_config.h`, `ai_decision.h`, `ai_vad.h` trên host
(`audit/tests/host_logic_test.c`), 8/8 test cho thấy:

| # | Phát hiện | Ý nghĩa |
|---|---|---|
| T1 | Một cửa sổ có p[2] ≥ T_ALERT → cảnh báo ngay | **Debounce 2/3 vô hiệu** khi T_ALERT ≈ T_CONFIRM |
| T2 | Cooldown chặn lần cảnh báo thứ 2 trong 30 s | đúng thiết kế, nhưng dễ làm **đếm thiếu** sự kiện khi thử |
| T3 | `ai_vote3(3,3,3)==3` | "3 lần vote" trong CHECK chạy **cùng một buffer** ⇒ **1 phiếu**, không phải 3 |
| T4 | `AI_VAD_THRESH = 0.020 > AI_Q_MIN_RMS = 0.006` | ngưỡng ràng buộc thật là **VAD**, không phải cổng chất lượng |
| T5 | softmax [0.90, 0.05, 0.05] + pw = 0.30 → vector [0.63, 0.04, 0.30] → NORMAL | firmware **trộn Platt vào softmax** rồi argmax ⇒ "normal recall" thật là **0.7368** |
| T6 | Khi q ≠ OK, `last_prob` giữ 1/3 | các dòng replay có **PW = 0.3333** là **giá trị khởi tạo**, không phải đầu ra mô hình |

Mô phỏng đầy đủ chuỗi firmware trên test ICBHI (`bin/firmware_equiv_metrics.py`):

| | firmware | softmax thuần |
|---|---|---|
| normal giữ đúng normal | **0.7368** | 0.8212 |
| wheeze được WHEEZE | 0.5969 | 0.5253 |
| wheeze được WHEEZE hoặc SUSPECTED | **0.7086** | 0.6344 |
| normal bị SUSPECTED | 0.0985 | 0.0614 |

⇒ Việc trộn Platt **tăng recall wheeze** nhưng **giảm độ chọn lọc của normal**, và làm xuất hiện
10 % "có dấu hiệu" ở người bình thường. Đây là **đánh đổi đã chọn**, phải ghi rõ trong báo cáo.

---

## 8. Nguyên mẫu và kênh âm (kết quả quan trọng nhất của đợt kiểm toán)

### 8.1 Thí nghiệm đã có (2026-11-05, 2 đợt, 38 clip)

| | D20 (20 cm) | D5_vol15 (5 cm, 15 %) |
|---|---|---|
| Sự kiện WHEEZE | **0** | **0** |
| p_wheeze trung vị | 0.0513 | 0.0480 |
| p_wheeze lớn nhất (q=OK) | 0.2593 | 0.2654 |
| clip chạm đỉnh 32768 | 6 | — |

### 8.2 So sánh trực tiếp (mới, `bin/audit/offline_vs_board.py`)

| | Offline (cùng file) | Board |
|---|---|---|
| p trung vị | **0.689** | **0.051** |
| ≥ T_ALERT 0.34 | **31/38** | **0/38** |
| ≥ T_CONFIRM 0.465 | **28/38** | **0/38** |

### 8.3 Loại trừ nguyên nhân khác

| Giả thuyết | Bằng chứng loại trừ |
|---|---|
| Clip quá nhỏ | RMS 0.5 s to nhất 0.040–0.418; tất cả > VAD 0.02 |
| Clip mất dải wheeze | 63–99 % (trung vị 88 %) năng lượng trong 100–2000 Hz |
| Mô hình/kênh số sai | DSP parity ≤ 0.25 dB; model byte-identical |

⇒ **Kết luận có bằng chứng:** mất mát nằm ở **đường loa → không khí → micro** (hoặc đặc tính của
mic INMP441 / khoảng cách / méo do bão hoà). Đây là **phát hiện mới** và là **điểm yếu lớn nhất có
tính kỹ thuật** của nguyên mẫu hiện tại.

### 8.4 Điều KHÔNG được nói
- Không nói "nguyên mẫu không phát hiện được wheeze" (quá rộng) — phải nói "với cách phát qua loa
  và khoảng cách này, không có cảnh báo nào".
- Không dùng 0/38 để suy ra FPR hay recall trên bệnh nhân.

---

## 9. Những gì chưa làm được (và không được giả vờ đã làm)

| # | Việc | Trạng thái | Điều kiện gỡ |
|---|---|---|---|
| 1 | Build firmware | BLOCKED | PlatformIO + esp-idf + tflite-micro |
| 2 | Chạy trên board, có log `[AI]` | BLOCKED | board; không có log nào trong repo |
| 3 | Độ trễ, arena thực | BLOCKED | 20 dòng `Lat=`; dòng boot arena |
| 4 | Recall wheeze trên thiết bị | NOT MEASURED | mẫu wheeze thật (`protocols/THU_AM_WHEEZE_THUC.md`) |
| 5 | Kiểm tra nhiễu/giọng nói | NOT RUN | `protocols/TEST_GIONG_NOI_TV_NHIEU.md` |
| 6 | Nghe mù 60 file | BLOCKED | 0/60 câu trả lời |
| 7 | Tái tạo `features.npz`, retrain | BLOCKED | seed cố định, dữ liệu ngoài, TensorFlow |
| 8 | Đếm chính xác 23 709 tham số | UNVERIFIED | `model.count_params()` |

Danh sách đầy đủ kèm cách gỡ: `audit/blockers.md`.

---

## 10. Đề xuất (theo mức ưu tiên)

**Ngay (1 tuần)**
1. Commit bản sửa `ai_dsp.h` + `main.ino` + `ai_tflm.cpp` (đang nằm ở working tree) — nếu không,
   người chấm clone repo sẽ thấy bản sai DSP.
2. Chạy `protocols/TEST_BOARD_END_TO_END.md` B1–B3 → có log thật (mở khoá 3 mục BLOCKED).
3. Thử **phương án B**: bơm tín hiệu **bằng dây** vào mic (bỏ loa) → phân biệt lỗi kênh âm với lỗi
   firmware. Đây là thí nghiệm quyết định cho mục 8.
4. Sửa các con số trong tài liệu theo `report/THAY_DOI_SO_VOI_BAO_CAO_CU.md`.

**2 tuần**
5. Thu wheeze thật có xác nhận bác sĩ (≥10 bệnh nhân × 5), báo cáo trên **người**, không chỉ cửa sổ.
6. Hoàn thành nghe mù ≥30/60 (hoặc bỏ hẳn mọi hiệu chỉnh FPR dựa trên nghe).
7. Sửa `reproduce_all.sh` để thực sự so sánh với số đóng băng; thêm seed cố định cho
   `train_v9_clean.py`.

**4 tuần**
8. Thu thêm dữ liệu **pin/battery**, **cửa sổ tuổi khác**; kiểm tra dịch chuyển miền có kiểm soát.
9. Nếu kênh âm là giới hạn: thay thiết kế âm (khoang cộng hưởng, mic khác, cách ly) và **đo lại**
   theo cùng giao thức.
10. Viết lại báo cáo theo cấu trúc IMRaD, dùng duy nhất các số trong `metrics_registry.csv`.

---

## 11. Hạn chế của chính đợt kiểm toán

1. Không có board ⇒ mọi kết luận phần cứng là HOST_TESTED/INFERRED, trừ replay (đọc từ CSV cũ).
2. Không có TensorFlow/PlatformIO ⇒ không kiểm được đường train hay đường build.
3. Phép kiểm DSP độc lập vẫn dùng `dsp_utils.py` của dự án cho filter (đó là điều **người ta cần
   kiểm**), nhưng phần mel/spectrogram/dB dùng thư viện chuẩn librosa ⇒ xác suất cùng sai thấp.
4. Phiên bản thư viện khác môi trường huấn luyện (Python 3.14, librosa 1.0.0, numpy 2.5.4) — có sai
   khác số học nhỏ (đã đo: ≤ 0.25 dB DSP; các số AUROC/recall khớp tuyệt đối vì chạy trên `features.npz`).
5. Đọc tài liệu cũ có thể còn sót tuyên bố sai chưa được liệt kê (đã grep theo số và từ khoá chính).

---

## 12. Kết luận

1. **Phần mô hình, trên dữ liệu có sẵn, đã được kiểm chứng nghiêm túc và tái lập được:**
   AUROC test 0.7849; recall wheeze 0.5969; FPR 0.1646; DSP khớp pipeline huấn luyện ≤ 0.25 dB.
2. **Phần "hệ thống" (nguyên mẫu) chưa có bằng chứng hoạt động:** kênh âm không truyền được wheeze
   (31/38 → 0/38), không có log board, không có độ trễ, không có mẫu wheeze thật.
3. **Một số kết luận cũ phải rút:** "0.892 normal recall", "kiểm chứng nhãn bằng nghe mù",
   kết quả nghe "calib2", "65.6 % là lỗi của p104", "12 khung bị cắt", "3.133 dB trước sửa".
4. **Hướng đi khoa học đúng** là chuyển trọng tâm từ "thêm tính năng" sang:
   (a) sửa kênh âm và chứng minh bằng thí nghiệm dây, (b) thu wheeze thật, (c) tự động hoá tái lập.
   Ba việc này biến đề tài từ "mô hình có số đẹp" thành "nguyên mẫu có bằng chứng đầu-cuối".
