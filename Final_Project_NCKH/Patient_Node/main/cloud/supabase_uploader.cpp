#include "supabase_uploader.h"

#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <esp_heap_caps.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>
#include <freertos/task.h>
#include <string.h>

#include "../config/secrets.h"

#ifndef SUPABASE_URL
#define SUPABASE_URL ""
#endif

#ifndef SUPABASE_ANON_KEY
#define SUPABASE_ANON_KEY ""
#endif

#ifndef SUPABASE_BUCKET
#define SUPABASE_BUCKET "asthma-audio"
#endif

// 0 = chi JSON (mac dinh: giu am thanh o bien, bao ve rieng tu)
// 1 = WAV cho WHEEZE/SUSPECTED + CHECK (opt-in cho bac si nghe doi chung)
// 2 = WAV cho moi su kien hop le
#ifndef SUPABASE_AUDIO_MODE
#define SUPABASE_AUDIO_MODE 0
#endif

static const uint32_t SUPA_SAMPLE_RATE = 16000;
static const size_t SUPA_MAX_SAMPLES = 80000; // 5s @ 16kHz
static const size_t SUPA_WAV_HDR_BYTES = 44;
static const size_t SUPA_WAV_MAX_BYTES = SUPA_WAV_HDR_BYTES + SUPA_MAX_SAMPLES * sizeof(int16_t);

struct SupabaseJob {
  char node_id[20];
  uint32_t seq;
  uint8_t event_code;
  char event_label[16];
  uint8_t conf;
  float p_normal;
  float p_cough;
  float p_wheeze;
  int hr;
  float spo2_pct;
  bool from_check;
  bool has_audio;
  size_t wav_bytes;
  uint8_t retries;
};

static bool s_enabled = false;
static uint8_t *s_wav_buf = nullptr; // PSRAM staging buffer (160,044 bytes)
static SemaphoreHandle_t s_mtx = nullptr;
static TaskHandle_t s_task = nullptr;
static bool s_job_pending = false;
static SupabaseJob s_job;

static void write_le16(uint8_t *p, uint16_t v) {
  p[0] = (uint8_t)(v & 0xFF);
  p[1] = (uint8_t)((v >> 8) & 0xFF);
}

static void write_le32(uint8_t *p, uint32_t v) {
  p[0] = (uint8_t)(v & 0xFF);
  p[1] = (uint8_t)((v >> 8) & 0xFF);
  p[2] = (uint8_t)((v >> 16) & 0xFF);
  p[3] = (uint8_t)((v >> 24) & 0xFF);
}

static void fill_wav_header(uint8_t *hdr, uint32_t pcm_bytes) {
  memcpy(hdr + 0, "RIFF", 4);
  write_le32(hdr + 4, 36u + pcm_bytes);
  memcpy(hdr + 8, "WAVE", 4);
  memcpy(hdr + 12, "fmt ", 4);
  write_le32(hdr + 16, 16u);                  // PCM chunk size
  write_le16(hdr + 20, 1u);                   // PCM format
  write_le16(hdr + 22, 1u);                   // mono
  write_le32(hdr + 24, SUPA_SAMPLE_RATE);     // 16000 Hz
  write_le32(hdr + 28, SUPA_SAMPLE_RATE * 2); // byte rate
  write_le16(hdr + 32, 2u);                   // block align
  write_le16(hdr + 34, 16u);                  // bits per sample
  memcpy(hdr + 36, "data", 4);
  write_le32(hdr + 40, pcm_bytes);
}

static bool should_upload_audio(uint8_t event_code, bool from_check) {
  if (SUPABASE_AUDIO_MODE == 0) return false;
  if (SUPABASE_AUDIO_MODE >= 2) return true;
  // Mode 1: WHEEZE (4), SUSPECTED (3), hoac bat ky lan bam CHECK nao
  return from_check || event_code == 3 || event_code == 4;
}

