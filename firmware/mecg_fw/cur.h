// ACS712 motor-current sensor on GPIO10 (ADC1_CH9): ADC1 continuous (DMA) at 20 kSPS, averaged 5:1 to 4 kSPS.
// Raw ADC counts (0..4095, 12 dB attenuation) go on the wire; the PC converts to amps. The reading FALLS as current rises.
#pragma once
#include <stdint.h>
#include "config.h"

struct CurPkt { uint32_t t0_us; uint8_t flags; uint16_t s[CUR_PKT_SAMPLES]; };

bool curBegin();                 // starts the ADC DMA task (core 0)
bool curGet(CurPkt &out);        // non-blocking; false if nothing queued
uint32_t curDrops();             // packets lost because the consumer was too slow
uint32_t curPackets();
