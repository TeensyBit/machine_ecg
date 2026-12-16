Device (puck) BOM. Test-rig additions and the combined budget are in BOM_RIG.md.

# machine_ecg — Build Plan (v1, 16 Dec 2026)

Planner output for the builder agents. Every design choice is settled here. Builders follow it and must not redesign. If a builder finds a contradiction or a physical impossibility, it may move a part by at most 2 mm to pass DRC or fit. It writes that change in its stream log (`docs/logs/<stream>.md`, a short changelog, one line per change). Any larger change is escalated and not improvised.

Hackathon: PCB Cupid Hardware Hackathon 4.0, 16–19 Dec 2026. Demo machine: a mains table fan. Problem: a low-cost retrofit predictive-maintenance device that covers vibration, temperature, current and sound. It learns normal behaviour, detects slow degradation, gives early alerts and needs no machine modification.

---

## 0. Machine inspection (done 16 Dec, planner)

| Tool | Status | Path / note |
|---|---|---|
| KiCad 10.0.6 GUI | INSTALLED | `/Applications/KiCad/KiCad.app` |
| kicad-cli 10.0.6 | INSTALLED, not on PATH | `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli` (`sch erc`, `sch export pdf/svg/netlist/bom`, `pcb drc`, `pcb export gerbers/drill/step/stl/svg/pdf`, `pcb render`) |
| KiCad Python + `pcbnew` | INSTALLED | `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3` (Python 3.9.13, `import pcbnew` works) |
| KiCad stock libs | INSTALLED | `/Applications/KiCad/KiCad.app/Contents/SharedSupport/{symbols,footprints,3dmodels}` |
| libngspice (inside KiCad) | INSTALLED, library only | `/Applications/KiCad/KiCad.app/Contents/Frameworks/libngspice.0.dylib` |
| ngspice CLI | MISSING | `brew install ngspice` (bottle 47) |
| OpenSCAD | MISSING | `brew install --cask openscad` (2021.01) |
| Java + Freerouting | MISSING | `brew install --cask temurin`, then download `freerouting-2.x.jar` from github.com/freerouting/freerouting/releases into `~/tools/` |
| arduino-cli | MISSING (optional) | `brew install arduino-cli`, then `arduino-cli core install esp32:esp32` |
| python3 3.13.9 | INSTALLED | numpy, scipy, matplotlib, pandas, PIL OK. cadquery, build123d, trimesh, skidl, kiutils, PySpice not installed |
| pdftotext | INSTALLED | `/opt/homebrew/bin/pdftotext` (use for datasheets) |
| macOS `sips`, `qlmanage` | INSTALLED | PDF/SVG to PNG conversion (`sips -s format png in.pdf --out out.png`) |
| Inkscape, ImageMagick, FreeCAD | MISSING | not needed; do not install |

**Installs for the user to approve. The planner did not install anything.**
1. `brew install --cask openscad` is required by S3 (CAD and renders). Fallback: `python3 -m venv /Users/admin/machine_ecg/.venv && .venv/bin/pip install cadquery`, then render with matplotlib from tessellated STL.
2. `brew install ngspice` is needed by the S4 circuit sims. Fallback: drive KiCad's `libngspice.0.dylib` through `ctypes` (`ngSpice_Init`, `ngSpice_Circ`, `ngSpice_Command`, `ngGet_Vec_Info`).
3. `brew install --cask temurin` plus the Freerouting jar is wanted by S2 for autorouting. Fallback: the custom 2-layer grid A* router in `hardware/scripts/route.py` (spec in S2).
4. Optional: `brew install arduino-cli` and the esp32 core, used by S7 for compile checks only.

**Reference inputs already staged in the repo by the planner:**
- `hardware/lib/pcbcupid/`: official PCBCupid KiCad symbols and footprints for GD004 Glyph-S3, GD008 Glyph-S3-Lucid, GM003 MicroSD, GM008 RTC-MCP and the 1-ch G-Sense mic (from github.com/pcbcupid/pcbcupid-hardware-library and pcbcupid-hardware-libraries)
- `docs/ref/glyph_s3_pinout.png`, `docs/ref/glyph_s3_lucid_pinout.png`, `docs/ref/glyph_s3_schematic.pdf`, `docs/ref/ics43434_datasheet.txt`, `docs/ref/machine_ecg_report_v0.html` (the earlier illustrated report)
- Shop catalog: `/Users/admin/PCBCupid_HH4/shop_catalog.md`. It is the only component source.

---

## 1. Key decisions (summary)

| # | Decision | Why |
|---|---|---|
| D1 | **PCB = 2-layer carrier board, 94 × 64 mm.** Glyph ESP32-S3 sits in sockets. MPU-6050, MCP79412 RTC and microSD modules are soldered directly with male headers. CT burden/bias front end, buzzer driver, LED and connectors are on the board. OLED, mic and button sit in the lid and are wired to pads. | The shop sells modules and dev boards, not bare ICs. A carrier makes the PCB mandatory and meaningful (power, buses, analog front end) and is buildable in 3 days. Official PCBCupid footprints exist. |
| D2 | Brain: **Glyph ESP32-S3 (HH4-GD004)**, ESP32-S3-MINI-1-N8 (no PSRAM, so IO35–37 are free). | Enough ADC1, I2S, SPI and I2C; native USB; LiPo charger. |
| D3 | Vibration: MPU-6050 at 1 kHz ODR, ±4 g, DLPF 260 Hz | Fine for a fan (1× ≈ 17–23 Hz). Honest limit: not bearing-grade. |
| D4 | Sound: ICS-43434 I2S, fs = 16 kHz, mounted in the lid behind a 1.5 mm port | Low-power mode is specified at 16 kHz in the datasheet. |
| D5 | Temperature: DS18B20 probe on the motor housing, plus the MPU-6050 die temperature as an ambient/board reference. The feature `temp_rise_c` = motor − board. | Rejects room-temperature swings. |
| D6 | **Current: SCT-013-000 split-core CT (100 A : 50 mA, 1:2000), OUTSIDE PART.** On-board burden 2.2 kΩ, mid-rail bias 1.65 V from 10k/10k, 10 kΩ series into ADC1 (IO6). Full scale is about 0.93 A rms, which suits a 0.2–0.4 A table fan. **Fallback for a DC fan: INA219 module (OUTSIDE PART) on the I2C expansion pads (0x40).** | Non-contact, so no mains wiring on the PCB. The CT has internal clamp zeners (±7.5 V) and the 10 k series limits GPIO injection to < 0.5 mA. |
| D7 | Screen: **0.96" SSD1306 I2C OLED (GED011, Rs 299)**, mounted in the lid. Glyph S3 Lucid rejected (see §11). | Cheapest and lowest pin cost; already on the I2C bus. |
| D8 | Power: USB-C 5 V into the Glyph from the team's existing 5 V USB charger or laptop. 600 mAh LiPo (shop) as a UPS through the Glyph charger. Everything runs on the Glyph 3.3 V LDO (900 mA peak). | No extra regulator needed. The power budget is 165 mA average and 520 mA peak. |
| D9 | Enclosure: **3D-printed PLA** puck (base + lid) plus a fan mount plate. No laser cutting. Puck 100.8 × 70.8 × 36 mm. | One process keeps workshop cost at about Rs 1,000 or less. |
| D10 | Fan mount: a printed saddle plate is epoxied (G-Seal) to the motor housing, with daisy-chained cable ties as a backup. The plate carries 4 N35 10 mm magnets and the puck carries 4 matching magnets (magnet-to-magnet). On steel machines the puck sticks directly. | Most table-fan motor covers are plastic or aluminium, so magnets alone fail. A glued pad is how industrial accelerometer pads are mounted. |
| D11 | Algorithm: 10 s windows, 19 features, robust median/MAD baseline (histogram-based), per-feature robust z. ALERT on \|z\| > 6 with 3-of-4 persistence. DRIFT from EWMA(z), slope and time-to-limit. Health score 0–100. States LEARNING / OK / DRIFT / ALERT plus an IDLE gate. | Explainable, works from healthy data only, fits on the MCU. |
| D12 | PCB fab: 2-layer FR4 1.6 mm, 1 oz, HASL, green, 5 pcs. Estimate Rs 600–1,000 + shipping/GST ≈ **Rs 1,200 budgeted** of Rs 2,000. | Indian 2-layer 100 × 100 prototypes cost about Rs 300–800 for 5 pcs (zbotic 2026 survey). PCBCupid's own quote is unknown: S2 prepares Gerbers, and the user uploads. |

---

## 2. Interface contracts (all streams MUST use these exactly)

### 2.1 GPIO pin map (Glyph ESP32-S3)

Glyph header numbering follows the PCBCupid symbol `GD004-Glyph-S3` (pad 1 = RESET at the USB end of the 16-pin row; pad 16 = GND at the antenna end; pad 17 = +BATT; pad 28 = SCL at the antenna end of the 12-pin row). This was verified against `docs/ref/glyph_s3_pinout.png`.

