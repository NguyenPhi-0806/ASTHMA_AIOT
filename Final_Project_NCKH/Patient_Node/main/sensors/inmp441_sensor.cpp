#include "inmp441_sensor.h"
#include <esp_heap_caps.h>
#include <driver/i2s.h>
#include <math.h>

// =========================
// I2S
// =========================

#define I2S_PORT I2S_NUM_0

#define I2S_SCK 14
#define I2S_WS 15
#define I2S_SD 16

// =========================
// AUDIO
// =========================

#define SAMPLE_RATE INMP441_SAMPLE_RATE
#define BUFFER_SIZE 256

// Report Serial moi 1 giay de kiem tra sample rate
#define STATS_INTERVAL_MS 1000

int32_t rawSamples[BUFFER_SIZE];

// Ring buffer RAW PCM int16 - dung cho waveform OLED va lam pre-roll
// cho auto-capture
static int16_t *ringBuffer = nullptr;  // PSRAM, cap o inmp441_init
static uint32_t volatile ringWriteIndex = 0;  // ghi o task drain (core 1), doc o loop (core 0)

static uint32_t volatile totalSamples = 0;  // moc tuyet doi cho nguoi tieu thu (readBlock)
static uint32_t windowSamples = 0;
static uint32_t measuredRate = 0;

static unsigned long lastStatsMs = 0;
static unsigned long lastTimestampMs = 0;

static float rmsValue = 0;
static int32_t peakValue = 0;

// Mac dinh tat - chi bat khi main.ino goi inmp441_setActive(true)
static bool audioActive = false;
// INMP441 datasheet: sau khi i2s_start() lai clock SCK/WS, bo loc DC noi bo can ~83-200ms
// de on dinh (neu khong bo qua se dinh xung pop full-scale 32767 vao dau cua so CHECK/VAD).
#define INMP441_WARMUP_SAMPLES 9600  // 600ms @ 16kHz (het han duoi suy giam HPF noi cua INMP441)
static volatile uint32_t warmupDiscard = 0;

// =========================
// GHI THU CONG (lenh "record" - 3 giay co dinh)
// =========================

// GOP CHUNG buffer voi auto-capture: ghi thu cong va auto-capture khong bao gio
// chay cung luc, dung chung 1 buffer tiet kiem 96 KB RAM (rat quan trong vi
// WiFi/Blynk can heap de gui TCP - het heap la treo luc gui).
static int16_t *captureBuffer = nullptr; // cấp phát trên heap trong inmp441_init()
#define recordBuffer captureBuffer
static uint32_t recordIndex = 0;
static bool recording = false;
static bool recordingReady = false;

// =========================
// AUTO-CAPTURE (tu dong phat hien + cat doan theo nguong bien do)
// =========================

static bool autoEnabled = false;
static float autoOnThreshold = INMP441_AUTO_DEFAULT_ON_THRESHOLD;
static float autoOffThreshold = INMP441_AUTO_DEFAULT_OFF_THRESHOLD;

static float envelope = 0.0f;              // bien do trung binh truot, cap nhat tung mau
static const float ENVELOPE_ALPHA = 0.02f; // he so lam muot (~5-10ms time constant o 16kHz)

static bool autoCapturing = false;
static bool autoReady = false;
#define autoBuffer captureBuffer
static uint32_t autoIndex = 0;
static uint32_t autoLen = 0;
static uint32_t autoSilenceRunSamples = 0;
static const uint32_t AUTO_SILENCE_HOLD_SAMPLES =
    (uint32_t)((uint64_t)INMP441_SAMPLE_RATE * INMP441_AUTO_SILENCE_HOLD_MS / 1000);

// =========================
// STREAM MODE (thu dai)
// =========================

#define STREAM_CAP INMP441_RECORD_TARGET_SAMPLES // dung chung captureBuffer
static bool streaming = false;
static volatile uint32_t streamHead = 0;
static volatile uint32_t streamTail = 0;
static uint32_t streamDropped = 0;

// =========================
// INIT
// =========================

