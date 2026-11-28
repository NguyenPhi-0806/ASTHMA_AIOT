// Luu y: secrets.h PHAI duoc include truoc BlynkSimpleEsp32.h
// vi BLYNK_TEMPLATE_ID / BLYNK_TEMPLATE_NAME phai dinh nghia san

#define BLYNK_PRINT Serial

#include "../config/secrets.h"

#ifndef BLYNK_AUTH_TOKEN
#define BLYNK_AUTH_TOKEN ""
#endif

#include <BlynkSimpleEsp32.h>
#include <Preferences.h>

#include "blynk_manager.h"

#include "../network/wifi_manager.h"

// Push suc khoe moi 1 phut - va chi tinh la hop le neu finger duoc giu
// LIEN TUC suot ca cua so 1 phut do (rut tay ra giua chung la coi nhu
// cua so do khong hop le, gui 0 / NO FINGER)
#define SEND_INTERVAL_MS 60000  // 1 phut/lan (ban cu 1000ms spam cloud + hao pin)
#define STATUS_MIN_GAP_MS 1000  // trang thai: gui ngay khi doi, toi da 1 lan/giay

// Virtual pins (tao trong Blynk Console -> Datastreams)
// V0 = Heart Rate (BPM)            Integer 0..255
// V1 = SpO2 (%)                    Double 0..100 (-1 = khong co)
// V2 = Audio RMS                   Integer
// V3 = Audio Status (chuoi)        String
// V4 = Che do / tien trinh         String  (IDLE, MONITOR, CHECK 2/3, GHEP NOI...)
// V5 = Ket qua AI gan nhat         String  (NORMAL, COUGH, SUSPECTED, WHEEZE, BAD_AUDIO)
// V6 = Kha nang khokhe (%)         Double 0..100

struct
{

  int avgBpm;

  bool finger;

  float rms;

  uint32_t audioRate;

} blynkCache = {0, false, 0, 0};

static unsigned long windowStartMs = 0;

// true suot tu dau cua so den gio - se bi ha xuong false ngay khi
// phat hien mat finger du chi 1 lan trong cua so 1 phut
static bool fingerHeldWholeWindow = true;

// Blynk.config() GIU con tro toi token -> bo dem phai song suot chuong trinh.
static char s_token[48] = {0};
static bool s_enabled = false;

static struct {
  char mode[24];
  char result[16];
  float pWheezePct;
  float spo2;
  bool dirty;
  unsigned long lastSentMs;
} s_status = {"IDLE", "-", 0.0f, -1.0f, true, 0};

static void load_token()
{
  s_token[0] = '\0';
  Preferences p;
  if (p.begin("blynk", true)) {
    p.getString("tok", s_token, sizeof(s_token));
    p.end();
  }
  if (!s_token[0] && strlen(BLYNK_AUTH_TOKEN) >= 20 &&
      strcmp(BLYNK_AUTH_TOKEN, "PASTE_TOKEN_MOI") != 0) {
    strncpy(s_token, BLYNK_AUTH_TOKEN, sizeof(s_token) - 1);
  }
}

// =========================
// INIT
// =========================

bool blynk_init()
{
  load_token();
  if (!s_token[0]) {
    Serial.println("[BLYNK] Chua co token (secrets.h hoac nap qua app) -> tat Blynk");
    s_enabled = false;
    return false;
  }

  Serial.println("[BLYNK] Configuring...");

  Blynk.config(s_token);

  // Khong goi Blynk.connect() o day de tranh block.
  // Blynk.run() trong blynk_update() se tu ket noi khi co WiFi.
  Serial.println("[BLYNK] OK (se ket noi trong loop)");
  s_enabled = true;
  return true;
}

bool blynk_setToken(const char *token)
{
  if (!token || strlen(token) < 20 || strlen(token) >= sizeof(s_token)) return false;
  Preferences p;
  if (p.begin("blynk", false)) {
    p.putString("tok", token);
    p.end();
  }
  if (s_enabled && Blynk.connected()) Blynk.disconnect();
  strncpy(s_token, token, sizeof(s_token) - 1);
  s_token[sizeof(s_token) - 1] = '\0';
  Blynk.config(s_token);
  s_enabled = true;
  s_status.dirty = true;
  Serial.println("[BLYNK] Da nhan token moi tu app");
  return true;
}

