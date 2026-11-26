# Đồng bộ báo cáo — những gì phải sửa trong tài liệu nộp (06/11/2026)

Bản này thay thế file `DOCS_NCKH/DONG_BO_BAO_CAO_07_11.md` mà `BAO_CAO_TONG_HOP_7_BUOC.md`
đã tham chiếu nhưng chưa tạo.

Mục đích: sau khi sửa firmware (model v9, Platt v9, ngưỡng 0.3400/0.4650, DSP padding),
**các báo cáo Word hiện có mô tả những hệ thống khác nhau**. Nếu nộp nguyên chúng,
hội đồng sẽ thấy ba bộ số liệu mâu thuẫn với nhau và với chính board đang chạy.

---

## 1. Chân lý duy nhất (đã xác minh bằng máy)

Nguồn: `docs/release/model_manifest.json`, sinh tự động từ file thật.

| Thông số | Giá trị ĐÚNG |
|---|---|
| Model | v9, **104,124 B**, sha256 `b6da6ff7…`, crc32 `b45f9136` |
| Kiến trúc | DS-CNN 4 block (16/32/64/96) + GAP + Dense128, **23,709 tham số**, **float32** |
| Platt | a = 0.7010, b = 0.2379 |
| Ngưỡng | T_ALERT = 0.3400, T_CONFIRM = 0.4650 (fit 04/11/2026) |
| Tập test ICBHI | n = 2628 cửa sổ (1146 wheeze, 1482 normal), 22 patient có Normal |
| AUC test | **0.7849** |
| Kết quả @T_ALERT 0.3400 | recall **0.6771**, precision 0.6783, FPR 0.2483 |
| Kết quả @T_CONFIRM 0.4650 | recall **0.5969**, precision **0.7371**, FPR 0.1646 |
| Normal recall (argmax softmax) | 0.892 |
| Tập test board | n = 69 (0 wheeze) → recall **N/A**, FPR 0 |

Kiểm tra bằng boot log — nếu board in ra không khớp bảng trên thì firmware đang chạy model khác:
```
ASTHMA AIoT - Patient Node v3.1 (Platt 0.7010/0.2379, T_ALERT 0.3400 T_CONFIRM 0.4650)
[TFLM] OK: model 104124 bytes crc32=b45f9136 arena 1063016 bytes
```

---

## 2. Bảng sai -> đúng theo từng báo cáo

### 2.1 `Bao_cao_Asthma_AI_v2.0.docx` — **không nộp kèm**

| Vị trí | Đang ghi | Thực tế | Xử lý |
|---|---|---|---|
| "Số chính: Overall 91.0% và macro F1 0.83 … model đã freeze" | v2.0 | v9 có AUC 0.7849; **không có** accuracy 91% trên tập sạch | **Không nộp.** Đây là bản trước v5 — chính báo cáo v8.0 đã bác bỏ số này |
| T = 0.783 (VAL-only), t_alert=0.05, t_confirm=0.45 | v2.0 | T_ALERT 0.3400 / T_CONFIRM 0.4650 | Không nộp |
| Wheeze F1 = 58.12, n = 58 | v2.0 | test v9 n = 1146 wheeze | Không nộp |

### 2.2 `Bao_cao_Asthma_AI_v8.0.docx` — **ĐÃ SỬA** (xem `_fixed.docx`)

| Vị trí | Đang ghi | Thực tế | Xử lý |
|---|---|---|---|
| "Vì vậy các số 91.0% / macro F1 0.83 của v5 không dùng được" | ✅ đúng | — | **Giữ nguyên** — câu này đúng và nên giữ |
| Bảng lớp: precision **100.00%** cả 3 lớp | lỗi tính | Normal **98.48%**, Cough **100.00%** (đúng), Wheeze **48.47%** | ✅ **Đã sửa** trong `Bao_cao_Asthma_AI_v8.0_fixed.docx` |
| Wheeze precision theo file: 48.5% [24.0–77.5] | đúng, khác đại lượng | — | Ghi rõ "tính theo file, không theo cửa sổ" |
| Ngưỡng / Platt | v8.x | v9 | Ghi lại theo §1 |

