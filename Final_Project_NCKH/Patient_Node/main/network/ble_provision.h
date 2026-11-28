#ifndef BLE_PROVISION_H
#define BLE_PROVISION_H
// Che do ghep noi Bluetooth (NimBLE) voi app Flutter. Hop dong: ble_prov_proto.h.
// Chi bat khi can (giu SLEEP 3s / chua co WiFi / lenh "pair"); tat xong deinit de tra RAM
// cho TLS + AI. Callback BLE chi chep du lieu + bat co; loop() moi xu ly (khong chan host BLE).
#include <Arduino.h>

#include "ble_prov_proto.h"

// Bat quang ba "ASTHMA-XXXX" trong timeout_ms. info_json: noi dung characteristic INFO.
bool ble_prov_start(uint32_t timeout_ms, const char *info_json);
// Tat + deinit NimBLE (giai phong RAM).
void ble_prov_stop(void);
bool ble_prov_active(void);
bool ble_prov_connected(void);
// Het thoi gian ma chua ghep xong.
bool ble_prov_expired(void);
const char *ble_prov_name(void);

// Lay CONFIG vua duoc app ghi (1 lan). raw: chuoi JSON goc (khong log ra Serial vi co mat khau).
bool ble_prov_take_config(char *raw, size_t cap);

// Cap nhat STATUS (read + notify).
void ble_prov_set_status(const char *state, const char *device_uid, const char *ip, const char *err);
void ble_prov_set_info(const char *info_json);
// Gia han thoi gian ghep noi (vd. khi app vua ket noi).
void ble_prov_extend(uint32_t timeout_ms);

#endif
