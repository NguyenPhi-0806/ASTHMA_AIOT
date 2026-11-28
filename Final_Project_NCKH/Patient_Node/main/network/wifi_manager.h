#ifndef WIFI_MANAGER_H
#define WIFI_MANAGER_H

#include <Arduino.h>

// Thong tin WiFi luu trong NVS (namespace "net"), nap tu app Flutter qua Bluetooth.
// Fallback: WIFI_SSID/WIFI_PASS trong secrets.h neu khong rong / khong phai gia tri mau.

// Bat WiFi STA va BAT DAU ket noi (KHONG chan). Tra ve true neu co thong tin WiFi.
bool wifi_init();

// Goi trong loop - tu reconnect khi mat ket noi.
void wifi_update();

// Luu thong tin moi vao NVS (persist=true) va ket noi lai ngay.
bool wifi_setCredentials(const char *ssid, const char *pass, bool persist);
bool wifi_hasCredentials();
void wifi_clearCredentials();
const char *wifi_getSSID();

// Ket noi va CHO toi da timeout_ms (dung khi ghep noi qua Bluetooth).
// Tra ve true khi co IP. reason_out: ma ly do mat ket noi cuoi cung (WIFI_REASON_*), 0 neu khong co.
bool wifi_connectBlocking(uint32_t timeout_ms, uint8_t *reason_out);

// Ma ly do mat ket noi gan nhat (WIFI_REASON_* cua ESP-IDF), 0 neu chua co.
uint8_t wifi_lastDisconnectReason();

// 03/11/2026: lenh "quietserial" (main.ino) bat co nay -> wifi_update() khong thu
// reconnect nua, nho do khong con dong log WARN "[W][WiFiGeneric.cpp] NO_AP_FOUND"
// do WiFi.begin() sinh ra (esp_log_level_set khong chan duoc dong do).
extern bool wifi_quiet_serial;

bool wifi_isConnected();

int32_t wifi_getRSSI();

String wifi_getIP();

#endif