**Lỗi đã truy đến gốc:** `Train_last/models/v8/report_v8_ci.json` lưu
`per_class_head_rule.*.precision = 1.0` và `per_class_softmax_only.*.precision = 1.0`.
Script sinh file đó không còn trong repo (chỉ còn `report_build/ci_v8.py` đọc lại),
nhưng **công thức trong mọi script còn lại đều đúng** (`tp / Σcột`). Giá trị 1.0
tương đương phép chia có **mẫu số trùng tử số**.

**Bằng chứng bất khả thi:** ma trận nhầm lẫn ngay trong cùng file cho Wheeze
TP = 111, được báo 229 lần → **118 dương tính giả**. Có FP thì precision không thể
là 1.0. Con số đúng (48.47%) chính là giá trị 48.5% đã ghi ở dòng dưới bảng.

**Phạm vi lỗi — đã quét toàn dự án** (`bin/consistency_scan.py`, 83 file JSON):
**chỉ file này bị**, không lan sang `v9_metrics.json`, `kfold_v82_summary.json`,
`new_room_1103_eval.json` hay bất kỳ file nào khác. **Recall và F1 không bị ảnh
hưởng** — tính lại từ ma trận khớp đúng từng chữ số.

Đã đánh dấu trong `docs/release/model_manifest.json` → `deprecated[3]`.

Chi tiết truy vết: `Docs_NCKH/TRUY_VET_PRECISION_100.md`.

### 2.3 `Bao_cao_huan_luyen_AI_Asthma_ESP32.docx` — ✅ **ĐÃ SỬA**

Bản sửa: **`Bao_cao_huan_luyen_AI_Asthma_ESP32_fixed.docx`** (bản gốc giữ tại `/tmp/Bao_cao_huan_luyen.bak.docx`).

| Vị trí | Đang ghi (cũ) | Đã sửa thành |
|---|---|---|
| Tiêu đề phụ | "Tối ưu **INT8** cho ESP32-S3" | "**Mô hình float32** cho ESP32-S3" |
| Bìa + §4 | "DS-CNN, **69.910 tham số**" (2 chỗ) | **23.709** |
| §1 tóm tắt | INT8 45.872 B, giảm **8 lần** | float32 **104.124 B**, giảm **3,5 lần** so với Keras 367.565 B |
| §7 tiêu đề | "Lượng tử hóa INT8 và đóng gói" (mục lục + thân) | "**Đóng gói mô hình float32**" |
| §7 thân | Mô tả full-integer INT8, scale 0.003922 / zp −128 | Mô tả float32 + CRC32 + ghi rõ INT8 **đã thử và LOẠI** (sụt 11–17%) |
| Bảng 5 | `Asthma_3Class_Int8.tflite` 45.872 B / `Asthma_Model.h` 291.090 B | `asthma_v9_f32.tflite` **104.124 B** / **104.124 B** (mảng byte) |
| §8.2 khuyến nghị (4) | "kiểm thử đối chiếu INT8" | "ghi nhận INT8 đã thử và loại" |
| §9 kết luận | "mô hình INT8 44.8 KB **đã sẵn sàng**" | "float32 **101,7 KB** đã **chạy được** trên ESP32-S3" |

**Đã giữ nguyên:** toàn bộ bảng 4 (chỉ số huấn luyện) và bảng 6 (nhật ký 55 epoch) —
đó là dữ liệu thật của lần chạy tháng 8, không phải bản đang triển khai, nên ghi đè
bằng số v9 sẽ là bịa. Điểm này cần nói rõ khi bảo vệ.

Còn lại **3 chỗ nhắc INT8** (đều đúng ngữ cảnh: giải thích lý do loại). Kiểm chứng:
`69.910` = 0 lần, `45.872` = 0 lần, XML hợp lệ, 27 phần.

### 2.4 `Bao_cao_chi_tiet_Asthma_AI_TinyML.docx` — ✅ **ĐÃ NỐI TIẾP**

Bản mới: **`Bao_cao_chi_tiet_Asthma_AI_TinyML_capnhat.docx`** (giữ nguyên toàn bộ nội dung gốc).

Ghi chú cũ ở đây ("không chứa kết quả số nên không có số sai") là **SAI** — báo cáo có
rất nhiều số: 89.08% (Run5), 5 lần chạy, bảng classification report, PR-AUC. Vấn đề thật
không phải số sai mà là **số của một dòng phát triển khác**.

Đã thêm **mục 7 "Trạng thái hiện tại (06/11/2026)"** gồm 4 tiểu mục:

