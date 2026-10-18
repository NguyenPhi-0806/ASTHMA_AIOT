#ifndef SECURE_LINK_H
#define SECURE_LINK_H
// Lien ket bao mat Node -> Gateway: AES-128-GCM + ESP-NOW, hang doi offline.
// Packet 56B / payload 16B (khoa truoc khi code Gateway - Plan 3 dung chung).
// Host-test: build voi -DSECURE_TEST_XOR (thay AES bang XOR, KHONG bao mat,
// chi de kiem logic pack/queue/dedup). Firmware that dung mbedTLS (Arduino core).
#include <stdint.h>
#include <stddef.h>

#define SECURE_MAGIC0 0xA5
#define SECURE_MAGIC1 0x5A
#define SECURE_VERSION 1

#define SECURE_MSG_EVENT 0x01    // Patient Event -> Gateway
#define SECURE_MSG_RESPONSE 0x02 // Gateway Response -> Node (ACK/NACK)

#define SECURE_QUEUE_DEPTH 8
#define SECURE_SEEN_DEPTH 16

typedef struct {
    uint8_t event;        // ai_event_t (0..6)
    uint8_t conf;         // do tin cay 0..100
    uint8_t vitals_valid; // 0/1
    uint8_t hr;           // bpm
    uint16_t spo2;        // SpO2 x100 (vd 9800 = 98.00%); 0xFFFF = khong co cam bien
    uint8_t rfu[10];
} Node_Payload_t;  // 16 B

typedef struct {
    uint8_t magic0, magic1, ver, msg_type;
    uint32_t seq;
    uint8_t nonce[12];
    uint8_t ct[16];
    uint8_t tag[16];
    uint8_t rfu[4];
} Secure_Packet_t;  // 56 B

#ifdef __cplusplus
extern "C" {
#endif

// key16: PSK 128-bit (device: tu secrets.h; host-test: tuy y).
void secure_init(const uint8_t key16[16]);
// Ma hoa payload -> packet (nonce moi moi goi). Tra 0 neu ok.
int secure_encrypt(const Node_Payload_t *in, uint32_t seq, uint8_t msg_type,
                   Secure_Packet_t *out);
// Xac thuc + giai ma. Tra 0 neu ok; <0 neu magic/ver/tag sai.
int secure_decrypt(const Secure_Packet_t *in, Node_Payload_t *out, uint32_t *seq_out);

// Hang doi cho offline: day vao khi gui that bai, lay ra khi co ACK/mang.
void secure_queue_clear(void);
void secure_queue_push(const Secure_Packet_t *p);  // tran -> rot cu nhat
int secure_queue_push_front(const Secure_Packet_t *p);  // tra hang doi; !=0 neu day
int secure_queue_pop(Secure_Packet_t *p);          // 1 neu co, 0 neu rong
int secure_queue_count(void);
int secure_queue_dropped(void);  // so packet bi rot tu boot

// Chong trung lap: 1 neu seq da thay (duplicate), 0 neu moi (va ghi nhan).
int secure_seen(uint32_t seq);

#ifndef SECURE_TEST_XOR
// Van chuyen ESP-NOW (device only). Gui theo FIFO, ACK 2 lop (ESP-NOW + Response).
int secure_espnow_init(void);
void secure_espnow_poll(uint32_t now_ms);  // goi moi loop: gui/retry/timeout
int secure_inflight(void);                 // 1 neu dang cho ACK
uint32_t secure_last_acked(void);          // seq ACK gan nhat (app-level)
#endif

#ifdef __cplusplus
}
#endif
#endif
