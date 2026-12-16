# machine_ecg: project context (saved 2026-12-16)

PCB Cupid Hardware Hackathon 4.0, Coimbatore, 16-19 Dec 2026, Team 53.
Pocket-sized clip-on retrofit predictive-maintenance puck ("ECG for machines"): learns a machine's normal
vibration / sound / temperature signature, flags sudden changes and slow drift. The BO-motor rig is only a simulator;
the puck is the product.

## Current design (v5)
- Glyph ESP32-S3 (HH4-GD004), MPU-6050 GY-521 (1 kHz), ICS-43434 I2S mic (16 kHz), DS18B20 probe, one RGB status LED.
- Removed: SD, RTC (time via BLE/NTP), buzzer, screen, button, current channel (SCT-013/INA219 not obtainable).
- Data streamed over BLE. Nearly all through-hole.
- Motor rig: TB6612FNG (HH4-GM010-H) on Glyph IO9 PWM, IO13 AIN1, IO35 AIN2, IO36 STBY (100k pull-down); J11 header.
  Power: team-owned 5 V USB charger via cut USB-A cable -> VM, 220 uF across VM/GND. Details in docs/MOTOR_DRIVE.md
  (its 12 V adapter/buck/INA219 text is outdated).
- PCB: 46 x 37 mm, 2 layers, 4 x M3. Sources in hardware/scripts (design.py -> gen_sch.py -> kicad-cli netlist ->
  gen_pcb.py -> route.py -> apply_routes.py). DRC: 0 unconnected; only intentional courtyard overlaps.
  Gerbers: hardware/pcb/machine_ecg_v5_gerbers.zip (due ~12:00, 17 Dec 2026).

## BOM
- docs/BOM_MIN.csv is authoritative. Order-now Rs 659; budget left Rs 2,047 - 659 = Rs 1,388 (Rs 1,289 if another Rs 99 delivery).
- Order #1AF567D3 (16 Dec, Rs 2,953) already placed. Other BOM_*.csv files are stale.
- Components only from the shop catalog; outside parts cannot be sourced.
- Open question: add 18650 (GEP018 Rs 149) + holder (GEP015 Rs 99) for a portable motor demo? Not decided.

## Reports
docs/report_v5/ is current (make.py reads ../BOM_MIN.csv). Older: report_v4, report_rig_v3.

## Open risks / to verify before upload
Glyph has its own LiPo connector? Glyph underside flat for MPU? GY-521 header geometry? RGB LED pin order?
Motor size/speed unmeasured. No stall detection. Gerbers not checked against fab rules.

## Not started
Rig/puck STLs for the 46x37 board (cad_rig/ is sized for the old puck), firmware (ESP32 Arduino core not installed),
case design, simulation rescope. BUILD_PLAN.md and sim/ still describe the table fan.

## Working notes
Opus plans / Sonnet builds. Never check out a purchase without explicit confirmation. MAX86178 datasheet is NDA.
