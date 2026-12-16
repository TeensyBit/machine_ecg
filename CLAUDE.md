# machine_ecg: working rules for Claude

Read `CONTEXT.md` first (design state, BOM, what to verify). These are the rules that apply to every change.

## Project and files
- The only hardware project is `mech-ecg-hardware/` (KiCad 10). Prompts that say `hardware/kicad/` mean this folder.
  Never create a second project, rename files, or change `sym-lib-table` / `fp-lib-table` links (`${KIPRJMOD}/lib/...`).
- `mech-ecg-hardware/scripts/gen_mech_ecg.py` is the source of truth for the BOARD: placement (P), outline, zones,
  keep-outs, every track (ROUTES) and stitching via (VIAS), net classes / presets / severities in .kicad_pro, and the
  ERC/DRC reports in `out/`. `--route` (FreeRouting, env FREEROUTING = freerouting-cli.exe v2.6.0) is only a fallback
  for nets ROUTES leaves open; the committed board is routed by hand-specified ROUTES.
- The SCHEMATIC layout belongs to the user (rev 9m: blocks rearranged, multi-line notes, H row moved). The generator
  never rewrites it; it exports the netlist and checks every pin against `C` (the electrical spec) and stops on any
  difference. Electrical changes = a targeted text patch of the .kicad_sch (labels/wires/no_connects only, keep its
  CRLF line endings) + the same change in `C`. `--rebuild-sch` regenerates it from C and DISCARDS the hand layout.
- KiCad python: `D:\Users\dgcop\AppData\Local\Programs\KiCad\10.0\bin\python.exe`; CLI: `...\bin\kicad-cli.exe`.

## Before regenerating (manual edits must never be lost)
1. KiCad must be closed (no `~*.lck` in `mech-ecg-hardware/`). Never kill a KiCad session the user is working in.
2. Snapshot the live .kicad_pcb / .kicad_sch to the scratchpad, regenerate the last revision in a scratch copy, and
   diff the two (footprint refs/positions, Edge.Cuts, zones, tracks, symbols). Fold every manual change into the
   generator first (refs, exact positions, outline, zones), then regenerate the real project.
3. Always test a new revision in a scratch copy before writing the real files; write script patches to a temp file
   and rename (a failed in-place write once truncated the generator).

## Learned layout conventions (from the user's manual edits, rev 8m -> rev 9)
- The Glyph ESP32-S3 is bolted down at all 4 of its corner holes with M2 screws. Each hole is a separate
  `machine_ecg:MountingHole` symbol/footprint (H2-H5, value "M2", `MountingHole_2.2mm_M2`, not in BOM) centred on
  the Glyph hole. The Glyph uses `GD004-Glyph-S3_M2` (no built-in NPTH, courtyard corners cut around the holes).
- The board outline is extended so every mounting hole has >= 1.5 mm of FR4 to the edge (user pulled the top edge out
  to reach the antenna-end holes). Custom contours are fine (rev 9: notch under the antenna between the hole ears).
- The antenna keep-out (rule area, all copper, no tracks/vias/pour) covers the Glyph antenna end out to the board edge;
  the GND pours follow the outline.
- Mounting-hole symbols sit in one row on the schematic, 11.43 mm apart (user moved it to y 236.22 from x 68.58 in
  rev 9m); never renumber refs the user added.
- Main board mounting: M3 (`MountingHole_3.2mm_M3`). Module-only mounting: M2.
- Rev 9m -> 10, kept: board widened to 45.5 x 62.5 mm (right edge 145.5) so the MPU gets its own channel beside the
  Glyph; supply tracks 1.0 mm (VM_IN, MOT_D, their GND return, and +3V3 wherever it does not pass between pins);
  track presets 0.3 / 1.0 (+ 0.25 / 0.4 / 0.5); the hand-arranged schematic.
