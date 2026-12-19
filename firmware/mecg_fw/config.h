// machine_ecg firmware: board and stream configuration (see docs/firmware/FIRMWARE_REQUIREMENTS.md)
#pragma once
#include <stdint.h>

// 0 = USB serial is silent, BLE only (default). 1 = bench debug: text/binary streams, STAT lines and S/X/T/B/P commands on UART.
// USB_STREAM=1 = recording build: binary frames of IMU, mic and temperature on USB serial from boot (no text, no
// commands needed), read by tools/record_usb.py. It implies UART_DEBUG. Build with -DUSB_STREAM=1; BLE stays idle.
#ifndef USB_STREAM
#define USB_STREAM 0
#endif
#ifndef UART_DEBUG
#define UART_DEBUG USB_STREAM
#endif

// ---- Pins: rev 11 PCB (Glyph pad label Dn = GPIOn, from out/mech-ecg-hardware.net) ----
// Override with -D on the build line if the IMU is wired differently (e.g. on a breadboard).
#ifndef PIN_I2C_SDA
#define PIN_I2C_SDA 14   // Glyph pad 6, net I2C_SDA
#endif
#ifndef PIN_I2C_SCL
#define PIN_I2C_SCL 13   // Glyph pad 5, net I2C_SCL
#endif
#ifndef PIN_I2S_SCK
#define PIN_I2S_SCK 16   // Glyph pad 8, net I2S_SCK (J1 pin 2)
#endif
#ifndef PIN_I2S_WS
#define PIN_I2S_WS 18    // Glyph pad 10, net I2S_WS (J1 pin 4)
#endif
#ifndef PIN_I2S_SD
#define PIN_I2S_SD 17    // Glyph pad 9, net I2S_SD (J1 pin 3)
#endif
#ifndef PIN_OW_DQ
#define PIN_OW_DQ 9      // Glyph pad 21 (D9), net OW_DQ, DS18B20 data + 4.7 k pull-up (R1)
#endif
#ifndef PIN_MPU_INT
#define PIN_MPU_INT 15   // Glyph pad 7, net MPU_INT
#endif

// ---- IMU (MPU-6050) ----
#define MPU_ADDR          0x68      // AD0 tied to GND
#define I2C_HZ            400000    // MPU-6050 maximum
#define IMU_RATE_HZ       1000      // 1 kHz / (1 + SMPLRT_DIV) with the DLPF on
#define IMU_SMPLRT_DIV    0
#define IMU_DLPF_CFG      1         // accel BW 184 Hz, gyro 188 Hz, 1 kHz output rate
#define IMU_ACCEL_FS_SEL  1         // 0 = +-2 g, 1 = +-4 g (8192 LSB/g), 2 = +-8 g, 3 = +-16 g
#define IMU_GYRO_FS_SEL   1         // 0 = +-250, 1 = +-500 dps (65.5 LSB/dps), 2 = +-1000, 3 = +-2000
#define IMU_SAMPLE_BYTES  12        // accel xyz + gyro xyz, int16 each
#define IMU_PKT_SAMPLES   18        // 18 x 12 B = 216 B, matches the BLE packet plan
#define IMU_SETTLE_MS     100       // doc 3.1: ignore the first 100 ms after power-up

// ---- Microphone (ICS-43434, LR -> GND = left slot) ----
#define MIC_RATE_HZ       16000
#define MIC_PKT_SAMPLES   112       // 112 x int16 = 224 B (doc 6.3)
#define MIC_SETTLE_MS     250       // doc 3.2: discard mic start-up

// ---- Packet types (doc 6.3) ----
#define PKT_IMU     1
#define PKT_MIC     2
#define PKT_TEMP    4      // n = 2: DS18B20 (int16, 1/16 C, 0x8000 = invalid) | MPU-6050 die temp (int16 raw)
#define PKT_STATUS  6
// flags
#define FLAG_GAP    0x01   // samples were lost before this packet
#define FLAG_FIRST  0x02   // first packet after START
#define FLAG_FAULT  0x04   // sensor fault
