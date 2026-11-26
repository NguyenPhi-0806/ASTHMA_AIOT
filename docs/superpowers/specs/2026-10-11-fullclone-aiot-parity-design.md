# Full-Clone AIoT Parity Design — NCKH_2026_AIOT

Date: 2026-10-11
Direction: B Full-clone (user selected). Goal: parity with https://github.com/Foxcy2611/NCKH_2026_AIOT
Current base: `AI_Train/` (train v2.0 91% + single-node firmware + Blynk/WAV-stream)

## 1. Outcome and success criteria

Build an edge-first asthma screening AIoT system: Patient Node runs TinyML locally, Gateway aggregates environment + uplink, Qt Dashboard displays sessions/history/alerts. Research prototype only, not a medical diagnostic device.

Success criteria:
- INT8 model deployable on ESP32-S3 via TFLM, accuracy delta vs float32 < 3%, Wheeze recall >= 55% on frozen test (n=58).
- DSP C++ parity with Python: mean error < 0.5 dB on parity vectors.
- E2E flow works: CHECK/MONITOR -> AES-GCM ESP-NOW -> Gateway auth/decode -> MQTT -> Qt display, with ACK/NACK retry.
- Offline tolerance: node still measures/infers/displays when Gateway/Internet is down; queued packets resync intact.

## 2. Architecture (approved Section 1)

```
Patient Node (ESP32-S3) --AES-128-GCM/ESP-NOW--> Gateway (ESP32) --MQTT (WiFi primary / LTE backup)--> Dashboard Qt6/QML
```

- Patient Node owns: audio capture, Quality Gate, VAD, DSP Mel 64x129, DS-CNN INT8, HR/SpO2 per-session, OLED, Secure_Packet_t encryption + retry queue.
- Gateway owns: ESP-NOW RX, tag verify + decrypt, secure ACK/NACK, environment snapshot, CompleteRecord assembly, uplink management. Never re-runs audio model.
- Dashboard owns: session view, history, device status, alerts. No clinical diagnosis; labels are ASTHMA_LIKE / NON_ASTHMA suggestion only.
- Raw PCM / Mel / tensors never leave the node in normal operation.

## 3. AI model — QAT to INT8 (approved Section 2)

- Keep DS-CNN 4-block (SeparableConv 16/32/64/96 + BN + MaxPool + SpatialDropout 0.15, GAP, Dense 128 + Dropout 0.25, softmax), input INT8 [1,64,129,1], DSP contract 16 kHz / 5 s / 80000 samples, Butterworth BP 100-2000 Hz order 5 SOS, pre-emphasis 0.97, Mel 64x129 (N_FFT 1024, hop 625, Hann periodic, Slaney, top_db 80, center reflect-pad), global min-max from TRAIN stats.
- Why QAT: PTQ full-INT8 already failed with 11-17% drop on 4 checkpoints x 2 quantizers (documented in audit_context.md section 7). Focal-loss model is quantization-sensitive.
- Plan: start from frozen v2.0 float32, QAT fine-tune 5-10 epochs, lr 1e-4, calibration 200/class train-only, then full-INT8 convert. Validate on frozen test split (do not re-split). Abort to float32 fallback only if delta > 3% after 2 QAT attempts.
- Outputs: `.tflite` INT8 + C header + `ai_config.h` thresholds (t_alert=0.05, t_confirm=0.45, T=0.783) + parity report.

## 4. Patient Node firmware (approved Section 3)

Base: `ASTHMA_AIOT/firmware/main/main.ino` (currently WAV-stream + Blynk + finger-gated mic). Refactor to:

