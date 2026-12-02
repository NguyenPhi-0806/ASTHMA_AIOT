#include "../node_features.h"
// Chi bien dich khi bat tinh nang (NODE_ENABLE_FIREBASE); [env:esp32dev_edge] bo qua file nay.
#if NODE_ENABLE_FIREBASE

#include "firebase_uploader.h"

#include <Preferences.h>
#include <WiFi.h>
#include <esp_system.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <freertos/semphr.h>
#include <freertos/task.h>

#include "../config/secrets.h"
#include "../node_features.h"
#include "fb_payload.h"
#include "firebase_auth.h"

#ifndef FIREBASE_PROJECT_ID
#define FIREBASE_PROJECT_ID ""
#endif

#define FB_QUEUE_DEPTH 8
// 5 phut: app thay nhiet do/do am kip thoi (~288 lan ghi/ngay, xa gioi han goi mien phi).
#define FB_HEARTBEAT_MS (5UL * 60UL * 1000UL)
#define FB_MAX_RETRIES 5

enum { FB_W_OK = 0, FB_W_RETRY = 1, FB_W_DROP = 2 };

static QueueHandle_t s_q = nullptr;
static TaskHandle_t s_task = nullptr;
static SemaphoreHandle_t s_own_mtx = nullptr;
static SemaphoreHandle_t s_op_mtx = nullptr;  // s_tok/s_body dung chung giua task va fb_link_owner
static bool s_enabled = false;
static char s_owner[64] = {0};
static char s_name[48] = {0};
static char s_mode[10] = "IDLE";
static volatile bool s_mode_dirty = true;  // heartbeat ngay lan dau co WiFi
static uint32_t s_last_hb_ms = 0;
static bool s_hb_done_once = false;
static char s_last_err[24] = {0};
static uint32_t s_ok = 0;

// So do moi truong moi nhat (loop() ghi, task Firebase doc).
static portMUX_TYPE s_env_mux = portMUX_INITIALIZER_UNLOCKED;
static fb_env_t s_env = {};
static fb_batt_t s_batt = {};

static fb_env_t env_now(void) {
  fb_env_t e;
  portENTER_CRITICAL(&s_env_mux);
  e = s_env;
  portEXIT_CRITICAL(&s_env_mux);
  return e;
}

static fb_batt_t batt_now(void) {
  fb_batt_t b;
  portENTER_CRITICAL(&s_env_mux);
  b = s_batt;
  portEXIT_CRITICAL(&s_env_mux);
  return b;
}

// Bo dem lon dat static (khong tren stack task).
static char s_tok[2048];
static char s_body[3072];

static void mac_hex(char out[13]) {
  uint8_t m[6];
  WiFi.macAddress(m);
  snprintf(out, 13, "%02x%02x%02x%02x%02x%02x", m[0], m[1], m[2], m[3], m[4], m[5]);
}

static void copy_owner(char *owner, size_t ocap, char *name, size_t ncap) {
  owner[0] = name[0] = '\0';
  if (s_own_mtx && xSemaphoreTake(s_own_mtx, pdMS_TO_TICKS(1000)) == pdTRUE) {
    fb_copy(owner, ocap, s_owner);
    fb_copy(name, ncap, s_name);
    xSemaphoreGive(s_own_mtx);
  }
}

static String commit_url(void) {
  String url = "https://firestore.googleapis.com/v1/projects/";
  url += FIREBASE_PROJECT_ID;
  url += "/databases/(default)/documents:commit";
  return url;
}

// Gui 1 commit da dung trong s_body. Tra ve FB_W_*.
static int post_commit(const char *what) {
  char err[24];
  if (!fb_auth_get_token(s_tok, sizeof(s_tok), err, sizeof(err))) {
    fb_copy(s_last_err, sizeof(s_last_err), err);
    Serial.printf("[FB] %s: chua lay duoc token (%s)\n", what, err);
    return strcmp(err, "auth_revoked") == 0 ? FB_W_DROP : FB_W_RETRY;
  }
  String resp;
  int code = fb_https_post(commit_url().c_str(), "application/json", s_body, s_tok, &resp);
  if (code == 200) {
    s_last_err[0] = '\0';
    s_ok++;
    return FB_W_OK;
  }
  // Doc da ton tai (gui lai sau khi lan truoc thanh cong nhung mat phan hoi) -> coi la xong.
  if (code == 409 || (code == 400 && (resp.indexOf("ALREADY_EXISTS") >= 0 ||
                                      resp.indexOf("FAILED_PRECONDITION") >= 0))) {
    s_last_err[0] = '\0';
    return FB_W_OK;
  }
  Serial.printf("[FB] %s HTTP=%d %s\n", what, code, resp.substring(0, 200).c_str());
  if (code == 401) {
    fb_auth_invalidate_token();
    fb_copy(s_last_err, sizeof(s_last_err), "auth");
    return FB_W_RETRY;
  }
  if (code == 403) {  // rules tu choi: lech ownerUid / chua ghep noi dung
    fb_copy(s_last_err, sizeof(s_last_err), "permission");
    return FB_W_DROP;
  }
  if (code == 404) {  // chua tao Firestore database trong project
    fb_copy(s_last_err, sizeof(s_last_err), "no_database");
    return FB_W_DROP;
  }
  if (code == 400) {
    fb_copy(s_last_err, sizeof(s_last_err), "bad_request");
    return FB_W_DROP;
  }
  fb_copy(s_last_err, sizeof(s_last_err), code < 0 ? "network" : "server");
  return FB_W_RETRY;
}

