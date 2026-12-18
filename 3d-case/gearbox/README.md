# Gearbox v4 (CURRENT, print-focused): read this first

`build_gearbox_v4.py` -> `out_v4/`. Supersedes v3 (`build_gearbox_v3.py`, `out_v3/`) and v2 (`out/`), which stay only for reference.
`build_full_rig.py` -> `out_v4/full_rig_G0_healthy.step/.stl` (ordered CASE_BASE + TOP_RIG_SLIDER + motor + screws + gearbox).

## What changed vs v3
| | v3 | v4 |
|---|---|---|
| plate + load arm | 2 parts, arm glued into a recess | **one printed body: `frame`** |
| flexure | wall hung at z >= 10.8 over the gear (needs supports if fused) | wall stands on the bed from z = 0, **no overhang**, bends in the layer plane |
| friction cap | R 10.2-10.6, Ø~21 | R 21.7-22.1, Ø~43-44 (so the wall sits outside the gear tips, 1.27 mm clear) |
| plate | 4 mm, counterbore floor 1.0 | 5 mm, floor 1.6 (screw head stays under the gears even for a 3 mm socket head) |
| keeper | blind hole bridged | printed hole-up (`keeper.stl` is already flipped) |
| output gear | - | 0.8 mm shoulder so the big cap clears the input gear (0.8 mm) |

## Print list (every job prints flat, no supports; CAD overhang scan = none for every part)
1. `fit_coupon` first (shaft/pin bore fit; edit `BORE_OFFSET` / `BORE_OUT` if needed)
2. `frame` (55 x 46 x 24): 0.2 mm layers, **5 perimeters**, 25 % infill, outer wall <= 40 mm/s, plate face on the bed. The 2 mm flexure wall must be 5 solid lines: check the slicer preview. PETG is a good choice (less creep under the preload).
3. `gears_<variant>` (both gears in one job), start with G0
4. `load_cap_L1/L2/L3` (one job), `keeper`

## Load estimate (UNVERIFIED, PLA E ~2.8 GPa): wall k ~ 4.2 N/mm, root stress ~5.6 MPa, output torque ~7 / 15 / 22 N.mm for L1/L2/L3.
Printing tolerance (+-0.1 mm on a cap radius) shifts these by a few N.mm: measure with the real motor current and calibrate.
Take the cap off between sessions so the wall does not creep.

## Checked in CAD (not printed)
- All gear pairs: 0 overlap with frame, caps and keeper; mesh min gap G0 0.176 mm; cap-to-input-gear 0.8 mm; wall-to-gear 1.27 mm.
- Against the ordered CASE_BASE.stl / TOP_RIG_SLIDER.stl, motor model and the two M3x25: 0.0 mm3 overlap; screw tip 0.7 mm below the slider underside; closest approach 3.25 mm.
- Not verified: motor dimensions (downloaded model), wall stiffness, vibration of the frame (it overhangs the motor by ~20 mm sideways), glue joint.

---
(v3 notes below, superseded)

# Gearbox test fixture v3 (modular, sits on the ordered v5 rig)

Two printed spur gears (module 1.5, 18:25 teeth) between the BO motor shaft and a 3-step friction load, with 5 wear levels and a
chipped-tooth gear pair. Built by `build_gearbox_v3.py` (CadQuery); files are in `out_v3/`.
**Nothing has been printed yet. Motor shaft and hole numbers come from the downloaded motor model and are UNVERIFIED.**
`build_gearbox.py` and `out/` are the older print-in-place design (v2). They are superseded and kept only for reference.

## Why v3
- No print-in-place gaps and no supports: every part prints flat, and the CAD overhang scan found none (only a 6.4 mm bridge inside the keeper).
- It fits the enclosure as ordered: no new hardware, no enclosure change. The two existing M3x25 + washers clamp the plate.
- A wear level is just a different gear pair on the same plate, so the "4 gearboxes" are swapped gear pairs.
- The load flexure prints lying flat, so it bends along its layers (the v2 vertical leaf would have bent across them).

## Where it sits
The plate lies flat on the motor's top face (z = 18.8 above the slider plate). The output runs along the motor toward the can, over the can
(can top is about 0.8 mm below the motor top). Everything is above z = 59.9, so it clears the ACS712 pocket (3.25 mm to the probe block, the closest
point). The output axis is at KiCad (122.75, 120.5). Parts reach x 102.5..157.8 (slider edge 156.7) and KiCad y 100.3..167.9 (slider end 163; the input gear
hangs about 4 mm past the USB end, well above the USB plug).

