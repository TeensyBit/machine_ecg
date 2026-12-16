# machine_ecg Datasheet Review (Stream 1, 16 Dec 2026)

Local copies and pdftotext output: `docs/datasheets/` (.pdf and .txt). "Read" means I extracted and read the quoted values from that file. "Not verified" means I could not read a source for it. Module-level circuits (GY-521, SSD1306 module, G-MODs, G-Sense) have no datasheet in the shop; only the bare IC values are read.

## Plan-vs-datasheet conflicts (summary)

| # | Severity | Plan says | Datasheet says | Action for planner / S2 / S7 |
|---|---|---|---|---|
| C1 | HIGH (firmware) | 1 kHz ODR with `SMPLRT_DIV 0, DLPF_CFG 0` (sections 2.8, 10) | Sample Rate = Gyro Output Rate / (1 + SMPLRT_DIV); gyro output rate is 8 kHz when DLPF_CFG = 0 or 7, 1 kHz otherwise (Register Map Rev 4.0, reg 25). So `DIV 0 + CFG 0` gives 8 kHz: the FIFO (1024 B = 170 samples of 6 B) would fill in about 21 ms, and the accel (1 kHz native) would repeat samples. | Use `SMPLRT_DIV = 7` with `DLPF_CFG = 0` (260 Hz, 0 ms delay, 1 kHz sample rate), or `DLPF_CFG = 1` (184 Hz) with `DIV 0`. Tell S7. No hardware change. |
| C2 | MEDIUM (analog range) | ADC1 at 12 dB reads about 0-3.1 V (sections 1 D6, 2.8, 10, S4 acceptance 0.15-3.10 V) | ESP32-S3 datasheet Table 5-6: ATTEN3 (12 dB) effective range 0-2900 mV, total error +/-50 mV; the ADC table is measured with Wi-Fi disabled. | Usable CT range is about 0.15 V to 2.9 V. Positive headroom above 1.65 V is 1.25 V, which at 1.556 V per A rms (1.1 V/A x sqrt 2) gives full scale of about 0.80 A rms, not 0.93 A. A 0.2-0.4 A fan is unaffected. The S4 clipping check should use 2.9 V. |
| C3 | LOW (text) | ICS-43434 allowed fs is "6.25-51.6 kHz" (section 2.3) | Low-power mode 6.25-18.75 kHz, high-performance mode 23-51.6 kHz; 18.75-23 kHz is not allowed. | 16 kHz is valid (low-power mode, 230 uA, SNR 64 dBA). No change. Correct the text. |
| C4 | MEDIUM (safety/accuracy) | SCT-013-000 has internal clamp zeners (+/-7.5 V); 10 k series limits injection to < 0.5 mA | The vendor sheet read (sparkfun 1-page copy) states 100 A : 50 mA, 50 Hz-150 kHz, non-linearity +/-3 % within 10-120 % of rated input, and says nothing about an internal clamp. OpenEnergyMonitor's SCT-013-000 report says there is no burden and a clamp whose value varies by batch: about 7.5 V (newer, SMT diodes) or about 22 V (older wire zeners). | Not verified for the unit that will be bought. With a 22 V clamp and fault open burden, the ESP32 input current via 10 k would be about 1.9 mA, over the 0.5 mA claim. R3 is always fitted so this is a fault case only; test the real CT with a meter. Also the +/-3 % accuracy applies only above 10 A; at 0.25 A (0.25 % of rated) accuracy and phase error are unspecified, so `cur_rms_a` and `cur_thd` are relative trend values, not calibrated amps. Output is a 3.5 mm plug; J3 needs the plug cut off or a breakout (pigtail work). |
| C5 | INFO | Glyph size 51.3 x 23.4 mm | PCBCupid page: 50.8 x 22.8 x 1.6 mm; library footprint says 50.8 x 22.9 mm | Plan values add margin; no change. |
| C6 | INFO | ESP32 peak 340 mA, total peak about 520 mA | MINI-1 datasheet Table 6-4: 802.11b TX peak 355 mA; BLE TX @20 dBm 340 mA | Total peak about 535 mA, still below the 900 mA regulator peak (margin about 40 %). |
| C7 | INFO | SI2302 "Vgs(th) <= 1.2 V" | Vishay Si2302CDS (read): 0.40-0.85 V at 250 uA, RDS(on) 0.056 typ / 0.075 ohm max at 2.5 V, 3.1 A. The maker of the shop's "SI2302" is not stated. | Both the plan limit and the Vishay figure are far below 3.3 V drive. Not verified for the shop part itself. |
| C8 | INFO | RTC "needs CR1220 (outside)" | Module battery holder type not verified; shop sells CR2301 cell (Rs 99) and SMD holder (Rs 29) | Check the real G-MOD before buying a cell. |

