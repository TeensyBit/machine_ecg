# BOM_RIG: product vs test rig

The **puck is the product**. The BO-motor rig is only a simulator that lets us show the puck detecting faults. Machine-readable rig rows: `docs/BOM_RIG.csv`. Prices checked by script against `PCBCupid_HH4/shop_catalog.md`.

## View 1: PRODUCT (puck only)
Shop parts: Rs 4579 (`docs/BOM.csv`: ESP32-S3, MPU-6050, mic, DS18B20, RTC, SD, OLED, LiPo, magnets, etc., including the Rs 199 current-sensor slot GES026). Accessory, outside: SCT-013-000 clamp CT Rs 350-450 (price unverified), fitted by a qualified person. Customer total about Rs 4,929-5,029. A table fan, mains pigtail and PCB fabrication are not product parts. The puck's power comes from a USB source the customer owns (5 V USB charger, USB-C), or the LiPo.

## View 2: TEST RIG (extra parts only)
Chain: 12 V adapter, then adjustable buck (speed knob), then INA219 inline on the motor lead, then BO motor. No puck GPIO is used; the INA219 sits on the puck's I2C EXT pads (0x40 is free; 0x68 MPU, 0x6F/0x57 RTC, 0x3C OLED). TB6612FNG is removed.

| Ref | Shop name | Code | Qty | Unit Rs | Line Rs | Role |
|---|---|---|---|---|---|---|
| M1 | BO Motor (Single Shaft) | GEA001 | 1 | 129 | 129 | The simulated 'machine': geared 3-6 V motor turning the acrylic fan rotor. Measure gearbox/shaft before cutting. |
| U5 | G-MOD : DC-DC Buck Converter (SY81103, adjustable) | HH4-GM015 | 1 | 199 | 199 | Speed knob: its pot sets the motor voltage. Module doc: 9-18 V in, 1.2-5 V out, 3 A. Covers the BO motor's 3-5 V range (0.1-0.25 A) with large margin. |
| PS1 | 12 V 2 A DC Power Adapter | GEP019 | 1 | 299 | 299 | Rig supply into the buck. Cheapest that works (see BOM_RIG.md). |
| SP1-5 | SS304 Compression Spring – 5 mm OD × 10 mm | GEH034 | 5 | 10 | 50 | 4 under the floating machine plate; 1 on the brake bolt (load knob). |
| S1-7 | M3 Screw, 25 mm | GEH008 | 7 | 10 | 70 | 4 spring guide bolts, 1 brake bolt, 2 for imbalance screws (rig only; puck already has 4). |
| N1-18 | M3 Hex Nut – SS304 | GEH019 | 18 | 4 | 72 | Spring nuts (loosening one = looseness fault), brake, imbalance masses, bolts. |
| PB1 | FR4 - High Quality Zero board PCB (Perfboard), 4.5cm×5cm | HH4-GZ021 | 1 | 29 | 29 | Mount for INA219, bulk cap and screw-free joints on a vibrating rig (instead of the breadboard). |
| W1 | Red DC Hookup Wire – 1 m | GEC040 | 1 | 20 | 20 | Buck, INA219 and motor leads (+). |
| W2 | Black DC Hookup Wire – 1 m | GEC043 | 1 | 20 | 20 | Return leads. |
| C7 | 220 µF 50 V Through-Hole Capacitor | GEE022 | 1 | 29 | 29 | Bulk cap on the buck output; absorbs motor start dip. Optional if headroom is needed. |
| | **Rig shop total** | | | | **917** | |

INA219 breakout: outside, usually Rs 150-250 (unverified), bought with the Rs 199 already counted for GES026 in the puck BOM, so it adds Rs 0 here. Order fee Rs 99 (PDF, unverified) shown separately.

### Buck and adapter choice
- **SY81103 G-MOD (HH4-GM015, Rs 199) chosen over LM2596 (GEP013, Rs 299).** Module documentation: input 9-18 V, adjustable output 1.2-5 V, 3 A. A BO motor at 3-5 V, 0.1-0.25 A is well inside that; the 5 V ceiling is fine since BO motors run on 3-6 V. Caveat: PCB Cupid pages disagree about whether the module is the adjustable or fixed variant (the shop name says adjustable). On arrival, check for the potentiometer and measure the output with no motor connected before wiring. If it is fixed, fall back to GEP013 (+Rs 100).
- **Adapter: 12 V 2 A GEP019 (Rs 299), not 5 V 2 A GEP008 (Rs 399).** The SY81103 needs at least 9 V in, so a 5 V adapter cannot feed it, and the 12 V one is also Rs 100 cheaper. (A buck cannot output more than it receives, so a 5 V adapter would need a boost or a direct feed with no speed knob.) The adapter's barrel lead is cut and stripped to the buck input; the DC jack GEC018 (Rs 149) is not bought. Confirm polarity with a meter.
- Reverse polarity can destroy the SY81103 per its documentation.

### Puck power
Yes: the puck runs from a USB 5 V charger and USB-C cable the team already owns (assumed, confirm), so the LiPo (Rs 299) and its JST mate can be trimmed. The motor has its own 12 V supply and shares only ground with the puck (INA219 ground).

## Combined hackathon total vs Rs 5,000

| | Rs | With Rs 99 fee |
|---|---|---|
| Puck | 4579 | |
| + rig | 917 | |
| **Combined, untrimmed** | **5496** | **5595** (over by 595) |
| Trim: 600 mAh LiPo (puck runs from USB) | -299 | |
| Trim: 2-pin JST male for the LiPo | -14 | |
| Trim: N35 magnets 8 to 4 (CAD uses 4) | -156 | |
| Trim: Breadboard (perfboard replaces it) | -129 | |
| **Final fitting list** | **4898** | **4997** |
| Headroom | 102 | 3 |

Tight with the fee (Rs 3). Further optional cuts if needed: C7 capacitor Rs 29, nuts 18 to 12 Rs 24. If the INA219 is bought outside rather than via GES026, the shop total drops by Rs 199 (not counted as saving).

## Risks (our design)
1. GES026 identity unknown; plan on buying an INA219 outside.
2. SY81103 fixed vs adjustable ambiguity; 9 V minimum input.
3. 4 magnets cannot grip acrylic/printed plate: bolt the puck through the machine plate or add a steel plate (outside).
4. INA219 ground and motor return share the supply ground with the puck: connect motor supply ground to puck ground at one point only.
5. No soldering tools in the BOM; confirm team tools.
6. BO motor gearbox, shaft and laser kerf unmeasured.
7. Rig rotor (acrylic, flywheel disc) approximates a fan; real fan signatures differ.

## Appendix: audit of the reference PDF BOM (reference only)
All 23 priced lines match the catalog (code, name, unit price). Recomputed: common Rs 1,903, Option A Rs 1,927, Option B Rs 1,979, all as stated. Not adopted: Glyph C3, LDR, no-screen design. Gaps noted in the PDF: no perfboard/headers/jumpers; BC847 is SOT-23 SMD with no breakout; GES026 placeholder; motor driven straight from 5 V with no speed control; PDF pin map for the C3 could not be checked (docs/ref has only S3 pinouts).
