#ifndef FB_PAYLOAD_H
#define FB_PAYLOAD_H
// Logic THUAN C (khong Arduino) cho kenh Firebase: chon su kien nao duoc ghi, dung JSON
// Firestore REST (:commit) va doc gia tri tu JSON tra ve. Test host: tests/test_fb_payload.py.
//
// Hop dong du lieu (khop firestore.rules + app Flutter):
//   devices/{deviceUid}                 thiet bi tu ghi: ownerUid, mac, name, fw, modelId, mode,
//                                       lastSeen(server), rssi, lastEvent{type, at, pWheeze}
//   devices/{deviceUid}/events/{docId}  thiet bi tao, KHONG sua: ownerUid, type, severity, source,
//                                       pWheeze, pNormal, pCough, conf, seq, createdAt(server),
//                                       hr?, spo2?, test?, badReason?, fw,
//                                       MONITOR_SUMMARY: durationSec, nNormal..nBad
// KHONG bao gio co audio.
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

// Ma su kien = ai_event_t (ai_infer.h); lap lai o day de header doc lap.
#define FB_EV_NORMAL 1
#define FB_EV_COUGH 2
#define FB_EV_SUSPECTED 3
#define FB_EV_WHEEZE 4
#define FB_EV_UNCERTAIN 5
#define FB_EV_BAD_AUDIO 6

// Chi ghi nhung gi nguoi dung can xem:
//  - CHECK (nguoi dung tu bam do): moi ket qua, ke ca NORMAL/BAD_AUDIO.
//  - MONITOR: chi canh bao WHEEZE/SUSPECTED (NORMAL/COUGH/UNCERTAIN/BAD_AUDIO -> chi dem vao tom tat).
static inline bool fb_should_upload(int ev, bool from_check) {
  if (ev < FB_EV_NORMAL || ev > FB_EV_BAD_AUDIO) return false;
  if (from_check) return true;
  return ev == FB_EV_SUSPECTED || ev == FB_EV_WHEEZE;
}

static inline const char *fb_type_name(int ev) {
  switch (ev) {
    case FB_EV_NORMAL: return "NORMAL";
    case FB_EV_COUGH: return "COUGH";
    case FB_EV_SUSPECTED: return "SUSPECTED";
    case FB_EV_WHEEZE: return "WHEEZE";
    case FB_EV_UNCERTAIN: return "UNCERTAIN";
    case FB_EV_BAD_AUDIO: return "BAD_AUDIO";
    default: return "UNKNOWN";
  }
}

// high = day thong bao do, watch = thong bao cam, info = chi luu lich su (khong push).
static inline const char *fb_severity(int ev) {
  if (ev == FB_EV_WHEEZE) return "high";
  if (ev == FB_EV_SUSPECTED) return "watch";
  return "info";
}

// Ma ly do BAD_AUDIO (ai_quality_t) -> ten; khop gw_record.h cua Gateway.
static inline const char *fb_bad_reason_name(int code) {
  switch (code) {
    case 1: return "TOO_QUIET";
    case 2: return "CLIPPING";
    case 3: return "RUMBLE";
    case 4: return "NOISE";
    case 5: return "INACTIVE";
    default: return "";
  }
}

typedef struct {
  char doc_id[32];
  char type[20];
  char severity[8];
  char source[8];      // "CHECK" | "MONITOR"
  float p_wheeze;
  float p_normal;
  float p_cough;
  int conf;            // 0..100
  int hr;              // <=0 = khong co
  float spo2;          // <0 = khong co (don vi %)
  uint32_t seq;
  bool test;
  char bad_reason[16];
  bool summary;        // MONITOR_SUMMARY
  uint32_t duration_sec;
  uint16_t n_normal, n_cough, n_suspected, n_wheeze, n_bad;
} fb_event_t;

static inline float fb_clamp01(float v) {
  if (!(v >= 0.0f)) return 0.0f;  // bat ca NaN
  return v > 1.0f ? 1.0f : v;
}

