/*
 * wav_recorder.h
 * ASTHMA_AIOT - Dieu khien ghi am va gui qua WiFi de dong goi .wav
 *
 * Lenh ho tro qua wavRecorderHandleCommand():
 *   normal | cough | wheeze   -> doi nhan (thu muc dataset se luu vao)
 *   record                    -> ghi thu cong 1 doan co dinh 3 giay
 *   auto_on                   -> bat che do TU DONG phat hien + cat
 *                                 doan am thanh manh (vd tieng ho),
 *                                 khong can bam record, do dai co gian
 *   auto_off                  -> tat che do tu dong
 *   stream [giay]             -> thu DAI, stream lien tuc len PC thanh 1 file
 *                                 (mac dinh 300 giay = 5 phut, toi da 1200)
 *   stream_stop               -> dung stream som (PC luu file _partial)
 *   ping                      -> thu ket noi toi PC
 *   infer                     -> self-test DSP+TFLM tren mach (sine 440Hz),
 *                                 in latency/arena/probs (Phase 1)
 *   server <ip>               -> doi IP may tinh chay receiver, TU LUU vao
 *                                 bo nho (song sot reboot, khong can nap lai)
 *
 * KHONG tu cai I2S - dung lai du lieu tu inmp441_sensor.cpp de tranh
 * xung dot voi driver I2S da duoc inmp441_init() cai san.
 */

#ifndef WAV_RECORDER_H
#define WAV_RECORDER_H

#include <Arduino.h>

// Goi 1 lan trong setup()
void wavRecorderInit();

// Cau hinh IP/port cua may tinh chay pc_wav_receiver.py
void wavRecorderSetServer(const char *ip, uint16_t port);

// Goi trong loop() voi 1 dong lenh (xem danh sach lenh o tren)
void wavRecorderHandleCommand(const String &cmd);

// Goi trong loop() MOI VONG LAP - kiem tra xem co doan nao (thu cong,
// tu dong hoac stream) can xu ly/gui khong. Khong blocking lau.
void wavRecorderUpdate();

#endif // WAV_RECORDER_H