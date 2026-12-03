#include "../node_features.h"
#include "bme280_sensor.h"

#if NODE_ENABLE_BME280

#include <Adafruit_BME280.h>
#include <Wire.h>
#include <math.h>

#define BME280_READ_MS 10000UL     // chu ky do
#define BME280_MAX_AGE_MS 60000UL  // qua 60s khong doc duoc -> coi nhu khong co so
#define BME280_REPROBE_MS 30000UL  // mat cam bien -> do lai moi 30s
#define BME280_FAIL_MAX 3          // doc loi 3 lan lien tiep -> coi la mat
// Bu sai so tu nong khi cam bien dat sat ESP32 / trong hop: dat canh nhiet ke chuan,
// lay (nhiet ke - BME280) roi them -DBME280_TEMP_OFFSET_C=-1.5 vao platformio.ini.
#ifndef BME280_TEMP_OFFSET_C
#define BME280_TEMP_OFFSET_C 0.0f
#endif

#define BME280_CHIP_ID 0x60
#define BMP280_CHIP_ID 0x58

static Adafruit_BME280 s_bme;
static bool s_ok = false;
static uint8_t s_addr = 0;
static uint8_t s_chip = 0;  // thanh ghi 0xD0 (0 = khong tra loi)
static uint8_t s_fail = 0;
static uint32_t s_last_read_ms = 0;
static uint32_t s_last_probe_ms = 0;
static uint32_t s_last_ok_ms = 0;
static bool s_have = false;
static float s_t = 0.0f, s_rh = 0.0f, s_p = 0.0f;
static char s_name[24] = "khong thay";

static uint8_t read_chip_id(uint8_t addr) {
  Wire.beginTransmission(addr);
  Wire.write(0xD0);
  if (Wire.endTransmission(false) != 0) return 0;
  if (Wire.requestFrom((int)addr, 1) != 1) return 0;
  return (uint8_t)Wire.read();
}

static bool probe(void) {
  s_ok = false;
  s_chip = 0;
  static const uint8_t kAddrs[2] = {0x76, 0x77};
  for (uint8_t a : kAddrs) {
    uint8_t id = read_chip_id(a);
    if (id == 0) continue;
    s_addr = a;
    s_chip = id;
    break;
  }
  if (s_chip == 0) {
    snprintf(s_name, sizeof(s_name), "khong thay");
    return false;
  }
  if (s_chip == BMP280_CHIP_ID) {
    snprintf(s_name, sizeof(s_name), "BMP280 (khong do am)");
    return false;
  }
  if (s_chip != BME280_CHIP_ID) {
    snprintf(s_name, sizeof(s_name), "chip la 0x%02X", (unsigned)s_chip);
    return false;
  }
  if (!s_bme.begin(s_addr, &Wire)) {
    snprintf(s_name, sizeof(s_name), "BME280 loi khoi tao");
    return false;
  }
  s_bme.setSampling(Adafruit_BME280::MODE_FORCED,
                    Adafruit_BME280::SAMPLING_X1,  // nhiet do
                    Adafruit_BME280::SAMPLING_X1,  // ap suat
                    Adafruit_BME280::SAMPLING_X1,  // do am
                    Adafruit_BME280::FILTER_OFF);
  s_bme.setTemperatureCompensation(BME280_TEMP_OFFSET_C);
  snprintf(s_name, sizeof(s_name), "BME280");
  s_ok = true;
  s_fail = 0;
  return true;
}

static bool read_once(void) {
  if (!s_bme.takeForcedMeasurement()) return false;
  float t = s_bme.readTemperature();
  float p = s_bme.readPressure() / 100.0f;
  float h = s_bme.readHumidity();
  // Mien do cua BME280; day I2C long thuong ra so vo ly (vd -142 C) -> tinh la loi.
  if (!(t >= -40.0f && t <= 85.0f)) return false;
  if (!(h >= 0.0f && h <= 100.0f)) return false;
  if (!(p >= 300.0f && p <= 1100.0f)) return false;
  s_t = t;
  s_rh = h;
  s_p = p;
  return true;
}

bool bme280_init(void) {
  s_last_probe_ms = millis();
  if (!probe()) {
    log_w("[BME] %s (I2C 0x76/0x77, SDA 8 SCL 9)", s_name);
    return false;
  }
  s_last_read_ms = millis();
  if (read_once()) {
    s_have = true;
    s_last_ok_ms = millis();
  }
  log_i("[BME] %s @0x%02X: T=%.1fC RH=%.1f%% P=%.1fhPa", s_name, (unsigned)s_addr, (double)s_t,
        (double)s_rh, (double)s_p);
  return true;
}

void bme280_update(uint32_t now_ms) {
  if (!s_ok) {
    if (now_ms - s_last_probe_ms < BME280_REPROBE_MS) return;
    s_last_probe_ms = now_ms;
    if (!probe()) return;
    log_i("[BME] do lai OK: %s @0x%02X", s_name, (unsigned)s_addr);
    s_last_read_ms = now_ms - BME280_READ_MS;  // doc ngay
  }
  if (now_ms - s_last_read_ms < BME280_READ_MS) return;
  s_last_read_ms = now_ms;
  if (read_once()) {
    s_fail = 0;
    s_have = true;
    s_last_ok_ms = now_ms;
  } else if (++s_fail >= BME280_FAIL_MAX) {
    s_ok = false;
    s_last_probe_ms = now_ms;
    snprintf(s_name, sizeof(s_name), "BME280 mat ket noi");
    log_w("[BME] doc loi %d lan lien tiep -> do lai sau 30s", BME280_FAIL_MAX);
  }
}

bool bme280_present(void) { return s_ok; }

bool bme280_get(float *t_c, float *rh, float *p_hpa) {
  if (!s_have || millis() - s_last_ok_ms > BME280_MAX_AGE_MS) return false;
  if (t_c) *t_c = s_t;
  if (rh) *rh = s_rh;
  if (p_hpa) *p_hpa = s_p;
  return true;
}

const char *bme280_chip_name(void) { return s_name; }

#else  // NODE_ENABLE_BME280 = 0: stub, he thong chay nhu chua co cam bien

bool bme280_init(void) { return false; }
void bme280_update(uint32_t now_ms) { (void)now_ms; }
bool bme280_present(void) { return false; }
bool bme280_get(float *t_c, float *rh, float *p_hpa) {
  (void)t_c;
  (void)rh;
  (void)p_hpa;
  return false;
}
const char *bme280_chip_name(void) { return "tat"; }

#endif  // NODE_ENABLE_BME280
