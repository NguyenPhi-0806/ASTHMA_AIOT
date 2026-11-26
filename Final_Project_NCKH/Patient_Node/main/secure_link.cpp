// Trien khai secure_link: mbedTLS AES-128-GCM (device) / XOR (host-test).
#include "secure_link.h"
#include <string.h>

#ifndef SECURE_TEST_XOR
#include <Arduino.h>  // esp_random()
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include "mbedtls/gcm.h"
#include "config/secrets.h"
#endif

static uint8_t s_key[16];
static uint32_t s_nonce_ctr = 0;

static Secure_Packet_t s_queue[SECURE_QUEUE_DEPTH];
static int s_qhead = 0;
static int s_qcount = 0;
static int s_qdropped = 0;

static uint64_t s_seen[SECURE_SEEN_DEPTH];  // (nid<<32)|seq: dedup theo node
static int s_seen_pos = 0;
static int s_seen_n = 0;

void secure_init(const uint8_t key16[16]) {
    memcpy(s_key, key16, 16);
}

#ifdef SECURE_TEST_XOR
// XOR stream + tag gap-xor (HOST-TEST ONLY, khong bao mat).
static void xor_stream(const uint8_t nonce[12], const uint8_t *in, uint8_t *out) {
    int i;
    for (i = 0; i < 16; i++)
        out[i] = (uint8_t)(in[i] ^ s_key[i % 16] ^ nonce[i % 12] ^ (uint8_t)(i * 31 + 17));
}
static void xor_tag(const uint8_t nonce[12], const uint8_t *ct,
                    const uint8_t *rfu4, uint8_t tag[16]) {
    int i, k;
    for (i = 0; i < 16; i++)
        tag[i] = (uint8_t)(s_key[(i + 7) % 16] ^ nonce[(i + 3) % 12] ^ 0x5A);
    for (k = 0; k < 16; k++)
        tag[k % 16] ^= (uint8_t)(ct[k] ^ s_key[k % 16] ^ nonce[k % 12]);
    for (i = 0; i < 4; i++)
        tag[i] ^= rfu4[i];  // rfu thuoc du lieu xac thuc
}
static void make_nonce(uint8_t nonce[12], uint32_t seq) {
    nonce[0] = (uint8_t)(seq & 0xFF);
    nonce[1] = (uint8_t)((seq >> 8) & 0xFF);
    nonce[2] = (uint8_t)((seq >> 16) & 0xFF);
    nonce[3] = (uint8_t)((seq >> 24) & 0xFF);
    s_nonce_ctr++;
    nonce[4] = (uint8_t)(s_nonce_ctr & 0xFF);
    nonce[5] = (uint8_t)((s_nonce_ctr >> 8) & 0xFF);
    nonce[6] = (uint8_t)((s_nonce_ctr >> 16) & 0xFF);
    nonce[7] = (uint8_t)((s_nonce_ctr >> 24) & 0xFF);
    nonce[8] = 0xAA;
    nonce[9] = 0x55;
    nonce[10] = 0xA5;
    nonce[11] = 0x5A;
}
#endif

int secure_encrypt(const Node_Payload_t *in, uint32_t seq, uint8_t msg_type,
                   Secure_Packet_t *out) {
    if (!in || !out) return -9;
    uint8_t pt[16];
    memcpy(pt, in, 16);
    out->magic0 = SECURE_MAGIC0;
    out->magic1 = SECURE_MAGIC1;
    out->ver = SECURE_VERSION;
    out->msg_type = msg_type;
    out->seq = seq;
#ifdef SECURE_TEST_XOR
    make_nonce(out->nonce, seq);
    xor_stream(out->nonce, pt, out->ct);
    xor_tag(out->nonce, out->ct, out->rfu, out->tag);
#else
    uint32_t r = (uint32_t)esp_random();
    out->nonce[0] = (uint8_t)(seq & 0xFF);
    out->nonce[1] = (uint8_t)((seq >> 8) & 0xFF);
    out->nonce[2] = (uint8_t)((seq >> 16) & 0xFF);
    out->nonce[3] = (uint8_t)((seq >> 24) & 0xFF);
    out->nonce[4] = (uint8_t)(r & 0xFF);
    out->nonce[5] = (uint8_t)((r >> 8) & 0xFF);
    out->nonce[6] = (uint8_t)((r >> 16) & 0xFF);
    out->nonce[7] = (uint8_t)((r >> 24) & 0xFF);
    out->nonce[8] = 0xAA;
    out->nonce[9] = 0x55;
    out->nonce[10] = 0xA5;
    out->nonce[11] = 0x5A;
    mbedtls_gcm_context ctx;
    mbedtls_gcm_init(&ctx);
    int rc = mbedtls_gcm_setkey(&ctx, MBEDTLS_CIPHER_ID_AES, s_key, 128);
    if (rc == 0) {
        uint8_t aad[12];
        aad[0] = out->magic0;
        aad[1] = out->magic1;
        aad[2] = out->ver;
        aad[3] = out->msg_type;
        memcpy(aad + 4, &out->seq, 4);
        memcpy(aad + 8, out->rfu, 4);
        rc = mbedtls_gcm_crypt_and_tag(&ctx, MBEDTLS_GCM_ENCRYPT, 16,
                                       out->nonce, 12, aad, 12,
                                       pt, out->ct, 16, out->tag);
    }
    mbedtls_gcm_free(&ctx);
    if (rc != 0) return -1;
#endif
    out->rfu[0] = out->rfu[1] = out->rfu[2] = out->rfu[3] = 0;
    return 0;
}