| GPIO | Glyph pad | Net name | Function | Dir | Notes |
|---|---|---|---|---|---|
| IO4 | 27 (SDA) | `I2C_SDA` | I2C0 SDA, 400 kHz | bidir | MPU-6050, OLED, MCP79412, ext |
| IO5 | 28 (SCL) | `I2C_SCL` | I2C0 SCL | out | same |
| IO6 | 24 (D6/A6) | `CT_ADC` | ADC1_CH5, CT signal | analog in | via R4 10 k |
| IO7 | 23 (D7/A7) | `VMID_ADC` | ADC1_CH6, bias monitor | analog in | via R5 10 k |
| IO8 | 22 (D8) | `MPU_INT` | MPU-6050 INT (data-ready / FIFO) | in | push-pull, active high |
| IO9 | 21 (D9) | `BUZ_DRV` | buzzer MOSFET gate (LEDC PWM 2.7 kHz) | out | R9 470 Ω series, R8 100 k pull-down |
| IO10 | 20 (D10) | `BTN` | LEARN/MODE button, active low | in | R13 10 k pull-up |
| IO2 | 25 (D2/A2) | `LED_R` | status LED red | out | R10 470 Ω |
| IO14 | 6 (D14) | `LED_G` | status LED green | out | R11a‖R11b 470 Ω ∥ 470 Ω = 235 Ω |
| IO13 | 5 (D13) | `SD_CS` | microSD chip select | out | R16 10 k pull-up |
| IO35 | 11 (SCK) | `SPI_SCK` | SPI SCK, SD at 20 MHz | out | |
| IO36 | 12 (MOSI) | `SPI_MOSI` | SPI MOSI | out | |
| IO37 | 13 (MISO) | `SPI_MISO` | SPI MISO | in | |
| IO15 | 7 (D15) | `I2S_SCK` | I2S0 BCLK = 64 × fs = 1.024 MHz | out | |
| IO16 | 8 (D16) | `I2S_WS` | I2S0 WS = 16 kHz | out | |
| IO17 | 9 (D17) | `I2S_SD` | I2S0 data in | in | R7 100 k pull-down (datasheet) |
| IO18 | 10 (D18) | `OW_DQ` | 1-Wire DS18B20 | bidir OD | R6 4.7 k pull-up to 3V3 |
| IO43 | 15 (uTx) | `U0TX` | spare / UART0 TX | – | to J10 pads |
| IO44 | 14 (uRx) | `U0RX` | spare / UART0 RX | – | to J10 pads |
| IO1 | 26 (D1/BATT_MSR) | `NC` | **reserved**: battery-measure pad on the Glyph | – | do not use |
| IO0, IO3, IO45, IO46 | not exposed | – | strapping pins: untouched by design | – | boot-safe |
| IO19/20 | not exposed | – | native USB | – | console = USB-CDC |
| IO21 | not exposed | – | on-board LED | out | heartbeat |

Power pads: 2, 3 = `+3V3` (output of the Glyph LDO, feeds the whole carrier); 4, 16 = `GND`; 17 = `VBAT` (to J5 LiPo); 19 = `VBUS` (5 V USB, to test pad TP1 only, not loaded); 1 (RESET), 18 (EN) = NC.

**Conflict check (must hold):** 17 of 20 exposed GPIOs are used, and no GPIO is used twice. No strapping pin is used. All analog signals are on ADC1 (ADC2 conflicts with Wi-Fi). IO35–37 are free because the N8 module has no PSRAM. The GLINK connector on the Glyph shares IO4/IO5 and stays usable.

### 2.2 I2C bus (I2C_SDA/I2C_SCL, 3.3 V, 400 kHz)

| Device | 7-bit address | Pull-ups on module | Note |
|---|---|---|---|
| MPU-6050 (GY-521) | 0x68 (AD0 tied to GND on carrier) | yes (typ. 4.7 k, verify) | INT → IO8 |
| SSD1306 OLED 128×64 | 0x3C (0x3D on some boards: firmware scans) | yes (typ. 4.7–10 k) | |
| MCP79412 RTC | 0x6F (RTCC), 0x57 (EEPROM) | verify | needs CR1220 cell (OUTSIDE, optional) |
| INA219 (DC fallback only) | 0x40 | yes | OUTSIDE part, via J7 |

Carrier pull-ups R14/R15 (4.7 k) are footprints only: **DNP by default**. Populate them only if a bus scan fails with modules attached. Worst case with every module's pull-up in parallel is about 1.6 kΩ, so sink current is about 2 mA, which is under the 3 mA I2C spec.

### 2.3 I2S (ICS-43434 G-Sense mic, lid-mounted, wired to J9)
J9 pad order = mic module order: 1 `+3V3`, 2 `I2S_SCK`, 3 `I2S_SD`, 4 `I2S_WS`, 5 `MIC_LR` (tied to GND on the carrier, left slot), 6 `GND`. Format: Philips I2S, 32-bit slots, 24-bit two's-complement data, left channel. fs = 16 kHz, so SCK = 1.024 MHz (datasheet SCK period 303–2500 ns, so the allowed fs is 6.25–51.6 kHz).

### 2.4 Netlist (complete, authoritative)

| Ref | Part (shop code) | Value / footprint | Pins → nets |
|---|---|---|---|
| U1 | Glyph ESP32-S3 (HH4-GD004) | `pcbcupid:GD004-Glyph-S3` via 1×16 + 1×12 female sockets | per §2.1 |
| U2 | MPU-6050 GY-521 (GES013) | 1×8 2.54 mm, soldered | VCC→+3V3, GND, SCL→I2C_SCL, SDA→I2C_SDA, XDA→NC, XCL→NC, AD0→GND, INT→MPU_INT |
| U3 | MCP79412 G-MOD (HH4-GM008) | `pcbcupid:GM008-RTC-MCP` | +3V3, GND, SDA, SCL, INT→NC, CLK→NC |
| U4 | MicroSD G-MOD (HH4-GM003) | `pcbcupid:GM003-MicroSD` | +3V3, GND, SCK→SPI_SCK, MOSI→SPI_MOSI, MISO→SPI_MISO, CS→SD_CS, CD→NC, D1→NC, D2→NC |
| R1, R2 | 10 k 0805 (GEE011) | R_0805 | R1: +3V3–VMID; R2: VMID–GND |
| C1 | 10 µF 0805/1206 (GEE037) | C_0805 | VMID–GND |
| C2 | 1 µF (GEE036) | C_0805 | VMID–GND |
| R3 | 2.2 k THT burden (GEE042) | R_Axial_DIN0207 P10.16 mm | CT_A–VMID |
| J3 | 2-pin screw terminal 5.08 mm (Connectors, Rs 29) | TerminalBlock 5.08 | 1 CT_A, 2 VMID (CT leads, polarity irrelevant) |
| R4 | 10 k 0805 | | CT_A–CT_ADC |
| R5 | 10 k 0805 | | VMID–VMID_ADC |
| R6 | 4.7 k 0805 (GEE013) | | OW_DQ–+3V3 |
| J4 | 3-pin right-angle JST (GEC029) | JST_XH_S3B-XH-A_1x03_P2.50mm_Horizontal | 1 +3V3, 2 OW_DQ, 3 GND (probe red/yellow/black) |
| R7 | 100 k 0805 (GEE017) | | I2S_SD–GND |
| Q1 | SI2302 N-MOSFET (GEE020) | SOT-23 | G←BUZ_DRV via R9, S→GND, D→BUZ_N |
| R8 | 100 k 0805 | | Q1 gate–GND |
| R9 | 470 Ω 0805 (GEE016) | | BUZ_DRV–Q1 gate |
| BZ1 | Buzzer (GEID005) | Buzzer_12x9.5RM7.6 | + → +3V3, − → BUZ_N |
| D2 | M7 diode (GEE019) | D_SMA | anode BUZ_N, cathode +3V3 (flyback) |
| C3 | 47 µF (GEE041) | C_1206 | +3V3–GND, next to BZ1 |
| C4, C6 | 10 µF | C_0805 | +3V3–GND at U2 and at U4 |
| C5 | 1 µF | C_0805 | +3V3–GND at J9 (mic) |
| D1 | Tri-colour RGB LED, common cathode, 5 mm (GEID007) | LED_D5.0mm-4_RGB | R→R10→LED_R; G→R11a‖R11b→LED_G; B→NC; K→GND |
| R10, R11a, R11b | 470 Ω 0805 | | as above |
| R13 | 10 k 0805 | | BTN–+3V3 |
| R16 | 10 k 0805 | | SD_CS–+3V3 |
| R14, R15 | 4.7 k 0805 **DNP** | | I2C_SDA/I2C_SCL–+3V3 |
| J5 | 2-pin JST (GEC011), **bottom side** | JST_PH_S2B-PH-K horizontal | 1 VBAT, 2 GND (silk "+" and "LiPo") |
| J6 | 1×2 solder pads (button wires) | PinHeader_1x02_P2.54 (no header fitted) | 1 BTN, 2 GND |
| J7 | 1×4 solder pads (I2C expansion / INA219) | PinHeader_1x04_P2.54 | GND, +3V3, I2C_SDA, I2C_SCL (Qwiic order) |
| J8 | 1×4 solder pads (OLED wires) | PinHeader_1x04_P2.54 | GND, +3V3, I2C_SCL, I2C_SDA (silk names: OLED pin order varies, so wire by label) |
| J9 | 1×6 solder pads (mic wires) | PinHeader_1x06_P2.54 | per §2.3 |
| J10 | 1×3 solder pads | PinHeader_1x03_P2.54 | U0TX, U0RX, GND |
| TP1 | test pad | TestPoint_Pad_D1.5mm | VBUS |
| TP2 | test pad | | VMID |
| H1–H4 | M3 holes | MountingHole_3.2mm_M3 (NPTH) | – |
| SW1 | Round push button (Switches, Rs 19) | off-board, lid | wired to J6 |
| DS1 | 0.96" OLED (GED011) | off-board, lid | wired to J8 |
| MK1 | ICS-43434 G-Sense (HH4-GS001) | off-board, lid | wired to J9 |

