# Deploy TinyML ESP32-S3 — 3 phase (theo repo mẫu)

## Phase 1 — Static profiling (không cần mic)
- Đã đo trên mạch: PSRAM 8MB + Flash 16MB → đủ cho float32.
  `platformio.ini` đã khóa `board_build.arduino.memory_type = qio_opi`
  + lib `sebastianregelmann/tflite-micro` + include `Train_last/esp32_headers`.
- Deploy bản CLEAN (không SpecAugment): `Asthma_3Class_Float32.tflite` 103.132 bytes.
- Gõ `infer` trên Serial: self-test DSP+TFLM trên mạch, in latency/arena/probs.
  Chuẩn đạt: `[TFLM] OK`, latency < 2000ms, probs hữu hạn tổng ≈100%.
- Chạy 108 tensor val + 113 tensor test đã dump từ Colab qua model on-device,
  so argmax với Python. Chưa đạt thì dừng, không sang phase 2.
- Chuẩn đạt: khớp Python ≥99% tensor, invoke < 500ms (float có thể chậm hơn,
  ghi nhận số thực tế).

## Phase 2 — LiveMic (đầy đủ, giữ lại để nghiên cứu)
- `ai_dsp.h` (init 1 lần) + `ai_vad.h` + `ai_infer.h`.
- Hiệu chuẩn VAD + quality gate theo môi trường: đo RMS nền 10s, VAD thresh
  và `AI_Q_MIN_RMS` ≈ 3× RMS nền (mặc định hiện tại đo từ phòng 10/2026).
- Chạy parity P4 + đo năng lượng. File test/giằng giữ lại trong phase này.

## Phase 3 — Complete (bản gọn ghép hệ thống)
- Chỉ giữ đường chạy thật mic → event. Xóa test vector, nhánh debug, log lịch sử.
- Checklist trước khi thay model: đúng 5s/16kHz, bandpass 100–2000,
  Hann, Slaney, shape 64×129×1, GLOBAL −80/0, đúng model + scale/zero-point,
  Test_Report đã đọc, confusion + Wheeze P/R đã rõ, P4 đạt, P5 qua INMP441.
- Model v2.0 đang FREEZE (xem `Train_last/MODEL_v2.0_FREEZE.txt`).
  Không thay model chỉ vì "muốn accuracy đẹp hơn".

## Quy tắc firmware (khóa theo v2.0)
- argmax mặc định; p≥t_confirm(0.45)+debounce→WHEEZE; debounce 2/3
  p≥t_alert(0.05)+vote3+cooldown 30s→SUSPECTED_WHEEZE.
- `max_prob < 0.4` → UNCERTAIN; quality fail → BAD_AUDIO (bỏ, không ép lớp).
- Output là mẫu âm thanh gợi ý, không phải chẩn đoán y khoa.
