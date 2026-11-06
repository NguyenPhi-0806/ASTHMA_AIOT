# PHA 2 — KIỂM TOÁN DATASET, TRAINING, DOMAIN SHIFT, CALIBRATION

## Audit dataset
- Xây bảng data lineage cho ICBHI, INMP441/board, CoughVID, Coswara, SPRSound, synthetic/replay: nguồn, license, thiết bị thu, sampling rate, nhãn, số recording, số patient, train/val/test, sample overlap, annotations và độ tin cậy.
- Kiểm tra split patient-first, identity leakage từ patient ID, filenames, recording fragments, duplicate audio, augmentation siblings; kiểm tra target leakage từ metadata thiết bị và preprocessing.
- Soát pipeline STFT/Mel/log dB, 5-second windows, overlap, sample rate, normalization, filtering, silence trimming, seeds RNG. Xác định việc dùng `os.urandom` có làm dữ liệu sinh khác giữa hai run hay không; đề xuất manifest deterministic chứa sample ID, parent recording, start/end, hash.
- Lập bảng thiết bị × nhãn: tìm ô rỗng (INMP441 không có wheeze; ICBHI thiếu cough; dữ liệu cough smartphone). Kiểm tra classifier học device signature qua baseline device-only và cùng-device contrast khi có nhãn; **không gọi là đã chứng minh nguyên nhân** nếu chỉ có tương quan.
- Label audit cho ICBHI pat110/151 và p104: rà annotation gốc, audio, quy tắc window labeling; audit mù bằng người phù hợp khi có thể, ghi mức bất đồng, không tự đổi nhãn chỉ bằng nghe AI.

## Audit model
- Tìm đủ training script, dataset manifests, requirements, environment, weights, TFLite, model header; khớp SHA256/CRC32, tensor names/shapes, quantization, params, ops, calibration, train hyperparameters, version. Nếu thiếu checkpoint, ghi **cannot fully reproduce training/inference**.
- Xác minh task 3 lớp Normal/Cough/Wheeze và nhánh sigmoid wheeze; phân tích logits, softmax, calibrated probability được sử dụng trong firmware và scripts. Tránh so sánh khác đầu ra mà không ghi rõ.
- Audit Platt scaling: fit set nào, loss, prior shift, ECE/Brier/reliability plots, độ ổn định trên test. Phân tách đánh giá hiệu chuẩn khỏi đánh giá phân loại.
- Chạy baseline phù hợp ngân sách: MFCC+Logistic Regression / SVM, một CNN nhỏ; **cùng split** và cùng test khóa. Không quảng cáo baseline nếu chưa chạy đủ thí nghiệm.
- Nếu đủ dữ liệu: patient grouped CV, paired bootstrap, confusion by domain/patient/recording, noise/speech negative, ablation DSP và calibration. Ghi rõ dataset nào không hợp lệ để so sánh.
- Nếu chạy thử v10/QAT/INT8: lưu full config, version, model hash, split, threshold selection, latency, RAM, performance. Không ưu tiên tuning trước khi giải quyết confounding và thiếu wheeze thực.

## Thử nghiệm ưu tiên (không đánh đồng bằng chứng)
A. ICBHI held-out patient: ước lượng offline discrimination.
B. INMP441 negative real: false alarm/quality gate; không đo wheeze sensitivity.
C. Replay wheeze qua loa → INMP441: chỉ kiểm kênh phát-thu, không thay cho âm thanh phổi thực.
D. Wheeze bệnh nhân thu INMP441 có đồng thuận/giám sát: mới giúp đo transfer thực; phải tuân thủ đạo đức nghiên cứu, bảo mật và cấp phép.
E. Tiếng nói tiếng Việt/TV/quạt: hard negative; kiểm tra đánh giá per-session/per-10-second decision.

## Output
`audit/data_lineage.csv`, `audit/leakage_report.md`, `audit/model_identity.md`, `audit/domain_shift_report.md`, `audit/calibration_report.md`, `audit/baselines.md`, `audit/missing_data_plan.md`. Mỗi thử nghiệm ghi hypothesis, protocol, dataset, command, result, limitation.
