# BẮT ĐẦU Ở ĐÂY — ASTHMA AIoT INDEPENDENT AUDIT

## Mục tiêu
Giao một AI coding agent kiểm toán độc lập, sửa lỗi có kiểm chứng và chuẩn hóa hồ sơ nghiên cứu khoa học Asthma AIoT (ESP32-S3 + INMP441 + TinyML). **Không phải nhiệm vụ làm đẹp chỉ số**. Mục tiêu là nhận biết điều gì thật sự được chứng minh và tái lập được.

## Đầu vào
- Bộ ZIP gốc: `Report_Asthma_AI_FULL_2026-11-06.zip` với thư mục gốc `REPORT_PACKAGE_ASTHMA_AI/`.
- Các tài liệu giao việc 01–07 trong gói này.
- Nếu có repo/thư mục AI_Train hoặc firmware gốc trên máy làm việc, tìm và đối chiếu nhưng **không mặc định** chúng tồn tại.

## Trình tự thi hành
1. Đọc toàn bộ `01_MASTER_PROMPT.md` và các prompt chuyên đề.
2. Kiểm kê toàn bộ file và môi trường; chụp baseline, git status, SHA256 trước khi sửa.
3. Thực hiện `02_KIEM_TOAN_SO_LIEU.md` và `03_DU_LIEU_MO_HINH.md` trước khi chỉnh tài liệu.
4. Kiểm tra `04_DSP_FIRMWARE_BOARD.md`; chạy các kiểm thử có thể chạy trên máy, không tự nhận đã test board nếu không có board.
5. Tạo sửa đổi tối thiểu, có test, theo `05_SUA_LOI_VA_BAO_CAO.md`.
6. Tạo hồ sơ bằng chứng theo `06_DAU_RA_VA_NGHIEM_THU.md`.
7. Hoàn thành các bài phản biện trong `07_CAU_HOI_PHAN_BIEN.md`.

## Quy tắc
Không xóa/sửa dữ liệu gốc để khớp kết luận. Không tạo số liệu, log thiết bị, mẫu wheeze hay trích dẫn giả. Chỉ dùng một báo cáo chính cuối cùng; tài liệu cũ lưu như lịch sử. Mọi thay đổi số liệu phải kèm phép tính, mẫu số, tập dữ liệu, định nghĩa và đường dẫn bằng chứng.

## Cách sử dụng
Dán **toàn bộ file `01_MASTER_PROMPT.md`** cho agent đang truy cập mã nguồn, và đính kèm các file còn lại. Nếu agent không thể đọc file đính kèm, dán lần lượt từng prompt và yêu cầu xử lý theo đúng thứ tự.
