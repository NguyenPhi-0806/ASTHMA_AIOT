#ifndef ENV_SENSORS_H
#define ENV_SENSORS_H
#include "gw_env.h"
// Moi ham tra 1 neu doc thanh cong, 0 neu fail (khong ghi gia tri).
int env_bme_read(float *temp_c, float *hum_rh, float *press_hpa);
int env_pm_read(uint16_t *pm25_ugm3);
int env_sgp_read(uint16_t *tvoc, uint16_t *eco2);
void env_sensors_init(void);
void env_sensors_reprobe(uint32_t now_ms);
void env_read_all(EnvSnapshot_t *e);
void env_read_all_at(EnvSnapshot_t *e, uint32_t now_ms);
uint32_t env_sensors_reprobe_count(void);
#endif
