#include "../node_features.h"
// Chi bien dich khi bat tinh nang (NODE_ENABLE_BLE_PROV); [env:esp32dev_edge] bo qua file nay.
#if NODE_ENABLE_BLE_PROV

#include "ble_provision.h"

#include <NimBLEDevice.h>
#include <WiFi.h>
#include <esp_heap_caps.h>

static bool s_active = false;
static volatile bool s_connected = false;
static uint32_t s_deadline_ms = 0;
static char s_name[16] = {0};
static NimBLECharacteristic *s_info = nullptr;
static NimBLECharacteristic *s_status = nullptr;

static portMUX_TYPE s_mux = portMUX_INITIALIZER_UNLOCKED;
static char s_cfg[600];
static volatile bool s_cfg_ready = false;

// NimBLE-Arduino 1.4.x: NimBLECharacteristic::setValue(const T&) goi setValue<T>(),
// nen voi `const char*` no ghi 4 BYTE CUA CON TRO (app doc INFO ra rac), con voi
// `char[N]` no ghi ca N byte (rac sau '\0' -> app khong giai ma duoc STATUS).
// Luon ghi chuoi bang (bytes, strlen).
static void set_text(NimBLECharacteristic *c, const char *s) {
  if (!c) return;
  if (!s) s = "";
  c->setValue((const uint8_t *)s, strlen(s));
}

class ProvServerCb : public NimBLEServerCallbacks {
  void onConnect(NimBLEServer *srv) override {
    (void)srv;
    s_connected = true;
  }
  void onDisconnect(NimBLEServer *srv) override {
    (void)srv;
    s_connected = false;
    // NimBLE tu quang ba lai sau khi mat ket noi (advertiseOnDisconnect mac dinh = true).
  }
};

class ConfigCb : public NimBLECharacteristicCallbacks {
  void onWrite(NimBLECharacteristic *c) override {
    std::string v = c->getValue();  // long write da duoc NimBLE ghep du
    if (v.size() >= sizeof(s_cfg)) v.resize(sizeof(s_cfg) - 1);
    portENTER_CRITICAL(&s_mux);
    memcpy(s_cfg, v.data(), v.size());
    s_cfg[v.size()] = '\0';
    s_cfg_ready = true;
    portEXIT_CRITICAL(&s_mux);
  }
};

static ProvServerCb s_server_cb;
static ConfigCb s_config_cb;

bool ble_prov_start(uint32_t timeout_ms, const char *info_json) {
  if (s_active) {
    ble_prov_extend(timeout_ms);
    if (info_json) ble_prov_set_info(info_json);
    return true;
  }
  uint8_t mac[6];
  WiFi.macAddress(mac);
  snprintf(s_name, sizeof(s_name), "ASTHMA-%02X%02X", mac[4], mac[5]);

  NimBLEDevice::init(s_name);
  NimBLEDevice::setMTU(247);
  NimBLEDevice::setPower(ESP_PWR_LVL_P9);
  NimBLEServer *srv = NimBLEDevice::createServer();
  srv->setCallbacks(&s_server_cb, false);
  NimBLEService *svc = srv->createService(BLE_PROV_SERVICE_UUID);
  s_info = svc->createCharacteristic(BLE_PROV_INFO_UUID, NIMBLE_PROPERTY::READ, 256);
  NimBLECharacteristic *cfg =
      svc->createCharacteristic(BLE_PROV_CONFIG_UUID, NIMBLE_PROPERTY::WRITE, 512);
  cfg->setCallbacks(&s_config_cb);
  s_status = svc->createCharacteristic(BLE_PROV_STATUS_UUID,
                                       NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::NOTIFY, 256);
  set_text(s_info, info_json ? info_json : "{}");
  char st[160];
  ble_prov_status_json(st, sizeof(st), "idle", "", "", "");
  set_text(s_status, st);
  svc->start();

  NimBLEAdvertising *adv = NimBLEDevice::getAdvertising();
  adv->addServiceUUID(BLE_PROV_SERVICE_UUID);
  adv->setScanResponse(true);  // ten "ASTHMA-XXXX" nam o scan response (goi quang ba chi 31 byte)
  adv->start();

  s_cfg_ready = false;
  s_connected = false;
  s_active = true;
  s_deadline_ms = millis() + timeout_ms;
  Serial.printf("[BLE] Che do ghep noi: %s (%lus)\n", s_name, (unsigned long)(timeout_ms / 1000));
  log_i("[BLE] heap sau khi bat BLE: trong=%u, khoi lon nhat=%u",
        (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
        (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
  return true;
}

void ble_prov_stop(void) {
  if (!s_active) return;
  s_active = false;
  s_connected = false;
  s_info = s_status = nullptr;
  NimBLEDevice::deinit(true);  // xoa toan bo + giai phong RAM host/controller
  Serial.println("[BLE] Tat che do ghep noi (da giai phong RAM)");
}

bool ble_prov_active(void) { return s_active; }

bool ble_prov_connected(void) { return s_active && s_connected; }

bool ble_prov_expired(void) {
  return s_active && (int32_t)(millis() - s_deadline_ms) >= 0;
}

const char *ble_prov_name(void) { return s_name; }

void ble_prov_extend(uint32_t timeout_ms) { s_deadline_ms = millis() + timeout_ms; }

bool ble_prov_take_config(char *raw, size_t cap) {
  if (!s_active || !s_cfg_ready || !raw || cap == 0) return false;
  portENTER_CRITICAL(&s_mux);
  strncpy(raw, s_cfg, cap - 1);
  raw[cap - 1] = '\0';
  s_cfg_ready = false;
  memset(s_cfg, 0, sizeof(s_cfg));  // khong giu mat khau WiFi trong RAM lau hon can thiet
  portEXIT_CRITICAL(&s_mux);
  return true;
}

void ble_prov_set_status(const char *state, const char *device_uid, const char *ip, const char *err) {
  if (!s_active || !s_status) return;
  char st[200];
  if (!ble_prov_status_json(st, sizeof(st), state, device_uid, ip, err)) return;
  set_text(s_status, st);
  if (s_connected) s_status->notify();
  Serial.printf("[BLE] STATUS %s\n", st);
}

void ble_prov_set_info(const char *info_json) {
  if (s_active && s_info && info_json) set_text(s_info, info_json);
}

#endif  // NODE_ENABLE_BLE_PROV
