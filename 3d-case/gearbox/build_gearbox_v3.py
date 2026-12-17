"""machine_ecg gearbox test fixture v3: MODULAR, bolts/glues onto the ordered v5 rig (no print-in-place, no supports, no new hardware).
Parts (all print flat, no supports): plate (sits on the motor's top face), input gear (hub through the plate, on the motor shaft),
output gear + hub (rotates on a printed pin in the plate), load arm (flexure, glued into a recess in the plate), 3 load caps, keeper cap.
Wear variants are just different GEAR PAIRS (G0..G4, GX) swapped on the same plate.

Frame "L" (design frame): z up from the motor's top face, motor shaft axis = Z through the origin, output axis at (C, 0).
Rig placement (see place()): rotate +90 deg about z, translate to the motor shaft in the v5 enclosure frame. Output then runs along the
motor toward the can, over the can, inside the slider footprint. Motor model (UNVERIFIED download): top face z = 18.8, shaft 5.4 round /
3.6 across flats, ~9.7 long, M3 holes 17.5 apart and 20.6 from the shaft toward the can.

Clamping: the two existing M3x25 + washers stay as they are and sit in counterbored slots (floor 1.0 mm). Slots run along x_L so the
plate can be slid +-0.8 mm to tune the gear mesh. The plate is also hot-glued to the motor through 4 glue ports.
Run: <venv>/Scripts/python.exe build_gearbox_v3.py [--rig]     (--rig = collision check against the v5 enclosure, slower)
"""
import os, sys, math, cadquery as cq
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out_v3"); os.makedirs(OUT, exist_ok=True)

# ---------------- motor (UNVERIFIED model values; measure and edit) ----------------
SHAFT_D, SHAFT_AF = 5.4, 3.6
SCR_X, SCR_Y = 20.6, 8.75          # M3 holes in frame L: 20.6 from the shaft toward the can, 17.5 apart
BORE_OFFSET = 0.10                 # input-gear bore = shaft + this (tune with the coupon)
ROUND_H = 1.8                      # model shaft is round for its first ~1.3 mm above the face, flats above; bore is round below this height
# ---------------- gears ----------------
M, Z1, Z2, PA = 1.5, 18, 25, math.radians(20)
C = M * (Z1 + Z2) / 2 + 0.1        # 32.35 centre distance (+0.1)
BL = 0.15                          # backlash allowance per gear (tooth thinning) on top of wear
GT = 6.0
RA1, RA2 = M * Z1 / 2 + M, M * Z2 / 2 + M
# ---------------- plate / stack ----------------
FL = 4.0                           # plate thickness
GAP = 0.4                          # gear underside above plate top
GZ0, GZ1 = FL + GAP, FL + GAP + GT # gears occupy z 4.4 .. 10.4
SLOT = 0.8                         # +- slide of the plate along x_L (mesh tuning)
CB_FLOOR = 1.0                     # counterbore floor thickness under the washer (sets screw tip position, see README)
HUB_IN_D, HUB_IN_HOLE = 10.0, 12.4 # input hub through a clearance hole in the plate
BOSS_D = 12.0                      # ring the output gear rests on (z FL..GZ0)
PIN_D, BORE_OUT = 6.0, 6.5         # fixed pin in the plate; output gear/hub bore
HUB_OUT_D, HUB_OUT_AF, HUB_OUT_H = 12.0, 10.0, 10.0
HUB_TOP = GZ1 + HUB_OUT_H          # 20.4
PIN_TOP = 22.6
KEEP_Z0, KEEP_D, KEEP_H = HUB_TOP + 0.4, 9.6, 2.2   # KEEP_D < cap bore flats (10.15) so caps slide over it
# ---------------- load: caps + flat-printed flexure arm ----------------
DRUM_R0 = 10.0
LOAD_INTERF = {"L1": 0.2, "L2": 0.4, "L3": 0.6}
CAP_H, CAP_FIT = 8.0, 0.15
BEAM_T, BEAM_L, BEAM_TIP = 2.2, 20.0, 4.5   # thickness (bends this way), length root->contact, extra beyond the contact point
BEAM_Z0, BEAM_Z1 = GZ1 + 0.4, GZ1 + CAP_H
BLK_X = (C + DRUM_R0, C + DRUM_R0 + 7.0); BLK_Y = (-BEAM_L - 12.0, -BEAM_L)
RECESS = 0.8
# ---------------- wear stages ----------------
VARIANTS = {"G0_healthy": dict(thin=0.00, tip=0.00), "G1_wear1": dict(thin=0.10, tip=0.15), "G2_wear2": dict(thin=0.20, tip=0.30),
            "G3_wear3": dict(thin=0.30, tip=0.45), "G4_wear4": dict(thin=0.40, tip=0.60),
            "GX_chipped": dict(thin=0.00, tip=0.00, chip=(0, 0.6))}

