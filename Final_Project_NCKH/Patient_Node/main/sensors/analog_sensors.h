#ifndef ANALOG_SENSORS_H
#define ANALOG_SENSORS_H
// Cam bien analog tren ADC1 (dung duoc khi WiFi bat), do trong 1 task rieng o core 1
// (uu tien cao hon loop/audio de xung LED 0,32 ms cua GP2Y khong bi keo dai):
//
//   Pin 18650 : "sau cong tac" -> cau chia 100k/100k -> GPIO1 (ADC1_CH0)      -> V = ADC x 2
//   GP2Y1014  : Vo -> cau chia 10k/(10k+10k) -> GPIO7 (ADC1_CH6)              -> Vo = ADC x 1,5
//               LED: GPIO17 -> 1k -> B cua NPN S8050, C -> chan 3 GP2Y       -> HIGH = LED sang
//
// Day noi: Patient_Node/so_do_mach/so_do_noi_pin_pm25*.png, HUONG_DAN_NOI_PIN_PM25.md.
// Ban test rieng tung linh kien: tests/05_pin_pm25.
#include <Arduino.h>

#define ANALOG_PIN_VBAT 1
#define ANALOG_PIN_DUST_VO 7
#define ANALOG_PIN_DUST_LED 17

bool analog_sensors_init(void);  // nap hieu chinh tu NVS + tao task do nen

// ---- Pin ---------------------------------------------------------------------
typedef enum {
  BAT_UNKNOWN = 0,  // chua do xong lan dau
  BAT_NONE,         // < 2,8 V: cong tac TAT / chay bang USB / chua noi day do pin
  BAT_OK,           // 2,8..4,35 V: dang chay bang pin
  BAT_EXTERNAL,     // > 4,35 V: diem do dang nhan ~5 V (USB/boost), khong phai pin
} bat_state_t;

bat_state_t bat_state(void);
float bat_voltage(void);   // V da loc (0 neu chua co)
int bat_percent(void);     // 0..100 khi BAT_OK, -1 khi khong chay pin
const char *bat_state_name(bat_state_t s);
// Hieu chinh: nhap ap pin do bang dong ho (V) -> luu he so vao NVS. false neu ngoai mien.
bool bat_calibrate(float actual_v);

// ---- Bui PM2.5 (Sharp GP2Y1014AU0F) --------------------------------------------
typedef struct {
  bool valid;      // da co so do on dinh (qua thoi gian khoi dong)
  float pm25;      // ug/m3 uoc tinh (trung vi 3 lan do gan nhat)
  float vo;        // V luc LED sang (trung binh 1 lan do)
  float vo_dark;   // V luc LED tat
  float baseline;  // V muc "khong khi sach" dang dung
  bool led_ok;     // Vo khi LED sang cao hon ro rang khi LED tat
  bool saturated;  // Vo gan tran (co vat chan / khoi day dac / day long)
  bool usable;     // DUOC PHEP dung de hien / bao dong: tin hieu tot lien tuc >= 1 phut
} dust_info_t;

dust_info_t dust_info(void);
// Lay so Vo hien tai lam muc "khong khi sach" (dat thiet bi o noi thoang, khong khoi) -> NVS.
bool dust_calibrate_clean(void);

#endif
