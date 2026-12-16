"""Full rev 11 board assembly: PCB + Glyph ESP32-S3 on headers + GY-521 + D1 + M2/M3 hardware (shop parts, variant A).
Glyph body, ESP module and USB-C shell are APPROXIMATE (footprint Fab outline 23 x 51 mm; module/connector positions not from a model).
Run: ~/venvs/cq/bin/python -I assemble_full.py"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "cad_rig")); sys.path.insert(0, HERE)
import build_mpu_mount as m
from build_mpu_mount import k, cyl, box, ring, nut, T, GAP
from meshkit import circle, rect, solid, merge, write_stl
from render import render

def full(variant='A'):
    parts = m.build(variant)
    holes = json.load(open(os.path.join(HERE, "board_holes.json")))
    u1 = [h for h in holes if h[0] == 'U1' and h[3] < 1.5]
    # Glyph PCB (Fab outline x 100.52..123.48, y 97.53..148.47) on 2.54 header plastic, 1.6 thick
    z0 = T + GAP; z1 = z0 + 1.6
    gx0, gx1, gy0, gy1 = 100.52, 123.48, 97.53, 148.47
    gh = [(103.0, 100.12), (120.91, 100.15), (103.13, 145.86), (120.92, 145.8)]
    a, b = k(gx0, gy0), k(gx1, gy1)
    outer = rect(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
    parts['glyph_pcb'] = (solid(outer, [circle(*k(x, y), 1.1, 20, ccw=False) for x, y in gh] +
                                 [circle(*k(h[1], h[2]), 0.5, 10, ccw=False) for h in u1], z0, z1), (0.10, 0.12, 0.18))
    for xs, name in ((101.84, 'hdrL'), (122.17, 'hdrR')):
        ys = [h[2] for h in u1 if abs(h[1] - xs) < 0.05]
        parts['glyph_' + name] = (box(xs - 1.27, min(ys) - 1.27, xs + 1.27, max(ys) + 1.27, T, z0), (0.06, 0.06, 0.07))
        parts['glyph_pins_' + name] = (merge(*[box(xs - 0.32, y - 0.32, xs + 0.32, y + 0.32, -1.0, z1 + 0.8) for y in ys]), (0.85, 0.70, 0.25))
    parts['esp_module'] = (box(104.3, 99.0, 119.7, 119.5, z1, z1 + 0.5), (0.12, 0.12, 0.15))       # ESP32-S3-MINI-1 PCB 15.4 x 20.5 (approx)
    parts['esp_can'] = (box(104.3, 104.5, 119.7, 119.5, z1 + 0.5, z1 + 2.4), (0.75, 0.77, 0.80))
    parts['usb_c'] = (box(107.5, 141.6, 116.5, 149.0, z1, z1 + 3.2), (0.80, 0.82, 0.85))
    # Glyph screws (variant A pillar: nut + 2 washers on the board, shop M2x6 from below)
    scr, nuts, wash = [], [], []
    for (x, y) in gh:
        scr += [cyl(x, y, 1.0, 0.0, 6.0, 24), cyl(x, y, 2.0, -1.3, 0.0, 32)]
        nuts.append(nut(x, y, T, T + 1.6)); wash.append(ring(x, y, 2.5, 1.05, T + 1.6, T + 2.6))
    parts['glyph_screws'] = (merge(*scr), (0.72, 0.74, 0.78)); parts['glyph_nuts'] = (merge(*nuts), (0.60, 0.62, 0.66)); parts['glyph_washers'] = (merge(*wash), (0.82, 0.84, 0.88))
    # M3 board mounts: standoff 8 mm (GEH012) under the board, M3x6 (GEH018) + washer from the top
    st, sc, wa = [], [], []
    for (x, y) in [(141.5, 101.5), (141.5, 156.5), (103.5, 156.5)]:
        st.append(solid(__import__('meshkit').hexagon(*k(x, y), 5.5), [circle(*k(x, y), 1.5, 20, ccw=False)], -8.0, 0.0))
        sc += [cyl(x, y, 1.5, -2.0, T, 24), cyl(x, y, 2.8, T + 0.5, T + 2.3, 32)]
        wa.append(ring(x, y, 3.5, 1.6, T, T + 0.5))
    parts['m3_standoffs'] = (merge(*st), (0.85, 0.72, 0.30)); parts['m3_screws'] = (merge(*sc), (0.72, 0.74, 0.78)); parts['m3_washers'] = (merge(*wa), (0.82, 0.84, 0.88))
    # D1 (M7 SMA) at (120.1, 157.6), rotated 180
    parts['d1'] = (box(117.45, 156.3, 122.75, 158.9, T, T + 2.2), (0.15, 0.15, 0.17))
    return parts

if __name__ == "__main__":
    parts = full()
    out = os.path.join(HERE, "out")
    write_stl(os.path.join(out, "full_assembly_A.stl"), merge(*[t for t, c in parts.values()]), "machine_ecg_rev11_assembly")
    its = list(parts.values())
    render(its, az=-38, el=36, W=1700, H=1500, title="machine_ecg rev 11: full assembly (shop hardware, variant A)").save(os.path.join(out, "full_iso.png"))
    render(its, az=-90, el=89, W=1300, H=1500, title="Top view").save(os.path.join(out, "full_top.png"))
    render(its, az=-20, el=-35, W=1700, H=1500, title="Underside: screw heads, M3 standoffs, pin tips").save(os.path.join(out, "full_under.png"))
    ex = {'glyph_pcb': 14, 'glyph_hdrL': 0, 'glyph_hdrR': 0, 'esp_module': 14, 'esp_can': 14, 'usb_c': 14, 'mpu_module': 14, 'mpu_chip': 14,
          'glyph_pins_hdrL': 0, 'glyph_pins_hdrR': 0, 'glyph_nuts': 5, 'glyph_washers': 5, 'glyph_screws': -12, 'screws': -12, 'nuts': 5, 'washers': 5, 'm3_screws': 12, 'm3_washers': 8, 'm3_standoffs': -10}
    ex_items = [(t + np.array([0, 0, ex.get(n, 0)]), c) for n, (t, c) in parts.items()]
    render(ex_items, az=-38, el=30, W=1700, H=1700, title="Exploded view").save(os.path.join(out, "full_exploded.png"))
    print("ok", len(parts))
