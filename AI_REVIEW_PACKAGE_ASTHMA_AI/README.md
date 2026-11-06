# HƯỚNG DẪN SỬ DỤNG GÓI THÔNG TIN ĐÁNH GIÁ (AI REVIEW PACKAGE)

> Gói tài liệu này được tạo ra để bạn có thể tải về, nén thành 1 file ZIP và gửi trực tiếp cho bất kỳ AI nào (Claude 3.5 Sonnet, ChatGPT GPT-4o, Google Gemini 1.5 Pro / Advanced, DeepSeek R1/V3...) đọc, phản biện, phân tích và đề xuất giải pháp cải tiến cho mô hình AI Hen suyễn (Asthma TinyML ESP32-S3).

---

## 1. CẤU TRÚC GÓI TÀI LIỆU (TRONG THƯ MỤC / ZIP)

```
AI_REVIEW_PACKAGE_ASTHMA_AI/
├── 00_PROMPT_CHO_AI_REVIEWER.md       <-- [QUAN TRỌNG NHẤT] Prompt chuẩn, định vị vai trò và đặt 6 câu hỏi kỹ thuật cốt lõi
├── 01_TONG_QUAN_DU_AN_VA_KIEN_TRUC.md  <-- Tổng quan phần cứng ESP32-S3, chuỗi DSP 16kHz, kiến trúc DS-CNN, máy trạng thái
├── 02_BAO_CAO_RA_SOAT_KET_QUA_v9.md    <-- Báo cáo đo kiểm thực tế v9: 325 file board, tín hiệu giả, SNR, âm lượng, firmware
├── 03_KET_QUA_KIEM_CHUNG_VA_V10.md     <-- Báo cáo kiểm chứng đa nguồn & 5 thử nghiệm thất bại của v10
├── 04_PHAN_TICH_MA_TRAN_DU_LIEU.md     <-- Bóc tách ma trận dữ liệu, phân tích sự bất đối xứng (Confounding) và lệch miền âm học
├── 05_GOI_Y_CAU_HOI_TRONG_TAM.md       <-- Chi tiết 5 bài toán hóc búa cần AI đề xuất giải pháp công nghệ
├── README.md                           <-- File hướng dẫn này
│
├── metrics/                            <-- Dữ liệu số đo thô dạng JSON
│   ├── dataset_split_summary.json      <-- Chi tiết số lượng cửa sổ, bệnh nhân theo từng tập & nguồn
│   ├── v9_metrics.json                 <-- Chỉ số AUC, Precision, Recall, Platt của model v9 đang deploy
│   ├── v10_metrics.json                <-- Số đo của thử nghiệm v10
│   ├── calibration_v83.json            <-- Tham số hiệu chuẩn v8.3
│   ├── new_room_1103_eval.json         <-- Kết quả kiểm nghiệm tại phòng mới ngày 03/11
│   ├── kfold_v81_summary.json          <-- Kết quả kiểm định 5-fold GroupKFold v8.1
│   └── kfold_v82_summary.json          <-- Kết quả kiểm định 4 lớp (other_abnormal) v8.2
│
└── source_code/                        <-- Toàn bộ mã nguồn cốt lõi (sạch, đầy đủ chú thích)
    ├── train_v9_clean.py               <-- Script huấn luyện mô hình v9 từ đầu (SpecAugment, Platt fit, multi-head)
    ├── model_architecture.py           <-- File định nghĩa kiến trúc DS-CNN và tính toán tham số
    ├── dsp_utils.py                    <-- Thư viện tiền xử lý âm thanh Python (lọc SOS, Mel Slaney)
    ├── firmware_ai_config.h            <-- Cấu hình ngưỡng, tham số Platt, tần số mẫu trên C++
    ├── firmware_ai_dsp.h               <-- C++ DSP trên vi điều khiển ESP32-S3
    ├── firmware_ai_infer.h             <-- C++ Wrapper gọi TFLM và cơ chế phiên suy luận
    ├── firmware_ai_decision.h          <-- Bộ đếm phiếu (voting) và chống rung
    ├── firmware_ai_vad.h               <-- Bộ phát hiện tiếng động RMS VAD
    ├── firmware_app_state.h            <-- Máy trạng thái CHECK (lấy trung vị 3 cửa sổ) và MONITOR
    └── firmware_main.ino               <-- Vòng lặp chính trên Arduino/ESP-IDF
```

