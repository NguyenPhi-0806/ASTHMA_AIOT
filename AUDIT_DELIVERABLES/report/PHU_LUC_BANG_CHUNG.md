# PHỤ LỤC BẰNG CHỨNG

Mỗi số trong `report/BAO_CAO_NCKH_CHINH.md` phải truy được về một dòng ở đây.
Mọi file bằng chứng nằm trong `AUDIT_DELIVERABLES/evidence/` (có sha256 trong
`audit/evidence_index.csv`).

## A. Môi trường và mã nguồn được kiểm

| Mục | Giá trị | Nguồn |
|---|---|---|
| Nhánh git | `feat/model-v8-wheeze` | `git branch --show-current` |
| HEAD | `9efdca76011fc65379c808fffdeb3cba6a9d3070` | `git rev-parse HEAD` |
| Số file sửa chưa commit | 22 modified (+ docx mtime-only) | `git status --porcelain` |
| Diff firmware đã lưu | `evidence/firmware_working_tree.diff` | `git diff -- Final_Project_NCKH Train_last` |
| Python | 3.14.4 `/home/nht/.venv-ai/bin/python` | `audit/environment.md` |
| Thư viện chính | numpy 2.5.4, scipy 1.18.1, scikit-learn 1.9.1, librosa 1.0.0, ai-edge-litert 2.3.0 | `pip freeze` |
| Không có | TensorFlow, PlatformIO | `import tensorflow` → ModuleNotFoundError; `which pio` → rỗng |
| gcc | 15.2.0 (Ubuntu) | `gcc --version` |

## B. Nhận diện mô hình

| Mục | Giá trị | File / lệnh |
|---|---|---|
| `trainV9/asthma_v9_f32.tflite` | 104 124 B, sha256 `b6da6ff70c4d5fccc0a483a1419f178b29755f57535eb32ac2b5c4e56b2f6d44`, md5 `f666f8603550773a2499d43c53004fde`, CRC32 `0xb45f9136` | `python bin/audit/model_header.py` → `evidence/model_identity.json` |
| Payload trong `Asthma_Model.h` | 104 124 B, `n_diff_bytes = 0` so với `.tflite` | như trên |
| File header | 659 850 B, sha256 `94eb7314…`, md5 `77014179…` | như trên |
| Params (đo gián tiếp) | ~23 408 hằng số học được; 31 665 hằng số toàn đồ thị | `interpreter.get_tensor_details()` — `audit/commands_run.md` §4 |
| Tensor bytes | 3 543 904 B / 58 tensor | như trên |

## C. Số liệu mô hình (chạy lại, so từng chữ số)

| Số | Giá trị | File bằng chứng |
|---|---|---|
| Val ICBHI n | 942 (297 wheeze) | `replay_v9_metrics.json`, `probs.npz` |
| Test ICBHI n | 2 628 (1 146 wheeze / 1 482 normal) | như trên |
| Board test n | 69 (35 normal / 34 cough / 0 wheeze) | như trên |
| AUROC val / test | 0.8784 / 0.7849 | `replay_v9_metrics.json` |
| Recall @0.34 | 0.6771 (776/1146) CI [0.4961, 0.8466] | `fpr_patient_ci.json` |
| Recall @0.465 | 0.5969 (684/1146) CI [0.4018, 0.7920] | như trên |
| Precision @0.34 / @0.465 | 0.6783 (776/1144) / 0.7371 (684/928) | `replay_v9_metrics.json` |
| FPR @0.34 | 0.2483 (368/1482) CI [0.1408, 0.3839]; naive [0.2263, 0.2703] | `fpr_patient_ci.json` |
| FPR @0.465 | 0.1646 (244/1482) CI [0.0764, 0.2904]; naive [0.1458, 0.1835] | như trên |
| FPR theo hồ sơ @0.465 | p104 59/90 · p185 40/111 · p151 39/150 · p157 26/186 · p136 19/21 | `fpr_by_recording.json` |
| Top-5 chiếm tỉ lệ FP | 0.75 | `fpr_by_recording.json` |
| Bỏ p104 → FPR / AUROC | 0.1329 / 0.7969 | `fpr_by_recording.json` |
| Firmware: normal giữ normal | 0.7368 (1092/1482) | `firmware_equiv_metrics.json` |
| Firmware: wheeze WHEEZE | 0.5969 | như trên |
| Firmware: wheeze WHEEZE|SUSPECTED | 0.7086 (812/1146) | như trên |
| Softmax thuần: normal / wheeze / suspected | 0.8212 / 0.5253 / 0.6344 | như trên |
| Pearson(sigmoid, softmax-wheeze) | 0.9993 (test) | `head_correlation.json` |
| Baseline B2 (LR trên softmax) test AUROC | 0.7844 | `baselines.json` |
| Baseline B3 (thống kê mel) test AUROC | 0.6160 | `baselines.json` |
| ECE val raw / Platt | 0.0643 / 0.0254 (bootstrap 0.0437 ± 0.008) | `evidence/calibration_v9.json` (`bin/audit/calibration.py`) |
| ECE test Platt (raw 0.1399) | 0.0840 | như trên |
| Ngưỡng theo quy tắc | precision≥0.50 → 0.1432; ≥0.70 → 0.4619 | `threshold_fit.json` |

