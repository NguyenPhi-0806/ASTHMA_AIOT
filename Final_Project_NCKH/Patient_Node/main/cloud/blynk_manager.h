#ifndef BLYNK_MANAGER_H
#define BLYNK_MANAGER_H

#include <Arduino.h>

// Config Blynk (khong block - ket noi dien ra trong blynk_update).
// Token: NVS (nap qua app) > BLYNK_AUTH_TOKEN trong secrets.h; ca 2 rong -> tat, tra false.
bool blynk_init();

// Luu token moi (tu app qua Bluetooth) va ket noi lai.
bool blynk_setToken(const char *token);
// Factory reset: xoa token trong NVS.
void blynk_forget();

// Goi trong loop - chay Blynk.run(), gui trang thai khi doi (<=1 lan/s) va
// push suc khoe moi 1 phut (chi hop le neu finger duoc giu lien tuc suot ca phut do)
void blynk_update();

bool blynk_isEnabled();
bool blynk_isConnected();

// So giay con lai truoc khi het cua so 1 phut hien tai (0 neu vua push xong)
unsigned long blynk_getWindowRemainingSec();

// Cua so hien tai co con hop le khong (finger chua bi rut ra lan nao
// tu dau cua so den gio) - dung de hien thi len OLED
bool blynk_isWindowValidSoFar();

// Cap nhat gia tri moi nhat tu sensor - se duoc push trong blynk_update
void blynk_setHealth(int avgBpm, bool fingerDetected, float rms,
                     uint32_t audioRate);

// Trang thai realtime: V4 che do/tien trinh, V5 ket qua AI, V6 p_wheeze %, V1 SpO2 (-1 = khong co).
void blynk_setStatus(const char *mode, const char *lastResult, float pWheezePct, float spo2Pct);

#endif
