# Final_Project_NCKH — gói nộp NCKH

Sinh lại bằng `tools/refresh_final_bundle.py`. Nguồn sống vẫn ở `ASTHMA_AIOT/`,
`Train_last/`, `dashboard/` ngoài này; đây là bản copy để nộp/chấm.

## Bố cục

- `AI_Model/` — artifact AI **đang triển khai** + số liệu kiểm định.
- `Patient_Node/` — firmware ESP32-S3 (`pio run -e esp32dev`).
- `Gateway/` — firmware ESP32 (`pio run -e esp32gw`).
- `dashboard/` — Qt6/QML (`pip install PySide6 paho-mqtt`, `cd dashboard && python3 app.py`).

## Model đang triển khai

| Hạng mục | Giá trị |
|---|---|
| Phiên bản | **v8.3B** (float32, 3 lớp + head wheeze) |
| Header nạp vào firmware | `AI_Model/Asthma_Model_v83_f32.h` |
| Contract | in `[1,64,129,1]` f32, out `[1,3]` softmax + `[1,1]` wheeze |
| Platt | a = 0.6587040230136331, b = -1.3435305990658168 |
| Ngưỡng (thang hiệu chỉnh) | `T_ALERT` = 0.1665, `T_CONFIRM` = 0.3132 |
| ECE trên val sau hiệu chỉnh | 0.0262 |

## Số liệu kiểm định

| Bộ đo | Kết quả |
|---|---|
| 5-fold GroupKFold v8.1 (theo bệnh nhân/file, **kiến trúc 3 lớp, không có dữ liệu phòng**) | accuracy **75.5% ± 6.5%**, wheeze recall **85.6% ± 6.0%** |
| Báo nhầm trên clip thu bằng mạch (v8.3 **4 lớp**, 140 cửa sổ) | baseline 76.4% → **0.0% (0/140)** |
| Báo nhầm trên clip thu bằng mạch (**bản 3 lớp đang nạp**, 162 cửa sổ) | baseline 63.0% → **0.0% (0/162)** |
| Kiểm định **ngoài phòng train** (23 clip normal thu 2026-11-03) | **Normal 23/23, 0 cửa sổ vượt `T_ALERT`**, wheeze p max 0.0037 (ngưỡng 0.1665) |

Báo nhầm trên clip thu tại phòng khách là kết quả **kiểm định chéo buổi**
(leave-one-session-out): mỗi fold giữ nguyên một buổi thu khỏi tập huấn luyện.
Bản ghi 2026-11-03 thu ở phòng khác được chạy thẳng qua file `.tflite` đang đóng
trong header (`AI_Model/new_room_1103_eval.json`). Kết quả này chỉ chứng minh
**không báo nhầm**; chưa có wheeze thật thu ở phòng đó nên chưa chứng minh bắt
được wheeze ngoài phòng train. Chi tiết ở mục 8b của `Bao_cao_Asthma_AI_v8.0.docx`.

Nguồn số: `AI_Model/kfold_v81_summary.json`, `AI_Model/cross_session_eval.json`,
`AI_Model/calibration_v83B.json`, `AI_Model/new_room_1103_eval.json`.

## Cách nạp lại

1. Chép `AI_Model/Asthma_Model_v83_f32.h` thành `Patient_Node/main/Asthma_Model.h`
2. Chép `AI_Model/ai_config.h` thành `Patient_Node/main/ai_config.h`
3. `cd Patient_Node && pio run -e esp32dev -t upload`

## Điền secrets trước khi nạp

- `Patient_Node/main/config/secrets.h` — WiFi + Blynk + PSK (đang `REPLACE_ME`).
- `Gateway/src/config/secrets.h` — WiFi + MQTT + PSK (khớp PSK với Node).

## Tài liệu

- `../Docs_NCKH/NCKH_PRODUCT_DEFINITION.md` — định nghĩa sản phẩm.
- `../Bao_cao_Asthma_AI_v8.0.docx` — báo cáo (mục 8b: dữ liệu thu tại phòng).
- `../Docs_NCKH/Encrypt_AES-128-GCM.md` — đặc tả link bảo mật.

## Giới hạn đã biết

- Hai buổi thu kiểm định **cùng một phòng, cùng ngày**; chưa thử ở phòng khác.
- **Chưa có wheeze thật thu bằng mạch** — wheeze nhân tạo hiện là ICBHI trộn nhiễu phòng.
- Ngưỡng vẫn chốt trên tập dataset, chưa fit lại trên buổi thu mới (dùng
  `calibration_v83B.json` để xem T đề xuất).
- Output là gợi ý mẫu âm thanh, không phải chẩn đoán y khoa.
