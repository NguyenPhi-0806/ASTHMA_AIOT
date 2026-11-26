#ifndef WIFI_MANAGER_H
#define WIFI_MANAGER_H

#include <Arduino.h>

// Ket noi WiFi (block toi da 15s). Tra ve true neu ket noi duoc.
// Neu that bai, he thong van tiep tuc chay offline.
bool wifi_init();

// Goi trong loop - tu reconnect khi mat ket noi
void wifi_update();

// 03/11/2026: lenh "quietserial" (main.ino) bat co nay -> wifi_update() khong thu
// reconnect nua, nho do khong con dong log WARN "[W][WiFiGeneric.cpp] NO_AP_FOUND"
// do WiFi.begin() sinh ra (esp_log_level_set khong chan duoc dong do).
extern bool wifi_quiet_serial;

bool wifi_isConnected();

int32_t wifi_getRSSI();

String wifi_getIP();

#endif