Net list summary: `+3V3, GND, VBAT, VBUS, VMID, CT_A, CT_ADC, VMID_ADC, I2C_SDA, I2C_SCL, MPU_INT, SPI_SCK, SPI_MOSI, SPI_MISO, SD_CS, I2S_SCK, I2S_WS, I2S_SD, MIC_LR(=GND), OW_DQ, BUZ_DRV, BUZ_G, BUZ_N, LED_R, LED_G, LED_R_K/LED_G_A (resistor-LED nodes), BTN, U0TX, U0RX`.

### 2.5 Power tree and budget

```
5 V USB-C (charger/laptop) ──► Glyph: auto-switch + LiPo charger ──► Glyph LDO 3.3 V (900 mA peak) ──► +3V3 carrier rail
600 mAh LiPo ── J5 ── VBAT (Glyph pad 17) ─┘   (battery = UPS, ~3.5 h)
```

| Load on +3V3 | Typical mA | Peak mA | Source |
|---|---|---|---|
| ESP32-S3 (240 MHz, Wi-Fi AP/STA, modem sleep) | 100 | 340 (TX burst) | ESP32-S3 datasheet |
| MPU-6050 accel + gyro + GY-521 LDO/LED | 5 | 6 | MPU-6000/6050 PS |
| ICS-43434 | 0.5 | 0.6 | DS-000069 |
| DS18B20 (converting) | 1 | 1.5 | DS18B20 DS |
| MCP79412 | 0.4 | 0.4 | MCP7941X DS |
| SSD1306 OLED (50 % pixels) | 12 | 25 | SSD1306 DS / module |
| microSD (write bursts, avg) | 5 | 100 | SD spec |
| Buzzer on | 0 | 30 | typical magnetic buzzer |
| LED | 2 | 5 | |
| VMID divider + pull-ups | 0.3 | 2 | 3.3 V / 20 k |
| **Total** | **≈ 165** | **≈ 520** | < 900 mA LDO peak (margin ≈ 40 %) |

S4 reproduces this table in `sim/power_budget.py`.

### 2.6 PCB mechanical contract (origin = bottom-left corner, top view, mm, +x right, +y up)

- Outline: rectangle 94.0 × 64.0, corner radius 3.0. 2 layers, 1.6 mm FR4, 1 oz Cu, HASL, green mask, white silk.
- Holes H1–H4: Ø3.2 NPTH at (3.5, 3.5), (90.5, 3.5), (3.5, 60.5), (90.5, 60.5). Copper keep-out radius 3.5 around each.
- Antenna keep-out **K1**: rectangle x 41–62, y 32–64. No copper on any layer, no vias and no components. Silkscreen label "ANTENNA KEEP-OUT".
- Design rules: track/space 0.25/0.20 min. Signal 0.30 mm, +3V3 and GND 0.60 mm, VBAT 0.60 mm. Via 0.6 / 0.3 mm. GND pour on both layers (except K1), stitching vias every ~10 mm. Board-edge clearance 0.5 mm.
- Analog: route CT_A/VMID/CT_ADC as a short group away from SPI_SCK and I2S_SCK, with a GND pour around them.

Placement (component centres; rotation in degrees; "h" = height above the carrier top surface):

| Ref | Centre (x, y) | Rot | Side | h (mm) | Note |
|---|---|---|---|---|---|
| U1 Glyph | (27.5, 45.2) | 0 (USB at −x, antenna at +x) | top | module top 15.8; USB-C centre at 14.2 | socket rows at y = 35.03 and 55.37; 8.5 mm female socket + 2.5 mm male plastic = 11.0 to Glyph PCB underside |
| U2 MPU-6050 | (18.0, 17.0) | header row along x at top edge of module | top | 5.1 | module body x 7.5–28.5, y 9–25; solder flush (2.5 mm spacer) |
| U3 RTC | (44.0, 19.0) | 0 | top | 9.0 (with CR1220 holder) | |
| U4 microSD | (72.0, 19.0) | 0 | top | 6.1 | card slot facing −y (front) |
| J3 CT terminal | (89.0, 37.0) | wire entry +x | top | 10 | pins along y |
| J4 DS18B20 JST | (89.0, 49.0) | entry +x | top | 7 | |
| BZ1 | (70.0, 37.0) | 0 | top | 9.5 | |
| D1 LED | (68.0, 56.0) | 0 | top | top of lens at 19.4 (10.8 mm lead standoff, printed spacer tube) | under lid hole |
| SW1 clear column | (78.0, 47.0) | – | – | keep Ø12 column free above 5 mm | button hangs from lid |
| J8 OLED pads | row x 76.2–83.8 at y 57.0 | 0 | top | 0 (wires) | |
| J9 mic pads | row x 64.5–77.2 at y 61.5 | 0 | top | 0 | |
| J6 button pads | (84.0, 42.0) | 90 | top | 0 | |
| J7 I2C pads | column x 3.5, y 13–20.6 | 90 | top | 0 | |
| J10 UART pads | column x 3.5, y 24–29 | 90 | top | 0 | |
| J5 LiPo JST | inside x 20–38, y 39–51 | opening −y | **bottom** | 6 below | under Glyph |
| R/C/Q/D SMD | under U1 between socket rows (x 8–38, y 38–52), plus C3 by BZ1, C4 by U2, C6 by U4, C5 by J9 | – | top | ≤ 2 | |
| R3 burden (axial) | (80.0, 30.5) | 0 | top | 3 | close to J3 |

All THT leads trimmed to ≤ 1.5 mm on the bottom (the LiPo lies under the board).

### 2.7 Enclosure contract (enclosure frame = PCB frame; z = 0 at bottom of the puck)

| Item | Value |
|---|---|
| Inner cavity | x −1.0 … 95.0, y −1.0 … 65.0 (1.0 mm clearance around the PCB) |
| Wall | 2.4 mm; outer x −3.4 … 97.4, y −3.4 … 67.4 → **100.8 × 70.8 mm**, vertical corner radius 6 |
| Floor | 4.0 mm (z 0–4) |
| PCB | bottom at z 14.0, top at z 15.6 (floor posts Ø7 × 10 mm at the H1–H4 xy, with M3 heat insert Ø4.0 × 5.5 deep at the top) |
| Under-PCB gap | z 4–14: LiPo pocket 52 × 36 × 1 mm-deep locator in the floor, centred (47, 20), LiPo held by foam tape |
| Lid | 2.4 mm plate, inner face at z 33.6, top at z 36.0, with a 3 mm locating lip inside the walls. **Total height 36.0 mm** |
| Lid bosses | Ø7 hollow (Ø3.4 bore) hanging from the lid to z 15.6 (clamp the PCB) at the H1–H4 xy; Ø6 × 2 counterbore on the lid top |
| Fasteners | 4 × M3 × 25 (GEH008) through lid boss → PCB hole → heat insert in the floor post |
| Magnets (puck) | 4 × N35 Ø10 (GEH028), pockets Ø10.3 × (t + 0.2), open from the bottom, at (10, 10), (84, 10), (10, 54), (84, 54); glued with Anabond 202. Parameter `mag_t` default 3.0 (measure) |
| USB-C notch | left wall, centre y 45.2, U-notch 13.0 wide from z 26.0 to the top of the wall |
| CT cable hole | right wall, Ø6.0 at (y 37, z 21), inner cable-tie anchor bar |
| Probe cable hole | right wall, Ø5.0 at (y 49, z 20) |
| OLED window | lid, 26 × 15 mm, centred (44, 19) (`oled_win_dx/dy` parameters); 4 × M2 heat-insert bosses (GEH002) on the lid underside on the OLED hole pattern (param default 23.3 × 23.8, measure); OLED front at z 33.6 − 0.5 |
| Mic port | lid, Ø1.5 at (20, 15); inside Ø8 × 0.6 counterbore for a tape gasket; mic module glued (epoxy at its edge, not over the port) |
| Buzzer hole | lid, Ø3.0 at (70, 37) |
| LED hole | lid, Ø5.2 at (68, 56) |
| Button hole | lid, Ø7.0 at (78, 47) (`btn_d` parameter, measure) |
| Label | lid emboss "machine ECG", 0.6 mm |
| Material / print | PLA, 0.2 mm layers, 3 walls, 20 % gyroid infill; base printed floor-down, lid top-down |
| Fan mount plate | 80 × 60 footprint, 4 mm at the thinnest; underside concave cylindrical saddle R = 55 mm (`fan_r`), axis along the plate x; 4 magnet pockets mirroring the puck magnet xy (offset so the plate is centred under the puck); 2 cable-tie slots 3 × 6 mm at each short end; top face 0.5 mm recessed locator for the puck footprint |

