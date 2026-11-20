# Defense Package — Bộ tài liệu bảo vệ NCKH Asthma AIoT (2026)

Bộ tài liệu tổng hợp toàn bộ minh chứng thực nghiệm, số liệu truy vết trực tiếp đến file artifact gốc và bộ câu hỏi phản biện cho buổi bảo vệ đề tài **Asthma AIoT — Hệ thống AIoT hỗ trợ theo dõi hen suyễn chạy TinyML trên ESP32-S3**.

## Cấu trúc thư mục

| File | Mục đích |
|---|---|
| `Evidence_Index.csv` | Bảng chỉ mục truy vết mọi con số trong báo cáo về đúng file JSON/MD/log gốc trong repo |
| `Committee_QnA.md` | 18 câu hỏi phản biện hội đồng hay gặp nhất, trả lời theo khung **Kết luận → Số liệu → Minh chứng → Giới hạn** |
| `Hardware_Log_v14.txt` | Trích lục log biên dịch, nạp mạch và chạy thật trên phần cứng ESP32-S3 (`v14_hflung`) |

## Quy tắc minh chứng khi trình bày trước hội đồng

1. **Mọi con số AI công bố phải lấy từ 5-fold tách bệnh nhân (`mean ± std`)**, không dùng kết quả split đơn (`v9 = 0.785` hay `v10 = 0.832`) làm chuẩn so sánh.
2. **Tách bạch đánh giá dataset vs kiểm thử phần cứng:**
   - Hiệu năng AI (`AUC = 0.7856 ± 0.0924`, `Normal recall = 90.1%`, `Precision @.3132 = 61.6%`) đo trên **118 bệnh nhân ICBHI (5-fold sạch + phân tầng, 0 rò rỉ)**.
   - Kiểm thử phần cứng thật trên ESP32-S3 (Flash `32.6%`, RAM `49.8%`, PSRAM arena `1,067,964 B`, DSP `~844 ms`, chống báo giả lúc yên tĩnh) có log đo trực tiếp.
3. **Định vị đúng phạm vi y khoa:** Nguyên mẫu hỗ trợ theo dõi/sàng lọc sơ bộ tại nhà, **không** thay thế chẩn đoán lâm sàng hay chỉ định bác sĩ.

## Kịch bản demo 5 phút trước hội đồng

1. **Trước giờ G 15 phút:** Dùng hotspot điện thoại cố định; chạy backend chế độ demo 1 phút/phiên:
   ```bash
   SESSION_WINDOW_SEC=60 python3 dashboard/service.py
   ```
   Mở sẵn Web App (đã đăng nhập + bật thông báo) và 2 clip khò khè đã kiểm tra trước trong `replay_clips/`.
2. **Bước 1 (30s):** Giới thiệu nhanh Patient Node ESP32-S3 (`v14_hflung` 175.5 KB, suy luận edge không cần Internet) → AES-128-GCM / ESP-NOW → Gateway (PM2.5/nhiệt/ẩm) → MQTT → Firebase/Web App.
3. **Bước 2 (2 phút):** Test sống 3 tình huống với nút **CHECK**: (a) yên tĩnh + đặt tay MAX30102 → `NORMAL`, (b) ho thật → `COUGH`, (c) phát clip từ `replay_clips/` → `WHEEZE` + bật Cảnh báo tức thời (Tầng 1).
4. **Bước 3 (1 phút):** Sau 60 giây demo, chỉ **Thẻ Báo cáo phiên** (đèn 🟢/🟡/🔴, `Wheeze Burden %`, SpO2, ngữ cảnh PM2.5/độ ẩm, biểu đồ xu hướng SVG) và bấm **"In / Xuất PDF báo cáo"** cho bác sĩ.
5. **Bước 4 (30s):** Chốt bằng bảng tiến hóa khoa học 5-fold từ `0.6932 → 0.7856` (+9.24 điểm AUC).
