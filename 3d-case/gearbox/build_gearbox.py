"""machine_ecg gearbox test fixture, SUPPORT-FREE print-in-place version (v2).
Two printed spur gears on the BO motor shaft, progressive gear wear (5 variants + 1 chipped tooth), 3 friction load caps.
Units mm. Housing frame: z up from the print bed. Motor shaft axis = Z through the origin; the housing underside (z=0) sits on the
motor's top face, the motor body is below z=0 with its can toward -y. Output axis at (C, 0).

No-support rules used: every moving part sits ON the bed (z=0) with radial clearance only; the only overhangs are 45 deg cones
(collar + funnel) and short bridges (3 struts, ~14 mm, 1 mm above the output gear). Nothing floats on a vertical gap.
In use the output gear hangs 0.4 mm lower (collar rests in its funnel) and the input gear is pressed onto the motor shaft on a
0.6 mm spacer ring, so both gears end up within 1 mm of each other axially.
UNVERIFIED: motor shaft size/length and hole positions come from the downloaded model / typical TT motor. Measure the motor and
print gearbox_fit_coupon.stl first. Run: <venv>/Scripts/python.exe build_gearbox.py"""
import os, math, cadquery as cq
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)

# ---------------- motor (UNVERIFIED) ----------------
SHAFT_D, SHAFT_AF, SHAFT_LEN = 5.4, 3.7, 9.0      # double-D shaft typical of the yellow TT/BO motor
HOLE_DX, HOLE_Y, HOLE_D = 8.75, -20.6, 3.4        # motor M3 holes (17.5 apart, 20.6 toward the can); 3.4 = M3 clearance
# ---------------- gears ----------------
M, Z1, Z2, PA = 1.5, 18, 25, math.radians(20)     # module 1.5 (comfortable for a 0.4 nozzle); 18:25 = hunting-tooth pair (wear spreads over all teeth)
C = M * (Z1 + Z2) / 2 + 0.1                       # centre distance (+0.1 mm)
BL = 0.15                                         # backlash allowance per gear (tooth thinning) on top of wear
GT = 6.0                                          # gear thickness; gears print on the bed: z 0..6
BORE_OFFSET = 0.10                                # input-gear bore = shaft + this; tune with the coupon
SPACER_T = 0.6                                    # ring under the input gear on the motor shaft
HANG = 0.4                                        # output gear hangs this far when its collar sits in the funnel
RA1, RA2 = M * Z1 / 2 + M, M * Z2 / 2 + M         # tip radii
# ---------------- housing ----------------
FL = 3.0                                          # plate thickness (z 0..3); gears are in pockets in it
POCK = 0.6                                        # radial clearance gear <-> pocket
BZ0, BZ1 = GT + 1.0, GT + 5.0                     # struts: underside 1 mm above the gears, top 5 mm above
SLV_Z1 = BZ0 + 12.0                               # bearing sleeve top (12 mm bearing length)
OSH_D, OSH_CLR = 5.0, 0.25                        # output shaft dia; radial clearance in the sleeve
FUN_D = 2.0                                       # 45 deg funnel on top of the sleeve; collar cone sits in it with HANG clearance
CAP_Z0, CAP_H = SLV_Z1 + 1.0, 8.0                 # load cap sits on the collar head
SH_Z1 = CAP_Z0 + CAP_H + 4.0                      # shaft top
STUB_AF = 4.0                                     # double-D flats of the stub (cap torque)
PIL = RA2 + POCK + 4.5                            # pillar distance from the output axis (outside the output-gear pocket)
# ---------------- loads ----------------
DRUM_R0 = 10.0                                    # leaf face is tangent to this radius: interference 0
LOAD_INTERF = {"L1": 0.2, "L2": 0.4, "L3": 0.6}   # drum radius = DRUM_R0 + interference (tune by measured motor current)
CAP_FIT = 0.10
LEAF_T, LEAF_W = 1.6, 10.0                        # vertical flexure leaf standing on the +x strut
# ---------------- wear stages ----------------
VARIANTS = {"G0_healthy": dict(thin=0.00, tip=0.00), "G1_wear1": dict(thin=0.10, tip=0.15), "G2_wear2": dict(thin=0.20, tip=0.30),
            "G3_wear3": dict(thin=0.30, tip=0.45), "G4_wear4": dict(thin=0.40, tip=0.60),
            "GX_chipped": dict(thin=0.00, tip=0.00, chip=(0, 0.6))}   # chip = (input-gear tooth index, fraction of tooth height removed)