int secure_decrypt(const Secure_Packet_t *in, Node_Payload_t *out, uint32_t *seq_out) {
    if (!in || !out) return -9;
    if (in->magic0 != SECURE_MAGIC0 || in->magic1 != SECURE_MAGIC1) return -2;
    if (in->ver != SECURE_VERSION) return -3;
    if (in->rfu[0] | in->rfu[1] | in->rfu[2] | in->rfu[3]) return -5;  // rfu phai 0
    uint8_t pt[16];
#ifdef SECURE_TEST_XOR
    uint8_t expect[16];
    xor_tag(in->nonce, in->ct, in->rfu, expect);
    int diff = 0, i;
    for (i = 0; i < 16; i++) diff |= (expect[i] ^ in->tag[i]);
    if (diff != 0) return -4;
    xor_stream(in->nonce, in->ct, pt);
#else
    mbedtls_gcm_context ctx;
    mbedtls_gcm_init(&ctx);
    int rc = mbedtls_gcm_setkey(&ctx, MBEDTLS_CIPHER_ID_AES, s_key, 128);
    if (rc == 0) {
        uint8_t aad[12];
        aad[0] = in->magic0;
        aad[1] = in->magic1;
        aad[2] = in->ver;
        aad[3] = in->msg_type;
        memcpy(aad + 4, &in->seq, 4);
        memcpy(aad + 8, in->rfu, 4);
        rc = mbedtls_gcm_auth_decrypt(&ctx, 16, in->nonce, 12, aad, 12,
                                      in->tag, 16, in->ct, pt);
    }
    mbedtls_gcm_free(&ctx);
    if (rc != 0) return -4;
#endif
    memcpy(out, pt, 16);
    if (seq_out) *seq_out = in->seq;
    return 0;
}

void secure_queue_clear(void) {
    s_qhead = 0;
    s_qcount = 0;
    s_qdropped = 0;
}

void secure_queue_push(const Secure_Packet_t *p) {
    if (!p) return;
    if (s_qcount < SECURE_QUEUE_DEPTH) {
        s_queue[(s_qhead + s_qcount) % SECURE_QUEUE_DEPTH] = *p;
        s_qcount++;
    } else {
        s_queue[s_qhead] = *p;  // rot cu nhat, giu moi nhat
        s_qhead = (s_qhead + 1) % SECURE_QUEUE_DEPTH;
        s_qdropped++;
    }
}

int secure_queue_pop(Secure_Packet_t *p) {
    if (s_qcount == 0) return 0;
    if (p) *p = s_queue[s_qhead];
    s_qhead = (s_qhead + 1) % SECURE_QUEUE_DEPTH;
    s_qcount--;
    return 1;
}

int secure_queue_count(void) { return s_qcount; }
int secure_queue_dropped(void) { return s_qdropped; }

int secure_seen(uint32_t seq) {
    return secure_seen_node(0, seq);  // legacy: nid=0
}

int secure_seen_node(uint32_t nid, uint32_t seq) {
    uint64_t key = ((uint64_t)nid << 32) | seq;
    int i;
    for (i = 0; i < s_seen_n; i++) {
        if (s_seen[i] == key) return 1;
    }
    s_seen[s_seen_pos] = key;
    s_seen_pos = (s_seen_pos + 1) % SECURE_SEEN_DEPTH;
    if (s_seen_n < SECURE_SEEN_DEPTH) s_seen_n++;
    return 0;
}

int secure_queue_push_front(const Secure_Packet_t *p) {
    if (!p) return -1;
    if (s_qcount >= SECURE_QUEUE_DEPTH) {
        s_qdropped++;  // het cho: dem rot thay vi mat am tham
        return -2;
    }
    s_qhead = (s_qhead + SECURE_QUEUE_DEPTH - 1) % SECURE_QUEUE_DEPTH;
    s_queue[s_qhead] = *p;
    s_qcount++;
    return 0;
}

#ifndef SECURE_TEST_XOR
// ---- ESP-NOW transport (device only) ----
#define SECURE_RETRY_MAX 3
#define SECURE_ACK_TIMEOUT_MS 250

