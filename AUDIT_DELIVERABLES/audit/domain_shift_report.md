# Khác biệt miền (domain shift) ICBHI ↔ thiết bị — v9

Ngày kiểm toán: 2026-11-06. Số liệu từ `bin/audit/data_lineage.py` và phân tích trên
`trainV9/features.npz`; xác suất từ `evidence/probs.npz`.

## 1. Thống kê đặc trưng đầu vào

| Tập | n | trung bình ảnh mel | điểm ảnh < 1e-6 | độ lệch chuẩn ảnh | SD trung bình mỗi cửa sổ |
|---|---|---|---|---|---|
| train ICBHI | 7 626 | 0.5567 | 3.8 % | 0.1902 | 0.1409 |
| val ICBHI | 942 | 0.5199 | 4.4 % | 0.2061 | 0.1476 |
| test ICBHI | 2 628 | 0.5527 | 4.5 % | 0.1976 | — |
| train board | 538 | 0.2825 | 60.9 % | 0.3606 | 0.3032 |
| test board | 69 | 0.2911 | 58.7 % | 0.3584 | — |

**Hiện tượng**: board có ~59 % điểm ảnh mel gần 0 (dB = −80, dưới sàn), ICBHI chỉ 4 %; độ lệch
chuẩn cao hơn (0.36 vs 0.21) ⇒ ảnh mel của board "lệch" sang 2 cực (im lặng + đỉnh). Nguyên nhân
hợp lý: bộ lọc 100–2000 Hz + peak-normalize + dB tương đối theo đỉnh của **chính cửa sổ** khiến
cửa sổ nhiễu nền (không có tiếng thở rõ) bị khuếch đại sau đó cắt ở sàn.

## 2. Hệ quả lên quyết định

| | ICBHI test | board test |
|---|---|---|
| wheeze thực có | 1 146 | **0** |
| normal giữ NORMAL (fw) | 0.7368 (1092/1482) | 0.6286 (22/35) |
| cough giữ COUGH | — (34 mẫu cả ICBHI) | 0.8824 (30/34) |
| cờ wheeze trên normal | 0.1646 | 0.0 (0/35) |
| gắn cờ &lt;T nhưng không phải normal | — | 2/34 cough → SUSPECTED/khác |

Trên board, không cửa sổ nào vượt T_ALERT (0 / 69) — **không thể** kết luận mô hình bỏ sót wheeze
trên board (không có wheeze để bỏ sót), và cũng **không thể** kết luận nó "nhạy" trên board.

## 3. Nguồn dịch miền cụ thể (từ kiểm tra thiết bị)
1. **Đường loa → không khí → micro**: 76 lần replay qua loa trên board (D20, D5_vol15) cho
   `p_wheeze` trung vị 0.051 (D20) / 0.048 (D5), tối đa 0.2593 — không lần nào vượt T_ALERT.
   Trong khi cùng file clip đưa vào mô hình offline cho p rất cao. ⇒ Mất mát nằm ở kênh truyền
   âm, không ở mô hình (bằng chứng: `evidence/replay_board_summary.json`).
2. **Lọc 1–2 kHz**: tài liệu của chính dự án (`Docs_NCKH/KIEM_CHUNG_NHAN_P104.md`) đã đo tỉ lệ
   năng lượng 1–2 kHz ở board thấp hơn ICBHI **14.5×** ở lớp wheeze. Wheeze thường 200–1000 Hz
   nhưng các thành phần hài nằm trên 1 kHz; mất 1–2 kHz làm phổ "nhão".
3. **Độ dài 4 s + VAD**: board dùng VAD ngưỡng RMS 0.020 (−34 dBFS), trong khi ICBHI được cắt
   theo nhãn chu kỳ thở. Cửa sổ 4 s trên board có thể chứa khoảng lặng/khởi động → phổ khác.

## 4. Kết luận
Board là **bài kiểm tra chuyển miền thật** nhưng **thiếu lớp dương** và chỉ có **69 cửa sổ từ
65 file** → không đủ để ước lượng độ nhạy. Cách dùng đúng: board được báo cáo là "kiểm tra khói
(smoke test) về đường ống dẫn âm và tính ổn định của firmware", **không** phải "kiểm chứng độ
nhạy wheeze". Đề nghị thu dữ liệu board có wheeze thật (xem `protocols/THU_AM_WHEEZE_THUC.md`).