SPACER_XY = (6.0, 24.5)

def cyl(x, y, r, z0, z1): return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(r).extrude(z1 - z0)
def box(x0, x1, y0, y1, z0, z1): return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
def dd(x, y, d, af, z0, z1): return cyl(x, y, d / 2, z0, z1).intersect(box(x - d / 2 - 1, x + d / 2 + 1, y - af / 2, y + af / 2, z0, z1))
def cone(x, y, r1, r2, z0, h): return cq.Workplane("XY").add(cq.Solid.makeCone(r1, r2, h, cq.Vector(x, y, z0), cq.Vector(0, 0, 1)))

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
        a0 = c + hroot; a1 = c + 2 * math.pi / z - hroot       # root arc to the next tooth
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

def input_gear(v):
    g = gear_solid(Z1, v["thin"], v["tip"], v.get("chip"))
    g = g.cut(dd(0, 0, SHAFT_D + BORE_OFFSET, SHAFT_AF + BORE_OFFSET, -1, GT + 1))
    return g.cut(cone(0, 0, 3.4, SHAFT_D / 2, 0, 1.2))      # 45 deg lead-in on the bed side (prints as a 45 deg overhang)

def spacer_ring():
    return cyl(*SPACER_XY, 5.5, 0, SPACER_T).cut(cyl(*SPACER_XY, 3.2, -1, SPACER_T + 1))

SLV_BORE = OSH_D / 2 + OSH_CLR
Z_CONE0 = (SLV_Z1 - FUN_D) + (OSH_D / 2 - SLV_BORE) + HANG    # collar cone start (r = shaft radius), HANG above the funnel surface
def output_gear(v):
    g = gear_solid(Z2, v["thin"], v["tip"], rot=math.pi + math.pi / Z2).translate((C, 0, 0))
    ax = cyl(C, 0, OSH_D / 2, GT - 0.5, Z_CONE0 + 0.01)
    ax = ax.union(cone(C, 0, OSH_D / 2, OSH_D / 2 + 2.0, Z_CONE0, 2.0)).union(cyl(C, 0, OSH_D / 2 + 2.0, Z_CONE0 + 2.0, CAP_Z0))   # 45 deg collar + head
    stub = cyl(C, 0, OSH_D / 2, CAP_Z0 - 0.5, SH_Z1)
    for x0, x1 in ((C + STUB_AF / 2, C + STUB_AF / 2 + 4), (C - STUB_AF / 2 - 4, C - STUB_AF / 2)): stub = stub.cut(box(x0, x1, -4, 4, CAP_Z0, SH_Z1 + 1))
    return g.union(ax).union(stub)

def housing(label):
    h = box(-19, C + PIL + 3.5 + 1.5, -31, 32, 0, FL)                               # plate
    h = h.cut(cyl(0, 0, RA1 + POCK, -1, FL + 1)).cut(cyl(C, 0, RA2 + POCK, -1, FL + 1)).cut(cyl(*SPACER_XY, 5.5 + 0.5, -1, FL + 1))
    for sx in (-1, 1): h = h.cut(cyl(sx * HOLE_DX, HOLE_Y, HOLE_D / 2, -1, FL + 1))
    pil = [(C, PIL), (C, -PIL), (C + PIL, 0)]
    for px, py in pil: h = h.union(cyl(px, py, 3.5, FL - 0.5, BZ1))
    h = h.union(box(C - 3.5, C + 3.5, -PIL, PIL, BZ0, BZ1)).union(box(C, C + PIL, -LEAF_W / 2, LEAF_W / 2, BZ0, BZ1))     # 3 struts
    h = h.union(cyl(C, 0, 7.5, BZ0, SLV_Z1))                                         # bearing sleeve
    h = h.cut(cone(C, 0, SLV_BORE, SLV_BORE + FUN_D, SLV_Z1 - FUN_D, FUN_D)).cut(cyl(C, 0, SLV_BORE, BZ0 - 1, SLV_Z1 + 1))
    h = h.union(box(C + DRUM_R0, C + DRUM_R0 + LEAF_T, -LEAF_W / 2, LEAF_W / 2, BZ1 - 0.5, CAP_Z0 + CAP_H))              # flexure leaf (vertical wall)
    try:
        t = cq.Workplane("XY").workplane(offset=FL - 0.6).center(0, -27).text(label[:2], 3.5, 1.0, combine=False); h = h.cut(t)
    except Exception as e: print("label skipped:", e)
    return h

