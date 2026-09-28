/*
 * wav_recorder.cpp  (BAN DA SUA)
 *
 * Thay doi chinh so voi ban cu:
 *  1) KHONG con goi client.write(buf, 96000) mot phat roi bao "da gui".
 *     Gio gui theo tung chunk 1460 byte, KIEM TRA so byte thuc su gui duoc,
 *     co timeout tong. Neu tac giua chung -> bao loi that, khong bao gia.
 *  2) Bo client.flush() (tren core ESP32 no KHONG doi TX xong nhu Arduino AVR,
 *     de gay hieu nham). Thay bang doi ACK tu PC.
 *  3) Doi 1 dong ACK "OK\n" tu server sau khi gui xong -> chi khi nao PC da
 *     luu file that su thi moi in "Da gui" va tang chi so file.
 *  4) client.setNoDelay(true) + setTimeout ngan -> khong treo loop nhieu giay.
 *  5) Chi so file luu rieng cho tung nhan, khong reset ve 1 khi doi nhan
 *     (truoc day doi nhan xong se GHI DE len file cu).
 *  6) In ra heap con trong truoc khi gui de debug.
 */

#include "wav_recorder.h"
#include "sensors/inmp441_sensor.h"

#include <WiFi.h>

static String s_currentLabel = "normal";

// Chi so file rieng cho tung nhan: 0=normal, 1=cough, 2=wheeze
static int s_fileIndex[3] = {1, 1, 1};
static bool s_waitingManualSend = false;

static const char *s_serverIp = "192.168.36.206";
static uint16_t s_serverPort = 5005;

// Gui toi da bao lau cho 1 file truoc khi bo cuoc (ms)
static const unsigned long SEND_TIMEOUT_MS = 8000;
// Doi PC tra loi ACK toi da bao lau (ms)
static const unsigned long ACK_TIMEOUT_MS = 5000;
// Kich thuoc 1 lan ghi - vua 1 segment TCP, tranh gom bo nho lon
static const size_t CHUNK_BYTES = 1460;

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

void wavRecorderSetServer(const char *ip, uint16_t port)
{
  s_serverIp = ip;
  s_serverPort = port;
}

void wavRecorderInit()
{
  Serial.println("[wav_recorder] San sang.");
  Serial.printf("[wav_recorder] Server nhan WAV: %s:%u\n", s_serverIp, s_serverPort);
  Serial.println("[wav_recorder] Lenh: normal | cough | wheeze | record | auto_on | auto_off");
}

void wavRecorderHandleCommand(const String &cmd)
{
  if (cmd == "normal" || cmd == "cough" || cmd == "wheeze")
  {
    s_currentLabel = cmd;
    Serial.println("[wav_recorder] Da doi nhan: " + s_currentLabel +
                   " (file tiep theo: " + String(s_fileIndex[labelSlot(cmd)]) + ")");
    return;
  }

  if (cmd == "record")
  {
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
                 "record | auto_on | auto_off | ping");
}

void wavRecorderUpdate()
{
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