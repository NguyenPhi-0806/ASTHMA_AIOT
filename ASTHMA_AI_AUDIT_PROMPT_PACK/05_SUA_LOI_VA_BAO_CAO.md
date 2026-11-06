# PHA 4 — SỬA LỖI CÓ KIỂM SOÁT VÀ VIẾT LẠI HỒ SƠ NCKH

## Trình tự ưu tiên
**P0**: sai/không thể truy nguồn số liệu; nguy cơ rò test; mô tả v8/INT8 như v9/float32; claim lâm sàng vượt bằng chứng; không có wheeze thực qua INMP441; firmware và offline không cùng score/threshold. **P1**: cấu trúc gói thiếu model/train data, script dùng absolute path, RNG không tái lập, DSP regression test, domain shift/hard negatives/baseline. **P2**: cleanup tên file, formatting, hình minh họa, phụ lục.

## Sửa theo phương pháp
- Mỗi issue có ID, severity, evidence, reproduction steps, root cause vs hypothesis, patch, regression test, expected result, actual result, residual risk.
- Giữ nguyên bản số liệu gốc; nếu chỉ có aggregate, ghi 'not independently recomputable'. Không 'sửa' test bằng threshold tuning hoặc thay dữ liệu cho vừa.
- Sửa `reproduce_all.sh` để nhận project root qua đối số hoặc tự định vị theo script, kiểm dependencies, logs và exit status. Khi cần input chưa đóng gói, script báo tên file thiếu và cách cung cấp; không silent skip.
- Sinh manifest có file hash, run id, git commit, model id, cohort id và tools version. Chỉ công bố kết quả reproducible thật.
- Tạo CI smoke tests / pytest cho metrics+DSP và static assertions cho firmware khi phù hợp.

## Báo cáo cuối cùng (một nguồn sự thật)
Tạo `report/BAO_CAO_NCKH_CHINH.md` và nếu công cụ cho phép, xuất DOCX mới từ **cùng dữ liệu số liệu đã kiểm chứng**, không sửa ba DOCX cũ thành ba bản báo cáo cạnh tranh. Cấu trúc:
1. Tên và phạm vi chính xác: nghiên cứu nguyên mẫu TinyML nhận diện âm thanh hô hấp, không tuyên bố chẩn đoán/dự báo hen.
2. Câu hỏi/giả thuyết nghiên cứu và đóng góp kỹ thuật.
3. Thiết kế hệ thống và pipeline audio/model/IoT.
4. Dữ liệu, nhãn, thiết bị, đạo đức/bản quyền, split & kiểm soát leakage.
5. Phương pháp train, lựa chọn ngưỡng, hiệu chỉnh, đo lường, thống kê patient CI.
6. Kết quả **theo từng miền và từng đơn vị thống kê**; nêu N/A ở board wheeze.
7. DSP parity, model identity, firmware/latency với mức độ evidence.
8. Thảo luận confounding/domain shift, âm thanh giọng nói, điểm thất bại, limitations.
9. Hướng nghiên cứu có protocol cụ thể, không hứa hẹn độ nhạy y tế.
10. Phụ lục command, hash, datasets, bảng metrics, failures, changelog.

## Rà soát câu chữ bắt buộc
- Tránh 'độ chính xác phát hiện hen', 'dự báo cơn hen', 'chẩn đoán'; nếu chưa có validation dùng 'phân loại cửa sổ âm thanh có nhãn wheeze'.
- Mọi tỉ lệ có numerator/denominator, threshold, split, device và CI thích hợp.
- Soát chính xác FPR p104 59/90 ≈65.6% *của riêng p104*, không phải 65.6% toàn bộ FP.
- Thông tin board 0/69 không chứng minh recall wheeze, cũng không chứng minh an toàn lâm sàng.
- Phân biệt validation, test, external test, replay và dữ liệu thu trực tiếp.

## Output
`audit/issues.csv`, `audit/patch_log.md`, `report/BAO_CAO_NCKH_CHINH.md`, `report/PHU_LUC_BANG_CHUNG.md`, `report/THAY_DOI_SO_VOI_BAO_CAO_CU.md`, tài liệu chạy lại và tests. Mọi sửa đổi đều phải đi qua regression test.
