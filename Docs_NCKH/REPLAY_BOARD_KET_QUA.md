# Kết quả replay trên board thật (Bước 4)

Cập nhật: 06/11/2026, 01:20 (Asia/Saigon). Board ESP32-S3, mic INMP441.
Firmware build từ `Train_last/esp32_headers`: model v9 104,124 B, crc32 `b45f9136`,
Platt 0.7010/0.2379, T_ALERT 0.3400 / T_CONFIRM 0.4650.

---

## 0. Đọc phần này trước — ba lỗi thực nghiệm đã phát hiện

Trong quá trình đo, **ba lỗi do chính tôi gây ra** đã làm hỏng dữ liệu. Chúng phải
được ghi lại, vì bất kỳ số liệu nào từ các lần chạy trước đều không dùng được.

| # | Lỗi | Phát hiện bởi | Hệ quả | Trạng thái |
|---|---|---|---|---|
| E1 | `aplay` phát vào tai nghe Bluetooth Redmi Buds, **không ra loa laptop** → mic INMP441 không thu được gì | **Người dùng báo** ("tôi đeo tai nghe bluetooth") | Toàn bộ lần chạy đầu tiên đo **im lặng** | Đã sửa: ép `-D plughw:CARD=PCH,DEV=0` |
| E2 | `peakValue` trong `inmp441_sensor.cpp` bị ghi đè về 0 ở **mỗi** lần đọc mic, kể cả khi DMA trả 0 mẫu | Máy tự phát hiện: log ra `RMS=0.020 PEAK=0` — mâu thuẫn không thể có | Cột `pcm_peak` (dùng để phát hiện tiếng nói trong phòng) **vô nghĩa** | Đã sửa, flash, xác minh: `RMS=0.008 PEAK=1161` |
| E3 | Âm lượng loa bị nâng từ 15% lên 63% giữa lúc chạy (do ứng dụng khác hoặc thao tác tay) | Thấy sau khi chạy: `wpctl get-volume` = 0.63 | 3 clip cuối nhận tín hiệu 0–6% → `q=TOO_QUIET` | **Chưa khoá được** — script trap volume trước mỗi clip nhưng không chống được tác nhân ngoài |

**Nguyên tắc rút ra:** trước mỗi phép đo phải kiểm chứng *đường truyền còn sống*
(bằng một âm hiệu chuẩn) và *thông số còn đúng* (volume, sink, khoảng cách). Không
được tin vào cấu hình đã set từ trước.

---

## 1. Kết quả các lần chạy

| Lần | Cấu hình | n | q=OK | p median | p max | vượt T_ALERT | Kết luận |
|---|---|---|---|---|---|---|---|
| 1 | D=20 cm, `aplay` mặc định (→ **tai nghe BT**) | 38 | 38 | 0.0513 | 0.2593 | 0/38 | **KHÔNG DÙNG** — mic không nhận gì (E1) |
| 2 | D=5 cm, volume 15%, tới clip 36 | 35 | 35 | 0.0480 | 0.2654 | 0/35 | Dùng được, nhưng **chưa chứng minh loa phát đủ dải** |
| 3 | D=5 cm, volume 15%, clip 37–39 | 3 | 0 | — | — | — | **KHÔNG DÙNG** — volume bị nâng, tín hiệu 0–6% (E3) |

Ba clip bị loại ở lần 3:

| Clip | RMS file gốc | RMS mic thu | Tỉ lệ | Mã lỗi |
|---|---|---|---|---|
| 37_pat201 | 0.0557 | 0.0000 | 0% | `AI_Q_TOO_QUIET` |
| 38_pat204 | 0.1475 | 0.0089 | 6% | `AI_Q_TOO_QUIET` |
| 39_pat206 | 0.1834 | 0.0116 | 6% | `AI_Q_TOO_QUIET` |

---

## 2. Đây KHÔNG phải lỗi firmware — đã chứng minh bằng ba phép kiểm

### Phép kiểm 1 — chạy lại Python trên chính PCM board đã thu

| Nguồn tính | p_wheeze |
|---|---|
| Board (trên chip) | 0.0625 |
| Python (cùng PCM đó) | **0.06253** |

