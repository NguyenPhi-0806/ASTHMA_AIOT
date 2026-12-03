// Host test cho auto_listen.h (khi nao nghe tu dong moi bao). Chay tu thu muc Patient_Node:
//   g++ -std=c++17 -Wall -Wextra -I main tests/host/auto_listen_host.cpp -o /tmp/al && /tmp/al
#include <stdio.h>

#include "auto_listen.h"

static int g_fail = 0;
#define EXPECT(cond, msg)                            \
  do {                                               \
    if (!(cond)) {                                   \
      printf("FAIL: %s (line %d)\n", msg, __LINE__); \
      g_fail++;                                      \
    }                                                \
  } while (0)

static const uint32_t MIN = 60000u;

int main() {
  al_state_t s;

  al_init(&s);
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, 1 * MIN) == AL_NONE, "1 lan kho khe: chua bao");
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, 5 * MIN) == AL_ALERT_WHEEZE, "2 lan trong 10 phut: bao do");
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, 8 * MIN) == AL_NONE, "dang cooldown: im");
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, 36 * MIN) == AL_NONE, "het cooldown nhung moi 1 lan");
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, 37 * MIN) == AL_ALERT_WHEEZE, "lap lai sau cooldown: bao lai");

  al_init(&s);
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, 1 * MIN) == AL_NONE, "lan 1");
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, 12 * MIN) == AL_NONE, "2 lan cach 11 phut: khong bao");

  al_init(&s);
  EXPECT(al_feed(&s, AL_KIND_SUSPECTED, 1 * MIN) == AL_NONE, "nghi ngo 1");
  EXPECT(al_feed(&s, AL_KIND_SUSPECTED, 2 * MIN) == AL_NONE, "nghi ngo 2");
  EXPECT(al_feed(&s, AL_KIND_SUSPECTED, 3 * MIN) == AL_ALERT_SUSPECTED, "nghi ngo 3: bao cam");
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, 4 * MIN) == AL_NONE, "kho khe 1 trong cooldown");
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, 5 * MIN) == AL_ALERT_WHEEZE, "nang cam -> do du dang cooldown");
  EXPECT(al_feed(&s, AL_KIND_SUSPECTED, 6 * MIN) == AL_NONE, "khong ha muc xuong de bao lai");

  al_init(&s);
  for (int i = 1; i <= 4; i++)
    EXPECT(al_feed(&s, AL_KIND_COUGH, (uint32_t)i * MIN) == AL_NONE, "ho < 5 lan: chua bao");
  EXPECT(al_feed(&s, AL_KIND_COUGH, 5 * MIN) == AL_ALERT_COUGH, "ho 5 lan trong 30 phut: bao");
  EXPECT(al_feed(&s, AL_KIND_COUGH, 6 * MIN) == AL_NONE, "ho tiep: cooldown 60 phut");
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, 7 * MIN) == AL_NONE, "ho va kho khe dem rieng");

  al_init(&s);
  for (int i = 0; i < 12; i++)
    EXPECT(al_feed(&s, AL_KIND_COUGH, (uint32_t)i * 10 * MIN) == AL_NONE, "ho thua 10 phut/lan: khong bao");
  for (int i = 0; i < 50; i++)
    EXPECT(al_feed(&s, AL_KIND_OTHER, (uint32_t)(130 + i) * MIN) == AL_NONE, "binh thuong: khong bao");

  // millis() tran ve 0 giua 2 lan phat hien.
  al_init(&s);
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, 0xFFFFFFFFu - MIN) == AL_NONE, "truoc khi tran");
  EXPECT(al_feed(&s, AL_KIND_WHEEZE, MIN) == AL_ALERT_WHEEZE, "sau khi tran van dem dung");

  if (g_fail == 0) printf("PASS auto_listen\n");
  return g_fail ? 1 : 0;
}
