# Plan 2/4 — Patient Node Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the single-node firmware into the spec's Patient Node: CHECK/MONITOR/SLEEP state machine, QAT-INT8 on-device inference, AES-128-GCM ESP-NOW link with offline queue.

**Architecture:** Keep every proven driver untouched (INMP441, MAX30102, OLED, DSP/VAD/decision headers); add a small state machine on top, an INT8 inference path next to the float path, and a new `secure_link` module (packet structs + mbedTLS AES-GCM + ESP-NOW + pending queue). Host-testable logic stays in header-only code verified with `g++ -Werror`.

**Tech Stack:** Arduino-ESP32 (esp32-s3-devkitc-1, qio_opi, PSRAM 8MB), ESP-NOW, mbedTLS AES-128-GCM (built into Arduino core), TFLite Micro (tflite-micro), host tests with g++.

**Spec:** `docs/superpowers/specs/2026-10-11-fullclone-aiot-parity-design.md` (sections 3-5, 7)

## Global Constraints

- No git in this workspace: plan steps that say "commit" mean "append result line to `.superpowers/sdd/2026-10-11-qat-int8/progress.md`".
- Local Python for any tooling is always `report_build/.venv/bin/python`.
- DSP contract frozen: 16 kHz / 5 s / 80000 samples, Butterworth BP 100-2000 Hz order 5 SOS, pre-emphasis 0.97, Mel 64x129 (N_FFT 1024, hop 625, Hann periodic, Slaney, top_db 80, center reflect-pad), global min-max from TRAIN stats (-80, 0).
- QAT model facts (measured from file, do not guess): in INT8 `[1,64,129,1]` scale 0.0039216 zp -128; out INT8 `[1,3]` scale 0.00390625 zp -128; ops CONV_2D, DEPTHWISE_CONV_2D, MAX_POOL_2D, MEAN, FULLY_CONNECTED, SOFTMAX, MUL, ADD. Resolver must contain at least these plus Reshape, Quantize, Dequantize.
- Pins frozen: INMP441 I2S SCK GPIO14 / WS GPIO15 / SD GPIO16; MAX30102+OLED shared I2C SDA GPIO8 / SCL GPIO7 (OLED 0x3C, MAX INT GPIO9); buttons CHECK GPIO4 / MONITOR GPIO5 / SLEEP GPIO6 (active-low, 50 ms debounce).
- Decision policy frozen: argmax default; `p>=t_confirm` → WHEEZE (only if t_confirm exists); debounce 2/3 `p>=t_alert` → SUSPECTED; max<0.4 → UNCERTAIN; quality fail → BAD_AUDIO; 30 s cooldown.
- Raw PCM never leaves the node in normal operation. Wrong-tag packets are dropped, never processed.
- Research prototype only: outputs are ASTHMA_LIKE / NON_ASTHMA suggestions, never diagnoses.

## Review Focus

- Button bounce or long-press during MONITOR must cause exactly one state transition — expect the state test to inject 200 ms of chatter and see one transition.
- SLEEP pressed mid-capture must abort cleanly — expect VAD/session/queue reset and no partial packet sent.
- Queue full while offline must drop oldest with a counter, never overwrite newest or corrupt memory — expect the host test to overflow by 3 and read back the newest 8 in order.
- Packet with wrong AES tag must be dropped without touching state or sequence tracking — expect the host test to feed a bit-flipped packet and see no state change.
- Near-silence amplified by peak-normalize must yield BAD_AUDIO, never a confident WHEEZE — expect the DSP test on digital silence to return AI_Q_FAIL.

## File structure