- **7.1** Bản đang triển khai: v9 104.124 B = chính `Train_last/models/Asthma_3Class_Float32.tflite`
  (đã xác minh SHA-256 trùng byte), CRC32 b45f9136, Platt 0.7010/0.2379, T 0.3400/0.4650
- **7.2** Số liệu test thật: **Acc 0.9099 trên n=566** (Normal 286 / Cough 222 / Wheeze 58),
  Wheeze P 0.576 / R 0.586 / F1 0.581, PR-AUC W **0.415** (giảm từ 0.624)
- **7.3** Bảng đối chiếu 7 hàng: accuracy, wheeze R/P, PR-AUC, ngưỡng, kiểu dữ liệu, tệp model
- **7.4** Hạn chế còn nguyên + 2 phát hiện mới (KTC theo BN rộng 5,9×; lỗi DSP 12/129 khung)

**Phát hiện kèm:** `Test_Report.txt` ghi "Test(1698.0 mẫu)" nhưng ma trận là 566 và
0.9099 = 515/566 khớp chính xác → **1698 là lỗi đánh máy của file báo cáo**, đã ghi rõ.
`wheeze_threshold.json` vẫn chứa t_alert 0.05 / t_confirm 0.45 (**số cũ**) và ghi chú
sai "Precision >= 80% trên VAL" — đã cảnh báo trong 7.2.

---

## 3. Điều phải BỔ SUNG vào tất cả báo cáo

### 3.1 Lỗi DSP đã tìm và sửa (đây là đóng góp kỹ thuật, nên ghi)

Firmware cũ đệm `AI_PAD = 512` mẫu zero mỗi đầu tín hiệu rồi lấy khung tại `f × hop`
(hop = 625, N_FFT = 1024). Đường train dùng `librosa` với `center=True`, tức khung thứ f
bắt đầu tại `f × hop − 512`. Hệ quả:

- **12/129 khung đầu** có năng lượng bằng 0 → **9.3% tensor** vào model là im lặng giả;
- toàn bộ 129 khung lệch pha 512 mẫu so với lúc train.

Sửa: `AI_PAD = 0`, đệm `N_FFT/2` mỗi đầu, đọc khung tại `f × hop`.

Kết quả kiểm chứng (golden test theo từng tầng, `tools/dsp_parity/`):

| Tầng | Trước sửa | Sau sửa |
|---|---|---|
| mel_dB mean \|Δ\| | 3.133 dB | **1.4×10⁻⁴ dB** |
| mel_dB max \|Δ\| | 21.57 dB | **3.2×10⁻³ dB** |
| Tương quan | 0.95978 | **1.00000** |
| Kết quả | | **PASS 40/40** |

Bộ lọc Butterworth C++ kiểm riêng: sai khác so với `scipy.butter` = 1.9×10⁻⁷ → đúng.
Kết luận đo được: **6/7 tầng DSP đúng ngay từ đầu**; nguồn lệch duy nhất là padding STFT.

### 3.2 Khoảng tin cậy phải theo patient, không theo cửa sổ

Các cửa sổ của cùng một bệnh nhân **không độc lập**. Tính CI như thể mỗi cửa sổ là một
mẫu độc lập làm CI hẹp giả tạo. Đo bằng cluster bootstrap (20,000 lần, seed cố định):

| Ngưỡng | Chỉ số | CI theo cửa sổ | **CI theo patient** | Rộng hơn |
|---|---|---|---|---|
| 0.3400 | FPR | [0.2263, 0.2703] | **[0.1378, 0.3880]** | **5.7×** |
| 0.3400 | recall | — | [0.4801, 0.8533] | — |
| 0.4650 | FPR | [0.1458, 0.1835] | **[0.0724, 0.2959]** | **5.9×** |
| 0.4650 | recall | — | [0.3918, 0.7984] | — |

⇒ Phải viết dạng **"FPR 16.5% (KTC 95% theo patient: 7.2–29.6%)"**, không viết "16.5%".

FP còn tập trung vào vài bệnh nhân: @0.4650, 5 patient chiếm **75%** tổng FP
(p104: 59, p185: 40, p151: 39, p157: 26, p136: 19). Loại từng patient một (leave-one-out)
chỉ làm FPR giảm về 0.216–0.245 → **không phải do một ca cá biệt**, mà do một nhóm.

### 3.3 Những câu KHÔNG được viết

