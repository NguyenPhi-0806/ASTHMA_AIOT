# Colab Train Monitor

App web nhỏ (Python stdlib, không cần package) theo dõi tiến độ train trên Colab
và báo khi xong. Dùng được cho mọi session có cấu trúc thư mục giống
`retrain_ab_colab.sh`.

## Chạy

```bash
python3 tools/colab_monitor/app.py --session trainab
# mở http://127.0.0.1:8765
```

Tuỳ chọn: `--port`, `--interval` (giây, mặc định 10), `--out` (nơi tải metrics về),
`--remote-root` (mặc định `/content/retrain`), `--no-browser`.

## Hoạt động

- Mỗi `interval` giây gọi `colab status`, `colab ls`, `colab log` qua CLI.
- Nhánh được coi là `done` khi có `<tag>_metrics.json`; file này được tải về
  máy và đọc để hiện bảng chỉ số.
- Các trạng thái: `Chưa bắt đầu` → `Đang trích xuất đặc trưng` →
  `Đang huấn luyện` → `Xong`.
- Khi cả hai nhánh xong: phát tiếng bíp + browser notification (nhấn
  **Bật thông báo** một lần để cấp quyền), và hiện bảng chênh lệch.
- Dòng `SPLIT_HASH` in ra bởi script train được lấy từ `colab log` để kiểm tra
  hai nhánh dùng cùng một tập test.

Lưu ý: app chỉ đọc, không huỳnh hay can thiệp vào session Colab. Nếu session bị
tắt, các ô chuyển về `Chưa bắt đầu` / báo lỗi CLI.
