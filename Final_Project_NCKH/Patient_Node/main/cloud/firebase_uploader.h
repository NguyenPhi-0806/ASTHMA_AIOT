#ifndef FIREBASE_UPLOADER_H
#define FIREBASE_UPLOADER_H
// Kenh Firestore cua Patient Node (thay Supabase). KHONG upload audio.
//  - Task nen (core 0) + hang doi 8 su kien: loop() khong bao gio bi chan boi HTTPS.
//  - Chi ghi su kien nguoi dung can xem (xem fb_should_upload trong fb_payload.h).
//  - Heartbeat devices/{D} (lastSeen, mode, rssi) khi khoi dong, khi doi che do, moi 15 phut.
//  - Chi hoat dong khi thiet bi da GHEP NOI (co danh tinh anonymous + ownerUid).
#include <Arduino.h>

bool fb_init(void);       // nap owner tu NVS + tao task neu secrets.h co FIREBASE_API_KEY/PROJECT_ID
bool fb_isEnabled(void);  // da cau hinh + task dang chay
bool fb_isLinked(void);   // co danh tinh + ownerUid
const char *fb_ownerUid(void);
const char *fb_deviceName(void);
const char *fb_lastError(void);  // "" neu lan gan nhat thanh cong
uint32_t fb_okCount(void);

// ev = ai_event_t; tu loc theo fb_should_upload(). Tra ve true neu da xep hang.
bool fb_enqueue_ai_event(int ev, bool from_check, float p_normal, float p_cough, float p_wheeze,
                         int conf, int hr, float spo2_pct, uint32_t seq, int bad_reason);
bool fb_enqueue_summary(uint32_t seq, uint32_t duration_sec, uint16_t n_normal, uint16_t n_cough,
                        uint16_t n_suspected, uint16_t n_wheeze, uint16_t n_bad);
// Su kien WHEEZE GIA co test=true (lenh Serial "fbtest") de thu thong bao FCM.
bool fb_enqueue_test(uint32_t seq);

// "IDLE" | "CHECK" | "MONITOR" | "SLEEP" -> ghi heartbeat khi doi.
void fb_set_mode(const char *mode);

// Dam bao thiet bi co danh tinh anonymous (dang ky neu chua co). CHAN vai giay.
bool fb_ensure_identity(char *err, size_t errcap);

// Ghep noi (CHAN vai giay, goi tu loop khi dang o che do Bluetooth): dam bao danh tinh
// anonymous, ghi devices/{D} = {ownerUid, name, mac, fw, modelId, mode}, luu owner vao NVS.
bool fb_link_owner(const char *owner_uid, const char *name, char *err, size_t errcap);

// Factory reset: xoa owner + danh tinh + hang doi.
void fb_forget(void);

#endif