static bool upload_wav(const SupabaseJob &job, const uint8_t *wav_data, char *out_url, size_t out_url_sz) {
  out_url[0] = '\0';
  if (!job.has_audio || !wav_data || job.wav_bytes <= SUPA_WAV_HDR_BYTES) return false;

  char obj_path[96];
  snprintf(obj_path, sizeof(obj_path), "%s/%s_%lu.wav",
           SUPABASE_BUCKET, job.node_id, (unsigned long)job.seq);

  String post_url = String(SUPABASE_URL) + "/storage/v1/object/" + obj_path;
  WiFiClientSecure client;
  client.setInsecure(); // Prototype TLS; co the pin root CA sau

  HTTPClient http;
  http.setTimeout(15000);
  if (!http.begin(client, post_url)) {
    Serial.println("[SUPA] storage http.begin fail");
    return false;
  }
  http.addHeader("apikey", SUPABASE_ANON_KEY);
  http.addHeader("Authorization", String("Bearer ") + SUPABASE_ANON_KEY);
  http.addHeader("Content-Type", "audio/wav");
  http.addHeader("x-upsert", "true");

  int code = http.POST((uint8_t *)wav_data, job.wav_bytes);
  String resp = (code < 200 || code >= 300) ? http.getString() : "";
  http.end();

  if (code >= 200 && code < 300) {
    snprintf(out_url, out_url_sz, "%s/storage/v1/object/public/%s", SUPABASE_URL, obj_path);
    return true;
  }
  Serial.printf("[SUPA] WAV upload HTTP=%d %s\n", code, resp.c_str());
  return false;
}

static bool upload_event_row(const SupabaseJob &job, const char *audio_url) {
  String url = String(SUPABASE_URL) + "/rest/v1/asthma_events?on_conflict=node_id,seq";
  WiFiClientSecure client;
  client.setInsecure();

  HTTPClient http;
  http.setTimeout(10000);
  if (!http.begin(client, url)) {
    Serial.println("[SUPA] rest http.begin fail");
    return false;
  }
  http.addHeader("apikey", SUPABASE_ANON_KEY);
  http.addHeader("Authorization", String("Bearer ") + SUPABASE_ANON_KEY);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("Prefer", "resolution=merge-duplicates,return=minimal");

  char hr_buf[16];
  if (job.hr > 0) snprintf(hr_buf, sizeof(hr_buf), "%d", job.hr);
  else snprintf(hr_buf, sizeof(hr_buf), "null");

  char spo2_buf[16];
  if (job.spo2_pct >= 70.0f && job.spo2_pct <= 100.0f)
    snprintf(spo2_buf, sizeof(spo2_buf), "%.1f", (double)job.spo2_pct);
  else
    snprintf(spo2_buf, sizeof(spo2_buf), "null");

  char audio_json[256];
  if (audio_url && audio_url[0] != '\0') {
    snprintf(audio_json, sizeof(audio_json), "\"%s\"", audio_url);
  } else {
    snprintf(audio_json, sizeof(audio_json), "null");
  }

  char body[512];
  snprintf(body, sizeof(body),
           "{\"node_id\":\"%s\",\"seq\":%lu,\"event_code\":%u,\"event_label\":\"%s\","
           "\"conf\":%u,\"p_normal\":%.4f,\"p_cough\":%.4f,\"p_wheeze\":%.4f,"
           "\"hr\":%s,\"spo2\":%s,\"source_mode\":\"%s\",\"audio_url\":%s}",
           job.node_id, (unsigned long)job.seq, (unsigned)job.event_code, job.event_label,
           (unsigned)job.conf, (double)job.p_normal, (double)job.p_cough, (double)job.p_wheeze,
           hr_buf, spo2_buf, job.from_check ? "CHECK" : "MONITOR", audio_json);

  int code = http.POST((uint8_t *)body, strlen(body));
  String resp = (code < 200 || code >= 300) ? http.getString() : "";
  http.end();

  if (code >= 200 && code < 300) {
    Serial.printf("[SUPA] OK seq=%lu ev=%s wav=%s\n",
                  (unsigned long)job.seq, job.event_label,
                  (audio_url && audio_url[0]) ? "YES" : "NO");
    return true;
  }
  Serial.printf("[SUPA] ROW HTTP=%d %s\n", code, resp.c_str());
  return false;
}

