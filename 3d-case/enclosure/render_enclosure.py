"""Assembly renders of both enclosures with the board assembly, motor model, DS18B20 probe, mic module and screws."""
import sys, os, struct, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "cad_rig")); sys.path.insert(0, os.path.join(HERE, "..", "mpu_mount"))
import build_enclosure as E            # re-runs the CAD build (fast) and gives the dimensions
import assemble_full as AF
from meshkit import solid, circle, merge
from render import render

def stl(path):
    d = open(path, "rb").read()
    if d[:5] == b"solid" and b"facet" in d[:300]:
        v = np.array([[float(x) for x in l.split()[1:4]] for l in d.decode().splitlines() if l.strip().startswith("vertex")])
        return v.reshape(-1, 3, 3)
    n = (len(d) - 84)//50
    a = np.frombuffer(d[84:], dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), count=n)
    return a['v'].astype(float)
def sh(t, dx=0, dy=0, dz=0): return t + np.array([dx, dy, dz], float)
k = lambda x, y: (x, -y)
def box(x0, x1, y0, y1, z0, z1):
    a, b = k(x0, y0), k(x1, y1); from meshkit import rect
    return solid(rect(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), [], z0, z1)
def cylz(x, y, r, z0, z1): return solid(circle(*k(x, y), r, 28), [], z0, z1)
def cylx(x0, x1, y, z, r): return solid(circle(y*-1, z, r, 28), [], x0, x1, axis='x')   # local (u,v,w)=(y3d,z,x)

# ---- parts ----
case_base = stl(os.path.join(OUT, "pcb_case_base.stl")); case_lid = stl(os.path.join(OUT, "pcb_case_lid.stl"))
m_body = stl(os.path.join(OUT, "motor_enclosure_body.stl")); m_lid = stl(os.path.join(OUT, "motor_enclosure_lid.stl"))
board = AF.full('A')
for n in ('m3_standoffs',): board.pop(n)
board_items = [(sh(t, dz=E.ZB), c) for n, (t, c) in board.items()]
# motor model (unverified): model (x, y, z) -> KiCad (MCX + x, MY(y)), z + 3
mt = stl(os.path.join(HERE, "..", "motor_model", "dc_motor_5v_yellow.stl"))
mt = np.stack([E.MCX + mt[..., 0], -E.MY(mt[..., 1]), 3.0 + mt[..., 2]], axis=-1)
motor = (mt, (0.95, 0.80, 0.15))
# probe (DS18B20 stainless, 6 mm) with lead, mic module, screws
probe = [(cylx(143.0, 155.45, E.PROBE_Y, E.PROBE_Z, 3.0), (0.78, 0.80, 0.84)), (cylx(132.0, 143.0, E.PROBE_Y, E.PROBE_Z, 1.6), (0.10, 0.10, 0.10))]
mx1 = E.OUT_[1] - 1.6; mx0 = mx1 - E.MIC_W; my0 = E.PROBE_Y - E.MIC_L/2; my1 = E.PROBE_Y + E.MIC_L/2
mic = [(box(mx0, mx1, my0, my1, E.H - 0.6, E.H + 1.0), (0.10, 0.45, 0.30)), (box(mx0 + 8, mx0 + 12, my0 + 9, my0 + 13, E.H + 1.0, E.H + 1.9), (0.7, 0.7, 0.72))]
def screw_set(pos, r_head, h_head, z_top, shaft, col=(0.72, 0.74, 0.78)):
    return [(merge(*[merge(cylz(x, y, r_head, z_top, z_top + h_head), cylz(x, y, r_head*0.4, z_top - shaft, z_top)) for x, y in pos]), col)]
lid_screws = screw_set(E.BOSSES, 2.0, 1.3, E.H, 6.0)
mclamp = screw_set([(E.MCX + d, E.HOLE_Y) for d in (-E.HOLE_DX, E.HOLE_DX)], 2.8, 1.8, E.H + 1.0, 25.0)
mwash = [(merge(*[solid(circle(*k(E.MCX + d, E.HOLE_Y), 3.5, 24), [circle(*k(E.MCX + d, E.HOLE_Y), 1.7, 16, ccw=False)], E.H, E.H + 1.0) for d in (-E.HOLE_DX, E.HOLE_DX)]), (0.82, 0.84, 0.88))]
C_CASE, C_LID, C_MB, C_ML = (0.30, 0.50, 0.75), (0.36, 0.58, 0.82), (0.85, 0.45, 0.20), (0.92, 0.55, 0.28)

def scene(lids=True, case_lid_dz=0, motor_slide=0, motor_lid_dz=0, motor_dz=0):
    it = [(case_base, C_CASE)] + board_items
    if lids: it += [(sh(case_lid, dz=case_lid_dz), C_LID)] + [(sh(t, dz=case_lid_dz), c) for t, c in lid_screws + mic]
    # the motor enclosure slides along KiCad +y (3D -y) when pulled out
    S = lambda t, dz=0: sh(t, dy=-motor_slide, dz=dz)
    it += [(S(m_body), C_MB), (S(mt, motor_dz), motor[1])]
    if lids: it += [(S(m_lid, motor_lid_dz), C_ML)] + [(S(t, motor_lid_dz), c) for t, c in mclamp + mwash]
    return it
probe_items = probe
cases = [
    ("assembled", dict(), dict(az=-38, el=34), "Assembled: PCB case + motor enclosure slid in on the dovetail; probe in; mic on the lid"),
    ("open", dict(case_lid_dz=30, motor_lid_dz=30), dict(az=-38, el=44), "Lids off: DS18B20 probe through the wall onto the motor can; motor clamped by 2 x M3x25"),
    ("exploded", dict(case_lid_dz=38, motor_slide=75, motor_lid_dz=36, motor_dz=16), dict(az=-45, el=34), "Exploded: motor enclosure slides out along the dovetail (toward the bottom end)"),
]
if '--all' in sys.argv:
    for name, kw, cam, title in cases:
        items = scene(**kw)
        pr = probe_items if kw.get('motor_slide', 0) == 0 else []
        if pr and kw.get('case_lid_dz', 0): pass
        items = items + pr
        render(items, W=1700, H=1250, title=title, **cam).save(os.path.join(OUT, f"enc_{name}.png"))
        print("rendered", name)
# top view lid off + side section views
if __name__ == "__main__": render(scene(lids=False) + probe_items, az=-90, el=89, W=1700, H=1350, title="Top view, lids removed: probe (grey) runs through the case wall and the tunnel onto the motor can").save(os.path.join(OUT, "enc_top_open.png"))
if __name__ == "__main__": render(scene() + probe_items, az=-90, el=0, W=1700, H=700, title="End view from the bottom (USB-C opening, dovetail, motor enclosure)").save(os.path.join(OUT, "enc_end.png"))
