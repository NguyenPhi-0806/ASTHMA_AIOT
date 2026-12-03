#include "oled_display.h"

#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <Wire.h>

// =========================
// OLED
// =========================

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64

#define OLED_SDA 8
#define OLED_SCL 9

#define OLED_ADDR 0x3C

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

// =========================
// INIT
// =========================

bool oled_init() {

  Serial.println();
  Serial.println("[OLED] Initializing...");

  Wire.begin(OLED_SDA, OLED_SCL);

  // 400kHz de lan ve OLED (~1KB) khong chiem bus I2C qua lau
  // (100kHz mac dinh lam nghet bus, lam mat sample cua INMP441)
  Wire.setClock(400000);

  if (!display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR)) {

    Serial.println("[OLED] ERROR!");

    return false;
  }

  display.clearDisplay();

  display.setTextColor(SSD1306_WHITE);

  display.display();

  Serial.println("[OLED] OK");

  return true;
}

// =========================
// MESSAGE
// =========================

// Co chu 2 = 12 px/ky tu -> toi da 10 ky tu/dong tren man 128 px. Truoc day tieu de
// dai hon (vd "KET NOI APP", "DANG PHAN TICH") bi ngat giua chu ("KET NOI AP" / "P")
// va de len dong thong bao. Nay tach o dau cach thanh 2 dong chu lon, thong bao xuong duoi.
#define OLED_TITLE_MAX 10

void oled_showMessage(const char *title, const char *message) {

  if (!title) title = "";
  if (!message) message = "";

  display.clearDisplay();

  display.setTextColor(SSD1306_WHITE);

  display.setTextSize(2);

  size_t len = strlen(title);
  int msg_y = 30;

  if (len <= OLED_TITLE_MAX) {
    display.setCursor(0, 0);
    display.print(title);
  } else {
    int split = -1;
    for (int i = OLED_TITLE_MAX; i > 0; --i) {
      if (title[i] == ' ') { split = i; break; }
    }
    if (split > 0 && len - (size_t)split - 1 <= OLED_TITLE_MAX) {
      char line1[OLED_TITLE_MAX + 1];
      memcpy(line1, title, (size_t)split);
      line1[split] = '\0';
      display.setCursor(0, 0);
      display.print(line1);
      display.setCursor(0, 17);
      display.print(title + split + 1);
      msg_y = 38;
    } else {
      // Khong tach dep duoc -> tieu de chu nho, van khong de len thong bao.
      display.setTextSize(1);
      display.setCursor(0, 4);
      display.print(title);
      msg_y = 20;
    }
  }

  display.setTextSize(1);

  display.setCursor(0, msg_y);

  display.println(message);

  display.display();
}

// =========================
// ERROR
// =========================

void oled_showError(const char *message) {

  display.clearDisplay();

  display.setTextColor(SSD1306_WHITE);

  display.setTextSize(1);

  display.setCursor(0, 0);

  display.println("SYSTEM ERROR");

  display.println();

  display.println(message);

  display.display();
}

// =========================
// READY
// =========================

static bool s_maxOk = true;
static bool s_bmeOk = false;

void oled_setSensorStatus(bool maxOk, bool bmeOk) {
  s_maxOk = maxOk;
  s_bmeOk = bmeOk;
}

static int s_batSt = 0;
static float s_batV = 0.0f;
static int s_batPct = -1;
static bool s_listening = false;

void oled_setBattery(int st, float volts, int pct) {
  s_batSt = st;
  s_batV = volts;
  s_batPct = pct;
}

void oled_setListening(bool on) { s_listening = on; }

// Goc tren phai, x 98..127: [bieu tuong 9 px] 78%  |  USB  |  chua do: --
static void drawBatteryTop() {
  if (s_batSt == 2 && s_batPct >= 0) {
    const int pct = s_batPct > 100 ? 100 : s_batPct;
    display.drawRect(94, 1, 8, 6, SSD1306_WHITE);
    display.drawFastVLine(102, 3, 2, SSD1306_WHITE);
    const int w = (pct * 6 + 50) / 100;
    if (w > 0) display.fillRect(95, 2, w, 4, SSD1306_WHITE);
    display.setCursor(104, 0);
    display.print(pct);
    display.print("%");
  } else {
    display.setCursor(104, 0);
    display.print(s_batSt == 1 ? "USB" : (s_batSt == 3 ? "PIN?" : "--"));
  }
}

void oled_showReady() {

  display.clearDisplay();

  display.setTextColor(SSD1306_WHITE);

  display.setTextSize(2);

  display.setCursor(0, 0);

  display.println("READY");

  display.setTextSize(1);

  display.setCursor(0, 28);

  display.println(s_maxOk ? "MAX30102: OK" : "MAX30102: --");

  display.setCursor(0, 40);

  display.println("INMP441 : 16kHz OK");

  display.setCursor(0, 52);

  display.println(s_bmeOk ? "BME280  : OK" : "BME280  : --");

  display.display();
}

void oled_setPower(bool on) {
  display.ssd1306_command(on ? SSD1306_DISPLAYON : SSD1306_DISPLAYOFF);
}

// =========================
// WAVEFORM
// =========================

