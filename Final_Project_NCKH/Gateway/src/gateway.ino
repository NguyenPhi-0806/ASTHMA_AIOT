#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <Wire.h>

#include "secure_link.h"
#include "gw_record.h"
#include "gw_link.h"
#include "gw_env.h"
#include "gw_config.h"
#include "env_sensors.h"
#include "uplink.h"
#include "gps_parse.h"
#include "config/secrets.h"

static uint8_t s_node_mac[6];
static bool s_have_peer = false;
static Secure_Packet_t s_last_pkt;
static bool s_have_last = false;
// Counter: ghi trong ESP-NOW callback (WiFi task), doc trong loop -> volatile.
static volatile uint32_t s_events = 0, s_dups = 0, s_drops = 0, s_pub_ok = 0, s_pub_pending = 0;
static volatile uint32_t s_ack_fail = 0;
static EnvSnapshot_t s_env;
static uint32_t s_last_env = 0, s_last_status = 0;
static char s_json[512];

// Event ACCEPT cho loop publish (khong goi WiFi/MQTT trong recv callback).
#define GW_PEND_DEPTH 8
static Node_Payload_t s_pend_payload[GW_PEND_DEPTH];
static uint32_t s_pend_seq[GW_PEND_DEPTH];
static volatile int s_pend_head = 0, s_pend_tail = 0;
// Log trong callback se chan RX -> chi dat co, in o loop.
static volatile bool s_flag_drop = false, s_flag_dup = false;
static volatile uint32_t s_flag_dup_seq = 0;

static HardwareSerial GpsSerial(1);
static char s_gps_line[128];
static int s_gps_len = 0;

static void on_recv(const uint8_t *mac, const uint8_t *data, int len) {
    if (len != (int)sizeof(Secure_Packet_t)) { s_drops++; return; }
    Secure_Packet_t pkt;
    memcpy(&pkt, data, sizeof(pkt));
    Node_Payload_t pl;
    uint32_t seq = 0;
    Secure_Packet_t ack;
    gw_verdict_t v = gw_on_packet(&pkt, &pl, &seq, &ack);
    if (v == GW_DROP) { s_drops++; s_flag_drop = true; return; }
    // Hoc MAC Node tu goi dau tien de gui ACK (replay dung MAC da hoc).
    const uint8_t *reply = mac ? mac : (const uint8_t *)s_node_mac;
    if (!s_have_peer && mac) {
        memcpy(s_node_mac, mac, 6);
        esp_now_peer_info_t peer;
        memset(&peer, 0, sizeof(peer));
        memcpy(peer.peer_addr, mac, 6);
        peer.channel = WIFI_CHANNEL;
        peer.encrypt = false;
        if (esp_now_add_peer(&peer) != ESP_OK) { s_ack_fail++; s_drops++; return; }
        s_have_peer = true;
    }
    if (esp_now_send(reply, (const uint8_t *)&ack, sizeof(ack)) != ESP_OK) s_ack_fail++;
    memcpy(&s_last_pkt, &pkt, sizeof(pkt));
    s_have_last = true;
    if (v == GW_DUP) { s_dups++; s_flag_dup = true; s_flag_dup_seq = seq; return; }
    s_events++;
    int next = (s_pend_tail + 1) % GW_PEND_DEPTH;
    if (next != s_pend_head) {
        s_pend_payload[s_pend_tail] = pl;
        s_pend_seq[s_pend_tail] = seq;
        s_pend_tail = next;
    } else {
        s_pub_pending++;  // hang doi day: dem lai, khong publish (bao toan ACK)
    }
}

// Drain event da ACCEPT -> JSON -> MQTT. Chay trong loop (context WiFi an toan).
static void drain_events(void) {
    while (s_pend_head != s_pend_tail) {
        Node_Payload_t pl = s_pend_payload[s_pend_head];
        uint32_t seq = s_pend_seq[s_pend_head];
        s_pend_head = (s_pend_head + 1) % GW_PEND_DEPTH;
        int n = gw_pack_json(&pl, seq, &s_env, -100, millis(), s_json, sizeof(s_json));
        if (n > 0) {
            if (uplink_publish_record(s_json) == UPLINK_SENT) s_pub_ok++;
            else s_pub_pending++;
            Serial.printf("[GW] ACCEPT seq=%lu ev=%u conf=%u mask=%u\n",
                          (unsigned long)seq, pl.event, pl.conf, s_env.valid_mask);
        }
    }
}

