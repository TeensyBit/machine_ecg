# machine_ecg: working rules for Claude

Read `CONTEXT.md` first (design state, BOM, what to verify). These are the rules that apply to every change.

## Project and files
- The only hardware project is `mech-ecg-hardware/` (KiCad 10). Prompts that say `hardware/kicad/` mean this folder.
  Never create a second project, rename files, or change `sym-lib-table` / `fp-lib-table` links (`${KIPRJMOD}/lib/...`).
- `mech-ecg-hardware/scripts/gen_mech_ecg.py` is the single source of truth: it writes the .kicad_sch, netlist,
  .kicad_pcb, net classes and severities in .kicad_pro, and ERC/DRC reports in `out/`. `--route` runs FreeRouting
  (env FREEROUTING = freerouting-cli.exe v2.6.0) through out/*.dsn / out/*.ses.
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
- Mounting-hole symbols sit in a row at y 274.32 on the schematic, 11.43 mm apart, starting at x 30.48; keep any
  hand-placed position exactly (generator `exact=True`), and never renumber refs the user added.
- Main board mounting: M3 (`MountingHole_3.2mm_M3`). Module-only mounting: M2.

## Electrical / mechanical rules
- Nothing mounted under the ESP module. The MPU (GY-521) must be rigid: 8 pins + 2 M2 screws through its own holes
  (`GY521_1x08_M2`), mid-board, away from motor-current copper and the antenna.
- No terminals or connectors for wires: plated solder pads (`Connector_Wire:SolderWire-*`), wires enter from the
  bottom, pin names on the bottom silk (mirrored). Off-board sensors (mic, DS18B20, ACS712) ride on soldered leads
  and are taped/clamped to the motor body; modules without mounting holes never go on the board.
- Net classes: Power 0.8 mm (VM_IN, MOT_D, GND), Supply 0.4 mm (+3V3), Default 0.2 mm. Header GND pins of U1/U2
  connect solid to the pour.
- Board target is about 40 x 60 mm; say so when a change grows it.
- Done means: ERC 0 errors, DRC 0 errors, 0 unconnected, 0 parity; report remaining warnings by type; bump the rev
  (schematic title block + bottom silk); update `docs/BOM_ORDER1.csv` and `CONTEXT.md`.

## Purchasing and data
- Parts only from order #1AF567D3 / the shop catalogue; new hardware (screws, standoffs) goes in the BOM as
  NOT ORDERED. Never check out a purchase without explicit confirmation. MAX86178 datasheet is NDA.
- Do not commit unless asked.