- Pins: INMP441 I2S SCK GPIO14 / WS GPIO15 / SD GPIO16; MAX30102 + OLED shared I2C SDA GPIO8 / SCL GPIO7 (OLED addr 0x3C, MAX30102 INT GPIO9); buttons CHECK GPIO4 / MONITOR GPIO5 / SLEEP-STOP GPIO6.
- CHECK: record exactly 5 s -> quality gate -> DSP + DS-CNN -> OLED result -> optional MAX30102 session read (vitals_valid=false if skipped) -> build Patient_Session_t.
- MONITOR: continuous I2S, skip ~100 warmup blocks (~1.6 s), 1 s PSRAM ring buffer, VAD = 4 consecutive blocks over threshold, 1 s pre-trigger + 4 s post-trigger, 3 capture/infer vote cycles, debounce 2/3 p>=t_alert + 30 s cooldown -> SUSPECTED; p>=t_confirm -> WHEEZE path; max<0.4 -> UNCERTAIN; quality fail -> BAD_AUDIO.
- SLEEP/STOP preempts any flow, shuts down peripherals, safe state.
- Secure queue: encrypt Node_Payload_t (16 B) -> Secure_Packet_t (56 B), persist pending packets, resend intact on re-entry to ESP-NOW range with sequence + dedup.
- Keep existing `wav_receiver` / serial commands during development, remove Blynk cloud path from production flow.

## 5. Secure link + Gateway (approved Section 4)

- Shared `Secure_Packet_t` both directions; `message_type` distinguishes Patient Event vs Gateway Response; 16 B AES-GCM auth tag replaces CRC32. Spec doc: `Docs_NCKH/Encrypt_AES-128-GCM.md` equivalent.
- Patient retry: ACK/NACK + sequence + dedup. Wrong-tag packets are dropped, never processed.
- Gateway hardware: ESP32 Dev, DHT22 data GPIO25, BMP280 + SGP30 shared I2C SDA GPIO21 / SCL GPIO22 (BMP280 addr 0x76), NEO-M8N UART RX GPIO32 / TX GPIO33 9600 baud (decimal degrees + UTC only when fix valid), SIMCom A7680C UART RX GPIO16 / TX GPIO26, TFT ST7735 SPI SCLK GPIO18 / MOSI GPIO23 / CS GPIO15 / DC GPIO27 / RST GPIO4, integrated WiFi/ESP-NOW radio.
- Gateway FreeRTOS tasks: (1) ESP-NOW RX + verify/decrypt + ACK, (2) periodic env read + `sensor_valid_mask` (never treat 0 default as valid), (3) uplink MQTT over WiFi primary / LTE backup, GPS attach only in mobile mode. TFT shows node result + vitals + env + WiFi/MQTT/LTE state.
- Three use cases preserved: home monitoring, solo-carry offline, co-carry with LTE/GPS.

## 6. Dashboard Qt6/QML (approved Section 5)

- Minimum: live session view, event list, history, device/status + alerts panels, MQTT subscribe to CompleteRecord.
- Explicit non-goal: no diagnostic inference, no treatment advice.
- Later (out of scope for parity v1): user auth, cloud storage, LTE/GPS field acceptance tests.

## 7. Testing and evidence

- DSP parity: `tools/dsp_parity/dump_parity.py` + `test_parity.cpp`, criterion mean < 0.5 dB; include sine 440 Hz smoke (peak 0 dB, floor -60 dB).
- Model: frozen test accuracy/balanced-acc/macro-F1/Brier + per-class P/R + PR-AUC; QAT delta report; external checks (INMP441 room 300 s, Kaggle Asthma v2) re-run after QAT.
- Firmware: TFLM link + arena size + latency/RAM on S3 measured; VAD threshold calibrated on-site; E2E Node->Gateway->MQTT->Qt test; offline queue resync test.
- Docs: product definition, work plan, AES spec, Final_Project README, training pipeline README, deployment phase READMEs (mirror reference repo layout under `Final_Project_NCKH/`).

## 8. Build order

1. QAT INT8 + parity + TFLM on S3.
2. Patient state machine + secure packet + queue.
3. Gateway firmware + MQTT.
4. Qt Dashboard + E2E + docs.

Each step has its own implementation ticket; do not start step N+1 until step N acceptance passes.

## 9. Explicit non-goals

- No LTE/GPS field certification in v1 (drivers + lab test only).
- No cloud raw-audio streaming.
- No clinical claims beyond "suggestive audio sample".