def cyl(x, y, r, z0, z1): return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(r).extrude(z1 - z0)
def box(x0, x1, y0, y1, z0, z1): return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
def dd(x, y, d, af, z0, z1): return cyl(x, y, d / 2, z0, z1).intersect(box(x - d / 2 - 1, x + d / 2 + 1, y - af / 2, y + af / 2, z0, z1))
def cone(x, y, r1, r2, z0, h): return cq.Workplane("XY").add(cq.Solid.makeCone(r1, r2, h, cq.Vector(x, y, z0), cq.Vector(0, 0, 1)))
def slot(x, y, r, half, z0, z1): return cyl(x - half, y, r, z0, z1).union(cyl(x + half, y, r, z0, z1)).union(box(x - half, x + half, y - r, y + r, z0, z1))

def inv(a): return math.tan(a) - a
def gear_pts(z, thin, tip, chip=None):
    r = M * z / 2; rb = r * math.cos(PA); ra = r + M; rr = r - 1.25 * M
    hp = (math.pi * M / 2 - BL - thin) / (2 * r); ip = inv(math.acos(rb / r))
    half = lambda rho: hp - (inv(math.acos(rb / rho)) - ip)
    pol = lambda rho, a: (rho * math.cos(a), rho * math.sin(a))
    rs = max(rb, rr); hroot = half(rs)
    def tooth(cut):
        rt = ra - chip[1] * (ra - rr) if cut else ra
        re = rt if (cut or tip <= 0) else rt - tip
        R = []
        if rr < rb: R.append(pol(rr, -half(rb)))
        N = 8; R += [pol(rs + (re - rs) * k / N, -half(rs + (re - rs) * k / N)) for k in range(N + 1)]
        assert half(re) > 0, "tooth too thin"
        if not cut and tip > 0:
            ha = half(ra); off = max(ha - tip / ra, 0.0)
            P0 = pol(re, -half(re)); Cc = pol(ra, -ha); P2 = pol(ra, -off)
            for k in range(1, 6):
                t = k / 5; R.append(tuple((1 - t) ** 2 * P0[i] + 2 * (1 - t) * t * Cc[i] + t * t * P2[i] for i in (0, 1)))
        return R + [(x, -y) for (x, y) in reversed(R)]
    pts = []
    for i in range(z):
        c = 2 * math.pi * i / z; cut = chip is not None and i == chip[0]
        T = tooth(cut); co, si = math.cos(c), math.sin(c)
        pts += [(x * co - y * si, x * si + y * co) for (x, y) in T]
        a0 = c + hroot; a1 = c + 2 * math.pi / z - hroot
        pts += [pol(rr, a0 + (a1 - a0) * k / 4) for k in range(1, 4)]
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-6: out.append(p)
    return out

def gear_solid(z, thin, tip, chip=None, rot=0.0):
    pts = gear_pts(z, thin, tip, chip)
    if rot:
        co, si = math.cos(rot), math.sin(rot); pts = [(x * co - y * si, x * si + y * co) for (x, y) in pts]
    return cq.Workplane("XY").polyline(pts).close().extrude(GT)

# ---------------- parts, USE pose (frame L) ----------------
def input_gear(v):
    g = gear_solid(Z1, v["thin"], v["tip"], v.get("chip")).translate((0, 0, GZ0)).union(cyl(0, 0, HUB_IN_D / 2, 0, GZ0 + 0.01))
    g = g.cut(dd(0, 0, SHAFT_D + BORE_OFFSET, SHAFT_AF + BORE_OFFSET, ROUND_H, GZ1 + 1)).cut(cyl(0, 0, (SHAFT_D + BORE_OFFSET) / 2, -1, ROUND_H + 0.01))
    return g.cut(cyl(0, 0, 4.0, -1, 0.9))                                  # relief for the collar around the motor shaft