void blynk_forget()
{
  Preferences p;
  if (p.begin("blynk", false)) {
    p.clear();
    p.end();
  }
  if (s_enabled && Blynk.connected()) Blynk.disconnect();
  s_enabled = false;
  s_token[0] = '\0';
}

// =========================
// SET DATA
// =========================

void blynk_setHealth(int avgBpm, bool fingerDetected, float rms,
                     uint32_t audioRate)
{

  blynkCache.avgBpm = avgBpm;

  blynkCache.finger = fingerDetected;

  blynkCache.rms = rms;

  blynkCache.audioRate = audioRate;
}

void blynk_setStatus(const char *mode, const char *lastResult, float pWheezePct, float spo2Pct)
{
  if (mode && strncmp(mode, s_status.mode, sizeof(s_status.mode)) != 0) {
    strncpy(s_status.mode, mode, sizeof(s_status.mode) - 1);
    s_status.dirty = true;
  }
  if (lastResult && strncmp(lastResult, s_status.result, sizeof(s_status.result)) != 0) {
    strncpy(s_status.result, lastResult, sizeof(s_status.result) - 1);
    s_status.dirty = true;
  }
  if (fabsf(pWheezePct - s_status.pWheezePct) >= 0.5f) {
    s_status.pWheezePct = pWheezePct;
    s_status.dirty = true;
  }
  if (fabsf(spo2Pct - s_status.spo2) >= 0.5f) {
    s_status.spo2 = spo2Pct;
    s_status.dirty = true;
  }
}

// =========================
// UPDATE
// =========================

void blynk_update()
{

  if (!s_enabled || !wifi_isConnected())
  {

    return;
  }

  Blynk.run();

  if (!Blynk.connected())
  {

    s_status.dirty = true;  // gui lai trang thai ngay khi ket noi lai
    return;
  }

  if (s_status.dirty && millis() - s_status.lastSentMs >= STATUS_MIN_GAP_MS)
  {
    Blynk.virtualWrite(V4, s_status.mode);
    Blynk.virtualWrite(V5, s_status.result);
    Blynk.virtualWrite(V6, s_status.pWheezePct);
    Blynk.virtualWrite(V1, s_status.spo2);
    s_status.dirty = false;
    s_status.lastSentMs = millis();
  }

  // Theo doi lien tuc trong suot cua so: chi can 1 lan khong co finger
  // la coi ca cua so 1 phut nay khong hop le
  if (!blynkCache.finger)
  {

    fingerHeldWholeWindow = false;
  }

  if (millis() - windowStartMs < SEND_INTERVAL_MS)
  {

    return;
  }

  // Het 1 phut - chot ket qua cua so nay lai

  // Hop le khi: finger duoc giu suot ca cua so VA hien tai van dang co finger
  bool windowValid = fingerHeldWholeWindow && blynkCache.finger;

  int bpm = (windowValid && blynkCache.avgBpm > 0) ? blynkCache.avgBpm : 0;

  Blynk.virtualWrite(V0, bpm);

  if (windowValid)
  {

    // Co finger du 1 phut -> audio moi duoc tinh la du lieu that
    Blynk.virtualWrite(V2, (int)blynkCache.rms);

    bool audioOk =
        (blynkCache.audioRate > 14000 && blynkCache.audioRate < 18000);

    Blynk.virtualWrite(V3, audioOk ? "OK" : "NO DATA");
  }
  else
  {

    // Khong giu finger du 1 phut -> khong tinh la co thu am hop le
    Blynk.virtualWrite(V2, 0);

    Blynk.virtualWrite(V3, "NO FINGER");
  }

  // Reset lai cho cua so 1 phut tiep theo
  windowStartMs = millis();

  fingerHeldWholeWindow = true;
}

// =========================
// GETTERS
// =========================

bool blynk_isEnabled() { return s_enabled; }

bool blynk_isConnected() { return s_enabled && Blynk.connected(); }

unsigned long blynk_getWindowRemainingSec()
{

  unsigned long elapsed = millis() - windowStartMs;

  if (elapsed >= SEND_INTERVAL_MS)
  {
    return 0;
  }

  return (SEND_INTERVAL_MS - elapsed) / 1000;
}

bool blynk_isWindowValidSoFar() { return fingerHeldWholeWindow; }
