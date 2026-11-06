# Reconcile claims — đối chiếu từng tuyên bố trong báo cáo cũ với bằng chứng

Ngày: 2026-11-06. Mỗi tuyên bố được **tính lại độc lập**; trạng thái theo pack 01:
**VERIFIED / PARTIAL / UNVERIFIED / CONTRADICTED**, thêm **NOT MEASURED** khi không có dữ liệu
để kiểm tra. Cột "giá trị đúng" là con số nên dùng trong báo cáo.

## Nhóm A — Con số mô hình trên ICBHI (dùng được)

| ID | Tuyên bố cũ | Giá trị kiểm lại | Trạng thái | Ghi chú |
|---|---|---|---|---|
| C-01 | AUROC test 0.7849, val 0.8784 | 0.7849 / 0.8784 | **VERIFIED** | `bin/replay_v9_metrics.py` rerun khớp từng số với JSON gốc |
| C-02 | Recall wheeze @T_CONFIRM = 0.5969 | 684/1146 = 0.5969 | **VERIFIED** | trên `Platt(p)` — đúng đại lượng firmware dùng |
| C-03 | Precision @T_CONFIRM = 0.7371 | 684/928 = 0.7371 | **VERIFIED** | |
| C-04 | FPR @T_CONFIRM = 0.1646 | 244/1482 = 0.1646 | **VERIFIED** | |
| C-05 | Recall @T_ALERT = 0.6771, FPR = 0.2483 | 776/1146; 368/1482 | **VERIFIED** | |
| C-06 | "Normal recall (argmax) 0.892" | 0.892 **chỉ với softmax thuần**; firmware = **0.7368** | **PARTIAL** | Báo cáo trình bày như hành vi hệ thống — **sai đại lượng**. Dùng 0.7368 cho firmware (M10/M11) |
| C-07 | "KTC theo cụm rộng 5.7× so với naive" | Phương pháp CI cũ tính sai đại lượng (dùng độ chính xác thay vì FPR) | **CONTRADICTED** (phương pháp) | Đã sửa `fpr_patient_ci.py`; CI đúng: FPR@confirm [0.0764, 0.2904], recall [0.4018, 0.7920] |
| C-08 | "65,6 % lỗi báo nhầm là của p104" (nhiều tài liệu) | 65.6 % = FPR **của riêng p104** (59/90); phần của p104 trong tổng FP = **59/244 = 24.2 %** | **CONTRADICTED** | Nhầm FPR cục bộ với tỉ trọng. Sửa thành: "p104 có FPR 0.656 và chiếm 24.2 % tổng FP" |
| C-09 | "ECE 0.1486 → 0.0262" (báo cáo v9) | v9: val 0.0643 → 0.0254; test 0.0840. Con số cũ là của **v8.3** | **CONTRADICTED** (sai phiên bản) | `trainV8.3/calibration_v83.json` |
| C-10 | "Ngưỡng 0.1665 / 0.3132" (báo cáo v9, `report_build/KET_QUA_KIEM_CHUNG_v9.md`) | Firmware v9 dùng **0.3400 / 0.4650** | **CONTRADICTED** | Ngưỡng cũ của v8.1/v8.3 |

## Nhóm B — Tuyên bố trên board

| ID | Tuyên bố cũ | Kiểm lại | Trạng thái |
|---|---|---|---|
| C-11 | "0/37 cửa sổ (0 %) báo nhầm wheeze trên board" | Không có file kết quả board nào 37 cửa sổ; replay có 38 và 69 cửa sổ (0 wheeze) | **UNVERIFIED** (không tái lập) — thay bằng: board test 69 cửa sổ, 0/69 vượt T_ALERT, nhưng board **không có wheeze** |
| C-12 | "Recall cough trên board 88.2 %" | 30/34 = 0.8824 | **VERIFIED** (nhưng cùng thiết bị, không phải bệnh nhân) |
| C-13 | "Normal recall trên board 62.9 %" | 22/35 = 0.6286 | **VERIFIED** |
| C-14 | "325 file WAV board (148 normal, 177 cough)" | `features.npz` board: train 538 cửa sổ/260 file, test 69 cửa sổ/65 file → **325 file** khớp tổng, nhưng tỉ lệ 148/177 **không kiểm chứng được** từ nhãn có trong mẫu (chỉ có 244 normal / 294 cough **cửa sổ**) | **PARTIAL** |
| C-15 | "Trung vị p_wheeze normal 5.9 %, cough 1.1 %" | D20 trung vị 0.0513; D5 0.0482 (clip wheeze!) — không có bảng theo lớp | **UNVERIFIED** |
| C-16 | "Phát hiện wheeze trên board" | Không có mẫu wheeze nào trên board | **NOT MEASURED** (M16) |