No contradiction forces a hardware or netlist change. C1 is a firmware setting; C2 and C4 change the stated analog limits only.

## ESP32-S3 (Glyph ESP32-S3, ESP32-S3-MINI-1-N8)
Read: `esp32-s3-mini-1.pdf` (v1.7), `esp32-s3.pdf`. URL: https://www.espressif.com/sites/default/files/documentation/esp32-s3-mini-1_mini-1u_datasheet_en.pdf ; https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf ; board page https://learn.pcbcupid.com/documentation/modules/glyph/glyph-esp32s3/glyph-s3-overview
- Supply: VDD33 3.0 / 3.3 / 3.6 V. Logic: VIH 0.75 x VDD (2.475 V at 3.3 V), VIL 0.25 x VDD (0.825 V); IOH 40 mA, IOL 28 mA max drive; input leakage 50 nA. Not 5 V tolerant (3.3 V logic).
- Board (page read): 3.3 V regulator, 900 mA peak; USB-C power/programming; LiPo charger; only IO1, IO2, IO4-IO10 are ADC1 on the board page; IO21 on-board LED. Charger IC and charge current not stated (not verified).
- Current: modem-sleep 240 MHz dual core 66-108 mA; Wi-Fi TX peak 286-355 mA; RX about 95 mA.
- ADC: IO6 = ADC1_CH5, IO7 = ADC1_CH6 (Table of pin definitions, confirmed). 12 dB range 0-2900 mV effective (conflict C2). INL +/-8 LSB, DNL +/-4 LSB, max 100 kSPS (plan 8 kSPS total is fine). IO11-IO20 are ADC2; the plan uses IO13-IO18 as digital only. The statement "ADC2 is unusable with Wi-Fi" is not in these datasheets (not verified here, it is from ESP-IDF docs).
- Strapping pins: GPIO0 (weak pull-up), GPIO3 (floating), GPIO45 and GPIO46 (weak pull-down) confirmed (Table 4-1). None used in the pin map.
- IO35, IO36, IO37 are free on the N8 (no PSRAM): the datasheet footnote only reserves IO26 for the -N4R2 PSRAM module; IO35-37 are octal-flash/PSRAM pins on R8 variants, not on N8 (read: "-N8 ... PSRAM: -"). IO26 not used.
- Pins used (plan 2.1): IO2, 4-10, 13-18, 35-37, 43, 44. Check: IO19/20 are USB D-/D+; IO43/44 are UART0 default console.

## MPU-6050 (GY-521, GES013)
Read: Product Specification Rev 3.2 (`mpu6050_ps.pdf`, mirror), Register Map Rev 4.0 (`mpu6050_regmap.pdf`). Plan URL https://invensense.tdk.com/wp-content/uploads/2015/02/MPU-6000-Datasheet1.pdf returned 503/HTML, so Rev 3.4 was not read.
- Supply VDD 2.375-3.46 V; VLOGIC 1.71 V to VDD (module ties it to VDD: not verified). VIH 0.7 x VLOGIC, VIL 0.3 x VLOGIC (ESP32 VOH >= 0.8 x VDD passes).
- Interface I2C, 400 kHz fast mode; address 0x68 (AD0 = 0) / 0x69 (AD0 = 1). GY-521 pull-up values: not in the IC datasheet (not verified).
- Current: 3.8 mA accel + gyro; 500 uA accel only. Plan used 5 mA.
- DLPF table (Register Map, reg 26): CFG 0 = accel BW 260 Hz, delay 0, gyro 256 Hz, gyro Fs 8 kHz; CFG 1 = 184 Hz; 2 = 94; 3 = 44; 4 = 21; 5 = 10; 6 = 5. Accel output rate 1 kHz. Conflict C1.
- Accel noise 400 ug/rtHz at 10 Hz, ODR 1 kHz; LPF range 5-260 Hz; ODR range 4-1000 Hz; FIFO 1024 B. Temperature sensor: 340 LSB/C, offset -521 LSB at 35 C, linearity +/-1 C; die temp is a relative reference only (self-heating).
- INT: push-pull, active level selectable (INT_LEVEL); default active high; INT low output spec uses 0.3 mA sink. Plan "active high push-pull" must be set in INT_PIN_CFG (default push-pull, active high).
- Pins used: VCC, GND, SCL, SDA, AD0 (to GND), INT (IO8). XDA/XCL NC.