static int write_device(const char *owner, const char *name, const char *mode, bool set_owner) {
  char mac[13];
  mac_hex(mac);
  fb_device_t d;
  memset(&d, 0, sizeof(d));
  d.owner_uid = set_owner ? owner : nullptr;
  d.name = (set_owner && name && name[0]) ? name : nullptr;
  d.mac = mac;
  d.fw = NODE_FW_VERSION;
  d.model = NODE_MODEL_ID;
  d.mode = mode;
  d.rssi = WiFi.isConnected() ? WiFi.RSSI() : 0;
  fb_env_t env = env_now();
  d.env = fb_env_any(&env) ? &env : nullptr;
  fb_batt_t batt = batt_now();
  d.batt = &batt;  // valid=false -> xoa so pin cu tren Firestore
  if (!fb_build_device_commit(s_body, sizeof(s_body), FIREBASE_PROJECT_ID, fb_auth_uid(), &d)) {
    fb_copy(s_last_err, sizeof(s_last_err), "payload");
    return FB_W_DROP;
  }
  return post_commit("device");
}

static int write_event(const fb_event_t *ev, const char *owner) {
  if (!fb_build_event_commit(s_body, sizeof(s_body), FIREBASE_PROJECT_ID, fb_auth_uid(), owner,
                             NODE_FW_VERSION, ev)) {
    fb_copy(s_last_err, sizeof(s_last_err), "payload");
    return FB_W_DROP;
  }
  int r = post_commit("event");
  if (r == FB_W_OK) {
    if (ev->env_kind)
      Serial.printf("[FB] OK %s %s %s (%s)\n", ev->type, ev->severity, ev->reasons, ev->doc_id);
    else
      Serial.printf("[FB] OK %s %s pW=%.3f (%s)\n", ev->type, ev->source, (double)ev->p_wheeze,
                    ev->doc_id);
  }
  return r;
}

static void fb_task(void *arg) {
  (void)arg;
  uint8_t retries = 0;
  for (;;) {
    fb_event_t ev;
    bool have = xQueuePeek(s_q, &ev, pdMS_TO_TICKS(1000)) == pdTRUE;
    if (WiFi.status() != WL_CONNECTED) {
      vTaskDelay(pdMS_TO_TICKS(2000));
      continue;
    }
    char owner[64], name[48];
    copy_owner(owner, sizeof(owner), name, sizeof(name));
    if (!owner[0] || !fb_auth_has_identity()) {
      if (have) {
        xQueueReceive(s_q, &ev, 0);
        Serial.printf("[FB] Chua ghep noi voi app -> bo su kien %s\n", ev.type);
      }
      continue;
    }

    if (xSemaphoreTake(s_op_mtx, pdMS_TO_TICKS(1000)) != pdTRUE) continue;
    // Heartbeat: lan dau co mang, khi doi che do, moi 5 phut (kem env).
    uint32_t now = millis();
    if (s_mode_dirty || !s_hb_done_once || now - s_last_hb_ms >= FB_HEARTBEAT_MS) {
      char mode[10];
      fb_copy(mode, sizeof(mode), s_mode);
      s_mode_dirty = false;
      int r = write_device(owner, name, mode, false);
      if (r == FB_W_OK) {
        s_hb_done_once = true;
        s_last_hb_ms = now;
      } else {
        // thu lai sau ~1 phut, khong chan su kien
        s_hb_done_once = true;
        s_last_hb_ms = now - FB_HEARTBEAT_MS + 60000UL;
      }
    }
    if (!have) {
      xSemaphoreGive(s_op_mtx);
      continue;
    }

    int r = write_event(&ev, owner);
    xSemaphoreGive(s_op_mtx);
    if (r == FB_W_OK || r == FB_W_DROP) {
      xQueueReceive(s_q, &ev, 0);
      if (r == FB_W_DROP) Serial.printf("[FB] Bo su kien %s (%s)\n", ev.type, s_last_err);
      retries = 0;
    } else {
      retries++;
      if (retries >= FB_MAX_RETRIES) {
        xQueueReceive(s_q, &ev, 0);
        Serial.printf("[FB] Bo su kien %s sau %d lan loi (%s)\n", ev.type, FB_MAX_RETRIES, s_last_err);
        retries = 0;
      } else {
        uint32_t backoff = 3000UL * retries;
        vTaskDelay(pdMS_TO_TICKS(backoff > 30000UL ? 30000UL : backoff));
      }
    }
  }
}