## Nhóm C — DSP / firmware / tái lập

| ID | Tuyên bố cũ | Kiểm lại | Trạng thái |
|---|---|---|---|
| C-17 | "DSP sau sửa sai khác 1.4e-4 dB (mean) / 3.2e-3 dB (max)" | Mean 4.36e-4, max 0.2475 (worst clip), 40/40 PASS | **PARTIAL** (đúng bậc độ lớn, số không khớp) |
| C-18 | "Trước sửa: 3.133 dB, corr 0.95978" | Không artifact nào tái tạo; `golden_old` cũng cho 7.75e-5 | **UNVERIFIED** |
| C-19 | "12/129 khung bị cắt" | librosa và firmware đều có 13–15 khung im lặng đầu — **giống nhau**, không cắt | **CONTRADICTED** |
| C-20 | "48,6 % khung không khớp" | Không định nghĩa được đơn vị "khung không khớp"; `compare.py` chỉ báo dB | **UNVERIFIED** |
| C-21 | "23 709 tham số" | Đếm từ interpreter: ~23 408 hằng số học được | **PARTIAL** → viết "~23.4k" |
| C-22 | "Arena TFLM 1 063 016 B" (nhiều tài liệu, ghi "từ boot log") | `AI_ARENA_BYTES` (cấp phát) = 1 433 600. 1 063 016 = `arena_used_bytes()`. **Số in ra boot của HEAD cũ là `[TFLM] OK: model N bytes, arena N bytes` (không có crc32)** — không khớp định dạng log được trích; dòng trích trong tài liệu là của **working tree chưa commit**. Không file log thật nào trong repo chứa dòng đó | **UNVERIFIED** |
| C-23 | Model 104 124 B, CRC32 b45f9136, sha b6da6ff7… | Khớp | **VERIFIED** |
| C-24 | "40/40 PASS parity DSP" | 40/40 PASS (2 bộ kiểm tra: của dự án và độc lập librosa) | **VERIFIED** |

## Nhóm D — Kiểm chứng nhãn bằng người nghe

| ID | Tuyên bố cũ | Kiểm lại | Trạng thái |
|---|---|---|---|
| C-25 | "Trong 30 cửa sổ nhãn Normal, 14 người nghe ra wheeze (46.7 %)" | Tính lại đúng 14/30 từ `answers.csv` ↔ `order_p104.csv`, **nhưng mã trả lời là `n/w/c/u` = mã chẩn đoán, không phải chứng thực nhãn**; `answers.csv` có 12 ô "c", 1 ô "u", 3 "n" cho nhãn Normal | **CONTRADICTED** (sai đơn vị phân tích) |
| C-26 | "6/6 cửa sổ Wheeze được nghe là cough" | Đúng dữ liệu thô, cùng vấn đề như C-25 | **CONTRADICTED** |
| C-27 | "calib2: 3/3 wheeze, 1/3 normal"; tần số "326/467/621 Hz" | **Bộ dữ liệu TỒN TẠI**: `audit_sets/calib2/` có 6 wav 5.0 s + `_dapan.json` đúng 3 wheeze / 3 normal (`evidence/calib2_check.json`). **Nhưng không có file câu trả lời** của người nghe ⇒ 4/6 dòng kết quả không kiểm lại được. Tần số: 02 = **621 Hz** (khớp), 03 = **480 Hz** (~467), 04 = **219 Hz** trong khi tài liệu ghi **326 Hz** ⇒ không tái lập. n = 6, chính tài liệu đã ghi không suy rộng | **PARTIAL** (dữ liệu có, kết quả & 1 tần số không kiểm được) |
| C-28 | "Đã kiểm chứng nhãn bằng nghe mù 60 file" | `audit_blind/answers.csv` **60/60 trống**; `bin/audit_crosscheck.json` cũ ghi `n_listened=2` và `rate=1.0` (vô nghĩa) | **CONTRADICTED** |
| C-29 | "Hiệu chỉnh FPR sau khi nghe: FPR thấp hơn" | Không có dữ liệu nghe ⇒ không có cơ sở | **CONTRADICTED** |

