#include <Arduino.h>

#include "ai_tflm.h"
#include "app_state.h"
#include "secure_link.h"
#include "cloud/blynk_manager.h"
#include "network/wifi_manager.h"
#include "sensors/inmp441_sensor.h"
#include "sensors/max30102_sensor.h"
#include "sensors/oled_display.h"
#include "wav_recorder.h"
#include "config/secrets.h"

#define BTN_CHECK 4
#define BTN_MONITOR 5
#define BTN_SLEEP 6

static app_ctx_t *g_app = nullptr;
static int16_t *g_check_ram = nullptr;
static int16_t s_blk[1600];
static uint32_t g_seq = 0;
static app_state_t g_prev_state = APP_IDLE;
static unsigned long lastDisplayUpdate = 0;
static const unsigned long DISPLAY_INTERVAL = 200;
static int16_t waveBuf[128];

static const char *ev_name(ai_event_t e) {
  switch (e) {
    case AI_EV_NORMAL: return "NORMAL";
    case AI_EV_COUGH: return "COUGH";
    case AI_EV_SUSPECTED_WHEEZE: return "SUSPECTED";
    case AI_EV_WHEEZE: return "WHEEZE";
    case AI_EV_UNCERTAIN: return "UNCERTAIN";
    case AI_EV_BAD_AUDIO: return "BAD_AUDIO";
    default: return "-";
  }
}

static void show_state(app_state_t st) {
  switch (st) {
    case APP_CHECK_REC: oled_showMessage("CHECK", "Dang thu 5s..."); break;
    case APP_MONITOR: oled_showMessage("MONITOR", "Dang nghe..."); break;
    default: break;
  }
}