bool fb_init(void) {
  s_own_mtx = xSemaphoreCreateMutex();
  s_op_mtx = xSemaphoreCreateMutex();
  Preferences p;
  if (p.begin("own", true)) {
    p.getString("uid", s_owner, sizeof(s_owner));
    p.getString("name", s_name, sizeof(s_name));
    p.end();
  }
  fb_auth_begin();
  if (!fb_configured()) {
    Serial.println("[FB] Chua dien FIREBASE_API_KEY/FIREBASE_PROJECT_ID trong secrets.h -> tat Firebase");
    s_enabled = false;
    return false;
  }
  s_q = xQueueCreate(FB_QUEUE_DEPTH, sizeof(fb_event_t));
  if (!s_q || !s_own_mtx || !s_op_mtx) {
    s_enabled = false;
    return false;
  }
  // 12KB stack: bat tay TLS (mbedTLS) can ~7-8KB.
  if (xTaskCreatePinnedToCore(fb_task, "fb_up", 12288, NULL, 1, &s_task, 0) != pdPASS) {
    Serial.println("[FB] FAIL: create task");
    s_enabled = false;
    return false;
  }
  s_enabled = true;
  Serial.printf("[FB] San sang (project=%s, device=%s, owner=%s)\n", FIREBASE_PROJECT_ID,
                fb_auth_has_identity() ? fb_auth_uid() : "(chua co)",
                s_owner[0] ? s_owner : "(chua ghep noi)");
  return true;
}

bool fb_isEnabled(void) { return s_enabled; }

bool fb_isLinked(void) { return s_owner[0] != '\0' && fb_auth_has_identity(); }

const char *fb_ownerUid(void) { return s_owner; }

const char *fb_deviceName(void) { return s_name; }

const char *fb_lastError(void) { return s_last_err; }

uint32_t fb_okCount(void) { return s_ok; }

static bool push(const fb_event_t *e) {
  if (!s_enabled || !s_q) return false;
  if (xQueueSend(s_q, e, 0) != pdTRUE) {
    // Day: bo su kien cu nhat de giu canh bao moi nhat.
    fb_event_t old;
    xQueueReceive(s_q, &old, 0);
    Serial.printf("[FB] Hang doi day -> bo %s cu\n", old.type);
    return xQueueSend(s_q, e, 0) == pdTRUE;
  }
  return true;
}

bool fb_enqueue_ai_event(int ev, bool from_check, float p_normal, float p_cough, float p_wheeze,
                         int conf, int hr, float spo2_pct, uint32_t seq, int bad_reason) {
  if (!fb_should_upload(ev, from_check)) return false;
  fb_event_t e;
  fb_event_from_ai(&e, ev, from_check, p_normal, p_cough, p_wheeze, conf, hr, spo2_pct, seq, bad_reason);
  e.env = env_now();  // moi truong luc xay ra su kien
  return push(&e);
}

bool fb_enqueue_auto_alert(int ev, float p_normal, float p_cough, float p_wheeze, int conf, int hr,
                           float spo2_pct, uint32_t seq) {
  fb_event_t e;
  fb_event_from_ai(&e, ev, false, p_normal, p_cough, p_wheeze, conf, hr, spo2_pct, seq, 0);
  if (ev == FB_EV_COUGH) fb_copy(e.severity, sizeof(e.severity), "watch");
  e.env = env_now();
  return push(&e);
}

bool fb_enqueue_summary(uint32_t seq, uint32_t duration_sec, uint16_t n_normal, uint16_t n_cough,
                        uint16_t n_suspected, uint16_t n_wheeze, uint16_t n_bad) {
  fb_event_t e;
  fb_event_summary(&e, seq, esp_random(), duration_sec, n_normal, n_cough, n_suspected, n_wheeze, n_bad);
  e.env = env_now();
  return push(&e);
}

void fb_set_env(bool bme_ok, float t_c, float rh, float p_hpa, bool pm_ok, float pm25) {
  fb_env_t e;
  if (!bme_ok || !fb_env_set(&e, t_c, rh, p_hpa)) memset(&e, 0, sizeof(e));
  fb_env_set_pm(&e, pm_ok, pm25);
  portENTER_CRITICAL(&s_env_mux);
  s_env = e;
  portEXIT_CRITICAL(&s_env_mux);
}

