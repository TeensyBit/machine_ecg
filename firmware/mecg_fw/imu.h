// MPU-6050 driver: FIFO capture (rate set in config.h) with per-sample DATA_READY timestamps.
#pragma once
#include <Arduino.h>
#include "config.h"

struct ImuBlock {
  uint32_t t0_us;                              // device time (low 32 bits of esp_timer) of the first sample
  uint8_t  flags;                              // FLAG_* bits
  int16_t  s[IMU_PKT_SAMPLES][6];              // ax ay az gx gy gz, raw counts
};

struct ImuStats {
  uint32_t samples;      // samples delivered to the caller
  uint32_t overflows;    // FIFO overflow events (data lost)
  uint32_t sync_errors;  // ISR counter and FIFO disagreed, realigned
  float    rate_hz;      // measured from DATA_READY timestamps
  uint8_t  who_am_i;
};

bool imuBegin();                               // configure the chip, attach the INT pin. false = no sensor
void imuStart();                               // reset FIFO and start capturing
void imuStop();
// Wait up to timeout_ms for a full block. Returns true and fills `out` when one is ready.
bool imuReadBlock(ImuBlock &out, uint32_t timeout_ms);
ImuStats imuStats();
bool imuDieTemp(int16_t &raw);   // MPU-6050 TEMP_OUT raw; C = raw / 340 + 36.53. Call from the loop thread only (I2C).