- Modify `Train_last/esp32_headers/ai_config.h` — v3.0: `AI_USE_FLOAT_MODEL 0`, QAT scales above, thresholds from the Colab run (Task 1).
- Modify `ASTHMA_AIOT/firmware/main/ai_tflm.h` + `ai_tflm.cpp` — add INT8 path (`ai_tflm_init` checks `kTfLiteInt8`, `ai_tflm_int8_real` with dequant + temperature + renorm, single-softmax discipline). Float path stays under `#if AI_USE_FLOAT_MODEL`.
- Create `ASTHMA_AIOT/firmware/main/app_state.h` — `app_state_t` enum + `app_state_update(btn events, mic blocks)` pure logic (no Arduino calls inside; time passed in as ms). Owns CHECK 5 s accumulation (50 x 1600-sample blocks), MONITOR VAD feeding + 3-vote loop, SLEEP preempt, cooldown.
- Create `ASTHMA_AIOT/firmware/main/secure_link.h` + `secure_link.cpp` — `Node_Payload_t` (16 B), `Secure_Packet_t` (56 B, `static_assert`), pack/encrypt (mbedTLS AES-128-GCM), sequence + retry (3x) + 8-deep pending queue (drop-oldest + counter), tag-verify + dedup on receive. Cipher behind `secure_crypt()` so host tests compile with `-DSECURE_TEST_XOR`.
- Modify `ASTHMA_AIOT/firmware/main/main.ino` — wire buttons + state machine + OLED screens per state; keep WAV-stream/Blynk code intact but bypassed when a session is active.
- Create `ASTHMA_AIOT/tools/dsp_parity/test_state.cpp` — host test for state machine (g++ -Werror, no Arduino headers).
- Create `ASTHMA_AIOT/tools/dsp_parity/test_secure.cpp` — host test for packet/queue/dedup with `-DSECURE_TEST_XOR`.
- Modify `Train_last/esp32_headers/Asthma_Model.h` — already QAT INT8 from Plan 1, verified by Task 2, do not regenerate.

## Interfaces

- Task 2 produces: `AI_INPUT_SCALE/OUTPUT_SCALE/ZERO_POINT` values in `ai_config.h`; `ai_tflm_int8_invoke(const int8_t*, float*)` behavior (dequant + temperature + renorm, uniform on failure).
- Task 3 produces: `app_state_update()` + `ai_event_t` from `ai_infer.h`; Task 5 consumes events to build `Node_Payload_t`.
- Task 4 produces: `secure_encrypt/secure_decrypt/secure_queue_*` + `Secure_Packet_t` layout; Task 5 consumes them for ESP-NOW send.
- Task 5 produces: `secure_espnow_send()` + pending-queue status for OLED; Task 6 consumes both.

### Task 1: Ingest Colab run thresholds into ai_config.h

**Files:**
- Reads (user provides from Colab `Model_Output/`): `wheeze_threshold.json`, `temperature.json`
- Modify: `Train_last/esp32_headers/ai_config.h:32-44`
- Test: `tests/test_qat_guards.py` (extend: new `test_ai_config_thresholds` reading the header defines)

**Interfaces:**
- Consumes: nothing.
- Produces: `AI_WHEEZE_T_ALERT`, `AI_WHEEZE_T_CONFIRM` (or `-1` + comment when the run has no confirm level), `AI_TEMPERATURE` float literals matching the run files to 3 decimals.

- [ ] **Step 1: Write the failing test (append to tests/test_qat_guards.py)**

```python
def test_ai_config_thresholds():
    import re
    src = open("Train_last/esp32_headers/ai_config.h").read()
    def num(name):
        m = re.search(r"#define\s+" + name + r"\s+([0-9.\-e]+)f?", src)
        assert m, name
        return float(m.group(1))
    assert num("AI_USE_FLOAT_MODEL") == 0
    assert abs(num("AI_INPUT_SCALE") - 0.0039216) < 1e-6
    assert num("AI_INPUT_ZERO_POINT") == -128
    assert abs(num("AI_OUTPUT_SCALE") - 0.00390625) < 1e-7
    assert num("AI_OUTPUT_ZERO_POINT") == -128
    # thresholds below are filled from the Colab run files in the next step
    assert abs(num("AI_WHEEZE_T_ALERT") - 0.05) < 1e-6
```

- [ ] **Step 2: Run test to verify it fails**

Run: `report_build/.venv/bin/python -m pytest tests/test_qat_guards.py::test_ai_config_thresholds -v`
Expected: FAIL (header still has `AI_USE_FLOAT_MODEL 1` and old scales).

- [ ] **Step 3: Ask the user for the two Colab files, then write minimal ai_config.h v3.0**