static void drawWaveform(const int16_t *wave, int waveLen) {

  const int midY = 31; // duong giua vung song
  const int halfH = 8; // bien do toi da 2 ben

  if (wave == NULL || waveLen <= 0) {
    return;
  }

  // Auto-scale: tim bien do lon nhat trong buffer,
  // de muc san (300) de tieng nho van nhin thay song
  int32_t maxAmp = 300;

  for (int i = 0; i < waveLen; i++) {

    int32_t a = (wave[i] < 0) ? -wave[i] : wave[i];

    if (a > maxAmp) {
      maxAmp = a;
    }
  }

  // Duong co so
  display.drawFastHLine(0, midY, SCREEN_WIDTH, SSD1306_WHITE);

  // Moi cot = peak cua 1 stride (waveLen 8192 ~ 0.5s -> stride 64):
  // dot noi nao cung kin ngang man hinh. Floor 300 nhu ban goc: im that xep.
  int stride = waveLen / SCREEN_WIDTH;
  if (stride < 1) stride = 1;
  for (int x = 0; x < SCREEN_WIDTH; x++) {
    int32_t peak = 0;
    for (int k = 0; k < stride; k++) {
      int idx = x * stride + k;
      if (idx >= waveLen) break;
      int32_t a = wave[idx] < 0 ? -(int32_t)wave[idx] : (int32_t)wave[idx];
      if (a > peak) peak = a;
    }
    int32_t v = (peak * halfH) / maxAmp;

    if (v > halfH) {
      v = halfH;
    }

    if (v < -halfH) {
      v = -halfH;
    }

    int y = midY - v;

    if (v == 0) {
      display.drawPixel(x, midY, SSD1306_WHITE);
    } else {
      // Doi xung tren-duoi: song kin man hinh.
      display.drawFastVLine(x, y, 2 * v + 1, SSD1306_WHITE);
    }
  }
}

// =========================
// UPDATE
// =========================

void oled_update(float bpm, int averageBpm, long irValue, bool fingerDetected,
                 float rms, int32_t peak, uint32_t audioRate,
                 const int16_t *wave, int waveLen,
                 bool wifiConnected,
                 bool blynkConnected, unsigned long blynkRemainingSec,
                 bool blynkWindowValid,
                 float spo2Pct,
                 bool envOk, float tempC, float humRh, float pressHpa,
                 int pm25, int batPct) {
  (void)bpm;
  (void)irValue;

  display.clearDisplay();

  display.setTextColor(SSD1306_WHITE);

  display.setTextSize(1);

  // =========================
  // TITLE
  // =========================

  display.setCursor(0, 0);

  // Dong mic (y 51) nhuong cho moi truong -> loi mic hien len tieu de.
  if (s_listening && audioRate == 0) display.print("MIC LOI");
  else if (s_listening) display.print("DANG NGHE");
  else display.print(envOk && audioRate == 0 ? "ASTHMA" : "ASTHMA AIoT");

  display.setCursor(68, 0);

  display.print(wifiConnected ? "W:OK" : "W:--");

  drawBatteryTop();

  display.drawLine(0, 9, 127, 9, SSD1306_WHITE);

  // =========================
  // MAX30102 (HR + SpO2)
  // =========================

  display.setCursor(0, 12);

  display.print("HR:");

  if (fingerDetected && averageBpm > 0) {
    display.print(averageBpm);
  } else {
    display.print("--");
  }

  display.print(" SpO2:");

  if (fingerDetected && spo2Pct >= 70.0f && spo2Pct <= 100.0f) {
    display.print((int)(spo2Pct + 0.5f));
    display.println("%");
  } else {
    display.println("--");
  }

  // =========================
  // WAVEFORM (y 22..40)
  // =========================

  drawWaveform(wave, waveLen);

  // =========================
  // INMP441
  // =========================

  display.setCursor(0, 41);

  if (pm25 >= 0 || batPct >= 0) {

    // Bui + pin (21 ky tu toi da): "PM2.5:125 PIN:100%"
    char infoLine[24];
    char pmStr[6], batStr[6];
    if (pm25 >= 0) snprintf(pmStr, sizeof(pmStr), "%d", pm25 > 999 ? 999 : pm25);
    else snprintf(pmStr, sizeof(pmStr), "--");
    if (batPct >= 0) snprintf(batStr, sizeof(batStr), "%d%%", batPct);
    else snprintf(batStr, sizeof(batStr), "--");
    snprintf(infoLine, sizeof(infoLine), "PM2.5:%s PIN:%s", pmStr, batStr);
    display.print(infoLine);

  } else {

  display.print("RMS:");

  display.print(rms, 0);

  display.print(" PK:");

  display.print(peak);

  }

  display.setCursor(0, 49);

  if (envOk) {

    // BME280: "T:27.3C H:65% P:1008" (20 ky tu = 120 px)
    char envLine[24];
    snprintf(envLine, sizeof(envLine), "T:%.1fC H:%d%% P:%d", (double)tempC,
             (int)lroundf(humRh), (int)lroundf(pressHpa));
    display.print(envLine);

  } else {

  display.print("MIC: ");

  if (audioRate == 0) {

    display.print("NO DATA");

  } else {

    display.print(audioRate);

    display.print(" S/s");

    if (audioRate > 14000 && audioRate < 18000) {
      display.print(" OK");
    }
  }

  }  // envOk

  // =========================
  // STATUS (trai: finger, phai: Blynk)
  // =========================

  display.setCursor(0, 57);

  if (fingerDetected) {

    display.print("FINGER");

  } else {

    display.print("NO FINGER");
  }

  // Khong dung Blynk: cho nay hien ap pin (V) de doi chieu voi dong ho do.
  display.setCursor(68, 57);

  if (!blynkConnected) {

    if (s_batSt == 2 || s_batSt == 3) {
      display.print("PIN ");
      display.print(s_batV, 2);
      display.print("V");
    } else {
      display.print(s_batSt == 1 ? "NGUON USB" : "PIN --");
    }

  } else if (!blynkWindowValid) {

    // Da mat finger it nhat 1 lan trong cua so nay -> phut nay se gui 0
    display.print("B:X");

  } else {

    // Van dang hop le - dem nguoc con bao nhieu giay nua thi push
    display.print("B:");

    display.print(blynkRemainingSec);

    display.print("s");
  }

  display.display();
}