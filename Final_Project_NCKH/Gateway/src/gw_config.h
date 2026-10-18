#ifndef GW_CONFIG_H
#define GW_CONFIG_H
// Cau hinh chan Gateway (theo spec §5). Board ESP32 thuong.
#define GW_DHT_PIN 25
#define GW_I2C_SDA 21
#define GW_I2C_SCL 22
#define GW_BMP_ADDR 0x76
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
#define GW_TFT_INTERVAL_MS 500u
#define GW_STATUS_INTERVAL_MS 60000u
#endif