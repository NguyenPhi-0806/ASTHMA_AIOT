// Gateway ESP-NOW packet handler (pure logic, host-testable).
// Verify + dedup + build ACK. Khong cham phan cung (do gateway.ino lam).
#include "secure_link.h"
#include <string.h>

typedef enum {
    GW_DROP = 0,   // sai tag/version/loai -> bo, KHONG ack
    GW_ACCEPT = 1, // event hop le, ack da tao
    GW_DUP = 2     // event lap lai: van ack, nhung KHONG publish lai
} gw_verdict_t;

// Xu ly 1 packet vao.
//   ack_out: duoc ghi khi tra ve ACCEPT hoac DUP (Response cho Node).
// Tra ve verdict. ack_out chi hop le khi >= GW_ACCEPT.
static inline gw_verdict_t gw_on_packet(const Secure_Packet_t *in,
                                        Node_Payload_t *payload_out,
                                        uint32_t *seq_out,
                                        Secure_Packet_t *ack_out) {
    if (!in) return GW_DROP;
    if (ack_out) memset(ack_out, 0xFF, sizeof(*ack_out));  // sentinel: chua tao ack

    Node_Payload_t pl;
    uint32_t seq = 0;
    if (secure_decrypt(in, &pl, &seq) != 0) return GW_DROP;  // tag sai -> bo
    if (in->msg_type != SECURE_MSG_EVENT) return GW_DROP;    // gateway khong nhan Response

    // Tao ACK (Response) truoc khi xu ly dedup: Node co the da mat ACK lan dau.
    Secure_Packet_t ack;
    Node_Payload_t resp;
    memset(&resp, 0, sizeof(resp));
    resp.event = pl.event;  // echo event de Node doi chieu
    if (secure_encrypt(&resp, seq, SECURE_MSG_RESPONSE, &ack) != 0) return GW_DROP;

    int dup = secure_seen_node(secure_nid_of(&pl), seq);
    if (payload_out) *payload_out = pl;
    if (seq_out) *seq_out = seq;
    if (ack_out) *ack_out = ack;
    return dup ? GW_DUP : GW_ACCEPT;
}