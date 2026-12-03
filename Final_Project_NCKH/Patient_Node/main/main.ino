#include <Arduino.h>
#include <Preferences.h>  // seq persistent: reboot khong trung seq cu (chong DUP gia)
#include <WiFi.h>  // macAddress cho node_id
#include <esp_sleep.h>
#include <driver/gpio.h>

#include "node_features.h"
#include "ai_config.h"   // Platt + nguong: in ra log phai la so THAT dang chay
#include "ai_tflm.h"
#include "ai_gate_diag.h"  // chan doan gatewhy
#include "app_state.h"
#include "secure_link.h"
#if NODE_ENABLE_BLYNK
#include "cloud/blynk_manager.h"
#endif
#if NODE_ENABLE_FIREBASE
#include "cloud/firebase_auth.h"
#include "cloud/firebase_uploader.h"
#endif
#if NODE_NEED_WIFI_STA
#include "network/wifi_manager.h"
#endif
#if NODE_ENABLE_BLE_PROV
#include "network/ble_provision.h"
#endif
#include "auto_listen.h"
#include "env_alert.h"
#include "sensors/analog_sensors.h"
#include "sensors/bme280_sensor.h"
#include "sensors/inmp441_sensor.h"
#include "sensors/max30102_sensor.h"
#include "sensors/oled_display.h"
#if NODE_ENABLE_WAV_RECORDER
#include "wav_recorder.h"
#endif
#include "config/secrets.h"

#define BTN_CHECK 4
#define BTN_MONITOR 5
#define BTN_SLEEP 6
// Nut BOOT co san tren board ESP32-S3 (GPIO0, da co dien tro keo len). Dung thay
// khi chua gan 3 nut ngoai: nhan nhanh = CHECK/STOP, giu 1-3s = MONITOR, giu >=3s = ghep noi.
#define BTN_BOOT 0
#define BOOT_MONITOR_HOLD_MS 1000UL

static app_ctx_t *g_app = nullptr;
static int16_t *g_check_ram = nullptr;
static int16_t s_blk[1600];
static uint32_t g_seq = 0;
static Preferences s_seq_prefs;  // namespace "asthma", key "seq": seq da dung gan nhat
static bool g_max_ok = false;  // MAX30102 fail -> audio-only (vitals_valid=0), khong halt
static bool g_bme_ok = false;  // BME280 luc khoi dong (sau do bme280_update tu do lai)
static bool g_ai_ok = false;   // DSP+TFLM deu ok moi cho showReady
static bool g_quietSerial = false;  // "quietserial": tat log nen lien tuc de doc/chup Serial
static app_state_t g_prev_state = APP_IDLE;
static int g_prevWin = -1;   // so cua so CHECK da ve OLED (tien trinh)
static unsigned long lastDisplayUpdate = 0;
static const unsigned long DISPLAY_INTERVAL = 500;  // OLED 2fps: bot chan I2S DMA gay hut mau
static const unsigned long RESULT_HOLD_MS = 5000;   // giu "KET QUA" 5s truoc khi ve IDLE
static unsigned long s_lastResultMs = 0;            // lan cuoi hien ket qua AI
static float g_blkRmsMax = 0.0f;  // RMS khoi 100ms lon nhat trong 2s (so voi nguong VAD)
static int16_t *waveBig = nullptr;  // ~0.5s (16KB PSRAM) de ve song envelope tran man hinh

// Thong ke 1 phien MONITOR -> 1 ban tom tat len Firestore khi dung phien.
static struct {
  bool active;
  uint32_t start_ms;
  uint16_t n_normal, n_cough, n_suspected, n_wheeze, n_bad;
} s_mon = {false, 0, 0, 0, 0, 0, 0};
static const char *g_lastResult = "-";  // ket qua AI gan nhat (OLED/Blynk)
static float g_lastPw = 0.0f;

// Giam sat moi truong (BME280 + bui GP2Y) + pin: canh bao ngay khi bat loi, bao cao dinh ky.
static env_monitor_t s_envmon;
static env_batlow_t s_batlow;
static env_eval_t s_envLast;  // ket qua danh gia gan nhat (lenh "env")
static const uint32_t ENV_FIRST_STEP_MS = 90000UL;  // cho bui (1 phut khoi dong) + BME on dinh

#define PAIR_HOLD_MS 3000UL       // giu SLEEP 3s o IDLE -> che do ghep noi app
#define RESET_HOLD_MS 10000UL     // giu SLEEP 10s o IDLE -> factory reset (WiFi/lien ket/Blynk)
#define PAIR_TIMEOUT_MS 180000UL  // che do ghep noi tu tat sau 3 phut

// Nghe tu dong: rang 60 s khong ai bam nut thi tu vao MONITOR (nghe lien tuc), cu 10 phut
// tu do them 1 lan CHECK 10 s (bat tieng thuong nho hon nguong VAD). Chi bao nguoi dung khi
// auto_listen.h xac nhan lap lai. Bam nut bat ky -> nhuong cho nguoi dung ngay.
#define AUTO_RESUME_MS 60000UL
#define AUTO_CHECK_EVERY_MS 600000UL
#define AUTO_SUMMARY_EVERY_MS 7200000UL  // 2 gio nghe -> 1 ban tong ket
static struct {
  bool enabled;       // NVS "autoen" (lenh "auto on|off"), mac dinh TAT
  bool running;
  uint32_t resume_ms, next_check_ms, tick_ms, listen_ms;
  uint16_t n_normal, n_cough, n_suspected, n_wheeze, n_bad;
} s_auto = {false, false, 0, 0, 0, 0, 0, 0, 0, 0, 0};
static al_state_t s_al;

static void audioTask(void *arg);  // dinh nghia duoi setup()
static bool pairing_active(void);  // dinh nghia o phan ghep noi

// PlatformIO ghep .ino thanh 1 file roi tu sinh prototype truoc moi dinh nghia:
// khai bao truoc o day de ai_gate_diag_t luon co truoc khi prototype can toi.
static void ai_gatewhy_run(void);