Khớp đến 4 chữ số thập phân. **DSP C++ và TFLM trên chip không có lỗi.**

### Phép kiểm 2 — parity DSP trên 40/40 clip

| Tầng | Trước sửa | Sau sửa |
|---|---|---|
| T6 mel_dB — mean \|Δ\| | 3.133 dB | **1.4×10⁻⁴ dB** |
| T6 mel_dB — max \|Δ\| | 21.57 dB | **3.2×10⁻³ dB** |
| Tương quan | 0.95978 | **1.00000** |
| Kết quả | — | **PASS 40/40** |

Nguyên nhân lệch duy nhất đã tìm ra và sửa: `AI_PAD=512` + offset khung `f*hop` khiến
**12/129 khung đầu bị cắt thành năng lượng 0** (9.3% tensor vào model là im lặng giả)
và toàn bộ khung lệch pha 512 mẫu so với đường train (`librosa`, `center=True`).
Sửa: `AI_PAD=0`, đệm `N_FFT/2` mỗi đầu, đọc khung tại `f*hop`.

### Phép kiểm 3 — cho chính file gốc qua pipeline Python

| Clip | File gốc (Python) | Board thu được |
|---|---|---|
| `03_pat107` | p = **0.9538** | p = 0.0625 |
| `13_pat133` | p = **0.6907** | p = 0.086 |

Model nhận ra wheeze khi thấy đúng tín hiệu. Vấn đề nằm ở **tín hiệu tới mic**.

---

## 3. Giả thuyết chính: wheeze ICBHI nằm ở dải loa laptop không tái tạo được

**Đây là giả thuyết, chưa được kiểm chứng đầy đủ** — phép đo đáp tuyến loa đã thất
bại vì parser `dump` lỗi (xem §5). Phần dưới là bằng chứng cục bộ, không phải kết luận.

Phổ năng lượng của file gốc (tính trên file, không qua board — đáng tin):

| Clip | 20–100 Hz | **100–500 Hz** | 500 Hz–1 kHz | 1–2 kHz | >2 kHz |
|---|---|---|---|---|---|
| `03_pat107` | 0.7% | **99.1%** | 0.1% | 0.0% | 0.0% |
| `13_pat133` | 19.2% | **58.6%** | 13.7% | 8.0% | 0.5% |

Mức mic thu được (đo lúc đường truyền còn sống):

| Nguồn phát | RMS tại mic | p_wheeze |
|---|---|---|
| Nền phòng (phòng yên) | 0.004–0.021 | 0.0495–0.0773 |
| Beep 1 kHz, biên độ 0.3 | **0.1647** | 0.0020 |
| Clip wheeze 03, nguyên bản | **0.0137** | 0.0596 |
| Clip wheeze 03, ×6 gain | 0.0283 (peak 29797, có clipping) | 0.0249 |

Beep 1 kHz cho 0.1647 RMS nhưng clip wheeze chỉ 0.0137 — **gần bằng nền phòng**.
Nghĩa là ở dải 100–500 Hz loa laptop đưa được rất ít năng lượng tới mic.

Cơ chế được giả định: wheeze trong ICBHI được ghi bằng ống nghe (Littmann / AKGC417L)
**áp trực tiếp trên thành ngực** — dải 100–500 Hz đó truyền qua da và mô, không qua
không khí tới một mic cách 5–20 cm. Đây là **domain shift thật**:
ống nghe áp thành ngực ≠ loa phát trong phòng ≠ INMP441 trong không khí.

---

## 4. Phải tránh khi viết báo cáo

| KHÔNG được viết | Vì sao |
|---|---|
| "Model không phát hiện được wheeze trong không khí" | Thí nghiệm không kiểm soát được biến gây nhiễu |
| "Replay cho recall 0%" | Con số phản ánh thiết bị phát, không phản ánh model |
| So sánh recall replay với recall ICBHI | Hai đại lượng đo hai thứ khác nhau |
| "0/38 chứng minh model kém trên mic" | Đường truyền không mang được tín hiệu tới model |

