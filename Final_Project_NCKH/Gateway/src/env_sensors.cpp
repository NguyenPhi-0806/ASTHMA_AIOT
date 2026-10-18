// Env sensor drivers (device only). Moi ham tra ok; fail -> khong set mask.
#include "gw_env.h"

#ifndef GW_ENV_TEST_HOST
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_BMP280.h>
#include <Adafruit_SGP30.h>
#include "gw_config.h"

static Adafruit_BMP280 s_bmp;
static Adafruit_SGP30 s_sgp;
static bool s_bmp_ok = false;
static bool s_sgp_ok = false;

// ---- DHT22 bit-bang (khong can lib) ----
static int dht_wait(int level, uint32_t timeout_us) {
    uint32_t start = micros();
    while (digitalRead(GW_DHT_PIN) == level) {
        if (micros() - start > timeout_us) return -1;
    }
    return (int)(micros() - start);
}

int env_dht_read(float *temp_c, float *hum_rh) {
    uint8_t data[5] = {0, 0, 0, 0, 0};
    pinMode(GW_DHT_PIN, OUTPUT);
    digitalWrite(GW_DHT_PIN, LOW);
    delay(2);
    digitalWrite(GW_DHT_PIN, HIGH);
    delayMicroseconds(30);
    pinMode(GW_DHT_PIN, INPUT_PULLUP);
    noInterrupts();
    if (dht_wait(HIGH, 256) < 0) { interrupts(); return 0; }
    if (dht_wait(LOW, 256) < 0) { interrupts(); return 0; }
    if (dht_wait(HIGH, 256) < 0) { interrupts(); return 0; }
    for (int i = 0; i < 40; i++) {
        if (dht_wait(LOW, 256) < 0) { interrupts(); return 0; }
        int hi = dht_wait(HIGH, 256);
        if (hi < 0) { interrupts(); return 0; }
        data[i / 8] <<= 1;
        if (hi > 40) data[i / 8] |= 1;  // >40us HIGH = bit 1
    }
    interrupts();
    uint8_t sum = (uint8_t)(data[0] + data[1] + data[2] + data[3]);
    if (sum != data[4]) return 0;  // checksum sai
    uint16_t raw_h = ((uint16_t)data[0] << 8) | data[1];
    uint16_t raw_t = ((uint16_t)data[2] << 8) | data[3];
    *hum_rh = raw_h / 10.0f;
    int16_t t = (int16_t)raw_t;
    if (t & 0x8000) t = -(int16_t)(t & 0x7FFF);  // am
    *temp_c = t / 10.0f;
    return 1;
}

int env_bmp_read(float *press_hpa) {
    if (!s_bmp_ok) return 0;
    float p = s_bmp.readPressure();
    if (p <= 0 || isnan(p)) return 0;
    *press_hpa = p / 100.0f;
    return 1;
}

int env_sgp_read(uint16_t *tvoc, uint16_t *eco2) {
    if (!s_sgp_ok) return 0;
    if (!s_sgp.IAQmeasure()) return 0;
    *tvoc = s_sgp.TVOC;
    *eco2 = s_sgp.eCO2;
    return 1;
}

void env_sensors_init(void) {
    Wire.begin(GW_I2C_SDA, GW_I2C_SCL);
    s_bmp_ok = s_bmp.begin(GW_BMP_ADDR);
    if (!s_bmp_ok) Serial.println("[ENV] BMP280 not found");
    s_sgp_ok = s_sgp.begin();
    if (!s_sgp_ok) Serial.println("[ENV] SGP30 not found");
}

void env_read_all(EnvSnapshot_t *e) {
    env_snapshot_clear(e);
    float t, h, p;
    uint16_t tv, ec;
    env_set_dht(e, env_dht_read(&t, &h), t, h);
    env_set_bmp(e, env_bmp_read(&p), p);
    env_set_sgp(e, env_sgp_read(&tv, &ec), tv, ec);
}

#else
int env_dht_read(float *t, float *h) { (void)t; (void)h; return 0; }
int env_bmp_read(float *p) { (void)p; return 0; }
int env_sgp_read(uint16_t *t, uint16_t *e) { (void)t; (void)e; return 0; }
void env_sensors_init(void) {}
void env_read_all(EnvSnapshot_t *e) { env_snapshot_clear(e); }
#endif