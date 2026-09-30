#include <Arduino.h>

#include "cloud/blynk_manager.h"
#include "network/wifi_manager.h"
#include "sensors/inmp441_sensor.h"
#include "sensors/max30102_sensor.h"
#include "sensors/oled_display.h"
#include "wav_recorder.h"
unsigned long lastDisplayUpdate = 0;

const unsigned long DISPLAY_INTERVAL = 200;

// Buffer waveform cho OLED (128 cot = rong man hinh)
static int16_t waveBuf[128];

void setup()
{
  Serial.begin(115200);

  // readStringUntil() mac dinh cho 1 giay -> lam nghen loop moi lan go lenh.
  Serial.setTimeout(20);

  delay(1000);

  Serial.println();
  Serial.println("==============================");
  Serial.println("      ASTHMA AIoT");
  Serial.println("      MAIN FIRMWARE");
  Serial.println("==============================");

  // ==========================
  // OLED
  // ==========================

  Serial.println("[SYSTEM] Starting OLED...");

  if (!oled_init())
  {
    Serial.println("[ERROR] OLED initialization failed!");

    while (true)
    {
      delay(1000);
    }
  }

  oled_showMessage("ASTHMA AIoT", "Initializing...");

  delay(500);

  // ==========================
  // MAX30102
  // ==========================

  Serial.println("[SYSTEM] Starting MAX30102...");

  if (!max30102_init())
  {
    Serial.println("[ERROR] MAX30102 initialization failed!");

    oled_showError("MAX30102 ERROR");

    while (true)
    {
      delay(1000);
    }
  }

  delay(500);

  // ==========================
  // INMP441
  // ==========================

  Serial.println("[SYSTEM] Starting INMP441...");

  if (!inmp441_init())
  {
    Serial.println("[ERROR] INMP441 initialization failed!");

    oled_showError("INMP441 ERROR");

    while (true)
    {
      delay(1000);
    }
  }

  delay(500);

  // ==========================
  // WIFI
  // ==========================

  Serial.println("[SYSTEM] Starting WiFi...");

  bool wifiOk = wifi_init();

  // ==========================
  // BLYNK
  // ==========================

  blynk_init();

  // ==========================
  // SYSTEM READY
  // ==========================

  Serial.println();
  Serial.println("==============================");
  Serial.println("      SYSTEM READY");
  Serial.printf("      WiFi : %s\n", wifiOk ? "CONNECTED" : "OFFLINE");
  Serial.println("==============================");

  oled_showReady();

  delay(1500);

  // IP cua MAY TINH dang chay pc_wav_receiver.py (khong phai IP cua ESP32).
  // Kiem tra bang: ip addr | grep "inet 192"  tren may Linux.
  wavRecorderSetServer("192.168.36.206", 5005);

  Serial.printf("[SYSTEM] Heap con trong: %u byte\n", (unsigned)ESP.getFreeHeap());
  wavRecorderInit();

  wavRecorderHandleCommand("normal");     // nhãn: normal / cough / wheeze
  wavRecorderHandleCommand("stream 300"); // thu 5 phút ngay khi khởi động
}

void loop()
{
  // == == == == == == == == == == == == ==
  // READ MAX30102
  // ==========================

  max30102_update();

  // ==========================
  // AUDIO: chi bat khi co finger, tru khi dang ghi .wav
  // ==========================

  bool fingerNow = max30102_hasFinger();

  // LUU Y: truoc day chi kiem tra isRecording() -> khi bat auto_on ma khong
  // dat tay len MAX30102, dong nay se TAT mic ngay o vong loop ke tiep,
  // auto-capture khong bao gio kich hoat duoc. Gio bo qua ca khi auto dang bat.
  if (!inmp441_isRecording() && !inmp441_isAutoCaptureEnabled() && !inmp441_isStreaming())
  {
    inmp441_setActive(fingerNow);
  }

  // ==========================
  // READ INMP441
  // ==========================

  inmp441_update();

  // ==========================
  // WIFI + BLYNK
  // ==========================

  wifi_update();

  blynk_setHealth(max30102_getAverageBPM(), max30102_hasFinger(),
                  inmp441_getRMS(), inmp441_getMeasuredRate());

  blynk_update();

  // ==========================
  // UPDATE OLED
  // ==========================

  if (millis() - lastDisplayUpdate >= DISPLAY_INTERVAL)
  {
    lastDisplayUpdate = millis();

    int waveLen = inmp441_readRaw(waveBuf, 128);

    oled_update(max30102_getBPM(), max30102_getAverageBPM(), max30102_getIR(),
                max30102_hasFinger(),

                inmp441_getRMS(), inmp441_getPeak(), inmp441_getMeasuredRate(),
                waveBuf, waveLen,

                wifi_isConnected(),

                blynk_isConnected(), blynk_getWindowRemainingSec(),
                blynk_isWindowValidSoFar());
  }
  // Gui file (neu co doan san sang). Ham nay co the ton vai tram ms,
  // nen goi sau khi da cap nhat OLED/Blynk trong vong loop nay.
  wavRecorderUpdate();

  if (Serial.available())
  {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    wavRecorderHandleCommand(cmd);
  }
}
