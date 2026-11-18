// Env snapshot + validity mask. EnvSnapshot_t dung chung voi gw_record.h
// (host-test duoc: khong Arduino).
#ifndef GW_ENV_H
#define GW_ENV_H

#include <stdint.h>

#define SENSOR_DHT_BIT0 0x01u
#define SENSOR_BMP_BIT1 0x02u
#define SENSOR_SGP_BIT2 0x04u
#define SENSOR_GPS_BIT3 0x08u
#define SENSOR_PM_BIT4 0x10u

typedef struct {
    float temp_c;
    float hum_rh;
    float press_hpa;
    uint16_t tvoc_ppb;
    uint16_t eco2_ppm;
    uint16_t pm25_ugm3;
    double lat;
    double lon;
    char utc[16];
    uint16_t valid_mask;
} EnvSnapshot_t;

static inline void env_snapshot_clear(EnvSnapshot_t *e) {
    e->temp_c = 0.0f;
    e->hum_rh = 0.0f;
    e->press_hpa = 0.0f;
    e->tvoc_ppb = 0;
    e->eco2_ppm = 0;
    e->pm25_ugm3 = 0;
    e->lat = 0.0;
    e->lon = 0.0;
    e->utc[0] = '\0';
    e->valid_mask = 0;
}

// Ghep truong do cam bien doc thanh cong. ok==0 bo qua (khong set bit, khong ghi gia tri).
static inline void env_set_dht(EnvSnapshot_t *e, int ok, float t, float h) {
    if (!ok) return;
    e->temp_c = t;
    e->hum_rh = h;
    e->valid_mask |= SENSOR_DHT_BIT0;
}
static inline void env_set_bmp(EnvSnapshot_t *e, int ok, float press_hpa) {
    if (!ok) return;
    e->press_hpa = press_hpa;
    e->valid_mask |= SENSOR_BMP_BIT1;
}
static inline void env_set_sgp(EnvSnapshot_t *e, int ok, uint16_t tvoc, uint16_t eco2) {
    if (!ok) return;
    e->tvoc_ppb = tvoc;
    e->eco2_ppm = eco2;
    e->valid_mask |= SENSOR_SGP_BIT2;
}
static inline void env_set_pm(EnvSnapshot_t *e, int ok, uint16_t pm25_ugm3) {
    if (!ok) return;
    e->pm25_ugm3 = pm25_ugm3;
    e->valid_mask |= SENSOR_PM_BIT4;
}
static inline void env_set_gps(EnvSnapshot_t *e, int ok, double lat, double lon, const char *utc) {
    if (!ok) return;
    e->lat = lat;
    e->lon = lon;
    if (utc) {
        int i = 0;
        for (; i < 15 && utc[i]; i++) e->utc[i] = utc[i];
        e->utc[i] = '\0';
    }
    e->valid_mask |= SENSOR_GPS_BIT3;
}

#endif