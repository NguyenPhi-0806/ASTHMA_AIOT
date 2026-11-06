# PHA 1 — FORENSIC AUDIT SỐ LIỆU VÀ THỐNG KÊ

## Nguồn khởi đầu
`02_SO_LIEU/BANG_SO_LIEU_CHUAN.md`, `replay_v9_metrics.json`, `fpr_patient_ci.json`, `consistency_scan.json`, `model_manifest.json`, `replay_results_D20.csv`, `replay_results_D5_vol15.csv`; script tương ứng trong `04_MA_NGUON/bin/`; mọi DOCX và các báo cáo trong `03_TAI_LIEU_KY_THUAT/`.

## Việc phải làm
1. Tạo `audit/metrics_registry.csv`: metric_id, version, cohort, source_file, unit, positive_class, threshold, numerator, denominator, point_estimate, CI_type, CI_bounds, model_sha, calculation_command, status, notes. Trích xuất **tất cả** con số từ .md, .json, .csv và .docx; kiểm tra trùng tên khác nghĩa, khác số cùng nghĩa.
2. Xác minh tập val/test: tổng n, nhãn, số bệnh nhân duy nhất, overlap train/val/test; phát hiện file phát sinh từ cùng recording ở nhiều tập. Không khẳng định split leakage-free nếu thiếu manifest.
3. Viết script chạy độc lập đối chiếu TP/FP/TN/FN cho T_ALERT và T_CONFIRM; tính precision, recall, specificity, FPR, F1, confusion matrices, ROC-AUC/PR-AUC (khi có score). AUC chưa hiệu chỉnh vs calibrated phải ghi rõ. Báo không tính được nếu chỉ có aggregate JSON.
4. Audit các mức ngưỡng: raw sigmoid, Platt calibrated score, softmax argmax; kiểm tra firmware có dùng đúng đường xác suất như offline không. Nếu Platt là biến đổi đơn điệu, kiểm tra logic ngưỡng và phép kiểm ROC/AUC.
5. Kiểm tra bootstrap patient-level: đơn vị lấy mẫu, seed, số lần lặp, bệnh nhân không có positive/negative, cách xử lý sample thiếu lớp, percentile/BCa, độ bất định; tính lại CI bằng code từ prediction-level có group id nếu có. Không 'tái tính' từ mỗi số tổng hợp.
6. Rà soát **điểm bất nhất cần ưu tiên**: 65.6% của p104 là FPR riêng 59/90, **không phải** tỷ trọng tổng số FP; 0/69 board ≠ 0/325 file; 27.6% vs 16.46% FPR có thể khác threshold/tập/định nghĩa; ECE 0.028 / 0.077 / 0.0262 phải được gắn đúng nguồn; thuật ngữ 'accuracy 89.08%', INT8, v8 vs v9 không được gán sang model v9.
7. Kiểm soát nguy cơ data snooping: T_ALERT 0.3400, T_CONFIRM 0.4650 được chọn lúc nào, bằng tập nào? Có chọn lại sau khi nhìn test? Nếu có, đánh dấu test exploratory và yêu cầu test khóa mới.
8. Soát precision 100% trong tài liệu: class, cohort, N, threshold, confidence interval, có zero predicted positive hay không; dùng 'undefined' khi phù hợp.
9. Tạo unit test với dữ liệu giả *chỉ cho kiểm thử công thức*, không dùng số liệu giả để công bố nghiên cứu. Kiểm thử empty class, division by zero, duplicate IDs, bootstrap one-patient, threshold boundary.
10. Tạo `audit/reconcile_claims.md`: mỗi câu có số trong báo cáo phải link tới metrics_registry cùng source+command. Gắn cờ unsupported; không âm thầm thay số.

## Tiêu chí nghiệm thu
- Mỗi con số quan trọng có định nghĩa rõ và provenance; số khác nhau phải giải thích bằng cohort/threshold/unit/version hoặc báo mâu thuẫn.
- Lệnh tái lập có thể chạy trong repo thực; nếu thiếu prediction-level data, nêu file cần bổ sung và trạng thái BLOCKED.
- Không bao giờ dùng `recall=0` khi denominator positives = 0; dùng N/A, lý do và mẫu số.
- Khai báo rõ KTC 95% bootstrap theo patient cho FPR/recall, không thay bằng KTC cửa sổ.

## Output
`audit/metrics_registry.csv`, `audit/reconcile_claims.md`, `audit/metrics_recompute.py`, `audit/tests/test_metrics.py`, `audit/metrics_audit_summary.md`, logs stdout/stderr.
