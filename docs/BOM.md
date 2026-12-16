Device (puck) BOM. Test-rig additions and the combined budget are in BOM_RIG.md.

# machine_ecg Bill of Materials (Stream 1)

Source: BUILD_PLAN.md section 3, prices checked against `/Users/admin/PCBCupid_HH4/shop_catalog.md` (all 40 codes found with matching price). Machine-readable: `docs/BOM.csv`. Arithmetic checked by script (qty x unit = line, sum = shop total).

## Shop parts

| # | Ref | Shop name | Code | Qty | Unit Rs | Line Rs | Key specs used |
|---|---|---|---|---|---|---|---|
| 1 | U1 | Glyph ESP32-S3 Development Board (Wi-Fi & BT, BMS) | HH4-GD004 | 1 | 899 | 899 | ESP32-S3-MINI-1-N8; VDD33 3.0-3.6 V; 3.3 V reg 900 mA peak; Wi-Fi TX peak 355 mA; ADC1 IO1-10 |
| 2 | U2 | MPU-6050 sensor (GY-521) | GES013 | 1 | 299 | 299 | VDD 2.375-3.46 V; I2C 0x68/0x69 400 kHz; 1 kHz accel rate; DLPF 260 Hz; FIFO 1024 B; 400 ug/rtHz |
| 3 | MK1 | G-SENSE : ICS-43434 MEMS Microphone I2S | HH4-GS001 | 1 | 499 | 499 | VDD 1.65-3.63 V; I2S 24 bit; LP mode fs 6.25-18.75 kHz; SCK 303-2500 ns; SD 100k pull-down |
| 4 | J4 probe | Waterproof DS18B20 Temperature Probe, Black | GES022 | 1 | 249 | 249 | VDD 3.0-5.5 V; +/-0.5 C (-10..85 C); 12-bit 750 ms; 4.7k pull-up; VIH 2.2 V |
| 5 | CT slot | Current Sensor (Find the part yourself) - budget placeholder | GES026 | 1 | 199 | 199 | placeholder; real part SCT-013-000 bought outside (see outside rows) |
| 6 | U4 | G-MOD : Micro SD SPI/SDIO/SDMMC Breakout - 3.3V | HH4-GM003 | 1 | 120 | 120 | 3.3 V; SPI; pins 3V3 D1 SCK MOSI MISO CS CD D2 GND (library symbol) |
| 7 | U3 | G-MOD : MCP79412 Precision RTC Module | HH4-GM008 | 1 | 299 | 299 | VCC 1.8-5.5 V; I2C 0x6F RTCC + 0x57 EEPROM; 400 kHz at >=2.5 V; VBAT 1.3-5.5 V |
| 8 | DS1 | 0.96-inch OLED Display Module | GED011 | 1 | 299 | 299 | SSD1306 128x64; I2C 0x3C/0x3D; panel logic VDD 1.65-3.3 V (module regulator; module spec not verified) |
| 9 | BZ1 | Buzzer | GEID005 | 1 | 19 | 19 | 12 mm; active/passive unknown |
| 10 | D1 | Tri-Color RGB (Common Cathode) LED | GEID007 | 1 | 6 | 6 | 5 mm CC; Vf not verified |
| 11 | SW1 | Round Push Button | Switches | 1 | 19 | 19 | panel mount; hole size to measure |
| 12 | magnets | N35 Neodymium Disc Magnet - 10 mm | GEH028 | 8 | 39 | 312 | 4 in puck + 4 in mount plate |
| 13 | BAT | 600 mAh LiPo Battery | Power | 1 | 299 | 299 | 3.7 V; connector/polarity to check |
| 14 | J5 mate | 2 PIN JST MALE | GEC011 | 1 | 14 | 14 | JST series not stated in catalog |
| 15 | J4 | Right Angled 3-pin JST connector | GEC029 | 1 | 14 | 14 | series not stated in catalog (plan footprint XH) |
| 16 | J4 cable | Female 3 pin JST Cable | GEC020 | 1 | 49 | 49 | mates GEC029; spliced to probe |
| 17 | J3 | 2-Pin Screw Terminal - 5.01 mm Pitch | Connectors | 1 | 29 | 29 | catalog says 5.01 mm; plan footprint 5.08 mm |
| 18 | U1 sockets | Header pins-Female | GEC024 | 2 | 24 | 48 | 1x16 + 1x12 sockets; strip length not stated |
| 19 | U2 U3 U4 pins | Header pins-male | GEC025 | 3 | 24 | 72 | Glyph pins, U2, U3, U4; strip length not stated |
| 20 | MK1 hdr | Right-Angle Male Pin Header | GEC033 | 1 | 24 | 24 | mic module |
| 21 | wires | Female-to-Female Jumper Wire - Pack of 20 | GEC023 | 1 | 59 | 59 | lid wiring |
| 22 | R1 R2 R4 R5 R13 R16 | 10 kOhm 0805 SMD Resistor - Pack of 10 | GEE011 | 1 | 19 | 19 | 10k 0805; 6 used |
| 23 | R7 R8 | 100 kOhm 0805 SMD Resistor - Pack of 10 | GEE017 | 1 | 19 | 19 | 100k 0805; 2 used |
| 24 | R6 (R14 R15 DNP) | 4.7 kOhm 0805 SMD Resistor - Pack of 10 | GEE013 | 1 | 19 | 19 | 4.7k 0805; 1 used + 2 spare footprints |
| 25 | R9 R10 R11a R11b | 470 Ohm 0805 SMD Resistor - Pack of 10 | GEE016 | 1 | 19 | 19 | 470R 0805; 4 used |
| 26 | R3 | 2.2 kOhm Through-Hole Resistor - Pack of 10 | GEE042 | 1 | 20 | 20 | 2.2k axial; CT burden; power rating not stated |
| 27 | C1 C4 C6 | 10 uF SMD Capacitor - Pack of 5 | GEE037 | 1 | 21 | 21 | size/voltage rating not stated |
| 28 | C2 C5 | 1 uF SMD Capacitor - Pack of 5 | GEE036 | 1 | 21 | 21 | size/voltage rating not stated |
| 29 | C3 | 47 uF SMD Capacitor - Pack of 5 | GEE041 | 1 | 21 | 21 | size/voltage rating not stated |
| 30 | Q1 | SI2302 MOSFET - Pack of 5 | GEE020 | 1 | 49 | 49 | Si2302CDS: VGS(th) 0.40-0.85 V; RDS(on) 0.075 ohm max @2.5 V; VDS 20 V; VGS +/-8 V (maker of shop part not stated) |
| 31 | D2 | M7 SMD Rectifier Diode - Pack of 5 | GEE019 | 1 | 6 | 6 | 1 A / 1000 V general rectifier (not verified from a datasheet) |
| 32 | fasteners | M3 Screw, 25 mm | GEH008 | 4 | 10 | 40 | lid/PCB/floor stack |
| 33 | inserts M3 | M3 Brass Heat Inserts 5mm | GEH005 | 4 | 6 | 24 | floor posts |
| 34 | inserts M2 | M2 Brass Heat Inserts 5mm | GEH002 | 4 | 6 | 24 | OLED bosses |
| 35 | screws M2 | M2 x 6 mm Phillips Pan Head Screw - SS304 | GEH015 | 4 | 6 | 24 | OLED |
| 36 | glue1 | Anabond 202 Instant Adhesive - 2 g | GEH040 | 1 | 99 | 99 | magnets |
| 37 | glue2 | Gree G-Seal Super Fast Fix Epoxy Compound - 25 g | GEH039 | 1 | 99 | 99 | mount plate to fan, mic |
| 38 | ties | White Nylon Cable Tie - 2.5 x 100 mm | GEH033 | 10 | 5 | 50 | backup strap, strain relief |
| 39 | tape | 1-inch Electrical Insulation Tape | GEH049 | 1 | 49 | 49 | probe fixing, CT pigtail |
| 40 | bb | Breadboard | GEH001 | 1 | 129 | 129 | day-1 logger |

