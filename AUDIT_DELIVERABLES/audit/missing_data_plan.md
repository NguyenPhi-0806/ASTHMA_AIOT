# Kế hoạch dữ liệu thiếu (missing data plan)

Ngày: 2026-11-06. Xếp theo *mức chặn kết luận khoa học* — không theo mức dễ làm.

## Bảng ưu tiên

| # | Dữ liệu thiếu | Đang chặn điều gì | Cách lấp | Ước lượng | Chấp nhận được nếu không lấp? |
|---|---|---|---|---|---|
| 1 | **Wheeze thật thu bằng thiết bị** | Toàn bộ "độ nhạy wheeze của nguyên mẫu" (M16) | `protocols/THU_AM_WHEEZE_THUC.md`, ≥10 bệnh nhân ×5 | 2–3 giờ thu + 1 tuần xử lý | **Không** — đây là lỗ hổng chính. Nếu không có, mọi tuyên bố về nguyên mẫu phải rút về "trên ICBHI" |
| 2 | Replay qua **dây** vào INMP441 | Tách "lỗi firmware" vs "lỗi kênh âm" | Bơm tín hiệu trực tiếp vào jack/mic (WAV qua codec I2S), chạy 40 clip | ≤ 2 giờ có board | Không — hiện only có bằng chứng gián tiếp |
| 3 | Nghe mù hoàn chỉnh (`audit_blind`) | "Nhãn ICBHI có đúng?" — ảnh hưởng trực tiếp FPR | 60 file × ≤10 s; 2 người nghe độc lập; ≥30/60 | 1–2 giờ | Không — nhưng nếu không làm thì phải **rút bỏ** mọi hiệu chỉnh FPR |
| 4 | Kiểm tra giọng nói tiếng Việt trong nhiễu | "Có báo nhầm khi có người nói?" | `protocols/TEST_GIONG_NOI_TV_NHIEU.md`, 120 lần CHECK | 1 ngày | Không — nhưng có thể công bố như hạn chế nếu ghi rõ |
| 5 | `audit_sets/p185`, `p136`, `calib2` | Nghe lại nhãn cho 3 hồ sơ FP/TP nặng + lưu câu trả lời calib2 | Nghe + ghi `answers.csv` **đúng cột (n/w/c/u)**, không ghi mã bệnh | 1 giờ | Có — nếu không nghe lại thì chỉ được nêu `calib2` như "bộ dữ liệu có tồn tại", không trích 3/3 & 1/3 |
| 6 | Script sinh ngưỡng 0.3400/0.4650 | Khả năng tái lập ngưỡng (M30) | Viết `bin/fit_thresholds.py` dùng val: precision≥0.50 → T_ALERT, ≥0.70 → T_CONFIRM, in bảng | 1 giờ | Không — thiếu là mất tính tái lập |
| 7 | Log board (boot, `[AI]`, `Lat`, `ARENA`) | Độ trễ, arena, chứng minh firmware chạy | `protocols/TEST_BOARD_END_TO_END.md` B1–B3 | 1 giờ có board | Không — nếu không có thì không được công bố bất kỳ số board nào |
| 8 | Tham số đếm 23 709 | Một con số trong bảng thông số | Chạy `model.count_params()` (TensorFlow) **hoặc** đếm lại đúng phương pháp dự án dùng; nếu không xác định → ghi "~23.4k" | 10 phút | Có — chỉ cần đổi cách viết |
| 9 | `features.npz` tái tạo được | Tái lập huấn luyện | Đặt seed cố định (bỏ `os.urandom`), đường dẫn tương đối, đóng gói SPRSound/CoughVID | 1–2 ngày | Có, với điều kiện: mọi số liệu có thể tái lập **từ** `features.npz` (đúng như đang làm) |
| 10 | Mẫu wheeze nhãn Fine (không chỉ ICBHI-window) | Đánh giá theo sự kiện thay vì theo cửa sổ 5 s | Thu mẫu có nhãn thời gian (start/end của từng tiếng wheeze) | 2 ngày | Không nếu muốn báo cáo "số lần phát hiện" |

## Dữ liệu KHÔNG nên xin thêm nữa (để tránh p-hacking)

- Không dùng tập **test** hiện tại để chọn ngưỡng/hyperparameter — tập này đã bị nhìn trong lịch
  sử v8.x. Nếu phải đổi ngưỡng, đổi trên val và báo cáo cả FPR mới.
- Không thu thêm dữ liệu chỉ để "cho recall cao hơn" — thu để kiểm tra giả thuyết đã đăng ký trước.
- Không trộn dữ liệu thật thu được vào `features.npz` nếu chưa có tập test riêng theo **người**.

## Thứ tự thực hiện đề xuất
1. (tuần 1) #6, #2, #7 — việc nhỏ nhưng mở khoá tính tái lập và bằng chứng phần cứng.
2. (tuần 1–2) #1, #5 — dữ liệu wheeze thật + nghe lại nhãn.
3. (tuần 3) #3, #4 — nghe mù đầy đủ + thử nhiễu giọng nói.
4. (tuần 4) #8, #9 — dọn con số và tái lập.
