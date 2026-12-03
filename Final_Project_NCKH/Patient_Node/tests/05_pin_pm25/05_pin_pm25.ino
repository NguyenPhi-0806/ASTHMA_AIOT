// =====================================================================
// 05_pin_pm25: test do ap pin 18650 va cam bien bui Sharp GP2Y1014AU0F
// Day noi theo so_do_mach/so_do_noi_pin_pm25*.png va HUONG_DAN_NOI_PIN_PM25.md
//
//   GPIO1  <- cau chia 100k / 100k tu "sau cong tac"   -> Vpin = ADC x 2
//   GPIO7  <- Vo GP2Y qua cau chia 10k / (10k + 10k)   -> Vo   = ADC x 1,5
//   GPIO17 -> 1k -> chan B S8050, C -> chan 3 (LED) GP2Y -> HIGH = LED sang
//
// Ket qua in ra Serial (115200) va hien len OLED, nen chay bang pin
// (rut USB) van doc duoc tren man hinh.
//
// Cach thu cam bien bui: nhet 1 mau giay trang vao lo tron giua cam bien.
// "Vo bat" phai nhay len cao (thuong > 2 V). Rut giay ra thi tut ve nhu cu.
// =====================================================================

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

#define PIN_VBAT 1
#define PIN_VO   7
#define PIN_LED  17
#define SDA_PIN  8
#define SCL_PIN  9

const float VBAT_RATIO = 2.0f;   // 100k / 100k
const float VO_RATIO   = 1.5f;   // 10k tren, 20k duoi

// Datasheet GP2Y1014AU0F (nguon 5 V): 0,5 V moi 0,1 mg/m3 -> 0,005 V moi ug/m3.
// Nguon thap hon 5 V thi he so nay khong con dung, so bui chi la uoc tinh.
const float DUST_V_PER_UG = 0.005f;

const int   PULSES = 40;          // 40 xung x 10 ms = 0,4 s moi lan do
const float LED_OK_DELTA = 0.05f; // Vo bat - Vo tat duoi muc nay -> LED khong chop

Adafruit_SSD1306 display(128, 64, &Wire, -1);
bool oledOk = false;

float baselineV = 99.0f;          // Vo bat nho nhat tu luc khoi dong (coi la khong khi sach)

// Khai bao truoc ham dau tien: trinh dich .ino chen prototype len tren ham dau tien.
struct DustSample {
  float onV;    // Vo luc LED sang 0,28 ms
  float offV;   // Vo luc LED tat
  float maxOnV; // Vo bat lon nhat trong 40 xung (bat duoc hat bui lon)
};

// ---------------------------------------------------------------------
void logLine(const String& s) {
  Serial.println(s);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial0.println(s);             // cong COM (chip USB-UART) neu cam cong do
#endif
}

float readVbat() {
  uint32_t sum = 0;
  for (int i = 0; i < 32; i++) {
    sum += analogReadMilliVolts(PIN_VBAT);
    delayMicroseconds(200);
  }
  return sum / 32.0f / 1000.0f * VBAT_RATIO;
}

DustSample readDust() {
  uint32_t sumOn = 0, sumOff = 0, maxOn = 0;
  for (int i = 0; i < PULSES; i++) {
    sumOff += analogReadMilliVolts(PIN_VO);

    uint32_t t0 = micros();
    digitalWrite(PIN_LED, HIGH);
    while (micros() - t0 < 280) {}
    uint32_t mv = analogReadMilliVolts(PIN_VO);
    while (micros() - t0 < 320) {}
    digitalWrite(PIN_LED, LOW);

    sumOn += mv;
    if (mv > maxOn) maxOn = mv;
    while (micros() - t0 < 10000) {}
  }
  DustSample d;
  d.onV    = sumOn  / (float)PULSES / 1000.0f * VO_RATIO;
  d.offV   = sumOff / (float)PULSES / 1000.0f * VO_RATIO;
  d.maxOnV = maxOn / 1000.0f * VO_RATIO;
  return d;
}

int batteryPercent(float v) {
  // Duong xa Li-ion 18650 gan dung (khong tai nang)
  const float pts[][2] = {{4.20f, 100}, {4.10f, 90}, {4.00f, 80}, {3.90f, 68}, {3.80f, 55},
                          {3.70f, 40},  {3.60f, 22}, {3.50f, 10}, {3.40f, 4},  {3.30f, 0}};
  if (v >= pts[0][0]) return 100;
  for (int i = 1; i < 10; i++) {
    if (v >= pts[i][0]) {
      float t = (v - pts[i][0]) / (pts[i - 1][0] - pts[i][0]);
      return (int)(pts[i][1] + t * (pts[i - 1][1] - pts[i][1]) + 0.5f);
    }
  }
  return 0;
}

