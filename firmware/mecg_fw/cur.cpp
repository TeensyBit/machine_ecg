#include <Arduino.h>
#include "esp_adc/adc_continuous.h"
#include "cur.h"

static adc_continuous_handle_t adc = nullptr;
static QueueHandle_t q = nullptr;
static volatile uint32_t drops = 0, produced = 0;

#define CUR_OVERSAMPLE 5
#define CUR_RAW_RATE   (CUR_RATE_HZ * CUR_OVERSAMPLE)       // 20 kSPS
#define CUR_FRAME_BYTES (SOC_ADC_DIGI_RESULT_BYTES * CUR_OVERSAMPLE * 28)   // 28 averaged samples per DMA frame (7 ms)

// Reads ADC1 DMA results, averages 5 raw samples into one, packs 112 per packet. Never touches BLE or Serial.
static void curTask(void *) {
  static uint8_t dma[CUR_FRAME_BYTES];
  CurPkt p;
  int n = 0;                       // samples in the packet being built
  uint32_t acc = 0; int accN = 0;  // running 5:1 average
  uint64_t samples = 0;            // averaged samples since start (time base)
  uint32_t startUs = 0;
  bool gap = true;                 // first packet
  bool started = false;
  for (;;) {
    uint32_t got = 0;
    esp_err_t e = adc_continuous_read(adc, dma, sizeof(dma), &got, 100);
    if (e == ESP_ERR_TIMEOUT) { gap = true; continue; }
    if (e != ESP_OK) { gap = true; n = 0; accN = 0; acc = 0; continue; }
    if (!started) {                // time zero = the first data we see; discard it so the clock matches the samples
      started = true; startUs = (uint32_t)esp_timer_get_time();
      continue;
    }
    for (uint32_t i = 0; i + SOC_ADC_DIGI_RESULT_BYTES <= got; i += SOC_ADC_DIGI_RESULT_BYTES) {
      adc_digi_output_data_t *o = (adc_digi_output_data_t *)&dma[i];
      acc += o->type2.data; accN++;
      if (accN < CUR_OVERSAMPLE) continue;
      if (n == 0) {
        p.t0_us = startUs + (uint32_t)(samples * 1000000ULL / CUR_RATE_HZ);
        p.flags = gap ? FLAG_GAP : 0;
      }
      p.s[n++] = (uint16_t)((acc + CUR_OVERSAMPLE / 2) / CUR_OVERSAMPLE);
      acc = 0; accN = 0; samples++;
      if (n == CUR_PKT_SAMPLES) {
        if (xQueueSend(q, &p, 0) == pdTRUE) { gap = false; produced++; }
        else { drops++; gap = true; }
        n = 0;
      }
    }
  }
}

bool curBegin() {
  q = xQueueCreate(32, sizeof(CurPkt));
  adc_continuous_handle_cfg_t hc = {};
  hc.max_store_buf_size = CUR_FRAME_BYTES * 4;
  hc.conv_frame_size = CUR_FRAME_BYTES;
  if (adc_continuous_new_handle(&hc, &adc) != ESP_OK) return false;

  adc_digi_pattern_config_t pat = {};
  pat.atten = ADC_ATTEN_DB_12;
  pat.channel = ADC_CHANNEL_9;     // GPIO10 on the ESP32-S3 (ADC1_CH9)
  pat.unit = ADC_UNIT_1;
  pat.bit_width = ADC_BITWIDTH_12;

  adc_continuous_config_t c = {};
  c.pattern_num = 1;
  c.adc_pattern = &pat;
  c.sample_freq_hz = CUR_RAW_RATE;
  c.conv_mode = ADC_CONV_SINGLE_UNIT_1;
  c.format = ADC_DIGI_OUTPUT_FORMAT_TYPE2;
  if (adc_continuous_config(adc, &c) != ESP_OK) return false;
  if (adc_continuous_start(adc) != ESP_OK) return false;
  xTaskCreatePinnedToCore(curTask, "cur", 4096, nullptr, 9, nullptr, 0);
  return true;
}

bool curGet(CurPkt &out) { return q && xQueueReceive(q, &out, 0) == pdTRUE; }
uint32_t curDrops() { return drops; }
uint32_t curPackets() { return produced; }
