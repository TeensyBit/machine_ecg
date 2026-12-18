// DS18B20 temperature probe on 1-Wire (rev 11: IO9 = net OW_DQ, 4.7 k pull-up R1 to 3V3).
// A background task runs one conversion per second (12-bit, 750 ms) so loop() never waits on it.
#pragma once
#include <stdint.h>
#include "config.h"

#define TEMP_INVALID ((int16_t)0x8000)

struct TempReading {
  uint32_t t_us;      // device time (low 32 bits of esp_timer) when the conversion was started
  int16_t  raw;       // DS18B20 in 1/16 C (0.0625 C per count), TEMP_INVALID if no valid reading
  uint8_t  flags;     // FLAG_FAULT when the probe is missing or the CRC failed
};

bool tempBegin();                  // starts the 1-Wire task
bool tempGet(TempReading &out);    // true once per new reading (non-blocking)
uint32_t tempErrors();             // conversions that failed (no presence pulse or bad CRC)
