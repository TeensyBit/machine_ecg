#include <Arduino.h>
#include <ESP_I2S.h>
#include "mic.h"

static I2SClass i2s;
static QueueHandle_t q = nullptr;
static volatile uint32_t drops = 0, produced = 0;

// Reads I2S continuously. Never touches BLE or Serial: it only fills the queue.
static void micTask(void *) {
  static int32_t raw[MIC_PKT_SAMPLES];
  // discard the microphone start-up
  uint32_t t = millis();
  while (millis() - t < MIC_SETTLE_MS) i2s.readBytes((char *)raw, sizeof(raw));
  uint32_t startUs = (uint32_t)esp_timer_get_time();
  uint64_t frames = 0;
  bool gap = true;   // first packet
  for (;;) {
    size_t got = i2s.readBytes((char *)raw, sizeof(raw));
    if (got != sizeof(raw)) { gap = true; continue; }
    MicPkt p;
    p.t0_us = startUs + (uint32_t)(frames * 1000000ULL / MIC_RATE_HZ);
    p.flags = gap ? FLAG_GAP : 0;
    for (int i = 0; i < MIC_PKT_SAMPLES; i++) p.s[i] = (int16_t)(raw[i] >> 16);   // top 16 of the 24-bit sample
    frames += MIC_PKT_SAMPLES;
    if (xQueueSend(q, &p, 0) == pdTRUE) { gap = false; produced++; }
    else { drops++; gap = true; }
  }
}

bool micBegin() {
  q = xQueueCreate(48, sizeof(MicPkt));
  i2s.setPins(PIN_I2S_SCK, PIN_I2S_WS, -1, PIN_I2S_SD, -1);
  i2s.setTimeout(500);
  if (!i2s.begin(I2S_MODE_STD, MIC_RATE_HZ, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO, I2S_STD_SLOT_LEFT)) return false;
  xTaskCreatePinnedToCore(micTask, "mic", 4096, nullptr, 10, nullptr, 0);
  return true;
}

bool micGet(MicPkt &out) { return q && xQueueReceive(q, &out, 0) == pdTRUE; }
uint32_t micDrops() { return drops; }
uint32_t micPackets() { return produced; }