## ICS-43434 (G-Sense HH4-GS001)
Read: `docs/ref/ics43434_datasheet.txt` (DS-000069 v1.2). Plan cites invensense.tdk.com DS-000069.
- VDD 1.65-3.63 V; VIH 0.7 x VDD, VIL 0.3 x VDD (3.3 V rail OK). I2S, 24-bit two's complement, 64 SCK per WS frame. SCK period 303-2500 ns (0.4-3.3 MHz); at 16 kHz SCK = 1.024 MHz (977 ns) valid. Low-power mode fs 6.25-18.75 kHz (conflict C3).
- Current 230 uA at fs 16 kHz low-power (490 uA high-perf at 48 kHz). Sensitivity -26 dBFS +/-1 dB at 94 dB SPL, SNR 64 dBA (16 kHz), AOP 120 dB SPL.
- LR pin: low = left channel (data after WS falling edge); internal 100 k pull-down; high = right. Plan ties MIC_LR to GND = left, correct. SD tri-states; datasheet asks for 100 k pull-down on SD (R7). Standby when SCK < ~200 kHz; wake 20 ms. Decouple VDD with 0.1 uF at the part (C5 1 uF at J9 plus module caps: module not verified).
- Pins used (module order J9): 3V3, SCK, SD, WS, LR, GND.

## DS18B20 probe (GES022)
Read: Maxim copy https://cdn.sparkfun.com/datasheets/Sensors/Temp/DS18B20.pdf (analog.com URL in the plan could not be downloaded here).
- VDD 3.0-5.5 V; 1-Wire; VIH 2.2 V min, VIL 0.8 V max; accuracy +/-0.5 C from -10 to +85 C; 12-bit conversion 750 ms max; supply current up to 1.5 mA while converting; standby 750 nA.
- Pull-up: datasheet says about 5 k (diagram 4.7 k); plan R6 = 4.7 k to +3V3 OK, probe powered on VDD (external power).
- Power-on reset value 85.0 C (0550h): firmware must discard an 85.0 reading right after Convert T.
- Pins used: J4 1 +3V3, 2 DQ (IO18), 3 GND. The probe wire colours (red/yellow/black) are from the plan, not verified.

## MCP79412 RTC (G-MOD HH4-GM008)
Read: https://ww1.microchip.com/downloads/en/DeviceDoc/22266D.pdf (`mcp7941x.pdf`).
- VCC 1.8-5.5 V; VBAT 1.3-5.5 V (changeover 1.3-1.7 V); battery current < 700 nA.
- I2C 400 kHz at VCC >= 2.5 V; RTCC control byte 1101111 = 0x6F; EEPROM 1010111 = 0x57 (confirmed). VIH 0.7 x VCC; SDA/MFP IOL 2.1 mA at 2.5 V (3.0 mA at 4.5 V) for VOL 0.4 V. MFP open drain, NC.
- Library symbol pins (checked): +3V3, GND, INT, CLK, SDA, SCL.

