/*
 * wav_recorder.cpp  (BAN CO STREAM)
 *
 * Giu nguyen toan bo cach gui cua ban truoc (chunk 1460 byte, co timeout,
 * doi ACK "OK\n" tu PC). Them che do STREAM de thu dai (vd 5 phut):
 *
 *   - Lenh "stream 300": mo 1 ket noi TCP, gui header
 *     "label|index|nbytes\n" voi nbytes = so_giay * 16000 * 2
 *     (receiver hien tai da chap nhan toi 40 MB nen KHONG can sua Python).
 *   - Sau do vua thu vua gui: moi vong loop rut mau tu ring buffer cua
 *     inmp441_sensor (inmp441_streamRead) roi ghi len TCP.
 *   - Du so byte -> doi ACK. PC luu thanh 1 file WAV duy nhat.
 *   - Neu mat ket noi/tac > 5 giay -> huy, PC luu file *_partial.
 */

#include "node_features.h"
// Cong cu thu dataset (dev-only): chi bien dich khi bat NODE_ENABLE_WAV_RECORDER=1.
#if NODE_ENABLE_WAV_RECORDER

#include "wav_recorder.h"
#include "sensors/inmp441_sensor.h"
#include "ai_dsp.h"
#include "ai_tflm.h"

#include <Preferences.h>
#include <WiFi.h>
#include <math.h>

static String s_currentLabel = "normal";

// Chi so file rieng cho tung nhan: 0=normal, 1=cough, 2=wheeze
static int s_fileIndex[3] = {1, 1, 1};
static bool s_waitingManualSend = false;

static char s_serverIpBuf[16] = "10.0.1.251";
static const char *s_serverIp = s_serverIpBuf;
static uint16_t s_serverPort = 5005;

// Gui toi da bao lau cho 1 file truoc khi bo cuoc (ms)
static const unsigned long SEND_TIMEOUT_MS = 8000;
// Doi PC tra loi ACK toi da bao lau (ms)
static const unsigned long ACK_TIMEOUT_MS = 5000;
// Kich thuoc 1 lan ghi - vua 1 segment TCP, tranh gom bo nho lon
static const size_t CHUNK_BYTES = 1460;

// ---- Stream ----
static const uint32_t STREAM_DEFAULT_SEC = 30; // 30 giay (6 cua so model)
static const uint32_t STREAM_MAX_SEC = 1200;    // 20 phut (= gioi han 40 MB cua receiver)
static const unsigned long STREAM_STALL_MS = 5000;
static const unsigned long STREAM_ACK_WAIT_MS = 10000;

static WiFiClient s_streamClient;
static bool s_streamActive = false;
static uint32_t s_streamTotalBytes = 0;
static uint32_t s_streamFetchedBytes = 0; // byte da rut khoi ring buffer
static int16_t s_streamChunk[1024];       // 2 KB
static size_t s_streamPendingLen = 0;
static size_t s_streamPendingSent = 0;
static unsigned long s_streamStartMs = 0;
static unsigned long s_streamLastProgressMs = 0;
static unsigned long s_streamLastReportMs = 0;
static int s_streamSlot = 0;
static int s_streamIndex = 0;
static String s_streamLabel;

static int labelSlot(const String &label)
{
  if (label == "cough")
    return 1;
  if (label == "wheeze")
    return 2;
  return 0;
}

