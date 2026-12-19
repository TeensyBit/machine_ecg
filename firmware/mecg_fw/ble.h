// BLE streaming of all 6 IMU axes (GATT notify). Dashboard: tools/dashboard.html (Chrome/Edge, Web Bluetooth).
#pragma once
#include <stdint.h>
#include "imu.h"
#include "mic.h"

#define BLE_DEVICE_NAME   "MECG-IMU"
#define BLE_SERVICE_UUID  "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
#define BLE_IMU_CHAR_UUID "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
#define BLE_MIC_CHAR_UUID "6e400003-b5a3-f393-e0a9-e50e24dcca9e"
#define BLE_TEMP_CHAR_UUID "6e400004-b5a3-f393-e0a9-e50e24dcca9e"

// IMU notification payload (little-endian):
//   type u8 (=1) | flags u8 | seq u16 | t0_us u32 | n u16 | n x { ax, ay, az, gx, gy, gz : i16 each }   (raw counts)
// 10 B header + 18 x 12 B = 226 B, needs ATT MTU >= 229 (we request 247).
// MIC notification: type u8 (=2) | flags u8 | seq u16 | t0_us u32 | n u16 | n x int16.  10 + 224 = 234 B, needs MTU >= 237.
// TEMP notification (1 Hz): type u8 (=4) | flags u8 | seq u16 | t0_us u32 | n u16 (=2) | ds18b20 i16 (1/16 C, 0x8000 invalid) | mpu_die i16 (raw)  = 14 B.
// CUR notification: type u8 (=3) | flags u8 | seq u16 | t0_us u32 | n u16 (=112) | n x uint16 raw ADC counts (4 kSPS).  10 + 224 = 234 B.
#define BLE_HDR_BYTES 10

void bleBegin();
bool bleConnected();
void bleSendImu(const ImuBlock &b, uint16_t seq);   // no-op when nobody is connected
void bleSendMic(const MicPkt &m, uint16_t seq);
void bleSendTemp(uint32_t t0_us, uint8_t flags, int16_t ds, int16_t die, uint16_t seq);
uint32_t bleSent();
uint32_t bleRetries();   // notifications that failed at first (host buffers full) and were retried
uint32_t bleDrops();     // notifications given up on after 12 retries
