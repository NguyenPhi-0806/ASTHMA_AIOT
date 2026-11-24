// MQTT uplink impl. ESP32 WiFi + PubSubClient, ho tro TLS (GW_MQTT_USE_TLS=1) + LWT.
#include "uplink.h"

#ifndef UPLINK_TEST_HOST
#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <string.h>
#include "config/secrets.h"

#if defined(GW_MQTT_USE_TLS) && GW_MQTT_USE_TLS
#include <WiFiClientSecure.h>
static WiFiClientSecure s_wifiClient;
#else
static WiFiClient s_wifiClient;
#endif
static PubSubClient s_mqtt(s_wifiClient);
static const char *LWT_TOPIC = "asthma/status";
static const char *LWT_PAYLOAD = "{\"mqtt\":0,\"offline\":1,\"lwt\":1}";
static uint32_t s_lastReconnect = 0;
static uint32_t s_lastWifiTry = 0;
static int s_attempt = 0;
static char s_clientId[40];

// Hang doi publish khi offline (JSON CompleteRecord ~<=512B).
// 32 ban x 512B = 16KB (nodemcu-32s du suc).
#define UPLINK_QUEUE_DEPTH 32
static char s_q[UPLINK_QUEUE_DEPTH][512];
static int s_qh = 0, s_qc = 0;
static int s_qdrop = 0;

static void wifi_connect(uint32_t now_ms) {
    if (WiFi.status() == WL_CONNECTED) return;
    if (now_ms - s_lastWifiTry < 5000u) return;  // khong begin lien tuc (chan associate)
    s_lastWifiTry = now_ms;
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    Serial.println("[UPLINK] WiFi connecting...");
}

static int q_push(const char *json) {
    if (s_qc >= UPLINK_QUEUE_DEPTH) { s_qdrop++; return 0; }
    int i = 0;
    for (; i < 511 && json[i]; i++) s_q[(s_qh + s_qc) % UPLINK_QUEUE_DEPTH][i] = json[i];
    s_q[(s_qh + s_qc) % UPLINK_QUEUE_DEPTH][i] = '\0';
    s_qc++;
    return 1;
}

static void q_drain(void) {
    while (s_qc > 0 && s_mqtt.connected()) {
        if (!s_mqtt.publish("asthma/events", s_q[s_qh])) break;
        s_qh = (s_qh + 1) % UPLINK_QUEUE_DEPTH;
        s_qc--;
    }
}

void uplink_poll(uint32_t now_ms) {
    if (WiFi.status() != WL_CONNECTED) {
        wifi_connect(now_ms);
        if (now_ms - s_lastReconnect >= uplink_backoff_ms(s_attempt)) {
            s_lastReconnect = now_ms;
            s_attempt++;
        }
        return;
    }
    if (s_mqtt.connected()) {
        s_attempt = 0;  // reset backoff CHI khi da ket noi (khong phai moi poll)
        s_mqtt.loop();
        q_drain();
        return;
    }
    if (now_ms - s_lastReconnect < uplink_backoff_ms(s_attempt)) return;
    s_lastReconnect = now_ms;
    bool ok;
    if (strlen(GW_MQTT_USER) > 0)
        ok = s_mqtt.connect(s_clientId, GW_MQTT_USER, GW_MQTT_PASS,
                            LWT_TOPIC, 1 /*willQoS*/, false /*willRetain*/, LWT_PAYLOAD);
    else
        ok = s_mqtt.connect(s_clientId, NULL, NULL,
                            LWT_TOPIC, 1 /*willQoS*/, false /*willRetain*/, LWT_PAYLOAD);
    if (!ok) {
        s_attempt++;
        Serial.printf("[UPLINK] MQTT fail rc=%d attempt=%d\n", s_mqtt.state(), s_attempt);
    } else {
        s_attempt = 0;
        Serial.println("[UPLINK] MQTT connected (LWT enabled)");
    }
}

int uplink_init(void) {
    uint8_t mac[6];
    WiFi.macAddress(mac);
    snprintf(s_clientId, sizeof(s_clientId), "asthma-gw-%02x%02x%02x", mac[3], mac[4], mac[5]);
    wifi_connect(millis());
#if defined(GW_MQTT_USE_TLS) && GW_MQTT_USE_TLS
#ifdef GW_MQTT_CA_CERT
    s_wifiClient.setCACert(GW_MQTT_CA_CERT);
#else
    s_wifiClient.setInsecure();  // bat buoc dien GW_MQTT_CA_CERT khi ra Internet that
#endif
#endif
    s_mqtt.setServer(GW_MQTT_HOST, GW_MQTT_PORT);
    s_mqtt.setBufferSize(1024);
    s_mqtt.setKeepAlive(30);
    return 0;
}

int uplink_connected(void) {
    return WiFi.status() == WL_CONNECTED && s_mqtt.connected();
}

int uplink_publish_record(const char *json) {
    if (!uplink_connected()) {
        q_push(json);  // giu lai, gui khi broker tro lai
        return UPLINK_OFFLINE;
    }
    if (!s_mqtt.publish("asthma/events", json)) {
        q_push(json);  // loi tam thoi -> retry, khong mat
        return UPLINK_OFFLINE;
    }
    return UPLINK_SENT;
}

int uplink_queue_depth(void) { return s_qc; }
int uplink_queue_dropped(void) { return s_qdrop; }

int uplink_publish_status(const char *json) {
    if (!uplink_connected()) return UPLINK_OFFLINE;
    return s_mqtt.publish("asthma/status", json) ? UPLINK_SENT : UPLINK_OFFLINE;
}

// Ban tin moi truong 2 phut/lan: best-effort, khong queue. Neu xep hang,
// heartbeat se chiem 32 slot va ban tin cu bi replay voi server_ts moi
// (PWA dung server_ts lam nhip song -> bao "mat ket noi" sai).
int uplink_publish_env(const char *json) {
    if (!uplink_connected()) return UPLINK_OFFLINE;
    return s_mqtt.publish("asthma/env", json) ? UPLINK_SENT : UPLINK_OFFLINE;
}

#else
int uplink_init(void) { return 0; }
void uplink_poll(uint32_t now_ms) { (void)now_ms; }
int uplink_connected(void) { return 0; }
int uplink_publish_record(const char *json) { (void)json; return UPLINK_OFFLINE; }
int uplink_publish_status(const char *json) { (void)json; return UPLINK_OFFLINE; }
int uplink_publish_env(const char *json) { (void)json; return UPLINK_OFFLINE; }
int uplink_queue_depth(void) { return 0; }
int uplink_queue_dropped(void) { return 0; }
#endif