#include <Arduino.h>
#include "driver/gpio.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "config.h"
#include "temp.h"

// Minimal single-device 1-Wire master, bit-banged on an open-drain pin. Each bit slot is timing critical (a few
// microseconds), so slots run with interrupts off on this core (about 70 us each); the long waits use the RTOS.
static const gpio_num_t OW = (gpio_num_t)PIN_OW_DQ;
static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;

static volatile TempReading latest;
static volatile bool fresh = false;
static volatile uint32_t errors = 0;

static inline void lo() { gpio_set_level(OW, 0); }
static inline void rel() { gpio_set_level(OW, 1); }       // open drain: released, the pull-up takes the line high
static inline int  rdl() { return gpio_get_level(OW); }

static bool owReset() {
  taskENTER_CRITICAL(&mux);
  lo(); esp_rom_delay_us(480);
  rel(); esp_rom_delay_us(70);
  int present = !rdl();                                    // the probe pulls the line low for 60..240 us
  taskEXIT_CRITICAL(&mux);
  esp_rom_delay_us(410);
  return present && rdl();                                 // and the line must be high again afterwards
}

static void owWriteBit(int b) {
  taskENTER_CRITICAL(&mux);
  lo();
  if (b) { esp_rom_delay_us(6); rel(); esp_rom_delay_us(64); }
  else   { esp_rom_delay_us(60); rel(); esp_rom_delay_us(10); }
  taskEXIT_CRITICAL(&mux);
}

static int owReadBit() {
  taskENTER_CRITICAL(&mux);
  lo(); esp_rom_delay_us(3);
  rel(); esp_rom_delay_us(10);
  int v = rdl();
  esp_rom_delay_us(53);
  taskEXIT_CRITICAL(&mux);
  return v;
}

static void owWrite(uint8_t v) { for (int i = 0; i < 8; i++) { owWriteBit(v & 1); v >>= 1; } }
static uint8_t owRead() { uint8_t v = 0; for (int i = 0; i < 8; i++) v |= (uint8_t)owReadBit() << i; return v; }

static uint8_t crc8(const uint8_t *d, size_t n) {          // Dallas/Maxim CRC-8, polynomial 0x31 reflected
  uint8_t c = 0;
  for (size_t i = 0; i < n; i++) {
    uint8_t b = d[i];
    for (int k = 0; k < 8; k++) { uint8_t m = (c ^ b) & 1; c >>= 1; if (m) c ^= 0x8C; b >>= 1; }
  }
  return c;
}

static void publish(uint32_t t, int16_t raw, uint8_t flags) {
  TempReading r; r.t_us = t; r.raw = raw; r.flags = flags;
  latest.t_us = r.t_us; latest.raw = r.raw; latest.flags = r.flags;
  fresh = true;
}

static void tempTask(void *) {
  // One-time: 12-bit resolution (config byte 0x7F) in the scratchpad RAM, no EEPROM write needed.
  if (owReset()) { owWrite(0xCC); owWrite(0x4E); owWrite(0x7F); owWrite(0x7F); owWrite(0x7F); }
  TickType_t wake = xTaskGetTickCount();
  for (;;) {
    uint32_t t = (uint32_t)esp_timer_get_time();
    bool ok = false; int16_t raw = TEMP_INVALID;
    if (owReset()) {
      owWrite(0xCC); owWrite(0x44);                        // skip ROM (single probe), convert T
      vTaskDelay(pdMS_TO_TICKS(800));                      // 12-bit conversion takes up to 750 ms
      if (owReset()) {
        owWrite(0xCC); owWrite(0xBE);                      // read scratchpad
        uint8_t sp[9];
        for (int i = 0; i < 9; i++) sp[i] = owRead();
        // CRC must match, and 85.0 C (0x0550) is the power-on value = a conversion that never happened
        if (crc8(sp, 8) == sp[8] && !(sp[0] == 0x50 && sp[1] == 0x05)) {
          raw = (int16_t)((sp[1] << 8) | sp[0]);
          ok = true;
        }
      }
    }
    if (!ok) errors = errors + 1;
    publish(t, raw, ok ? 0 : FLAG_FAULT);
    vTaskDelayUntil(&wake, pdMS_TO_TICKS(1000));           // one reading per second
  }
}

bool tempBegin() {
  gpio_reset_pin(OW);
  gpio_set_direction(OW, GPIO_MODE_INPUT_OUTPUT_OD);
  gpio_set_pull_mode(OW, GPIO_FLOATING);                   // the 4.7 k pull-up on the PCB does the work
  gpio_set_level(OW, 1);
  // Core 1 shares loop(); the BLE host and the I2S task live on core 0, so their timing is not disturbed.
  return xTaskCreatePinnedToCore(tempTask, "temp", 3072, nullptr, 2, nullptr, 1) == pdPASS;
}

bool tempGet(TempReading &out) {
  if (!fresh) return false;
  out.t_us = latest.t_us; out.raw = latest.raw; out.flags = latest.flags;
  fresh = false;
  return true;
}

uint32_t tempErrors() { return errors; }
