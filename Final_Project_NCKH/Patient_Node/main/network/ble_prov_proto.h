#ifndef BLE_PROV_PROTO_H
#define BLE_PROV_PROTO_H
// Hop dong BLE giua Patient Node va app Flutter (logic THUAN C, test host duoc).
//
//   Ten quang ba : "ASTHMA-XXXX" (XXXX = 2 byte cuoi MAC, hex HOA)
//   Service      : a5e70001-6b1a-4f6e-9c3d-2f8b7e1d4c01
//   INFO   (read)          {"mac","fw","model","has_wifi","owner_set","device_uid"}
//   CONFIG (write, long)   {"ssid","pass","owner","name","blynk"}   (ssid rong = giu WiFi da luu)
//   STATUS (read + notify) {"state","device_uid","ip","err"}
//     state: idle|wifi_connecting|wifi_ok|wifi_fail|auth_ok|auth_fail|linking|linked|error
//     err  : wrong_password|no_ap|timeout|auth|firestore|bad_json|no_owner
// App PHAI khop chinh xac cac UUID/khoa nay (Final_Project_NCKH/mobile_app).
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "../cloud/fb_payload.h"  // fb_json_get_str, fb_buf_t, fb_put_jstr, fb_copy

#define BLE_PROV_SERVICE_UUID "a5e70001-6b1a-4f6e-9c3d-2f8b7e1d4c01"
#define BLE_PROV_INFO_UUID    "a5e70002-6b1a-4f6e-9c3d-2f8b7e1d4c01"
#define BLE_PROV_CONFIG_UUID  "a5e70003-6b1a-4f6e-9c3d-2f8b7e1d4c01"
#define BLE_PROV_STATUS_UUID  "a5e70004-6b1a-4f6e-9c3d-2f8b7e1d4c01"

typedef struct {
  char ssid[33];
  char pass[65];
  char owner[64];
  char name[48];
  char blynk[48];
} ble_prov_config_t;

// Tra ve "" neu hop le, nguoc lai ma loi theo hop dong (bad_json | no_owner).
static inline const char *ble_prov_parse_config(const char *json, ble_prov_config_t *out) {
  memset(out, 0, sizeof(*out));
  if (!json || json[0] != '{') return "bad_json";
  // owner bat buoc: thiet bi luon gan voi 1 tai khoan
  if (!fb_json_get_str(json, "owner", out->owner, sizeof(out->owner)) || strlen(out->owner) < 6)
    return "no_owner";
  // ssid/pass/name/blynk tuy chon; gia tri qua dai -> bad_json (khong cat am tham)
  if (strstr(json, "\"ssid\"") && !fb_json_get_str(json, "ssid", out->ssid, sizeof(out->ssid)))
    return "bad_json";
  if (strstr(json, "\"pass\"") && !fb_json_get_str(json, "pass", out->pass, sizeof(out->pass)))
    return "bad_json";
  if (strstr(json, "\"name\"") && !fb_json_get_str(json, "name", out->name, sizeof(out->name)))
    return "bad_json";
  if (strstr(json, "\"blynk\"") && !fb_json_get_str(json, "blynk", out->blynk, sizeof(out->blynk)))
    return "bad_json";
  // ten trong -> mac dinh
  if (!out->name[0]) fb_copy(out->name, sizeof(out->name), "Thiết bị Asthma");
  return "";
}

static inline size_t ble_prov_status_json(char *out, size_t cap, const char *state,
                                          const char *device_uid, const char *ip, const char *err) {
  fb_buf_t b;
  fb_buf_init(&b, out, cap);
  fb_puts(&b, "{\"state\":");
  fb_put_jstr(&b, state ? state : "idle");
  fb_puts(&b, ",\"device_uid\":");
  fb_put_jstr(&b, device_uid ? device_uid : "");
  fb_puts(&b, ",\"ip\":");
  fb_put_jstr(&b, ip ? ip : "");
  fb_puts(&b, ",\"err\":");
  fb_put_jstr(&b, err ? err : "");
  fb_putc(&b, '}');
  if (b.overflow) {
    if (out && cap) out[0] = '\0';
    return 0;
  }
  return b.n;
}

static inline size_t ble_prov_info_json(char *out, size_t cap, const char *mac, const char *fw,
                                        const char *model, bool has_wifi, bool owner_set,
                                        const char *device_uid) {
  fb_buf_t b;
  fb_buf_init(&b, out, cap);
  fb_puts(&b, "{\"mac\":");
  fb_put_jstr(&b, mac);
  fb_puts(&b, ",\"fw\":");
  fb_put_jstr(&b, fw);
  fb_puts(&b, ",\"model\":");
  fb_put_jstr(&b, model);
  fb_printf(&b, ",\"has_wifi\":%s,\"owner_set\":%s,\"device_uid\":", has_wifi ? "true" : "false",
            owner_set ? "true" : "false");
  fb_put_jstr(&b, device_uid ? device_uid : "");
  fb_putc(&b, '}');
  if (b.overflow) {
    if (out && cap) out[0] = '\0';
    return 0;
  }
  return b.n;
}

// Ma ly do WiFi (WIFI_REASON_* cua ESP-IDF) -> ma loi hop dong.
static inline const char *ble_prov_wifi_err(uint8_t reason) {
  switch (reason) {
    case 2:    // AUTH_EXPIRE
    case 15:   // 4WAY_HANDSHAKE_TIMEOUT
    case 202:  // AUTH_FAIL
    case 204:  // HANDSHAKE_TIMEOUT
      return "wrong_password";
    case 201:  // NO_AP_FOUND (sai ten / WiFi 5 GHz / qua xa)
      return "no_ap";
    default:
      return "timeout";
  }
}

#endif
