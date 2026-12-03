#ifndef NODE_FEATURES_H
#define NODE_FEATURES_H

// Compile-time feature flags for Patient Node.
//
// Primary local transport (ALWAYS ON):
//   Patient Node --AES-128-GCM / ESP-NOW--> Gateway --MQTT--> Dashboard PC
//
// Cloud / phone features (bat trong [env:esp32dev], tat trong [env:esp32dev_edge]):
//   - NODE_ENABLE_FIREBASE=1      : ghi canh bao + ket qua CHECK len Firestore (REST, anonymous
//                                   auth rieng cho thiet bi). KHONG bao gio upload audio.
//   - NODE_ENABLE_BLE_PROV=1      : che do ghep noi Bluetooth voi app Flutter (nap WiFi + owner).
//   - NODE_ENABLE_BLYNK=1         : trang thai realtime len app Blynk.
//   - NODE_ENABLE_WAV_RECORDER=1  : dev-only TCP WAV streamer de thu dataset (mac dinh tat).
//
// Cam bien them (can thu vien trong lib_deps cua env):
//   - NODE_ENABLE_BME280=1        : nhiet do / do am / ap suat phong (I2C chung OLED), gui kem
//                                   heartbeat + moi su kien len Firestore (devices/{D}.env).
//
// Override via platformio.ini build_flags (-DNODE_ENABLE_FIREBASE=0 ...).

#ifndef NODE_ENABLE_BLYNK
#define NODE_ENABLE_BLYNK 0
#endif

#ifndef NODE_ENABLE_FIREBASE
#define NODE_ENABLE_FIREBASE 0
#endif

#ifndef NODE_ENABLE_BLE_PROV
#define NODE_ENABLE_BLE_PROV 0
#endif

#ifndef NODE_ENABLE_WAV_RECORDER
#define NODE_ENABLE_WAV_RECORDER 0
#endif

#ifndef NODE_ENABLE_BME280
#define NODE_ENABLE_BME280 0
#endif

// Node only connects WiFi STA when at least one cloud/TCP feature is ON.
// When 0: pure ESP-NOW on fixed WIFI_CHANNEL -> zero AP scan, zero channel drift.
#define NODE_NEED_WIFI_STA \
  ((NODE_ENABLE_BLYNK) || (NODE_ENABLE_FIREBASE) || (NODE_ENABLE_BLE_PROV) || \
   (NODE_ENABLE_WAV_RECORDER))

// Phien ban firmware hien thi tren app / Firestore.
#define NODE_FW_VERSION "3.4.2"
#define NODE_MODEL_ID "v15_qfriendly_qat_int8"

#endif  // NODE_FEATURES_H