| Không viết | Vì sao |
|---|---|
| "Accuracy 91%" | Đó là v2/v5, trước khi phát hiện rò rỉ dữ liệu |
| "Wheeze precision 100%" | Không thể cùng tồn tại với FPR > 0 |
| "0/325 báo nhầm chứng minh model nhận tốt wheeze" | Tập board **không có wheeze nào** → không đo được độ nhạy |
| "Replay cho recall 0%" | Replay không kiểm soát được đường truyền âm thanh (xem §3.4) |
| "Model không phát hiện được wheeze trong không khí" | Thí nghiệm chưa đủ điều kiện để kết luận |

| Nên viết |
|---|
| "Trên test ICBHI (n=2628, 22 patient), ở ngưỡng confirm 0.4650 model đạt recall 59.7% (KTC theo patient 39.2–79.8%), precision 73.7%, FPR 16.5% (KTC 7.2–29.6%)." |
| "Trên 325 bản ghi tự thu (148 normal, 177 cough, **không có wheeze**), model không báo nhầm wheeze ở ngưỡng confirm. Tập này không đo được độ nhạy wheeze." |
| "DSP trên chip khớp với pipeline train ở mức float32 (Δmax 3.2×10⁻³ dB trên 40/40 clip)." |

### 3.4 Về thí nghiệm replay

Wheeze ICBHI ghi bằng ống nghe áp thành ngực; năng lượng nằm ở 100–500 Hz
(clip `03_pat107`: 99.1%; `13_pat133`: 58.6%). Khi phát lại bằng loa laptop ở 5 cm,
mức tới mic gần bằng nền phòng (RMS 0.0137 so với nền 0.004–0.021), trong khi một beep
1 kHz cho 0.1647 → **đường truyền không mang được dải wheeze tới mic**. Đây là **hạn chế
của thiết bị đo**, phải nêu như hạn chế, không phải kết quả về model.

---

## 4. Việc phải làm theo thứ tự

| # | Việc | Vì sao trước |
|---|---|---|
| 1 | ~~Rà lại script sinh bảng precision 100% trong v8.0~~ | ✅ **ĐÃ XONG** 06/11 — xem `TRUY_VET_PRECISION_100.md`; đã sửa trong `_fixed.docx`, đã quét 83 file JSON |
| 2 | ~~Áp §1 vào tất cả báo cáo~~ ✅ **ĐÃ XONG** — xem `Docs_NCKH/BANG_SO_LIEU_CHUAN.md` và mục bổ sung trong `_v9_update.docx` | Một chân lý duy nhất cho mọi tài liệu |
| 3 | ~~Đổi mọi CI sang CI theo patient~~ ✅ **ĐÃ CÓ SỐ** (`bin/fpr_patient_ci.json`, mục V9.3 + bảng chuẩn §3) — cần nhắc trong báo cáo khi trình bày | Con số cũ hẹp hơn thực tế 5.7× |
| 4 | ~~Thêm lỗi DSP như đóng góp kỹ thuật~~ ✅ **ĐÃ XONG** (mục V9.4 của `_v9_update.docx`; bảng chuẩn §4) | Đây là phần làm đúng, nên trình bày |
| 5 | ~~Thêm câu không được viết~~ ✅ **ĐÃ XONG** (mục V9.6 + bảng chuẩn §5) | Tránh bị hỏi khó ở bảo vệ |
| 6 | ~~Loại `v2.0.docx` khỏi hồ sơ nộp~~ ✅ **ĐÃ XONG 06/11** — 4 bản cũ đã chuyển vào `Docs_NCKH/luu_tru/`, gốc chỉ còn 3 bản nộp. Xem `HO_SO_NOP.md` | Mâu thuẫn trực tiếp với v9 |
| 7 | ~~Nghe audit nhãn mù~~ ✅ **ĐÃ KẾT LUẬN 06/11** — xem `KIEM_CHUNG_NHAN_P104.md`. Kết quả: **không thể kiểm nhãn bằng tai** vì bản ghi Litt3200 của p104 mất thông tin wheeze (1–2 kHz: 0,84% so với 12,3% ở wheeze thật, thấp hơn 14,5 lần; gần trùng Normal cùng thiết bị 0,33%). KHÔNG dùng để hiệu chỉnh FPR. Người nghe đã được hiệu chuẩn 3/3 wheeze ở 326–621 Hz → hạn chế ở dữ liệu, không ở người nghe. |