### 2.8 Algorithm / feature contract (simulation = firmware reference)

**Acquisition**

| Channel | Rate | Frame | Per 10 s window |
|---|---|---|---|
| MPU-6050 accel x/y/z | 1000 Hz (SMPLRT_DIV 0, DLPF_CFG 0 = 260 Hz BW), ±4 g; FIFO read every 50 ms | 1024 pts, Hann, 50 % overlap (Welch) | all frames |
| MPU-6050 die temp | 1 read per window | – | – |
| ICS-43434 | 16 kHz, 24-bit | 1024 pts Hann | 32 frames spread over the window (CPU budget) |
| CT (IO6) + VMID (IO7) | ADC1 continuous, 8 kHz total = 4 kHz per channel, 12-bit, ATTEN 12 dB (≈0–3.1 V) | 4096 pts (1.024 s), Hann | 4 frames |
| DS18B20 | 12-bit, 1 conversion per window (async, 750 ms) | – | – |

Simulation shortcut (allowed): raw snippets per window of 2.048 s vibration, 0.512 s audio and 1.024 s current. Feature code is identical; only the frame counts differ.

**Features (exact names, order, units). `features.py` defines them and firmware must match.**

| # | Name | Unit | Definition |
|---|---|---|---|
| 1 | `vib_rms_g` | g | sqrt(sum over axes of var(a_axis − mean)) |
| 2 | `vib_peak_g` | g | max over window of \|AC vector magnitude\| |
| 3 | `vib_crest` | – | vib_peak_g / vib_rms_g |
| 4 | `vib_kurt` | – | excess-free kurtosis (Pearson, normal = 3) of the axis with the largest AC RMS |
| 5 | `rot_hz` | Hz | frequency of the max of the summed-axis PSD in 10–30 Hz, parabolic interpolation (**context only, not scored**) |
| 6 | `vib_1x_g` | g | sqrt(sum of PSD·df over rot_hz ± 1.5 Hz), all axes |
| 7 | `vib_2x_g` | g | same at 2·rot_hz |
| 8 | `vib_hf_g` | g | sqrt(PSD band power 120–450 Hz) |
| 9 | `snd_rms_dbfs` | dBFS | 20·log10(rms/FS) |
| 10 | `snd_lo_db` | dBFS | band 50–300 Hz |
| 11 | `snd_mid_db` | dBFS | band 300–2000 Hz |
| 12 | `snd_hi_db` | dBFS | band 2000–8000 Hz |
| 13 | `snd_centroid_hz` | Hz | spectral centroid 50–8000 Hz |
| 14 | `snd_bpf_db` | dBFS | band power at N_BLADES·rot_hz ± 2 Hz (N_BLADES = 3, config) |
| 15 | `cur_rms_a` | A | rms(CT_ADC − mean)·(2000 / 2200 Ω) after counts→V |
| 16 | `cur_thd` | – | sqrt(H3² + H5² + H7²) / H1 (50 Hz harmonic bins ±1 bin) |
| 17 | `cur_crest` | – | peak/rms of current |
| 18 | `temp_motor_c` | °C | DS18B20 |
| 19 | `temp_rise_c` | °C | temp_motor_c − MPU die temperature |

**Detector parameters**

| Parameter | Production | Demo (`--demo`) |
|---|---|---|
| WIN_S | 10 s | 10 s |
| LEARN_WINDOWS | 25,920 (72 h) | 180 (30 min) |
| Exact-buffer stage | first 360 windows in RAM → exact median m0 and MAD s0 | first 60 |
| Histogram stage | 512 bins per feature over [m0 − 12·s0, m0 + 12·s0], clipped at the ends; median = 50 % CDF; MAD = smallest r with CDF(m + r) − CDF(m − r) ≥ 0.5 | same |
| Scale | s_i = max(1.4826·MAD_i, floor_i). Floors: vib_* 0.002 g; snd_* 0.5 dB; snd_centroid 20 Hz; cur_rms 0.005 A; cur_thd 0.005; crest/kurt 0.05·\|m\|; temp 0.2 °C | same |
| z_i | (x_i − m_i)/s_i (scored features = all except `rot_hz`) | same |
| IDLE gate | cur_rms < 0.03 A AND vib_rms < 0.005 g → window skipped, state IDLE (vib only if no current sensor) | same |
| ALERT | any \|z_i\| > Z_ALERT = 6.0 in ≥ 3 of the last 4 windows | same |
| ALERT clear | 6 consecutive windows with all \|z\| < 4 | same |
| EWMA | e_i ← λ·z_i + (1 − λ)·e_i, λ = 1 − exp(−1/TAU), TAU = 360 windows (1 h) | TAU = 30 |
| Slope | every SLOPE_EVERY = 60 windows (10 min), push e_i into a ring of 36 (6 h); OLS slope b_i (z/h) and t-stat | SLOPE_EVERY = 6, ring 36 |
| DRIFT | for any i: \|e_i\| ≥ 3.0 on 3 consecutive slope samples, OR (\|e_i\| ≥ 2.0 AND sign(b_i) = sign(e_i) AND t ≥ 3 AND TTL_i ≤ 72 h) | TTL ≤ 2 h |
| TTL | (6·sign(e_i) − e_i)/b_i hours; report min over features | same |
| Health | Zr = sqrt(mean of the 3 largest z_i²), median over the last 6 windows; H = round(100 / (1 + (Zr/4)²)) | same |
| State priority | LEARNING > ALERT > DRIFT > OK (IDLE overlays) | same |
| Mode change | \|rot_hz − m_rot\| > 1.5 Hz for 6 windows → banner "SPEED CHANGED – hold button to relearn" (not counted as a fault) | same |
| Button | short press = next screen; hold 3 s = relearn (clear baseline → LEARNING) | same |
| Attribution | top-\|z\| feature → hint: vib_1x→"imbalance", vib_2x/vib_kurt/vib_crest→"looseness", vib_hf/snd_hi→"bearing/rub", cur_rms/cur_thd→"load/electrical", temp_*→"overheating/airflow", snd_lo/mid/bpf→"airflow/blade" | same |

**SD log contract:** `/log/YYYYMMDD.csv` with columns `ts_iso, state, health, top_feature, ttl_h,` + the 19 features + 18 z-values (`z_<name>`). Every hour, `/raw/YYYYMMDD_HH_vib.bin` (2 s int16 x/y/z) and `/raw/YYYYMMDD_HH_mic.wav` (1 s, 16 kHz, 16-bit).

---

## 3. BOM (shop parts; S1 verifies against datasheets and fills the CSV)