| ĐƯỢC viết |
|---|
| "Firmware DSP và TFLM trên chip khớp hoàn toàn với pipeline Python (parity 40/40, Δmax 3.2×10⁻³ dB; cùng PCM cho p lệch < 1×10⁻⁴)." |
| "Với wheeze ICBHI phát qua loa laptop ở 5 cm, mức tín hiệu tới mic gần bằng nền phòng; thí nghiệm này không đo được độ nhạy của model." |
| "Wheeze trong ICBHI tập trung ở 100–500 Hz, ghi bằng ống nghe áp thành ngực — khác hẳn kênh âm của INMP441 trong không khí." |

---

## 5. Việc phải làm trước khi replay lại

| # | Việc | Vì sao phải làm trước |
|---|---|---|
| 1 | **Đo đáp tuyến loa**: phát quét 1/3-octave 100 Hz → 4 kHz, đọc mức mic từng tần. Công cụ đã có: `bin/speaker_sweep.py` | Chưa biết loa có tái tạo được 100–500 Hz thì mọi replay vô nghĩa |
| 2 | **Khoá thông số đo**: trap volume (`--volume 15`), kiểm `wpctl` trước mỗi clip, in ra log | E3 đã làm hỏng 3 clip |
| 3 | **Kiểm đường truyền còn sống trước mỗi loạt đo**: phát 1 âm hiệu chuẩn, yêu cầu RMS mic > 5× nền | E1 từng che mất toàn bộ một lần chạy |
| 4 | **Sửa parser `dump`**: bám mốc `[DUMP] prob`, không đếm newline đầu (đã sửa), và kiểm `len(raw) == 160000` | Lệch 234 byte ở lần đầu đã làm RMS sai 341% |
| 5 | Đổi nguồn phát: loa full-range có bass, hoặc để **chính điện thoại phát sát mic 2–3 cm** | Loa laptop là nghi phạm chính |

### Về ý "dùng điện thoại làm nguồn phát"

Đây là hướng đúng, nhưng **phải đo trước khi tin**: loa điện thoại cũng là loa nhỏ và
có thể cắt dải thấp giống loa laptop. Bộ file thử đã đóng gói tại `phone_test_out.tar.gz`
(17 file: 5 file quét tần + 6 clip wheeze × 2 mức gain). Quy trình: nghe thử
`sweep_1_100-200Hz.wav` trên điện thoại — nếu tiếng bíp ở 100–200 Hz **gần bằng**
tiếng bíp ở 1 kHz thì loa điện thoại dùng được.

---

## 6. Ghi chú kỹ thuật đã thay đổi trong firmware

| File | Thay đổi | Lý do |
|---|---|---|
| `ai_dsp.h` | `AI_PAD 512 → 0`, thêm `AI_FRAME_BUF_LEN` + `ai_frame_buf`, đọc khung tại `f*hop` | Sửa lệch padding STFT (9.3% khung rỗng) |
| `ai_dsp.h` | thêm `ai_last_quality` | Biết mã lỗi quality gate |
| `ai_tflm.cpp` | thêm `s_invoke_ok`; 4 hàm `run*` trả `interp && invoke_ok` | Chặn fail-soft: `Invoke()` lỗi không còn trả `true` |
| `ai_tflm.cpp` | thêm `ai_tflm_model_crc32()` | Đối chiếu model với manifest ở boot log |
| `ai_infer.h` | thêm `AI_EV_INFER_FAIL`; không còn rơi xuống stub `1/3` | `0.333` từng đi thẳng vào ngưỡng |
| `app_state.h` | thêm `last_pcm` | `dump` xuất đúng buffer vừa dùng |
| `inmp441_sensor.cpp` | `peakValue = peak` chỉ khi `readCount > 0` | **E2** — `PEAK=0` khi `RMS>0` |
| `main.ino` | banner boot in Platt/T từ macro thay vì hard-code v8.1 | Banner cũ sai hoàn toàn |
| `main.ino` | `[TFLM] OK: ... crc32=%08lx` | Xác minh model mỗi lần khởi động |
| `ai_config.h`, `platformio.ini` | sửa comment v8.1 → v9; sửa comment "0.761/0.083" không tái lập | Tài liệu đúng |
