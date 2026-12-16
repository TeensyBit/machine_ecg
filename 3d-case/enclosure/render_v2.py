"""v2 assembly renders + one-STL export. Run: ~/venvs/cq/bin/python -I render_v2.py [--stl]"""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "cad_rig")); sys.path.insert(0, os.path.join(HERE, "..", "mpu_mount"))
import build_v2 as E, assemble_full as AF
from meshkit import solid, circle, merge, rect, write_stl
from render import render
def stl(path):
    d = open(path, "rb").read()
    if d[:5] == b"solid" and b"facet" in d[:300]:
        return np.array([[float(x) for x in l.split()[1:4]] for l in d.decode().splitlines() if l.strip().startswith("vertex")]).reshape(-1, 3, 3)
    n = (len(d) - 84)//50
    return np.frombuffer(d[84:], dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), count=n)['v'].astype(float)
sh = lambda t, dx=0, dy=0, dz=0: t + np.array([dx, dy, dz], float)
k = lambda x, y: (x, -y)
def box(x0, x1, y0, y1, z0, z1):
    a, b = k(x0, y0), k(x1, y1); return solid(rect(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), [], z0, z1)
cylz = lambda x, y, r, z0, z1: solid(circle(*k(x, y), r, 28), [], z0, z1)
cylx = lambda x0, x1, y, z, r: solid(circle(-y, z, r, 28), [], x0, x1, axis='x')
base = stl(os.path.join(OUT, "v2_base.stl")); slider = stl(os.path.join(OUT, "v2_slider.stl"))
board = AF.full('A'); board.pop('m3_standoffs')
board_items = [(sh(t, dz=E.ZB), c) for n, (t, c) in board.items()]
mt = stl(os.path.join(HERE, "..", "motor_model", "dc_motor_5v_yellow.stl"))
mt = np.stack([E.MCX + mt[..., 0], -E.MY(mt[..., 1]), E.MZ0 + mt[..., 2]], axis=-1)
# mic module on stand-off pins soldered into J1, ACS712 module in its pocket, probe, screws
mic = [(box(E.MIC_X0, E.MIC_X0 + E.MIC_W, E.MIC_Y0, E.MIC_Y0 + E.MIC_L, E.MIC_Z0, E.MIC_Z0 + 1.6), (0.10, 0.45, 0.30))] + \
      [(merge(*[cylz(x, 110.5, 0.35, E.ZB + 1.6, E.MIC_Z0) for x in (127.65, 130.19, 132.73, 135.27, 137.81, 140.35)]), (0.85, 0.75, 0.3))]
az0 = E.PL1 + 1.0
acs = [(box(E.AX0 + 0.2, E.AX1 - 0.2, E.AY0, E.AY1, az0, az0 + 1.6), (0.15, 0.30, 0.65)),
       (box(E.AX0 + 2.5, E.AX1 - 2.5, E.AY0 + 0.5, E.AY0 + 10, az0 + 1.6, az0 + 9.5), (0.1, 0.4, 0.8)),
       (box(E.AX0 + 4, E.AX1 - 4, E.AY0 + 14, E.AY0 + 20, az0 + 1.6, az0 + 3.2), (0.12, 0.12, 0.12))]
probe = [(cylx(E.PBX0 - 4.0, E.CAN_X0, E.PROBE_Y, E.PROBE_Z, 3.0), (0.78, 0.80, 0.84)), (cylx(E.SX0 - 12, E.PBX0 - 4.0, E.PROBE_Y, E.PROBE_Z, 1.6), (0.10, 0.10, 0.10))]
def screws(pos, rh, hh, ztop, sh_len, col=(0.72, 0.74, 0.78)):
    return [(merge(*[merge(cylz(x, y, rh, ztop, ztop + hh), cylz(x, y, rh*0.4, ztop - sh_len, ztop)) for x, y in pos]), col)]
clamp = screws([(E.MCX + d, E.HOLE_Y) for d in (-E.HOLE_DX, E.HOLE_DX)], 2.8, 1.8, E.MZ0 + 18.8 + 0.5, 25.0)
lock = screws([(101.5, 164.8)], 2.0, 1.3, E.PL1, 6.0)
CB, CS = (0.30, 0.50, 0.75), (0.88, 0.50, 0.22)
def scene(slide=0.0, lift=0.0, probe_on=True):
    it = [(base, CB)] + board_items + [(t, c) for t, c in mic]
    S = lambda t: sh(t, dy=-slide, dz=lift)                    # slider moves toward KiCad +y (3D -y) when pulled off
    it += [(S(slider), CS), (S(mt), (0.95, 0.80, 0.15))] + [(S(t), c) for t, c in acs + clamp + lock]
    if probe_on: it += [(S(t), c) for t, c in probe]
    return it
cases = [("assembled", dict(), dict(az=-38, el=34), "Assembled: slider (motor, probe tube, ACS712 pocket) closed on the PCB case"),
         ("partly_open", dict(slide=40), dict(az=-38, el=34), "Slider pulled 40 mm out along the dovetails from the USB-C end"),
         ("exploded", dict(slide=75, lift=26), dict(az=-45, el=34), "Exploded: slider lifted and slid off; board, mic module and posts exposed"),
         ("top", dict(), dict(az=-90, el=89), "Top view")]
if '--stl' in sys.argv:
    its = scene(); write_stl(os.path.join(OUT, "full_assembly_v2.stl"), merge(*[t for t, c in its]), "machine_ecg_v2"); print("stl written")
else:
    for n, kw, cam, title in cases:
        render(scene(**kw), W=1700, H=1250, title=title, **cam).save(os.path.join(OUT, f"v2_{n}.png")); print("rendered", n)
