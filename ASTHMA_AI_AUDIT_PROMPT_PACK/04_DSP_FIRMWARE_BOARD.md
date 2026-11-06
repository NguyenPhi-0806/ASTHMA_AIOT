# PHA 3 — DSP PARITY, ESP32-S3 FIRMWARE VÀ THỬ NGHIỆM END-TO-END

## Mã liên quan
`04_MA_NGUON/dsp_parity/{compare.py,golden_dump.c,run_all.sh}`; `04_MA_NGUON/firmware/{main.ino,ai_config.h,ai_decision.h,ai_dsp.h,ai_infer.h,ai_tflm.cpp,ai_vad.h,inmp441_sensor.cpp,platformio.ini,Asthma_Model.h}`; `04_MA_NGUON/bin/{board_vs_python.py,replay_board.py,reproduce_all.sh,audit_header_bytes.py}`. Kiểm tra bản sao `firmware/sensors/inmp441_sensor.cpp` có lệch không.

## Checklist kỹ thuật
1. Đối chiếu toàn đường đi I2S INMP441 → bit alignment/sign extension → PCM float → DC removal → VAD/quality gate → filtering → STFT → Mel → log scale → TFLite → Platt → threshold → debounce → cảnh báo. Mỗi bước ghi input/output dtype/shape/range/unit/sampling rate.
2. Kiểm DSP parity độc lập (không chỉ cùng một implementation hai lần): window alignment center/padding, FFT size, hop, bin frequency, Hann, Mel HTK/Slaney, filter normalization, dB reference/floor, clipping, edge frames, endianness. Kiểm tra claim 3.133 dB → 0.00014 dB trên 40 clips nếu artifacts đủ.
3. Test C++/Python golden vectors: silence, impulse, sine 200/1000/1800 Hz, chirp, clipping, negative full-scale, nonfinite, truncated audio, sample rate mismatch; unit tests bằng tín hiệu tổng hợp kỹ thuật (không giả là wheeze bệnh nhân).
4. Model integrity: model bytes/CRC/SHA, tensor types/scales/zero point, version, tensor arena 1,063,016 B, PSRAM/heap available, stack, dynamic memory, failure modes. Không kết luận model chạy trên board từ compile pass hay boot text copy lại.
5. Logic inference: flag AI_USE_FLOAT_MODEL, Platt a/b, thresholds, NaN, p in [0,1], tie handling, argmax/sigmoid, VAD silence, debounce state, refractory time, queue concurrency, stale buffers, watchdog, power loss/restart, alarm false triggers.
6. Đánh giá latency đúng nghĩa: DSP, inference, capture, total decision latency cho 10s và 5s; trung bình, p50/p95/max, vòng lặp, CPU load, RAM/PSRAM; kiểm thời điểm đo tránh đếm chồng cửa sổ sai. Báo 'NOT MEASURED' nếu không có thiết bị.
7. Rà microphone / test playback: phân biệt phát từ loa, phát qua DAC, tiếng thở thu thực. Kiểm âm lượng, khoảng cách, room, noise floor, clipping; cấm gọi replay là lâm sàng.
8. Kiểm bảo mật/hệ thống nếu có dữ liệu sức khỏe: lưu file, truyền Wi-Fi, auth, encryption/nonces/key management, logs PII, fail-safe; chỉ đưa claim AES-128-GCM nếu tìm được code và test thực.

## Kết quả phải phân nhóm
- `STATIC_VERIFIED`: đọc mã/cấu hình.
- `HOST_TESTED`: tự chạy parity hoặc test native.
- `BOARD_TESTED`: thực chạy ESP32, kèm boot log + firmware hash + kết quả đo.
- `BLOCKED`: thiếu board, source dataset, lib hoặc thiết bị đo.

## Output
`audit/dsp_parity.md`, `audit/firmware_review.md`, `audit/board_test_protocol.md`, `audit/latency_memory.md`, `audit/end_to_end_acceptance.md`, test scripts, log thực tế, bảng pass/fail/blocked.
