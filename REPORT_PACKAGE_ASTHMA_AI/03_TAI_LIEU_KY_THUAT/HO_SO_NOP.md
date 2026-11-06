# HỒ SƠ NỘP — chọn đúng file, tránh nộp nhầm

Cập nhật: 2026-11-06.

## NỘP BA FILE NÀY

| # | File | Kích thước | Nội dung |
|---|---|---|---|
| 1 | **`Bao_cao_Asthma_AI_v9_update.docx`** | 23 KB | Báo cáo chính — đã sửa precision + có mục V9.1–V9.6 (bản triển khai v9, KTC theo BN, lỗi DSP, giới hạn replay, câu không được viết) |
| 2 | **`Bao_cao_huan_luyen_AI_Asthma_ESP32_fixed.docx`** | 514 KB | Báo cáo huấn luyện — 21 chỗ đã sửa: 69.910→23.709 tham số, INT8→float32, bảng sản phẩm đúng |
| 3 | **`Bao_cao_chi_tiet_Asthma_AI_TinyML_capnhat.docx`** | 396 KB | Báo cáo chi tiết — có mục 7 "Trạng thái hiện tại" nối tiếp |

## KHÔNG NỘP — đã chuyển vào `Docs_NCKH/luu_tru/`

| File | Vì sao không nộp |
|---|---|
| `Bao_cao_Asthma_AI_v2.0.docx` | Ghi "chính xác 91%, precision 100%" — mâu thuẫn trực tiếp với v9 |
| `Bao_cao_Asthma_AI_v8.0.docx` | Đã được `_fixed.docx` thay thế (sửa lỗi precision 100%) |
| `Bao_cao_chi_tiet_Asthma_AI_TinyML.docx` | Đã được `_capnhat.docx` thay thế |
| `Bao_cao_huan_luyen_AI_Asthma_ESP32.docx` | Đã được `_fixed.docx` thay thế |

Bốn file này vẫn còn trong `luu_tru/` — không xóa, để đối chiếu lịch sử nếu hội đồng hỏi
"trước đây các em báo cáo gì".

## Vì sao phải đổi

Bản v2.0 ghi precision **100%** cho cả ba lớp. Con số đó **không thể tồn tại** khi Wheeze
được báo 229 lần mà chỉ có 111 ca đúng — tức có 118 báo nhầm thì precision không thể 100%.
Precision thật của Wheeze trong ma trận đó là **48,47%**.

Nộp bản v2.0 mà hội đồng đọc kỹ ma trận nhầm lẫn trong chính báo cáo → thấy ngay mâu thuẫn.

## Tài liệu đọc trước khi bảo vệ (không nộp)

| File | Dùng khi nào |
|---|---|
| `Docs_NCKH/BANG_SO_LIEU_CHUAN.md` | Tra mọi con số đúng — chỉ dùng file này |
| `Docs_NCKH/TRA_LOI_HOI_DONG.md` | 24 câu hỏi hội đồng hay hỏi + câu trả lời đã kiểm |
| `Docs_NCKH/KIEM_CHUNG_NHAN_P104.md` | Khi bị hỏi "sao 27% báo nhầm?" |
| `Docs_NCKH/HAN_CHE_VA_HUONG_PHAT_TRIEN.md` | Khi bị hỏi "hạn chế gì?" |
| `Docs_NCKH/REPLAY_BOARD_KET_QUA.md` | Khi bị hỏi "đã thử trên board chưa?" |
| `Docs_NCKH/DANH_SACH_DON_DEP.md` | Danh sách file rác đã dọn (chỉ để biết) |

## Ba câu không được nói khi bảo vệ

1. ❌ "Model đạt độ chính xác 91%" — 91% là phân loại 3 lớp trên 566 mẫu; recall wheeze
   trên ICBHI ở ngưỡng triển khai chỉ **59,7%**.
2. ❌ "Kiểm tra 325 mẫu không báo nhầm nên model nhận tốt wheeze" — 325 mẫu đó **không có
   ca wheeze nào**, không chứng minh được độ nhạy.
3. ❌ "Đã kiểm chứng nhãn bằng tai, nhiều ca Normal thực ra có wheeze" — kết quả đó **không
   dùng được** vì bản ghi Litt3200 mất phần lớn thông tin wheeze (xem
   `KIEM_CHUNG_NHAN_P104.md`).

## Ba câu nên nói

1. ✅ "91% là phân loại 3 lớp; 59,7% là phát hiện wheeze trên ICBHI ở FPR 16,5% — em báo
   cáo cả hai."
2. ✅ "Đóng góp kỹ thuật rõ nhất là tìm và sửa lỗi DSP: firmware cũ tạo 12/129 khung im
   lặng giả (9,3% tensor). Sau khi sửa, sai khác so với Python giảm từ 3,13 dB xuống
   0,00014 dB trên 40/40 clip."
3. ✅ "Hạn chế lớn nhất: chưa có wheeze thật thu bằng INMP441. Kết quả hiện tại kiểm trên
   ICBHI — là hướng tiếp theo em đang làm."
