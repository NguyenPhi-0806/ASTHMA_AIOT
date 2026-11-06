# THAY ĐỔI SỐ SO VỚI BÁO CÁO CŨ

Mục đích: chỉ rõ **từng con số/tuyên bố** trong tài liệu cũ cần sửa, bỏ hoặc giữ, kèm con số đúng
và bằng chứng. Tài liệu cũ **không bị sửa** trong đợt kiểm toán này (giữ làm dấu vết lịch sử);
thay vào đó bảng này là nguồn duy nhất để cập nhật.

Cột "Nguồn" trỏ tới file trong `AUDIT_DELIVERABLES/evidence/`.

## 1. Số liệu mô hình (nhóm quan trọng nhất)

| # | Tài liệu cũ (dòng) | Nội dung cũ | Thay bằng | Loại thay đổi | Nguồn |
|---|---|---|---|---|---|
| 1 | `report_build/KET_QUA_KIEM_CHUNG_v9.md`; `BANG_SO_LIEU_CHUAN.md` §1 | T_ALERT = 0.1665, T_CONFIRM = 0.3132 | **0.3400 / 0.4650** | Sai phiên bản (v8.1) | `replay_v9_metrics.json`; `Train_last/esp32_headers/ai_config.h` |
| 2 | `AI_REVIEW_PACKAGE.../01_TONG_QUAN...md:133`; `03_KET_QUA...md:15` | ECE 0.1486 → 0.0262 | v9: **0.0643 → 0.0254** (val); **0.0840** (test) | Sai phiên bản (v8.3) | `calibration_v9.json` |
| 3 | `KET_QUA_KIEM_CHUNG_v9.md`; `TRA_LOI_HOI_DONG.md` | "normal recall (argmax) 0.892" | **0.7368** theo đúng chuỗi firmware; 0.892 chỉ là softmax thuần | Sai ngữ nghĩa | `firmware_equiv_metrics.json` |
| 4 | `KIEM_CHUNG_NHAN_P104.md:5,76,125`; `TONG_QUAN_DU_AN.md:76,120`; `HAN_CHE...md:74`; `KE_HOACH...md:93` | "65,6 % lỗi báo nhầm" | 65.6 % là **FPR của riêng p104**; p104 chỉ chiếm **24.2 %** tổng FP (59/244) | Sai ngữ nghĩa | `fpr_by_recording.json` |
| 5 | `BANG_SO_LIEU_CHUAN.md` §3 | KTC FPR [0.1378, 0.3880] / [0.0724, 0.2959] | **[0.1408, 0.3839] / [0.0764, 0.2904]** (ước lượng tỉ số theo cụm) | Phương pháp sai (đã sửa mã) | `bin/fpr_patient_ci.json` |
| 6 | `BANG_SO_LIEU_CHUAN.md` §1 | 23 709 tham số | **~23 408** | Không tái lập được | `model_identity.json` |
| 7 | `BANG_SO_LIEU_CHUAN.md` §1 | arena 1 063 016 B | Đây là **đã dùng**, không phải cấp phát; cấp phát = **1 433 600 B**; chưa có log | Sai ngữ nghĩa | `ai_tflm.cpp:16`; `blockers.md` B6 |
| 8 | `BANG_SO_LIEU_CHUAN.md` §1 | dòng boot `[TFLM] OK: model 104124 bytes crc32=... arena ...` | HEAD **không in crc32**; dòng có crc32 chỉ tồn tại trong working tree | Chưa commit | `git show HEAD:.../main.ino` |
| 9 | `BANG_SO_LIEU_CHUAN.md` §4 | "trước sửa 3.133 dB → sau 1.4e-4 dB" | Chỉ báo **sau sửa**: mean 4.36e-4 dB, max 0.2475 dB, 40/40. Số "3.133" **không có artifact tái tạo** | UNVERIFIED | `dsp_parity_result.json`; `dsp_independent_check.json` |
| 10 | `BANG_SO_LIEU_CHUAN.md` §4 | "12/129 khung bị cắt" | **Không khung nào bị cắt** (kiểm bằng librosa: khung im lặng giống hệt) | CONTRADICTED | `dsp_independent_check.json` |

## 2. Tuyên bố trên thiết bị (board)

