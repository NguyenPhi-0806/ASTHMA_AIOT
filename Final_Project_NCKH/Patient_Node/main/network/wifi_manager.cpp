#include "wifi_manager.h"

#include "../config/secrets.h"
#include <Preferences.h>
#include <WiFi.h>

#ifndef WIFI_SSID
#define WIFI_SSID ""
#endif
#ifndef WIFI_PASS
#define WIFI_PASS ""
#endif

// Thu lai moi 10 giay khi mat ket noi
#define RECONNECT_INTERVAL_MS 10000

static unsigned long lastReconnectMs = 0;
static char s_ssid[33] = {0};
static char s_pass[65] = {0};
static volatile uint8_t s_last_reason = 0;
static bool s_event_hooked = false;

// true = khong thu reconnect, khong sinh log WiFi (bat/tat bang lenh quietserial).
bool wifi_quiet_serial = false;
static bool s_wifi_stopped = false;  // WiFi da tat han vi "quietserial" (chi bat lai khi go lenh)

// Gia tri mau trong secrets.h.example cu/moi -> coi nhu chua cau hinh.
static bool is_placeholder(const char *s) {
  return s == nullptr || s[0] == '\0' || strcmp(s, "ten_wifi_tram") == 0 ||
         strcmp(s, "your_wifi") == 0;
}

static void load_credentials() {
  Preferences p;
  s_ssid[0] = s_pass[0] = '\0';
  if (p.begin("net", true)) {
    p.getString("ssid", s_ssid, sizeof(s_ssid));
    p.getString("pass", s_pass, sizeof(s_pass));
    p.end();
  }
  if (s_ssid[0] == '\0' && !is_placeholder(WIFI_SSID)) {
    strncpy(s_ssid, WIFI_SSID, sizeof(s_ssid) - 1);
    strncpy(s_pass, WIFI_PASS, sizeof(s_pass) - 1);
  }
}

static void on_wifi_event(WiFiEvent_t event, WiFiEventInfo_t info) {
  if (event == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) {
    s_last_reason = info.wifi_sta_disconnected.reason;
  } else if (event == ARDUINO_EVENT_WIFI_STA_GOT_IP) {
    s_last_reason = 0;
  }
}

static void begin_connect() {
  if (s_ssid[0] == '\0') return;
  WiFi.begin(s_ssid, s_pass[0] ? s_pass : nullptr);
}

// =========================
// INIT
// =========================

bool wifi_init()
{
  if (!s_event_hooked) {
    WiFi.onEvent(on_wifi_event);
    s_event_hooked = true;
  }
  load_credentials();
  WiFi.mode(WIFI_STA);
  WiFi.setHostname("ASTHMA-AIOT");
  WiFi.setAutoReconnect(true);
  if (s_ssid[0] == '\0') {
    Serial.println("[WIFI] Chua co thong tin WiFi - giu nut SLEEP 3s de ghep noi qua app");
    return false;
  }
  Serial.printf("[WIFI] Dang ket noi (khong chan): %s\n", s_ssid);
  begin_connect();
  lastReconnectMs = millis();
  return true;
}

bool wifi_setCredentials(const char *ssid, const char *pass, bool persist)
{
  if (!ssid || ssid[0] == '\0' || strlen(ssid) > 32) return false;
  if (pass && strlen(pass) > 64) return false;
  strncpy(s_ssid, ssid, sizeof(s_ssid) - 1);
  s_ssid[sizeof(s_ssid) - 1] = '\0';
  strncpy(s_pass, pass ? pass : "", sizeof(s_pass) - 1);
  s_pass[sizeof(s_pass) - 1] = '\0';
  if (persist) {
    Preferences p;
    if (p.begin("net", false)) {
      p.putString("ssid", s_ssid);
      p.putString("pass", s_pass);
      p.end();
    }
  }
  s_wifi_stopped = false;
  WiFi.disconnect(false, false);
  s_last_reason = 0;
  begin_connect();
  lastReconnectMs = millis();
  return true;
}

bool wifi_hasCredentials() { return s_ssid[0] != '\0'; }

const char *wifi_getSSID() { return s_ssid; }

void wifi_clearCredentials()
{
  Preferences p;
  if (p.begin("net", false)) {
    p.clear();
    p.end();
  }
  s_ssid[0] = s_pass[0] = '\0';
  WiFi.disconnect(false, true);
}

bool wifi_connectBlocking(uint32_t timeout_ms, uint8_t *reason_out)
{
  if (reason_out) *reason_out = 0;
  if (s_ssid[0] == '\0') return false;
  if (WiFi.status() != WL_CONNECTED) begin_connect();
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < timeout_ms) {
    delay(200);
    // Sai mat khau: ESP-IDF bao AUTH_FAIL / 4WAY_HANDSHAKE_TIMEOUT som -> dung som, khong cho het gio.
    uint8_t r = s_last_reason;
    if (r == WIFI_REASON_AUTH_FAIL || r == WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT ||
        r == WIFI_REASON_HANDSHAKE_TIMEOUT) {
      if (millis() - start > 6000) break;  // cho 1 lan retry noi bo truoc khi ket luan
    }
  }
  if (reason_out) *reason_out = s_last_reason;
  lastReconnectMs = millis();
  return WiFi.status() == WL_CONNECTED;
}

uint8_t wifi_lastDisconnectReason() { return s_last_reason; }

// =========================
// UPDATE
// =========================

void wifi_update()
{

  if (WiFi.status() == WL_CONNECTED)
  {

    lastReconnectMs = millis();

    return;
  }

  if (s_ssid[0] == '\0') return;  // chua ghep noi: khong spam reconnect

  if (millis() - lastReconnectMs < RECONNECT_INTERVAL_MS)
  {

    return;
  }

  lastReconnectMs = millis();

  // 03/11/2026 "quietserial": dong "[W][WiFiGeneric.cpp:1062] _eventCallback():
  // Reason: 201 - NO_AP_FOUND" KHONG phai log cua minh ma do 2 nguon IDF sinh ra:
  //   a) WiFi.begin() ben duoi -> vong reconnect nay (da tat o day), va
  //   b) khung WiFi cua IDF tu dong retry khi khong thay AP (chi het khi khong con
  //      WiFi active). Vi vay khi quiet: go han WiFi.setAutoReconnect(false) +
  //      WiFi.disconnect(true) MOT LAN (chi lam khi vua chuyen sang quiet, khong
  //      goi lap lai trong vong lap). Dung quiet -> bat lai WiFi nhu cu.
  if (wifi_quiet_serial) {
    if (!s_wifi_stopped) {
      s_wifi_stopped = true;
      WiFi.disconnect(true /*wifioff*/, false /*erase config*/);
      WiFi.mode(WIFI_OFF);
      WiFi.setAutoReconnect(false);
      Serial.println("[WIFI] Da tat WiFi (che do quietserial). Go quietserial de bat lai.");
    }
    return;
  }
  if (s_wifi_stopped) {
    s_wifi_stopped = false;
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    begin_connect();
    Serial.println("[WIFI] Bat lai WiFi.");
    return;
  }

  Serial.println("[WIFI] Mat ket noi - reconnecting...");

  WiFi.disconnect();

  begin_connect();
}

// =========================
// GETTERS
// =========================

bool wifi_isConnected() { return WiFi.status() == WL_CONNECTED; }

int32_t wifi_getRSSI() { return WiFi.RSSI(); }

String wifi_getIP() { return WiFi.localIP().toString(); }
