# Motor drive and power (v4: SD, RTC and buzzer removed)

Removed from the puck: microSD (U4), MCP79412 RTC (U3), buzzer + SI2302 + flyback diode (BZ1, Q1, D2), CR1220, SD pull-up R16, C6.
Data goes out over BLE; time is set from the phone at connect (or NTP over Wi-Fi). No time-keeping across power loss.

## Glyph pins for the motor driver (freed pins)
| Glyph pin | GPIO | Net | TB6612 pin |
|---|---|---|---|
| pad 21 | IO9  | MOT_PWM  | PWMA (LEDC, 20 kHz, above the mic band) |
| pad 5  | IO13 | MOT_AIN1 | AIN1 |
| pad 11 | IO35 | MOT_AIN2 | AIN2 |
| pad 12 | IO36 | MOT_STBY | STBY (100 k pull-down on the PCB: driver stays off while the ESP boots) |
| pad 13 | IO37 | spare    | - |
J11 (1x6 pads on the PCB): +3V3, GND, MOT_PWM, MOT_AIN1, MOT_AIN2, MOT_STBY. The driver is on the rig, not on the puck.

## Power
12 V adapter (GEP019) -> buck HH4-GM015 set to 5.0 V (measure before connecting the driver) -> INA219 (Vin+ / Vin-, I2C 0x40 on J7) -> TB6612 VM -> motor on AO1/AO2.
- TB6612 VCC = +3V3 from J11; GND of the driver, buck and puck are joined at the TB6612 GND pin only.
- The motor supply never comes from the Glyph (3V3 or USB). Put a 47 uF capacitor (GEE041, check >= 10 V) across VM-GND at the driver.
- TB6612: 1.2 A per channel continuous. A free-running 130 motor draws roughly 0.1-0.15 A; stall about 1 A (brake test: short bursts only). Tie A and B channels together if you want margin.
- Speed = PWM duty. At 5 V, 60-80 % duty is about 3-4 V average, which keeps the shaft frequency inside the MPU-6050 260 Hz band. The pot is not needed.
- Speed-change nuisance test and fault runs can now be scripted from the Glyph (labelled data).
