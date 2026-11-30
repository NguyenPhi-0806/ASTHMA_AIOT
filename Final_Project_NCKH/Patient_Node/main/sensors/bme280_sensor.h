#ifndef BME280_SENSOR_H
#define BME280_SENSOR_H
// BME280 (nhiet do / do am / ap suat phong) tren bus I2C chung voi OLED + MAX30102
// (SDA 8, SCL 9; dia chi 0x76, thu 0x77). Bat bang NODE_ENABLE_BME280=1.
//
// Che do FORCED, oversampling x1, khong filter (Bosch khuyen cho "weather monitoring"):
// moi lan do ~10ms roi cam bien ngu -> gan nhu khong tu nong, it ton dien.
// Khong co cam bien / mat ket noi: ham tra false, he thong van chay (nhu MAX30102),
// tu do lai moi 30s. Cam bien la BMP280 (khong co do am) -> bao ro trong log.
#include <Arduino.h>

bool bme280_init(void);               // goi SAU oled_init() (Wire da begin chan 8/9)
void bme280_update(uint32_t now_ms);  // goi trong loop(): do moi 10s, tu do lai khi mat
bool bme280_present(void);            // dang thay BME280 va doc duoc
// Gia tri hop le gan nhat (doc thanh cong trong 60s). false = khong co so moi.
bool bme280_get(float *t_c, float *rh, float *p_hpa);
// "BME280" | "BMP280 (khong do am)" | "chip la 0x.." | "khong thay" | "tat"
const char *bme280_chip_name(void);

#endif
