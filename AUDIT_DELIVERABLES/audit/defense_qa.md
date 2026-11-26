# Hỏi đáp thuyết minh / phản biện (22 câu)

Mỗi câu: **(1) câu trả lời 30 giây**, **(2) bằng chứng kỹ thuật**, **(3) rủi ro**, **(4) điểm A/B/C/D**.

Thang điểm:
- **A** = có bằng chứng tái lập được ngay trong repo (script + JSON + test).
- **B** = có bằng chứng nhưng còn điều kiện (phải chạy lại được máy khác, hoặc chỉ đúng trong giả thiết).
- **C** = chỉ có suy luận/đo gián tiếp, chưa đo trực tiếp.
- **D** = chưa có bằng chứng; phải nói "chưa đo" trước hội đồng.

---

## 1. Độ chính xác thực của hệ thống là bao nhiêu?

**30 giây:** Trên tập test ICBHI (2 628 cửa sổ, 1 482 bình thường / 1 146 wheeze), AUROC 0.7849.
Với ngưỡng firmware 0.465: phát hiện 59.7 % wheeze (KTC theo hồ sơ 40–79 %), báo nhầm
16.5 % cửa sổ bình thường (KTC 7.6–29.0 %). Độ chính xác của **nguyên mẫu trên bệnh nhân thật**
thì **chưa đo được** vì không có dữ liệu thu bằng thiết bị.

**Bằng chứng:** `metrics_registry.csv` M01–M08; `bin/replay_v9_metrics.py`; `bin/fpr_patient_ci.py`;
`audit/reconcile_claims.md`. **Rủi ro:** KTC rộng, dữ liệu ICBHI có 118 hồ sơ. **Điểm: A** (trên ICBHI),
**D** (trên thiết bị).

## 2. Vì sao ngưỡng 0.34 không phải là 0.50 như mô tả?

**30 giây:** Có hai ngưỡng: `T_ALERT = 0.3400` và `T_CONFIRM = 0.4650`. Comment nói chọn theo
"precision ≥ 0.50 trên val", nhưng áp đúng quy tắc đó trên val cho **0.1432**. Nghĩa là con số
0.34 không sinh ra từ quy tắc đã ghi; đó là khuyết điểm về tính tái lập.

**Bằng chứng:** `bin/fit_thresholds.py` → `evidence/threshold_fit.json`; M30 = CONTRADICTED.
**Rủi ro:** hội đồng sẽ hỏi nguồn gốc con số. **Cách trả lời đúng:** "đây là điểm vận hành đã chọn
trên val giữa recall và FPR; tôi đã viết script để chọn lại minh bạch, nếu áp quy tắc thuần
precision ≥ 0.50 thì FPR test tăng lên 0.43". **Điểm: B** (có công cụ, thiếu quy trình gốc).

## 3. Debounce 3 cửa sổ có thực sự làm giảm báo nhầm không?

**30 giây:** Không, với giá trị hiện tại `T_ALERT = T_CONFIRM ≈` nhau: **một cửa sổ có p ≥ 0.34 là
báo ngay** (test T1). Debounce 2/3 chỉ giữ lại khi cửa sổ đầu dưới ngưỡng. Ngoài ra 3 lần
"vote" trong CHECK chạy trên **cùng một buffer** nên không phải 3 phiếu độc lập.

**Bằng chứng:** `audit/tests/host_logic_test.c` (T1, T3), biên dịch nguyên văn `ai_decision.h`.
**Rủi ro:** FPR thực trên thiết bị có thể cao hơn FPR theo cửa sổ. **Điểm: A**.

## 4. Hai đầu ra (sigmoid wheeze và softmax 3 lớp) có phải là hai bằng chứng độc lập?

**30 giây:** Không. Tương quan Pearson trên 2 628 cửa sổ test = **0.9993**; lệch argmax chỉ 0.61 %.
 Đồng thời chạy một bộ logistic trên softmax cho AUROC test 0.7844 ≈ 0.7849 của hệ ⇒
sức phân biệt nằm ở đầu softmax; đầu sigmoid + Platt chủ yếu để hiệu chuẩn.

**Bằng chứng:** `evidence/head_correlation.json`, `evidence/baselines.json` (B2), `audit/baselines.md`.
**Rủi ro:** không nên trình bày như "hai mô hình độc lập". **Điểm: A**.