static int s_inflight = 0;
static Secure_Packet_t s_inflight_pkt;
static uint32_t s_inflight_seq = 0;
static uint32_t s_last_send_ms = 0;
static int s_retries = 0;
static uint32_t s_last_acked = 0;
static volatile int s_send_status = -1;  // -1: chua gui, 0: fail, 1: ok

static void on_espnow_sent(const uint8_t *mac, esp_now_send_status_t status) {
    (void)mac;
    s_send_status = (status == ESP_NOW_SEND_SUCCESS) ? 1 : 0;
}

static void on_espnow_recv(const uint8_t *mac, const uint8_t *data, int len) {
    (void)mac;
    if (len != (int)sizeof(Secure_Packet_t)) return;
    Secure_Packet_t pkt;
    memcpy(&pkt, data, sizeof(pkt));
    Node_Payload_t pl;
    uint32_t seq = 0;
    if (secure_decrypt(&pkt, &pl, &seq) != 0) return;  // tag sai -> bo
    if (pkt.msg_type != SECURE_MSG_RESPONSE) return;
    if (secure_seen(seq)) return;
    s_last_acked = seq;
    if (s_inflight && seq == s_inflight_seq) s_inflight = 0;  // app-ACK
}

int secure_espnow_init(void) {
    WiFi.mode(WIFI_STA);
    // ESP-NOW phai chung kenh voi STA: dung kenh AP hien tai neu da noi,
    // chi dung WIFI_CHANNEL khi chua associate ( tranh de channel AP nhu ban cu).
    uint8_t ch = WiFi.channel();
    if (ch == 0) {
        WiFi.disconnect();
        ch = WIFI_CHANNEL;
    }
    if (esp_now_init() != ESP_OK) return -1;
    esp_now_register_send_cb(on_espnow_sent);
    esp_now_register_recv_cb(on_espnow_recv);
    esp_now_peer_info_t peer;
    memset(&peer, 0, sizeof(peer));
    const uint8_t mac[6] = GATEWAY_MAC;
    memcpy(peer.peer_addr, mac, 6);
    peer.channel = ch;
    peer.encrypt = false;  // bao mat o lop AES-GCM, khong dung ESP-NOW encrypt
    if (esp_now_add_peer(&peer) != ESP_OK) return -2;
    esp_wifi_set_channel(ch, WIFI_SECOND_CHAN_NONE);
    return 0;
}

// Dong bo lai kenh ESP-NOW theo STA (goi dinh ky: WiFi reconnect co the doi kenh).
void secure_espnow_resync(void) {
    uint8_t ch = WiFi.channel();
    if (ch == 0) ch = WIFI_CHANNEL;  // OFFLINE: ve kenh khoi tao cua peer
    esp_wifi_set_channel(ch, WIFI_SECOND_CHAN_NONE);
}

void secure_espnow_poll(uint32_t now_ms) {
    static const uint8_t mac[6] = GATEWAY_MAC;
    // Gateway chua cau hinh (MAC = broadcast placeholder): khong goi — het loi
    // "Peer channel ... send fail" spam, vi khong co ai nhan packet ca.
    if (mac[0] == 0xFF && mac[1] == 0xFF && mac[2] == 0xFF &&
        mac[3] == 0xFF && mac[4] == 0xFF && mac[5] == 0xFF) {
        return;
    }
    if (!s_inflight) {
        if (s_qcount == 0) return;
        Secure_Packet_t pkt;
        if (!secure_queue_pop(&pkt)) return;
        s_send_status = -1;
        if (esp_now_send(mac, (const uint8_t *)&pkt, sizeof(pkt)) != ESP_OK) {
            secure_queue_push_front(&pkt);
            return;
        }
        s_inflight_pkt = pkt;
        s_inflight_seq = pkt.seq;
        s_inflight = 1;
        s_retries = 0;
        s_last_send_ms = now_ms;
        return;
    }
    // Dang cho ACK (app-ACK clear s_inflight trong callback).
    if (s_send_status == 0) {
        s_send_status = -1;  // link fail -> retry ngay vong nay
        s_last_send_ms = now_ms - SECURE_ACK_TIMEOUT_MS;
    } else if (s_send_status == 1) {
        s_send_status = -1;  // link ok, tiep tuc doi app-ACK
    }
    if (now_ms - s_last_send_ms < SECURE_ACK_TIMEOUT_MS) return;
    if (s_retries >= SECURE_RETRY_MAX) {
        // Gateway chet: cho goi ket xuong cuoi (nhuong luot goi khac),
        // khong push_front gay head-of-line blocking.
        secure_queue_push(&s_inflight_pkt);
        s_inflight = 0;
        s_retries = 0;
        return;
    }
    s_retries++;
    s_last_send_ms = now_ms;
    s_send_status = -1;
    esp_now_send(mac, (const uint8_t *)&s_inflight_pkt, sizeof(s_inflight_pkt));
}

int secure_inflight(void) { return s_inflight; }
uint32_t secure_last_acked(void) { return s_last_acked; }
#endif
