// NMEA GPS parse (header-only, host-testable). Chi GGA/RMC.
#ifndef GPS_PARSE_H
#define GPS_PARSE_H

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// Doi ddmm.mmmm -> do thap phan co dau. Tra 0 neu format sai.
static inline int gps_dm_to_deg(const char *field, char hemi, double *out) {
    if (!field || !*field) return 0;
    const char *dot = strchr(field, '.');
    if (dot == NULL) return 0;
    // Phan do = tat ca chu so truoc 2 chu so phut cuoi trong phan nguyen.
    int len = (int)(dot - field);
    if (len < 3) return 0;
    char degbuf[8];
    int deglen = len - 2;
    if (deglen > 7) deglen = 7;
    memcpy(degbuf, field, (size_t)deglen);
    degbuf[deglen] = '\0';
    double deg = atof(degbuf);
    double min = atof(field + deglen);
    double v = deg + min / 60.0;
    if (hemi == 'S' || hemi == 's' || hemi == 'W' || hemi == 'w') v = -v;
    *out = v;
    return 1;
}

// Kiem tra checksum NMEA (*XX = XOR cac ky tu giua $ va *). Tra 1 neu dung.
static inline int gps_checksum_ok(const char *sentence) {
    if (!sentence || sentence[0] != '$') return 0;
    const char *p = sentence + 1;
    uint8_t sum = 0;
    while (*p && *p != '*') { sum ^= (uint8_t)(*p); p++; }
    if (*p != '*' || p[1] == '\0' || p[2] == '\0') return 0;
    char hex[3] = {p[1], p[2], '\0'};
    uint8_t want = (uint8_t)strtol(hex, NULL, 16);
    return sum == want;
}

// Tach cau NMEA thanh mang field (toi da max). Tra so field.
// Ghi de dau ',' va '*' bang '\0' 1 LAN, nen goi truoc roi index mang.
static inline int gps_tokenize(char *buf, char *fields[], int max) {
    if (!buf) return 0;
    int n = 0;
    char *p = buf;
    if (*p == '$') p++;
    while (n < max && p && *p) {
        char *comma = strchr(p, ',');
        char *star = strchr(p, '*');
        char *end = comma;
        if (star && (!end || star < end)) end = star;
        if (end) *end = '\0';
        fields[n++] = p;
        if (!comma) break;
        p = comma + 1;
    }
    return n;
}

// Lay field thu n tu mang da tach. NULL neu ngoai pham vi.
static inline char *gps_get(char *fields[], int nfields, int n) {
    if (n < 0 || n >= nfields) return NULL;
    return fields[n];
}

// Lay gio UTC tu RMC (field 1: hhmmss.sss -> "hh:mm:ss"). Tra 1 neu ok.
static inline int gps_utc_rmc(const char *hhmmss, char *out, int outlen) {
    size_t L = hhmmss ? strlen(hhmmss) : 0;
    if (L < 6) return 0;
    if (outlen < 9) return 0;
    out[0] = hhmmss[0]; out[1] = hhmmss[1]; out[2] = ':';
    out[3] = hhmmss[2]; out[4] = hhmmss[3]; out[5] = ':';
    out[6] = hhmmss[4]; out[7] = hhmmss[5]; out[8] = '\0';
    return 1;
}

// Parse 1 cau GGA hoac RMC. Tra 1 neu co fix va ghi lat/lon/utc.
// GGA: field 2=lat 3=N/S 4=lon 5=E/W 6=fixq   (utc field 1)
// RMC: field 3=lat 4=N/S 5=lon 6=E/W 2=status A
static inline int gps_parse_sentence(const char *sentence, double *lat, double *lon,
                                     char *utc, int utclen, int *fix) {
    if (!sentence || sentence[0] != '$') return 0;
    if (!gps_checksum_ok(sentence)) return 0;  // cau hong -> bo
    char buf[128];
    size_t L = strlen(sentence);
    if (L >= sizeof(buf)) L = sizeof(buf) - 1;
    memcpy(buf, sentence, L);
    buf[L] = '\0';

    int is_gga = (strncmp(buf, "$GPGGA", 6) == 0) || (strncmp(buf, "$GNGGA", 6) == 0);
    int is_rmc = (strncmp(buf, "$GPRMC", 6) == 0) || (strncmp(buf, "$GNRMC", 6) == 0);
    if (!is_gga && !is_rmc) return 0;

    char *fields[32];
    int nf = gps_tokenize(buf, fields, 32);

    char *utc_f = gps_get(fields, nf, 1);
    char tmp_utc[16] = {0};
    if (utc_f) gps_utc_rmc(utc_f, tmp_utc, sizeof(tmp_utc));

    if (is_gga) {
        char *latf = gps_get(fields, nf, 2);
        char *ns = gps_get(fields, nf, 3);
        char *lonf = gps_get(fields, nf, 4);
        char *ew = gps_get(fields, nf, 5);
        char *fixq = gps_get(fields, nf, 6);
        int has_fix = fixq && atoi(fixq) > 0;
        if (fix) *fix = has_fix;
        if (!has_fix) return 0;
        if (!latf || !ns || !lonf || !ew) return 0;
        if (!gps_dm_to_deg(latf, ns[0], lat)) return 0;
        if (!gps_dm_to_deg(lonf, ew[0], lon)) return 0;
        if (utc && utclen >= 9) memcpy(utc, tmp_utc, 9);
        return 1;
    }
    // RMC
    char *status = gps_get(fields, nf, 2);
    char *latf = gps_get(fields, nf, 3);
    char *ns = gps_get(fields, nf, 4);
    char *lonf = gps_get(fields, nf, 5);
    char *ew = gps_get(fields, nf, 6);
    int has_fix = status && status[0] == 'A';
    if (fix) *fix = has_fix;
    if (!has_fix) return 0;
    if (!latf || !ns || !lonf || !ew) return 0;
    if (!gps_dm_to_deg(latf, ns[0], lat)) return 0;
    if (!gps_dm_to_deg(lonf, ew[0], lon)) return 0;
    if (utc && utclen >= 9) memcpy(utc, tmp_utc, 9);
    return 1;
}

#endif