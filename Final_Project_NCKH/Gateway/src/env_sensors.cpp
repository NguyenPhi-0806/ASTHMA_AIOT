// Env sensor drivers (device only). Moi ham tra ok; fail -> khong set mask.
#include "gw_env.h"

#ifndef GW_ENV_TEST_HOST
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_BME280.h>
#include <Adafruit_SGP30.h>
#include "gw_config.h"

static Adafruit_BME280 s_bme;
static Adafruit_SGP30 s_sgp;
static bool s_bme_ok = false;
static bool s_sgp_ok = false;
static uint8_t s_bme_fails = 0;
static uint8_t s_sgp_fails = 0;
static uint32_t s_sgp_init_ms = 0;
static uint32_t s_last_reprobe_ms = 0;
static uint32_t s_reprobe_ok = 0;
static HardwareSerial PmSerial(2);

// PMS5003: 9600 8N1, khung 32 byte, header 0x42 0x4D, checksum = tong byte 2..29.
// Chi can TX cua cam bien -> RX cua ESP (GPIO25). Model khac (SDS011/GP2Y)
// chi can thay phan doc khung nay; duong du lieu phia sau khong doi.
static int pms5003_parse(const uint8_t *f, uint16_t *pm25) {
    if (f[0] != 0x42 || f[1] != 0x4D) return 0;
    if (((uint16_t)f[2] << 8 | f[3]) != 28) return 0;  // data len
    uint16_t sum = 0;
    for (int i = 2; i <= 29; i++) sum += f[i];
    if (sum != ((uint16_t)f[30] << 8 | f[31])) return 0;
    *pm25 = ((uint16_t)f[6] << 8) | f[7];  // PM2.5 ug/m3
    return 1;
}

int env_pm_read(uint16_t *pm25) {
    uint8_t frame[32];
    int idx = 0;
    uint32_t start = millis();
    while (millis() - start < 1500) {  // cho goi dau, cam bien gui ~1 lan/s
        while (PmSerial.available()) {
            uint8_t c = (uint8_t)PmSerial.read();
            if (idx == 0) {
                if (c == 0x42) frame[idx++] = c;
            } else if (idx == 1) {
                frame[idx++] = c;  // ky vong 0x4D (kiem o parse)
            } else if (idx < 32) {
                frame[idx++] = c;
                if (idx == 32) {
                    if (pms5003_parse(frame, pm25)) return 1;
                    idx = 0;  // khung loi -> cho header 0x42 tiep theo
                }
            }
        }
        delay(1);
    }
    return 0;
}

int env_bme_read(float *temp_c, float *hum_rh, float *press_hpa) {
    if (!s_bme_ok) return 0;
    float t = s_bme.readTemperature();
    float h = s_bme.readHumidity();
    float p = s_bme.readPressure();  // Pa
    if (isnan(t) || isnan(h) || isnan(p) || p <= 0) {
        if (++s_bme_fails >= 3) {
            s_bme_ok = false;  // kich hoat auto re-probe I2C
            Serial.println("[ENV] BME280 read fail x3 -> mark offline for re-probe");
        }
        return 0;
    }
    s_bme_fails = 0;
    *temp_c = t;
    *hum_rh = h;
    *press_hpa = p / 100.0f;
    return 1;
}

int env_sgp_read(uint16_t *tvoc, uint16_t *eco2) {
    if (!s_sgp_ok) return 0;
    if (!s_sgp.IAQmeasure()) {
        if (++s_sgp_fails >= 3) {
            s_sgp_ok = false;
            Serial.println("[ENV] SGP30 read fail x3 -> mark offline for re-probe");
        }
        return 0;
    }
    s_sgp_fails = 0;
    // Van goi IAQmeasure() trong 15s warm-up de on dinh baseline, nhung chua coi la hop le.
    if (!env_sgp_ready(s_sgp_init_ms, millis(), GW_SGP_WARMUP_MS)) return 0;
    *tvoc = s_sgp.TVOC;
    *eco2 = s_sgp.eCO2;
    return 1;
}

void env_sensors_init(void) {
    Wire.begin(GW_I2C_SDA, GW_I2C_SCL);
    s_bme_ok = s_bme.begin(GW_BME_ADDR);
    s_bme_fails = 0;
    if (!s_bme_ok) Serial.println("[ENV] BME280 not found");
    s_sgp_ok = s_sgp.begin();
    s_sgp_fails = 0;
    if (s_sgp_ok) {
        s_sgp_init_ms = millis();
        Serial.println("[ENV] SGP30 OK (warming up 15s)");
    } else {
        Serial.println("[ENV] SGP30 not found");
    }
    s_last_reprobe_ms = millis();
    PmSerial.begin(9600, SERIAL_8N1, GW_PM_RX, -1);  // chi RX
}

void env_sensors_reprobe(uint32_t now_ms) {
    if (s_bme_ok && s_sgp_ok) return;
    if ((uint32_t)(now_ms - s_last_reprobe_ms) < GW_REPROBE_INTERVAL_MS) return;
    s_last_reprobe_ms = now_ms;
    if (!s_bme_ok) {
        if (s_bme.begin(GW_BME_ADDR)) {
            s_bme_ok = true;
            s_bme_fails = 0;
            s_reprobe_ok++;
            Serial.println("[ENV] BME280 re-probe OK");
        }
    }
    if (!s_sgp_ok) {
        if (s_sgp.begin()) {
            s_sgp_ok = true;
            s_sgp_fails = 0;
            s_sgp_init_ms = now_ms;
            s_reprobe_ok++;
            Serial.println("[ENV] SGP30 re-probe OK (warming up 15s)");
        }
    }
}

uint32_t env_sensors_reprobe_count(void) { return s_reprobe_ok; }

void env_read_all_at(EnvSnapshot_t *e, uint32_t now_ms) {
    float t, h, p;
    uint16_t tv, ec, pm;
    int ok = env_bme_read(&t, &h, &p);
    env_set_dht_at(e, ok, t, h, now_ms);   // bit0: nhiet do + do am (tu BME280)
    env_set_bmp_at(e, ok, p, now_ms);      // bit1: ap suat (tu BME280)
    env_set_sgp_at(e, env_sgp_read(&tv, &ec), tv, ec, now_ms);
    env_set_pm_at(e, env_pm_read(&pm), pm, now_ms);
}

void env_read_all(EnvSnapshot_t *e) {
    env_snapshot_clear(e);
    env_read_all_at(e, millis());
}

#else
int env_bme_read(float *t, float *h, float *p) { (void)t; (void)h; (void)p; return 0; }
int env_pm_read(uint16_t *pm) { (void)pm; return 0; }
int env_sgp_read(uint16_t *t, uint16_t *e) { (void)t; (void)e; return 0; }
void env_sensors_init(void) {}
void env_sensors_reprobe(uint32_t now_ms) { (void)now_ms; }
void env_read_all_at(EnvSnapshot_t *e, uint32_t now_ms) { (void)e; (void)now_ms; }
void env_read_all(EnvSnapshot_t *e) { env_snapshot_clear(e); }
uint32_t env_sensors_reprobe_count(void) { return 0; }
#endif
