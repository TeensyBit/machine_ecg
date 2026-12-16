# machine_ecg rev 11 circuit review (17 Dec 2026)

Source: netlist dumped from `mech-ecg-hardware.kicad_pcb`, Glyph pinout image, datasheets in `docs/datasheets/` (+ `new/`).
Status legend: OK = checked against datasheet/board, TODO = needs a bench measurement or a local part.

## 1. Datasheets (local, gitignored)
Have: ACS712, AP2112, MCP73831, M7-family diode (generic Diodes Inc 1 A series, NOT the exact M7), DS18B20, ESP32-S3(-MINI-1), MPU-6050 (+regmap), Glyph pinout/schematic, ICS-43434 (text only).
Missing: ICS-43434 PDF (TDK URL gave 503), GY-521 module schematic (none found).

## 2. Pin audit (Glyph pad -> GPIO)
| Signal | Pad | GPIO | Verdict |
|---|---|---|---|
| I2C SCL | 5 (D13) | 13 | OK, any GPIO via matrix; firmware `Wire.begin(14,13)` |
| I2C SDA | 6 (D14) | 14 | OK |
| MPU INT | 7 (D15) | 15 | OK (push-pull, no pull-up needed) |
| I2S SCK/BCLK | 8 (D16) | 16 | OK, 1.024 MHz at 16 kHz |
| I2S SD/DIN | 9 (D17) | 17 | OK |
| I2S WS | 10 (D18) | 18 | OK |
| ISENSE | 20 (D10) | 10 | OK, ADC1_CH9 (usable with Wi-Fi/BLE) |
| 1-Wire DQ | 21 (D9) | 9 | OK |
No strapping (0/3/45/46), USB (19/20) or UART0 (43/44) pins used. GPIO15/16 have XTAL_32K alt function; fine as GPIO.
Note the Glyph QWIIC connector sits on GPIO4/5; we do not use it.

## 3. Pull-ups and extras
- I2C: needs ~4.7 k to 3V3 on SDA and SCL. Rev 11 has NO pull-up resistors. GY-521 modules normally carry 4.7 k on SDA/SCL, but unverified for ours: TODO measure SDA-to-3V3 and SCL-to-3V3 with a multimeter (expect ~4.7 k). If open, ESP32 internal pull-ups (~45 k) give ~1.9 us rise (fails at 400 kHz; marginal at 100 kHz), so add 4.7 k externally.
- 1-Wire: R1 4.7 k on DQ (NOT ORDERED, buy locally). Required.
- MPU AD0 = GND (0x68). INT push-pull, no pull-up.
- Mic: L/R tied to GND = left slot; SD is tri-stated in the other slot, so read mono-left. Optional 100 k pull-down on SD.
- ISENSE: recommend 1-10 k series + 100 nF to GND at the pin (not on board; needs a local part or a lead-side fit).
- Motor: no flyback path (series D1 blocks reverse). Recommend a spare M7 across motor terminals (cathode to the + lead) and 100 nF across the motor.

## 4. Power
- 3V3 comes from the Glyph AP2112K-3.3 (600 mA min, ~250 mV dropout at 600 mA). Worst-case load ~365 mA (ESP32 TX peak 355 mA + MPU 8 mA + mic + DS18B20). OK. LiPo down to ~3.55 V still regulates at that load; below that the rail sags.
- 5 V rig input (J3) feeds only the ACS712 VCC and the motor via D1. Not connected to the Glyph VBUS.
- Risk: rig 5 V on while puck unpowered back-feeds ISENSE (~2.5 V) into GPIO10. Power the puck first, or fit the series resistor.
- J3 polarity: pin 1 = +5 V.

## 5. ACS712 and the motor (numbers from a Python model, not SPICE)
Assumed 5 V source, 0.25 ohm cable, motor ~4 ohm, D1 drop 0.83 V at 0.15 A / 0.92 V at 1 A.
- Free-run: ~0.18 A, motor terminal ~4.1 V, ACS OUT ~2.47 V.
- Stall: ~0.96 A, motor ~3.8 V, ACS OUT ~2.32 V (assumes the 185 mV/A 05B part).
- Reverse current at 1 A would give 2.69 V; still under the ADC full scale (~3.1 V at 12 dB). Either orientation is safe up to ~4 A.
- Resolution: 0.15 A is ~28 mV, ~37 LSB. OK.
- TODO: confirm the module variant (5B/20A/30A) from the marking; sensitivity changes the scale. Confirm IP+/IP- orientation with a multimeter.
- The "3.7 V" in the request was read as the 3.7 V LiPo on the Glyph. TODO: check the LiPo plug polarity and connector fit against the Glyph before plugging in (a reversed JST is a classic failure).

## 6. Grounds
10 GND pads (J1.5, J1.6, J2.3, J3.2, J4.2, J5.3, U1.4, U1.16, U2.2, U2.7) are all on net GND. F.Cu pour has 4 islands, B.Cu 1; 71 GND vias, 0 non-GND vias; DRC 0 unconnected. OK. Note the Glyph/USB ground and the rig 5 V ground meet through J3.2 and the plane: use a common-ground supply.

## 7. SPICE results (ngspice 47, `python3 spice/run_all.py`)
ngspice has no `.step`, so `run_all.py` expands the `.step` lines into separate runs. The first draft rail netlist was rewritten.
| Circuit | Result |
|---|---|
| Motor + D1 + ACS712 -> ADC (5 V source, 0.25 ohm cable, 4 ohm motor, ACS modelled as VCC/2 - 0.185 V/A) | Stall: 0.95 A, motor 3.81 V, ADC 2.20 V. Free-run: 0.18 A, motor 4.11 V, ADC 2.44 V. Peak ADC 2.48 V. Always inside 0..3.1 V. |
| I2C, 4.7 k pull-up, 50 pF | Rise time 199 ns (limit 300 ns at 400 kHz): pass. VOL 28 mV. |
| I2C, 2.35 k (two modules' pull-ups) | Rise 100 ns, VOL 55 mV: pass. |
| I2C, 45 k (ESP32 internal only) | 30-70 % edge not reached within the 2.5 us period: **fails 400 kHz**, so external 4.7 k is required. |
| 1-Wire, 4.7 k, 150 pF | Rise 0.60 us (spec is tens of us): pass. Presence pulse pulled to 0.60 V: pass. |
| 1-Wire, 45 k | Rise 5.7 us: still works but weak; R1 is still recommended. |
| 3V3 rail, LiPo 4.2 V / 3.7 V | Holds 3.300 V through a 365 mA TX burst. |
| 3V3 rail, LiPo 3.4 V | Sags to 3.247 V on the burst: still inside every sensor's range (mic 1.65-3.63 V, MPU 2.375-3.46 V). |

Findings from the simulation:
- The ACS712 output is ratiometric to its own VCC, and that VCC sags by about 0.25 V under stall load (the cable drop). The ADC reference does not move, so stall reads about 100 mV lower than the 2.5 V-based estimate in section 5. Calibrate the zero-current point at run time and don't hard-code 2.5 V.
- Limits of the models: the ACS712, ESP32 pin and ADC are behavioural, the motor winding is an assumed 4 ohm, and the I2C/1-Wire drivers are ideal switches (40 ohm). They show the RC edges, not the real GY-521 or DS18B20 silicon. The ACS712 output sign depends on how the module is wired (IP+/IP-), which stays a bench check.