// gatewhy: in chan doan tren check_buf (lan CHECK gan nhat) + chay lai DSP+model de
// tach ro "may nghe thay gi" va "model cham bao nhieu".
static void ai_gatewhy_run(void) {
    if (!g_app || !g_app->diag_buf) {
        Serial.println("[GATEWHY] khong co buffer chan doan (PSRAM loi)");
        return;
    }
    if (g_app->diag_fill < AI_TOTAL_SAMPLES) {
        Serial.printf("[GATEWHY] CHUA_CO_DU_LIEU fill=%d/%d mau - hay bam CHECK truoc\n",
                      (int)g_app->diag_fill, (int)AI_TOTAL_SAMPLES);
        return;
    }
    // Doc ban sao cua so DAU (5s) cua lan CHECK gan nhat: check_buf goc da bi
    // nhay con tro check_fill sau khi CHECK xong nen khong dung lai duoc.
    const int16_t *pcm = g_app->diag_buf;
    ai_gate_diag_t d;
    ai_gate_diag(pcm, AI_TOTAL_SAMPLES, &d);

    // Chay lai DUNG chuoi san xuat (gate + normalize + DSP) tren buffer nay.
    // PSRAM (33KB): de trong DRAM lam RAM 49.8% -> 59.9%, sat nguong an toan.
    // Cap phat MOT LAN roi giu lai (khong free) - lenh chan doan, khong chay trong vong lap.
    static float (*mel_g)[129] = NULL;
    if (!mel_g) {
        mel_g = (float(*)[129])heap_caps_malloc(sizeof(float) * AI_N_MELS * 129,
                                                MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
        if (!mel_g) {
            Serial.println("[GATEWHY] PSRAM malloc fail");
            return;
        }
    }
    ai_quality_t q = ai_process_pcm16(pcm, mel_g);

    float mmin = 0.0f, mmax = -999.0f;
    for (int i = 0; i < AI_N_MELS; i++)
        for (int f = 0; f < 129; f++) {
            if (mel_g[i][f] < mmin) mmin = mel_g[i][f];
            if (mel_g[i][f] > mmax) mmax = mel_g[i][f];
        }
    // Db bam san (>= -79.9 dB) = bao nhieu % o mel: cao -> tin hieu im lang/nhieu,
    // model dang cham tren "khong co gi" (chinh la ca 1-4s im lang -> 0.00, du 5s -> 0.99).
    int floored = 0, tot = AI_N_MELS * 129;
    for (int i = 0; i < AI_N_MELS; i++)
        for (int f = 0; f < 129; f++)
            if (mel_g[i][f] <= AI_GLOBAL_MIN_DB + 0.1f) floored++;

    float pN = -1, pC = -1, pW = -1;
    if (q == AI_Q_OK) {
        pN = g_app->session.last_prob[AI_CLASS_NORMAL];
        pC = g_app->session.last_prob[AI_CLASS_COUGH];
        pW = g_app->session.last_prob[AI_CLASS_WHEEZE];
    }
    Serial.printf("[GATEWHY] q=%d peak=%d rms_hot=%.4f (min %.3f) voice=%.0f%% gap=%.2fs frames=%d\n",
                  (int)q, d.peak_abs, d.rms_hot, (double)AI_Q_MIN_RMS, d.voice_ratio * 100.0f,
                  d.gap_s, d.n_frames);
    Serial.printf("[GATEWHY] mel: min=%.1f max=%.1f floored=%.0f%% (>90%% = gan nhu im lang)\n",
                  mmin, mmax, 100.0f * (float)floored / (float)tot);
    Serial.printf("[GATEWHY] p: normal=%.3f cough=%.3f wheeze=%.3f  (last CHECK, Platt)\n",
                  pN, pC, pW);
    Serial.printf("[GATEWHY] thresh: T_ALERT=%.4f T_CONFIRM=%.4f => can p_wheeze>=%.4f de bao\n",
                  (double)AI_WHEEZE_T_ALERT, (double)AI_WHEEZE_T_CONFIRM,
                  (double)AI_WHEEZE_T_CONFIRM);
}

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
    case APP_CHECK_REC: oled_showMessage("CHECK", "Dang thu 10s..."); break;
    case APP_MONITOR: oled_showMessage("MONITOR", "Dang nghe..."); break;
    default: break;
  }
}

static void handle_event(ai_event_t e) {
  if (e == AI_EV_NONE) return;
  // 03/11/2026 SUA LOI HIEN THI: truoc day in max(3 lop) -> vap "ho nhe bao WHEEZE 97%"
  // trong khi Platt da ha p_wheeze xuong con 0.5-0.7. "97%" thuc chat la xac suat lop
  // NORMAL (nhan them 1-p_wheeze), khong phai do chac chan cua wheeze.
  // Nay: event wheeze hien dung p_wheeze (da Platt = thang cua T_ALERT/T_CONFIRM);
  // event khac hien dung xac suat cua chinh lop do -> con so luon khop quyet dinh.
  const float pw = g_app->session.last_prob[AI_CLASS_WHEEZE];
  const float pn = g_app->session.last_prob[AI_CLASS_NORMAL];
  const float pc = g_app->session.last_prob[AI_CLASS_COUGH];
  const bool from_check = (g_prev_state == APP_CHECK_REC);
  float shown = 0.0f;
  const char *cls = "WZ";
  ai_quality_t bad_q = AI_Q_OK;

  // Nghe tu dong: chi dem; toi nguong lap lai moi di tiep (OLED + gui app).
  const bool in_auto = s_auto.running;
  if (in_auto) {
    al_kind_t k = AL_KIND_OTHER;
    switch (e) {
      case AI_EV_NORMAL: s_auto.n_normal++; break;
      case AI_EV_COUGH: s_auto.n_cough++; k = AL_KIND_COUGH; break;
      case AI_EV_SUSPECTED_WHEEZE: s_auto.n_suspected++; k = AL_KIND_SUSPECTED; break;
      case AI_EV_WHEEZE: s_auto.n_wheeze++; k = AL_KIND_WHEEZE; break;
      case AI_EV_BAD_AUDIO: s_auto.n_bad++; break;
      default: break;
    }
    al_action_t act = al_feed(&s_al, k, millis());
    Serial.printf("[AUTO] %s%s N=%.0f%% C=%.0f%% W=%.0f%% -> %s\n", ev_name(e),
                  from_check ? " (do 10s)" : "", (double)(pn * 100.0f), (double)(pc * 100.0f),
                  (double)(pw * 100.0f),
                  act == AL_NONE ? "chua bao" : "BAO NGUOI DUNG");
    if (act == AL_NONE) return;
    e = act == AL_ALERT_WHEEZE ? AI_EV_WHEEZE
        : act == AL_ALERT_SUSPECTED ? AI_EV_SUSPECTED_WHEEZE : AI_EV_COUGH;
  }

  if (e == AI_EV_BAD_AUDIO) {
    bad_q = g_app->session.last_quality;
    const ai_quality_metrics_t &qm = g_app->session.last_qmetrics;
    if (bad_q == AI_Q_CLIPPING) {
      oled_showMessage("AM BI VO", "Dat mic xa hon");
    } else if (bad_q == AI_Q_INACTIVE) {
      oled_showMessage("KHONG CO AM", "Kiem tra mic");
    } else if (bad_q == AI_Q_TOO_QUIET) {
      oled_showMessage("AM QUA NHO", "Dat mic gan hon");
    } else {
      oled_showMessage("KET QUA", "BAD_AUDIO");
    }
    s_lastResultMs = millis();
    Serial.printf("[AI] EV=BAD_AUDIO REASON=%s rms_hot=%.4f rms_all=%.4f active=%.1f%% clip=%.2f%%\n",
                  ai_quality_name(bad_q), (double)qm.rms_hot, (double)qm.rms_total,
                  (double)(qm.active_ratio * 100.0f), (double)(qm.clip_ratio * 100.0f));
    shown = 0.0f;
    cls = "BA";
  } else {
    if (e == AI_EV_WHEEZE || e == AI_EV_SUSPECTED_WHEEZE) {
      shown = pw;
      cls = "WZ";
    } else if (e == AI_EV_COUGH) {
      shown = pc;
      cls = "GC";
    } else if (e == AI_EV_NORMAL) {
      shown = pn;
      cls = "BT";
    } else {  // UNCERTAIN
      shown = pw;
      cls = "UN";
    }
    if (shown < 0.0f) shown = 0.0f;
    if (shown > 1.0f) shown = 1.0f;
    char msg[32];
    snprintf(msg, sizeof(msg), "%s %d%%", ev_name(e), (int)(shown * 100.0f + 0.5f));
    oled_showMessage("KET QUA", msg);
    s_lastResultMs = millis();
    Serial.printf("[AI] EV=%s CONF=%.1f%% %s Pwr=%.3f Lat=%ums ARENA=%u Q=%d D=%d\n",
                  ev_name(e), shown * 100.0f, cls, pw * 100.0f,
                  (unsigned)ai_tflm_last_latency_ms(),
                  (unsigned)ai_tflm_arena_used(),
                  secure_queue_count(), secure_queue_dropped());
  }

  g_lastResult = ev_name(e);
  g_lastPw = (e == AI_EV_BAD_AUDIO) ? 0.0f : pw;
  // Dem cho ban tom tat phien MONITOR (ke ca su kien khong gui di).
  if (!in_auto && !from_check && s_mon.active) {
    switch (e) {
      case AI_EV_NORMAL: s_mon.n_normal++; break;
      case AI_EV_COUGH: s_mon.n_cough++; break;
      case AI_EV_SUSPECTED_WHEEZE: s_mon.n_suspected++; break;
      case AI_EV_WHEEZE: s_mon.n_wheeze++; break;
      case AI_EV_BAD_AUDIO: s_mon.n_bad++; break;
      default: break;
    }
  }

  // Gui tat ca su kien hop le + BAD_AUDIO/UNCERTAIN de Gateway/Dashboard theo doi
  // chat luong am thanh (audio_quality_pct). Rate-limit BAD_AUDIO/UNCERTAIN o MONITOR (10s).
  static unsigned long s_lastDiagSendMs = 0;
  if ((e == AI_EV_BAD_AUDIO || e == AI_EV_UNCERTAIN) && !from_check) {
    unsigned long now_m = millis();
    if (now_m - s_lastDiagSendMs < 10000UL) return;
    s_lastDiagSendMs = now_m;
  }

  Node_Payload_t p;
  memset(&p, 0, sizeof(p));
  p.event = (uint8_t)e;
  p.conf = (uint8_t)(shown * 100.0f + 0.5f);
  p.spo2 = 0xFFFF;
  {
    uint8_t mac[6];
    WiFi.macAddress(mac);  // node_id cho Gateway dedup multi-node (nam vung ma hoa)
    memcpy(p.rfu, mac, 6);
  }
  if (e == AI_EV_BAD_AUDIO) {
    p.rfu[6] = (uint8_t)bad_q;  // ma ly do loi am thanh (gw_record.h -> bad_reason)
  }
  int hr_val = -1;
  float spo2_pct = -1.0f;
  if (g_max_ok && max30102_hasFinger()) {
    int bpm = max30102_getAverageBPM();
    bool has_spo2 = max30102_hasSpO2();
    if (bpm > 0 || has_spo2) {
      p.vitals_valid = 1;
      p.hr = (bpm > 0 && bpm <= 255) ? (uint8_t)bpm : 0;
      p.spo2 = has_spo2 ? max30102_getSpO2x100() : 0xFFFF;
      if (bpm > 0) hr_val = bpm;
      if (has_spo2) spo2_pct = max30102_getSpO2();
    }
  }
  Secure_Packet_t pkt;
  uint32_t seq = g_seq + 1;
  if (secure_encrypt(&p, seq, SECURE_MSG_EVENT, &pkt) == 0) {
    g_seq = seq;
    s_seq_prefs.putUInt("seq", g_seq);
    secure_queue_push(&pkt);
  }
#if NODE_ENABLE_FIREBASE
  // Firestore: chi canh bao MONITOR (WHEEZE/SUSPECTED) + moi ket qua CHECK (loc trong
  // fb_should_upload). KHONG gui audio. Task nen tu gui lai khi co mang.
  if (in_auto)
    fb_enqueue_auto_alert((int)e, pn, pc, pw, (int)p.conf, hr_val, spo2_pct, g_seq);
  else
    fb_enqueue_ai_event((int)e, from_check, pn, pc, pw, (int)p.conf, hr_val, spo2_pct, g_seq,
                        (int)bad_q);
#else
  (void)hr_val;
  (void)spo2_pct;
#endif
}