static inline void fb_copy(char *dst, size_t cap, const char *src) {
  if (!dst || cap == 0) return;
  if (!src) src = "";
  strncpy(dst, src, cap - 1);
  dst[cap - 1] = '\0';
}

// Su kien AI thuong. Doc id "e<seq 10 so>" -> gui lai cung seq khong tao ban sao.
static inline void fb_event_from_ai(fb_event_t *e, int ev, bool from_check, float pn, float pc,
                                    float pw, int conf, int hr, float spo2, uint32_t seq,
                                    int bad_reason) {
  memset(e, 0, sizeof(*e));
  snprintf(e->doc_id, sizeof(e->doc_id), "e%010lu", (unsigned long)seq);
  fb_copy(e->type, sizeof(e->type), fb_type_name(ev));
  fb_copy(e->severity, sizeof(e->severity), fb_severity(ev));
  fb_copy(e->source, sizeof(e->source), from_check ? "CHECK" : "MONITOR");
  e->p_wheeze = fb_clamp01(pw);
  e->p_normal = fb_clamp01(pn);
  e->p_cough = fb_clamp01(pc);
  e->conf = conf < 0 ? 0 : (conf > 100 ? 100 : conf);
  e->hr = hr > 0 && hr < 255 ? hr : 0;
  e->spo2 = (spo2 >= 50.0f && spo2 <= 100.0f) ? spo2 : -1.0f;
  e->seq = seq;
  if (ev == FB_EV_BAD_AUDIO) fb_copy(e->bad_reason, sizeof(e->bad_reason), fb_bad_reason_name(bad_reason));
}

// Tom tat 1 phien MONITOR (ghi 1 lan khi dung phien). nonce: so ngau nhien de doc id duy nhat.
static inline void fb_event_summary(fb_event_t *e, uint32_t seq, uint32_t nonce, uint32_t duration_sec,
                                    uint16_t n_normal, uint16_t n_cough, uint16_t n_suspected,
                                    uint16_t n_wheeze, uint16_t n_bad) {
  memset(e, 0, sizeof(*e));
  snprintf(e->doc_id, sizeof(e->doc_id), "m%010lu%08lx", (unsigned long)seq, (unsigned long)nonce);
  fb_copy(e->type, sizeof(e->type), "MONITOR_SUMMARY");
  fb_copy(e->severity, sizeof(e->severity), "info");
  fb_copy(e->source, sizeof(e->source), "MONITOR");
  e->summary = true;
  e->seq = seq;
  e->hr = 0;
  e->spo2 = -1.0f;
  e->duration_sec = duration_sec;
  e->n_normal = n_normal;
  e->n_cough = n_cough;
  e->n_suspected = n_suspected;
  e->n_wheeze = n_wheeze;
  e->n_bad = n_bad;
  // p_wheeze tom tat = ty le phieu khokhe trong phien (de app ve xu huong)
  uint32_t n_valid = (uint32_t)n_normal + n_cough + n_suspected + n_wheeze;
  e->p_wheeze = n_valid ? fb_clamp01(((float)n_wheeze + 0.5f * (float)n_suspected) / (float)n_valid) : 0.0f;
}

// ---------------------------------------------------------------------------------
// Bo dem ghi JSON an toan (khong bao gio tran; overflow -> bao loi, khong gui JSON cut).
typedef struct {
  char *p;
  size_t cap;
  size_t n;
  bool overflow;
} fb_buf_t;

static inline void fb_buf_init(fb_buf_t *b, char *p, size_t cap) {
  b->p = p;
  b->cap = cap;
  b->n = 0;
  b->overflow = (p == NULL || cap == 0);
  if (!b->overflow) p[0] = '\0';
}

static inline void fb_putc(fb_buf_t *b, char c) {
  if (b->overflow) return;
  if (b->n + 1 >= b->cap) { b->overflow = true; return; }
  b->p[b->n++] = c;
  b->p[b->n] = '\0';
}

static inline void fb_puts(fb_buf_t *b, const char *s) {
  while (s && *s) fb_putc(b, *s++);
}