---

## 2. CÁCH SỬ DỤNG VỚI CÁC AI KHÁC

### Cách 1: Đính kèm cả file ZIP (Khuyên dùng cho Claude 3.5 Sonnet hoặc ChatGPT Plus/Pro)
1. Tải file `AI_REVIEW_PACKAGE_ASTHMA_AI.zip` về máy tính của bạn.
2. Kéo thả file `.zip` này vào khung chat của Claude 3.5 Sonnet hoặc ChatGPT.
3. Sao chép đoạn văn bản dưới đây và dán vào lời nhắn gửi cho AI:

```text
Xin chào, tôi gửi cho bạn toàn bộ gói tài liệu và mã nguồn đề tài "Hệ thống Edge AIoT phát hiện tiếng thở bất thường (Wheeze / Cough) trên vi điều khiển ESP32-S3".

Xin hãy bắt đầu bằng việc đọc file "00_PROMPT_CHO_AI_REVIEWER.md" trong file ZIP để hiểu vai trò chuyên gia, ngữ cảnh dự án và các câu hỏi kỹ thuật trọng tâm tôi cần bạn giải quyết. Sau đó đọc các file báo cáo đo kiểm và mã nguồn liên quan để phân tích, phản biện khách quan và đề xuất giải pháp kỹ thuật cụ thể giúp tôi cải thiện mô hình. Cảm ơn bạn!
```

---

### Cách 2: Sử dụng nếu AI không hỗ trợ giải nén file ZIP
Nếu công cụ AI bạn dùng không giải nén được file ZIP:
1. Giải nén thư mục trên máy tính của bạn.
2. Mở file `00_PROMPT_CHO_AI_REVIEWER.md`, sao chép toàn bộ nội dung và dán vào khung chat làm Prompt chính.
3. Đính kèm các file `.md` quan trọng nhất (`01_TONG_QUAN_DU_AN_VA_KIEN_TRUC.md`, `02_BAO_CAO_RA_SOAT_KET_QUA_v9.md`, `04_PHAN_TICH_MA_TRAN_DU_LIEU.md`) và file code `train_v9_clean.py`.

---

## 3. TÓM TẮT ĐIỂM CỐT LÕI CỦA DỰ ÁN ĐỂ BẠN NẮM NHANH

- **Mô hình hiện tại:** v9 Float32 (104 KB), chạy on-device trên ESP32-S3 + micro INMP441 (16 kHz).
- **Điểm mạnh đã đạt được:**
  - 0/325 file báo nhầm trên thiết bị thật (148 normal + 177 cough).
  - Không ảo giác trên sóng sin, nhiễu trắng, tiếng gió. Bền với nhiễu đến SNR 0 dB.
  - Chế độ CHECK đã nâng cấp lên lấy trung vị 3 cửa sổ (10s thu âm), loại bỏ hoàn toàn các cửa sổ nhiễu đơn lẻ.
- **Điểm yếu & Thách thức lớn nhất cần AI tư vấn:**
  - Tiếng người nói kích hoạt nhầm 87.4%.
  - Bất đối xứng dữ liệu (Wheeze chỉ có ở ống nghe ICBHI, Board không có wheeze thật) $\rightarrow$ 27.6% Normal ICBHI bị báo nhầm Wheeze.
  - Sụp đổ trên thiết bị 8 kHz (SPRSound AUC 0.552).
  - Thời gian CHECK còn chậm (~26s), cần lượng tử hóa INT8 (QAT) để tăng tốc mà không mất độ chính xác.