- Rev 9m -> 10, rejected: the 1.5 mm +3V3 stub (wider than a 1.7 mm header pad, cannot pass between 2.54 mm pins);
  the partial hand routing and the earlier FreeRouting result (I2C under the Glyph across both pad rows, signals on
  B.Cu cutting the ground plane, vias on sensor lines); empty schematic text items.

## Electrical / mechanical rules
- Nothing mounted under the ESP module. The MPU (GY-521) must be rigid: 8 pins + 2 M2 screws through its own holes
  (`GY521_1x08_M2`), mid-board, away from motor-current copper and the antenna.
- No terminals or connectors for wires: plated solder pads (`Connector_Wire:SolderWire-*`), wires enter from the
  bottom, pin names on the bottom silk (mirrored). Off-board sensors (mic, DS18B20, ACS712) ride on soldered leads
  and are taped/clamped to the motor body; modules without mounting holes never go on the board.
- Net classes: Power 1.0 mm (VM_IN, MOT_D, GND), Supply 1.0 mm (+3V3), Default 0.25 mm / 0.2 mm clearance. Header
  GND pins of U1/U2 connect solid to the pour.

## Routing rules (TI layout practice + DFM), rev 11
- B.Cu is an unbroken GND plane: no signal or power track on B.Cu. All signals on F.Cu over it, no signal vias
  (each trace's return current runs directly underneath). GND stitching vias 0.6/0.3 mm tie F.Cu pour islands down.
- Pick Glyph GPIOs for the layout (any GPIO can carry I2C/I2S/1-Wire on the S3 matrix; ADC only on ADC1 = GPIO1-10;
  never strapping pins 0/3/45/46, USB 19/20, UART0 43/44, or the SPI-labelled pads 11-13 whose GPIOs are unverified).
  The GY-521 header faces Glyph pads 10..3 at the same pitch: SDA/SCL/GND/3V3 are straight 7.6 mm tracks.
  On one layer the signal order along a pad row is fixed (tracks cannot cross), so assign pins by where each signal
  must exit: anything leaving a row sideways goes on the end pads of the row (I2S on pads 8-10 above the MPU block,
  ISENSE/1-Wire on the lowest left-row GPIOs, which exit inward and out past the end of the row).
- Keep apart: motor current only in the bottom strip; ISENSE (analog) >= 10 mm from the I2S clock; I2S runs away
  from the MPU. 45-degree corners, tracks end on pad centres.
- NEVER route a track between two pins of a pad row, not even through the gap of unused pads (user, rev 11:
  etching defects there short the pins). Leave a pad straight out, or inward under the module and out past the end
  of the row. Check: no track segment crosses the centre line of two neighbouring pads (<= 5.1 mm) of one footprint.
- Shortest path from each pad: place parts so pads face each other (MPU header across the Glyph row, MIC pads right
  above the I2S fan-out, motor loop in one straight line). Accept a longer track only where no shorter legal path
  exists, and give the shorter path to the more sensitive signal (rev 11: ISENSE 29 mm, 1-Wire 47 mm).
- No tracks/vias within r 3.5 mm of M3 or r 2.5 mm of M2 hole centres (heads, nuts, standoffs); pour allowed.
- DFM floor: track >= 0.25, clearance >= 0.2, via 0.6/0.3, silk text >= 0.8 mm high (0.15 stroke), copper/holes
  >= 1.5 mm FR4 web to the edge, silk never across the outline.
- Board target is about 40 x 60 mm; say so when a change grows it.
- Done means: ERC 0 errors, DRC 0 errors, 0 unconnected, 0 parity; report remaining warnings by type; bump the rev
  (schematic title block + bottom silk); update `docs/BOM_ORDER1.csv` and `CONTEXT.md`.

## Purchasing and data
- Parts only from order #1AF567D3 / the shop catalogue; new hardware (screws, standoffs) goes in the BOM as
  NOT ORDERED. Never check out a purchase without explicit confirmation. MAX86178 datasheet is NDA.
- Do not commit unless asked.