## 5. Hệ thống có bị rò rỉ dữ liệu (train/test trùng bệnh nhân) không?

**30 giây:** Không ở mức bệnh nhân: giao của 3 tập = ∅ (train 76 / val 18 / test 24 nhãn). Chỉ có 1
cửa sổ trùng (trong nội bộ train) và board test không trùng file train. Tuy nhiên nhãn "bệnh nhân"
thực chất là **hồ sơ ghi âm** (118 hồ sơ) nên số bệnh nhân độc lập ≤ 118.

**Bằng chứng:** `bin/audit/leakage_check.py`, `audit/leakage_report.md`, `audit/data_lineage.csv`.
**Rủi ro:** lịch sử v8.x đã chọn ngưỡng trên test ⇒ test không còn "mù" cho ngưỡng hiện tại.
**Điểm: A** (cho split), **B** (cho tính một lần của test).

## 6. Độ trễ là bao nhiêu?

**30 giây:** **Chưa đo trên thiết bị**. Cột `lat_ms` trong cả hai file replay trống 38/38. Con số duy nhất
có được là 0.374 ms/cửa sổ khi chạy mô hình trên **máy tính** (ai-edge-litert) — không dùng
để nói về ESP32-S3.

**Bằng chứng:** `audit/latency_memory.md`, `audit/blockers.md` B6, `protocols/TEST_BOARD_END_TO_END.md` B2.
**Rủi ro:** câu hỏi đơn giản nhất cũng có thể làm mất điểm nếu nói số. **Điểm: D**.

## 7. Bộ nhớ (arena) có đủ cho ESP32-S3 không?

**30 giây:** Mã cấp phát `AI_ARENA_BYTES = 1 433 600 B` từ PSRAM. Mức dùng thật (arena_used) **chưa
có trong log nào**; con số 1 063 016 B xuất hiện trong nhiều tài liệu nhưng định dạng dòng log
đó chỉ tồn tại ở bản chưa commit.

**Bằng chứng:** `ai_tflm.cpp:16`, `git show HEAD:main.ino | grep TFLM`, `audit/firmware_review.md`.
**Rủi ro:** nếu board này chỉ có 2 MB PSRAM thì phải kiểm tra lượng khả dụng. **Điểm: C**.

## 8. Vì sao replay qua loa không phát hiện được wheeze nào?

**30 giây:** Cùng 38 clip: mô hình offline phát hiện **31/38** (trung vị p = 0.689), board **0/38**
(trung vị p = 0.051). Chênh 0.638. Clip không yếu: RMS 0.5 s to nhất 0.040–0.418, 63–99 %
năng lượng trong dải 100–2000 Hz. Nguyên nhân ở kênh loa/mic (và nhiều clip bị ghi ở đỉnh
32768 = bão hòa).

**Bằng chứng:** `evidence/offline_vs_board.json`, `evidence/inband_energy.json`,
`evidence/replay_board_summary.json`, `protocols/TEST_REPLAY_QUA_LOA.md`. **Điểm: A** (kênh âm là
nguyên nhân), **D** (chưa chứng minh được là phần nào: loa, khoảng cách, hay mic).

## 9. Vì sao không dùng wheeze to hơn để test?

**30 giây:** D20 (20 cm, âm lượng đầy) và D5 (5 cm, 15 %) cho kết quả giống nhau (0/38, p ~0.05)
với 6 clip đạt đỉnh 32768. Tăng âm lượng là méo tín hiệu chứ không tăng thông tin. Cần chuyển sang
**phương án B: bơm tín hiệu bằng dây vào INMP441** để tách kênh âm.

**Bằng chứng:** 2 CSV replay + `protocols/TEST_REPLAY_QUA_LOA.md` mục 5. **Điểm: A** (cho lập luận),
**D** (chưa có dữ liệu đường dây).

## 10. Nhãn ICBHI có đúng không?

**30 giây:** Chưa kiểm chứng. Lần nghe duy nhất (p104) dùng **mã chẩn đoán** (`n/w/c/u`) thay vì chứng
thực nhãn, nên bảng "14/30" không đo được cái cần đo. Tập `audit_blind` 60/60 trống. Công cụ đã
sửa để **từ chối** chạy khi chưa đủ dữ liệu.