static const char *mode_name(app_state_t st) {
  switch (st) {
    case APP_CHECK_REC: return "CHECK";
    case APP_MONITOR: return "MONITOR";
    default: return "IDLE";
  }
}

// Dung phien MONITOR -> 1 ban tom tat (bo qua phien < 60s khong co su kien nao).
static void monitor_session_end(uint32_t now) {
  if (!s_mon.active) return;
  s_mon.active = false;
  uint32_t dur = (now - s_mon.start_ms) / 1000UL;
  uint32_t n_all = (uint32_t)s_mon.n_normal + s_mon.n_cough + s_mon.n_suspected +
                   s_mon.n_wheeze + s_mon.n_bad;
  Serial.printf("[MON] Ket thuc phien %lus: N=%u C=%u S=%u W=%u BAD=%u\n", (unsigned long)dur,
                s_mon.n_normal, s_mon.n_cough, s_mon.n_suspected, s_mon.n_wheeze, s_mon.n_bad);
#if NODE_ENABLE_FIREBASE
  if (dur >= 60 || n_all > 0)
    fb_enqueue_summary(g_seq, dur, s_mon.n_normal, s_mon.n_cough, s_mon.n_suspected,
                       s_mon.n_wheeze, s_mon.n_bad);
#else
  (void)n_all;
#endif
}

// ---- Nghe tu dong ---------------------------------------------------------------
static void auto_stop(const char *why) {
  if (!s_auto.running) return;
  s_auto.running = false;
  app_ctx_reset(g_app);
  oled_setListening(false);
  Serial.printf("[AUTO] Tam dung (%s)\n", why);
}

// Goi sau khi da doc nut + lenh serial, truoc khi xu ly nut.
static void auto_poll(app_buttons_t *btn, bool any_btn, uint32_t now) {
  if (any_btn || pairing_active()) {
    s_auto.resume_ms = now + AUTO_RESUME_MS;
    auto_stop(any_btn ? "nguoi dung bam nut" : "dang ghep noi app");
    return;
  }
  if (s_auto.running) {
    s_auto.listen_ms += now - s_auto.tick_ms;
    s_auto.tick_ms = now;
    if (g_app->state == APP_IDLE) {
      btn->monitor = true;  // vua do xong 10 s -> nghe tiep
    } else if (g_app->state == APP_MONITOR && (int32_t)(now - s_auto.next_check_ms) >= 0 &&
               g_app->vad.cap_fill == 0) {
      s_auto.next_check_ms = now + AUTO_CHECK_EVERY_MS;
      btn->check = true;
      Serial.println("[AUTO] Den gio do 10 s");
    }
#if NODE_ENABLE_FIREBASE
    if (s_auto.listen_ms >= AUTO_SUMMARY_EVERY_MS) {
      fb_enqueue_summary(g_seq, s_auto.listen_ms / 1000UL, s_auto.n_normal, s_auto.n_cough,
                         s_auto.n_suspected, s_auto.n_wheeze, s_auto.n_bad);
      s_auto.listen_ms = 0;
      s_auto.n_normal = s_auto.n_cough = s_auto.n_suspected = s_auto.n_wheeze = s_auto.n_bad = 0;
    }
#endif
    return;
  }
  if (!s_auto.enabled || !g_ai_ok || g_app->state != APP_IDLE) return;
  if ((int32_t)(now - s_auto.resume_ms) < 0) return;
  s_auto.running = true;
  s_auto.tick_ms = now;
  s_auto.next_check_ms = now + AUTO_CHECK_EVERY_MS;
  btn->monitor = true;
  oled_setListening(true);
  Serial.println("[AUTO] Bat dau nghe tu dong");
}

static void monitor_session_begin(uint32_t now) {
  memset(&s_mon, 0, sizeof(s_mon));
  s_mon.active = true;
  s_mon.start_ms = now;
}

// ---------------------------------------------------------------------------------
// Ghep noi voi app Flutter qua Bluetooth (hop dong: network/ble_prov_proto.h)
#if NODE_ENABLE_BLE_PROV
static bool s_pairLinkedPending = false;  // da lien ket xong, cho app doc STATUS roi tat BLE
static uint32_t s_pairLinkedMs = 0;

static void pairing_info_json(char *out, size_t cap) {
  uint8_t m[6];
  WiFi.macAddress(m);
  char mac[13];
  snprintf(mac, sizeof(mac), "%02x%02x%02x%02x%02x%02x", m[0], m[1], m[2], m[3], m[4], m[5]);
#if NODE_ENABLE_FIREBASE
  ble_prov_info_json(out, cap, mac, NODE_FW_VERSION, NODE_MODEL_ID, wifi_hasCredentials(),
                     fb_ownerUid()[0] != '\0', fb_auth_uid());
#else
  ble_prov_info_json(out, cap, mac, NODE_FW_VERSION, NODE_MODEL_ID, wifi_hasCredentials(), false, "");
#endif
}