def output_gear(v):
    g = gear_solid(Z2, v["thin"], v["tip"], rot=math.pi + math.pi / Z2).translate((C, 0, GZ0))
    g = g.union(dd(C, 0, HUB_OUT_D, HUB_OUT_AF, GZ1 - 0.01, HUB_TOP))
    return g.cut(cyl(C, 0, BORE_OUT / 2, GZ0 - 1, HUB_TOP + 1))

def plate():
    def fb(x0, x1, y0, y1):
        b = box(x0, x1, y0, y1, 0, FL)
        try: return b.edges("|Z").fillet(2.0)
        except Exception: return b
    p = fb(-12, 36, -14, 14).union(cyl(C, 0, 11, 0, FL)).union(fb(C + 5, C + 20, -35, -8))
    p = p.cut(cyl(0, 0, HUB_IN_HOLE / 2, -1, FL + 1))
    for sy in (-1, 1):
        p = p.cut(slot(SCR_X, sy * SCR_Y, 1.7, SLOT, -1, FL + 1)).cut(slot(SCR_X, sy * SCR_Y, 3.7, SLOT, CB_FLOOR, FL + 1))
    for gx, gy in ((-6, 8), (-6, -8), (12, 0), (22.5, 0)): p = p.cut(cyl(gx, gy, 2.5, -1, FL + 1))          # glue ports
    p = p.cut(box(BLK_X[0] - 0.3, BLK_X[1] + 0.3, BLK_Y[0] - 0.3, BLK_Y[1] + 0.3, FL - RECESS, FL + 1))   # recess for the arm block
    return p.union(cyl(C, 0, BOSS_D / 2, FL - 0.5, GZ0)).union(cyl(C, 0, PIN_D / 2, FL - 0.5, PIN_TOP))

def arm():
    a = box(BLK_X[0], BLK_X[1], BLK_Y[0], BLK_Y[1], FL - RECESS, BEAM_Z1)
    a = a.union(box(BLK_X[0], BLK_X[0] + BEAM_T, BLK_Y[1] - 0.01, BEAM_TIP, BEAM_Z0, BEAM_Z1))
    g = (cq.Workplane("XY").workplane(offset=BEAM_Z0).polyline([(BLK_X[0] + BEAM_T, BLK_Y[1] + 4.0), (BLK_X[0] + BEAM_T, BLK_Y[1] + 0.01),
         (BLK_X[0] + BEAM_T + 4.0, BLK_Y[1] + 0.01)]).close().extrude(BEAM_Z1 - BEAM_Z0))      # root gusset on the outer side
    return a.union(g)

def load_cap(name):
    R = DRUM_R0 + LOAD_INTERF[name]
    c = cyl(0, 0, R, 1.0, CAP_H).union(cone(0, 0, R - 1.0, R, 0, 1.0))      # 1 mm x 45 deg lead-in on the bed side
    return c.cut(dd(0, 0, HUB_OUT_D + CAP_FIT, HUB_OUT_AF + CAP_FIT, -1, CAP_H + 1))

def keeper():
    return cyl(0, 0, KEEP_D / 2, 0, KEEP_H).cut(cyl(0, 0, (PIN_D + 0.4) / 2, -1, 1.9))

def fit_coupon():
    b = box(-4, 62, -8, 28, 0, 8)
    for i, o in enumerate([-0.1, 0.0, 0.1, 0.2, 0.3]):        # row 1: double-D bores for the motor shaft, 1..5 notches
        b = b.cut(dd(8 + 12 * i, 0, SHAFT_D + o, SHAFT_AF + o, -1, 9))
        for k in range(i + 1): b = b.cut(box(8 + 12 * i - 4 + 2.5 * k, 8 + 12 * i - 4 + 2.5 * k + 1.2, -8.5, -7.2, 4, 9))
    for i, o in enumerate([0.3, 0.5, 0.7]):                   # row 2: round bores for the output pin (pin = 6.0), plus a 6.0 pin stub
        b = b.cut(cyl(8 + 12 * i, 18, (PIN_D + o) / 2, -1, 9))
        for k in range(i + 1): b = b.cut(box(8 + 12 * i - 4 + 2.5 * k, 8 + 12 * i - 4 + 2.5 * k + 1.2, 27.2, 28.5, 4, 9))
    return b.union(cyl(50, 18, PIN_D / 2, 0, 14))

