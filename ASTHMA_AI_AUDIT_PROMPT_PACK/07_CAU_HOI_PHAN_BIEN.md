# PHA 6 — RED TEAM / HỘI ĐỒNG PHẢN BIỆN

Hãy trả lời từng câu bằng chứng cụ thể; nếu chưa đủ bằng chứng nói 'chưa kiểm chứng' và thiết kế phép thử.

1. Khi INMP441 không có wheeze thật, dựa trên cơ sở gì tuyên bố thiết bị nhận diện được wheeze trên người bệnh?
2. Cùng một class được gắn với một thiết bị khác nhau, làm sao chứng minh model không học dấu vân tay nguồn ghi?
3. Tại sao recall wheeze test ~59.69%, có nghĩa bỏ sót bao nhiêu cửa sổ? Có dùng được để cảnh báo sớm không?
4. Tại sao FPR 16.46% và 27.6% có lúc cùng xuất hiện? Chúng có cùng tập/threshold không?
5. Tại sao `p104 65.6%` từng được diễn giải như tỷ trọng lỗi của toàn tập?
6. Val AUC 0.8784 vs test AUC 0.7849: có leakage, distribution shift hoặc overfitting? Đã thử phép kiểm nào?
7. Cách bootstrap theo bệnh nhân là gì, bao nhiêu bệnh nhân có lớp dương/âm, CI rộng có ý nghĩa gì?
8. Ngưỡng 0.34/0.465 chọn trước hay sau khi xem test? Có nguy cơ chọn threshold dựa vào test không?
9. Đo offline là calibrated sigmoid hay softmax? Firmware dùng xác suất nào?
10. 0/69 cảnh báo board nghĩa là FPR như thế nào? Nếu không có dương tính thì recall là bao nhiêu?
11. 0/325 clip khác gì 0/69 cửa sổ? Trùng sample không? Một clip có nhiều cửa sổ không?
12. Ai xác nhận nhãn wheeze? Các đoạn pat110/151 có annotation đáng tin không?
13. Vì sao các mô hình v10/INT8 kém? Có số liệu so sánh cùng split/hardware không?
14. Có baseline cổ điển để chứng minh DS-CNN cải thiện gì không?
15. Tại sao MAE DSP nhỏ chứng minh consistency chứ không chứng minh accuracy y khoa?
16. Board được đo inference latency, end-to-end latency, RAM/PSRAM và tiêu thụ điện thực tế chưa?
17. Tại sao không thể tái lập training chỉ từ ZIP? Cụ thể còn thiếu những artifact nào?
18. Lỗi tiếng nói/TV gây false alarm được đo trên giọng thật và phiên bản v9 chưa?
19. Replay phát loa có chứng minh wheeze phổi người thật qua INMP441 không?
20. Đâu là đóng góp mới so với một repo tham khảo? Chỉ ra code/algorithm/experiment tự thực hiện và sự khác biệt, không nhận phần bên ngoài là sáng tạo của mình.
21. Đề tài có kết luận nào ngụ ý chẩn đoán/dự báo hen mà nghiên cứu chưa kiểm chứng?
22. Các báo cáo DOCX có dùng chung model, ngưỡng, số liệu và phiên bản không?

## Xuất kết quả
`audit/defense_qa.md`: mỗi câu trả lời 3 phần: **trả lời 30 giây**, **bằng chứng kỹ thuật**, **rủi ro/cần bổ sung**. Chấm mức A (đủ bằng chứng), B (giới hạn chấp nhận), C (cần bổ sung), D (không được tuyên bố). Tuyệt đối không viết hộ lời trả lời không trung thực.