## D. DSP / firmware

| Số | Giá trị | File bằng chứng |
|---|---|---|
| Parity 40 clip (bộ của dự án) | 40/40 PASS; mean 4.36e-4 dB; max 0.2475 dB | `dsp_parity_result.json`, `dsp_parity_run.log` |
| Kiểm tra độc lập (librosa) | mean 2.4e-05…5.12e-03 dB; max 3.0e-04…0.2475 dB; corr 1.000000 | `dsp_independent_check.json` |
| Khung im lặng hai phía | giống hệt (khung có tín hiệu đầu tiên: 13, 15) | như trên |
| Logic quyết định trên host | 8 PASS / 0 FAIL | `host_logic_before.log` |
| Kiểm soát âm | C1–C7 PASS | `test_controls.log` |
| Arena cấp phát | 1 433 600 B (`ai_tflm.cpp:16`) | đọc mã |
| Arena đã dùng | không có log | `blockers.md` B6 |

## E. Board / replay

| Số | Giá trị | File bằng chứng |
|---|---|---|
| Replay D20 | 38 clip, 0 sự kiện, p trung vị 0.0513, max 0.2593 | `replay_board_summary.json` |
| Replay D5_vol15 | 38 clip, 0 sự kiện, p trung vị 0.0482, max 0.2654 | như trên |
| Dòng q≠OK | 3/38 (D5) — p = 0.3333 là giá trị khởi tạo | như trên |
| Offline cùng clip | 31/38 ≥ 0.34; 28/38 ≥ 0.465; trung vị 0.689 | `offline_vs_board.json` |
| Năng lượng trong dải 100–2000 Hz | 63–99 %, trung vị 88.3 % | `inband_energy.json` |
| Mô phỏng cooldown | trước: 30/38 bị nén; sau khi sửa script: 0 | `cooldown_sim.json` |

## F. Dữ liệu

| Mục | Giá trị | File |
|---|---|---|
| Cửa sổ theo tập/nguồn | train icbhi 7 626 · train board 538 · val 942 · test icbhi 2 628 · test board 69 | `data_lineage.csv` |
| Giao nhãn giữa tập | 0 | `leakage_check` (log trong `commands_run.md`) |
| Cửa sổ trùng | 1 cặp, trong train | như trên |
| Hồ sơ ICBHI | 118 | `Processed_Dataset` |
| Trung bình tín hiệu icbhi vs board | 0.5567…0.5527 vs 0.2825/0.2911 | `domain_shift` (trong `data_lineage.csv`) |
| Tỉ lệ ô mel < 1e-6 | icbhi 3.8–4.5 %; board 58.7–60.9 % | `data_lineage.csv` |

## G. Tài liệu cũ được đối chiếu (không sửa, chỉ trích)

| Tài liệu | Kết luận |
|---|---|
| `REPORT_PACKAGE_ASTHMA_AI/02_SO_LIEU/BANG_SO_LIEU_CHUAN.md` | Số mô hình đúng; §4 "12 khung bị cắt" sai; §4 "3.133 dB" không tái lập |
| `report_build/KET_QUA_KIEM_CHUNG_v9.md` | Ngưỡng v8.1; ECE v8.3; các số board không có file gốc |
| `REPORT_PACKAGE_ASTHMA_AI/03_TAI_LIEU_KY_THUAT/KIEM_CHUNG_NHAN_P104.md` | 65.6 % mô tả sai; bảng chéo dựa trên mã chẩn đoán, không phải nhãn |
| `Docs_NCKH/KIEM_CHUNG_NHAN_P104.md` | Kết luận đúng (không kiểm được nhãn bằng tai) nhưng vẫn trích bảng chéo |
| `AI_REVIEW_PACKAGE_ASTHMA_AI/0*.md` | Lặp lại 0.892, ECE v8.3, ngưỡng cũ |

Chi tiết từng tuyên bố: `audit/reconcile_claims.md` (C-01…C-37).