| # | Tài liệu cũ | Nội dung cũ | Thay bằng |
|---|---|---|---|
| 11 | `KET_QUA_KIEM_CHUNG_v9.md` | "0/37 cửa sổ (0 %) báo nhầm wheeze" | Không có file kết quả gốc. Kết quả replay thực có: **0 sự kiện / 38 clip × 2 đợt**, 69 cửa sổ test board đều dưới ngưỡng — **nhưng dữ liệu board không có wheeze** nên **không thể** suy ra recall hay "không báo nhầm" |
| 12 | như trên | "cough recall 88.2 %, normal recall 62.9 %" | Đúng với `test_board` (0.8824 / 0.6286) nhưng chỉ 69 cửa sổ, 65 file ⇒ phải ghi kèm n |
| 13 | như trên | "trung vị p_wheeze normal 5.9 %, cough 1.1 %" | **Không tái lập** từ CSV replay; bỏ hoặc đo lại |
| 14 | `TRA_LOI_HOI_DONG.md` | "đã kiểm chứng nhãn bằng nghe mù" | **Chưa**: `audit_blind/answers.csv` 60/60 trống; script giờ tự từ chối kết luận |
| 15 | `KIEM_CHUNG_NHAN_P104.md` §2 | "calib2: 3/3 wheeze, 1/3 normal"; "326/467/621 Hz" | Bộ dữ liệu **có thật** (6 wav 5.0 s + `_dapan.json` = 3 wheeze / 3 normal). **Thiếu file câu trả lời** ⇒ 4/6 dòng không kiểm lại được; tần số 04 ghi 326 Hz nhưng đo được **219 Hz** (02 = 621 Hz khớp, 03 = 480 ≈ 467). Giữ bảng nhưng ghi "n = 6, không suy rộng" và **không** dùng làm bằng chứng hiệu chuẩn |
| 16 | `KIEM_CHUNG_NHAN_P104.md` §3 | bảng chéo "Normal nghe ra wheeze 14/30" | Bảng trộn **mã chẩn đoán** (n/w/c/u) với **nhãn thật**; không dùng làm bằng chứng |
| 17 | `KET_QUA_KIEM_CHUNG_v9.md` | "325 file WAV (148 normal, 177 cough)" | **Sai về cough**: đếm thực trong `ASTHMA_AIOT/tools/wav_receiver/dataset` = **328 file = 148 normal + 180 cough**. Đếm trực tiếp: **328 file trên đĩa**, **325 file vào `features.npz`** (260 train / 65 test). 3 file không vào = `cough_001_partial`, `cough_012_partial`, `cough_013_partial` (bản ghi ngắn 0.5 / 1.37 / 2.42 s). Phải ghi rõ "328 file trên đĩa, 325 file dùng được" và đơn vị (file vs cửa sổ). Lưu ý: `patient` của board là `b<ten_file>` (tiền tố sao lưu) — 65 file test board **không phải bệnh nhân thật**, không dùng làm đơn vị độc lập |
| 18 | nhiều tài liệu | "mô hình phát hiện hen suyễn / dự báo cơn hen" | **Không** được dùng; chỉ "nguyên mẫu nghiên cứu hỗ trợ phân tích âm thanh hô hấp" |

## 3. Tuyên bố về tái lập

| # | Tài liệu cũ | Nội dung cũ | Thay bằng |
|---|---|---|---|
| 19 | `bin/reproduce_all.sh` | "tái lập toàn bộ" | Bước 3 grep từ khoá không bao giờ xuất hiện trong output ⇒ **không chứng minh gì**; phần assert so đúng số script vừa ghi ⇒ **tự xác nhận** |
| 20 | `BANG_SO_LIEU_CHUAN.md` §6 | `compare.py /tmp/out /tmp/out` | Lệnh vô nghĩa (so file với chính nó); đúng phải là `bash tools/dsp_parity/run_all.sh replay_clips` |
| 21 | ẩn trong `tools/train_v9_clean.py` | ngụ ý `features.npz` tái tạo được | **Không**: seed `os.urandom`, đường dẫn tuyệt đối `/home/nht`, dữ liệu SPRSound/CoughVID ngoài repo |

## 4. Ngôn ngữ phải sửa (khoa học & an toàn)

| # | Chỗ | Câu/ngữ cũ | Sửa thành |
|---|---|---|---|
| 22 | mọi báo cáo | "chẩn đoán", "dự báo cơn hen", "phát hiện hen" | "phân tích âm thanh hô hấp", "phát hiện **dấu hiệu** wheeze trong cửa sổ" |
| 23 | `calibration_report.md` | "p < 0.1 ⇒ bình thường" | "không có **bằng chứng âm học** của wheeze trong cửa sổ này" (bin thấp thực tế 18–22 % là wheeze) |
| 24 | các báo cáo | "FPR 16,5 %" (không kèm KTC) | "FPR 0.1646, KTC cụm 95 % [0.0764, 0.2904]" |
| 25 | `KET_QUA_KIEM_CHUNG_v9.md` | "argmax normal recall 89,2 %" nêu như hiệu năng hệ | Ghi rõ "softmax thuần; firmware thực tế 73,7 %" |

## 5. Tuyên bố giữ nguyên (đã kiểm và đúng)

| # | Nội dung | Bằng chứng |
|---|---|---|
| 26 | model 104 124 B, CRC32 b45f9136, header == tflite | `model_identity.json` |
| 27 | AUROC val 0.8784 / test 0.7849 | `replay_v9_metrics.json` (chạy lại khớp từng chữ số) |
| 28 | Recall @0.465 = 0.5969, precision 0.7371 | như trên |
| 29 | FPR @0.465 = 0.1646 | như trên |
| 30 | DSP parity 40/40 PASS (≤ 0.25 dB, corr 1.000000) | `dsp_parity_result.json`, `dsp_independent_check.json` |
| 31 | Chia tập không rò rỉ theo hồ sơ | `leakage_check` |
| 32 | 0 wheeze trong dữ liệu board | `data_lineage.csv` |
| 33 | Replay qua loa: 0/38 | `replay_board_summary.json` |

## 6. Bảng tổng hợp mức độ ảnh hưởng

| Mức | Số mục | Ghi chú |
|---|---|---|
| Sai phiên bản (dùng số v8.x dưới nhãn v9) | 2 (mục 1, 2) | sửa ngay trong bản nộp |
| Sai ngữ nghĩa (đo một thứ, gọi tên khác) | 4 (mục 3, 4, 7, 16) | ảnh hưởng cách hiểu, không đổi model |
| Phương pháp sai (KTC, tái lập) | 4 (mục 5, 8, 19, 20) | đã sửa mã |
| Không có bằng chứng (bỏ) | 6 (mục 9, 11, 13, 14, 15, 21) | phải rút khỏi báo cáo |
| Ngôn ngữ/an toàn | 4 (mục 22–25) | bắt buộc |
| Giữ nguyên | 8 (mục 26–33) | có thể trích dẫn |

**Việc phải làm trước khi nộp:** sửa mục 1–6, 9–16, 22–25 trong tài liệu nộp; mục 7–8 chỉ cần
commit bản sửa đang nằm ở working tree; mục 19–21 sửa script kèm ghi chú trong báo cáo.
