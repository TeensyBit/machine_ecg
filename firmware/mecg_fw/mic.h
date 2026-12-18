// ICS-43434 microphone: I2S receive at 16 kHz, 32-bit slot, left channel, top 16 bits sent as int16.
#pragma once
#include <stdint.h>
#include "config.h"

struct MicPkt { uint32_t t0_us; uint8_t flags; int16_t s[MIC_PKT_SAMPLES]; };

bool micBegin();                               // starts the I2S task (core 0)
bool micGet(MicPkt &out);                      // non-blocking; false if nothing queued
uint32_t micDrops();                           // packets lost because the consumer was too slow
uint32_t micPackets();
