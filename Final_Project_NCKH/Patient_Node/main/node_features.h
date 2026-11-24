#ifndef NODE_FEATURES_H
#define NODE_FEATURES_H

// Compile-time feature flags for Patient Node (Edge-First architecture).
//
// Primary transport (ALWAYS ON):
//   Patient Node --AES-128-GCM / ESP-NOW--> Gateway --MQTT--> Backend/UI
//
// Optional secondary transports (default OFF to avoid WiFi STA/ESP-NOW radio
// contention, save battery, and keep raw audio on-device by default):
//   - NODE_ENABLE_SUPABASE=1      : Optional cloud JSON (+ opt-in WAV review)
//   - NODE_ENABLE_BLYNK=1         : Legacy Blynk telemetry (1 min interval)
//   - NODE_ENABLE_WAV_RECORDER=1  : Dev-only TCP WAV streamer for dataset capture
//
// Override via platformio.ini build_flags (-DNODE_ENABLE_SUPABASE=1 ...) or secrets.h.

#ifndef NODE_ENABLE_BLYNK
#define NODE_ENABLE_BLYNK 0
#endif

#ifndef NODE_ENABLE_SUPABASE
#define NODE_ENABLE_SUPABASE 0
#endif

#ifndef NODE_ENABLE_WAV_RECORDER
#define NODE_ENABLE_WAV_RECORDER 0
#endif

// Node only connects WiFi STA when at least one optional cloud/TCP feature is ON.
// When 0: pure ESP-NOW on fixed WIFI_CHANNEL -> zero AP scan, zero channel drift.
#define NODE_NEED_WIFI_STA \
  ((NODE_ENABLE_BLYNK) || (NODE_ENABLE_SUPABASE) || (NODE_ENABLE_WAV_RECORDER))

#endif  // NODE_FEATURES_H