static bool wavSendToServer(const int16_t *buf, int sampleCount,
                            const String &label, int index)
{
  if (buf == NULL || sampleCount <= 0)
  {
    Serial.println("[wav_recorder] LOI: doan rong (0 mau), bo qua gui.");
    return false;
  }

  if (WiFi.status() != WL_CONNECTED)
  {
    Serial.println("[wav_recorder] LOI: WiFi chua ket noi, bo qua gui file.");
    return false;
  }

  Serial.printf("[wav_recorder] Heap truoc khi gui: %u byte (lon nhat: %u)\n",
                (unsigned)ESP.getFreeHeap(), (unsigned)ESP.getMaxAllocHeap());

  WiFiClient client;
  client.setTimeout(3); // giay - cho cac thao tac doc

  Serial.printf("[wav_recorder] Dang ket noi %s:%u ...\n", s_serverIp, s_serverPort);
  if (!client.connect(s_serverIp, s_serverPort, 4000))
  {
    Serial.println("[wav_recorder] LOI: khong ket noi duoc server nhan WAV.");
    Serial.println("[wav_recorder]   -> kiem tra IP may tinh, firewall, cung mang WiFi?");
    return false;
  }
  client.setNoDelay(true);

  const size_t totalBytes = (size_t)sampleCount * sizeof(int16_t);

  // ---- Header: "label|index|nbytes\n" ----
  char header[64];
  int headerLen = snprintf(header, sizeof(header), "%s|%03d|%u\n",
                           label.c_str(), index, (unsigned)totalBytes);

  if (client.write((const uint8_t *)header, headerLen) != (size_t)headerLen)
  {
    Serial.println("[wav_recorder] LOI: gui header that bai.");
    client.stop();
    return false;
  }

  // ---- Body: gui theo chunk, co kiem tra + timeout ----
  const uint8_t *p = (const uint8_t *)buf;
  size_t sent = 0;
  unsigned long startMs = millis();
  unsigned long lastProgressMs = startMs;

  while (sent < totalBytes)
  {
    if (!client.connected())
    {
      Serial.printf("[wav_recorder] LOI: server dong ket noi giua chung (%u/%u byte).\n",
                    (unsigned)sent, (unsigned)totalBytes);
      client.stop();
      return false;
    }

    size_t want = totalBytes - sent;
    if (want > CHUNK_BYTES)
      want = CHUNK_BYTES;

    size_t n = client.write(p + sent, want);

    if (n > 0)
    {
      sent += n;
      lastProgressMs = millis();
    }
    else
    {
      // Buffer TCP day - nhuong CPU roi thu lai
      delay(1);
    }

    if (millis() - startMs > SEND_TIMEOUT_MS ||
        millis() - lastProgressMs > 3000)
    {
      Serial.printf("[wav_recorder] LOI: TIMEOUT khi gui (%u/%u byte).\n",
                    (unsigned)sent, (unsigned)totalBytes);
      client.stop();
      return false;
    }

    yield(); // tranh watchdog
  }

  Serial.printf("[wav_recorder] Da day xong %u byte trong %lu ms, cho ACK...\n",
                (unsigned)sent, millis() - startMs);

  // ---- Doi ACK tu PC: "OK\n" hoac "ERR...\n" ----
  String ack = "";
  unsigned long ackStart = millis();
  while (millis() - ackStart < ACK_TIMEOUT_MS)
  {
    while (client.available())
    {
      char c = (char)client.read();
      if (c == '\n')
      {
        ack.trim();
        goto ack_done;
      }
      ack += c;
      if (ack.length() > 40)
        goto ack_done;
    }
    if (!client.connected() && !client.available())
      break;
    delay(5);
    yield();
  }

ack_done:
  client.stop();

  if (ack.startsWith("OK"))
  {
    return true;
  }

  if (ack.length() == 0)
  {
    Serial.println("[wav_recorder] LOI: khong nhan duoc ACK tu PC (server cu "
                   "khong gui ACK -> hay chay ban pc_wav_receiver.py moi).");
  }
  else
  {
    Serial.println("[wav_recorder] LOI: server bao that bai: " + ack);
  }
  return false;
}

// =========================
// STREAM (thu dai)
// =========================

