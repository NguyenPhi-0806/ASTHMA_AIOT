#include "wifi_manager.h"

#include "../config/secrets.h"
#include <WiFi.h>

// Thu lai moi 10 giay khi mat ket noi
#define RECONNECT_INTERVAL_MS 10000

#define CONNECT_TIMEOUT_MS 15000

static unsigned long lastReconnectMs = 0;

// =========================
// INIT
// =========================

bool wifi_init()
{

  Serial.println();
  Serial.println("[WIFI] Connecting to: " + String(WIFI_SSID));

  WiFi.mode(WIFI_STA);

  WiFi.setHostname("ASTHMA-AIOT");

  WiFi.begin(WIFI_SSID, WIFI_PASS);

  unsigned long start = millis();

  while (WiFi.status() != WL_CONNECTED &&
         millis() - start < CONNECT_TIMEOUT_MS)
  {

    delay(250);

    Serial.print(".");
  }

  Serial.println();

  if (WiFi.status() == WL_CONNECTED)
  {

    Serial.printf("[WIFI] OK - IP: %s, RSSI: %d dBm\n",
                  WiFi.localIP().toString().c_str(), WiFi.RSSI());

    return true;
  }

  Serial.println("[WIFI] Khong ket noi duoc - he thong van chay offline");

  return false;
}

// =========================
// UPDATE
// =========================

// true = khong thu reconnect, khong sinh log WiFi (bat/tat bang lenh quietserial).
bool wifi_quiet_serial = false;
static bool s_wifi_stopped = false;  // WiFi da tat han vi "quietserial" (chi bat lai khi go lenh)

void wifi_update()
{

  if (WiFi.status() == WL_CONNECTED)
  {

    lastReconnectMs = millis();

    return;
  }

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
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    Serial.println("[WIFI] Bat lai WiFi.");
    return;
  }

  Serial.println("[WIFI] Mat ket noi - reconnecting...");

  WiFi.disconnect();

  WiFi.begin(WIFI_SSID, WIFI_PASS);
}

// =========================
// GETTERS
// =========================

bool wifi_isConnected() { return WiFi.status() == WL_CONNECTED; }

int32_t wifi_getRSSI() { return WiFi.RSSI(); }

String wifi_getIP() { return WiFi.localIP().toString(); }