| # | Item | Shop code | Qty | Rs each | Rs | Key datasheet facts | Datasheet URL |
|---|---|---|---|---|---|---|---|
| 1 | Glyph ESP32-S3 dev board | HH4-GD004 | 1 | 899 | 899 | ESP32-S3-MINI-1-N8, 3.3 V logic, LDO 900 mA peak, LiPo charger, 51.3 × 23.4 mm, strapping IO0/3/45/46 | espressif.com/sites/default/files/documentation/esp32-s3-mini-1_mini-1u_datasheet_en.pdf ; esp32-s3_datasheet_en.pdf ; learn.pcbcupid.com |
| 2 | MPU-6050 (GY-521) | GES013 | 1 | 299 | 299 | VDD 2.375–3.46 V (module LDO accepts 3.3–5 V), I2C 0x68/0x69, accel ±2–16 g, ODR ≤ 1 kHz, DLPF ≤ 260 Hz, 1024 B FIFO, noise 400 µg/√Hz | invensense.tdk.com/wp-content/uploads/2015/02/MPU-6000-Datasheet1.pdf (+ Register-Map1.pdf) |
| 3 | ICS-43434 I2S mic G-Sense | HH4-GS001 | 1 | 499 | 499 | VDD 1.65–3.63 V, −26 dBFS, SNR 65 dBA, AOP 120 dB SPL, 60 Hz–20 kHz, SCK 0.4–3.3 MHz, SD 100 k pull-down, bottom port, EOL | invensense.tdk.com DS-000069 v1.2 |
| 4 | DS18B20 waterproof probe | GES022 | 1 | 249 | 249 | 3.0–5.5 V, ±0.5 °C (−10…85 °C), 12-bit 750 ms, 1-Wire, 4.7 k pull-up | analog.com/media/en/technical-documentation/data-sheets/DS18B20.pdf |
| 5 | Current-sensor budget slot | GES026 | 1 | 199 | 199 | placeholder → buy SCT-013-000 outside | cdn.sparkfun.com/assets/d/0/e/9/9/SCT-013-000-2.pdf |
| 6 | MicroSD G-MOD | HH4-GM003 | 1 | 120 | 120 | 3.3 V, SPI/SDIO | learn.pcbcupid.com (G-MOD SD) |
| 7 | MCP79412 RTC G-MOD | HH4-GM008 | 1 | 299 | 299 | 1.8–5.5 V, I2C 0x6F + EEPROM 0x57, battery switchover, unique ID | ww1.microchip.com/downloads/en/DeviceDoc/22266D.pdf |
| 8 | 0.96" OLED | GED011 | 1 | 299 | 299 | SSD1306 128×64, I2C 0x3C, 3.3–5 V, ≈ 10–25 mA | cdn-shop.adafruit.com/datasheets/SSD1306.pdf |
| 9 | Buzzer | GEID005 | 1 | 19 | 19 | 12 mm, active or passive (driven by 2.7 kHz PWM, works with both) | verify at purchase |
| 10 | Tri-colour RGB LED CC | GEID007 | 1 | 6 | 6 | | |
| 11 | Round push button | Switches | 1 | 19 | 19 | panel mount, measure hole size | |
| 12 | N35 magnet Ø10 | GEH028 | 8 | 39 | 312 | 4 in the puck, 4 in the mount plate | |
| 13 | 600 mAh LiPo | Power | 1 | 299 | 299 | 3.7 V; check the connector and polarity | |
| 14 | 2-pin JST male | GEC011 | 1 | 14 | 14 | LiPo mate (verify the series) | |
| 15 | 3-pin right-angle JST | GEC029 | 1 | 14 | 14 | J4 | |
| 16 | Female 3-pin JST cable | GEC020 | 1 | 49 | 49 | spliced to the DS18B20 | |
| 17 | 2-pin screw terminal 5.08 | Connectors | 1 | 29 | 29 | J3 | |
| 18 | Female header strip | GEC024 | 2 | 24 | 48 | Glyph sockets 1×16 + 1×12 | |
| 19 | Male header strip | GEC025 | 3 | 24 | 72 | Glyph pins, U2, U3, U4 | |
| 20 | Right-angle male header | GEC033 | 1 | 24 | 24 | mic module | |
| 21 | F-F jumper wires | GEC023 | 1 | 59 | 59 | lid wiring (cut and solder) | |
| 22 | 10 k 0805 ×10 | GEE011 | 1 | 19 | 19 | R1 R2 R4 R5 R13 R16 | |
| 23 | 100 k 0805 ×10 | GEE017 | 1 | 19 | 19 | R7 R8 | |
| 24 | 4.7 k 0805 ×10 | GEE013 | 1 | 19 | 19 | R6 (+R14/R15 spare) | |
| 25 | 470 Ω 0805 ×10 | GEE016 | 1 | 19 | 19 | R9 R10 R11a R11b | |
| 26 | 2.2 k THT ×10 | GEE042 | 1 | 20 | 20 | R3 burden | |
| 27 | 10 µF SMD ×5 | GEE037 | 1 | 21 | 21 | C1 C4 C6 | |
| 28 | 1 µF SMD ×5 | GEE036 | 1 | 21 | 21 | C2 C5 | |
| 29 | 47 µF SMD ×5 | GEE041 | 1 | 21 | 21 | C3 | |
| 30 | SI2302 ×5 | GEE020 | 1 | 49 | 49 | Q1: Vgs(th) ≤ 1.2 V, RDS(on) rated at 2.5 V | vishay.com si2302 datasheet (S1 confirms the maker) |
| 31 | M7 diode ×5 | GEE019 | 1 | 6 | 6 | D2 (1 A, 1000 V, SMA) | |
| 32 | M3 screw 25 mm | GEH008 | 4 | 10 | 40 | lid/PCB/floor stack | |
| 33 | M3 brass heat insert | GEH005 | 4 | 6 | 24 | floor posts | |
| 34 | M2 brass heat insert | GEH002 | 4 | 6 | 24 | OLED bosses | |
| 35 | M2 × 6 screw | GEH015 | 4 | 6 | 24 | OLED | |
| 36 | Anabond 202 | GEH040 | 1 | 99 | 99 | magnets | |
| 37 | G-Seal epoxy | GEH039 | 1 | 99 | 99 | mount plate → fan, mic | |
| 38 | Cable ties ×10 | GEH033 | 10 | 5 | 50 | backup strap, strain relief | |
| 39 | Insulation tape | GEH049 | 1 | 49 | 49 | probe fixing, CT pigtail | |
| 40 | Breadboard (day-1 logger before the PCB arrives) | GEH001 | 1 | 129 | 129 | | |
| | **Shop total** | | | | **4,579** | budget 5,000 → Rs 421 spare (S1 recomputes exactly) | |

**Outside parts (flagged, not shop):**

| Item | Est. Rs | Why unavoidable |
|---|---|---|
| Table fan (demo machine) | 1,200–2,000 | not in the shop |
| SCT-013-000 split-core CT | 350–450 | the shop "Current Sensor" is a placeholder (Rs 199 covered by GES026) |
| CT "pigtail": 1 m extension (3-pin plug + socket), with the live conductor separately accessible, **made by a qualified person** | 150 | a CT must enclose one conductor only |
| CR1220 coin cell for the RTC (optional) | 30 | the shop lists CR2301 only |
| microSD card ≥ 4 GB | team-owned | not in the shop |
| 5 V USB charger + USB-C data cable | team-owned | programming and power |
| Fallback only: INA219 module + 12 V DC fan (and GEP019 12 V adapter, Rs 299, shop) | 150 + 400 | safe DC demo if mains CT is disallowed |

---

## 4. Budgets

| Budget | Cap (Rs) | Planned (Rs) | Basis |
|---|---|---|---|
| Components (shop) | 5,000 | 4,579 | §3 |
| PCB fabrication | 2,000 | 1,200 (5 pcs 94 × 64 2-layer ≈ 600–1,000 + GST/shipping) | zbotic 2026 India survey (Rs 300–800 for 100 × 100, 5 pcs); confirm on upload |
| Workshop (3D print) | 2,000 (user cap; the shop states 3,000 shared) | ≈ 1,000 | base ≈ 45 g + lid ≈ 18 g + plate ≈ 22 g = 85 g (S3 computes from STL volume × 1.24 g/cm³ × 1.1). Assume Rs 8/g + Rs 150 setup per job → ≈ Rs 830, rest = one reprint reserve |
| Outside parts | n/a | ≈ 2,000–2,600 | flagged above |

---

## 5. Workstreams

Order and dependencies:

```
S1 BOM/datasheets ─┐
S2 Schematic+PCB ──┼─(images, gerbers)──────────┐
S3 CAD ───────────┤(uses §2.6/§2.7; optional PCB STL from S2 at end)
S4 Simulation ────┤(uses §2.8)                   ├──► S6 Final report
S5 Screen+rubric ─┘(uses S4 results.json if present, else marks TBD)
S7 Firmware (optional, parallel; uses §2.1, §2.8 and sim/features.py once S4 has it)
```

S1–S5 and S7 start now in parallel. **S2 has priority**: Gerbers must be ready by 17 Dec 12:00 so the PCB can still arrive. S6 starts when S1–S5 have written their acceptance files. Every stream writes `docs/logs/S<n>.md` (what was done, deviations, open issues) and never edits another stream's folder.