static void handle_event(ai_event_t e) {
  if (e == AI_EV_NONE) return;
  float mx = g_app->session.last_prob[0];
  if (g_app->session.last_prob[1] > mx) mx = g_app->session.last_prob[1];
  if (g_app->session.last_prob[2] > mx) mx = g_app->session.last_prob[2];
  char msg[32];
  snprintf(msg, sizeof(msg), "%s %d%%", ev_name(e), (int)(mx * 100.0f));
  oled_showMessage("KET QUA", msg);
  Serial.printf("[AI] EV=%s CONF=%.1f%% LAT=%ums ARENA=%u Q=%d\n",
                ev_name(e), mx * 100.0f,
                (unsigned)ai_tflm_last_latency_ms(),
                (unsigned)ai_tflm_arena_used(),
                secure_queue_count());
  // Chi gui packet cho event co y nghia (bo UNCERTAIN/BAD_AUDIO/NONE).
  if (e != AI_EV_NORMAL && e != AI_EV_COUGH &&
      e != AI_EV_SUSPECTED_WHEEZE && e != AI_EV_WHEEZE)
    return;
  Node_Payload_t p;
  memset(&p, 0, sizeof(p));
  p.event = (uint8_t)e;
  p.conf = (uint8_t)(mx * 100.0f);
  if (max30102_hasFinger() && max30102_getAverageBPM() > 0) {
    p.vitals_valid = 1;
    p.hr = (uint8_t)max30102_getAverageBPM();
    p.spo2 = 0xFFFF;  // driver hien tai chi co HR -> danh dau absent (Gateway bo qua)
  }
  Secure_Packet_t pkt;
  uint32_t seq = g_seq + 1;  // chi commit khi encrypt ok (khong de gap seq vo nghia)
  if (secure_encrypt(&p, seq, SECURE_MSG_EVENT, &pkt) == 0) {
    g_seq = seq;
    secure_queue_push(&pkt);
  }
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(20);
  delay(1000);
  Serial.println("ASTHMA AIoT - Patient Node v3 (INT8 + secure link)");

  pinMode(BTN_CHECK, INPUT_PULLUP);
  pinMode(BTN_MONITOR, INPUT_PULLUP);
  pinMode(BTN_SLEEP, INPUT_PULLUP);

  if (!oled_init()) {
    Serial.println("[ERROR] OLED fail");
    while (true) delay(1000);
  }
  oled_showMessage("ASTHMA AIoT", "Khoi dong...");

  if (!max30102_init()) {
    Serial.println("[ERROR] MAX30102 fail");
    oled_showError("MAX30102 ERROR");
    while (true) delay(1000);
  }
  if (!inmp441_init()) {
    Serial.println("[ERROR] INMP441 fail");
    oled_showError("INMP441 ERROR");
    while (true) delay(1000);
  }

  bool wifiOk = wifi_init();
  blynk_init();

  // AES key + ESP-NOW (khong chan boot neu Gateway chua co).
  static const uint8_t PSK[16] = SECURE_PSK_16;
  secure_init(PSK);
  secure_queue_clear();
  g_seq = (uint32_t)esp_random();  // seq khac nhau moi boot (chong trung seq cu)
  int esprc = secure_espnow_init();
  Serial.printf("[LINK] ESP-NOW %s\n", esprc == 0 ? "OK" : "FAIL (offline mode)");

  // RAM session trong PSRAM (check_buf 160KB + ctx).
  g_check_ram = (int16_t *)heap_caps_malloc(80000u * sizeof(int16_t),
                                            MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  g_app = (app_ctx_t *)heap_caps_malloc(sizeof(app_ctx_t),
                                        MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (!g_check_ram || !g_app) {
    Serial.println("[ERROR] PSRAM malloc fail");
    oled_showError("PSRAM ERROR");
    while (true) delay(1000);
  }
  app_ctx_init(g_app, g_check_ram);
  g_prev_state = APP_IDLE;

  Serial.printf("[SYSTEM] Heap: %u WiFi: %s\n",
                (unsigned)ESP.getFreeHeap(), wifiOk ? "OK" : "OFFLINE");
  if (ai_tflm_init()) {
    Serial.printf("[TFLM] OK: arena %u bytes\n", (unsigned)ai_tflm_arena_used());
  } else {
    Serial.printf("[TFLM] FAIL: %s\n", ai_tflm_error());
    oled_showError("AI OFFLINE");  // stub uniform chay am: hien ro, khong gia vo Ready
  }
  wavRecorderSetServer("10.0.3.211", 5005);
  wavRecorderInit();
  oled_showReady();
  delay(1000);
}

void loop() {
  max30102_update();
  inmp441_update();

  app_buttons_t btn;
  btn.check = (digitalRead(BTN_CHECK) == LOW);
  btn.monitor = (digitalRead(BTN_MONITOR) == LOW);
  btn.sleep = (digitalRead(BTN_SLEEP) == LOW);
  uint32_t now = millis();

  // Mic luon bat khi session chay (bo gate finger luc do).
  inmp441_setActive(g_app->state != APP_IDLE ? true : max30102_hasFinger());

  int n = 0;
  ai_event_t e = AI_EV_NONE;
  // Nhan nut truoc khi rut mic: session moi phai thay audio MOI (reset cursor
  // truoc khi drain, khong phai sau).
  if ((btn.check || btn.monitor) && g_app->state == APP_IDLE)
    inmp441_blockReset();
  while (n < 12 && inmp441_readBlock(s_blk) == 1600) {
    e = app_state_update(g_app, btn, s_blk, now);
    handle_event(e);
    n++;
    btn.check = btn.monitor = false;  // nut da nhan 1 lan trong tick nay
  }
  if (n == 0) {
    e = app_state_update(g_app, btn, NULL, now);
    handle_event(e);
  }
  if (g_app->state != g_prev_state) {
    if (g_app->state == APP_CHECK_REC || g_app->state == APP_MONITOR) {
      show_state(g_app->state);
    } else {
      oled_showReady();  // ve IDLE (ke ca tu SLEEP): xoa ket qua cu
    }
    g_prev_state = g_app->state;
  }

  secure_espnow_poll(now);

  wifi_update();
  blynk_setHealth(max30102_getAverageBPM(), max30102_hasFinger(),
                  inmp441_getRMS(), inmp441_getMeasuredRate());
  blynk_update();

  if (g_app->state == APP_IDLE && millis() - lastDisplayUpdate >= DISPLAY_INTERVAL) {
    lastDisplayUpdate = millis();
    int waveLen = inmp441_readRaw(waveBuf, 128);
    oled_update(max30102_getBPM(), max30102_getAverageBPM(), max30102_getIR(),
                max30102_hasFinger(),
                inmp441_getRMS(), inmp441_getPeak(), inmp441_getMeasuredRate(),
                waveBuf, waveLen,
                wifi_isConnected(),
                blynk_isConnected(), blynk_getWindowRemainingSec(),
                blynk_isWindowValidSoFar());
  }
  wavRecorderUpdate();

  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    wavRecorderHandleCommand(cmd);
  }
}
