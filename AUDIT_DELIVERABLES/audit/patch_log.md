# Patch log — thay đổi mã trong đợt kiểm toán

Ngày: 2026-11-06. Nguyên tắc: mỗi thay đổi phải có (a) lỗi chứng minh được, (b) test trước/sau,
(c) không thay đổi số liệu đã công bố trừ khi số liệu đó sai.

## FIX-1 · `bin/fpr_patient_ci.py` (P0) — sửa ước lượng KTC

**Lỗi**: hàm `cluster_boot(mask_pos, mask_neg, …)` tính `acc = (flagged_pos + flagged_neg)/(total)`,
tức **tỉ lệ được đánh dấu**, không phải `P(flag | negative)`. Toàn bộ KTC FPR/recall công bố
trước đây vì thế là KTC của một đại lượng khác.

**Ví dụ phân biệt** (trong `tests/test_metrics.py`): nhóm 5 dương tính/220 âm tính, 1 TP, 5 FP.
- Ước lượng đúng của FPR = 5/220 = **0.0227**
- Ước lượng của hàm cũ = (5+1)/(220+5) = **0.0271**

**Sửa**: thêm `ratio_cluster_boot(num, den, group, rng, n_boot=20000)` = `sum(num)/sum(den)` theo cụm
hồ sơ; chỉ resample cụm có `den>0`; thêm `recording_of()` để gom cụm theo hồ sơ (`p<NNN>`), xuất
thêm `fpr_ci95_by_recording`, `fpr_ci95_naive_windows`, `n_patients_neg/pos`, `n_recordings_neg`.

**Trước / sau** (test_icbhi, 20000 lần bootstrap, seed 20261106):

| Đại lượng | Trước | Sau |
|---|---|---|
| FPR @0.34 CI | [0.1378, 0.3880] (rộng 0.2502) | [0.1408, **0.3839**] (rộng 0.2432) |
| FPR @0.465 CI | [0.0724, 0.2959] | [0.0764, **0.2904**] |
| Recall @0.34 CI | [0.4801, 0.8533] | [0.4961, 0.8466] |
| Recall @0.465 CI | [0.3918, 0.7984] | [0.4018, 0.7920] |
| Điểm ước lượng | 0.2483 / 0.1646 / 0.6771 / 0.5969 | **không đổi** |

Bản cũ: `AUDIT_DELIVERABLES/evidence/before_fix/fpr_patient_ci.{py,json}`.

## FIX-2 · `bin/firmware_equiv_metrics.py` (MỚI) — đo hành vi firmware trên dữ liệu offline

**Vấn đề**: báo cáo dùng `argmax` của softmax thuần (normal 0.892), trong khi `ai_tflm_f32_real`
trộn `pw = Platt(sigmoid)` vào `prob[2]` rồi argmax trên vecto trộn.

**Kết quả** (`bin/firmware_equiv_metrics.json`): normal-giữ-normal **0.7368** (thuần 0.8212);
wheeze-confirmed 0.5969 (thuần 0.5253); wheeze-or-suspected 0.7086 (thuần 0.6344). Hai đầu xếp
hạng lệch nhau ở 264/2628 cặp.

## FIX-3 · `bin/replay_board.py` (P1) — cooldown giữa các clip

**Lỗi**: vòng lặp chỉ `time.sleep(0.5)` sau mỗi clip, trong khi firmware có cooldown 30 s (WHEEZE) /
15 s (SUSPECTED). Nếu có cảnh báo thật ở clip thứ k thì các clip sau bị chặn ⇒ đếm thiếu sự kiện.

**Sửa**: `COOLDOWN_SEC = {"WHEEZE": 30, "SUSPECTED_WHEEZE": 15}`; sau mỗi cảnh báo chờ
`COOLDOWN_SEC[ev] + 2` giây. Mô phỏng (`evidence/cooldown_sim.json`): 38 clip có 8 cảnh báo → trước
**30 clip bị chặn**, sau **0**. Các CSV đã công bố có 0 sự kiện nên không số liệu nào bị ảnh hưởng.
Bản cũ: `evidence/before_fix/replay_board.py`.