static void gps_poll(void) {
    while (GpsSerial.available()) {
        char c = (char)GpsSerial.read();
        if (c == '\n') {
            s_gps_line[s_gps_len] = '\0';
            double lat, lon;
            char utc[16];
            int fix = 0;
            if (gps_parse_sentence(s_gps_line, &lat, &lon, utc, sizeof(utc), &fix) && fix) {
                env_set_gps(&s_env, 1, lat, lon, utc);
            }
            s_gps_len = 0;
        } else if (c != '\r' && s_gps_len < (int)sizeof(s_gps_line) - 1) {
            s_gps_line[s_gps_len++] = c;
        }
    }
}

void setup() {
    Serial.begin(115200);
    delay(500);
    Serial.println("ASTHMA AIoT - Gateway v3");

    static const uint8_t PSK[16] = SECURE_PSK_16;
    secure_init(PSK);

    // ESP-NOW: WiFi STA + recv callback. Gateway hoc MAC Node tu goi dau.
    // LUU Y: ESP-NOW dung WIFI_CHANNEL co dinh; uplink WiFi.begin() co the keo STA
    // sang kenh cua AP -> neu AP khac kenh, ESP-NOW mat RX. Dat AP cung kenh
    // (hoac goi esp_wifi_set_channel lai sau khi associate).
    WiFi.mode(WIFI_STA);
    WiFi.disconnect();
    if (esp_now_init() != ESP_OK) {
        Serial.println("[GW] esp_now_init FAIL");
    } else {
        esp_now_register_recv_cb(on_recv);
        esp_wifi_set_channel(WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE);
    }

    env_sensors_init();
    env_read_all(&s_env);
    Serial.printf("[GW] env mask=%u\n", s_env.valid_mask);

    GpsSerial.begin(9600, SERIAL_8N1, GW_GPS_RX, GW_GPS_TX);  // NEO-M8N

    uplink_init();
    s_last_env = millis();
    s_last_status = millis();
    Serial.println("[GW] ready");
}

void loop() {
    uint32_t now = millis();

    uplink_poll(now);
    gps_poll();
    drain_events();
    if (s_flag_drop) { s_flag_drop = false; Serial.println("[GW] DROP (tag/type)"); }
    if (s_flag_dup) { s_flag_dup = false; Serial.printf("[GW] DUP seq=%lu (ack lai)\n", (unsigned long)s_flag_dup_seq); }

    if (now - s_last_env >= GW_ENV_INTERVAL_MS) {
        s_last_env = now;
        EnvSnapshot_t fresh;
        env_read_all(&fresh);
        // Giu GPS (doc lien tuc) neu ban moi chua co fix.
        fresh.valid_mask |= (s_env.valid_mask & SENSOR_GPS_BIT3);
        fresh.lat = s_env.lat; fresh.lon = s_env.lon;
        memcpy(fresh.utc, s_env.utc, sizeof(fresh.utc));
        s_env = fresh;
    }

    if (now - s_last_status >= GW_STATUS_INTERVAL_MS) {
        s_last_status = now;
        char st[160];
        snprintf(st, sizeof(st),
                 "{\"uptime_ms\":%lu,\"events\":%lu,\"dups\":%lu,\"drops\":%lu,"
                 "\"pub_ok\":%lu,\"pub_pending\":%lu,\"wifi\":%d,\"mqtt\":%d}",
                 (unsigned long)now, (unsigned long)s_events, (unsigned long)s_dups,
                 (unsigned long)s_drops, (unsigned long)s_pub_ok, (unsigned long)s_pub_pending,
                 WiFi.status() == WL_CONNECTED, uplink_connected());
        uplink_publish_status(st);
    }

    if (Serial.available()) {
        String cmd = Serial.readStringUntil('\n');
        cmd.trim();
        if (cmd == "status") {
            Serial.printf("[GW] ev=%lu dup=%lu drop=%lu pub=%lu pend=%lu mask=%u\n",
                          (unsigned long)s_events, (unsigned long)s_dups,
                          (unsigned long)s_drops, (unsigned long)s_pub_ok,
                          (unsigned long)s_pub_pending, s_env.valid_mask);
        } else if (cmd == "replay" && s_have_last) {
            Serial.println("[GW] replay last packet (DEV-GW02)");
            on_recv(NULL, (const uint8_t *)&s_last_pkt, sizeof(s_last_pkt));
        }
    }
    delay(5);
}