# ---------------- print poses ----------------
def flip_to_bed(w, ztop):      # rotate 180 deg about x so the +z face lies on the bed
    return w.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, ztop))

def gears_print(v):
    gi = flip_to_bed(input_gear(v), GZ1)                                       # gear face on the bed, hub up
    go = output_gear(v).translate((-C + 40.0, 0, -GZ0))                        # gear underside on the bed, hub up
    return cq.Compound.makeCompound([gi.val(), go.val()])

def arm_print():
    a = arm().rotate((0, 0, 0), (0, 1, 0), -90)                                # use x -> print z, use z -> print -x
    bb = a.val().BoundingBox()
    return a.translate((-bb.xmin, -bb.ymin, -bb.zmin))

# ---------------- rig placement + checks ----------------
def place(w, MCX, SHAFT_Y3, MTOP): return w.rotate((0, 0, 0), (0, 0, 1), 90).translate((MCX, SHAFT_Y3, MTOP))

def overhang_report(shape, thr=-0.72):
    import numpy as np, tempfile
    from stl import mesh
    p = os.path.join(tempfile.gettempdir(), "_oh.stl"); cq.exporters.export(shape, p, tolerance=0.02, angularTolerance=0.1)
    v = mesh.Mesh.from_file(p).vectors; n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]); a = np.linalg.norm(n, axis=1) / 2
    n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12); zc = v[:, :, 2].mean(1)
    sel = (n[:, 2] < thr) & (zc > 0.05); out = {}
    for z, ar in zip(np.round(zc[sel], 1), a[sel]): out[z] = out.get(z, 0) + ar
    return {z: round(ar, 1) for z, ar in sorted(out.items()) if ar > 0.5}

vol = lambda a, b: (lambda s: s.val().Volume() if s.vals() else 0.0)(a.intersect(b))
dist = lambda a, b: a.val().distance(b.val())

def bench_checks(name):
    """gear/plate/arm clearances in the bench pose (frame L); no enclosure needed"""
    v = VARIANTS[name]; P = plate(); GI = input_gear(v); GO = output_gear(v); A = arm(); K = keeper().translate((C, 0, KEEP_Z0))
    CAPS = {n: load_cap(n).translate((C, 0, GZ1)) for n in LOAD_INTERF}; r = {}
    r["gear_in_vs_plate_vol"], r["gear_out_vs_plate_vol"] = vol(GI, P), vol(GO, P)
    r["gear_in_plate_gap"], r["gear_out_plate_gap_(boss contact=0)"] = dist(GI, P), dist(GO, P)
    r["arm_vs_gears_gap"] = min(dist(A, GI), dist(A, GO)); r["arm_vs_plate_vol"] = vol(A, P)
    r["keeper_vs_hub_gap"] = dist(K, GO); r["cap_vs_gear_vol"] = max(vol(c, GO) for c in CAPS.values())
    r["cap_L1_L2_L3_vs_arm_interference_mm3"] = tuple(round(vol(c, A), 1) for c in CAPS.values())
    worst = 1e9; pitch = 360 / Z1
    for k in range(9):                                                                 # mesh sweep over one input tooth pitch
        th = pitch * k / 8
        a = GI.rotate((0, 0, 0), (0, 0, 1), th); b = GO.rotate((C, 0, 0), (C, 0, 1), -th * Z1 / Z2)
        iv = vol(a, b); worst = min(worst, dist(a, b)) if iv < 1e-6 else -iv
    r["mesh_min_gap"] = worst
    return r