void fb_set_battery(bool on_battery, float v, int pct) {
  fb_batt_t b;
  if (!on_battery || !fb_batt_set(&b, v, pct)) memset(&b, 0, sizeof(b));
  portENTER_CRITICAL(&s_env_mux);
  s_batt = b;
  portEXIT_CRITICAL(&s_env_mux);
}

bool fb_enqueue_env_event(const char *type, const char *severity, const char *reasons,
                          bool has_dp3h, float dp3h, uint32_t seq) {
  fb_event_t e;
  fb_event_env(&e, type, severity, seq, esp_random(), reasons, has_dp3h, dp3h);
  e.env = env_now();
  e.batt = batt_now();
  return push(&e);
}

bool fb_enqueue_test(uint32_t seq) {
  fb_event_t e;
  fb_event_from_ai(&e, FB_EV_WHEEZE, false, 0.08f, 0.02f, 0.90f, 90, 0, -1.0f, seq, 0);
  snprintf(e.doc_id, sizeof(e.doc_id), "t%010lu%08lx", (unsigned long)seq, (unsigned long)esp_random());
  e.test = true;
  return push(&e);
}

void fb_set_mode(const char *mode) {
  if (!mode || strncmp(mode, s_mode, sizeof(s_mode)) == 0) return;
  fb_copy(s_mode, sizeof(s_mode), mode);
  s_mode_dirty = true;
}

bool fb_ensure_identity(char *err, size_t errcap) {
  fb_copy(err, errcap, "");
  if (!fb_configured()) {
    fb_copy(err, errcap, "not_configured");
    return false;
  }
  if (!s_op_mtx || xSemaphoreTake(s_op_mtx, pdMS_TO_TICKS(30000)) != pdTRUE) {
    fb_copy(err, errcap, "busy");
    return false;
  }
  char tmp[24];
  bool ok = fb_auth_get_token(s_tok, sizeof(s_tok), tmp, sizeof(tmp));
  xSemaphoreGive(s_op_mtx);
  if (!ok) fb_copy(err, errcap, tmp[0] ? tmp : "auth");
  return ok;
}

bool fb_link_owner(const char *owner_uid, const char *name, char *err, size_t errcap) {
  fb_copy(err, errcap, "");
  if (!owner_uid || strlen(owner_uid) < 6 || strlen(owner_uid) >= sizeof(s_owner)) {
    fb_copy(err, errcap, "no_owner");
    return false;
  }
  if (!fb_configured()) {
    fb_copy(err, errcap, "not_configured");
    return false;
  }
  if (!s_op_mtx || xSemaphoreTake(s_op_mtx, pdMS_TO_TICKS(30000)) != pdTRUE) {
    fb_copy(err, errcap, "busy");
    return false;
  }
  char tmp[24];
  if (!fb_auth_get_token(s_tok, sizeof(s_tok), tmp, sizeof(tmp))) {  // dang ky anonymous neu can
    xSemaphoreGive(s_op_mtx);
    fb_copy(err, errcap, tmp[0] ? tmp : "auth");
    return false;
  }
  int r = write_device(owner_uid, name, s_mode, true);
  xSemaphoreGive(s_op_mtx);
  if (r != FB_W_OK) {
    fb_copy(err, errcap, s_last_err[0] ? s_last_err : "firestore");
    return false;
  }
  if (s_own_mtx && xSemaphoreTake(s_own_mtx, pdMS_TO_TICKS(2000)) == pdTRUE) {
    fb_copy(s_owner, sizeof(s_owner), owner_uid);
    fb_copy(s_name, sizeof(s_name), name ? name : "");
    xSemaphoreGive(s_own_mtx);
  }
  Preferences p;
  if (p.begin("own", false)) {
    p.putString("uid", owner_uid);
    p.putString("name", name ? name : "");
    p.end();
  }
  s_hb_done_once = true;
  s_last_hb_ms = millis();
  Serial.printf("[FB] Da lien ket thiet bi %s voi tai khoan %s\n", fb_auth_uid(), owner_uid);
  return true;
}

void fb_forget(void) {
  Preferences p;
  if (p.begin("own", false)) {
    p.clear();
    p.end();
  }
  if (s_own_mtx && xSemaphoreTake(s_own_mtx, pdMS_TO_TICKS(2000)) == pdTRUE) {
    s_owner[0] = s_name[0] = '\0';
    xSemaphoreGive(s_own_mtx);
  }
  if (s_q) xQueueReset(s_q);
  fb_auth_forget();
}

#endif  // NODE_ENABLE_FIREBASE
