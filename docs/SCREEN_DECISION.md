# SCREEN_DECISION: which display for machine_ecg

Stream S5, 16 Dec 2026. Inputs: `/Users/admin/PCBCupid_HH4/shop_catalog.md`, `docs/BUILD_PLAN.md` (D7, section 11, GPIO map 2.1, power 2.5, enclosure 2.7), `docs/ref/glyph_s3_lucid_pinout.png`.
Mock image: `images/screens.png` (four states, 128x64 rendered 5x, script kept outside the repo in the scratchpad).

## 1. Recommendation

**Use the 0.96" SSD1306 OLED, GED011, Rs 299 (plan decision D7 stands).** No disagreement with the plan, so nothing is escalated.

Reasons in numbers:
- Cost: already inside the Rs 4,579 shop total (Rs 421 spare of Rs 5,000). The only dearer option that gives the same job, Glyph S3 Lucid, takes the total to Rs 4,880 (4,579 - 899 - 299 + 1,499), spare Rs 120.
- Pins: 0 extra GPIO. It joins I2C (IO4/IO5, address 0x3C) next to the MPU-6050 and the RTC. 17 of 20 exposed GPIOs are already used, and only IO43/IO44 (J10) are free, so any option needing 3 or more pins forces a PCB change.
- Content: 128x64 px = 21 characters x 8 rows at 6x8 px. That holds state, health score, top feature with z, a plain-language hint and a time-to-limit on one screen. No other cheap option can.
- Enclosure: module about 27 x 27 mm, lid window 26 x 15 mm (plan 2.7) with 4 x M2 bosses. No change to the 100.8 x 70.8 mm puck.
- Power: about 12 mA at 50 % lit pixels, 25 mA peak (plan 2.5). That is 7 % of the 165 mA average load.
- Effort: Adafruit_SSD1306 and Adafruit_GFX are already in the S7 library list.

## 2. Comparison of every display in the catalog

