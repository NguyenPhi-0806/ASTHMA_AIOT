# AES-128-GCM Link Spec (Node ↔ Gateway)

Authoritative contract. Implementation: `ASTHMA_AIOT/firmware/main/secure_link.*`
(Gateway uses a vendored copy + `tests/test_gw_vendor.py` drift guard).

## Packet wire format (56 bytes, fixed)

| Offset | Size | Field | Notes |
|---|---|---|---|
| 0 | 2 | magic `0xA5 0x5A` | framing |
| 2 | 1 | ver `1` | reject otherwise |
| 3 | 1 | message_type | `0x01` Patient Event, `0x02` Gateway Response (ACK) |
| 4 | 4 | seq (LE uint32) | per-sender counter; Node starts from `esp_random()` at boot |
| 8 | 12 | nonce | seq LE (4) + random/counter (4) + fixed tail `AA 55 A5 5A` (4) |
| 20 | 16 | ciphertext | encrypted `Node_Payload_t` (16 B) |
| 36 | 16 | auth tag | AES-GCM 128-bit tag |
| 52 | 4 | rfu | MUST be zero; covered by authentication |

## Payload (16 bytes, encrypted)

| Offset | Size | Field |
|---|---|---|
| 0 | 1 | event (`ai_event_t` 0..6) |
| 1 | 1 | conf 0..100 |
| 2 | 1 | vitals_valid |
| 3 | 1 | hr (bpm) |
| 4 | 2 | spo2 x100 (`0xFFFF` = sensor absent) |
| 6 | 10 | rfu (zero) |

## AAD (12 bytes, authenticated not encrypted)

Header bytes 0..7 (magic, ver, type, seq) + rfu bytes 52..55.
Any flip in header/rfu fails tag verification.

## Nonce discipline

Never reuse a (key, nonce) pair: seq strictly increases per sender and the
middle 4 bytes are boot-random (device) or monotonic (host test). Re-key
(`SECURE_PSK_16`, 128-bit, provisioned per Node-Gateway pair) if a repeat is
ever suspected.

## Behavior

- Wrong tag / magic / version / non-zero rfu → drop, no state change, no ACK.
- Duplicate seq → ACK again (sender may have lost it), no double-publish.
- Node retry: ESP-NOW send-status + app-ACK, 250 ms timeout, 3 retries, then
  requeue; queue depth 8, drop-oldest with counter.
- Host tests replace AES with an XOR stream (`-DSECURE_TEST_XOR`) to verify
  pack/queue/dedup/sequence LOGIC ONLY — never a security claim.
  Real-cipher verification happens on device (DEV-03/DEV-GW02).