### S1 — Datasheet review, BOM and budget
- **Goal:** verify each chosen part against its datasheet and the catalog; produce the BOM and budget files.
- **Inputs:** §2, §3, §4; `/Users/admin/PCBCupid_HH4/shop_catalog.md`; datasheet URLs in §3 (download to `docs/datasheets/` and extract with `pdftotext -layout`); `docs/ref/ics43434_datasheet.txt`.
- **Outputs:** `docs/bom.csv` (columns: ref, item, shop_code, qty, unit_rs, total_rs, supply_v, interface, address_or_pins, key_limits, datasheet_url, outside_part[y/n]), `docs/budget.csv` (4 rows as §4 + totals), `docs/datasheet_review.md` (one section per part: voltages, interface, pin functions, limits, how our design respects them, with citations; plus the I2C address table, pull-up analysis and power budget cross-check), `docs/logs/S1.md`.
- **Must check explicitly:** the MPU-6050 DLPF/ODR table; GY-521 pull-up values; ICS-43434 fs range and LR behaviour; the DS18B20 pull-up; MCP79412 addresses; SSD1306 address; the ESP32-S3 ADC1 channel mapping (IO6 = ADC1_CH5, IO7 = ADC1_CH6) and the 12 dB attenuation range; strapping pins; the SI2302 Vgs(th) at 3.3 V; the SCT-013-000 ratio and internal clamp; INA219 range (fallback).
- **Acceptance:** every catalog code exists in `shop_catalog.md` with a matching price; the shop total is ≤ 5,000; each outside part has `outside_part=y` and a reason; no datasheet contradiction is left unresolved (if found, write it in the log and flag it to S2).

### S2 — Schematic, PCB, Gerbers, renders, ERC/DRC
- **Goal:** a KiCad 10 project that implements §2.1–§2.6 exactly, is ERC/DRC clean, and has fab outputs and images.
- **Tools:** `KCLI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`; `KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3` (pcbnew API); stock libs in `SharedSupport`; PCBCupid libs in `hardware/lib/pcbcupid/`.
- **Method (scripted, reproducible):**
  1. `hardware/lib/`: create `machine_ecg.kicad_sym` (copy the PCBCupid symbols plus generic symbols for the GY-521 1×8 and pad headers), `machine_ecg.pretty/` (PCBCupid footprints + a GY-521 1×8 footprint), and `sym-lib-table`/`fp-lib-table` in the project.
  2. `hardware/scripts/gen_sch.py`: write `hardware/schematic/machine_ecg.kicad_sch` as s-expressions. Use the **label-based style**: each symbol pin gets a 2.54 mm wire stub ending in a local label with the net name from §2.4. Add power symbols and PWR_FLAG on +3V3, GND and VBAT. Group the sheet into titled blocks (MCU, Sensors, Current front end, Storage/RTC, UI, Connectors) with text notes for the CT safety warning and the antenna keep-out. A one-sheet A3 is fine.
  3. `$KCLI sch erc --severity-all --format json -o hardware/schematic/erc.json`: 0 errors. Document any remaining warnings.
  4. `$KCLI sch export netlist --format kicadsexpr` → `hardware/schematic/machine_ecg.net`.
  5. `hardware/scripts/gen_pcb.py` (run with `$KPY`): new board; Edge.Cuts per §2.6; load footprints, set refs/values, place per the §2.6 table; assign nets from the netlist; rule-area K1 (keep-out tracks, vias, pours, footprints); GND zones on F.Cu and B.Cu; net classes (Power 0.6 mm); silkscreen title "machine_ecg v1 — PCB Cupid HH4.0 — 2026", connector labels, "CT: NEVER connect mains here — clamp only", LiPo polarity. Save `hardware/pcb/machine_ecg.kicad_pcb` and `machine_ecg.kicad_pro`.
  6. Routing: if Java + Freerouting are present, `pcbnew.ExportSpecctraDSN` → `java -jar freerouting.jar -de x.dsn -do x.ses -mp 30` → `pcbnew.ImportSpecctraSES`. Otherwise write `hardware/scripts/route.py`: a 0.25 mm grid A* router, F.Cu preferring horizontal and B.Cu vertical, vias at layer changes, routing power nets first. Then refill zones (`pcbnew.ZONE_FILLER`).
  7. `$KCLI pcb drc --schematic-parity --severity-all --format json -o hardware/pcb/drc.json`: 0 errors, 0 unconnected, parity OK.
  8. Fab outputs: `$KCLI pcb export gerbers` (F/B.Cu, F/B.Mask, F/B.SilkS, F/B.Paste, Edge.Cuts) + `pcb export drill` (Excellon, PTH/NPTH separate) → zip to `hardware/pcb/fab/machine_ecg_gerbers_v1.zip`; `pcb export pos`; `sch export bom` → `hardware/pcb/fab/bom_kicad.csv`.
  9. 3D/CAD: `pcb export step` → `hardware/pcb/machine_ecg.step`; `pcb export stl` → `hardware/pcb/machine_ecg.stl` (for S3). Use 3D models: KiCad stock for headers, terminal, JST, LED and buzzer; the Glyph model from github.com/pcbcupid/pcbcupid-hardware-libraries `pcbcupid_3dmodels/glyph-s3_h.wrl` (download to `hardware/lib/3d/`); simple box models for GY-521/G-MOD if none exist (generate a VRML box in a script).
  10. Images to `images/`: `schematic.pdf` + `schematic.png` (`sch export pdf`, then `sips -s format png`), `pcb_top.png`, `pcb_bottom.png`, `pcb_iso.png` (`pcb render --quality high --rotate '-40,0,30' --perspective --floor`), `pcb_layout_top.svg/png` (`pcb export svg` F.Cu, F.SilkS, Edge.Cuts), `pcb_layout_bottom.png`.
- **Outputs:** everything above + `hardware/README_fab.txt` (fab parameters: 2 layers, 1.6 mm, 1 oz, HASL, green, 94 × 64 mm, qty 5, min track 0.25 mm, min drill 0.3 mm) + `docs/logs/S2.md` (ERC/DRC summaries, any placement nudges).
- **Acceptance:** ERC 0 errors; DRC 0 errors, 0 unconnected, schematic parity clean; the netlist matches §2.4 (a script `hardware/scripts/check_netlist.py` asserts each pin→net from a table literal of §2.4 and the §2.1 conflict rules: no duplicate GPIO, no strapping pins, analog on ADC1); nothing in K1; outline exactly 94 × 64; Gerber zip present; the renders open and are non-empty.

### S3 — Enclosure, mount plate, fan rig CAD and renders
- **Goal:** parametric CAD of the puck (base, lid), mount plate and a simplified table fan; printable STLs; renders that show the puck, exploded view, section and mounting on the fan.
- **Tool:** OpenSCAD (`openscad -o out.png --imgsize=1600,1200 --camera=... --colorscheme=Tomorrow --render`). Fallback: CadQuery venv.
- **Inputs:** §2.6 (PCB placement and heights) and §2.7 (all enclosure numbers); optionally `hardware/pcb/machine_ecg.stl` from S2 (if missing, model the board and modules as coloured boxes from §2.6: Glyph 51.3 × 23.4 × (11 + 1.6 + 3.2), GY-521 21 × 16 × 5, G-MODs 26 × 23.4 × 6–9, OLED 27 × 27 × 4, mic 18 × 14 × 4, LiPo 48 × 30 × 6).
- **Files:** `cad/params.scad` (every number in §2.7, named), `cad/puck_base.scad`, `cad/puck_lid.scad`, `cad/mount_plate.scad`, `cad/pcb_proxy.scad`, `cad/fan_model.scad` (base disc Ø220 × 30; pole Ø25 × 250; motor housing cylinder Ø110 × 120 with its axis horizontal; rear cap; grille ring Ø400 with 24 spokes; 3 blades; power cord to the base), `cad/assembly.scad` (puck on the mount plate on top of the motor housing side, the DS18B20 probe taped on the housing, the cable to the puck, the CT clamped on the pigtail near the fan base).
- **Outputs:** `cad/out/puck_base.stl`, `puck_lid.stl`, `mount_plate.stl`; `cad/out/mount_plate_outline.dxf` (2D projection, for documentation); `cad/out/print_estimate.json` (volume, mass, est. cost per §4 formula); images `images/cad_puck_iso.png`, `cad_puck_top.png` (shows the OLED window, LED, button and mic port), `cad_puck_exploded.png` (lid / OLED / mic / PCB + modules / LiPo / base / magnets / mount plate, with leader-free coloured parts), `cad_puck_section.png` (cut at y = 45.2 through the USB-C), `cad_mount_plate.png`, `rig_fan_assembly.png` (whole fan with the puck, probe and CT), `rig_fan_closeup.png`.
- **Checks to automate** (`cad/check_fit.py` or OpenSCAD asserts): the PCB plus 1 mm clearance fits the cavity; every component height + z_pcb_top < lid inner z (33.6) with the OLED and mic volumes subtracted; magnet pockets don't intersect the floor posts; the USB-C notch centre z equals 15.6 + 14.2 = 29.8 ± 0.5; the button column is clear.
- **Acceptance:** 3 STLs are manifold (OpenSCAD CGAL render without warnings); all 8 images exist at ≥ 1600 px wide; print mass is ≤ 110 g and the cost estimate is ≤ Rs 2,000; `docs/logs/S3.md` lists the parameters a human must measure on real parts (magnet thickness, OLED hole pattern, button diameter, fan housing radius).

