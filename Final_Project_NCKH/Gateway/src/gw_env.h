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
    uint32_t ts_dht_ms;
    uint32_t ts_bmp_ms;
    uint32_t ts_sgp_ms;
    uint32_t ts_gps_ms;
    uint32_t ts_pm_ms;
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
    e->ts_dht_ms = 0;
    e->ts_bmp_ms = 0;
    e->ts_sgp_ms = 0;
    e->ts_gps_ms = 0;
    e->ts_pm_ms = 0;
}

// Ghep truong do cam bien doc thanh cong kem timestamp (host-test duoc).
static inline void env_set_dht_at(EnvSnapshot_t *e, int ok, float t, float h, uint32_t now_ms) {
    if (!ok) return;
    e->temp_c = t;
    e->hum_rh = h;
    e->ts_dht_ms = now_ms;
    e->valid_mask |= SENSOR_DHT_BIT0;
}
static inline void env_set_bmp_at(EnvSnapshot_t *e, int ok, float press_hpa, uint32_t now_ms) {
    if (!ok) return;
    e->press_hpa = press_hpa;
    e->ts_bmp_ms = now_ms;
    e->valid_mask |= SENSOR_BMP_BIT1;
}
static inline void env_set_sgp_at(EnvSnapshot_t *e, int ok, uint16_t tvoc, uint16_t eco2,
                                  uint32_t now_ms) {
    if (!ok) return;
    e->tvoc_ppb = tvoc;
    e->eco2_ppm = eco2;
    e->ts_sgp_ms = now_ms;
    e->valid_mask |= SENSOR_SGP_BIT2;
}
static inline void env_set_pm_at(EnvSnapshot_t *e, int ok, uint16_t pm25_ugm3, uint32_t now_ms) {
    if (!ok) return;
    e->pm25_ugm3 = pm25_ugm3;
    e->ts_pm_ms = now_ms;
    e->valid_mask |= SENSOR_PM_BIT4;
}
static inline void env_set_gps_at(EnvSnapshot_t *e, int ok, double lat, double lon,
                                  const char *utc, uint32_t now_ms) {
    if (!ok) return;
    e->lat = lat;
    e->lon = lon;
    if (utc) {
        int i = 0;
        for (; i < 15 && utc[i]; i++) e->utc[i] = utc[i];
        e->utc[i] = '\0';
    }
    e->ts_gps_ms = now_ms;
    e->valid_mask |= SENSOR_GPS_BIT3;
}

// Backward-compatible wrappers (ts=0)
static inline void env_set_dht(EnvSnapshot_t *e, int ok, float t, float h) {
    env_set_dht_at(e, ok, t, h, 0u);
}
static inline void env_set_bmp(EnvSnapshot_t *e, int ok, float press_hpa) {
    env_set_bmp_at(e, ok, press_hpa, 0u);
}
static inline void env_set_sgp(EnvSnapshot_t *e, int ok, uint16_t tvoc, uint16_t eco2) {
    env_set_sgp_at(e, ok, tvoc, eco2, 0u);
}
static inline void env_set_pm(EnvSnapshot_t *e, int ok, uint16_t pm25_ugm3) {
    env_set_pm_at(e, ok, pm25_ugm3, 0u);
}
static inline void env_set_gps(EnvSnapshot_t *e, int ok, double lat, double lon, const char *utc) {
    env_set_gps_at(e, ok, lat, lon, utc, 0u);
}

// Loai bo bit hop le khi du lieu da qua han TTL (wrap-safe uint32_t).
// Tra ve bitmask cac cam bien vua bi danh dau het han.
static inline uint16_t env_prune_stale(EnvSnapshot_t *e, uint32_t now_ms,
                                       uint32_t env_max_age_ms, uint32_t gps_max_age_ms) {
    uint16_t expired = 0u;
    if ((e->valid_mask & SENSOR_DHT_BIT0) &&
        (uint32_t)(now_ms - e->ts_dht_ms) > env_max_age_ms) {
        e->valid_mask &= (uint16_t)~SENSOR_DHT_BIT0;
        expired |= SENSOR_DHT_BIT0;
    }
    if ((e->valid_mask & SENSOR_BMP_BIT1) &&
        (uint32_t)(now_ms - e->ts_bmp_ms) > env_max_age_ms) {
        e->valid_mask &= (uint16_t)~SENSOR_BMP_BIT1;
        expired |= SENSOR_BMP_BIT1;
    }
    if ((e->valid_mask & SENSOR_SGP_BIT2) &&
        (uint32_t)(now_ms - e->ts_sgp_ms) > env_max_age_ms) {
        e->valid_mask &= (uint16_t)~SENSOR_SGP_BIT2;
        expired |= SENSOR_SGP_BIT2;
    }
    if ((e->valid_mask & SENSOR_PM_BIT4) &&
        (uint32_t)(now_ms - e->ts_pm_ms) > env_max_age_ms) {
        e->valid_mask &= (uint16_t)~SENSOR_PM_BIT4;
        expired |= SENSOR_PM_BIT4;
    }
    if ((e->valid_mask & SENSOR_GPS_BIT3) &&
        (uint32_t)(now_ms - e->ts_gps_ms) > gps_max_age_ms) {
        e->valid_mask &= (uint16_t)~SENSOR_GPS_BIT3;
        expired |= SENSOR_GPS_BIT3;
    }
    return expired;
}

// Kiem tra SGP30 da qua cua so warm-up hay chua (wrap-safe).
static inline int env_sgp_ready(uint32_t init_ms, uint32_t now_ms, uint32_t warmup_ms) {
    return (uint32_t)(now_ms - init_ms) >= warmup_ms ? 1 : 0;
}

#endif