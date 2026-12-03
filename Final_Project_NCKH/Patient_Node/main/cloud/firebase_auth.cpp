#include "../node_features.h"
// Chi bien dich khi bat tinh nang (NODE_ENABLE_FIREBASE); [env:esp32dev_edge] bo qua file nay.
#if NODE_ENABLE_FIREBASE

#include "firebase_auth.h"

#include <HTTPClient.h>
#include <Preferences.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>

#include "../config/secrets.h"
#include "fb_payload.h"
#include "google_roots.h"
#include <esp_heap_caps.h>

#ifndef FIREBASE_API_KEY
#define FIREBASE_API_KEY ""
#endif
#ifndef FIREBASE_PROJECT_ID
#define FIREBASE_PROJECT_ID ""
#endif

#define FB_TOKEN_MARGIN_MS 300000UL  // lam moi khi con < 5 phut

static SemaphoreHandle_t s_http_mtx = nullptr;
static SemaphoreHandle_t s_tok_mtx = nullptr;
static char s_uid[64] = {0};
static char s_refresh[1024] = {0};
static char s_idtok[2048] = {0};
static uint32_t s_idtok_exp_ms = 0;
static bool s_has_tok = false;

bool fb_configured(void) {
  return strlen(FIREBASE_API_KEY) >= 20 && strlen(FIREBASE_PROJECT_ID) >= 4;
}

bool fb_auth_begin(void) {
  if (!s_http_mtx) s_http_mtx = xSemaphoreCreateMutex();
  if (!s_tok_mtx) s_tok_mtx = xSemaphoreCreateMutex();
  Preferences p;
  if (p.begin("fb", true)) {
    p.getString("uid", s_uid, sizeof(s_uid));
    p.getString("rt", s_refresh, sizeof(s_refresh));
    p.end();
  }
  if (!s_uid[0] || !s_refresh[0]) s_uid[0] = s_refresh[0] = '\0';
  return s_http_mtx && s_tok_mtx;
}

bool fb_auth_has_identity(void) { return s_uid[0] != '\0'; }

const char *fb_auth_uid(void) { return s_uid; }

