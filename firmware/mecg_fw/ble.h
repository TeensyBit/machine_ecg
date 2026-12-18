// BLE streaming of accelerometer x/y/z (GATT notify). Dashboard: tools/dashboard.html (Chrome/Edge, Web Bluetooth).
#pragma once
#include <stdint.h>
#include "imu.h"

#define BLE_DEVICE_NAME   "MECG-IMU"
#define BLE_SERVICE_UUID  "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
#define BLE_IMU_CHAR_UUID "6e400002-b5a3-f393-e0a9-e50e24dcca9e"

// IMU notification payload (little-endian):
//   type u8 (=1) | flags u8 | seq u16 | t0_us u32 | n u16 | n x { ax i16, ay i16, az i16 }   (raw counts)
// 10 B header + 18 x 6 B = 118 B, needs ATT MTU >= 121 (we request 247).
#define BLE_HDR_BYTES 10

void bleBegin();
bool bleConnected();
void bleSendImu(const ImuBlock &b, uint16_t seq);   // no-op when nobody is connected
uint32_t bleSent();