**Shop total: Rs 4,579** (cap Rs 5,000, headroom Rs 421).

## Outside parts (not in the shop, flagged)

| Item | Low Rs | High Rs | Note |
|---|---|---|---|
| Table fan (demo machine) (outside) | 1200 | 2000 | not in the shop |
| SCT-013-000 split-core CT, 100A:50mA (outside) | 350 | 450 | shop sensor GES026 is only a placeholder |
| CT pigtail (3-pin plug+socket 1 m ext., made by a qualified person) (outside) | 150 | 150 | a CT must enclose one conductor only |
| CR1220 coin cell for RTC (optional) (outside) | 30 | 30 | shop lists CR2301 only |
| microSD card >= 4 GB (outside (team-owned)) | 0 | 0 | not in shop; team-owned |
| 5 V USB charger + USB-C data cable (outside (team-owned)) | 0 | 0 | team-owned |

Outside total: Rs 1,730 - 2,630 (the plan said about 2,000-2,600; the sum of its own rows is 1,730-2,630).

Fallback only (not counted): INA219 module Rs 150, 12 V DC fan Rs 400, GEP019 12 V adapter Rs 299 (shop).

## Catalog notes

- GES026 (Rs 199) is a budget placeholder; the real current sensor (SCT-013-000) is bought outside, so the Rs 199 buys nothing usable unless the team can spend that slot on a different item.
- Shop screw terminal is listed as 5.01 mm pitch; the plan footprint is 5.08 mm. Treat as the same standard 5.0/5.08 mm part, confirm on arrival.
- Header strip lengths, JST series (GEC011, GEC020, GEC029), buzzer type, capacitor ratings and the maker of the SI2302 are not stated in the catalog.
- GEC033 (right-angle header) and GEH033 (cable tie) are different codes; no clash.