// Ket thuc stream. ok=true: da gui du -> doi ACK tu PC. ok=false: huy.
static void streamFinish(bool ok, const char *reason)
{
  inmp441_streamStop();
  uint32_t dropped = inmp441_streamDropped();
  float secs = s_streamFetchedBytes / (16000.0f * 2.0f);

  bool saved = false;
  if (ok)
  {
    Serial.println("[wav_recorder] Stream: da gui du, cho PC luu file...");
    String ack = "";
    unsigned long t0 = millis();
    bool done = false;
    while (!done && millis() - t0 < STREAM_ACK_WAIT_MS)
    {
      while (s_streamClient.available())
      {
        char c = (char)s_streamClient.read();
        if (c == '\n')
        {
          done = true;
          break;
        }
        ack += c;
        if (ack.length() > 40)
        {
          done = true;
          break;
        }
      }
      if (!done && !s_streamClient.connected() && !s_streamClient.available())
        break;
      if (!done)
      {
        delay(5);
        yield();
      }
    }
    ack.trim();
    saved = ack.startsWith("OK");
    if (!saved)
    {
      Serial.println("[wav_recorder] LOI: PC khong bao OK (ack='" + ack + "').");
    }
  }

  s_streamClient.stop();
  s_streamActive = false;
  s_streamPendingLen = 0;
  s_streamPendingSent = 0;

  if (saved)
  {
    Serial.printf("[wav_recorder] Stream XONG: %s_%03d.wav (%.1f giay, rot %u mau)\n",
                  s_streamLabel.c_str(), s_streamIndex, secs, (unsigned)dropped);
    s_fileIndex[s_streamSlot]++;
  }
  else
  {
    Serial.printf("[wav_recorder] Stream DUNG: %s (da gui %.1f giay, rot %u mau). "
                  "PC co the da luu file _partial.\n",
                  reason, secs, (unsigned)dropped);
  }
  if (dropped > 0)
  {
    Serial.println("[wav_recorder] CANH BAO: co mau bi rot do WiFi cham -> file co the bi nhay tieng.");
  }
}

static void streamBegin(uint32_t seconds)
{
  if (s_streamActive)
  {
    Serial.println("[wav_recorder] Dang stream roi. Dung 'stream_stop' de dung.");
    return;
  }
  if (s_waitingManualSend || inmp441_isRecording())
  {
    Serial.println("[wav_recorder] Dang ghi/gui doan khac, thu lai sau.");
    return;
  }
  if (WiFi.status() != WL_CONNECTED)
  {
    Serial.println("[wav_recorder] LOI: WiFi chua ket noi, khong stream duoc.");
    return;
  }

  if (seconds < 1)
    seconds = STREAM_DEFAULT_SEC;
  if (seconds > STREAM_MAX_SEC)
    seconds = STREAM_MAX_SEC;

  s_streamClient.stop();
  s_streamClient.setTimeout(3);

  Serial.printf("[wav_recorder] Stream: ket noi %s:%u ...\n", s_serverIp, s_serverPort);
  if (!s_streamClient.connect(s_serverIp, s_serverPort, 4000))
  {
    Serial.println("[wav_recorder] LOI: khong ket noi duoc server nhan WAV.");
    Serial.println("[wav_recorder]   -> kiem tra IP may tinh, firewall, cung mang WiFi?");
    return;
  }
  s_streamClient.setNoDelay(true);

  s_streamSlot = labelSlot(s_currentLabel);
  s_streamIndex = s_fileIndex[s_streamSlot];
  s_streamLabel = s_currentLabel;
  s_streamTotalBytes = seconds * 16000UL * 2UL;
  s_streamFetchedBytes = 0;
  s_streamPendingLen = 0;
  s_streamPendingSent = 0;

  char header[64];
  int headerLen = snprintf(header, sizeof(header), "%s|%03d|%u\n",
                           s_streamLabel.c_str(), s_streamIndex,
                           (unsigned)s_streamTotalBytes);
  if (s_streamClient.write((const uint8_t *)header, headerLen) != (size_t)headerLen)
  {
    Serial.println("[wav_recorder] LOI: gui header that bai.");
    s_streamClient.stop();
    return;
  }

  if (!inmp441_streamStart())
  {
    Serial.println("[wav_recorder] LOI: khong bat dau stream duoc (record/auto dang chay?).");
    s_streamClient.stop();
    return;
  }

  s_streamActive = true;
  s_streamStartMs = millis();
  s_streamLastProgressMs = s_streamStartMs;
  s_streamLastReportMs = s_streamStartMs;

  Serial.printf("[wav_recorder] Stream BAT DAU: nhan '%s', %u giay. "
                "Giu board gan nguon va WiFi on dinh.\n",
                s_streamLabel.c_str(), (unsigned)seconds);
}

