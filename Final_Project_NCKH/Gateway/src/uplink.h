// MQTT uplink (WiFi + PubSubClient). Backoff thuan host-test duoc.
#ifndef UPLINK_H
#define UPLINK_H

#include <stdint.h>

// Backoff (ms) theo so lan thu: 1s,2s,4s,8s,16s cap 30s.
static inline uint32_t uplink_backoff_ms(int attempt) {
    if (attempt <= 0) return 1000u;
    if (attempt >= 5) return 30000u;
    return 1000u << attempt;  // 1<<1=2 ... 1<<4=16
}

// Ket qua publish.
#define UPLINK_SENT 0
#define UPLINK_OFFLINE (-1)

#ifdef __cplusplus
extern "C" {
#endif
int uplink_init(void);       // WiFi + MQTT client, tra 0 neu ok
void uplink_poll(uint32_t now_ms);
int uplink_connected(void);
int uplink_publish_record(const char *json);  // UPLINK_SENT / UPLINK_OFFLINE
int uplink_publish_status(const char *json);
int uplink_publish_env(const char *json);   // best-effort: khong xep hang khi offline
int uplink_queue_depth(void);    // so ban ghi cho gui lai
int uplink_queue_dropped(void);  // so ban ghi bi rot do tran
#ifdef __cplusplus
}
#endif
#endif