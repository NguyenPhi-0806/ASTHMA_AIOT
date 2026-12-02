#ifndef AUTO_LISTEN_H
#define AUTO_LISTEN_H
// Nghe tu dong: khi nao thi bao cho nguoi dung. Logic THUAN C, test tren may tinh:
// tests/host/auto_listen_host.cpp.
//
// Vi sao khong bao ngay tu 1 lan phat hien: do 5-fold ICBHI, o nguong xac nhan kho khe
// precision chi ~66% (cu 3 lan bao thi khoang 1 lan sai). Nghe ca ngay ma bao tung lan
// thi nguoi dung se bi lam phien va bo qua canh bao that. Vi vay phai lap lai moi bao.
// Cac so duoi day la lua chon thiet ke, CHUA duoc bac si / thu nghiem lam sang kiem chung.
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#define AL_WHEEZE_WIN_MS (10UL * 60000UL)       // xet trong 10 phut gan nhat
#define AL_WHEEZE_NEED 2                        // >= 2 lan kho khe (muc xac nhan) -> bao do
#define AL_SUSPECT_NEED 3                       // >= 3 lan kho khe/nghi ngo       -> bao cam
#define AL_COUGH_WIN_MS (30UL * 60000UL)        // xet trong 30 phut gan nhat
#define AL_COUGH_NEED 5                         // >= 5 lan nghe thay ho           -> bao cam
#define AL_WHEEZE_COOLDOWN_MS (30UL * 60000UL)  // da bao thi im 30 phut (tru khi nang muc)
#define AL_COUGH_COOLDOWN_MS (60UL * 60000UL)   // da bao ho thi im 60 phut
#define AL_RING 8

typedef enum { AL_KIND_OTHER = 0, AL_KIND_COUGH, AL_KIND_SUSPECTED, AL_KIND_WHEEZE } al_kind_t;
typedef enum { AL_NONE = 0, AL_ALERT_COUGH, AL_ALERT_SUSPECTED, AL_ALERT_WHEEZE } al_action_t;

typedef struct {
  uint32_t t[AL_RING];
  uint8_t n, head;
} al_ring_t;

typedef struct {
  al_ring_t wheeze;   // chi kho khe muc xac nhan
  al_ring_t suspect;  // kho khe + nghi ngo
  al_ring_t cough;
  bool wheeze_sent, cough_sent;
  al_action_t wheeze_level;  // muc da bao gan nhat (de cho phep nang cam -> do)
  uint32_t wheeze_sent_ms, cough_sent_ms;
} al_state_t;

static inline void al_init(al_state_t *s) { memset(s, 0, sizeof(*s)); }

static inline void al_push(al_ring_t *r, uint32_t now) {
  r->t[r->head] = now;
  r->head = (uint8_t)((r->head + 1) % AL_RING);
  if (r->n < AL_RING) r->n++;
}

// Phep tru uint32_t van dung khi millis() tran (49 ngay).
static inline int al_count(const al_ring_t *r, uint32_t now, uint32_t win) {
  int c = 0;
  for (uint8_t i = 0; i < r->n; i++)
    if (now - r->t[i] <= win) c++;
  return c;
}

static inline al_action_t al_feed(al_state_t *s, al_kind_t k, uint32_t now) {
  if (k == AL_KIND_COUGH) {
    al_push(&s->cough, now);
    if (al_count(&s->cough, now, AL_COUGH_WIN_MS) < AL_COUGH_NEED) return AL_NONE;
    if (s->cough_sent && now - s->cough_sent_ms < AL_COUGH_COOLDOWN_MS) return AL_NONE;
    s->cough_sent = true;
    s->cough_sent_ms = now;
    return AL_ALERT_COUGH;
  }
  if (k != AL_KIND_WHEEZE && k != AL_KIND_SUSPECTED) return AL_NONE;

  if (k == AL_KIND_WHEEZE) al_push(&s->wheeze, now);
  al_push(&s->suspect, now);
  al_action_t want = AL_NONE;
  if (al_count(&s->wheeze, now, AL_WHEEZE_WIN_MS) >= AL_WHEEZE_NEED) want = AL_ALERT_WHEEZE;
  else if (al_count(&s->suspect, now, AL_WHEEZE_WIN_MS) >= AL_SUSPECT_NEED) want = AL_ALERT_SUSPECTED;
  if (want == AL_NONE) return AL_NONE;
  if (s->wheeze_sent && now - s->wheeze_sent_ms < AL_WHEEZE_COOLDOWN_MS && want <= s->wheeze_level)
    return AL_NONE;
  s->wheeze_sent = true;
  s->wheeze_sent_ms = now;
  s->wheeze_level = want;
  return want;
}
#endif
