#ifndef GW_CONFIG_H
#define GW_CONFIG_H
// Cau hinh chan Gateway (theo spec §5). Board ESP32 thuong.
#define GW_PM_RX 25      // ESP RX <- PMS5003 TX (chan DHT22 cu, da giai phong)
#define GW_I2C_SDA 21
#define GW_I2C_SCL 22
#define GW_BME_ADDR 0x76
#define GW_GPS_RX 33    // ESP RX <- GPS TX
#define GW_GPS_TX 32    // ESP TX -> GPS RX
#define GW_LTE_RX 26    // ESP RX <- A7680C TX
#define GW_LTE_TX 16    // ESP TX -> A7680C RX
#define GW_TFT_SCLK 18
#define GW_TFT_MOSI 23
#define GW_TFT_CS 15
#define GW_TFT_DC 27
#define GW_TFT_RST 4

#define GW_ENV_INTERVAL_MS 10000u
#define GW_ENV_PUB_MS 120000u  // ban tin moi truong len asthma/env (nhip song PWA)
#define GW_TFT_INTERVAL_MS 500u
#define GW_STATUS_INTERVAL_MS 60000u

// Resilience & data freshness (khong ton them phan cung)
#define GW_WDT_TIMEOUT_SEC 30u       // hardware Task Watchdog 30s
#define GW_REPROBE_INTERVAL_MS 5000u // thu ket noi lai cam bien I2C loi moi 5s
#define GW_SGP_WARMUP_MS 15000u      // SGP30 warm-up 15s truoc khi coi TVOC/eCO2 hop le
#define GW_ENV_MAX_AGE_MS 30000u     // qua 30s khong doc duoc moi -> xoa bit hop le env
#define GW_GPS_MAX_AGE_MS 15000u     // qua 15s khong co fix moi -> xoa bit hop le GPS
#endif