## FIX-4 · `bin/audit_crosscheck.py` (P0) — từ chối khi chưa nghe

**Lỗi**: với `audit_blind/answers.csv` trống 60/60, script vẫn in `n_listened=2`, `rate=1.0`,
Wilson [0.2065, 1.0] (JSON `bin/audit_crosscheck.json` gốc) ⇒ một "hiệu chỉnh FPR" hoàn toàn vô căn cứ.

**Sửa**: `MIN_N, MIN_FRAC = 30, 0.5`; nếu số câu trả lời `< max(30, 0.5×số file)` → ghi
`{"refused": true, ...}` và `exit 1`. Đồng thời sửa mẫu số FPR: bỏ mã `u` (không xác định) khỏi
mẫu số normal. **Sau sửa**: chạy trên `audit_blind` → `refused: true`.

## FIX-5 · `bin/fit_thresholds.py` (MỚI) — sinh ngưỡng từ val

Áp đúng quy tắc ghi trong `ai_config.h` trên tập val (942 cửa sổ): "precision ≥ 0.50" → **T = 0.1432**;
"precision ≥ 0.70" → **T = 0.4619**. Firmware dùng 0.3400 / 0.4650 ⇒ ngưỡng **không** sinh theo quy
tắc này (M30). Kết quả: `evidence/threshold_fit.json`.

## FIX-6 · `bin/audit/offline_vs_board.py` (MỚI) — định lượng kênh âm

Cùng 38 clip: offline ≥ 0.34 được 31/38, offline ≥ 0.465 được 28/38; trên board 0/38; trung vị
0.689 vs 0.0513 (chênh 0.638). Đây là bằng chứng chính cho P0-01.

## FIX-7 · Test (MỚI)

| Tệp | Nội dung | Kết quả |
|---|---|---|
| `audit/tests/host_logic_test.c` | biên dịch **nguyên văn** `ai_config.h`, `ai_decision.h`, `ai_vad.h`; 8 test (debounce, cooldown, vote, ngưỡng VAD, trộn Platt/softmax, BAD_AUDIO) | 8/8 PASS |
| `audit/tests/test_metrics.py` | ước lượng FPR là tỉ lệ num/den; resample cụm; quy tắc ngưỡng; trộn firmware vs softmax; số công bố; model identity | 6/6 PASS |
| `audit/tests/test_controls.py` | test **đối chứng âm** (negation control): chứng minh test bắt được lỗi cũ — CI cũ ≠ CI đúng; điểm ngưỡng 0.50 ≠ 0.34; trộn Platt ≠ argmax thuần; in PW=1/3 khi q≠OK | xem `evidence/test_controls.log` |
| `audit/tests/test_audit_scripts.py` | chạy lại script kiểm toán và so với JSON trong `evidence/` | 12/12 PASS |
| `audit/tests/dsp_independent_check.py` | DSP độc lập bằng `dsp_utils` + librosa | 40/40 clip |

## Không sửa (có lý do)

| Việc | Lý do không sửa |
|---|---|
| Thêm `#error` khi `AI_PLATT_A==0.6587` | Thay đổi đường build; cần board để xác nhận. Đề xuất trong `firmware_review.md` F-P1-A |
| Đổi debounce K=2→3 | Thay đổi hành vi phát hiện; cần đo FPR trên thiết bị trước |
| In `PW=NA` khi `q!=OK` | Cần build lại firmware; đã ghi đề xuất P1-04 |
| Commit bản sửa `ai_dsp.h` | Không tự commit thay người dùng; đã ghi P1-07 + diff đầy đủ |
| Sửa ngưỡng thành 0.1432 | Sẽ **tăng** FPR test từ 0.165 lên 0.428 — không phải quyết định kỹ thuật đơn giản; để tác giả quyết |
| Chỉnh bất kỳ con số trong báo cáo cũ | Không sửa tài liệu cũ; ghi rõ khác biệt trong `report/THAY_DOI_SO_VOI_BAO_CAO_CU.md` |

