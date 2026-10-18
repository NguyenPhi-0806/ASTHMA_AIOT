# Ops Hardening Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix toàn bộ 15 điểm Must+Should fix vận hành thực tế từ audit 2026-10-16 mà không đổi input model.

**Architecture:** Sửa theo 3 cụm độc lập: Patient Node firmware (loop/failsafe/ngưỡng), đường truyền Node-Gateway (queue/seq/peer/thời gian), Dashboard (persist/alert/hiển thị). Mỗi task giữ test xanh.

**Tech Stack:** C++ Arduino/ESP32-S3 (TFLM, ESP-NOW), Python (PySide6, paho-mqtt), pytest, g++ host tests.

**Spec:** Audit ops 2026-10-16 trong hội thoại (15 findings Must+Should, file:line đã nêu). Không có spec doc riêng; plan này là chuẩn.

## Global Constraints

- Không đổi input model: 16kHz/5s/FFT1024/hop625/Mel64x129, `AI_N_MELS`/`AI_TOTAL_SAMPLES` giữ nguyên.
- Host tests build `-Werror`: `test_session.cpp`, `test_state.cpp` phải PASS.
- `report_build/.venv/bin/python -m pytest tests/ -q` phải 28 passed.
- `pio run -e esp32dev` và `pio run -e esp32gw` phải SUCCESS.
- Canonical config DSP/model nằm ở `Train_last/esp32_headers/ai_config.h` (firmware build `-I` tới đó); mọi đổi ngưỡng phải sửa đúng file này, không fork giá trị sang `firmware/main`.
- Không in secret thật vào log/report; không commit secret mới.

## Review Focus

- Burst ho to nhưng RMS 5s thấp vẫn BAD_AUDIO -> mong SUSPECTED hoặc BAD_AUDIO có lý do hiển thị.
- Cơn wheeze kéo dài qua cooldown 30s -> mong alert lặp hoặc trace, không im lặng.
- Gateway mất điện rồi lên lại + Node retransmit -> mong không double-alert, không nuốt event.
- Dashboard restart giữa đêm -> mong lịch sử còn, thứ tự đúng.
- Hai node cùng gửi + reboot chéo nhau -> mong đúng bệnh nhân, đúng số lượng alert.

---

### Task A: Firmware loop không block + failsafe ngoại vi

**Files:**
- Modify: `ASTHMA_AIOT/firmware/main/app_state.h` (CHECK 1 infer/lần)
- Modify: `ASTHMA_AIOT/firmware/main/main.ino` (yield giữa infer, bỏ halt phụ kiện, giữ banner AI OFFLINE)
- Test: `ASTHMA_AIOT/tools/dsp_parity/test_state.cpp`, pio esp32dev

**Interfaces:**
- Consumes: `ai_session_run(s, pcm, mel)`, `ai_tflm_last_latency_ms()`
- Produces: `app_state_update()` không block quá ~2.5s/tick; `setup()` không halt khi OLED/MAX fail

- [ ] **Step 1: Viết failing test host cho CHECK 1 infer**
  - Thêm case vào `test_state.cpp`: CHECK completion gọi đúng 1 lần `ai_session_run` (đếm qua fake invoke counter == 1, hiện tại == 3).
- [ ] **Step 2: Chạy test, xác nhận FAIL**
  - Run: `g++ -std=c++11 -Werror -I ASTHMA_AIOT/firmware/main -I Train_last/esp32_headers ASTHMA_AIOT/tools/dsp_parity/test_state.cpp -o /tmp/opencode/test_state -lm && /tmp/opencode/test_state`
  - Expected: FAIL ở case mới (counter == 3).
- [ ] **Step 3: Sửa `app_state.h:121-126` CHECK chỉ infer 1 lần + `main.ino` thêm `yield()` sau mỗi infer**
  - Giữ nguyên vote3 pipeline: CHECK 1 capture -> 1 `ai_session_run`; document rằng vote3/debounce diễn ra ở MONITOR, CHECK là snapshot.
- [ ] **Step 4: Sửa `main.ino:91-127` failsafe + `:134-143` banner**
  - OLED fail -> tiếp tục headless. MAX30102 fail -> audio-only. Chỉ halt khi mic+PSRAM cùng chết. Không gọi `oled_showReady()` khi TFLM/DSP fail.
- [ ] **Step 5: Chạy host tests + pio, xác nhận PASS**
  - Run host tests (Step 2 lệnh) Expected: `STATE PASS`. Run: `pio run -e esp32dev --project-dir ASTHMA_AIOT/firmware` Expected: SUCCESS.

### Task B: Ngưỡng VAD/gate + cooldown đúng y tế

**Files:**
- Modify: `Train_last/esp32_headers/ai_config.h` (`AI_Q_MIN_RMS`, thêm `AI_COOLDOWN_SUSPECT_SEC`)
- Modify: `ASTHMA_AIOT/firmware/main/ai_dsp.h` (dùng macro, không hardcode 0.03)
- Modify: `ASTHMA_AIOT/firmware/main/ai_infer.h` (cooldown riêng WHEEZE/SUSPECTED, NORMAL reset ngay)
- Test: host test_session + test_state

**Interfaces:**
- Consumes: `ai_quality_gate()`, `ai_vote3()`
- Produces: burst hot qua gate; cơn dài vẫn có alert lặp có trace

- [ ] **Step 1: Viết failing test gate pha loãng**
  - Case: buffer 5s gồm 1s pre im lặng + burst RMS khối 0.05 nhưng RMS toàn cục ~0.02 -> mong `ai_quality_gate` trên đoạn hot PASS (hiện tại FAIL vì gate toàn cục 0.03).