// Goi moi vong loop khi dang stream: rut mau tu ring buffer, day len TCP.
static void streamService()
{
  if (!s_streamClient.connected())
  {
    streamFinish(false, "PC dong ket noi");
    return;
  }

  unsigned long t0 = millis();
  while (millis() - t0 < 40) // khong chiem loop qua lau
  {
    // Het chunk cu -> lay chunk moi tu ring buffer
    if (s_streamPendingSent >= s_streamPendingLen)
    {
      uint32_t remainingBytes = s_streamTotalBytes - s_streamFetchedBytes;
      if (remainingBytes == 0)
      {
        // Da rut du toan bo -> ket thuc
        streamFinish(true, "");
        return;
      }
      int want = (int)(remainingBytes / 2);
      if (want > 1024)
        want = 1024;
      int n = inmp441_streamRead(s_streamChunk, want);
      if (n <= 0)
        break; // chua co mau moi
      s_streamPendingLen = (size_t)n * 2;
      s_streamPendingSent = 0;
      s_streamFetchedBytes += (uint32_t)n * 2;
    }

    size_t w = s_streamClient.write(
        ((const uint8_t *)s_streamChunk) + s_streamPendingSent,
        s_streamPendingLen - s_streamPendingSent);
    if (w > 0)
    {
      s_streamPendingSent += w;
      s_streamLastProgressMs = millis();
    }
    else
    {
      break; // buffer TCP day, thu lai vong sau
    }
  }

  if (s_streamPendingSent >= s_streamPendingLen && s_streamFetchedBytes >= s_streamTotalBytes)
  {
    streamFinish(true, "");
    return;
  }

  if (millis() - s_streamLastProgressMs > STREAM_STALL_MS)
  {
    streamFinish(false, "WiFi/PC khong nhan du lieu > 5 giay");
    return;
  }

  if (millis() - s_streamLastReportMs >= 10000)
  {
    s_streamLastReportMs = millis();
    Serial.printf("[wav_recorder] Stream: %.0f/%.0f giay (rot %u mau)\n",
                  s_streamFetchedBytes / 32000.0f, s_streamTotalBytes / 32000.0f,
                  (unsigned)inmp441_streamDropped());
  }
}

void wavRecorderSetServer(const char *ip, uint16_t port)
{
  snprintf(s_serverIpBuf, sizeof(s_serverIpBuf), "%s", ip);
  s_serverPort = port;
}

void wavRecorderInit()
{
  // Doc IP server da luu (neu co) de song sot qua reboot, khong can nap lai
  Preferences pref;
  if (pref.begin("wavsrv", true))
  {
    String saved = pref.getString("ip", "");
    if (saved.length() >= 7 && saved.length() < (int)sizeof(s_serverIpBuf))
    {
      saved.toCharArray(s_serverIpBuf, sizeof(s_serverIpBuf));
      Serial.println("[wav_recorder] Doc IP server da luu: " + String(s_serverIpBuf));
    }
    pref.end();
  }
  Serial.println("[wav_recorder] San sang.");
  Serial.printf("[wav_recorder] Server nhan WAV: %s:%u\n", s_serverIp, s_serverPort);
  Serial.println("[wav_recorder] Lenh: normal | cough | wheeze | record | auto_on | auto_off | "
                 "stream [giay] | stream_stop | ping | server <ip-may-tinh>");
}