static inline void fb_printf(fb_buf_t *b, const char *fmt, ...) {
  if (b->overflow) return;
  va_list ap;
  va_start(ap, fmt);
  int m = vsnprintf(b->p + b->n, b->cap - b->n, fmt, ap);
  va_end(ap);
  if (m < 0 || (size_t)m >= b->cap - b->n) {
    b->overflow = true;
    b->p[b->n] = '\0';
    return;
  }
  b->n += (size_t)m;
}

// Chuoi JSON co escape (UTF-8 >= 0x80 giu nguyen de ten tieng Viet dung).
static inline void fb_put_jstr(fb_buf_t *b, const char *s) {
  fb_putc(b, '"');
  for (const unsigned char *q = (const unsigned char *)(s ? s : ""); *q; q++) {
    unsigned char c = *q;
    if (c == '"') fb_puts(b, "\\\"");
    else if (c == '\\') fb_puts(b, "\\\\");
    else if (c == '\n') fb_puts(b, "\\n");
    else if (c == '\r') fb_puts(b, "\\r");
    else if (c == '\t') fb_puts(b, "\\t");
    else if (c < 0x20) fb_printf(b, "\\u%04x", (unsigned)c);
    else fb_putc(b, (char)c);
  }
  fb_putc(b, '"');
}

// Field Firestore kieu typed-value. *first theo doi dau phay.
static inline void fb_field_key(fb_buf_t *b, bool *first, const char *key) {
  if (!*first) fb_putc(b, ',');
  *first = false;
  fb_put_jstr(b, key);
  fb_putc(b, ':');
}
static inline void fb_field_str(fb_buf_t *b, bool *first, const char *key, const char *v) {
  fb_field_key(b, first, key);
  fb_puts(b, "{\"stringValue\":");
  fb_put_jstr(b, v);
  fb_putc(b, '}');
}
static inline void fb_field_int(fb_buf_t *b, bool *first, const char *key, long v) {
  fb_field_key(b, first, key);
  fb_printf(b, "{\"integerValue\":\"%ld\"}", v);
}
static inline void fb_field_dbl(fb_buf_t *b, bool *first, const char *key, double v) {
  fb_field_key(b, first, key);
  fb_printf(b, "{\"doubleValue\":%.4f}", v);
}
static inline void fb_field_bool(fb_buf_t *b, bool *first, const char *key, bool v) {
  fb_field_key(b, first, key);
  fb_printf(b, "{\"booleanValue\":%s}", v ? "true" : "false");
}

static inline void fb_doc_name(fb_buf_t *b, const char *project, const char *path_fmt, const char *a,
                               const char *c) {
  fb_puts(b, "\"projects/");
  fb_puts(b, project);
  fb_puts(b, "/databases/(default)/documents/");
  fb_printf(b, path_fmt, a, c);
  fb_putc(b, '"');
}