def load_cap(name):
    R = DRUM_R0 + LOAD_INTERF[name]
    return cyl(0, 0, R, 0, CAP_H).cut(dd(0, 0, OSH_D + CAP_FIT, STUB_AF + CAP_FIT, -1, CAP_H + 1))

def fit_coupon():
    offs = [-0.1, 0.0, 0.1, 0.2, 0.3]; b = box(-4, 62, -8, 8, 0, 8)
    for i, o in enumerate(offs):
        b = b.cut(dd(8 + 12 * i, 0, SHAFT_D + o, SHAFT_AF + o, -1, 9))
        for k in range(i + 1): b = b.cut(box(8 + 12 * i - 4 + 2.5 * k, 8 + 12 * i - 4 + 2.5 * k + 1.2, -8.5, -7.2, 4, 9))   # k+1 notches = bore number
    return b

def checks(name):
    v = VARIANTS[name]; H = housing(name); G1 = input_gear(v); G2 = output_gear(v); SP = spacer_ring(); res = {}
    d = lambda a, b: a.val().distance(b.val())
    vol = lambda a, b: (lambda s: s.val().Volume() if s.vals() else 0.0)(a.intersect(b))
    res["print_min_dist"] = min(d(G1, H), d(G2, H), d(SP, H), d(G1, G2), d(G1, SP))     # everything printed in place must be separated
    res["print_vol"] = vol(G1, H) + vol(G2, H) + vol(SP, H) + vol(G1, G2)
    G1u = G1.translate((0, 0, SPACER_T)); G2h = G2.translate((0, 0, -HANG + 0.02))        # operating pose (0.02: avoid exact contact)
    res["use_vol_G2_H"], res["use_vol_G1_H"] = vol(G2h, H), vol(G1u, H)
    worst = 1e9; pitch = 360 / Z1
    for k in range(9):                                                                 # sweep one input-gear tooth pitch in the operating pose
        th = pitch * k / 8
        a = G1u.rotate((0, 0, 0), (0, 0, 1), th); b = G2h.rotate((C, 0, 0), (C, 0, 1), -th * Z1 / Z2)
        iv = vol(a, b); worst = min(worst, d(a, b)) if iv < 1e-6 else -iv
    res["use_mesh_min_gap"] = worst
    return H, G1, G2, SP, res

def overhang_report(path, thr=-0.72):
    import numpy as np
    from stl import mesh
    v = mesh.Mesh.from_file(path).vectors; n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]); a = np.linalg.norm(n, axis=1) / 2
    n = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12); zc = v[:, :, 2].mean(1)
    sel = (n[:, 2] < thr) & (zc > 0.05); out = {}
    for z, ar in zip(np.round(zc[sel], 1), a[sel]): out[z] = out.get(z, 0) + ar
    return {z: round(ar, 1) for z, ar in sorted(out.items()) if ar > 0.5}

if __name__ == "__main__":
    import sys
    names = sys.argv[1:] or list(VARIANTS)
    for name in names:
        H, G1, G2, SP, res = checks(name)
        print(name, {k: round(x, 3) for k, x in res.items()})
        p = os.path.join(OUT, f"gearbox_{name}.stl")
        cq.exporters.export(cq.Compound.makeCompound([H.val(), G1.val(), G2.val(), SP.val()]), p, tolerance=0.01, angularTolerance=0.1)
        if name == "G0_healthy":
            print("overhang facets (z: area mm2) beyond 45 deg:", overhang_report(p))
            cq.exporters.export(cq.Compound.makeCompound([H.val(), G1.val(), G2.val(), SP.val()]), os.path.join(OUT, "gearbox_G0_healthy.step"))
    if not sys.argv[1:]:
        for n in LOAD_INTERF: cq.exporters.export(load_cap(n), os.path.join(OUT, f"load_cap_{n}.stl"), tolerance=0.01, angularTolerance=0.1)
        cq.exporters.export(fit_coupon(), os.path.join(OUT, "gearbox_fit_coupon.stl"), tolerance=0.01, angularTolerance=0.1)
    print("done ->", OUT)