int fb_https_post(const char *url, const char *content_type, const char *body, const char *bearer,
                  String *resp) {
  if (resp) *resp = String();
  if (WiFi.status() != WL_CONNECTED) return -10;
  if (!s_http_mtx) return -11;
  if (xSemaphoreTake(s_http_mtx, pdMS_TO_TICKS(30000)) != pdTRUE) return -12;
  int code = -13;
  {
    // TLS can ~40KB RAM TRONG, khoi lien tuc >= ~17KB (mbedTLS khong dung PSRAM) -> log de chan doan.
    log_i("[FB] heap truoc TLS: trong=%u, khoi lon nhat=%u, psram=%u",
          (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
          (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
          (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    WiFiClientSecure client;
    client.setCACert(GOOGLE_ROOT_CA_PEM);
    HTTPClient http;
    http.setReuse(false);
    http.setConnectTimeout(10000);
    http.setTimeout(15000);
    if (http.begin(client, url)) {
      http.addHeader("Content-Type", content_type);
      if (bearer && bearer[0]) {
        String a = "Bearer ";
        a += bearer;
        http.addHeader("Authorization", a);
      }
      code = http.POST((uint8_t *)body, strlen(body));
      if (code < 0) log_e("[FB] HTTPS loi %d (%s)", code, http.errorToString(code).c_str());
      if (resp && code > 0) *resp = http.getString();
      http.end();
    }
  }
  xSemaphoreGive(s_http_mtx);
  return code;
}

static void save_identity(void) {
  Preferences p;
  if (p.begin("fb", false)) {
    p.putString("uid", s_uid);
    p.putString("rt", s_refresh);
    p.end();
  }
}

static void set_token_from(const String &resp, const char *k_id, const char *k_exp) {
  char exp[16];
  if (fb_json_get_str(resp.c_str(), k_id, s_idtok, sizeof(s_idtok)) && s_idtok[0]) {
    long sec = 3600;
    if (fb_json_get_str(resp.c_str(), k_exp, exp, sizeof(exp))) sec = atol(exp);
    if (sec < 120) sec = 120;
    s_idtok_exp_ms = millis() + (uint32_t)sec * 1000UL;
    s_has_tok = true;
  } else {
    s_has_tok = false;
  }
}

static bool do_signup(char *err, size_t errcap) {
  String url = "https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=";
  url += FIREBASE_API_KEY;
  String resp;
  int code = fb_https_post(url.c_str(), "application/json", "{\"returnSecureToken\":true}", nullptr, &resp);
  if (code != 200) {
    Serial.printf("[FB] signUp anonymous HTTP=%d %s\n", code, resp.substring(0, 160).c_str());
    // ADMIN_ONLY_OPERATION / OPERATION_NOT_ALLOWED = chua bat Anonymous trong Firebase Auth
    bool disabled = code > 0 && (resp.indexOf("NOT_ALLOWED") >= 0 || resp.indexOf("ADMIN_ONLY") >= 0);
    fb_copy(err, errcap, disabled ? "anon_disabled" : (code < 0 ? "network" : "auth"));
    return false;
  }
  char uid[64], rt[1024];
  if (!fb_json_get_str(resp.c_str(), "localId", uid, sizeof(uid)) ||
      !fb_json_get_str(resp.c_str(), "refreshToken", rt, sizeof(rt))) {
    fb_copy(err, errcap, "auth");
    return false;
  }
  fb_copy(s_uid, sizeof(s_uid), uid);
  fb_copy(s_refresh, sizeof(s_refresh), rt);
  save_identity();
  set_token_from(resp, "idToken", "expiresIn");
  Serial.printf("[FB] Thiet bi da co danh tinh moi: %s\n", s_uid);
  return s_has_tok;
}

static bool do_refresh(char *err, size_t errcap) {
  String url = "https://securetoken.googleapis.com/v1/token?key=";
  url += FIREBASE_API_KEY;
  static char enc[1400];
  if (!fb_urlencode(s_refresh, enc, sizeof(enc))) {
    fb_copy(err, errcap, "auth");
    return false;
  }
  String body = "grant_type=refresh_token&refresh_token=";
  body += enc;
  String resp;
  int code = fb_https_post(url.c_str(), "application/x-www-form-urlencoded", body.c_str(), nullptr, &resp);
  if (code != 200) {
    Serial.printf("[FB] refresh token HTTP=%d %s\n", code, resp.substring(0, 160).c_str());
    if (code == 400 && (resp.indexOf("USER_NOT_FOUND") >= 0 || resp.indexOf("USER_DISABLED") >= 0 ||
                        resp.indexOf("INVALID_REFRESH_TOKEN") >= 0)) {
      // Danh tinh bi xoa tren Firebase: KHONG tu sinh danh tinh moi (se lech lien ket voi app).
      // Nguoi dung phai giu SLEEP 10s (factory reset) roi ghep noi lai.
      fb_copy(err, errcap, "auth_revoked");
    } else {
      fb_copy(err, errcap, code < 0 ? "network" : "auth");
    }
    return false;
  }
  char rt[1024];
  if (fb_json_get_str(resp.c_str(), "refresh_token", rt, sizeof(rt)) && rt[0] &&
      strcmp(rt, s_refresh) != 0) {
    fb_copy(s_refresh, sizeof(s_refresh), rt);
    save_identity();
  }
  set_token_from(resp, "id_token", "expires_in");
  if (!s_has_tok) fb_copy(err, errcap, "auth");
  return s_has_tok;
}

bool fb_auth_get_token(char *out, size_t cap, char *err, size_t errcap) {
  fb_copy(err, errcap, "");
  if (!fb_configured()) {
    fb_copy(err, errcap, "not_configured");
    return false;
  }
  if (WiFi.status() != WL_CONNECTED) {
    fb_copy(err, errcap, "no_wifi");
    return false;
  }
  if (!s_tok_mtx || xSemaphoreTake(s_tok_mtx, pdMS_TO_TICKS(60000)) != pdTRUE) {
    fb_copy(err, errcap, "busy");
    return false;
  }
  bool ok;
  if (s_has_tok && (int32_t)(s_idtok_exp_ms - millis()) > (int32_t)FB_TOKEN_MARGIN_MS) {
    ok = true;
  } else if (s_uid[0] && s_refresh[0]) {
    ok = do_refresh(err, errcap);
  } else {
    ok = do_signup(err, errcap);
  }
  if (ok) {
    if (strlen(s_idtok) + 1 > cap) {
      ok = false;
      fb_copy(err, errcap, "token_too_long");
    } else {
      fb_copy(out, cap, s_idtok);
    }
  }
  xSemaphoreGive(s_tok_mtx);
  return ok;
}

void fb_auth_invalidate_token(void) {
  if (s_tok_mtx && xSemaphoreTake(s_tok_mtx, pdMS_TO_TICKS(5000)) == pdTRUE) {
    s_has_tok = false;
    xSemaphoreGive(s_tok_mtx);
  }
}

void fb_auth_forget(void) {
  Preferences p;
  if (p.begin("fb", false)) {
    p.clear();
    p.end();
  }
  if (s_tok_mtx && xSemaphoreTake(s_tok_mtx, pdMS_TO_TICKS(5000)) == pdTRUE) {
    s_uid[0] = s_refresh[0] = s_idtok[0] = '\0';
    s_has_tok = false;
    xSemaphoreGive(s_tok_mtx);
  }
}

#endif  // NODE_ENABLE_FIREBASE