## SSD1306 OLED (GED011)
Read: https://cdn-shop.adafruit.com/datasheets/SSD1306.pdf (IC only).
- IC logic VDD 1.65-3.3 V, panel VCC 7-15 V (module generates it by charge pump; module supply range 3.3-5 V is the plan's claim, not verified). I2C address: 0111100 or 0111101 selected by SA0 (0x3C / 0x3D confirmed). Current: 10-25 mA is a plan figure; not verified from this datasheet.
- Pins used: J8 GND, +3V3, SCL, SDA. 4-pin I2C module assumed; 7-pin SPI variant is a plan risk.

## microSD G-MOD (HH4-GM003)
No datasheet in the shop. Library symbol pins read: +3V3, GND, SCK, MOSI, MISO, CS, CD, D1, D2; matches the netlist. 3.3 V SPI. Current peak 100 mA is the plan's SD-spec figure, not verified.

## SI2302 (Q1, GEE020)
Read: Vishay Si2302CDS, https://www.farnell.com/datasheets/2049521.pdf (Rev D). VDS 20 V, VGS +/-8 V (gate 3.3 V is fine), VGS(th) 0.40-0.85 V, RDS(on) <= 0.075 ohm at VGS 2.5 V, ID(on) >= 6 A at 4.5 V. 30 mA buzzer: Vds about 2 mV. Maker of the shop part not verified (conflict C7).

## M7 diode (D2, GEE019)
Not verified (no datasheet read). M7 is the SMA 1 A / 1000 V general-purpose rectifier; slow reverse recovery is acceptable for a 2.7 kHz flyback at tens of mA.

## SCT-013-000 (outside part, CT)
Read: https://cdn.sparkfun.com/assets/d/0/e/9/9/SCT-013-000-2.pdf (1 page). Ratio 100 A : 50 mA (1:2000), 50 Hz-150 kHz, aperture 13 x 13 mm, dielectric 6 kV AC, opening cycles 1000, -25 to +70 C. Clamp not stated in this sheet (conflict C4). Third-party report: https://docs.openenergymonitor.org/electricity-monitoring/ct-sensors/yhdc-sct-013-000-ct-sensor-report.html (via search result summary only; the page itself was not opened).
Check of the plan numbers: 0.25 A primary -> 0.125 mA secondary -> 0.275 V rms across 2.2 k; peak 0.389 V; consistent with the plan.

## INA219 (fallback only, outside)
Read: https://www.ti.com/lit/ds/symlink/ina219.pdf. Supply 3-5.5 V, 1 mA max; bus 0-26 V; shunt range +/-40 to +/-320 mV; address 1000000 = 0x40 for A1 = A0 = GND (confirmed); VIH 0.7 x VS. Fits a 12 V DC fan.

## I2C address table (read)
| Device | 7-bit address | Source |
|---|---|---|
| MPU-6050 | 0x68 (AD0 low) | PS Rev 3.2 |
| SSD1306 | 0x3C (SA0 low), 0x3D | SSD1306 datasheet |
| MCP79412 RTCC / EEPROM | 0x6F / 0x57 | MCP7941X datasheet |
| INA219 (fallback) | 0x40 | INA219 datasheet |
No collisions.

## Pull-up analysis
Plan: all module pull-ups in parallel about 1.6 k, so sink current 3.3 V / 1.6 k = 2.06 mA. Limits read: MPU-6050 main I2C IOL 3 mA at VOL 0.4 V; MCP79412 IOL 2.1 mA at 2.5 V VCC (3.0 mA at 4.5 V). So 2.06 mA is within spec but with little margin for the RTC; this supports leaving R14/R15 DNP. The real GY-521 and OLED module pull-up values are not verified; measure SDA to 3V3 resistance on the bench. Rise time limit for the MCP79412 at 400 kHz is 300 ns; 1.6 k x about 100 pF is 160 ns (RC), estimate only.

## Power budget cross-check
Plan total about 165 mA typical, 520 mA peak. With data read: ESP32 TX 355 mA (vs 340), MPU 3.8 mA (plan 5), ICS-43434 0.23 mA (plan 0.5), DS18B20 1.5 mA, MCP79412 under 1 mA. Revised peak about 535 mA against the 900 mA regulator peak: passes. OLED, SD, buzzer, LED currents remain plan estimates, not verified.

## Not verified (list)
GY-521 and OLED module schematics and pull-ups; G-Sense and G-MOD schematics; Glyph charger IC and regulator part; SI2302 maker; M7 diode datasheet; buzzer type; JST series (GEC011/GEC020/GEC029); capacitor and resistor ratings; real SCT-013 clamp voltage; MPU-6050 Rev 3.4 (Rev 3.2 was read).