bool inmp441_init()
{

  Serial.println();
  Serial.println("[INMP441] Initializing...");
  if (captureBuffer == nullptr)
  {
    // 48000 mau x 2 byte = 96 KB. heap_caps_malloc(MALLOC_CAP_8BIT) uu tien RAM TRONG,
    // nen truoc day buffer nay chiem ~96 KB RAM trong -> TLS (mbedTLS chi dung RAM trong)
    // thieu bo nho luc ghep noi ("SSL - Memory allocation failed"). CPU chi copy mau vao
    // day (khong phai DMA) nen dat o PSRAM; thieu PSRAM moi lui ve RAM thuong.
    captureBuffer = (int16_t *)heap_caps_malloc(
        INMP441_RECORD_TARGET_SAMPLES * sizeof(int16_t), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (captureBuffer == nullptr)
      captureBuffer = (int16_t *)heap_caps_malloc(
          INMP441_RECORD_TARGET_SAMPLES * sizeof(int16_t), MALLOC_CAP_8BIT);
    if (captureBuffer == nullptr)
    {
      Serial.println("[INMP441] Khong cap phat duoc captureBuffer!");
      return false;
    }
  }
  i2s_config_t config = {

      .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX),

      .sample_rate = SAMPLE_RATE,

      .bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT,

      .channel_format = I2S_CHANNEL_FMT_ONLY_LEFT,

      .communication_format = I2S_COMM_FORMAT_I2S,

      .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,

      // 32 x 128 = 4096 samples ~ 256 ms audio: du cho ca nhung luc bus I2C
      // (OLED full-frame) + WiFi/Blynk chan loop lau (ban 16x128=128ms van hut).
      .dma_buf_count = 32,

      .dma_buf_len = 128,

      .use_apll = false,

      .tx_desc_auto_clear = false,

      .fixed_mclk = 0

  };

  i2s_pin_config_t pin_config = {

      // INMP441 khong can MCLK. Truong nay dung DAU struct; bo trong -> = 0 ->
      // driver dua xung MCLK ra GPIO0 (nut BOOT) -> nut BOOT khong doc duoc.
      .mck_io_num = I2S_PIN_NO_CHANGE,

      .bck_io_num = I2S_SCK,

      .ws_io_num = I2S_WS,

      .data_out_num = I2S_PIN_NO_CHANGE,

      .data_in_num = I2S_SD

  };

  esp_err_t result;

  result = i2s_driver_install(I2S_PORT, &config, 0, NULL);

  if (result != ESP_OK)
  {

    Serial.println("[INMP441] Driver install failed!");

    return false;
  }

  result = i2s_set_pin(I2S_PORT, &pin_config);

  if (result != ESP_OK)
  {

    Serial.println("[INMP441] Pin configuration failed!");

    return false;
  }

  i2s_zero_dma_buffer(I2S_PORT);

  // Mac dinh tat mic ngay tu dau - chi bat khi main.ino phat hien co finger
  i2s_stop(I2S_PORT);

  if (!ringBuffer)
    ringBuffer = (int16_t *)heap_caps_malloc(
        sizeof(int16_t) * INMP441_RING_BUFFER_SIZE,
        MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (!ringBuffer) {
    Serial.println("[INMP441] FAIL: ring buffer PSRAM malloc (PSRAM chua bat?)");
    return false;
  }

  memset(ringBuffer, 0, sizeof(int16_t) * INMP441_RING_BUFFER_SIZE);
  ringWriteIndex = 0;
  totalSamples = 0;
  windowSamples = 0;
  measuredRate = 0;
  lastStatsMs = millis();
  lastTimestampMs = 0;

  Serial.println("[INMP441] OK");
  Serial.println("[INMP441] Sample rate: 16 kHz");
  Serial.println("[INMP441] RAW PCM: int16, ring 5 sec (PSRAM)");

  return true;
}

// =========================
// UPDATE
// =========================

void inmp441_update()
{

  // Khong co finger -> khong doc mic, tranh lay tap am moi truong
  // lan vao du lieu (giu du lieu training sach: chi co am thanh
  // luc thuc su dang do benh nhan)
  if (!audioActive)
  {
    return;
  }

  if (!ringBuffer)
  {
    return;  // init that bai (PSRAM)
  }

  int64_t sum = 0;

  int32_t peak = 0;

  int readCount = 0;

  // Rut het du lieu co san trong DMA moi vong loop.
  // Mot lan doc chi lay toi da 256 sample, neu loop chay cham hon
  // toc do audio thi doc 1 lan se tran DMA -> mat sample.
  // Rut toi da 32 x 256 = 8192 sample / vong loop (DMA chi giu 2048)
  for (int n = 0; n < 32; n++)
  {

    size_t bytesRead = 0;

    esp_err_t result =
        i2s_read(I2S_PORT, rawSamples, sizeof(rawSamples), &bytesRead, 0);

    if (result != ESP_OK || bytesRead == 0)
    {

      break;
    }

    int sampleCount = bytesRead / sizeof(int32_t);

    // Bo qua cac mau dau sau khi i2s_start() de tranh pop DC 32767 cua INMP441.
    if (warmupDiscard > 0)
    {
      if ((uint32_t)sampleCount <= warmupDiscard)
      {
        warmupDiscard -= (uint32_t)sampleCount;
        continue;
      }
      int skip = (int)warmupDiscard;
      warmupDiscard = 0;
      for (int i = skip; i < sampleCount; i++)
      {
        rawSamples[i - skip] = rawSamples[i];
      }
      sampleCount -= skip;
    }

    for (int i = 0; i < sampleCount; i++)
    {
      // 24-bit trong khung 32-bit -> PCM int16 chuan (top 16 bit)
      int16_t sample = (int16_t)(rawSamples[i] >> 16);

      // ---- Ghi thu cong (lenh "record") ----
      if (recording && recordIndex < INMP441_RECORD_TARGET_SAMPLES)
      {
        recordBuffer[recordIndex++] = sample;
        if (recordIndex >= INMP441_RECORD_TARGET_SAMPLES)
        {
          recording = false;
          recordingReady = true;
        }
      }

      // ---- Stream mode: day mau vao ring de wav_recorder rut ra gui ----
      if (streaming)
      {
        uint32_t next = (streamHead + 1) % STREAM_CAP;
        if (next == streamTail)
        {
          streamDropped++; // ring day -> mat mau
        }
        else
        {
          captureBuffer[streamHead] = sample;
          streamHead = next;
        }
      }

      // ---- Auto-capture: cap nhat envelope tung mau ----
      float absSample = (sample < 0) ? (float)(-sample) : (float)sample;
      envelope = envelope * (1.0f - ENVELOPE_ALPHA) + absSample * ENVELOPE_ALPHA;

      if (autoEnabled)
      {
        if (!autoCapturing)
        {
          // Doan truoc chua gui xong -> KHONG duoc ghi de len buffer dang gui
          if (envelope > autoOnThreshold && !autoReady && !recording && !recordingReady && !streaming)
          {
            // Vua vuot nguong -> bat dau 1 doan moi, lay pre-roll tu
            // ring buffer (du lieu ngay TRUOC luc kich hoat)
            int got = inmp441_readRaw(autoBuffer, INMP441_AUTO_PREROLL_SAMPLES);
            autoIndex = (uint32_t)got;
            autoCapturing = true;
            autoSilenceRunSamples = 0;
          }
        }

        if (autoCapturing)
        {
          if (autoIndex < INMP441_AUTO_MAX_SAMPLES)
          {
            autoBuffer[autoIndex++] = sample;
          }

          if (envelope < autoOffThreshold)
          {
            autoSilenceRunSamples++;
          }
          else
          {
            autoSilenceRunSamples = 0;
          }

          bool longEnoughSilence = autoSilenceRunSamples >= AUTO_SILENCE_HOLD_SAMPLES;
          bool bufferFull = autoIndex >= INMP441_AUTO_MAX_SAMPLES;

          if (longEnoughSilence || bufferFull)
          {
            autoCapturing = false;
            autoReady = true;
            autoLen = autoIndex;
          }
        }
      }

      // ---- Ring buffer cho waveform OLED / pre-roll ----
      ringBuffer[ringWriteIndex] = sample;
      ringWriteIndex = (ringWriteIndex + 1) % INMP441_RING_BUFFER_SIZE;

      int32_t absolute = (sample < 0) ? -sample : sample;

      if (absolute > peak)
      {
        peak = absolute;
      }

      sum += (int64_t)sample * sample;
    }

    readCount += sampleCount;
  }

  if (readCount > 0)
  {

    rmsValue = sqrt((double)sum / readCount);

    totalSamples += readCount;

    windowSamples += readCount;

    lastTimestampMs = millis();
  }

  peakValue = peak;

  // =========================
  // SERIAL REPORT (1 sec)
  // =========================

  unsigned long now = millis();

  if (now - lastStatsMs >= STATS_INTERVAL_MS)
  {

    float elapsed = (now - lastStatsMs) / 1000.0;

    if (elapsed > 0)
    {
      measuredRate = (uint32_t)(windowSamples / elapsed);
    }

    lastStatsMs = now;
    windowSamples = 0;
  }
}

// =========================
// GETTERS
// =========================

float inmp441_getRMS() { return rmsValue; }

int32_t inmp441_getPeak() { return peakValue; }

uint32_t inmp441_getSampleRate() { return SAMPLE_RATE; }

uint32_t inmp441_getTotalSamples() { return totalSamples; }

float inmp441_getDurationSeconds() { return (float)totalSamples / SAMPLE_RATE; }

uint32_t inmp441_getMeasuredRate() { return measuredRate; }

unsigned long inmp441_getTimestampMs() { return lastTimestampMs; }

void inmp441_setActive(bool active)
{

  if (active == audioActive)
  {
    return;
  }

  audioActive = active;

  if (!active)
  {

    // Tat mic that su (dung xung clock I2S) - khong chi ngung doc,
    // ma dung luon phan cung de tiet kiem dien va khong con tin
    // hieu nao duoc tao ra
    i2s_stop(I2S_PORT);

    // Xoa cac gia tri hien thi/gui len Blynk ve 0 - khong con la
    // "gia tri cu" cua lan do truoc
    rmsValue = 0;
    peakValue = 0;
    measuredRate = 0;
    windowSamples = 0;
  }
  else
  {
    // Vua bat lai mic: xoa DMA cu, bat I2S va bo 300ms dau cho INMP441 het pop khoi dong.
    i2s_zero_dma_buffer(I2S_PORT);
    warmupDiscard = INMP441_WARMUP_SAMPLES;
    i2s_start(I2S_PORT);
    lastStatsMs = millis();
  }
}

int inmp441_readRaw(int16_t *dest, int maxSamples)
{

  if (dest == NULL || maxSamples <= 0)
  {
    return 0;
  }
  if (!ringBuffer)
  {
    return 0;
  }

  int available = INMP441_RING_BUFFER_SIZE;

  if ((uint32_t)available > totalSamples)
  {
    available = totalSamples;
  }

  if (available > maxSamples)
  {
    available = maxSamples;
  }

  // Vitri sample cu nhat con lai trong ring buffer
  uint32_t start = (ringWriteIndex + INMP441_RING_BUFFER_SIZE - available) %
                   INMP441_RING_BUFFER_SIZE;

  for (int i = 0; i < available; i++)
  {
    dest[i] = ringBuffer[(start + i) % INMP441_RING_BUFFER_SIZE];
  }

  return available;
}

// =========================
// GHI THU CONG (lenh "record")
// =========================

bool inmp441_startRecording()
{
  if (recording || recordingReady)
    return false; // dang ghi do dang khac, bo qua
  if (autoCapturing || autoReady)
    return false; // auto-capture dang dung chung buffer
  if (streaming)
    return false; // stream dang dung chung buffer
  recordIndex = 0;
  recordingReady = false;
  recording = true;
  if (!audioActive)
  {
    inmp441_setActive(true); // ep bat mic du khong co finger
  }
  return true;
}

bool inmp441_isRecording() { return recording; }
bool inmp441_isRecordingReady() { return recordingReady; }

const int16_t *inmp441_getRecordingBuffer(int *outLen)
{
  if (outLen)
    *outLen = recordingReady ? INMP441_RECORD_TARGET_SAMPLES : 0;
  return recordBuffer;
}

void inmp441_clearRecording()
{
  recordingReady = false;
  recordIndex = 0;
}

// =========================
// AUTO-CAPTURE
// =========================

void inmp441_setAutoCaptureEnabled(bool enabled)
{
  autoEnabled = enabled;

  if (enabled)
  {
    // Reset trang thai moi khi bat, tranh dinh trang thai cu
    autoCapturing = false;
    autoReady = false;
    autoIndex = 0;
    autoSilenceRunSamples = 0;
    envelope = 0.0f;

    if (!audioActive)
    {
      inmp441_setActive(true); // ep bat mic de bat dau theo doi lien tuc
    }
  }
}

bool inmp441_isAutoCaptureEnabled() { return autoEnabled; }

void inmp441_setAutoCaptureThresholds(float onThreshold, float offThreshold)
{
  autoOnThreshold = onThreshold;
  autoOffThreshold = offThreshold;
}

bool inmp441_isAutoCapturing() { return autoCapturing; }
bool inmp441_isAutoCaptureReady() { return autoReady; }

const int16_t *inmp441_getAutoCaptureBuffer(int *outLen)
{
  if (outLen)
    *outLen = autoReady ? (int)autoLen : 0;
  return autoBuffer;
}

void inmp441_clearAutoCapture()
{
  autoReady = false;
  autoIndex = 0;
  autoLen = 0;
}

// =========================
// STREAM MODE
// =========================

bool inmp441_streamStart()
{
  if (streaming || recording || recordingReady || autoCapturing || autoReady)
    return false;

  autoEnabled = false; // stream va auto-capture dung chung buffer
  streamHead = 0;
  streamTail = 0;
  streamDropped = 0;
  streaming = true;

  if (!audioActive)
  {
    inmp441_setActive(true); // ep bat mic du khong co finger
  }
  else
  {
    i2s_zero_dma_buffer(I2S_PORT);
  }
  return true;
}

void inmp441_streamStop() { streaming = false; }

bool inmp441_isStreaming() { return streaming; }

int inmp441_streamRead(int16_t *dest, int maxSamples)
{
  int n = 0;
  while (n < maxSamples && streamTail != streamHead)
  {
    dest[n++] = captureBuffer[streamTail];
    streamTail = (streamTail + 1) % STREAM_CAP;
  }
  return n;
}

uint32_t inmp441_streamDropped() { return streamDropped; }

// Doc tuan tu 1600 mau moi cho AI (VAD/CHECK). Khong trung, khong sot.
static uint32_t blockConsumed = 0;
static uint32_t blockOverruns = 0;

void inmp441_blockReset() { blockConsumed = totalSamples; }

uint32_t inmp441_blockOverruns() { return blockOverruns; }

int inmp441_readBlock(int16_t *dest1600)
{
  if (dest1600 == NULL)
    return 0;
  if (!ringBuffer)
    return 0;
  uint32_t unread = totalSamples - blockConsumed;
  if (unread < 1600)
    return 0;
  if (unread > INMP441_RING_BUFFER_SIZE)
  {
    blockConsumed = totalSamples - INMP441_RING_BUFFER_SIZE;  // tran ring: bo cu
    unread = INMP441_RING_BUFFER_SIZE;
    blockOverruns++;  // capture noi co khe hong -> DEV kiem tra con so nay
  }
  uint32_t start = (ringWriteIndex + INMP441_RING_BUFFER_SIZE - unread) %
                   INMP441_RING_BUFFER_SIZE;
  for (int i = 0; i < 1600; i++)
    dest1600[i] = ringBuffer[(start + i) % INMP441_RING_BUFFER_SIZE];
  blockConsumed += 1600;
  return 1600;
}