void wavRecorderHandleCommand(const String &cmd)
{
  if (cmd == "normal" || cmd == "cough" || cmd == "wheeze")
  {
    if (s_streamActive)
    {
      Serial.println("[wav_recorder] Dang stream, khong doi nhan luc nay.");
      return;
    }
    s_currentLabel = cmd;
    Serial.println("[wav_recorder] Da doi nhan: " + s_currentLabel +
                   " (file tiep theo: " + String(s_fileIndex[labelSlot(cmd)]) + ")");
    return;
  }

  if (cmd == "stream" || cmd.startsWith("stream "))
  {
    uint32_t sec = STREAM_DEFAULT_SEC;
    if (cmd.length() > 7)
    {
      long v = cmd.substring(7).toInt();
      if (v > 0)
        sec = (uint32_t)v;
    }
    streamBegin(sec);
    return;
  }

  if (cmd == "stream_stop")
  {
    if (s_streamActive)
      streamFinish(false, "nguoi dung dung");
    else
      Serial.println("[wav_recorder] Khong co stream nao dang chay.");
    return;
  }

  if (cmd == "record")
  {
    if (s_streamActive)
    {
      Serial.println("[wav_recorder] Dang stream, cho xong hoac 'stream_stop'.");
      return;
    }
    if (inmp441_isRecording() || s_waitingManualSend)
    {
      Serial.println("[wav_recorder] Dang ghi/gui doan truoc, cho xong da.");
      return;
    }
    if (inmp441_startRecording())
    {
      s_waitingManualSend = true;
      Serial.println("[wav_recorder] Bat dau ghi 3 giay...");
    }
    else
    {
      Serial.println("[wav_recorder] Khong bat dau ghi duoc (auto-capture dang chay?).");
    }
    return;
  }

  if (cmd == "auto_on")
  {
    if (s_streamActive)
    {
      Serial.println("[wav_recorder] Dang stream, khong bat auto luc nay.");
      return;
    }
    inmp441_setAutoCaptureEnabled(true);
    Serial.println("[wav_recorder] Auto-capture: BAT. Cu de tay tren cam bien va "
                   "tao am thanh (ho/tho khac) - he thong tu cat doan va gui.");
    return;
  }

  if (cmd == "auto_off")
  {
    inmp441_setAutoCaptureEnabled(false);
    Serial.println("[wav_recorder] Auto-capture: TAT.");
    return;
  }

  if (cmd == "server" || cmd.startsWith("server "))
  {
    String ip = (cmd.length() > 7) ? cmd.substring(7) : String("");
    ip.trim();
    int dots = 0;
    for (unsigned int i = 0; i < ip.length(); i++)
      if (ip[i] == '.') dots++;
    if (ip.length() < 7 || ip.length() >= sizeof(s_serverIpBuf) || dots != 3)
    {
      Serial.println("[wav_recorder] Cu phap: server 192.168.x.x (IP cua may tinh chay receiver)");
      return;
    }
    ip.toCharArray(s_serverIpBuf, sizeof(s_serverIpBuf));
    Preferences pref;
    if (pref.begin("wavsrv", false))
    {
      pref.putString("ip", ip);
      pref.end();
    }
    Serial.printf("[wav_recorder] Da doi server: %s:%u (da luu, song sot reboot)\n",
                  s_serverIp, s_serverPort);
    return;
  }

  if (cmd == "infer")
  {
    // Self-test end-to-end TREN MACH: sine 440Hz -> DSP -> TFLM -> probs.
    // Khong dung audio that; de kiem tra link/model/arena/latency (Phase 1).
    static float *s_mel = NULL;
    static int16_t *s_pcm = NULL;
    if (!s_mel)
    {
      s_mel = (float *)heap_caps_malloc(sizeof(float) * 64 * 129, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
      s_pcm = (int16_t *)heap_caps_malloc(sizeof(int16_t) * 80000, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    }
    if (!s_mel || !s_pcm)
    {
      Serial.println("[infer] LOI: khong cap duoc bo nho PSRAM.");
      return;
    }
    for (int i = 0; i < 80000; i++)
      s_pcm[i] = (int16_t)(10000.0f * sinf(2.0f * 3.14159265f * 440.0f * i / 16000.0f));
    if (!ai_dsp_init())
    {
      Serial.println("[infer] LOI: ai_dsp_init (het PSRAM?).");
      return;
    }
    // (mel 33KB tren stack nguy hiem -> dung buffer PSRAM, ep kieu cho tien)
    float (*mel)[129] = (float (*)[129])s_mel;
    ai_quality_t q = ai_process_pcm16(s_pcm, mel);
    float prob[3] = {0, 0, 0};
#if AI_USE_FLOAT_MODEL
    static float *tin_f = nullptr;
    if (!tin_f) {
      tin_f = (float *)heap_caps_malloc(sizeof(float) * 64 * 129, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
      if (!tin_f) {
        Serial.println("[wav_recorder] PSRAM malloc tin_f that bai");
        return;
      }
    }
    {
      float range = AI_GLOBAL_MAX_DB - AI_GLOBAL_MIN_DB;
      for (int f = 0; f < 129; f++)
        for (int m = 0; m < 64; m++)
        {
          float v = (mel[m][f] - AI_GLOBAL_MIN_DB) / range;
          if (v < 0.0f) v = 0.0f;
          if (v > 1.0f) v = 1.0f;
          tin_f[m * 129 + f] = v;
        }
    }
    ai_tflm_run_float(tin_f, prob);  // runner chung (con tro TU nay la stub)
#else
    // Build INT8: di duong int8 giong het ai_session_run.
    static int8_t tin[64 * 129];
    ai_mel_to_int8(mel, AI_GLOBAL_MIN_DB, AI_GLOBAL_MAX_DB,
                   AI_INPUT_SCALE, AI_INPUT_ZERO_POINT, tin);
    ai_tflm_run_int8(tin, prob);  // runner chung (con tro TU nay la stub)
#endif
    Serial.printf("[infer] quality=%d latency=%lums arena=%u N=%.1f%% C=%.1f%% W=%.1f%%\n",
                  (int)q, (unsigned long)ai_tflm_last_latency_ms(),
                  (unsigned)ai_tflm_arena_used(),
                  prob[0] * 100, prob[1] * 100, prob[2] * 100);
    return;
  }

  if (cmd == "ping")
  {
    // Lenh debug: thu ket noi toi server ma khong gui audio
    WiFiClient c;
    Serial.printf("[wav_recorder] ping %s:%u ... ", s_serverIp, s_serverPort);
    if (c.connect(s_serverIp, s_serverPort, 3000))
    {
      Serial.println("KET NOI OK");
      c.stop();
    }
    else
    {
      Serial.println("THAT BAI");
    }
    return;
  }

  if (cmd.length() == 0)
    return;

  Serial.println("[wav_recorder] Lenh khong hop le: normal | cough | wheeze | "
                 "record | auto_on | auto_off | stream [giay] | stream_stop | ping");
}

void wavRecorderUpdate()
{
  // ---- Stream dai: uu tien, xu ly xong thi thoat ----
  if (s_streamActive)
  {
    streamService();
    return;
  }

  int slot = labelSlot(s_currentLabel);

  // ---- Doan ghi thu cong (lenh "record") ----
  if (s_waitingManualSend && inmp441_isRecordingReady())
  {
    int len = 0;
    const int16_t *buf = inmp441_getRecordingBuffer(&len);

    Serial.println("[wav_recorder] Ghi xong, dang gui...");
    if (wavSendToServer(buf, len, s_currentLabel, s_fileIndex[slot]))
    {
      Serial.printf("[wav_recorder] Da gui %s_%03d.wav (%d mau)\n",
                    s_currentLabel.c_str(), s_fileIndex[slot], len);
      s_fileIndex[slot]++;
    }

    inmp441_clearRecording();
    s_waitingManualSend = false;
  }

  // ---- Doan tu dong cat (che do auto_on) ----
  if (inmp441_isAutoCaptureReady())
  {
    int len = 0;
    const int16_t *buf = inmp441_getAutoCaptureBuffer(&len);

    Serial.printf("[wav_recorder] Auto-capture phat hien 1 doan (%d mau, %.2f giay), dang gui...\n",
                  len, len / (float)16000);
    if (wavSendToServer(buf, len, s_currentLabel, s_fileIndex[slot]))
    {
      Serial.printf("[wav_recorder] Da gui %s_%03d.wav (auto, %d mau)\n",
                    s_currentLabel.c_str(), s_fileIndex[slot], len);
      s_fileIndex[slot]++;
    }

    inmp441_clearAutoCapture();
  }
}

#endif  // NODE_ENABLE_WAV_RECORDER