### S4 — Simulation (signals → features → detector → alerts) + circuit sims
- **Goal:** prove the §2.8 pipeline on realistic synthetic fan data with injected faults and nuisances; quantify detection latency, false alarms and lead time versus a fixed-threshold baseline; sanity-simulate the CT front end, buzzer driver and power budget.
- **Tools:** python3 (numpy, scipy, matplotlib, pandas). ngspice CLI (or the libngspice ctypes fallback).
- **Files:**
  - `sim/fan_model.py`: raw signal generator per window (rates in §2.8). Healthy model: rot_hz 20.0 with an OU wander σ = 0.1 Hz; vibration 1× 0.020 g, 2× 0.004 g, 3× (blade) 0.006 g, 100 Hz magnetic 0.003 g, MPU noise 400 µg/√Hz × √260 Hz ≈ 6.5 mg rms per axis, 5 % lognormal amplitude jitter per window, gravity 1 g on z (removed). Sound: pink airflow noise 60 dB SPL, blade-pass tone at 3·rot_hz 55 dB, 100 Hz hum 45 dB, mic self-noise 29 dBA; dBFS = dB SPL − 120. Current: 0.25 A rms at 50 Hz, H3 5 %, H5 2 %, H7 1 %, mains ±3 % slow random walk; ADC model: VMID 1.65 V, ratio 2000, burden 2.2 kΩ, 12-bit over 0–3.1 V, 2 LSB rms noise, clipping. Temperature: ambient 28 ± 3 °C diurnal sine; motor = ambient + 15 °C (first-order, τ 30 min after power-on); board = ambient + 4 °C; DS18B20 quantisation 0.0625 °C. Nuisances in all runs: 5 acoustic events/h (70–80 dB, 1–5 s), 2 puck taps/day (one-window vib spike), 1 brief power-off per day (IDLE gate).
  - `sim/features.py`: **the reference implementation of the 19 features** (exact names and order of §2.8; pure numpy, frame-based so it is portable to C).
  - `sim/detector.py`: histogram baseline, z, ALERT persistence, EWMA, slope/TTL, health, state machine, attribution; config dataclass with the production and demo parameter sets.
  - `sim/run_scenarios.py`: timeline = 72 h learning + 48 h healthy holdout (false-alarm measurement). Then 6 fault scenarios forked from the learned state, each 36 h with 6 h healthy before onset:
    F1 imbalance: 1× amplitude ramps +150 % over 24 h, then a +100 % step at 30 h (tape added);
    F2 blocked airflow: step at 6 h, current +8 % (two-sided: also run −8 %), temp_rise +6 °C with τ = 40 min;
    F3 looseness: over 12 h, 2×…6× harmonics × 4, impacts at 1× (half-sine 3 ms, 0.05 g), mic 2–8 kHz +6 dB;
    F4 jolt: 30 s event at 6 h, current +50 %, broadband vib 0.1 g;
    F5 bearing wear: exponential over 30 h, vib 120–450 Hz rms 0 → 0.010 g + bursts at 3.5·rot_hz (kurtosis up), snd_hi +10 dB;
    N1 speed change 20 → 23 Hz at 6 h (must give the "SPEED CHANGED" banner, not ALERT).
    Also a demo-config run (30 min learn, then F1 step) to validate the stage replay. `--fast` flag: 1 window/min for quick iteration; the final results use full 10 s windows (target runtime ≤ 20 min, vectorised).
  - Fixed-threshold comparator: alarm if vib_rms_g > 0.05, cur_rms_a > 0.35, temp_motor_c > 50, or snd_rms_dbfs > −30.
  - `sim/spice/ct_frontend.cir`: CT as a current source I = I_primary/2000 (50 Hz, 0.1/0.3/0.9/1.2 A rms) into R3 2.2 k to VMID (R1/R2 10 k, C1 10 µ + C2 1 µ); R4 10 k into the ADC (model 5 pF plus clamp diodes to 0/3.3 V); 7.5 V zener clamp across the CT for an open-burden test. Transient 0–0.5 s from power-on. `sim/spice/buzzer.cir`: 3.3 V, buzzer as 42 Ω + 3 mH (passive) / 110 Ω (active), SI2302 as a level-1 NMOS (Vto 0.8 V, Kp chosen to give RDS(on) ≈ 60 mΩ at 2.5 V), gate via 470 Ω with a 100 k pull-down, M7 flyback, 2.7 kHz PWM. `sim/spice/run_spice.py` runs them (CLI or ctypes) and plots.
  - `sim/power_budget.py`: table §2.5 → bar chart + LiPo runtime.
- **Outputs:** `sim/out/results.json` (per scenario: first DRIFT time, first ALERT time, lead time = ALERT/limit time − DRIFT time, max TTL accuracy, false alarms per day in the holdout for ours vs the fixed threshold, top attributed feature), `sim/out/golden_vectors.json` (5 raw snippets + expected 19 features, for S7 unit tests), images (written to `images/`): `sim_timeline_F1.png` … `sim_timeline_F5.png`, `sim_timeline_N1.png`, `sim_holdout_health.png`, `sim_spectra.png` (healthy vs each fault: vib PSD, mic PSD, current spectrum), `sim_detection_summary.png` (latency/lead-time bars, ours vs fixed), `sim_false_alarms.png`, `sim_baseline_hist.png` (histogram-median vs exact median agreement), `spice_ct_frontend.png`, `spice_vmid_startup.png`, `spice_buzzer.png`, `power_budget.png`. Plot style: one consistent palette, labelled axes with units, state ribbons coloured LEARNING grey / OK green / DRIFT amber / ALERT red.
- **Acceptance (report honestly even if not met; do not tune to the test):** the holdout has 0 ALERTs and ≤ 1 DRIFT per 48 h; F1 step and F4 ALERT within ≤ 60 s; F1 ramp and F5 DRIFT before any feature's EWMA reaches 6 (positive lead time); F2 is detected (DRIFT or ALERT) within 2 h; N1 gives the banner and no fault ALERT; histogram median within 0.1·s of the exact median; the CT front end keeps the ADC within 0.15–3.10 V up to 0.9 A rms and clips above (as designed); the open-burden fault current into the GPIO is < 1 mA; VMID settles to 1 % in < 0.3 s; the buzzer MOSFET is fully on (Vds < 0.1 V at 30 mA). Thresholds may be tuned only on a separate tuning seed; final numbers come from a different seed (record both seeds).

### S5 — Screen feasibility + ranking rubric
- **Goal:** justify the display choice with numbers, and produce a scored, honest ranking of the project.
- **Inputs:** catalog; §1, §2, §11; `docs/ref/glyph_s3_lucid_pinout.png`; `sim/out/results.json` if it exists when finishing (else mark "Working" evidence as TBD for S6 to fill).
- **Outputs:** `docs/screen_feasibility.md`, a comparison table for the 0.96" OLED GED011, 16×2 LCD GED003, 16×2 I2C GED007, Glyph S3 Lucid GD008, 4-digit LED GED006, 1088AS matrix GED008 and WS2812 ring, with columns: price, interface/pins, extra GPIO, current mA, size vs the 100.8 × 70.8 lid, info density, readability, software effort and verdict. Then `docs/ranking.md` plus `docs/ranking.json` with the weighted rubric:

  | Criterion | Weight |
  |---|---|
  | Problem fit (4 modalities, baseline, degradation, early alerts, retrofit) | 25 |
  | Technical soundness / "does it work" evidence (sim + circuit checks) | 20 |
  | Feasibility in the remaining 3.5 days with shop parts | 20 |
  | Cost vs the budgets | 10 |
  | Non-invasive retrofit / install time | 10 |
  | Demo-ability and explainability | 10 |
  | Scalability to CNC/PCB machines | 5 |

  Score each 1–5 with a one-paragraph justification and the honest weaknesses. Compute the weighted total out of 100.
- **Acceptance:** the recommendation matches D7 or argues with numbers why not (escalate if it disagrees); every score cites evidence (a file path or datasheet).

### S6 — Final illustrated report
- **Goal:** one self-contained HTML report (images embedded as base64 so it works offline) that covers all 11 user requirements.
- **Starts after:** the S1–S5 acceptance files exist (S7 is optional).
- **Inputs:** everything in `docs/`, `images/`, `sim/out/results.json`, `hardware/pcb/drc.json`, `hardware/schematic/erc.json`, `cad/out/print_estimate.json`, `docs/ref/machine_ecg_report_v0.html` (reuse its narrative tone and "Say it like this" boxes).
- **Output:** `report/machine_ecg_report.html` + `report/build_report.py` (generator; reads the JSON/CSV and inlines the images).
- **Sections (in order):** 1 The idea; 2 How it works, with intuition (the signal → features → baseline → z → drift → health chain, with plain-language analogies and diagrams); 3 Hardware architecture + power tree + pin map; 4 Schematic (image + notes on pull-ups, strapping, ADC1, CT safety); 5 PCB (renders, layout, fab parameters, ERC/DRC results, fab cost); 6 Enclosure and rig (renders, exploded, section, fan assembly, print estimate); 7 BOM with datasheet facts + budget tables (components, PCB, workshop, outside parts); 8 Simulation (scenarios, plots, results table, comparison with the fixed threshold, honest caveats); 9 Circuit sims and power budget; 10 Screen decision; 11 Ranking rubric with scores and weaknesses; 12 Risks and what is not yet verified on hardware; 13 Build and demo plan (days 1–4, demo script); appendix: feature and parameter tables (§2.8).
- **Acceptance:** opens offline; no broken images; every number in the report traces to a source file (no invented results); the "not verified on hardware" box is present; file size ≤ 25 MB.

