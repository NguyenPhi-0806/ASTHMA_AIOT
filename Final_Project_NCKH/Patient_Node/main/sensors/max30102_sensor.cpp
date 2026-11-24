#include "max30102_sensor.h"
#include "max30102_spo2.h"

#include "MAX30105.h"
#include "heartRate.h"
#include <Wire.h>

#define MAX30102_SDA 8
#define MAX30102_SCL 9
#define FINGER_THRESHOLD 50000
#define MAX_SAMPLES_PER_TICK 4  // gioi han I2C/loop de khong chan audio/OLED

static const byte RATE_SIZE = 4;

static MAX30105 particleSensor;
static byte rates[RATE_SIZE];
static byte rateSpot = 0;
static long lastBeat = 0;
static float beatsPerMinute = 0.0f;
static int beatAvg = 0;
static long lastIRValue = 0;
static long lastRedValue = 0;
static bool s_sleeping = false;
static spo2_estimator_t s_spo2;

bool max30102_init() {
  Serial.println();
  Serial.println("[MAX30102] Initializing (Red + IR HR/SpO2)...");

  if (!particleSensor.begin(Wire, I2C_SPEED_FAST)) {
    Serial.println("[MAX30102] Sensor not found!");
    return false;
  }

  // ledBrightness=0x24 (~7mA), sampleAverage=4, ledMode=2 (Red+IR only, tat Green),
  // sampleRate=100Hz (-> 25Hz FIFO hieu dung), pulseWidth=411us (18-bit), adcRange=4096.
  particleSensor.setup(0x24, 4, 2, 100, 411, 4096);
  particleSensor.setPulseAmplitudeRed(0x24);
  particleSensor.setPulseAmplitudeIR(0x24);
  particleSensor.setPulseAmplitudeGreen(0);
  particleSensor.clearFIFO();

  spo2_estimator_init(&s_spo2);
  s_sleeping = false;
  Serial.println("[MAX30102] OK (HR + SpO2 25Hz FIFO)");
  return true;
}

void max30102_sleep(bool enable) {
  if (enable == s_sleeping) return;
  s_sleeping = enable;
  if (enable) {
    particleSensor.shutDown();
    beatsPerMinute = 0.0f;
    beatAvg = 0;
    lastIRValue = 0;
    lastRedValue = 0;
    spo2_estimator_reset(&s_spo2);
  } else {
    particleSensor.wakeUp();
    particleSensor.clearFIFO();
    spo2_estimator_reset(&s_spo2);
  }
}

void max30102_update() {
  if (s_sleeping) return;

  particleSensor.check();  // non-blocking I2C poll tu FIFO cua MAX30102
  int processed = 0;
  while (particleSensor.available() && processed < MAX_SAMPLES_PER_TICK) {
    uint32_t redVal = particleSensor.getFIFORed();
    uint32_t irVal = particleSensor.getFIFOIR();
    particleSensor.nextSample();
    processed++;

    lastRedValue = (long)redVal;
    lastIRValue = (long)irVal;

    if (irVal < FINGER_THRESHOLD) {
      beatsPerMinute = 0.0f;
      beatAvg = 0;
      spo2_estimator_reset(&s_spo2);
      continue;
    }

    // 1. Heart Rate (IR peak detection)
    if (checkForBeat((int32_t)irVal)) {
      long delta = millis() - lastBeat;
      lastBeat = millis();
      if (delta > 0) {
        beatsPerMinute = 60.0f / ((float)delta / 1000.0f);
        if (beatsPerMinute > 20.0f && beatsPerMinute < 255.0f) {
          rates[rateSpot++] = (byte)beatsPerMinute;
          rateSpot %= RATE_SIZE;
          int sum = 0;
          for (byte x = 0; x < RATE_SIZE; x++) sum += rates[x];
          beatAvg = sum / RATE_SIZE;
        }
      }
    }

    // 2. SpO2 (Red + IR Ratio-of-Ratios + Pearson motion filter)
    spo2_estimator_push(&s_spo2, redVal, irVal);
  }
}

long max30102_getIR() { return lastIRValue; }
long max30102_getRed() { return lastRedValue; }

float max30102_getBPM() { return beatsPerMinute; }
int max30102_getAverageBPM() { return beatAvg; }

float max30102_getSpO2() { return s_spo2.valid ? s_spo2.spo2_ema : -1.0f; }
uint16_t max30102_getSpO2x100() { return spo2_estimator_x100(&s_spo2); }
bool max30102_hasSpO2() { return s_spo2.valid; }

bool max30102_hasFinger() { return lastIRValue >= FINGER_THRESHOLD; }
