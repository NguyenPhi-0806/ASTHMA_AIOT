#ifndef OLED_DISPLAY_H
#define OLED_DISPLAY_H

#include <Arduino.h>

bool oled_init();

void oled_showMessage(const char *title, const char *message);

void oled_showError(const char *message);

void oled_showReady();
void oled_setPower(bool on);

// Trang thai cam bien that de man READY khong ghi cung "OK".
void oled_setSensorStatus(bool maxOk, bool bmeOk);

// Pin tren man hinh: goc tren phai (bieu tuong + %), goc duoi phai (so V).
// st: 0 = chua do, 1 = khong thay pin (dang dung USB), 2 = pin binh thuong,
//     3 = ap cao hon muc pin (can kiem tra day / hieu chinh "batcal").
void oled_setBattery(int st, float volts, int pct);
// true: tieu de doi thanh "DANG NGHE" (che do nghe tu dong).
void oled_setListening(bool on);

// envOk=true: dong duoi hien "T:27.3C H:65% P:1008" thay cho toc do mau mic
// (mic mat du lieu thi tieu de doi thanh "MIC: NO DATA").
// pm25 / batPct >= 0: dong RMS/PK doi thanh "PM2.5:12 PIN:78%" (-1 = khong co -> "--").
void oled_update(float bpm, int averageBpm, long irValue, bool fingerDetected,
                 float rms, int32_t peak, uint32_t audioRate,
                 const int16_t *wave, int waveLen,
                 bool wifiConnected,
                 bool blynkConnected, unsigned long blynkRemainingSec,
                 bool blynkWindowValid,
                 float spo2Pct = -1.0f,
                 bool envOk = false, float tempC = 0.0f, float humRh = 0.0f,
                 float pressHpa = 0.0f, int pm25 = -1, int batPct = -1);

#endif