// Commit 1 su kien: tao devices/{D}/events/{id} (precondition exists=false -> idempotent)
// + cap nhat devices/{D}.lastEvent/lastSeen trong CUNG 1 commit nguyen tu.
// Tra ve do dai JSON, 0 neu thieu tham so / tran bo dem.
static inline size_t fb_build_event_commit(char *out, size_t cap, const char *project,
                                           const char *device_uid, const char *owner_uid,
                                           const char *fw, const fb_event_t *e) {
  if (!project || !project[0] || !device_uid || !device_uid[0] || !owner_uid || !owner_uid[0] ||
      !e || !e->doc_id[0]) {
    if (out && cap) out[0] = '\0';
    return 0;
  }
  fb_buf_t b;
  fb_buf_init(&b, out, cap);
  bool f = true;
  fb_puts(&b, "{\"writes\":[{\"update\":{\"name\":");
  fb_doc_name(&b, project, "devices/%s/events/%s", device_uid, e->doc_id);
  fb_puts(&b, ",\"fields\":{");
  fb_field_str(&b, &f, "ownerUid", owner_uid);
  fb_field_str(&b, &f, "type", e->type);
  fb_field_str(&b, &f, "severity", e->severity);
  fb_field_str(&b, &f, "source", e->source);
  fb_field_dbl(&b, &f, "pWheeze", e->p_wheeze);
  fb_field_dbl(&b, &f, "pNormal", e->p_normal);
  fb_field_dbl(&b, &f, "pCough", e->p_cough);
  fb_field_int(&b, &f, "conf", e->conf);
  fb_field_int(&b, &f, "seq", (long)e->seq);
  if (fw && fw[0]) fb_field_str(&b, &f, "fw", fw);
  if (e->hr > 0) fb_field_int(&b, &f, "hr", e->hr);
  if (e->spo2 >= 0.0f) fb_field_dbl(&b, &f, "spo2", e->spo2);
  if (e->test) fb_field_bool(&b, &f, "test", true);
  if (e->bad_reason[0]) fb_field_str(&b, &f, "badReason", e->bad_reason);
  if (e->summary) {
    fb_field_int(&b, &f, "durationSec", (long)e->duration_sec);
    fb_field_int(&b, &f, "nNormal", e->n_normal);
    fb_field_int(&b, &f, "nCough", e->n_cough);
    fb_field_int(&b, &f, "nSuspected", e->n_suspected);
    fb_field_int(&b, &f, "nWheeze", e->n_wheeze);
    fb_field_int(&b, &f, "nBad", e->n_bad);
  }
  fb_puts(&b, "}},\"currentDocument\":{\"exists\":false},"
              "\"updateTransforms\":[{\"fieldPath\":\"createdAt\",\"setToServerValue\":\"REQUEST_TIME\"}]},");
  // Ghi 2: devices/{D}
  fb_puts(&b, "{\"update\":{\"name\":");
  fb_doc_name(&b, project, "devices/%s%s", device_uid, "");
  fb_puts(&b, ",\"fields\":{\"lastEvent\":{\"mapValue\":{\"fields\":{");
  bool g = true;
  fb_field_str(&b, &g, "type", e->type);
  fb_field_dbl(&b, &g, "pWheeze", e->p_wheeze);
  fb_puts(&b, "}}}}},\"updateMask\":{\"fieldPaths\":[\"lastEvent.type\",\"lastEvent.pWheeze\"]},"
              "\"updateTransforms\":[{\"fieldPath\":\"lastEvent.at\",\"setToServerValue\":\"REQUEST_TIME\"},"
              "{\"fieldPath\":\"lastSeen\",\"setToServerValue\":\"REQUEST_TIME\"}]}");
  fb_puts(&b, "]}");
  if (b.overflow) {
    out[0] = '\0';
    return 0;
  }
  return b.n;
}

typedef struct {
  const char *owner_uid;  // NULL = khong doi
  const char *name;       // NULL = khong doi
  const char *mac;
  const char *fw;
  const char *model;
  const char *mode;       // IDLE | CHECK | MONITOR | SLEEP
  int rssi;               // 0 = khong co
} fb_device_t;

// Upsert devices/{D} (updateMask -> chi ghi cac field neu ra; tao moi neu chua co).
static inline size_t fb_build_device_commit(char *out, size_t cap, const char *project,
                                            const char *device_uid, const fb_device_t *d) {
  if (!project || !project[0] || !device_uid || !device_uid[0] || !d) {
    if (out && cap) out[0] = '\0';
    return 0;
  }
  fb_buf_t b;
  fb_buf_init(&b, out, cap);
  bool f = true;
  const char *mask[8];
  int nm = 0;
  fb_puts(&b, "{\"writes\":[{\"update\":{\"name\":");
  fb_doc_name(&b, project, "devices/%s%s", device_uid, "");
  fb_puts(&b, ",\"fields\":{");
  if (d->owner_uid) { fb_field_str(&b, &f, "ownerUid", d->owner_uid); mask[nm++] = "ownerUid"; }
  if (d->name) { fb_field_str(&b, &f, "name", d->name); mask[nm++] = "name"; }
  if (d->mac) { fb_field_str(&b, &f, "mac", d->mac); mask[nm++] = "mac"; }
  if (d->fw) { fb_field_str(&b, &f, "fw", d->fw); mask[nm++] = "fw"; }
  if (d->model) { fb_field_str(&b, &f, "modelId", d->model); mask[nm++] = "modelId"; }
  if (d->mode) { fb_field_str(&b, &f, "mode", d->mode); mask[nm++] = "mode"; }
  if (d->rssi != 0) { fb_field_int(&b, &f, "rssi", d->rssi); mask[nm++] = "rssi"; }
  fb_puts(&b, "}},\"updateMask\":{\"fieldPaths\":[");
  for (int i = 0; i < nm; i++) {
    if (i) fb_putc(&b, ',');
    fb_put_jstr(&b, mask[i]);
  }
  fb_puts(&b, "]},\"updateTransforms\":[{\"fieldPath\":\"lastSeen\",\"setToServerValue\":\"REQUEST_TIME\"}]}]}");
  if (b.overflow) {
    out[0] = '\0';
    return 0;
  }
  return b.n;
}