// Trang thai nguon tren "thanh + duoi" (diem sau cong tac)
const char* vbatState(float v, const char** shortText) {
  if (v < 0.5f)  { *shortText = "KHONG CO AP";  return "khong co ap: cong tac TAT, hoac day j44 / cau chia chua noi"; }
  if (v < 2.8f)  { *shortText = "AP THAP LA";   return "ap thap bat thuong: pin can, hoac cau chia sai (do lai 2 dien tro 100k)"; }
  if (v <= 4.35f){ *shortText = "PIN OK";       return "dang chay bang pin"; }
  *shortText = "AP 5V TU USB";
  return "~5 V: chan 5V cua ESP32 dang DUA USB ra ngoai -> KHONG duoc bat cong tac khi cam USB";
}

// ---------------------------------------------------------------------
void setup() {
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(0);       // rut USB, chay pin: khong bi treo vi cho may tinh
  Serial0.begin(115200);
#endif
  delay(1500);

  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);     // LED GP2Y tat
  analogReadResolution(12);

  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(400000);
  oledOk = display.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  if (oledOk) {
    display.clearDisplay();
    display.setTextColor(SSD1306_WHITE);
    display.setTextSize(1);
    display.setCursor(0, 0);
    display.println("TEST PIN + BUI");
    display.println("dang do...");
    display.display();
  }

  logLine("");
  logLine("===== 05_pin_pm25: test ap pin (GPIO1) + GP2Y1014 (GPIO7, GPIO17) =====");
  logLine(String("OLED: ") + (oledOk ? "OK" : "KHONG thay (0x3C)"));
  logLine("Thu bui: nhet mau giay trang vao lo cam bien -> 'Vo bat' phai tang manh.");
}

void loop() {
  float vbat = readVbat();
  DustSample d = readDust();

  if (d.onV < baselineV) baselineV = d.onV;
  float delta = d.onV - d.offV;
  bool ledBlinks = delta > LED_OK_DELTA;
  bool saturated = d.onV > 3.5f;   // Vo ~3,5-3,7 V la tran cua cam bien
  float dust = (d.onV - baselineV) / DUST_V_PER_UG;
  if (dust < 0) dust = 0;

  const char* vShort;
  const char* vLong = vbatState(vbat, &vShort);
  bool onBattery = (vbat >= 2.8f && vbat <= 4.35f);

  char buf[220];
  snprintf(buf, sizeof(buf),
           "Pin %.2f V%s | Vo bat %.3f V (max %.3f) | Vo tat %.3f V | chenh %.3f V | LED %s | bui ~%.0f ug/m3",
           vbat, onBattery ? (String(" ") + batteryPercent(vbat) + "%").c_str() : "",
           d.onV, d.maxOnV, d.offV, delta,
           ledBlinks ? "CO chop" : "KHONG chop", dust);
  logLine(buf);
  logLine(String("   -> nguon: ") + vLong +
          (ledBlinks ? "" : " | LED khong chop: thieu S8050, sai chan E-B-C, hoac GP2Y chua co nguon") +
          (saturated ? " | Vo bao hoa (co vat chan / giay trong lo)" : ""));

  if (oledOk) {
    display.clearDisplay();
    display.setTextSize(1);
    display.setCursor(0, 0);
    display.println("TEST PIN + BUI");
    display.drawFastHLine(0, 9, 128, SSD1306_WHITE);

    display.setCursor(0, 13);
    if (onBattery) display.printf("Pin %.2fV  %d%%\n", vbat, batteryPercent(vbat));
    else           display.printf("Nguon %.2fV\n", vbat);
    display.setCursor(0, 23);
    display.println(vShort);

    display.setCursor(0, 35);
    display.printf("Vo %.2fV tat %.2fV\n", d.onV, d.offV);
    display.setCursor(0, 45);
    display.println(ledBlinks ? "LED: CO CHOP" : "LED: KHONG CHOP");
    display.setCursor(0, 55);
    if (saturated) display.println("Vo BAO HOA (giay?)");
    else           display.printf("Bui ~%.0f ug/m3\n", dust);
    display.display();
  }

  delay(600);
}
