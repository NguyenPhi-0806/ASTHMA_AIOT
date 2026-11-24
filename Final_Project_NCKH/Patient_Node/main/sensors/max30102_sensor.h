#ifndef MAX30102_SENSOR_H
#define MAX30102_SENSOR_H

#include <Arduino.h>
#include <stdint.h>

bool max30102_init();
void max30102_update();
void max30102_sleep(bool enable);

long max30102_getIR();
long max30102_getRed();

float max30102_getBPM();
int max30102_getAverageBPM();

float max30102_getSpO2();       // -1.0f if unavailable
uint16_t max30102_getSpO2x100();// SpO2 * 100 (e.g. 9850 = 98.50%), 0xFFFF if absent
bool max30102_hasSpO2();

bool max30102_hasFinger();

#endif
