"""MPU-6050 (GY-521) mount, machine_ecg rev 11: 8 male pins soldered into the PCB + 2 M2 screws.
Units mm. KiCad (x, y-down) -> 3D (x, -y, z up) so the top view matches KiCad. Board top at z = 1.6.
Variant A = shop parts only (M2x6 GEH015, nut GEH016, washer GEH017). Variant B = M2x8 (buy locally) + top nut.
Run: ~/venvs/cq/bin/python -I build_mpu_mount.py"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "cad_rig")); sys.path.insert(0, HERE)
from meshkit import circle, rect, hexagon, solid, merge, write_stl, check
from render import render

T = 1.6                      # board thickness (from the .kicad_pcb)
GAP = 2.54                   # header plastic height = MPU underside above the board
MPU_T = 1.6
CX, CY = 135.4, 136.8        # U2 centre (KiCad coords)
MODW, MODL = 16.0, 21.0      # module outline (footprint silk rectangle), x by y after the 90 deg rotation
PINX = 129.1; PIN_Y = [145.69 - 2.54*i for i in range(8)]
HOLES_M = [(140.9, 128.8), (140.9, 144.8)]          # module + board holes (M2, 2.2 mm)

def k(x, y): return (x, -y)
def cyl(x, y, r, z0, z1, n=32): return solid(circle(*k(x, y), r, n), [], z0, z1)
def box(x0, y0, x1, y1, z0, z1):                       # KiCad coords in, y flipped
    a, b = k(x0, y0), k(x1, y1)
    return solid(rect(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), [], z0, z1)
def ring(x, y, ro, ri, z0, z1, n=32): return solid(circle(*k(x, y), ro, n), [circle(*k(x, y), ri, n, ccw=False)], z0, z1)
def nut(x, y, z0, z1): return solid(hexagon(*k(x, y), 4.0), [circle(*k(x, y), 1.0, 24, ccw=False)], z0, z1)

def board_outline():
    X0, Y0, X1, Y1, R = 100.0, 97.5, 145.5, 160.0, 3.0
    def arc(cx, cy, a0):
        return [(cx + R*np.cos(np.radians(a)), cy + R*np.sin(np.radians(a))) for a in np.linspace(a0, a0+90, 8)]
    pts = []
    pts += arc(X0+R, Y0+R, 180) + [(106.0, Y0), (106.0, 102.8), (118.0, 102.8), (118.0, Y0)]   # top-left corner, antenna notch
    pts += arc(X1-R, Y0+R, 270) + arc(X1-R, Y1-R, 0) + arc(X0+R, Y1-R, 90)
    return np.array([k(x, y) for x, y in pts])

def build(variant, patch=False):
    """Returns dict name -> (triangles, colour). patch=True clips the board to a window round the MPU."""
    longscrew = 8.0 if variant == 'B' else 6.0
    parts = {}
    holes = json.load(open(os.path.join(HERE, "board_holes.json")))
    if patch:
        bx0, bx1, by0, by1 = 124.0, 148.0, 122.0, 151.0
        outer = np.array([k(bx0, by0), k(bx1, by0), k(bx1, by1), k(bx0, by1)])
        sel = [h for h in holes if bx0 + 1 < h[1] < bx1 - 1 and by0 + 1 < h[2] < by1 - 1]
    else:
        outer = board_outline(); sel = holes
    parts['pcb'] = (solid(outer, [circle(*k(h[1], h[2]), h[3]/2, 20, ccw=False) for h in sel], 0, T), (0.10, 0.42, 0.22))
    # module PCB (blue) with its two M2 holes and 8 pin holes
    mx0, mx1, my0, my1 = CX - MODW/2, CX + MODW/2, CY - MODL/2, CY + MODL/2
    z0, z1 = T + GAP, T + GAP + MPU_T
    a, b = k(mx0, my0), k(mx1, my1)
    mod = solid(rect(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])),
                [circle(*k(x, y), 1.1, 20, ccw=False) for x, y in HOLES_M] + [circle(*k(PINX, y), 0.5, 12, ccw=False) for y in PIN_Y], z0, z1)
    parts['mpu_module'] = (mod, (0.12, 0.25, 0.65))
    parts['mpu_chip'] = (box(CX - 2.0 + 1.5, CY - 2.0, CX + 2.0 + 1.5, CY + 2.0, z1, z1 + 0.9), (0.08, 0.08, 0.09))
    parts['header_plastic'] = (box(PINX - 1.27, min(PIN_Y) - 1.27, PINX + 1.27, max(PIN_Y) + 1.27, T, T + GAP), (0.06, 0.06, 0.07))
    parts['pins'] = (merge(*[box(PINX - 0.32, y - 0.32, PINX + 0.32, y + 0.32, -1.0, z1 + 0.8) for y in PIN_Y]), (0.85, 0.70, 0.25))
    steel = (0.72, 0.74, 0.78)
    scr, nuts, wash = [], [], []
    for (x, y) in HOLES_M:
        scr.append(cyl(x, y, 1.0, 0.0, longscrew, 24))                       # shaft: head underside z=0, tip z=length
        scr.append(cyl(x, y, 2.0, -1.3 - 0.0, 0.0, 32))                       # pan head under the board, nominal 4.0 x 1.3
        nuts.append(nut(x, y, T, T + 1.6))
        wash.append(ring(x, y, 2.5, 1.05, T + 1.6, T + 2.6))      # 2 x 0.5 mm washers
        if variant == 'B':
            wash.append(ring(x, y, 2.5, 1.05, z1, z1 + 0.5))
            nuts.append(nut(x, y, z1 + 0.5, z1 + 2.1))
    parts['screws'] = (merge(*scr), steel); parts['nuts'] = (merge(*nuts), (0.60, 0.62, 0.66)); parts['washers'] = (merge(*wash), (0.82, 0.84, 0.88))
    return parts

if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    for v in "AB":
        full = build(v); patch = build(v, patch=True)
        write_stl(os.path.join(HERE, "out", f"mpu_mount_{v}_board.stl"), merge(*[t for t, c in full.values()]), f"mpu_mount_{v}")
        write_stl(os.path.join(HERE, "out", f"mpu_mount_{v}_patch.stl"), merge(*[t for t, c in patch.values()]), f"mpu_mount_{v}_patch")
        shaft_tip = (6.0 if v == 'A' else 8.0)
        print(v, "screw tip z =", shaft_tip, "MPU top z =", T + GAP + MPU_T)
        items = [(t, c) for t, c in patch.values()]
        render(items, az=-40, el=32, title=f"MPU-6050 mount, variant {v}", W=1700, H=1050).save(os.path.join(HERE, "out", f"mpu_{v}_iso.png"))
        render(items, az=0, el=0, title=f"Side view, variant {v}", W=1700, H=700).save(os.path.join(HERE, "out", f"mpu_{v}_side.png"))
        render(items, az=-90, el=89, title=f"Top view, variant {v}", W=1700, H=1050).save(os.path.join(HERE, "out", f"mpu_{v}_top.png"))
    ok, vol, bad = check(merge(*[t for t, c in build('A', True).values()]))
    print("A patch mesh closed shells:", ok, "bad edges", bad)