Ask the user to paste `wheeze_threshold.json` (`t_alert`, `t_confirm` which may be null) and `temperature.json` (`temperature`). Then set:
```c
// v3.0: QAT INT8 (89.4%, delta 0.71%, Wheeze R 60.3%). Scales measured from the .tflite.
#ifndef AI_USE_FLOAT_MODEL
#define AI_USE_FLOAT_MODEL       0
#endif
#define AI_INPUT_SCALE         0.0039216f
#define AI_INPUT_ZERO_POINT    -128
#define AI_OUTPUT_SCALE        0.00390625f
#define AI_OUTPUT_ZERO_POINT   -128
#define AI_WHEEZE_T_ALERT        <t_alert>f
#define AI_WHEEZE_T_CONFIRM      <t_confirm or -1.0f with comment "run has no confirm level">f
#define AI_TEMPERATURE           <temperature>f
```
Keep `AI_UNCERTAIN_THR 0.40f`, `AI_DEBOUNCE_K 2`, `AI_DEBOUNCE_N 3`, `AI_COOLDOWN_SEC 30` unchanged. Fix the test's `0.05` expectation to the real `t_alert` from the files.

- [ ] **Step 4: Run test to verify it passes**

Run: `report_build/.venv/bin/python -m pytest tests/test_qat_guards.py -v`
Expected: PASS all.

- [ ] **Step 5: Record (no git in workspace)**

Append to `.superpowers/sdd/2026-10-11-qat-int8/progress.md`: `Plan2 Task 1: complete (ai_config.h v3.0, t_alert=X t_confirm=Y T=Z)`.

### Task 2: TFLM INT8 inference path

**Files:**
- Modify: `ASTHMA_AIOT/firmware/main/ai_tflm.h`, `ai_tflm.cpp`
- Test: host `g++` compile check of the dequant math via `ASTHMA_AIOT/tools/dsp_parity/test_session.cpp` (extend with INT8 round-trip case below)

**Interfaces:**
- Consumes: scales from Task 1.
- Produces: working `ai_tflm_invoke` INT8 path (set by init on success, uniform stub otherwise); `ai_tflm_last_latency_ms()` + `arena_used_bytes()` printed at boot.

- [ ] **Step 1: Write the failing test (append case to test_session.cpp, rebuild, run)**

Add a case that builds a fake INT8 tensor round-trip: quantize probs `{0.1, 0.2, 0.7}` with out scale/zp, dequantize with the exact formula the firmware will use, apply temperature `T`, renormalize, assert argmax stays 2 and values match Python `test_ai_model.py` computation to 1e-5. Build with existing README command (`g++ -Werror ... -lm`).
Expected: FAIL (formula function does not exist in a host-compilable header yet).

- [ ] **Step 2: Implement**

