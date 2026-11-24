// CompleteRecord JSON (header-only, host-test). Khong dung Arduino String.
// Hop dong 512 B; buffer nho -> tra 0 + out[0]='\0' (khong bao gio JSON cat cut).
#ifndef GW_RECORD_H
#define GW_RECORD_H

#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include "secure_link.h"
#include "gw_env.h"

static inline const char *gw_bad_reason_name(uint8_t code) {
    switch (code) {
        case 1: return "TOO_QUIET";
        case 2: return "CLIPPING";
        case 3: return "RUMBLE";
        case 4: return "NOISE";
        case 5: return "INACTIVE";
        default: return NULL;
    }
}

static inline int gw_pack_json(const Node_Payload_t *node, uint32_t seq,
                               const EnvSnapshot_t *env, int rssi_dbm,
                               uint32_t gw_ts_ms, uint32_t epoch_s, int time_ok,
                               char *out, size_t outlen) {
    if (!node || !env || !out || outlen < 64) {
        if (out && outlen) out[0] = '\0';
        return 0;
    }
    int n = snprintf(out, outlen,
                     "{\"seq\":%lu,\"node\":{\"event\":%u,\"conf\":%u",
                     (unsigned long)seq, (unsigned)node->event, (unsigned)node->conf);
    if (n < 0 || (size_t)n >= outlen) { out[0] = '\0'; return 0; }
    if (node->rfu[0] | node->rfu[1] | node->rfu[2] |
        node->rfu[3] | node->rfu[4] | node->rfu[5]) {
        int m = snprintf(out + n, outlen - n, ",\"node_id\":\"%02x%02x%02x%02x%02x%02x\"",
                         node->rfu[0], node->rfu[1], node->rfu[2],
                         node->rfu[3], node->rfu[4], node->rfu[5]);
        if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
        n += m;
    }
    if (node->event == 6 && node->rfu[6] != 0) {
        const char *br = gw_bad_reason_name(node->rfu[6]);
        if (br) {
            int m = snprintf(out + n, outlen - n, ",\"bad_reason\":\"%s\"", br);
            if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
            n += m;
        }
    }
    if (node->vitals_valid) {
        if (node->hr > 0) {
            int m = snprintf(out + n, outlen - n, ",\"hr\":%u", (unsigned)node->hr);
            if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
            n += m;
        }
        if (node->spo2 != 0xFFFF) {
            int m = snprintf(out + n, outlen - n, ",\"spo2\":%u", (unsigned)node->spo2);
            if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
            n += m;
        }
    }
    int m = snprintf(out + n, outlen - n, "},\"valid_mask\":%u,\"rssi_dbm\":%d,\"gw_ts_ms\":%lu,"
                     "\"gw_epoch\":%lu,\"time_ok\":%d",
                     (unsigned)env->valid_mask, rssi_dbm, (unsigned long)gw_ts_ms,
                     (unsigned long)epoch_s, time_ok ? 1 : 0);
    if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
    n += m;

    if (env->valid_mask & SENSOR_DHT_BIT0) {
        m = snprintf(out + n, outlen - n, ",\"temp_c\":%.1f,\"hum_rh\":%.1f",
                     (double)env->temp_c, (double)env->hum_rh);
        if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
        n += m;
    }
    if (env->valid_mask & SENSOR_BMP_BIT1) {
        m = snprintf(out + n, outlen - n, ",\"press_hpa\":%.1f", (double)env->press_hpa);
        if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
        n += m;
    }
    if (env->valid_mask & SENSOR_SGP_BIT2) {
        m = snprintf(out + n, outlen - n, ",\"tvoc_ppb\":%u,\"eco2_ppm\":%u",
                     (unsigned)env->tvoc_ppb, (unsigned)env->eco2_ppm);
        if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
        n += m;
    }
    if (env->valid_mask & SENSOR_PM_BIT4) {
        m = snprintf(out + n, outlen - n, ",\"pm25\":%u", (unsigned)env->pm25_ugm3);
        if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
        n += m;
    }
    if (env->valid_mask & SENSOR_GPS_BIT3) {
        m = snprintf(out + n, outlen - n, ",\"lat\":%.5f,\"lon\":%.5f,\"utc\":\"%s\"",
                     env->lat, env->lon, env->utc);
        if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
        n += m;
    }
    m = snprintf(out + n, outlen - n, "}");
    if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
    n += m;
    return n;
}

// Ban tin moi truong dinh ky -> topic asthma/env (khong seq/node).
// Chi gui field co bit tuong ung; van gui khung rong (valid_mask:0) lam nhip song.
static inline int gw_pack_env_json(const EnvSnapshot_t *env, const char *gw_id,
                                   uint32_t gw_ts_ms, uint32_t epoch_s,
                                   char *out, size_t outlen) {
    if (!env || !gw_id || !out || outlen < 64) {
        if (out && outlen) out[0] = '\0';
        return 0;
    }
    int n = snprintf(out, outlen,
                     "{\"gw_id\":\"%s\",\"valid_mask\":%u,\"gw_ts_ms\":%lu,"
                     "\"gw_epoch\":%lu",
                     gw_id, (unsigned)env->valid_mask, (unsigned long)gw_ts_ms,
                     (unsigned long)epoch_s);
    if (n < 0 || (size_t)n >= outlen) { out[0] = '\0'; return 0; }

    if (env->valid_mask & SENSOR_DHT_BIT0) {
        int m = snprintf(out + n, outlen - n, ",\"temp_c\":%.1f,\"hum_rh\":%.1f",
                         (double)env->temp_c, (double)env->hum_rh);
        if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
        n += m;
    }
    if (env->valid_mask & SENSOR_BMP_BIT1) {
        int m = snprintf(out + n, outlen - n, ",\"press_hpa\":%.1f",
                         (double)env->press_hpa);
        if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
        n += m;
    }
    if (env->valid_mask & SENSOR_PM_BIT4) {
        int m = snprintf(out + n, outlen - n, ",\"pm25\":%u",
                         (unsigned)env->pm25_ugm3);
        if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
        n += m;
    }
    int m = snprintf(out + n, outlen - n, "}");
    if (m < 0 || (size_t)(n + m) >= outlen) { out[0] = '\0'; return 0; }
    n += m;
    return n;
}

#endif