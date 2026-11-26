#include <Arduino.h>
#include <Preferences.h>  // seq persistent: reboot khong trung seq cu (chong DUP gia)
#include <WiFi.h>  // macAddress cho node_id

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
static Preferences s_seq_prefs;  // namespace "asthma", key "seq": seq da dung gan nhat
static bool g_max_ok = false;  // MAX30102 fail -> audio-only (vitals_valid=0), khong halt
static bool g_ai_ok = false;   // DSP+TFLM deu ok moi cho showReady
static app_state_t g_prev_state = APP_IDLE;
static unsigned long lastDisplayUpdate = 0;
static const unsigned long DISPLAY_INTERVAL = 500;
static const unsigned long RESULT_HOLD_MS = 5000;   // giu "KET QUA" 5s truoc khi ve IDLE
static unsigned long s_lastResultMs = 0;            // lan cuoi hien ket qua AI  // OLED 2fps: bot chan I2S DMA gay hut mau
static int16_t waveBuf[128];
static float g_blkRmsMax = 0.0f;  // RMS khoi 100ms lon nhat trong 2s (so voi nguong VAD)
static int16_t waveBig[8192];  // ~0.5s de ve song envelope tran man hinh
static int g_waveZero = 0;  // so mau gan 0 trong khung song gan nhat (debug khe song)

static void audioTask(void *arg);  // dinh nghia duoi setup()

