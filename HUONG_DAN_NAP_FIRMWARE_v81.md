# Hướng dẫn nạp firmware v8.1 lên ESP32-S3 (31/10/2026)

## Tóm tắt toàn bộ hành trình (đã làm)

| Bước | Việc | Kết quả | File chính |
|---|---|---|---|
| 1 | So sánh v8 với các bản cũ | v8/v8.1 là bản đáng chọn nhất; điểm nghẽn = dữ liệu miền | `Docs_NCKH/NCKH_PRODUCT_DEFINITION.md` |
| 2 | KFold v8.1 (Colab) | acc **75.5% ± 6.5**, P/R wheeze 37.5/85.6 | `trainV8/kfold_v81_summary.json` |
| 3 | v8.2 (4 lớp + other_abnormal) | head wheeze không đổi → **không** triển khai | `trainV8/kfold_v82_summary.json` |
| 4 | DSP parity | FAIL → sửa **2 bug** `ai_dsp.h` (sàn top_db trộn thang + pad sai mode) → PASS | `ASTHMA_AIOT/tools/dsp_parity/` |
| 5 | Train model cuối + Platt + export | ECE 0.160→0.011; AUC 0.903 | `Train_Final_v81_Colab.ipynb` |
| 6 | Tích hợp firmware | `Asthma_Model.h` = v8.1 (104,944 bytes); `T_ALERT 0.1222`, `T_CONFIRM 0.2480` | `Train_last/esp32_headers/` |
| **7** | **Nạp firmware lên mạch** | ← bước này | phần dưới |

## Chuẩn bị

- VS Code + extension **PlatformIO** (hoặc PlatformIO CLI — máy đã có `pio` ở `~/.local/bin/pio`)
- Board **ESP32-S3 DevKitC-1** (N8R8: PSRAM 8MB — bắt buộc vì float32 cần ~1MB arena)
- Cáp USB dữ liệu (không phải cáp chỉ sạc)

## Các bước nạp

### 1. Cắm board, tìm cổng serial

```bash
dmesg | tail -5          # hoặc:
ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null
```
Cổng thường là `/dev/ttyACM0` (ESP32-S3 dùng USB CDC).

### 2. Build (kiểm tra biên dịch trước khi nạp)

```bash
cd ~/Downloads/AI_Train/ASTHMA_AIOT/firmware
pio run
```
Phải thấy `SUCCESS` và không lỗi. File firmware nằm ở `.pio/build/esp32dev/firmware.bin`.

> Nếu lỗi thiếu thư viện: PlatformIO tự tải theo `lib_deps` lần đầu (cần mạng).

### 3. Nạp (upload)

```bash
pio run -t upload
# hoặc chỉ định cổng nếu máy có nhiều:
pio run -t upload --upload-port /dev/ttyACM0
```

Nếu board không vào chế độ boot: **giữ nút BOOT (GPIO0), nhấn RST, thả RST rồi thả BOOT**, nạp lại.

### 4. Xem log Serial kiểm chứng

```bash
pio device monitor -b 115200
```

Những gì phải thấy khi boot:
- Model được nạp: kích thước liên quan `104,944` bytes (v8.1)
- `ai_dsp_init` cấp bộ nhớ OK (PSRAM)
- Khi có tiếng vào mic: dòng `[DSP] pcm+pad/gate/norm+sos+pre/mel129frames` (timing DSP)
- OLED hiển thị trạng thái bình thường

### 5. Test nhanh tại chỗ (không cần bệnh nhân)

- **Thở bình thường trước mic** → OLED KHÔNG được báo WHEEZE (spec 74.3% mức cửa sổ; debounce 2/3 lọc thêm)
- **Hô gò/ho** → báo COUGH
- Nếu muốn thử wheeze: ghi âm stethoscope/cố gắng khò — nhớ rằng ngưỡng hiện tại
  **vẫn là miền dataset** (chưa chốt trên mic thật — cần clip ESP32 tự thu)

## Quay lui nếu có sự cố

```bash
cp Train_last/esp32_headers/Asthma_Model_v8_f32.h Train_last/esp32_headers/Asthma_Model.h
```
(sau đó build+nạp lại). Ngưỡng cũ: `T_ALERT 0.093`, `T_CONFIRM 0.200` — xem
`git diff Train_last/esp32_headers/ai_config.h` để khôi phục.

## Việc còn lại (khi rảnh mạch)

Thu clip ESP32 thật (1 buổi: 2–3 tình nguyện viên × vài phút thở bình thường +
cố gắng khò) → chốt ngưỡng trên mic sản phẩm → chỉ hiệu chỉnh ngưỡng, không train lại.