**Bằng chứng:** `bin/audit_crosscheck.py` (refused), `audit_sets/p104/answers.csv`,
`Docs_NCKH/KIEM_CHUNG_NHAN_P104.md`, `audit/reconcile_claims.md` C-25–C-29. **Điểm: D**.

## 11. Có bao nhiêu bệnh nhân tham gia?

**30 giây:** ICBHI: 118 hồ sơ ghi âm (p101–p226, không có số 4 chữ số), chia 76/18/24 cho train/val/test.
Board: 325 file từ công ty/thiết bị (không phải bệnh nhân). Chưa có người tình nguyện nào được thu
bằng thiết bị.

**Bằng chứng:** `audit/data_lineage.csv`, `.colab_local/.../Processed_Dataset`, `audit/leakage_report.md`.
**Rủi ro:** một người có thể có nhiều hồ sơ ⇒ số người độc lập < 118. **Điểm: B**.

## 12. Mô hình có tổng quát hoá tốt không?

**30 giây:** Trong ICBHI vẫn có (val 0.8784 → test 0.7849, giảm 0.09) nhưng không ổn định: 5 hồ sơ
normal đóng góp 69 % tổng FP; bỏ p104 thì FPR giảm từ 0.165 xuống 0.133. Ngoài ICBHI thì chưa có
dữ liệu.

**Bằng chứng:** `evidence/fpr_by_recording.json` (leave-one-out). **Điểm: A**.

## 13. Model có được tạo lại được không?

**30 giây:** Chạy lại số liệu trên `features.npz` thì **được** (chính xác, có script + test). Nhưng
tạo lại `features.npz` từ dữ liệu gốc thì **không**: script dùng `os.urandom` để chọn đoạn
im lặng, đường dẫn tuyệt đối, và cần SPRSound/CoughVID ngoài repo; chưa có TensorFlow ở máy này.

**Bằng chứng:** `audit/model_identity.md` (bảng tái lập), `tools/train_v9_clean.py`,
`audit/blockers.md` B5. **Điểm: B**.

## 14. Tại sao model cũ hơn script huấn luyện?

**30 giây:** `mtime` của `features.npz` (19:09) và `.tflite` (20:00) **cũ hơn** `tools/train_v9_clean.py`
(23:57) của ngày hôm sau. Nghĩa là không chứng minh được model hiện tại sinh ra từ script
hiện tại. Không ảnh hưởng đến số liệu đo trên `features.npz` (chúng vẫn đúng với cặp
features/model này) nhưng ảnh hưởng tính tái lập.

**Bằng chứng:** `evidence/mtime_crosscheck.json`. **Điểm: B**.

## 15. Hệ có hở cơ ở chỗ "KIEM TREN TEST" không?

**30 giây:** Có trong **lịch sử**: các bản v8.x chọn ngưỡng trên test (ngưỡng cũ 0.1665/0.3132).
Bản v9 dùng 0.3400/0.4650 nhưng **không có script sinh** nên không chứng minh được là chỉ
dùng val. Bằng chứng hở cơ: khi áp quy tắc val, ngưỡng là 0.1432 chứ không phải 0.34.

**Bằng chứng:** `evidence/threshold_fit.json`, `audit/leakage_report.md`. **Điểm: C**.

## 16. Nếu nguồn thu âm khác (điện thoại) thì sao?

**30 giây:** Chưa đo. `phone_test_out/` có 18 file nhưng không có kết quả suy luận chính thức. Dữ liệu
board cho thấy phân bố đặc trưng rất khác ICBHI (giá trị trung bình 0.29 vs 0.55, 59 % ô mel
gần 0 vs 4 %), nên không được giả định chuyển miền miễn phí.

**Bằng chứng:** `audit/domain_shift_report.md`. **Điểm: D**.

## 17. Có bị báo nhầm khi có người nói chuyện không?

**30 giây:** **Chưa đo**. Đã có giao thức 120 lần CHECK (4 loại nhiễu × 3 người × 2 khoảng cách × 5).
Không được nói "không bị" khi chưa chạy.

**Bằng chứng:** `protocols/TEST_GIONG_NOI_TV_NHIEU.md`. **Điểm: D**.

## 18. Các con số trong báo cáo cũ có đúng không?