static const char *ev_name(ai_event_t e) {
  switch (e) {
    case AI_EV_NORMAL: return "NORMAL";
    case AI_EV_COUGH: return "COUGH";
    case AI_EV_SUSPECTED_WHEEZE: return "SUSPECTED";
    case AI_EV_WHEEZE: return "WHEEZE";
    case AI_EV_UNCERTAIN: return "UNCERTAIN";
    case AI_EV_BAD_AUDIO: return "BAD_AUDIO";
    case AI_EV_INFER_FAIL: return "INFER_FAIL";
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
  // conf = XAC SUAT CUA CHINH LOP DUOC BAO (khong phai max 3 lop nhu ban cu):
  //   NORMAL(1) -> p_normal, COUGH(2) -> p_cough, WHEEZE/SUSPECTED(3,4) -> p_wheeze da Platt
  // Dashboard (dashboard/store.py) hieu conf theo dung nghia nay, ALERT_MIN_CONF=30
  // chi con co y nghia voi event 2 (Ho) khi conf la p_cough.
  float conf;
  switch (e) {
    case AI_EV_COUGH:              conf = g_app->session.last_prob[1]; break;
    case AI_EV_SUSPECTED_WHEEZE:
    case AI_EV_WHEEZE:             conf = g_app->session.last_prob[2]; break;
    default:                       conf = g_app->session.last_prob[0]; break;
  }
  char msg[32];
  snprintf(msg, sizeof(msg), "%s %d%%", ev_name(e), (int)(conf * 100.0f));
  oled_showMessage("KET QUA", msg);
  s_lastResultMs = millis();  // giu man hinh ket qua (khoi vẽ đè IDLE ngay lap tuc)
  Serial.printf("[AI] EV=%s CONF=%.1f%% LAT=%ums ARENA=%u Q=%d D=%d\n",
                ev_name(e), conf * 100.0f,
                (unsigned)ai_tflm_last_latency_ms(),
                (unsigned)ai_tflm_arena_used(),
                secure_queue_count(), secure_queue_dropped());
  // Chi gui packet cho event co y nghia (bo UNCERTAIN/BAD_AUDIO/NONE).
  if (e != AI_EV_NORMAL && e != AI_EV_COUGH &&
      e != AI_EV_SUSPECTED_WHEEZE && e != AI_EV_WHEEZE)
    return;
  Node_Payload_t p;
  memset(&p, 0, sizeof(p));
  p.event = (uint8_t)e;
  p.conf = (uint8_t)(conf * 100.0f);
  {
    uint8_t mac[6];
    WiFi.macAddress(mac);  // node_id cho Gateway dedup multi-node (nam vung ma hoa)
    memcpy(p.rfu, mac, 6);
  }
  if (g_max_ok && max30102_hasFinger() && max30102_getAverageBPM() > 0) {
    p.vitals_valid = 1;
    p.hr = (uint8_t)max30102_getAverageBPM();
    p.spo2 = 0xFFFF;  // driver hien tai chi co HR -> danh dau absent (Gateway bo qua)
  }
  Secure_Packet_t pkt;
  uint32_t seq = g_seq + 1;  // chi commit khi encrypt ok (khong de gap seq vo nghia)
  if (secure_encrypt(&p, seq, SECURE_MSG_EVENT, &pkt) == 0) {
    g_seq = seq;
    s_seq_prefs.putUInt("seq", g_seq);  // event hiem -> ghi NVS truc tiep duoc
    secure_queue_push(&pkt);
  }
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(20);
  delay(1000);
  // 06/11/2026: banner truoc day hard-code "model v8.1 + Platt 0.6883/-1.6924, T 0.1222/0.2480"
  // -> sai hoan toan so voi firmware that (v9, Platt 0.7010/0.2379, T 0.3400/0.4650). In tu macro.
  Serial.printf("ASTHMA AIoT - Patient Node v3.1 (Platt %.4f/%.4f, T_ALERT %.4f T_CONFIRM %.4f)\n",
                (double)AI_PLATT_A, (double)AI_PLATT_B,
                (double)AI_WHEEZE_T_ALERT, (double)AI_WHEEZE_T_CONFIRM);

  pinMode(BTN_CHECK, INPUT_PULLUP);
  pinMode(BTN_MONITOR, INPUT_PULLUP);
  pinMode(BTN_SLEEP, INPUT_PULLUP);

  if (!oled_init()) {
    Serial.println("[ERROR] OLED fail");
    while (true) delay(1000);
  }
  oled_showMessage("ASTHMA AIoT", "Khoi dong...");

  if (!max30102_init()) {
    Serial.println("[WARN] MAX30102 fail -> audio-only (khong vitals)");
    oled_showMessage("NO VITALS", "Chay audio-only");
    g_max_ok = false;
  } else {
    g_max_ok = true;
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
  // Seq don dieu qua reboot: doc NVS (lan dau = 0 -> seq bat dau tu 1).
  s_seq_prefs.begin("asthma", false);
  g_seq = s_seq_prefs.getUInt("seq", 0);
  Serial.printf("[LINK] seq resume=%lu\n", (unsigned long)g_seq);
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
  // ai_dsp_init() bat buoc o day (truoc kia chi lenh serial 'infer' goi,
  // nen CHECK/MONITOR luon BAD_AUDIO do ai_sig_buf NULL).
  bool dsp_ok = (ai_dsp_init() != 0);
  Serial.printf("[DSP] %s\n", dsp_ok ? "OK: buffer PSRAM" : "FAIL: PSRAM malloc (BAD_AUDIO lien tuc)");
  bool tflm_ok = ai_tflm_init();
  if (tflm_ok) {
    // Doi chieu voi docs/release/model_manifest.json (build.model_bytes / build.model_crc32).
    Serial.printf("[TFLM] OK: model %d bytes crc32=%08lx arena %u bytes\n",
                  ai_tflm_model_bytes(), (unsigned long)ai_tflm_model_crc32(),
                  (unsigned)ai_tflm_arena_used());
  } else {
    Serial.printf("[TFLM] FAIL: %s\n", ai_tflm_error());
  }
  // ai_tflm that bai van de stub uniform -> phai hien ro OFFLINE, khong gia vo Ready.
  g_ai_ok = dsp_ok && tflm_ok;
  if (!g_ai_ok) {
    oled_showError("AI OFFLINE");
  }
  wavRecorderSetServer("10.0.1.251", 5005);
  wavRecorderInit();
  Serial.println("[CMD] check | monitor | stop (thay nut bam vat ly)");
  if (g_ai_ok) {
    oled_showReady();
  }  // AI hong: giu banner AI OFFLINE, khong gia vo Ready
  Serial.printf("[SYSTEM] CPU=%uMHz\n", (unsigned)getCpuFrequencyMhz());
  // Drain I2S o core 1: loop core 0 co the bi chan 3.7s luc DSP+AI chay ma
  // audio van duoc hut deu vao ring (DMA chi giu 256ms nen phai hut lien tuc).
  xTaskCreatePinnedToCore(audioTask, "audio", 4096, NULL, 2, NULL, 1);
  delay(1000);
}

// Hut DMA vao ring lien tuc, khong phu thuoc vao viec loop co bi chan hay khong.
static void audioTask(void *arg) {
  (void)arg;
  for (;;) {
    inmp441_update();
    vTaskDelay(pdMS_TO_TICKS(5));  // DMA giu 256ms -> 5ms la du
  }
}

void loop() {
  if (g_max_ok) max30102_update();
  // Khong goi inmp441_update() o day: drain I2S chay trong task core 1
  // (audioTask) de DSP+AI chan loop 3.7s cung khong mat sample nao.

  app_buttons_t btn;
  btn.check = (digitalRead(BTN_CHECK) == LOW);
  btn.monitor = (digitalRead(BTN_MONITOR) == LOW);
  btn.sleep = (digitalRead(BTN_SLEEP) == LOW);
  uint32_t now = millis();

  // Lenh serial thay nut bam vat ly (khoi dau day): check / monitor / stop.
  // Chi 1 tick muc cao la du (edge-trigger nhu nut that).
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd == "check") btn.check = true;
    else if (cmd == "monitor") btn.monitor = true;
    else if (cmd == "stop" || cmd == "sleep") btn.sleep = true;
    else if (cmd.startsWith("vad ")) {
      // Chinh nguong VAD truc tiep de hieu chuan (vd "vad 0.02").
      float t = cmd.substring(4).toFloat();
      if (t > 0.001f && t < 0.5f) {
        g_app->vad.thresh = t;
        Serial.printf("[VAD] thresh=%.3f\n", t);
      } else Serial.println("[VAD] cu phap: vad <0.001..0.5>");
    }
    else if (cmd == "dump") {
      // 06/11/2026: xuat DUNG 5 s PCM ma lan ai_session_run() gan nhat da dung
      // (CHECK -> check_buf, MONITOR -> vad.cap). Truoc day luon xuat vad.cap nen
      // sau CHECK tra ve toan 0. Khong co lan nao -> in loi, khong xuat rac.
      const int16_t *pcm = g_app->last_pcm;
      if (!pcm) {
        Serial.println("[DUMP] none (chua chay CHECK/MONITOR lan nao)");
      } else {
        Serial.printf("[DUMP] prob N=%.4f C=%.4f W=%.4f len=%d\n",
                      g_app->session.last_prob[0], g_app->session.last_prob[1],
                      g_app->session.last_prob[2], AI_TOTAL_SAMPLES);
        Serial.write((const uint8_t *)pcm, (size_t)AI_TOTAL_SAMPLES * sizeof(int16_t));
        Serial.println("\n[DUMP] end");
      }
    }
    else wavRecorderHandleCommand(cmd);
  }
  static unsigned long lastChSync = 0;   // dong bo kenh ESP-NOW theo STA
  static unsigned long lastActiveMs = 0;  // tu-STOP MONITOR sau 30ph khong event

  // Mic LUON BAT (ca IDLE): gate theo ngon tay gay mic bat/tat lien tuc
  // (song dut, mat mau) vi nguong IR khong co hysteresis. Pin sac thi khong
  // can tiet kiem; ngon tay chi dung de hien vitals.
  inmp441_setActive(true);

  int n = 0;
  ai_event_t e = AI_EV_NONE;
  // Nhan nut truoc khi rut mic: session moi phai thay audio MOI (reset cursor
  // truoc khi drain, khong phai sau).
  if ((btn.check || btn.monitor) && g_app->state == APP_IDLE)
    inmp441_blockReset();
  while (n < 12 && inmp441_readBlock(s_blk) == 1600) {
    // RMS khoi 100ms = dung dai luong VAD dem so voi nguong.
    if (g_app->state != APP_IDLE) {
      double s2 = 0;
      for (int i = 0; i < 1600; i++) {
        float x = (float)s_blk[i] * (1.0f / 32768.0f);
        s2 += (double)x * (double)x;
      }
      float br = sqrtf((float)(s2 / 1600.0));
      if (br > g_blkRmsMax) g_blkRmsMax = br;
    }
    unsigned long t0 = micros();
    e = app_state_update(g_app, btn, s_blk, now);
    handle_event(e);
    unsigned long dt = micros() - t0;
    // Do thoi gian 1 khoi 100ms bi chan (DSP+AI): biet audio mat bao lau.
    if (dt > 200000UL) {
      Serial.printf("[TIM] blk_cham=%lums ev=%s\n", dt / 1000UL, ev_name(e));
      // Phan tich xong ma chua ra event: in tien do bo phieu de biet he thong
      // CO nghe va CO chay (2 lan dau luon im theo thiet ke vote3).
      if (e == AI_EV_NONE)
        Serial.printf("[AI] vote=%d/3 N=%.0f%% C=%.0f%% W=%.0f%% (du 3 lan moi chot)\n",
                      (int)g_app->session.n_votes,
                      g_app->session.last_prob[0] * 100.0f,
                      g_app->session.last_prob[1] * 100.0f,
                      g_app->session.last_prob[2] * 100.0f);
    }
    n++;
    btn.check = btn.monitor = false;  // nut da nhan 1 lan trong tick nay
  }
  // VAD vua kich hoat (cap_fill 0 -> >0): biet co vao AI hay khong, tach khoi
  // truong hop AI chay ra NONE (khong in o handle_event).
  {
    static int prevCapFill = 0;
    if (prevCapFill == 0 && g_app->vad.cap_fill > 0)
      Serial.println("[VAD] TRIGGER - bat dau gom 5s");
    prevCapFill = g_app->vad.cap_fill;
  }
  if (n == 0) {
    e = app_state_update(g_app, btn, NULL, now);
    handle_event(e);
  }
  if (g_app->state != g_prev_state) {
    lastActiveMs = now;  // (khai bao static phia duoi) reset timeout tu-STOP khi doi mode
    if (g_app->state == APP_CHECK_REC || g_app->state == APP_MONITOR) {
      show_state(g_app->state);
    } else {
      if (g_ai_ok) {
        // PHAI dung millis() tai cho: `now` duoc lay truoc vong phan tich AI
        // (~10s) nen `now - s_lastResultMs` tran so unsigned -> hold vo hac.
        if (millis() - s_lastResultMs >= RESULT_HOLD_MS)
          oled_showReady();  // ve IDLE (ke ca tu SLEEP): xoa ket qua cu
        // con trong thoi gian giu KET QUA: khong ve de nguoi dung kip doc
      } else {
        oled_showError("AI OFFLINE");
      }
    }
    g_prev_state = g_app->state;
  }

  secure_espnow_poll(now);

  // Log muc mic 2s/lan (ca IDLE de debug song hinh): RMS chuan hoa de so
  // voi nguong VAD; Z = so mau gan 0/128 (khe tu mic neu Z lon luc dang noi).
  static unsigned long lastMicLog = 0;
  if (now - lastMicLog >= 10000UL) {
    lastMicLog = now;
    Serial.printf("[MIC] RMS=%.3f PEAK=%ld OVR=%lu RATE=%lu BLK=%.3f Z=%d/128 (VAD>=%.3f)\n",
                  inmp441_getRMS() / 32768.0f, (long)inmp441_getPeak(),
                  (unsigned long)inmp441_blockOverruns(),
                  (unsigned long)inmp441_getMeasuredRate(), g_blkRmsMax, g_waveZero,
                  (double)g_app->vad.thresh);
    g_blkRmsMax = 0.0f;
  }

  // ESP-NOW chung radio voi STA: reconnect doi kenh AP thi dong bo lai (60s/lan).
  // AP nen co dinh 1 kenh (WIFI_CHANNEL) de link on dinh nhat.
  if (now - lastChSync >= 60000UL) {  // resync ca khi OFFLINE (khoi phuc kenh 1)
    lastChSync = now;
    secure_espnow_resync();
  }

  // Tu STOP sau 30 phut MONITOR khong event: tat mic, tiet kiem pin
  // (nut SLEEP thuc chat la STOP logic, khong phai light-sleep).
  if (e != AI_EV_NONE) lastActiveMs = now;
  if (g_app->state == APP_MONITOR && now - lastActiveMs >= 1800000UL) {
    Serial.println("[APP] MONITOR 30ph khong event -> tu STOP (tat mic)");
    app_ctx_reset(g_app);
    lastActiveMs = now;
  }

  wifi_update();
  blynk_setHealth(g_max_ok ? max30102_getAverageBPM() : 0, g_max_ok && max30102_hasFinger(),
                  inmp441_getRMS(), inmp441_getMeasuredRate());
  blynk_update();

  if (g_app->state == APP_IDLE && millis() - s_lastResultMs >= RESULT_HOLD_MS &&
      millis() - lastDisplayUpdate >= DISPLAY_INTERVAL) {
    lastDisplayUpdate = millis();
    // Ve ca 0.5s (8192 mau, moi cot = peak 64 mau): dot noi nao cung kin
    // ngang man hinh; chi im that moi xep (floor 300 nhu ban goc).
    int waveLen = inmp441_readRaw(waveBig, 8192);
    g_waveZero = 0;
    for (int zi = 0; zi < waveLen; zi += 64) {
      int32_t za = waveBig[zi] < 0 ? -(int32_t)waveBig[zi] : (int32_t)waveBig[zi];
      if (za < 50) g_waveZero++;
    }
    oled_update(g_max_ok ? max30102_getBPM() : 0, g_max_ok ? max30102_getAverageBPM() : 0, g_max_ok ? max30102_getIR() : 0,
                g_max_ok && max30102_hasFinger(),
                inmp441_getRMS(), inmp441_getPeak(), inmp441_getMeasuredRate(),
                waveBig, waveLen,
                wifi_isConnected(),
                blynk_isConnected(), blynk_getWindowRemainingSec(),
                blynk_isWindowValidSoFar());
  }
  wavRecorderUpdate();
}