static void pairing_start(void) {
  if (g_app && g_app->state != APP_IDLE) app_ctx_reset(g_app);
  char info[256];
  pairing_info_json(info, sizeof(info));
  ble_prov_start(PAIR_TIMEOUT_MS, info);
  s_pairLinkedPending = false;
  char line[24];
  snprintf(line, sizeof(line), "%s", ble_prov_name());
  oled_showMessage("KET NOI APP", line);
#if NODE_ENABLE_BLYNK
  blynk_setStatus("GHEP NOI", g_lastResult, g_lastPw * 100.0f, -1.0f);
#endif
}

static void pairing_stop(const char *why) {
  if (!ble_prov_active()) return;
  ble_prov_stop();
  Serial.printf("[PAIR] Ket thuc che do ghep noi (%s)\n", why);
  if (g_ai_ok) oled_showReady();
  else oled_showError("AI OFFLINE");
}

// Xu ly CONFIG app vua ghi. CHAN toi ~30s (WiFi + HTTPS) - chi xay ra khi dang IDLE ghep noi.
static void pairing_handle_config(const char *raw) {
  ble_prov_config_t cfg;
  const char *perr = ble_prov_parse_config(raw, &cfg);
  if (perr[0]) {
    ble_prov_set_status("error", "", "", perr);
    return;
  }
  ble_prov_extend(PAIR_TIMEOUT_MS);

  // 1) WiFi
  if (cfg.ssid[0]) {
    wifi_setCredentials(cfg.ssid, cfg.pass, true);
  } else if (!wifi_hasCredentials()) {
    ble_prov_set_status("wifi_fail", "", "", "no_ap");
    return;
  }
  memset(cfg.pass, 0, sizeof(cfg.pass));
  ble_prov_set_status("wifi_connecting", "", "", "");
  oled_showMessage("KET NOI WIFI", wifi_getSSID());
  uint8_t reason = 0;
  if (!wifi_connectBlocking(20000, &reason)) {
    const char *we = ble_prov_wifi_err(reason);
    Serial.printf("[PAIR] WiFi that bai reason=%u -> %s\n", (unsigned)reason, we);
    ble_prov_set_status("wifi_fail", "", "", we);
    oled_showMessage("WIFI LOI", strcmp(we, "wrong_password") == 0 ? "Sai mat khau" : "Khong thay mang");
    return;
  }
  String ip = wifi_getIP();
  ble_prov_set_status("wifi_ok", "", ip.c_str(), "");
  secure_espnow_resync();  // ESP-NOW theo kenh AP moi

#if NODE_ENABLE_BLYNK
  if (cfg.blynk[0]) blynk_setToken(cfg.blynk);
#endif

#if NODE_ENABLE_FIREBASE
  // 2) Danh tinh thiet bi (anonymous) + 3) lien ket tai khoan
  oled_showMessage("KET NOI APP", "Dang ky thiet bi");
  char err[24] = {0};
  if (!fb_ensure_identity(err, sizeof(err))) {
    Serial.printf("[PAIR] Dang ky thiet bi that bai: %s\n", err);
    ble_prov_set_status("auth_fail", "", ip.c_str(), "auth");
    oled_showMessage("LIEN KET LOI", err);
    return;
  }
  ble_prov_set_status("auth_ok", fb_auth_uid(), ip.c_str(), "");
  oled_showMessage("KET NOI APP", "Dang lien ket...");
  ble_prov_set_status("linking", fb_auth_uid(), ip.c_str(), "");
  if (!fb_link_owner(cfg.owner, cfg.name, err, sizeof(err))) {
    Serial.printf("[PAIR] Lien ket that bai: %s\n", err);
    ble_prov_set_status("error", fb_auth_uid(), ip.c_str(), "firestore");
    oled_showMessage("LIEN KET LOI", err);
    return;
  }
  ble_prov_set_status("linked", fb_auth_uid(), ip.c_str(), "");
  char info[256];
  pairing_info_json(info, sizeof(info));
  ble_prov_set_info(info);
  fb_set_mode("IDLE");
#else
  ble_prov_set_status("linked", "", ip.c_str(), "");
#endif
  oled_showMessage("DA KET NOI APP", wifi_getSSID());
  s_pairLinkedPending = true;
  s_pairLinkedMs = millis();
}

static void pairing_poll(void) {
  if (!ble_prov_active()) return;
  static char raw[600];
  if (ble_prov_take_config(raw, sizeof(raw))) {
    pairing_handle_config(raw);
    memset(raw, 0, sizeof(raw));
  }
  // Da lien ket: cho app doc STATUS "linked" ~8s (hoac app tu ngat) roi tat BLE tra RAM.
  if (s_pairLinkedPending &&
      (millis() - s_pairLinkedMs > 8000UL || (!ble_prov_connected() && millis() - s_pairLinkedMs > 1500UL))) {
    s_pairLinkedPending = false;
    pairing_stop("da lien ket");
  } else if (ble_prov_expired()) {
    pairing_stop("het 3 phut");
  }
}
#endif

static bool pairing_active(void) {
#if NODE_ENABLE_BLE_PROV
  return ble_prov_active();
#else
  return false;
#endif
}

static void factory_reset(void) {
  Serial.println("[RESET] Xoa WiFi + lien ket tai khoan + Blynk token -> khoi dong lai");
  oled_showMessage("FACTORY RESET", "Dang xoa...");
#if NODE_ENABLE_BLE_PROV
  if (ble_prov_active()) ble_prov_stop();
#endif
#if NODE_NEED_WIFI_STA
  wifi_clearCredentials();
#endif
#if NODE_ENABLE_FIREBASE
  fb_forget();
#endif
#if NODE_ENABLE_BLYNK
  blynk_forget();
#endif
  delay(1500);
  ESP.restart();
}

// Hardware Light Sleep that su (tiet kiem pin ban dem): tat mic, LED MAX30102, OLED;
// thuc day tuc thi (<5ms) bang nut CHECK (GPIO4) hoac MONITOR (GPIO5), giu nguyen PSRAM/TFLM.
static void enter_light_sleep(void) {
  Serial.println("[PWR] Vao hardware Light Sleep (bam CHECK/MONITOR de thuc day)...");
  oled_showMessage("SLEEP", "Nhan CHECK/MON");
#if NODE_ENABLE_FIREBASE
  fb_set_mode("SLEEP");  // best-effort: task nen co ~0.4s de bao lastSeen truoc khi ngu
#endif
  delay(400);
  inmp441_setActive(false);
  if (g_max_ok) max30102_sleep(true);
  oled_setPower(false);
  Serial.flush();

  gpio_wakeup_enable((gpio_num_t)BTN_CHECK, GPIO_INTR_LOW_LEVEL);
  gpio_wakeup_enable((gpio_num_t)BTN_MONITOR, GPIO_INTR_LOW_LEVEL);
  esp_sleep_enable_gpio_wakeup();
  esp_light_sleep_start();

  // Da thuc day
  oled_setPower(true);
  if (g_max_ok) max30102_sleep(false);
  oled_showReady();
#if NODE_ENABLE_FIREBASE
  fb_set_mode("IDLE");
#endif
  Serial.println("[PWR] Da thuc day tu Light Sleep.");
}

static env_sample_t env_sample_now(void) {
  env_sample_t s;
  memset(&s, 0, sizeof(s));
  s.bme_ok = bme280_get(&s.t_c, &s.rh, &s.p_hpa);
  dust_info_t d = dust_info();
  // LED khong chop (thieu S8050 / sai chan) -> so bui vo nghia, khong dung.
  s.pm_ok = d.usable;  // tin hieu tot lien tuc >= 1 phut, khong cham tran
  s.pm25 = d.pm25;
  return s;
}