### FIX-8 — Script ECE mới + sửa lỗi bootstrap (`bin/audit/calibration.py`)

- **Trước:** ECE 0.0643 / 0.0254 / 0.0840 chỉ là số trong tài liệu, **không có script** sinh ra trong
  repo. Khi viết script mới, lần chạy đầu phát hiện lỗi thứ hai: bootstrap resample **p** và **y**
  bằng hai bộ chỉ số độc lập ⇒ ECE trung bình = 0.259 (vô nghĩa, còn tệ hơn điểm 0.0254).
- **Sau:** dùng **cùng một** `idx` cho cả p và y.
- **Kết quả:** val ECE raw 0.0643 → Platt **0.0254**; bootstrap 40 lần **0.0437 ± 0.008**;
  test Platt **0.0840** (raw 0.1399); Brier val 0.1312 → 0.1262, test 0.2036 → 0.1883.
  Bảng reliability 15 bin: test bin 0 (p trung bình 0.0374) có tỉ lệ wheeze thực **0.1808**;
  bin 1 (0.0971) → **0.2239**; bin 13 (0.9027) → 0.970; bin 14 (0.9695) → **1.000**.
- File: `AUDIT_DELIVERABLES/evidence/calibration_v9.json`; M19 trong registry cập nhật 0.0435 → 0.0437.

---

## CORRECTION-1 — Đính chính một kết luận SAI của chính đợt kiểm toán

Trong bản nháp đầu, mục `calib2` bị ghi là **"dữ liệu không tồn tại / không có `audit_sets/calib2`"**.
Khi chuẩn bị commit, kiểm lại thư mục thì **sai**:

- `audit_sets/calib2/` **có**: 6 file wav, mỗi file đúng 5.0 s, `_dapan.json` với **3 wheeze / 3 normal**,
  `README.md` (và bản sao trong `REPORT_PACKAGE_ASTHMA_AI/05_DU_LIEU_THU/audit_sets/calib2/`).
- Cái **thiếu** là **file câu trả lời của người nghe** cho bộ này ⇒ 4/6 dòng kết quả (01 báo nhầm,
  05 không quyết, 06 đúng, 02–04 đúng) **không kiểm chứng lại được**.
- Tần số trong tài liệu ("326/467/621 Hz") chỉ khớp một phần: qua `bin/audit/calib2_check.py`
  (Welch, `nperseg=16384`, dải 200–1000 Hz): 02 = **621.1 Hz** ✓; 03 = **480 Hz** (tài liệu 467 Hz,
  lệch 13 Hz — trong dung sai dung lượng phân giải); 04 = **218.8 Hz** trong khi tài liệu ghi **326 Hz**
  ⇒ **không tái lập**. Cách đo của tài liệu không được ghi lại nên kết luận dừng ở mức này.
- Chính tài liệu gốc đã ghi "n = 6, không suy rộng ra tỉ lệ chung" — điều đó **đúng** và cần giữ.

**Đã sửa ở:** `audit/reconcile_claims.md` (C-27 → PARTIAL), `audit/issues.csv` (P2-05 → PARTIAL_DOC,
P0-05 ghi thêm), `audit/blockers.md` (B4), `audit/missing_data_plan.md` (mục 5),
`report/BAO_CAO_NCKH_CHINH.md` (§0.1, §0.3, §12), `report/THAY_DOI_SO_VOI_BAO_CAO_CU.md` (mục 15),
`FINAL_SUMMARY.md` (§1, §3, R8). Bằng chứng mới: `evidence/calib2_check.json`.

**Bài học ghi lại:** mọi phát biểu "tài liệu X nói về dữ liệu không tồn tại" phải kèm **lệnh kiểm
sự tồn tại** (`ls`/`glob` + đọc đáp án), vì một kết luận sai kiểu này làm mất uy tín cả báo cáo.