- [ ] **Step 2: Chạy, xác nhận FAIL**
- [ ] **Step 3: Đặt `AI_Q_MIN_RMS 0.015f`, gate tính trên cửa sổ trượt hot (không đổi signature), cooldown SUSPECTED 15s / WHEEZE 30s / NORMAL không cooldown**
- [ ] **Step 4: Chạy host tests Expected: SESSION PASS + STATE PASS**
- [ ] **Step 5: Commit phần firmware**

### Task C: Link Node-Gateway không mất gói oan

**Files:**
- Modify: `ASTHMA_AIOT/firmware/main/secure_link.*` (ACK sau enqueue, seq persistent NVS + epoch, nonce = epoch+seq)
- Modify: `ASTHMA_AIOT/gateway/src/uplink.cpp`, `gateway/src/gateway.ino` (pend/uplink 32, ACK sau enqueue, bảng peer nhiều MAC, `node_id` vào JSON)
- Modify: `ASTHMA_AIOT/gateway/src/config/secrets.h.example` (hướng dẫn cùng PSK)
- Test: `test_secure.cpp`, `test_gw_link.cpp`, `test_gw_uplink.cpp`

**Interfaces:**
- Consumes: `secure_encrypt()`, `secure_seen()`
- Produces: `(epoch,seq,node_id)` đơn điệu; `dropped/ack_fail` counters tới Dashboard

- [ ] **Step 1: Viết failing test reboot trùng seq**
  - Case: seq boot mới trùng 1/16 seq cũ -> mong ACCEPT (hiện tại DUP nuốt).
- [ ] **Step 2: Chạy, xác nhận FAIL**
- [ ] **Step 3: Implement persistent seq + epoch NVS, dedup theo `(node_id,epoch,seq)`, peer table, queue 32**
- [ ] **Step 4: Chạy host tests gateway Expected: PASS; `pio run -e esp32gw` SUCCESS**

### Task D: Thời gian đúng + WiFi/Blynk ổn định

**Files:**
- Modify: `ASTHMA_AIOT/firmware/main/network/wifi_manager.cpp` (bỏ ép channel 1, dùng channel AP)
- Modify: `ASTHMA_AIOT/firmware/main/cloud/blynk_manager.cpp` (interval 60000ms)
- Modify: `ASTHMA_AIOT/gateway/src/gateway.ino` (NTP khi WiFi lên, gắn UTC vào record, fallback millis+flag; bỏ `rssi -100` giả)
- Modify: `ASTHMA_AIOT/firmware/main/app_state.h` + `main.ino` (đổi SLEEP thành STOP, timeout auto-IDLE tắt mic)
- Test: pio 2 envs + test_state

- [ ] **Step 1: Sửa WiFi channel + Blynk interval + SLEEP->STOP + NTP/UTC**
- [ ] **Step 2: Build 2 envs Expected: SUCCESS**
- [ ] **Step 3: Kiểm tra thủ công log boot: channel theo AP, blynk 60s/lần, record có utc hoặc flag fallback**

### Task E: Dashboard không mất dữ liệu, không spam

**Files:**
- Modify: `dashboard/store.py` (persist JSON throttle + load init, dedup 100 seq, alert conf threshold + cooldown 30s, tách label UNCERTAIN/BAD_AUDIO, expose `drops`)
- Modify: `dashboard/mqtt_bridge.py` (pin paho v1 callback, đếm unknown_topic)
- Modify: `dashboard/qml/Main.qml` (hiện drops, badge conf thấp/UNCERTAIN, timestamp utc+tz)
- Modify: `dashboard/requirements.txt` (mới, pin PySide6 + paho-mqtt 1.6.x)
- Test: `tests/test_dashboard_store.py`, `tests/test_mqtt_bridge.py`

**Interfaces:**
- Consumes: record JSON `{seq,node_id,event,conf,utc,gw_ts_ms}`
- Produces: `Store.snapshot()` gồm events/alerts/drops đúng thứ tự, không double-alert

- [ ] **Step 1: Viết failing tests: restart còn dữ liệu; 600 msg SUSPECTED không thành 100 alerts; seq trùng không double; BAD_AUDIO không xanh**
- [ ] **Step 2: Chạy pytest, xác nhận FAIL đúng 4 case**
  - Run: `report_build/.venv/bin/python -m pytest tests/test_dashboard_store.py -q`
- [ ] **Step 3: Implement store/mqtt/qml theo interfaces trên**
- [ ] **Step 4: Chạy full pytest Expected: 28+ passed (28 cũ + case mới)**
- [ ] **Step 5: Chạy thử app với broker local, restart app kiểm tra lịch sử còn**

### Task F: Secrets hygiene + docs vận hành

**Files:**
- Modify: `.gitignore` (repo root + ASTHMA_AIOT) thêm `config/secrets.h`, `src/config/secrets.h`
- Modify: docs vận hành (`README.md` hoặc `Docs_NCKH/`): checklist provision PSK/MAC, rotate credential đã lộ, phân biệt CHECK snapshot vs MONITOR vote3, ngưỡng/gate mới, cooldown mới
- Test: `tests/test_docs.py` (nếu có guard docs) + `git status` không còn track secrets

- [ ] **Step 1: Đưa secrets vào ignore, chỉ giữ `.example`, viết checklist provision**
- [ ] **Step 2: Chạy pytest docs + verify không track secret thật**
- [ ] **Step 3: Commit cuối**
