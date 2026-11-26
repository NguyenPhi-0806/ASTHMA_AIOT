# Asthma AIoT — gói báo cáo đầy đủ

Ngày đóng gói: 2026-11-06.
Dự án: phát hiện âm thanh hô hấp bất thường (wheeze / cough) trên ESP32-S3 + INMP441.

## Đọc theo thứ tự này

1. **`TONG_QUAN_DU_AN.md`** — 10 dòng tóm tắt, số liệu chốt, vấn đề đang gặp, cần làm gì tiếp.
2. **`03_TAI_LIEU_KY_THUAT/BANG_SO_LIEU_CHUAN.md`** — tra mọi con số. Chỉ tin file này.
3. **`MUC_LUC.md`** — mô tả từng file, tìm file theo tên.

## Nộp gì

Chỉ 3 file trong `01_BAO_CAO_NOP/`. Xem `03_TAI_LIEU_KY_THUAT/HO_SO_NOP.md` để biết lý do
và ba câu không được nói khi bảo vệ.

## Ba con số quan trọng nhất

| | |
|---|---|
| Recall wheeze trên ICBHI @ T_CONFIRM = 0,4650 | **59,69%** (CI theo bệnh nhân: 39,18 – 79,84) |
| FPR trên ICBHI @ cùng ngưỡng | **16,46%** (CI: 7,24 – 29,59) |
| Sai khác DSP firmware so với Python (sau khi sửa) | **0,00014 dB** trung bình, 40/40 clip PASS |

## Điều cần nhớ nhất

**Chưa có wheeze thật thu bằng INMP441.** Mọi kết quả trong gói này kiểm trên ICBHI —
ghi bằng ống nghe áp thành ngực, khác miền dữ liệu của thiết bị. Đây là việc tiếp theo
quan trọng nhất.

## Kiểm tra tính đúng đắn

```bash
cd 04_MA_NGUON
bash bin/reproduce_all.sh        # đối chiếu mọi số công bố với script
bash dsp_parity/run_all.sh       # kiểm DSP từng tầng (kết quả mong đợi: PASS 40 / FAIL 0)
```

Cần Python 3 với numpy, scipy, librosa, soundfile, ai-edge-litert, matplotlib.