## Parts (`out_v3/`, STL + STEP each)
| File | What | Qty |
|---|---|---|
| `plate` | 4 mm mount plate: counterbored M3 slots, glue ports, output pin, arm recess | 1 |
| `gears_G0_healthy` | input gear (with hub) + output gear (with hub), healthy | 1 pair |
| `gears_G1..G4_wear*` | worn pairs: tooth thinning 0.10/0.20/0.30/0.40 mm + tip rounding 0.15/0.30/0.45/0.60 mm, both gears | 1 pair each |
| `gears_GX_chipped` | one input-gear tooth 60 % removed (knock once per input revolution) | 1 pair |
| `load_arm` | flat-printed flexure arm (block + 2.2 mm beam) | 1 |
| `load_cap_L1/L2/L3` | drum caps, radius 10.2 / 10.4 / 10.6 mm (0.2 / 0.4 / 0.6 mm interference on the beam) | 1 each |
| `keeper` | retains the output gear on the pin | 1 |
| `fit_coupon` | 5 shaft bores (1-5 notches) + 3 pin bores (1-3 notches) + a pin stub | 1 |
| `gearbox_on_rig_G0.step/.stl` | the assembled G0 set in v5 rig coordinates (for a visual check) | - |

## Print order (lowest risk first)
1. `fit_coupon` (about 20 min). Pick the double-D bore that slides on the shaft with light hand pressure, and the round bore that spins freely on the
   stub without wobble. If the best double-D is not number 2 (0.0), set `BORE_OFFSET` to its value; same for `BORE_OUT` (= 6.0 + chosen offset). Rebuild.
2. `plate`, `gears_G0_healthy`, `keeper`. Dry-fit on the motor.
3. `load_arm`, caps, then the wear pairs.
Settings: PLA, 0.2 mm layers, 3 walls, 15-20 % infill, 4 walls on the plate and arm. Turn on elephant-foot compensation (about 0.15 mm) so the gear
faces do not flare. Print the arm as is (it lies flat; do not stand it up).

## Assembly
Do step 1 when you first fit the motor to the slider. If the motor is already screwed on, hold the nuts in their hex pockets with tape first, or
they fall into the case.
1. Plate on the motor top (hub hole over the shaft). M3x25 + washer through each slot into the existing nuts, snug only (the washers sit on a
   1.0 mm floor, so do not crush it).
2. Press the input gear onto the shaft (turn it until the double-D slides on) until the hub touches the motor face.
3. Drop the output gear on the pin, mesh it. Slide the plate along its slots until there is about 0.1-0.2 mm of play at the output rim, then tighten.
4. Lift both gears off, hot-glue the plate to the motor through the 4 glue ports, put the gears back.
5. Glue the arm block into its recess (hot glue or CA). The beam must run from the block toward the output hub and end beside it (turn the arm if the beam points away).
6. Dab hot glue on the pin top and press the keeper on (it stays 0.4 mm above the hub).
7. Caps slide down over the hub (flat-to-flat fit) against the beam. No cap = unloaded baseline.

## CAD checks (done)
- All 6 gear pairs: no collisions in the bench pose; mesh swept through one tooth pitch, smallest gap 0.176 mm (healthy) up to 0.475 mm (wear 4).
- Gear and hub clearances to plate, arm and keeper are 0.4 mm. Cap overlap with the arm is 3.8 / 10.9 / 20.5 mm3 (L1 / L2 / L3), as designed.
- Against the v5 enclosure, motor model and the two M3x25 + washers: 0.0 mm3 overlap for every part. Screw tip ends 1.3 mm below the slider underside, so
  it goes fully through the nut.
- Estimated load, not measured: beam about 9 N/mm, so about 7 / 15 / 22 N.mm at the output for PLA (mu 0.4). That is a few tenths of an amp at most on the ACS712.

## Not verified / to tune
- Nothing is printed. Shaft (5.4 round, flats start about 1.3 mm up), motor top height (18.8), hole spacing and speed all come from the model.
  If the motor differs, edit the constants at the top of the script and rebuild. The slots allow +-0.8 mm of mesh tuning.
- Load torque is an estimate. Calibrate each cap by measuring motor current. PLA creeps, so re-check after long runs, and rebaseline when gear pairs are swapped.
- Hot glue can let go with heat or long vibration. The screws are the main clamp, glue is the backup.
- The plate has not been tested for vibration. A cantilevered plate may have its own resonance; it is part of the machine signature, so keep the same plate for all runs.
- BOM: no new hardware (existing M3x25 + washers). Hot glue is a consumable.
- Rebuild: `python -m venv cq; cq\Scripts\pip install cadquery numpy-stl; cq\Scripts\python build_gearbox_v3.py [--rig]`.