## Nhóm E — Tuyên bố thí nghiệm replay qua loa

| ID | Tuyên bố cũ | Kiểm lại | Trạng thái |
|---|---|---|---|
| C-30 | "Replay 40 clip có wheeze qua loa để kiểm chứng recall" | Đã chạy: **0/38 cảnh báo** ở cả 2 đợt | **VERIFIED (âm tính)** — phải công bố là kết quả âm |
| C-31 | "p_wheeze = 0.3333 trên board" ở một số dòng | Đó là **giá trị khởi tạo 1/3**, dòng có `q=1` (quality gate chặn, DSP không chạy) | **CONTRADICTED** (không phải đầu ra mô hình) |
| C-32 | "Độ trễ đo được trên board" | Cột `lat_ms` **trống 38/38** trong cả 2 file | **UNVERIFIED** |

## Nhóm F — Code và tái lập

| ID | Tuyên bố cũ | Kiểm lại | Trạng thái |
|---|---|---|---|
| C-33 | "`bin/reproduce_all.sh` tái lập toàn bộ số" | Bước 3 grep trên JSON những từ (`cluster|naive|ratio`) **không bao giờ xuất hiện**; bước assert kiểm lại chính số script vừa ghi | **PARTIAL** (self-confirmation) |
| C-34 | "Ngưỡng 0.34/0.465 sinh theo quy tắc precision ≥ 0.50" | Quy tắc cho 0.1432 (M30); "precision ≥ 0.70" cho 0.4619 | **CONTRADICTED** |
| C-35 | "Threshold/Platt chỉ fit trên val" | Không có script sinh ⇒ không kiểm chứng được quy trình; lịch sử v8.x đã dùng test | **PARTIAL** |
| C-36 | "Split theo bệnh nhân" | Giao train/val/test = ∅, 118 nhãn ↔ 118 hồ sơ | **VERIFIED** |
| C-37 | "PAD đã sửa" | Sửa có trong working tree, **chưa commit** | **PARTIAL** |
| C-38 | "325 file WAV (148 normal, 177 cough)" | Trên đĩa: **328 file = 148 normal + 180 cough**; vào `features.npz`: **325 file** (3 file `*_partial` 0.5/1.37/2.42 s bị bỏ). Đơn vị "file" ≠ "cửa sổ" (69 cửa sổ test) | **CONTRADICTED** (số file) |
| C-39 | "Test board theo bệnh nhân" | `patient` board = `b<ten_file>` (chính là file), **không phải người** ⇒ không có đơn vị độc lập trên board | **PARTIAL** |
| C-40 | "ECE bootstrap val = 0.0435" | 0.0437 ± SD 0.008 sau khi sửa lỗi resample p và y bằng hai chỉ số khác nhau (`bin/audit/calibration.py`) | **VERIFIED** (đã sửa lỗi) |

## Tổng hợp
- **VERIFIED (dùng được)**: C-01…C-05, C-12, C-13, C-23, C-24, C-30, C-36.
- **Phải sửa số/thay bằng số khác**: C-06, C-07, C-08, C-09, C-10, C-17, C-21, C-22, C-38.
- **Phải bỏ/không được trích**: C-11, C-15, C-18, C-19, C-20, C-26, C-27, C-28, C-29, C-31, C-32,
  C-34, C-35.
- **Cần đo mới**: C-16 (recall wheeze trên board), C-32 (độ trễ), C-22 (arena thực).