// ---------------------------------------------------------------------------------
// Doc gia tri chuoi "key":"value" dau tien trong JSON phang (response Google Auth / app BLE).
// Ho tro escape \" \\ \/ \n; \uXXXX ASCII. Tra ve true neu tim thay.
static inline bool fb_json_get_str(const char *json, const char *key, char *out, size_t cap) {
  if (!json || !key || !out || cap == 0) return false;
  out[0] = '\0';
  char pat[48];
  int pl = snprintf(pat, sizeof(pat), "\"%s\"", key);
  if (pl <= 0 || (size_t)pl >= sizeof(pat)) return false;
  const char *p = json;
  while ((p = strstr(p, pat)) != NULL) {
    const char *q = p + pl;
    while (*q == ' ' || *q == '\t' || *q == '\n' || *q == '\r') q++;
    if (*q != ':') { p = q; continue; }
    q++;
    while (*q == ' ' || *q == '\t' || *q == '\n' || *q == '\r') q++;
    if (*q != '"') return false;  // khong phai chuoi
    q++;
    size_t n = 0;
    while (*q && *q != '"') {
      char c = *q++;
      if (c == '\\' && *q) {
        char x = *q++;
        if (x == 'n') c = '\n';
        else if (x == 't') c = '\t';
        else if (x == 'r') c = '\r';
        else if (x == 'u' && q[0] && q[1] && q[2] && q[3]) {
          unsigned v = 0;
          if (sscanf(q, "%4x", &v) != 1) return false;
          q += 4;
          if (v < 0x80) c = (char)v;
          else if (v < 0x800) {
            if (n + 2 >= cap) return false;
            out[n++] = (char)(0xC0 | (v >> 6));
            c = (char)(0x80 | (v & 0x3F));
          } else {
            if (n + 3 >= cap) return false;
            out[n++] = (char)(0xE0 | (v >> 12));
            out[n++] = (char)(0x80 | ((v >> 6) & 0x3F));
            c = (char)(0x80 | (v & 0x3F));
          }
        } else c = x;
      }
      if (n + 1 >= cap) return false;
      out[n++] = c;
    }
    if (*q != '"') return false;
    out[n] = '\0';
    return true;
  }
  return false;
}

// x-www-form-urlencoded cho refresh token.
static inline size_t fb_urlencode(const char *in, char *out, size_t cap) {
  static const char hex[] = "0123456789ABCDEF";
  size_t n = 0;
  if (!out || cap == 0) return 0;
  for (const unsigned char *q = (const unsigned char *)(in ? in : ""); *q; q++) {
    unsigned char c = *q;
    bool safe = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
                c == '-' || c == '_' || c == '.' || c == '~';
    if (safe) {
      if (n + 1 >= cap) { out[0] = '\0'; return 0; }
      out[n++] = (char)c;
    } else {
      if (n + 3 >= cap) { out[0] = '\0'; return 0; }
      out[n++] = '%';
      out[n++] = hex[c >> 4];
      out[n++] = hex[c & 15];
    }
  }
  out[n] = '\0';
  return n;
}

#endif  // FB_PAYLOAD_H
