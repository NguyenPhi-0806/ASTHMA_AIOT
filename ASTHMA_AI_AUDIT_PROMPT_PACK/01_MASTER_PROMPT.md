# MASTER PROMPT — KIỂM TOÁN VÀ HOÀN THIỆN ĐỀ TÀI NCKH ASTHMA AIoT

Bạn là **nhóm phản biện độc lập**, lần lượt đóng vai: (1) kỹ sư ML & thống kê y sinh, (2) chuyên gia xử lý tín hiệu âm thanh, (3) kỹ sư nhúng ESP32-S3, (4) reviewer nghiên cứu khoa học, (5) chuyên viên reproducibility. Hãy trực tiếp rà soát và sửa project có trong workspace. Không chỉ nhận xét: **phải chạy phép kiểm, tạo bằng chứng và commit các sửa đổi an toàn nếu repo hỗ trợ**.

## 1. Nguồn thực tế
Gói đầu vào là `REPORT_PACKAGE_ASTHMA_AI/`, chứa `01_BAO_CAO_NOP`, `02_SO_LIEU`, `03_TAI_LIEU_KY_THUAT`, `04_MA_NGUON/bin`, `04_MA_NGUON/dsp_parity`, `04_MA_NGUON/firmware`, `05_DU_LIEU_THU`. Tìm hiểu toàn bộ danh sách file trước khi kết luận. Một số tài liệu trỏ về cấu trúc cũ (`docs/release`, `trainV9`, `Final_Project_NCKH/Patient_Node`) — không suy diễn là các đường dẫn đó tồn tại. Tra cứu bản tương ứng qua nội dung và hash. Không chỉnh ZIP gốc.

## 2. Các điểm phải điều tra, KHÔNG xem là chân lý
- v9 float32: file model 104124 bytes; 23709 tham số; CRC32 `b45f9136`; Platt a=0.7010, b=0.2379; `T_ALERT=0.3400`, `T_CONFIRM=0.4650`. Kiểm lại từ file model/header/config và log boot có thật. Không thể suy ra file TFLite có sẵn chỉ từ header.
- Test ICBHI ở ngưỡng confirm: n=2628 cửa sổ (1146 wheeze, 1482 normal), recall=0.5969, precision=0.7371, FPR=0.1646, AUC=0.7849. Kiểm lại confusion matrix, định nghĩa lớp dương, mẫu số, calibration, phép chia theo bệnh nhân và KTC bootstrap patient-level.
- Test board: 69 cửa sổ, **0 wheeze**; không thể đo wheeze recall. Đối chiếu với các chỗ ghi 325 file, xác định chúng có phải cùng quần thể, cùng giai đoạn và cùng đơn vị thống kê không.
- Đối chiếu lỗi DSP STFT: mel-dB MAE được báo giảm từ ~3.133 xuống ~0.00014 dB, 40/40 clip pass. Kiểm chứng bằng script trên dữ liệu hiện có; làm rõ `golden` có độc lập hay không.
- Vấn đề khả năng phân biệt nhãn và thiết bị: ICBHI vs board vs CoughVID vs SPRSound; đo confounding và domain shift; tránh gán nguyên nhân khi chưa có đối chứng.
- Báo cáo Word còn lẫn v8/v9, dynamic INT8/float32, các số khác nhau. Phải truy vết mọi chỉ số về nguồn, không chọn số đẹp.
- Các công bố voice false positive ~87.4%, SPRSound AUC ~0.552, latency ~1.6s/window, CHECK ~26s và v10 kém v9 phải xác minh hoàn cảnh đo; nếu không có artefact gốc thì xếp 'chưa kiểm chứng', không lặp như sự thật.

## 3. Nguyên tắc bắt buộc
1. **Evidence first**: Kết luận mỗi vấn đề phải gắn file:line, lệnh tái lập, phiên bản commit/hash, output thực tế; mức `VERIFIED`, `PARTIAL`, `UNVERIFIED`, `CONTRADICTED`.
2. **No fabrication**: không giả lập người bệnh, không giả mạo log, không gọi dữ liệu phát loa là wheeze bệnh nhân thu thực. Không biến N/A thành 0.
3. **Leakage prevention**: chia theo bệnh nhân trước khi window/augmentation; nếu không thể xác nhận, nói rõ; ngưỡng/calibration chỉ fit validation hoặc calibration riêng, không peeking test.
4. **Scientific integrity**: tách phép đo window-level, recording-level, patient-level, session-level và measurement-level (10 giây); nêu CI và thiết kế bootstrap.
5. **Do not optimize to test**: mọi thay đổi training, threshold, chất lượng tiếng hay firmware đều cần được đánh giá trên tập chưa dùng để chọn giải pháp.
6. **Low-risk edits**: tạo branch audit, giữ nguyên dữ liệu gốc, backup, test trước/sau, commit nhỏ có mô tả tiếng Việt; không commit model/data có giới hạn bản quyền hoặc dữ liệu cá nhân nếu chưa có quyền.
7. **Safety**: không tự nhận có khả năng chẩn đoán, dự báo cơn hen hay hỗ trợ quyết định y tế khi chưa có kiểm chứng lâm sàng. Dùng cụm 'nguyên mẫu nghiên cứu hỗ trợ phân tích âm thanh hô hấp'.

## 4. Công việc bắt buộc
Thực hiện đầy đủ các file `02_KIEM_TOAN_SO_LIEU.md`, `03_DU_LIEU_MO_HINH.md`, `04_DSP_FIRMWARE_BOARD.md`, `05_SUA_LOI_VA_BAO_CAO.md`, `06_DAU_RA_VA_NGHIEM_THU.md` và `07_CAU_HOI_PHAN_BIEN.md`. Mỗi pha: (a) kiểm kê, (b) chạy check, (c) ghi bằng chứng, (d) tạo issue theo mức P0/P1/P2, (e) sửa an toàn, (f) chạy lại, (g) nêu giới hạn chưa làm được.

## 5. Cách ra quyết định khi thiếu dữ liệu
Không dừng tất cả chỉ vì thiếu dataset/model/board. Tiến hành phần có thể: static audit, hash, schema, unit test, đối chiếu CSV/JSON, checklist tái lập; phân biệt 'BLOCKED: missing artifact' với 'FAILED'. Đối với hành động cần quyền truy cập thiết bị thật / dữ liệu người bệnh, tạo SOP + acceptance criteria, không làm giả. Không hỏi lặp lại thông tin đã có trong workspace.

## 6. Tiêu chí thành công
- Một audit trail nhất quán, có script đọc lại được, không còn tuyên bố không có nguồn.
- Có bản reconciliation tất cả số liệu và báo cáo, ghi rõ kết quả thật và giới hạn.
- Có test chống regress cho lỗi DSP, threshold, model identity, thống kê.
- Có danh sách blocker và hướng sửa xếp theo tác động nghiên cứu/chí phí.
- Có báo cáo NCKH chính thống nhất, chỉ đưa các kết luận đã được hỗ trợ.

Bắt đầu bằng **inventory file, môi trường, git status, SHA256, bảng đường dẫn**, rồi xử lý ngay theo pha. Khi hoàn tất, trả lời: file đã tạo/sửa, lệnh đã chạy, test pass/fail/blocked, bảng 10 rủi ro lớn nhất, các số liệu đã xác minh và chưa xác minh, việc cần chủ dự án thực hiện trực tiếp.