**30 giây:** Phần lớn đúng (AUROC, recall/precision/FPR, model hash, split sạch), nhưng có **8 con số
phải sửa** (0.892 → 0.7368; 65.6 % → 24.2 %; ECE 0.1486/0.0262 là v8.3; ngưỡng 0.1665/0.3132
là v8.1; "12 khung bị cắt" sai; 23 709 ≈ 23 408; KTC theo cụm phương pháp sai; "3.133 dB trước
sửa" không tái tạo được) và **13 cách mô tả phải bỏ** (không được trích).

**Bằng chứng:** `audit/reconcile_claims.md` (C-01…C-37), `report/THAY_DOI_SO_VOI_BAO_CAO_CU.md`.
**Điểm: A**.

## 19. Dữ liệu board (không có wheeze) dùng để làm gì?

**30 giây:** Chỉ để kiểm tra **báo nhầm**: 69 cửa sổ test board, 0 cửa sổ nào vượt T_ALERT; 30/34
cough và 22/35 normal được xếp đúng. Không được dùng để nói gì về độ nhạy wheeze.

**Bằng chứng:** M14, M15, M16 = NOT MEASURED. **Điểm: A**.

## 20. Nếu chạy trên máy khác có cho kết quả khác không?

**30 giây:** Các số đo trên `features.npz` phụ thuộc phiên bản ai-edge-litert/numpy; tại đây
(3.14.4 / 2.5.4 / litert 2.3.0) chạy lại khớp từng chữ số so với JSON gốc. DSP: phụ thuộc
librosa/scipy; đã kiểm tra độc lập, sai khác ≤ 0.25 dB.

**Bằng chứng:** `audit/environment.md`, `evidence/dsp_independent_check.json`. **Điểm: B**.

## 21. Có bị định kiến "test đỉnh" khi thu? Có chồng chéo khi thu?

**30 giây:** Chưa đo. Tài liệu không ghi cách đặt micro, khoảng cách, thời điểm thu và thông tin
chồng chéo giữa các file board. `data_wheeze_2026/` **chưa tồn tại**.

**Bằng chứng:** `protocols/THU_AM_WHEEZE_THUC.md`, `audit/missing_data_plan.md` mục 1. **Điểm: D**.

## 22. Hệ thống có làm hại bệnh nhân không?

**30 giây:** Rủi ro chính là **bỏ bê hoặc tự điều trị** dựa trên kết quả mô hình. Vì vậy cách dùng
an toàn phải nói: "nguyên mẫu nghiên cứu hỗ trợ phân tích âm thanh hô hấp; không phải công cụ
chẩn đoán; kết quả 'P' là có bằng chứng âm học của wheeze trong cửa sổ này', không phải
xác suất bệnh". Bằng chứng: p < 0.1 không có nghĩa "bình thường" (bin 0.00–0.07 có tỉ lệ
thực 18.1 %).

**Bằng chứng:** `audit/calibration_report.md` (bảng 15 bin), `audit/end_to_end_acceptance.md`.
**Rủi ro:** đây là câu hỏi đạo đức, không có điểm "A" nếu chưa có quyết định áp dụng lâm sàng.
**Điểm: B** (có cơ sở kỹ thuật để khuyến cáo đúng; chưa có thử nghiệm lâm sàng).

---

## Bảng tổng hợp

| Câu | Chủ đề | Điểm |
|---|---|---|
| 1 | Độ chính xác thực | A (ICBHI) / D (thiết bị) |
| 2 | Nguồn gốc ngưỡng | B |
| 3 | Debounce | A |
| 4 | Hai đầu độc lập | A |
| 5 | Rò rỉ | A / B |
| 6 | Độ trễ | D |
| 7 | Bộ nhớ | C |
| 8 | Replay âm | A / D |
| 9 | Tăng âm lượng | A |
| 10 | Nhãn ICBHI | D |
| 11 | Số bệnh nhân | B |
| 12 | Tổng quát hoá | A |
| 13 | Tái lập model | B |
| 14 | Mtime | B |
| 15 | Hở cơ | C |
| 16 | Nguồn thu âm khác | D |
| 17 | Giọng nói | D |
| 18 | Số liệu báo cáo cũ | A |
| 19 | Dữ liệu board | A |
| 20 | Tái lập trên máy khác | B |
| 21 | Định kiến thu | D |
| 22 | An toàn | B |

**Điểm trung bình:** A = 9, B = 6, C = 2, D = 5.