### S7 — Firmware (optional, parallel; logger first)
- **Goal:** (a) a day-1 **logger** sketch that runs on the breadboard rig today: reads all sensors per §2.1/§2.8 and writes the CSV per window to SD and serial, so real fan baseline data starts accumulating now; (b) the full firmware: features, detector, OLED UI (4 screens: state/health, top feature + hint, TTL, sensor live values), buzzer/LED and a Wi-Fi AP dashboard (`http://192.168.4.1`, SSID `machine-ecg`, JSON at `/api/state`).
- **Framework:** Arduino-ESP32 3.x. Libraries: Adafruit_SSD1306 + Adafruit_GFX, OneWire + DallasTemperature, ESP_I2S (core), SD (core), esp-dsp or arduinoFFT. MPU-6050 and MCP79412 via raw registers (no library). Board: `esp32:esp32:esp32s3`, USB CDC on boot.
- **Files:** `firmware/logger/logger.ino`, `firmware/machine_ecg/` (`config.h` with the §2.1 pins and the §2.8 parameters, `features.cpp` ported 1:1 from `sim/features.py`, `detector.cpp`, `ui.cpp`, `web.cpp`), `firmware/test/golden_test.cpp` (runs `sim/out/golden_vectors.json` on the host with g++ when available).
- **Acceptance:** compiles with arduino-cli if installed (otherwise a syntax-level host build of features/detector with `clang++`); host golden test passes within 1 % per feature. Nothing is claimed as hardware-verified.

---

## 6. Day plan (hackathon)

| When | What |
|---|---|
| 16 Dec (today) | Order/collect shop parts and outside parts (fan, SCT-013-000, pigtail). Breadboard logger (S7a) on the fan tonight, so the baseline starts. S1–S5 start. |
| 17 Dec 12:00 | S2 Gerbers uploaded (PCB). S3 STLs sent to the workshop. |
| 17–18 Dec | S4 results; S5 ranking; firmware detector on the breadboard rig; fault-injection sessions F1–F4 on the real fan (recorded to SD). |
| 18–19 Dec | PCB arrives → assemble, move the logger to the PCB in the puck; S6 report; rehearse the demo (live F1 tape step + replay of recorded drift). |

---

## 7. Mains safety (applies to every stream that touches current sensing)
- No mains conductor ever touches the PCB. The CT clamps around **one insulated conductor (live)** of a pigtail extension made and checked by a qualified person. Its sheath is opened only in a covered section, and the pigtail is labelled.
- The CT is clamped closed before mains is applied. The SCT-013-000 has internal clamp zeners (±7.5 V on an open burden), and the on-board burden R3 is always fitted.
- Guard on, oscillation off, unplug before touching the blades or the clamp. The fallback is a DC fan with an INA219.
- The report and the PCB silkscreen carry the warning text.

---

## 8. Risks and what cannot be verified without hardware (do not overclaim)

| Risk / unverified item | Impact | Mitigation |
|---|---|---|
| PCB fab turnaround (the upload portal was "not yet available" on 16 Dec) | the puck may run on the breadboard at demo time | Gerbers by 17 Dec noon; breadboard and perfboard fallback use the identical netlist |
| MPU-6050 noise (≈ 6.5 mg rms) is comparable to the fan's 1× (≈ 20 mg, assumed) | weak imbalance sensitivity | measure on day 1; the sim shows the effect; mic and current add redundancy |
| Real fan signal amplitudes, current direction under blocked airflow, temperature rise: all assumed | sim numbers ≠ reality | label sim plots "synthetic"; replace with day-1/2 measured values; the detector is two-sided |
| Glyph header pinout taken from the PCBCupid KiCad lib + pinout image (no physical check yet) | wrong pin = dead bus | before soldering, beep each Glyph pin to its silk label; S2 check script |
| OLED GED011 pin order / I2C vs 7-pin SPI variant unknown | OLED wiring | J8 wired by label; if SPI, use J10 pads (IO43 = DC, IO44 = CS) plus SPI_SCK/MOSI and tie RES to 3V3 through 10 k |
| Buzzer active vs passive unknown | sound | 2.7 kHz PWM drive works for both |
| LiPo connector series and polarity unknown | board damage | check polarity with a meter before plugging in; the J5 silk shows "+" |
| CR1220 not in the shop | RTC loses time on power-off | NTP when on Wi-Fi; buy a cell outside |
| Magnet-to-magnet mount stiffness at > 200 Hz unknown | vib_hf attenuation | the epoxied plate is rigid; compare a puck-on-plate vs hand-held tap test on day 2 |
| Baseline learned during abnormal operation | false "normal" | start from a known-good fan; hold the button to relearn after maintenance |
| Speed/load changes on real CNC machines | false alarms | the mode-change banner is a stopgap; the future fix is per-mode baselines keyed by rot_hz/current |
| ICS-43434 is EOL | long-term supply | pin-compatible T5848 G-Sense exists (PCBCupid) |
| Not verifiable now: ERC/DRC prove connectivity, not function; the sim proves the algorithm logic, not field accuracy; firmware timing (I2C FIFO + OLED + SD on one core) is untested | – | state these limits in the report |

---

## 9. Open questions (non-blocking; the defaults above apply)
1. Are outside parts allowed (fan, SCT-013-000, pigtail)? Default: yes, flagged. If no, use the DC fan + INA219 fallback; the INA219 is also outside, and in that case current sensing is dropped and the device runs on 3 modalities.
2. PCBCupid upload pricing and turnaround: confirm on the portal when it opens.
3. Workshop per-gram pricing: confirm with the workshop (SillyCuts).

---

## 10. Datasheet facts the design relies on (S1 re-verifies)
- ESP32-S3: strapping pins GPIO0/3/45/46; ADC2 unusable with Wi-Fi; ADC1 12-bit, 12 dB attenuation ≈ 0–3.1 V; GPIO 3.3 V, not 5 V tolerant.
- ICS-43434: VDD 1.65–3.63 V; SCK period 303–2500 ns; SD needs a 100 kΩ pull-down; L/R low = left; startup < 20 ms; standby when SCK < ~200 kHz.
- MPU-6050: DLPF_CFG = 0 gives accel BW 260 Hz at 1 kHz; FIFO 1024 B (at 6 B × 1 kHz, read every ≤ 150 ms; we read every 50 ms); AD0 sets 0x68/0x69.
- DS18B20: external power mode with a 4.7 k pull-up; 750 ms at 12 bit.
- SCT-013-000: 100 A : 50 mA (1:2000), no internal burden, internal clamp ≈ ±7.5 V. With a 2.2 kΩ burden: 0.25 A → 0.275 V rms (0.39 V pk, ≈ 480 LSB); full scale ±1.45 V around 1.65 V → 0.93 A rms.
- SI2302: logic-level N-MOSFET, Vgs(th) ≈ 0.65–1.2 V, RDS(on) specified at Vgs = 2.5 V.

## 11. Screen decision (detail for S5)
- **Chosen: 0.96" SSD1306 OLED (GED011, Rs 299).** It uses the existing I2C bus with 0 extra GPIO, takes about 12 mA, its 27 × 27 mm size fits the lid, it reads well indoors, and there are mature libraries. It fits within budget (it is already in the Rs 4,579 total).
- **Rejected: Glyph S3 Lucid (GD008, Rs 1,499).** It is pin- and footprint-identical to the Glyph S3 (verified by diffing the PCBCupid footprints), so it is electrically a drop-in. But its 0.91" 160 × 80 TFT is on the **rear** of the board (pinout image shows no display on the module side; docs say the rear holds the LCD). Socketed on our carrier, it would face the PCB. Using it would mean flipping the board (mirrored footprint) and redesigning the lid. It is also a smaller display, for +Rs 600 vs the Glyph S3 and +Rs 301 vs Glyph + OLED.
- **Rejected: 16×2 LCD (GED003/GED007).** It needs 5 V for good contrast, takes 80 × 36 mm (too big for the lid) and holds only 32 characters.
- Others (4-digit LED, LED matrix, WS2812 ring) cannot show the state + health + hint text.