def rig_checks():
    sys.path.insert(0, os.path.join(HERE, "..", "enclosure")); import build_v5 as E
    mo = cq.importers.importStep(os.path.join(HERE, "..", "motor_model", "dc_motor_5v_yellow.step"))
    mo = mo.intersect(cq.Workplane("XY").box(100, 100, 100, centered=(True, True, False)))          # lower stub removed (single-shaft motor)
    mo = mo.rotate((0, 0, 0), (0, 0, 1), 180).translate((E.MCX, -(E.PROBE_Y + 40.9), E.MZ0))
    MTOP = E.MZ0 + 18.8; SY3 = -E.SHAFT_Y; T = lambda w: place(w, E.MCX, SY3, MTOP)
    screws = cq.Workplane("XY")
    for sy in (-1, 1):
        s = (cyl(SCR_X, sy * SCR_Y, 3.5, CB_FLOOR, CB_FLOOR + 0.5).cut(cyl(SCR_X, sy * SCR_Y, 1.6, 0, 3))
             .union(cyl(SCR_X, sy * SCR_Y, 2.8, CB_FLOOR + 0.5, CB_FLOOR + 2.3)).union(cyl(SCR_X, sy * SCR_Y, 1.45, CB_FLOOR + 0.5 - 25, CB_FLOOR + 0.6)))
        screws = s if sy == -1 else screws.union(s)
    v = VARIANTS["G0_healthy"]
    parts = {"plate": T(plate()), "gear_in": T(input_gear(v)), "gear_out": T(output_gear(v)), "arm": T(arm()),
             "cap_L3": T(load_cap("L3").translate((C, 0, GZ1))), "keeper": T(keeper().translate((C, 0, KEEP_Z0)))}
    obst = {"slider": E.sl, "base": E.base, "motor": mo, "M3x25+washers": T(screws)}
    print("MTOP z", MTOP, " slider plate top", E.PL1, " screw tip z", round(MTOP + CB_FLOOR + 0.5 - 25, 2), " slider underside", E.PL0)
    print("overlap volumes mm3 (0 = clear; plate/motor and plate/screws touch only):")
    for pn, pw in parts.items():
        row = {on: round(vol(pw, ow), 2) for on, ow in obst.items()}
        print(f"  {pn:9s}", row)
    print("min distances to the enclosure, mm:")
    for pn, pw in parts.items(): print(f"  {pn:9s} slider {dist(pw, E.sl):6.2f}  base {dist(pw, E.base):6.2f}")
    bb = {pn: pw.val().BoundingBox() for pn, pw in parts.items()}
    print("rig extents x[%.1f..%.1f] y[%.1f..%.1f] z[%.1f..%.1f]  (slider x %.1f..%.1f, KiCad y %.1f..%.1f)" % (
        min(b.xmin for b in bb.values()), max(b.xmax for b in bb.values()), -max(b.ymax for b in bb.values()), -min(b.ymin for b in bb.values()),
        min(b.zmin for b in bb.values()), max(b.zmax for b in bb.values()), E.SX0, E.SX1, E.SY0, E.SY1))
    return parts

if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("--")] or list(VARIANTS)
    exp = lambda w, n: cq.exporters.export(w, os.path.join(OUT, n + ".stl"), tolerance=0.01, angularTolerance=0.1)
    for name in names:
        r = bench_checks(name); print(name, {k: (round(x, 3) if isinstance(x, float) else x) for k, x in r.items()})
        g = gears_print(VARIANTS[name]); exp(g, f"gears_{name}")
        cq.exporters.export(g, os.path.join(OUT, f"gears_{name}.step"))
        print("   overhang (z: mm2):", overhang_report(g))
    if not [a for a in sys.argv[1:] if not a.startswith("--")]:
        P = plate(); Ar = arm_print(); K = keeper()
        for n, w in (("plate", P), ("load_arm", Ar), ("keeper", K), ("fit_coupon", fit_coupon())) + tuple((f"load_cap_{n}", load_cap(n)) for n in LOAD_INTERF):
            exp(w, n); cq.exporters.export(w, os.path.join(OUT, n + ".step"))
            print(f"{n:12s} overhang:", overhang_report(w.val() if hasattr(w, 'val') else w), " bbox", [round(x, 1) for x in (lambda b: (b.xlen, b.ylen, b.zlen))(w.val().BoundingBox())])
    if "--rig" in sys.argv:
        parts = rig_checks()
        asm = cq.Compound.makeCompound([w.val() for w in parts.values()])
        cq.exporters.export(asm, os.path.join(OUT, "gearbox_on_rig_G0.step")); exp(asm, "gearbox_on_rig_G0")
    print("done ->", OUT)
