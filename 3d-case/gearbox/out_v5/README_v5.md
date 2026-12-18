# Gearbox v5 (v4 + hand edits from full_rig_G0_healthy.step, 04:16 18-Dec-2026)
Script: `../build_gearbox_v5.py` (parts) and `../build_full_rig_v5.py` (assembly). Nothing here is printed yet.

Edits carried over from the edited CAD (applied to all 6 gear states and all 3 caps):
- Output gear: D12 through bore (+0.4 print clearance, see below) up to z 12.2, D14 counterbore above; hub is a 19.15 x 17.15 double-D, 10 mm tall; the D14 x 0.8 shoulder is gone.
- Load caps L1/L2/L3: bore = hub + 1.0 (20.15 x 18.15 double-D). Outer radius/interference unchanged (R 21.7/21.9/22.1).
- Frame: pin is a solid D12 post to z 23.6; wall 3 mm (was 2); root block 11 deep (was 10); gusset 4 mm; 3 mm fillet block -> plate.
- Keeper dropped (the D12 post has no hole for it).

Changes I made on top (all one constant each in the script):
- `PIN_CLR = 0.4`: the edited CAD had a D12 bore on a D12 post (0 clearance = fused print). Set 0.0 to match the CAD exactly.
- `BOSS_D = 16`: thrust ring under the output gear. With a D12.4 bore on a D12 post the old D12 ring no longer carried the gear.
- Glue port moved 22.5 -> 20.5 (the thrust ring would have bridged over it).
- Fit coupon: post-bore row is now D12 + 0.2/0.4/0.6 (was D6).

Open issues (not changed): see the chat summary (cap sits 0.8 mm above the gear faces with no shoulder; ~19 deg lost motion between hub and cap bore; wall is ~3.4x stiffer so loads are ~25/50/75 N.mm).