// Ly do dau tien -> dong chu ngan tren OLED (khong dau).
static const char *env_reason_oled(uint16_t r) {
  if (r & ENV_R_PM25) return "Bui min cao";
  if (r & ENV_R_PRESS_DROP) return "Thoi tiet xau di";
  if (r & ENV_R_HUMID_HIGH) return "Do am cao";
  if (r & ENV_R_HUMID_LOW) return "Khong khi kho";
  if (r & ENV_R_TEMP_LOW) return "Phong lanh";
  if (r & ENV_R_TEMP_HIGH) return "Phong nong";
  if (r & ENV_R_TEMP_SWING) return "Nhiet doi nhanh";
  return "Can chu y";
}

static void env_print(void) {
  env_sample_t s = env_sample_now();
  dust_info_t d = dust_info();
  if (s.bme_ok)
    Serial.printf("[ENV] %s T=%.1fC RH=%.1f%% P=%.1fhPa\n", bme280_chip_name(), (double)s.t_c,
                  (double)s.rh, (double)s.p_hpa);
  else
    Serial.printf("[ENV] BME280: khong co so do (%s)\n", bme280_chip_name());
  Serial.printf("[ENV] Bui: PM2.5~%.0f ug/m3 (%s) Vo=%.3fV tat=%.3fV muc sach=%.3fV LED=%s%s\n",
                (double)d.pm25, d.valid ? "on dinh" : "dang khoi dong", (double)d.vo,
                (double)d.vo_dark, (double)d.baseline, d.led_ok ? "chop" : "KHONG CHOP",
                d.usable ? " DUNG DUOC" : (d.saturated ? " BAO HOA (bo qua)" : " CHUA DUNG DUOC"));
  bat_state_t bs = bat_state();
  Serial.printf("[ENV] Pin: %.2fV %d%% (%s)\n", (double)bat_voltage(), bat_percent(),
                bat_state_name(bs));
  char rs[96];
  env_reasons_str(s_envLast.reasons, rs, sizeof(rs));
  Serial.printf("[ENV] Danh gia: muc=%s ly do=%s dp3h=%s%.1f dt1h=%s%.1f | bao cao moi %lu phut\n",
                env_level_severity(s_envLast.level), rs[0] ? rs : "-",
                s_envLast.has_dp3h ? "" : "(chua du 1h) ", (double)s_envLast.dp3h,
                s_envLast.has_dt1h ? "" : "(chua du 30ph) ", (double)s_envLast.dt1h,
                (unsigned long)(s_envmon.report_every_ms / 60000UL));
}

static void env_send(const char *type, const char *severity, const char *reasons,
                     const env_eval_t *ev) {
#if NODE_ENABLE_FIREBASE
  bool q = fb_enqueue_env_event(type, severity, reasons, ev && ev->has_dp3h, ev ? ev->dp3h : 0.0f,
                                g_seq);
  Serial.printf("[ENV] %s (%s) %s -> %s\n", type, severity, reasons[0] ? reasons : "-",
                q ? "da xep hang gui app" : "KHONG xep duoc (chua ghep noi / chua cau hinh)");
#else
  (void)ev;
  Serial.printf("[ENV] %s (%s) %s (Firebase tat: chi log)\n", type, severity,
                reasons[0] ? reasons : "-");
#endif
}