In `ai_tflm.cpp` add `ai_tflm_int8_real(const int8_t *in, float *prob_out)`: copy 64*129 int8 to input tensor, `Invoke()`, dequantize each of 3 outputs `(v - zp) * scale`, clip to `[0,1]`, renormalize, then temperature `powf(v, 1/T)` + renormalize (exactly one softmax total — the model's own). Move the shared temperature+renorm block into a `static` helper used by both float and int8 paths. Update `ai_tflm_init` to accept `kTfLiteInt8` IO (keep float check under `#if AI_USE_FLOAT_MODEL`), extend resolver with `AddQuantize()`, `AddDequantize()`, keep `AddReshape()`, keep arena 1400 KB PSRAM, print `arena_used_bytes()`.

- [ ] **Step 3: Run host test + full session suite**

Run: host test binary from README in `ASTHMA_AIOT/tools/dsp_parity/`
Expected: PASS all, no warnings (`-Werror`).

- [ ] **Step 4: Compile-check firmware (no upload)**

Run: `pio run -e esp32dev` in `ASTHMA_AIOT/firmware/` (platformio.ini `src_dir = main`)
Expected: SUCCESS, RAM/Flash within S3 budget.

- [ ] **Step 5: Record in ledger.**

### Task 3: CHECK/MONITOR/SLEEP state machine

**Files:**
- Create: `ASTHMA_AIOT/firmware/main/app_state.h` (pure logic, includes `ai_vad.h`/`ai_infer.h` only)
- Create: `ASTHMA_AIOT/tools/dsp_parity/test_state.cpp`
- Test: `g++ -Werror test_state.cpp -o test_state -lm && ./test_state`

**Interfaces:**
- Consumes: `ai_event_t`, `ai_session_run` from `ai_infer.h`.
- Produces: `app_state_t` + `app_state_update()` used by Task 6 wiring.

- [ ] **Step 1: Write the failing test**

```cpp
// test_state.cpp: stub mic that yields 50 silent blocks then 50 loud blocks;
// stub buttons with 200 ms chatter on MONITOR press.
// Expect: CHECK press -> 50 blocks -> exactly one ai_session_run call;
// MONITOR press (with chatter) -> exactly one IDLE->MONITOR transition;
// SLEEP mid-capture -> state IDLE, vad/session reset, zero packets queued.
int main() { /* ... */ return failures; }
```
Expected: FAIL (app_state.h missing).

- [ ] **Step 2: Implement `app_state.h`**

States `APP_IDLE/APP_CHECK_REC/APP_CHECK_RUN/APP_MONITOR/APP_SLEEP` (SLEEP momentary → back IDLE after shutdown). Button struct `{bool check, monitor, sleep}` sampled per loop with 50 ms debounce timestamps passed in. CHECK accumulates 50 x 1600-sample blocks then calls `ai_session_run` once. MONITOR feeds each block to `ai_vad_feed`; on capture-ready runs `ai_session_run`, keeps 3-vote loop in `ai_session_t`, applies cooldown. SLEEP from any state resets vad/session/queue cursors. No Arduino includes; time as `uint32_t now_ms` param.

- [ ] **Step 3: Run host test**

Run: `g++ -Werror test_state.cpp -o test_state -lm && ./test_state` in `ASTHMA_AIOT/tools/dsp_parity/`
Expected: PASS, exit 0.

- [ ] **Step 4: Record in ledger.**

### Task 4: Secure packet + queue (host-testable core)

**Files:**
- Create: `ASTHMA_AIOT/firmware/main/secure_link.h`, `secure_link.cpp`
- Create: `ASTHMA_AIOT/tools/dsp_parity/test_secure.cpp`
- Test: `g++ -Werror -DSECURE_TEST_XOR test_secure.cpp secure_link.cpp -o test_secure -lm && ./test_secure` (secure_link.cpp must compile for host when `SECURE_TEST_XOR` skips mbedtls/Arduino includes)

**Interfaces:**
- Consumes: `ai_event_t` + confidence + vitals (Task 6 packs them).
- Produces: `Secure_Packet_t` (56 B), `secure_encrypt/decrypt/queue_push/queue_pop/queue_count/dedup_check`.

- [ ] **Step 1: Write the failing test**

```cpp
// Round-trip: pack event WHEEZE conf 0.87 vitals valid -> encrypt -> decrypt -> fields equal.
// Tamper: flip one ciphertext byte -> decrypt fails, state/seq untouched.
// Queue: push 11 with XOR cipher -> pop order is newest 8, drop counter == 3.
// Dedup: same seq twice -> second flagged duplicate.
int main() { /* ... */ return failures; }
```
Expected: FAIL (secure_link.* missing).

- [ ] **Step 2: Implement**

```c
#define SECURE_MAGIC0 0xA5
#define SECURE_MAGIC1 0x5A
#define SECURE_VERSION 1
typedef struct { uint8_t event; uint8_t conf; uint8_t vitals_valid; uint8_t hr; uint16_t spo2; uint8_t rfu[10]; } Node_Payload_t; // 16 B
typedef struct { uint8_t magic0, magic1, ver, msg_type; uint32_t seq; uint8_t nonce[12]; uint8_t ct[16]; uint8_t tag[16]; uint8_t rfu[4]; } Secure_Packet_t; // 56 B
static_assert(sizeof(Secure_Packet_t) == 56, "packet must be 56 B");
```
`secure_crypt()` uses mbedTLS `mbedtls_gcm_crypt_and_tag` / `mbedtls_gcm_auth_decrypt` with key from `config/secrets.h` (`SECURE_PSK_16`, documented `#warning` to replace per device); under `SECURE_TEST_XOR` use XOR-with-key stream instead (host only, never shipped). Nonce = seq + boot random (esp_random on device, counter on host). Queue: 8 slots, drop-oldest + `dropped` counter. Dedup: remember last 16 seqs.

- [ ] **Step 3: Run host test**

Expected: PASS, exit 0, no warnings.

- [ ] **Step 4: Record in ledger.**

### Task 5: ESP-NOW transport + retry

**Files:**
- Modify: `ASTHMA_AIOT/firmware/main/secure_link.cpp` (add `secure_espnow_*` under `#ifndef SECURE_TEST_XOR`)
- Modify: `ASTHMA_AIOT/firmware/main/config/secrets.h` (add `GATEWAY_MAC[6]`, `SECURE_PSK_16`, `WIFI_CHANNEL`)
- Test: `pio run -e esp32dev` compile check (no upload); host test from Task 4 still green.

**Interfaces:**
- Consumes: Task 4 packet/queue API.
- Produces: `secure_espnow_init/send/poll` + queue-depth status for OLED/Task 6.

- [ ] **Step 1: Write the compile test**

Run: `pio run -e esp32dev` in `ASTHMA_AIOT/firmware/`
Expected: FAIL (undefined `secure_espnow_*` referenced nowhere yet — instead assert presence: `grep -c secure_espnow_init secure_link.cpp` returns 0; record as RED).

- [ ] **Step 2: Implement**

`secure_espnow_init()`: WiFi.mode(WIFI_STA), `esp_now_init`, register send/recv callbacks, add Gateway peer (MAC from secrets.h, channel fixed, no encryption at ESP-NOW layer — AES-GCM already protects payload). `secure_espnow_send()`: pop oldest pending, `esp_now_send`, on `ESP_NOW_SEND_SUCCESS` mark acked and advance; on fail keep for retry (max 3, then drop + counter). `secure_espnow_poll()`: called each loop, retries due items, ages timeouts (250 ms). Receive callback: tag-verify + dedup + handle Gateway Response (ACK/NACK → release matching seq).

- [ ] **Step 3: Compile + host regression**

Run both `pio run -e esp32dev` (SUCCESS) and Task 4 host test (still PASS).

- [ ] **Step 4: Record in ledger.**

### Task 6: main.ino wiring + device test procedures

**Files:**
- Modify: `ASTHMA_AIOT/firmware/main/main.ino`
- Test: `pio run` SUCCESS + three device procedures below (user runs on hardware, reports serial logs).

**Interfaces:**
- Consumes: Tasks 2-5.
- Produces: working Patient Node firmware + test evidence.

- [ ] **Step 1: Write the procedures (this is the test)**

DEV-01 CHECK: press CHECK → 5 s record → OLED shows event + confidence → serial prints `EV=<n> CONF=<p> LAT=<ms> ARENA=<b>`. PASS if latency < 3000 ms and event matches a clap test (COUGH/SUSPECTED, never UNCERTAIN on loud clap).
DEV-02 MONITOR: press MONITOR → 3 hand claps spaced 2 s → exactly one SUSPECTED/COUGH event (vote3 + cooldown suppresses extras). Press SLEEP mid-capture → immediate IDLE, no packet.
DEV-03 LINK (needs 2nd board or Gateway from Plan 3): unplug Gateway → press CHECK → queue depth 1 → OLED shows `Q:1` → power Gateway → queue drains to 0, serial shows `ACK seq=<n>`.

- [ ] **Step 2: Implement wiring**

Buttons GPIO4/5/6 `pinMode INPUT_PULLUP`, sample each loop, feed `app_state_update`. OLED screens: IDLE (ready + WiFi/ESP-NOW status), CHECK_REC (progress bar), RESULT (event + conf + vitals), MONITOR (VAD level + vote dots), queue depth line. Keep `wavRecorder*` + Blynk calls intact but skipped while `app_state != APP_IDLE` (dev tool, removed in production later). Print `ai_tflm_last_latency_ms()` + `arena_used_bytes()` at boot and per inference.

- [ ] **Step 3: Compile**

Run: `pio run -e esp32dev` → SUCCESS.

- [ ] **Step 4: Record in ledger + hand DEV-01..03 to user.**

## Plans 3-4 (queued after Plan 2 ships)

- Plan 3: Gateway firmware + MQTT (new `ASTHMA_AIOT/firmware/gateway/*`, AES verify/ACK, env tasks, uplink).
- Plan 4: Qt6 dashboard + E2E + Docs_NCKH.