| Option (code, Rs) | Price vs budget | Pins / bus | Extra GPIO on our map | Power (typ.) | Fit in lid (100.8 x 70.8) | Readability | Firmware effort | Risk | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| **0.96" OLED SSD1306 (GED011, 299)** | in budget (already counted) | I2C 0x3C, shared bus, 4 wires | **0** | 12 mA (25 pk) | about 27 x 27 mm, 26 x 15 mm window | high contrast, indoors fine, 128x64 = 21x8 chars | low (library) | pin order and 0x3D vs 0x3C unknown (J8 wired by label, firmware scans); SPI 7-pin variant possible (plan section 8); OLED burn-in if a static screen stays on | **CHOSEN** |
| 16x2 LCD parallel (GED003, 149) | cheapest, -150 vs OLED | HD44780 4-bit: RS, E, D4-D7 = 6 pins | 6 (only 2 free: no) | about 20-30 mA with backlight (typical, not datasheet-checked) | about 80 x 36 mm, takes 45 % of the lid width, breaks the plan 2.7 layout | 32 characters, no graphics, needs 5 V for contrast (the carrier has only 3.3 V from the Glyph LDO, VBUS is test-pad only) | medium (level/contrast) | pin shortage and 5 V rail | rejected |
| 16x2 LCD + I2C backpack (GED007, 199) | +Rs 100 vs GED003, -Rs 100 vs OLED | I2C (PCF8574, usually 0x27) | 0 | about 25 mA with backlight (typical) | about 80 x 36 mm | 32 characters, 5 V contrast and 5 V I2C pull-ups would need a level shifter on a 3.3 V bus | low | 5 V logic on a 3.3 V I2C bus (MPU-6050 and RTC are 3.3 V devices), size | rejected |
| Glyph S3 Lucid (GD008, 1,499) | Rs +600 vs Glyph S3, +Rs 301 vs Glyph + OLED, spare drops to Rs 120 | internal LCD wiring, not on the header | unknown which ESP32-S3 GPIOs the LCD takes (not shown in the pinout image) | LCD backlight, not in the catalog | 0.91" TFT 160x80 is on the **rear** of the board (pinout image shows none on the module side, plan section 11) | colour, but 160x80 on a 0.91" panel is small and, socketed on our carrier, it would face the PCB | high (lid redesign, mirrored footprint, new pin map) | worst: invalidates the S2/S3 contracts one day before Gerbers | rejected |
| 4-digit LED (GED006, 199) | -Rs 100 vs OLED | likely a 2-wire TM1637-type (the listing does not say) | 2 (uses IO43, IO44, then J10 UART is lost) | about 20-40 mA (typical) | about 50 x 20 mm window | numeric only; cannot name a fault | low | no hint text, no state word | rejected as main display |
| 1088AS 8x8 dot matrix (GED008, 99) | cheap | raw 16-pin matrix, listing has no driver | 16 raw or a driver IC that is not in the catalog | 20-60 mA multiplexed (typical) | about 32 x 32 mm | one glyph at a time | high (scanning, fonts) | needs a driver | rejected |
| Large 7-seg (GED009, 99) / small 7-seg (GED010, 19) | cheap | raw segments, no driver | 8+ | typical 10-20 mA per digit | varies | digits only | high | needs a driver | rejected |
| WS2812B 16-LED ring (LEDs, 199) | +Rs 200 | 1-wire data, 5 V part driven from 3.3 V (marginal) | 1 (IO43) | about 1 mA idle per LED, up to 60 mA each at full white (typical; keep at 10 %) | Ø about 45-50 mm, fits but needs a bigger lid opening | colour only: green / amber / red, no numbers | low | 3.3 V data to a 5 V LED and no 5 V rail (VBUS is test-pad only) | rejected as the display; **possible add-on**, see below |
| G-MOD 37-LED ring (HH4-GM006, 699) | +Rs 700 | 1-wire | 1 | same, larger | too big | colour only | low | price | rejected |
| Tri-colour RGB LED (GEID007, 6) | already in BOM (D1) | IO2, IO14 | already used | about 2 mA | Ø5.2 mm hole already in the lid | state at a glance | none | none | **kept as the secondary indicator** |
| Buzzer (GEID005, 19) | already in BOM | IO9 | already used | 30 mA when on | Ø3 mm hole | audible | none | none | **kept for ALERT** |
| CGotchi Desk Display (GED012, 3,999) | 80 % of the whole component budget | n/a | n/a | n/a | n/a | n/a | n/a | n/a | rejected on price alone |

The catalog does not name the controller on the 4-digit, 7-segment, 1088AS, 16x2 and ring listings. Those cells say "likely" or "typical" and are not datasheet-checked.

## 3. The Glyph S3 Lucid, in more detail

- Footprint and header numbering are the same as the Glyph S3 (plan section 11 diffed the PCBCupid footprints), so it is electrically a drop-in.
- The pinout image `docs/ref/glyph_s3_lucid_pinout.png` shows the module side with no LCD. The LCD is on the rear. In our carrier the module sits in female sockets with its top facing up, so the LCD would face the board.
- To use it, the module would have to be flipped (mirrored footprint, USB-C and antenna direction reversed, K1 keep-out moved) and the lid would need a window above a different part of the board. That changes plan 2.6 and 2.7, which is not allowed once S2 and S3 are running.
- Which GPIOs drive the LCD is not shown in the pinout image, so we cannot even confirm that the 17-GPIO map still holds. Unverified.
- Verdict: not worth Rs 301 plus the redesign risk.

## 4. What the screen shows in each state

States are the D11 state machine: LEARNING > ALERT > DRIFT > OK, with IDLE as an overlay. Text is 21 columns wide, 6x8 px cells, so every line below fits.

The mocks are in `images/screens.png` (4 panels). The ASCII versions below are what the firmware prints; the bar `[####....]` is a drawn bar in the real screen.

### 4.1 LEARNING (baseline not yet built)

```
+---------------------+
|LEARNING      d2 03:12|   header: state word, uptime
|---------------------|
|Learning normal...    |
|[#######-------------]|   progress = windows / LEARN_WINDOWS
|38%  27.4 of 72 h     |
|Keep fan at one speed |
+---------------------+
```
Demo config shows `x of 30 min`. Health score and buzzer are off. LED: blue is not wired, so it shows dim green blink (planned D1 is red/green only).