// Goi moi vong loop:
//  - 5 s/lan: day so moi nhat (env + pin) sang kenh Firebase (heartbeat 5 phut doc ban nay).
//  - 60 s/lan: danh gia moi truong -> canh bao ngay / bao cao dinh ky; kiem tra pin yeu.
static void env_poll(void) {
  bme280_update(millis());
  uint32_t now = millis();
#if NODE_ENABLE_FIREBASE
  static uint32_t s_envPushMs = 0;
  if (!s_envPushMs || now - s_envPushMs >= 5000UL) {
    s_envPushMs = now | 1u;
    env_sample_t s = env_sample_now();
    fb_set_env(s.bme_ok, s.t_c, s.rh, s.p_hpa, s.pm_ok, s.pm25);
    fb_set_battery(bat_state() == BAT_OK, bat_voltage(), bat_percent());
  }
#endif
  static uint32_t s_envStepMs = 0;
  if (now < ENV_FIRST_STEP_MS) return;
  if (s_envStepMs && now - s_envStepMs < ENV_STEP_MS && !s_envmon.force_report) return;
  s_envStepMs = now | 1u;

  env_sample_t s = env_sample_now();
  env_action_t act = env_monitor_step(&s_envmon, &s, now, &s_envLast);
  if (act != ENV_ACT_NONE) {
    char rs[96];
    env_reasons_str(s_envLast.reasons, rs, sizeof(rs));
    if (act == ENV_ACT_ALERT) {
      env_send("ENV_ALERT", env_level_severity(s_envLast.level), rs, &s_envLast);
      if (g_app && (g_app->state == APP_IDLE || s_auto.running) && !pairing_active()) {
        oled_showMessage(s_envLast.level >= ENV_LV_HIGH ? "CANH BAO" : "MOI TRUONG",
                         env_reason_oled(s_envLast.reasons));
        s_lastResultMs = millis();  // giu thong bao 5 s
      }
    } else {
      env_send("ENV_REPORT", "info", rs, &s_envLast);
    }
  }
  if (env_batlow_step(&s_batlow, bat_state() == BAT_OK, bat_percent())) {
    env_send("BATTERY_LOW", "watch", "", nullptr);
    if (g_app && (g_app->state == APP_IDLE || s_auto.running) && !pairing_active()) {
      oled_showMessage("PIN YEU", "Cam sac");
      s_lastResultMs = millis();
    }
  }
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(20);
  delay(1000);
  // Doc tu ai_config.h + model_data_len, KHONG viet cung: truoc day dong nay
  // ghi "v8.1" du da nap v8.3, lam doc log bi hieu nham.
  Serial.printf("ASTHMA AIoT - Patient Node v%s (model %d bytes, Platt %.4f/%.4f, "
                "T %.4f/%.4f)\n",
                NODE_FW_VERSION, ai_tflm_model_bytes(), (double)AI_PLATT_A, (double)AI_PLATT_B,
                (double)AI_WHEEZE_T_ALERT, (double)AI_WHEEZE_T_CONFIRM);

  pinMode(BTN_CHECK, INPUT_PULLUP);
  pinMode(BTN_MONITOR, INPUT_PULLUP);
  pinMode(BTN_SLEEP, INPUT_PULLUP);
  pinMode(BTN_BOOT, INPUT_PULLUP);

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
  // BME280 dung chung I2C voi OLED (Wire da begin o oled_init). Khong co -> van chay.
  g_bme_ok = bme280_init();
  Serial.printf("[ENV] %s\n", g_bme_ok ? "BME280 OK" : bme280_chip_name());
  oled_setSensorStatus(g_max_ok, g_bme_ok);
  // Pin (GPIO1) + bui GP2Y1014 (GPIO7/17): task rieng, loi thi he thong van chay.
  analog_sensors_init();
  env_monitor_init(&s_envmon, ENV_REPORT_DEFAULT_MIN);
  if (!inmp441_init()) {
    Serial.println("[ERROR] INMP441 fail");
    oled_showError("INMP441 ERROR");
    while (true) delay(1000);
  }

#if NODE_NEED_WIFI_STA
  // Khong chan: chi bat dau ket noi bang WiFi da nap qua app (NVS) hoac secrets.h.
  bool wifiOk = wifi_init();
#else
  bool wifiOk = false;
  Serial.printf("[NET] Edge-First mode: pure ESP-NOW ch=%d (WiFi/BLE/Firebase/Blynk OFF)\n",
                (int)WIFI_CHANNEL);
#endif
#if NODE_ENABLE_BLYNK
  blynk_init();
#endif
#if NODE_ENABLE_FIREBASE
  fb_init();
  env_poll();  // co env truoc heartbeat dau tien
#endif

  // AES key + ESP-NOW (khong chan boot neu Gateway chua co).
  static const uint8_t PSK[16] = SECURE_PSK_16;
  secure_init(PSK);
  secure_queue_clear();
  // Seq don dieu qua reboot: doc NVS (lan dau = 0 -> seq bat dau tu 1).
  s_seq_prefs.begin("asthma", false);
  g_seq = s_seq_prefs.getUInt("seq", 0);
  Serial.printf("[LINK] seq resume=%lu\n", (unsigned long)g_seq);
  env_monitor_set_report_min(&s_envmon, (long)s_seq_prefs.getUInt("envrep", ENV_REPORT_DEFAULT_MIN));
  // 03/12/2026: MAC DINH TAT. Mo hinh chua tung hoc nhac / tieng noi: thu tren may tinh, giai
  // dieu nhac bi bao kho khe 100%, tieng noi gia lap bi nhan la ho 95%; thuc te 9 canh bao sai
  // trong 2 gio. Khoa NVS moi "autoen" de bo qua gia tri cu. Bat lai: lenh "auto on".
  s_auto.enabled = s_seq_prefs.getBool("autoen", false);
  s_auto.resume_ms = millis() + AUTO_RESUME_MS;
  al_init(&s_al);
  Serial.printf("[ENV] Bao cao moi truong dinh ky moi %lu phut (lenh envcfg <phut> de doi)\n",
                (unsigned long)(s_envmon.report_every_ms / 60000UL));
  int esprc = secure_espnow_init();
  Serial.printf("[LINK] ESP-NOW %s\n", esprc == 0 ? "OK" : "FAIL (offline mode)");

  // RAM session trong PSRAM (check_buf 320KB + ctx).
  // CHECK can 3 cua so 5s bat dau o 0s / 2.5s / 5s -> ghi 10s = 160000 mau (320KB).
  // Truoc day chi cap 80000 mau (5s); voi 3 cua so, 2 cua so sau se doc ra ngoai
  // vung -> phai cap lai theo APP_CHECK_REC_SAMPLES.
  g_check_ram = (int16_t *)heap_caps_malloc(
      (size_t)APP_CHECK_REC_SAMPLES * sizeof(int16_t),
      MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  // Ban sao cua so dau 5s (160KB) cho lenh 'gatewhy': check_buf bi xoa trang thai
  // sau moi lan CHECK nen khong doc lai duoc.
  int16_t *g_diag_ram = (int16_t *)heap_caps_malloc(
      (size_t)AI_TOTAL_SAMPLES * sizeof(int16_t),
      MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  g_app = (app_ctx_t *)heap_caps_malloc(sizeof(app_ctx_t),
                                        MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  waveBig = (int16_t *)heap_caps_malloc(8192 * sizeof(int16_t),
                                        MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (!g_check_ram || !g_app || !g_diag_ram || !waveBig) {
    Serial.println("[ERROR] PSRAM malloc fail");
    oled_showError("PSRAM ERROR");
    while (true) delay(1000);
  }
  app_ctx_init(g_app, g_check_ram, g_diag_ram);
  g_prev_state = APP_IDLE;

  Serial.printf("[SYSTEM] Heap: %u WiFi: %s\n",
                (unsigned)ESP.getFreeHeap(), wifiOk ? "DANG KET NOI" : "CHUA CAU HINH/OFF");
  // ai_dsp_init() bat buoc o day (truoc kia chi lenh serial 'infer' goi,
  // nen CHECK/MONITOR luon BAD_AUDIO do ai_sig_buf NULL).
  bool dsp_ok = (ai_dsp_init() != 0);
  Serial.printf("[DSP] %s\n", dsp_ok ? "OK: buffer PSRAM" : "FAIL: PSRAM malloc (BAD_AUDIO lien tuc)");
  bool tflm_ok = ai_tflm_init();
  if (tflm_ok) {
    Serial.printf("[TFLM] OK: model %d bytes, arena %u bytes\n",
                  ai_tflm_model_bytes(), (unsigned)ai_tflm_arena_used());
  } else {
    Serial.printf("[TFLM] FAIL: %s\n", ai_tflm_error());
  }
  // ai_tflm that bai van de stub uniform -> phai hien ro OFFLINE, khong gia vo Ready.
  g_ai_ok = dsp_ok && tflm_ok;
  if (!g_ai_ok) {
    oled_showError("AI OFFLINE");
  }
#if NODE_ENABLE_WAV_RECORDER
  wavRecorderSetServer("10.0.1.251", 5005);
  wavRecorderInit();
#endif
  Serial.println("[CMD] check | monitor | stop | lightsleep (thay nut bam vat ly)");
  Serial.println("[CMD] gatewhy = vi sao lan CHECK gan nhat ra ket qua do (khong chan gi)");
  Serial.println("[CMD] quietserial = bat/tat log nen [MIC]/WiFi (de doc Serial de hon)");
#if NODE_ENABLE_BLE_PROV
  Serial.println("[CMD] pair = bat ghep noi app (= giu SLEEP 3s) | factoryreset (= giu SLEEP 10s)");
#endif
#if NODE_ENABLE_FIREBASE
  Serial.println("[CMD] fbstatus = trang thai Firebase | fbtest = gui canh bao WHEEZE GIA de thu thong bao");
#endif
  Serial.println("[CMD] auto on|off = bat/tat nghe tu dong | auto = xem trang thai");
  Serial.println("[CMD] env = moi truong + bui + pin | envreport = gui bao cao ngay");
  Serial.println("[CMD] envcfg <phut> = chu ky bao cao (5..1440) | pmcal = lay khong khi hien tai lam muc sach");
  Serial.println("[CMD] batcal <V> = nhap ap pin do bang dong ho de hieu chinh");
  if (g_ai_ok) {
    oled_showReady();
  }  // AI hong: giu banner AI OFFLINE, khong gia vo Ready
#if NODE_ENABLE_BLE_PROV
  // Lan dau (chua co WiFi) hoac chua lien ket tai khoan -> tu vao che do ghep noi 3 phut.
  {
    bool need_pair = !wifi_hasCredentials();
#if NODE_ENABLE_FIREBASE
    need_pair = need_pair || (fb_isEnabled() && !fb_isLinked());
#endif
    if (need_pair) pairing_start();
  }
#endif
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
  env_poll();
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
    else if (cmd == "lightsleep") {
      app_ctx_reset(g_app);
      enter_light_sleep();
      return;
    }
    else if (cmd.startsWith("vad ")) {
      // Chinh nguong VAD truc tiep de hieu chuan (vd "vad 0.02").
      float t = cmd.substring(4).toFloat();
      if (t > 0.001f && t < 0.5f) {
        g_app->vad.thresh = t;
        Serial.printf("[VAD] thresh=%.3f eff=%.3f floor=%.3f\n",
                      t, (double)ai_vad_eff_thresh(&g_app->vad),
                      (double)g_app->vad.noise_floor);
      } else Serial.println("[VAD] cu phap: vad <0.001..0.5>");
    }
    else if (cmd == "gatewhy") ai_gatewhy_run();
    else if (cmd == "env") env_print();
    else if (cmd == "auto" || cmd == "auto on" || cmd == "auto off") {
      if (cmd != "auto") {
        s_auto.enabled = (cmd == "auto on");
        s_seq_prefs.putBool("autoen", s_auto.enabled);
        if (!s_auto.enabled) auto_stop("lenh auto off");
      }
      Serial.printf("[AUTO] bat=%d dang_nghe=%d da_nghe=%lus N=%u C=%u S=%u W=%u BAD=%u\n",
                    (int)s_auto.enabled, (int)s_auto.running,
                    (unsigned long)(s_auto.listen_ms / 1000UL), s_auto.n_normal, s_auto.n_cough,
                    s_auto.n_suspected, s_auto.n_wheeze, s_auto.n_bad);
    }
    else if (cmd == "envreport") {
      env_monitor_request_report(&s_envmon);
      Serial.println("[ENV] Se gui bao cao moi truong o lan danh gia ke tiep");
    }
    else if (cmd.startsWith("envcfg ")) {
      uint32_t m = env_clamp_report_min(cmd.substring(7).toInt());
      env_monitor_set_report_min(&s_envmon, (long)m);
      s_seq_prefs.putUInt("envrep", m);
      Serial.printf("[ENV] Bao cao dinh ky moi %lu phut (da luu)\n", (unsigned long)m);
    }
    else if (cmd == "pmcal") {
      bool ok = dust_calibrate_clean();
      Serial.printf("[ENV] pmcal: %s\n", ok ? "da lay muc khong khi sach hien tai (luu NVS)"
                                             : "KHONG duoc (LED khong chop / bao hoa / chua do)");
    }
    else if (cmd.startsWith("batcal ")) {
      float v = cmd.substring(7).toFloat();
      bool ok = bat_calibrate(v);
      Serial.printf("[ENV] batcal %.2fV: %s\n", (double)v,
                    ok ? "da hieu chinh (luu NVS)" : "KHONG duoc (phai dang chay pin, 2.5-4.5V, lech <20%)");
    }
    else if (cmd == "quietserial" || cmd == "quiet") {
      g_quietSerial = !g_quietSerial;
      esp_log_level_set("*", g_quietSerial ? ESP_LOG_NONE : ESP_LOG_WARN);
#if NODE_NEED_WIFI_STA
      wifi_quiet_serial = g_quietSerial;
#endif
      Serial.printf("[CMD] log nen %s (gatewhy/EV van in)\n", g_quietSerial ? "TAT" : "BAT");
    }
    else if (cmd == "dump") {
      Serial.printf("[DUMP] prob N=%.4f C=%.4f W=%.4f len=%d\n",
                    g_app->session.last_prob[0], g_app->session.last_prob[1],
                    g_app->session.last_prob[2], AI_TOTAL_SAMPLES);
      Serial.write((const uint8_t *)g_app->vad.cap,
                   (size_t)AI_TOTAL_SAMPLES * sizeof(int16_t));
      Serial.println("\n[DUMP] end");
    }
#if NODE_ENABLE_BLE_PROV
    else if (cmd == "pair") pairing_start();
#endif
    else if (cmd == "factoryreset") factory_reset();
#if NODE_ENABLE_FIREBASE
    else if (cmd == "fbtest") {
      bool q = fb_enqueue_test(g_seq);
      Serial.printf("[FB] fbtest: %s (can da ghep noi + co WiFi)\n", q ? "da xep hang" : "KHONG xep duoc");
    }
    else if (cmd == "fbstatus") {
      Serial.printf("[FB] enabled=%d linked=%d device=%s owner=%s name=%s ok=%lu last_err=%s wifi=%d ssid=%s\n",
                    (int)fb_isEnabled(), (int)fb_isLinked(), fb_auth_uid(), fb_ownerUid(),
                    fb_deviceName(), (unsigned long)fb_okCount(), fb_lastError(),
                    (int)wifi_isConnected(), wifi_getSSID());
    }
#endif
#if NODE_ENABLE_WAV_RECORDER
    else wavRecorderHandleCommand(cmd);
#endif
  }
  auto_poll(&btn, btn.check || btn.monitor || btn.sleep || digitalRead(BTN_BOOT) == LOW, now);
  static unsigned long lastChSync = 0;   // dong bo kenh ESP-NOW theo STA
  static unsigned long lastActiveMs = 0;  // tu-STOP MONITOR sau 30ph khong event

  // Nut SLEEP bat dau nhan khi dang IDLE:
  //   nha < 3s  -> hardware Light Sleep (nhu cu) / huy che do ghep noi neu dang bat
  //   giu >= 3s -> che do ghep noi app (Bluetooth)
  //   giu >= 10s -> factory reset (xoa WiFi, lien ket tai khoan, Blynk token)
  // Trong CHECK/MONITOR, SLEEP van la STOP qua app_state_update (khong doi).
  {
    static bool s_sleepPrevRaw = false;
    static uint32_t s_sleepDownMs = 0;  // 0 = khong theo doi lan nhan nay
    static uint8_t s_sleepStage = 0;    // 1 = da qua 3s, 2 = da qua 10s
    bool raw = (digitalRead(BTN_SLEEP) == LOW);
    if (raw && !s_sleepPrevRaw && g_app->state == APP_IDLE) {
      s_sleepDownMs = now ? now : 1;
      s_sleepStage = 0;
    }
    s_sleepPrevRaw = raw;
    if (s_sleepDownMs) {
      btn.sleep = false;  // chi quyet dinh khi nha nut
      uint32_t held = now - s_sleepDownMs;
      if (raw) {
        if (held >= RESET_HOLD_MS && s_sleepStage < 2) {
          s_sleepStage = 2;
          oled_showMessage("NHA NUT DE", "FACTORY RESET");
        } else if (held >= PAIR_HOLD_MS && s_sleepStage < 1) {
          s_sleepStage = 1;
#if NODE_ENABLE_BLE_PROV
          oled_showMessage("NHA NUT DE", "KET NOI APP");
#endif
        }
      } else {
        uint8_t st = s_sleepStage;
        s_sleepDownMs = 0;
        s_sleepStage = 0;
        if (st == 2) factory_reset();  // khoi dong lai, khong tra ve
#if NODE_ENABLE_BLE_PROV
        if (st == 1) {
          pairing_start();
          return;
        }
#endif
        if (st == 0 && held >= 30) {
          if (pairing_active()) {
#if NODE_ENABLE_BLE_PROV
            pairing_stop("nguoi dung huy");
#endif
          } else {
            g_app->prev_btn.sleep = true;
            enter_light_sleep();
          }
          return;
        }
      }
    }
  }
  // Nut BOOT (GPIO0) tren board - dung khi chua gan 3 nut ngoai:
  //   nhan nhanh       : IDLE -> CHECK; dang CHECK/MONITOR -> STOP; dang ghep noi -> huy
  //   giu 1-3s roi nha : IDLE -> MONITOR
  //   giu >= 3s roi nha: IDLE -> che do ghep noi app (Bluetooth)
  // Khong co factory reset o nut nay (tranh bam nham): dung SLEEP 10s hoac lenh "factoryreset".
  {
    static bool s_bootPrevRaw = false;
    static uint32_t s_bootDownMs = 0;  // 0 = khong theo doi lan nhan nay
    static uint8_t s_bootStage = 0;    // 1 = qua 1s (MONITOR), 2 = qua 3s (ghep noi)
    bool raw = (digitalRead(BTN_BOOT) == LOW);
    if (raw && !s_bootPrevRaw) {
      s_bootDownMs = now ? now : 1;
      s_bootStage = 0;
    }
    s_bootPrevRaw = raw;
    if (s_bootDownMs) {
      uint32_t held = now - s_bootDownMs;
      bool idle = (g_app->state == APP_IDLE);
      if (raw) {
#if NODE_ENABLE_BLE_PROV
        if (idle && held >= PAIR_HOLD_MS && s_bootStage < 2) {
          s_bootStage = 2;
          oled_showMessage("NHA NUT DE", "KET NOI APP");
          s_lastResultMs = millis();  // giu thong bao, khong bi man hinh song ve de
        } else
#endif
        if (idle && !pairing_active() && held >= BOOT_MONITOR_HOLD_MS && s_bootStage < 1) {
          s_bootStage = 1;
          oled_showMessage("NHA NUT DE", "THEO DOI (MONITOR)");
          s_lastResultMs = millis();
        }
      } else {
        uint8_t st = s_bootStage;
        s_bootDownMs = 0;
        s_bootStage = 0;
        if (held >= 50) {  // chong doi phim
          if (st == 2) {
#if NODE_ENABLE_BLE_PROV
            pairing_start();
            return;
#endif
          } else if (st == 1) {
            btn.monitor = true;  // xung 1 tick: app_state_update bat canh len
          } else if (pairing_active()) {
#if NODE_ENABLE_BLE_PROV
            pairing_stop("nguoi dung huy");
#endif
          } else if (idle) {
            btn.check = true;
          } else {
            btn.sleep = true;  // dang CHECK/MONITOR -> STOP
          }
        }
      }
    }
  }

#if NODE_ENABLE_BLE_PROV
  // Bam CHECK/MONITOR luc dang ghep noi: uu tien do, tat Bluetooth.
  if ((btn.check || btn.monitor) && ble_prov_active() && g_app->state == APP_IDLE)
    pairing_stop("nguoi dung bam do");
  pairing_poll();
#endif

  // Bat mic CHI khi dang CHECK / MONITOR (hoac dang ghi/stream o che do dev);
  // ve IDLE -> tat mic de tiet kiem nang luong.
  bool mic_needed = (g_app->state != APP_IDLE);
#if NODE_ENABLE_WAV_RECORDER
  if (inmp441_isRecording() || inmp441_isAutoCaptureEnabled() || inmp441_isStreaming())
    mic_needed = true;
#endif
  inmp441_setActive(mic_needed);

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
    // Do thoi gian xu ly DSP+AI (CHECK = 10.0s thu 3 cua so chong + blk_cham ms cham).
    if (dt > 200000UL) {
      Serial.printf("[TIM] blk_cham=%lums (rec=10.0s) ev=%s\n", dt / 1000UL, ev_name(e));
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
    if (s_auto.running) {
      // Nghe tu dong: giu nguyen man hinh thong so.
    } else if (g_app->state == APP_CHECK_REC) {
      show_state(g_app->state);
    } else if (g_app->state == APP_MONITOR) {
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
    if (g_prev_state == APP_MONITOR && !s_auto.running) monitor_session_end(now);
    if (g_app->state == APP_MONITOR && !s_auto.running) monitor_session_begin(now);
#if NODE_ENABLE_FIREBASE
    fb_set_mode(s_auto.running ? "MONITOR" : mode_name(g_app->state));
#endif
    g_prev_state = g_app->state;
    g_prevWin = -1;   // doi trang thai: ve lai tien trinh tu dau
  }

  // Tien trinh CHECK: moi cua so DSP+model mat ~2.5s, tong ~20s -> neu OLED chi
  // ghi "Dang thu 10s..." nguoi dung tuong may treo. Ve lai moi khi so cua so
  // xong doi (khoi doi trang thai o tren khong ghi de len tien trinh).
  if (!s_auto.running && g_app->state == APP_CHECK_REC && g_app->check_win_done != g_prevWin) {
    char pbuf[24];
    snprintf(pbuf, sizeof(pbuf), "%d/%d cua so", (int)g_app->check_win_done,
             (int)APP_CHECK_WIN);
    oled_showMessage("DANG PHAN TICH", pbuf);
    g_prevWin = g_app->check_win_done;
  }

  secure_espnow_poll(now);

  // Log muc mic 10s/lan (ca IDLE de debug song hinh): RMS chuan hoa de so
  // voi nguong VAD; Z = so mau gan 0/128 (khe tu mic neu Z lon luc dang noi).
  // 03/11/2026: them lenh "quietserial" de TAT log nen lien tuc khi can doc/chup
  // man hinh Serial (log mic + thong ke WiFi chi lam man hinh chay lien tuc).
  static unsigned long lastMicLog = 0;
  if (!g_quietSerial && now - lastMicLog >= 10000UL) {
    lastMicLog = now;
    Serial.printf("[MIC] RMS=%.3f PEAK=%ld OVR=%lu RATE=%lu BLK=%.3f (VAD>=%.3f floor=%.3f) SpO2=%.1f%%\n",
                  inmp441_getRMS() / 32768.0f, (long)inmp441_getPeak(),
                  (unsigned long)inmp441_blockOverruns(),
                  (unsigned long)inmp441_getMeasuredRate(), g_blkRmsMax,
                  (double)ai_vad_eff_thresh(&g_app->vad),
                  (double)g_app->vad.noise_floor,
                  (double)(g_max_ok && max30102_hasSpO2() ? max30102_getSpO2() : -1.0f));
    g_blkRmsMax = 0.0f;
  }

#if NODE_NEED_WIFI_STA
  // ESP-NOW chung radio voi STA: reconnect doi kenh AP thi dong bo lai (60s/lan).
  if (now - lastChSync >= 60000UL) {
    lastChSync = now;
    secure_espnow_resync();
  }
#else
  (void)lastChSync;
#endif

  // Tu STOP sau 30 phut MONITOR khong event: ve IDLE (tat mic)
  if (e != AI_EV_NONE) lastActiveMs = now;
  if (!s_auto.running && g_app->state == APP_MONITOR && now - lastActiveMs >= 1800000UL) {
    Serial.println("[APP] MONITOR 30ph khong event -> tu STOP (tat mic)");
    app_ctx_reset(g_app);
    lastActiveMs = now;
  }

#if NODE_NEED_WIFI_STA
  wifi_update();
  {
    // Vua co WiFi: dong bo ngay kenh ESP-NOW theo AP (khong cho chu ky 60s).
    static bool s_wasConn = false;
    bool c = wifi_isConnected();
    if (c && !s_wasConn) {
      Serial.printf("[WIFI] OK - IP: %s, RSSI: %d dBm\n", wifi_getIP().c_str(), (int)wifi_getRSSI());
      secure_espnow_resync();
    }
    s_wasConn = c;
  }
#endif
#if NODE_ENABLE_BLYNK
  blynk_setHealth(g_max_ok ? max30102_getAverageBPM() : 0, g_max_ok && max30102_hasFinger(),
                  inmp441_getRMS(), inmp441_getMeasuredRate());
  {
    char modebuf[24];
    if (pairing_active()) snprintf(modebuf, sizeof(modebuf), "GHEP NOI");
    else if (g_app->state == APP_CHECK_REC)
      snprintf(modebuf, sizeof(modebuf), "CHECK %d/%d", (int)g_app->check_win_done, (int)APP_CHECK_WIN);
    else snprintf(modebuf, sizeof(modebuf), "%s", mode_name(g_app->state));
    blynk_setStatus(modebuf, g_lastResult, g_lastPw * 100.0f,
                    g_max_ok && max30102_hasSpO2() ? max30102_getSpO2() : -1.0f);
  }
  blynk_update();
#endif

  if ((g_app->state == APP_IDLE || (s_auto.running && g_app->state == APP_MONITOR)) &&
      !pairing_active() && millis() - s_lastResultMs >= RESULT_HOLD_MS &&
      millis() - lastDisplayUpdate >= (s_auto.running ? 2 * DISPLAY_INTERVAL : DISPLAY_INTERVAL)) {
    lastDisplayUpdate = millis();
    int waveLen = inmp441_readRaw(waveBig, 8192);
    float envT = 0.0f, envH = 0.0f, envP = 0.0f;
    bool envOk = bme280_get(&envT, &envH, &envP);
    dust_info_t dust = dust_info();
    oled_setBattery((int)bat_state(), bat_voltage(), bat_percent());
    oled_update(g_max_ok ? max30102_getBPM() : 0,
                g_max_ok ? max30102_getAverageBPM() : 0,
                g_max_ok ? max30102_getIR() : 0,
                g_max_ok && max30102_hasFinger(),
                inmp441_getRMS(), inmp441_getPeak(), inmp441_getMeasuredRate(),
                waveBig, waveLen,
#if NODE_NEED_WIFI_STA
                wifi_isConnected(),
#else
                false,
#endif
#if NODE_ENABLE_BLYNK
                blynk_isConnected(), blynk_getWindowRemainingSec(),
                blynk_isWindowValidSoFar(),
#else
                false, 0UL, false,
#endif
                g_max_ok ? max30102_getSpO2() : -1.0f,
                envOk, envT, envH, envP,
                dust.usable ? (int)lroundf(dust.pm25) : -1, bat_percent());
  }
#if NODE_ENABLE_WAV_RECORDER
  wavRecorderUpdate();
#endif
}
