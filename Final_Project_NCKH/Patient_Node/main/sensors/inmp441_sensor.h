#ifndef INMP441_SENSOR_H
#define INMP441_SENSOR_H

#include <Arduino.h>

// =========================
// AUDIO CONFIG
// =========================

#define INMP441_SAMPLE_RATE 16000

// Ring buffer audio (int16 PCM), dung lam nguon "pre-roll" cho auto-capture
// VA cho waveform OLED. 5 giay: phai chua duoc ca quang loop bi chan luc
// DSP+AI chay (~3.7s) o task drain khac core -> khong mat audio.
// Vung nho cap phat o PSRAM (160KB khong vua SRAM).
#define INMP441_RING_BUFFER_SIZE 80000

bool inmp441_init();
void inmp441_update();

// Bat/tat viec do am thanh - chi bat khi co finger, de tranh
// thu am thanh moi truong luc khong do (du lieu training sach hon)
void inmp441_setActive(bool active);

// Monitoring (gia tri tinh tren window gan nhat)
float inmp441_getRMS();
int32_t inmp441_getPeak();

// Raw audio status
uint32_t inmp441_getSampleRate();
uint32_t inmp441_getTotalSamples();
float inmp441_getDurationSeconds();

// So sample/thuc te doc duoc trong 1 giay gan nhat (kiem tra rate ~ 16000)
uint32_t inmp441_getMeasuredRate();

// Timestamp (ms) cua lan doc sample gan nhat
unsigned long inmp441_getTimestampMs();

// Copy RAW PCM (int16) ra buffer ngoai - cho data logger / AI sau nay
// Tra ve so sample da copy (theo thu tu cu -> moi)
int inmp441_readRaw(int16_t *dest, int maxSamples);

// =========================
// GHI THU CONG (lenh "record" - do dai co dinh 3 giay)
// =========================

#define INMP441_RECORD_TARGET_SAMPLES 48000 // 3 giay @ 16kHz

bool inmp441_startRecording();                          // bat dau gom mau, tu bat mic neu dang tat
bool inmp441_isRecording();                             // dang gom, chua du 48000 mau
bool inmp441_isRecordingReady();                        // da du 48000 mau, san sang lay ra gui
const int16_t *inmp441_getRecordingBuffer(int *outLen); // lay con tro + so luong mau
void inmp441_clearRecording();                          // reset sau khi da gui xong

// =========================
// TU DONG PHAT HIEN + CAT DOAN (vd: tieng ho) - KHONG can bam "record"
// =========================
//
// Bat che do nay bang inmp441_setAutoCaptureEnabled(true). Khi bien do
// am thanh vuot nguong "on", he thong tu dong bat dau ghi (kem ~0.25s
// truoc do lay tu ring buffer), ghi lien tuc cho toi khi bien do tut
// xuong duoi nguong "off" va giu im lang ~0.4s, hoac cham gioi han toi
// da 3 giay. Do dai doan ghi duoc la BIEN THIEN, khong co dinh.

#define INMP441_AUTO_MAX_SAMPLES 48000    // gioi han toi da 1 doan: 3 giay
#define INMP441_AUTO_PREROLL_SAMPLES 4000 // ~0.25 giay lay truoc luc kich hoat
#define INMP441_AUTO_DEFAULT_ON_THRESHOLD 4000.0f
#define INMP441_AUTO_DEFAULT_OFF_THRESHOLD 1500.0f
#define INMP441_AUTO_SILENCE_HOLD_MS 400 // im lang lien tuc bao nhieu ms thi coi la het

void inmp441_setAutoCaptureEnabled(bool enabled);
bool inmp441_isAutoCaptureEnabled();

// Chinh do nhay neu bat mau qua nhieu tieng on (tang nguong len) hoac
// bat khong duoc tieng ho nho (giam nguong xuong). Goi 1 lan sau khi
// bat auto-capture, hoac de mac dinh.
void inmp441_setAutoCaptureThresholds(float onThreshold, float offThreshold);

bool inmp441_isAutoCapturing();                           // dang trong 1 doan (chua ket thuc)
bool inmp441_isAutoCaptureReady();                        // da cat xong 1 doan, san sang lay
const int16_t *inmp441_getAutoCaptureBuffer(int *outLen); // lay con tro + do dai THUC TE
void inmp441_clearAutoCapture();                          // reset sau khi da gui xong

// =========================
// STREAM MODE - thu DAI (vd 5 phut), khong gioi han 3 giay
// =========================
//
// Dung lai captureBuffer (3 giay) lam RING BUFFER. wav_recorder.cpp lien
// tuc rut mau ra va day qua WiFi cho PC, nen do dai thu duoc chi phu thuoc
// thoi gian, khong phu thuoc RAM cua ESP32.
// Neu WiFi nghen > 3 giay thi ring bi tran -> dem vao inmp441_streamDropped().

bool inmp441_streamStart();  // false neu dang ghi/auto-capture khac
void inmp441_streamStop();
bool inmp441_isStreaming();
int inmp441_streamRead(int16_t *dest, int maxSamples); // tra ve so mau da rut
uint32_t inmp441_streamDropped();                      // so mau bi mat do tran ring

// =========================
// KHOI 1600 MAU CHO AI (CHECK/MONITOR) - doc tuan tu, khong trung lap
// =========================
// Moi lan goi tra ve 1600 mau MOI NHAT chua doc (0 neu chua du).
// Goi inmp441_blockReset() khi bat dau session de bo du lieu cu.
void inmp441_blockReset();
int inmp441_readBlock(int16_t *dest1600);
uint32_t inmp441_blockOverruns();  // so lan tran ring (audio noi khong lien tuc)

#endif