### 4.2 OK

```
+---------------------+
|OK          28.4C +14.1|   header: state, motor temp, temp rise
|---------------------|
|96  /100 health        |   big number = health score
|[###################-]|
|z: vib+0.3 snd-0.4     |   signed robust z of the four groups
|   cur+0.2 tmp+0.1     |
+---------------------+
```
LED solid green. No sound.

### 4.3 DRIFT (slow degradation, not yet an alarm)

```
+---------------------+
|DRIFT        health 71 |
|---------------------|
|vib_1x z=+3.4 rising   |   top feature and its EWMA z
|imbalance?             |   hint (attribution table, plan 2.8), large font
|limit in ~19 h         |   min TTL over features
|[##############------]|   health bar
+---------------------+
```
LED amber (red + green both on). One short beep on entry, then silent. Fits the problem statement item "early alert".

### 4.4 ALERT (abrupt or beyond-limit)

```
+---------------------+
|ALERT !!     health 38 |   header drawn inverted (white bar)
|---------------------|
|vib_1x  z=+9.2         |
|imbalance              |
|cur_rms z=+4.1         |   second-largest |z|
|press: silence buzzer  |
+---------------------+
```
LED flashing red. Buzzer 2.7 kHz beeps, silenced by a short press. Clears after 6 quiet windows (plan 2.8).

### 4.5 Overlays and other pages (short press = next page)

```
IDLE (fan off)            SPEED CHANGED banner         page 2: live values
+---------------------+   +---------------------+   +---------------------+
|IDLE          fan off |   |OK           health 91 |   |LIVE   page 2/3        |
|                       |   |SPEED CHANGED          |   |vib 0.021g  rot 20.0Hz |
|Waiting for fan to run |   |hold button to relearn |   |snd -61dB  cur 0.25A   |
|Log kept on SD         |   |(not a fault)          |   |motor 43.1C rise +14.1 |
+---------------------+   +---------------------+   |SD ok  WiFi 192.168.4.1|
                                                      +---------------------+
```
Hold button 3 s = relearn. Page 3 lists the top 3 features with z and slope. These page contents are my layout choice; the plan fixes only the four S7 screens (state/health, top feature + hint, TTL, live values).

## 5. Decisions the plan left open (recorded)

| Item | What I chose | Why |
|---|---|---|
| Output file names | `docs/SCREEN_DECISION.md`, `docs/RANKING.md`, `docs/ranking.json`, as the task asked; the plan names `screen_feasibility.md` and `ranking.md` | task instruction overrides the plan wording; S6 should read the new names |
| Pixel layout and which page shows what | as sections 4.1 to 4.5 | plan specifies only the page topics |
| LEARNING indicator colour | green blink | D1 has no blue connection (B to NC) |
| OLED burn-in | firmware dims (SSD1306 contrast command 0x81 to a low value) after 60 s without a button press, except in DRIFT and ALERT | not in the plan; costs no hardware; S7 may reject it |
| Optional WS2812 ring | not added. If the team wants a "visible from across the room" indicator, the Rs 199 ring would use IO43 (J10 pad) and need 5 V from VBUS (TP1 is not loaded for this). It is not in the BOM and not needed for the demo | keeps the plan unchanged |

## 6. Not verified

- The real OLED module pin order, address (0x3C or 0x3D) and whether it is I2C or the 7-pin SPI variant (plan section 8). The J8 pads are wired by label, so this is cheap to fix.
- Timing: a full frame is 1,024 bytes, about 25 ms at 400 kHz on the shared I2C bus. The MPU-6050 FIFO holds 170 ms of data, so one redraw per second does not overflow it. This is arithmetic, not a measurement on the Glyph.
- OLED colour (white, blue or yellow/blue split). The mock is white-on-black.
- Current and size figures for the LCD, LED and ring options are typical values, not datasheet-checked.
