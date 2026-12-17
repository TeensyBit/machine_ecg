# machine_ecg enclosures (rev 11 board)

> **Current design is v4** (rev 9 board, floored base with 0.8 mm fillets, slider sharp): `build_v4.py`, `assembly_v4.py`,
> `out/full_assembly_v4.step`, `out/v4_base.stl`, `out/v4_slider.stl`. Details and checks are in the repo-root
> `CONTEXT.md` ("3D enclosure, v4"). The text below describes the older design and is not yet updated.

Two printed enclosures, parts in `out/*.stl`, built by `build_enclosure.py` (CadQuery), renders by `render_enclosure.py [--all]`.

| STL | What |
|---|---|
| `pcb_case_base.stl` | Case for the 45.5 x 62.5 mm board. 3 posts for M3 heat inserts, 4 hanging lid bosses, USB-C opening (13 x 7.4) in the bottom end wall, wire slot through the floor under the pad strip, dovetail groove along the +x side (open at the bottom end, closed at the top end = stop), probe hole through the groove backing wall |
| `pcb_case_lid.stl` | Lid with 4 x M2 holes, mic seat (25.4 x 22.9, 0.6 recess + 4 clips) at the +x edge beside the motor, 16 x 3 lead slot above the J1 mic pads |
| `motor_enclosure_body.stl` | Tray for the BO motor with the dovetail tongue on its -x face, M3 nut pockets under the floor, shaft hole, 6.4 mm probe tunnel |
| `motor_enclosure_lid.stl` | Lid with 2 x M3 clearance holes, shaft hole, motor lead notch |

Outer size: PCB case 54.5 x 68.5 x 23.8 mm, motor enclosure 28 x 70.6 x 23.8 mm (3.9 mm overhang at the bottom end as a handle).

## How it works
1. Motor drops into the motor enclosure (can end toward the leading end), lid on, clamped by 2 x M3x25 through the gearbox holes (+ 2 washers each, nut in the floor pocket).
2. Slide the enclosure into the dovetail from the bottom end until it stops at the top end. Probe hole, mic seat and tunnel line up at KiCad y = 112 mm (the middle of the motor can).
3. DS18B20 probe (soldered to J2) is pushed from inside the case through the wall hole and the tunnel until its tip touches the can side face (tip at x = 155.45). With the probe in, the motor enclosure cannot slide out.
4. Mic module (lead to J1) clips into the lid seat, a few mm from the motor; the lead goes down through the slot.

## Shop hardware (quantities to confirm against the pack sizes)
M3 heat inserts GEH005 x3, M2 heat inserts GEH002 x4, M2x6 GEH015 x4 (lid) + 6 (Glyph/MPU), M2 nuts GEH016 x6, M2 washers GEH017 x12, M3x6 GEH018 x3, M3x25 GEH008 x2, M3 nuts GEH019 x2, M3 washers GEH020 x4 (+3 under the board heads). Nothing outside the shop.

## Checks run (OCC boolean intersections, all 0.00 mm3)
Board, Glyph + pins, ESP can, USB-C shell, MPU + screws, M3 heads and a 12.4 x 6.4 mm USB-C plug against case base and lid; 6 mm probe against case base and motor enclosure.

## Not verified / known gaps
- **Motor dimensions come from the downloaded model, never measured.** Cavity is the model body + 0.5 mm. Measure the real motor first; the model has a double-length shaft (9.4 mm each side), the real motor is single shaft.
- Probe: DS18B20 probe body assumed 6 mm diameter, >= 15 mm long straight section. Its lead routing and retention inside the case are not modelled (add a zip tie).
- Mic: port side and hole positions of the G-SENSE module are unknown; the seat only holds the module (25.4 x 22.9 mm from the footprint).
- Wheel / rotor not modelled. The shaft sticks out 9.4 mm above the lid and below the floor.
- ESP can, USB-C shell and Glyph body are approximate; USB-C plug assumed 12.4 x 6.4 mm.
- Not printed or test-fitted. Dovetail clearance 0.25 per side, may need tuning for your printer. Case lid screws and M3 inserts need a 2 mm / 5 mm boss as drawn.
