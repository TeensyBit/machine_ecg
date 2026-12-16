# Rig vs the previous plan

## What changes: table fan to a purpose-built rig
- Test machine: mains table fan replaced by a BO motor driving a laser-cut acrylic fan rotor on a floating plate on four springs (shape inspired by the reference report).
- Removed: mains wiring, AC pigtail, SCT-013 clamp, the fan purchase (about Rs 1,730-2,630 outside).
- Added: BO motor, adjustable buck (SY81103) as the speed knob with a 12 V adapter, INA219 DC current module (in the existing GES026 Rs 199 slot), springs, perfboard, motor supply, laser acrylic.
- Gains: safe low voltage, controlled faults (imbalance screws, loose spring nut, brake load) and controlled speed changes, repeatable for judges.
- Combined component cost: puck Rs 4,579 + rig Rs 917 = Rs 5496, trimmed to Rs 4898 (Rs 4997 with the Rs 99 fee). Needs trims: LiPo, 4 magnets, breadboard.

## What stays
The puck and its carrier PCB (on hold, not cancelled), ESP32-S3, MPU-6050, MEMS mic, DS18B20, current channel (now DC), OLED, RTC, microSD.

## Minimal PCB change when it resumes
The AC CT front end does not apply to a DC motor. Use the I2C expansion pads for an INA219 (0x40 free). No GPIO is needed for the rig.

## What we lose
Nothing in the sensor suite. We lose realism: a hobby motor is not a mains fan, so a fan's real vibration and 50 Hz current signature are not tested. The reference PDF's cheaper Rs 1,9xx design (Glyph C3, no mic, no temperature probe, no SD/RTC, no OLED) is not adopted.