static void supabase_task(void *arg) {
  (void)arg;
  for (;;) {
    ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(1000));
    if (!s_job_pending) continue;

    if (WiFi.status() != WL_CONNECTED) {
      // Cho WiFi co lai (giu job moi nhat, khong mat ngay)
      vTaskDelay(pdMS_TO_TICKS(2000));
      continue;
    }

    SupabaseJob cur;
    bool got = false;
    if (xSemaphoreTake(s_mtx, pdMS_TO_TICKS(200)) == pdTRUE) {
      if (s_job_pending) {
        cur = s_job;
        got = true;
      }
      xSemaphoreGive(s_mtx);
    }
    if (!got) continue;

    // Upload WAV (doc truc tiep tu s_wav_buf khi task nay dang so huu)
    char audio_url[224];
    audio_url[0] = '\0';
    if (cur.has_audio) {
      upload_wav(cur, s_wav_buf, audio_url, sizeof(audio_url));
    }
    bool ok = upload_event_row(cur, audio_url);

    if (xSemaphoreTake(s_mtx, pdMS_TO_TICKS(200)) == pdTRUE) {
      // Chi xoa pending neu khong co job moi hon chen vao luc dang upload
      if (s_job.seq == cur.seq) {
        if (ok) {
          s_job_pending = false;
        } else {
          s_job.retries++;
          if (s_job.retries >= 3) {
            Serial.printf("[SUPA] bo qua seq=%lu sau 3 lan loi (free_heap=%u)\n",
                          (unsigned long)cur.seq, (unsigned)ESP.getFreeHeap());
            s_job_pending = false;
          }
        }
      }
      xSemaphoreGive(s_mtx);
    }
    if (!ok) vTaskDelay(pdMS_TO_TICKS(3000));
  }
}

bool supabase_init(void) {
  if (strlen(SUPABASE_URL) < 10 || strlen(SUPABASE_ANON_KEY) < 20) {
    Serial.println("[SUPA] chua cau hinh SUPABASE_URL/KEY trong secrets.h -> tat");
    s_enabled = false;
    return false;
  }
  s_wav_buf = (uint8_t *)heap_caps_malloc(SUPA_WAV_MAX_BYTES,
                                          MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (!s_wav_buf) {
    Serial.println("[SUPA] FAIL: PSRAM malloc WAV buffer");
    s_enabled = false;
    return false;
  }
  s_mtx = xSemaphoreCreateMutex();
  if (!s_mtx) {
    s_enabled = false;
    return false;
  }
  BaseType_t rc = xTaskCreatePinnedToCore(supabase_task, "supa_up", 8192, NULL, 1, &s_task, 0);
  if (rc != pdPASS) {
    Serial.println("[SUPA] FAIL: create task");
    s_enabled = false;
    return false;
  }
  s_enabled = true;
  Serial.printf("[SUPA] SAN SANG -> %s (bucket=%s, audio_mode=%d)\n",
                SUPABASE_URL, SUPABASE_BUCKET, (int)SUPABASE_AUDIO_MODE);
  return true;
}

bool supabase_enqueue(const char *node_id, uint32_t seq, uint8_t event_code,
                      const char *event_label, uint8_t conf,
                      float p_normal, float p_cough, float p_wheeze,
                      int hr, float spo2_pct, bool from_check,
                      const int16_t *pcm, size_t n_samples) {
  if (!s_enabled || !s_mtx || !s_task) return false;
  if (xSemaphoreTake(s_mtx, pdMS_TO_TICKS(50)) != pdTRUE) return false;

  memset(&s_job, 0, sizeof(s_job));
  strncpy(s_job.node_id, node_id ? node_id : "node", sizeof(s_job.node_id) - 1);
  s_job.seq = seq;
  s_job.event_code = event_code;
  strncpy(s_job.event_label, event_label ? event_label : "UNKNOWN", sizeof(s_job.event_label) - 1);
  s_job.conf = conf;
  s_job.p_normal = p_normal;
  s_job.p_cough = p_cough;
  s_job.p_wheeze = p_wheeze;
  s_job.hr = hr;
  s_job.spo2_pct = spo2_pct;
  s_job.from_check = from_check;

  bool want_wav = should_upload_audio(event_code, from_check) && pcm != nullptr && n_samples > 0;
  if (want_wav) {
    if (n_samples > SUPA_MAX_SAMPLES) n_samples = SUPA_MAX_SAMPLES;
    uint32_t pcm_bytes = (uint32_t)(n_samples * sizeof(int16_t));
    fill_wav_header(s_wav_buf, pcm_bytes);
    memcpy(s_wav_buf + SUPA_WAV_HDR_BYTES, pcm, pcm_bytes);
    s_job.has_audio = true;
    s_job.wav_bytes = SUPA_WAV_HDR_BYTES + pcm_bytes;
  } else {
    s_job.has_audio = false;
    s_job.wav_bytes = 0;
  }
  s_job_pending = true;
  xSemaphoreGive(s_mtx);
  xTaskNotifyGive(s_task);
  return true;
}

bool supabase_isEnabled(void) {
  return s_enabled;
}
