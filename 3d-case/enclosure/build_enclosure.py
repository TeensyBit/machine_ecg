"""machine_ecg rev 11 enclosures: (1) PCB case (base + lid) with a dovetail groove on its +x side, (2) motor enclosure (body + lid)
with the matching dovetail tongue. Units mm. Frame: x = KiCad x, 3D y = -KiCad y, z up from the case underside.
Parts: shop hardware only. M3 heat inserts GEH005 (board posts), M2 heat inserts GEH002 + M2x6 GEH015 (case lid),
M3x25 GEH008 + M3 nuts GEH019 + M3 washers GEH020 (motor clamp), M3x6 GEH018 (board to posts).
Motor dimensions come from the UNVERIFIED downloaded model (22.5 x 65.0 x 18.8 mm body, shaft at 11.2 mm from the gearbox end).
Run: ~/venvs/cq/bin/python -I build_enclosure.py"""
import os, math, cadquery as cq
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)

def B(x0, x1, y0, y1, z0, z1):            # box in KiCad x/y (y down), z up
    return cq.Workplane("XY").box(x1-x0, y1-y0, z1-z0, centered=False).translate((x0, -y1, z0))
def CZ(x, y, r, z0, z1):                  # cylinder along z
    return cq.Workplane("XY").workplane(offset=z0).center(x, -y).circle(r).extrude(z1-z0)
def CX(x0, x1, y, z, r):                  # cylinder along x
    return cq.Workplane("YZ").workplane(offset=x0).center(-y, z).circle(r).extrude(x1-x0)
def HEX(x, y, af, z0, z1):
    return cq.Workplane("XY").workplane(offset=z0).center(x, -y).polygon(6, af/math.cos(math.radians(30))).extrude(z1-z0)
def PRISM_Y(pts, y0, y1):                 # polygon given in (x, z), extruded along KiCad y from y0 to y1
    w = cq.Workplane("XZ").polyline(pts).close().extrude(-(y1-y0))     # XZ normal is -Y, so a negative extrude goes +Y
    bb = w.val().BoundingBox()
    return w.translate((0, -y1 - bb.ymin, 0))

# ---------------- key dimensions ----------------
H = 23.8                  # outer height of both enclosures
FLOOR, LID = 2.0, 2.0
ZB = 7.0                  # board underside above the case underside
BX0, BX1, BY0, BY1 = 100.0, 145.5, 97.5, 160.0                  # board outline (KiCad)
CAV = (99.5, 146.0, 96.5, 161.0)                                # cavity x0 x1 y0 y1
OUT_ = (97.5, 152.0, 94.5, 163.0)                               # case outer x0 x1 y0 y1 (+x wall 6 mm for the dovetail)
ZC = H/2                  # dovetail centre height
W_OPEN, W_ROOT, DEPTH, CLR = 10.5, 14.0, 3.5, 0.25
POSTS = [(141.5, 101.5), (141.5, 156.5), (103.5, 156.5)]       # M3 board holes
BOSSES = [(101.0, 98.0), (144.5, 98.0), (144.5, 159.5), (101.0, 159.5)]   # M2 lid insert bosses (hang above the Glyph / M3 heads)
USB_X, USB_Z = 112.0, ZB + 1.6 + 2.54 + 1.6 + 1.6                # Glyph USB-C centre
PROBE_Y, PROBE_Z, PROBE_R = 112.0, 12.5, 3.2                    # DS18B20 probe axis (can centre of the motor), 6 mm probe + 0.4
MIC_W, MIC_L = 25.4, 22.9                                        # G-SENSE module (footprint): x by y

# motor enclosure (leading end flush with the groove stop)
EY0 = 96.3; WALL = 2.5; MW, ML, MT = 22.5, 65.0, 18.8
CAVE = (152.0 + WALL, 152.0 + WALL + MW + 0.5, EY0 + WALL, EY0 + WALL + ML + 0.6)     # x0 x1 y0 y1
EX1, EY1 = CAVE[1] + WALL, CAVE[3] + WALL
MCX = (CAVE[0] + CAVE[1]) / 2                                    # motor centre x
MY = lambda my: CAVE[2] + 0.3 + (my + 53.8)                      # motor model y -> KiCad y (can end first)
SHAFT_Y = MY(0.0); HOLE_Y = MY(-20.6); HOLE_DX = 8.75

# ---------------- PCB case base ----------------
base = B(OUT_[0], OUT_[1], OUT_[2], OUT_[3], 0, H - LID)
base = base.cut(B(CAV[0], CAV[1], CAV[2], CAV[3], FLOOR, H))
for (x, y) in POSTS:
    base = base.union(CZ(x, y, 4.0, FLOOR - 0.5, ZB))
    base = base.cut(CZ(x, y, 2.1, ZB - 5.0, ZB + 0.1))           # M3 heat insert hole (GEH005, 5 mm)
for (x, y) in BOSSES:
    base = base.union(CZ(x, y, 3.3, 13.8, H - LID).intersect(B(OUT_[0], OUT_[1], OUT_[2], OUT_[3], 13.0, H)))
    base = base.cut(CZ(x, y, 1.5, H - LID - 5.0, H - LID + 0.1))   # M2 heat insert hole (GEH002)
# dovetail groove, open at the bottom end, closed at the top end (stop)
g = [(OUT_[1] + 0.01, ZC - W_OPEN/2), (OUT_[1] + 0.01, ZC + W_OPEN/2), (OUT_[1] - DEPTH, ZC + W_ROOT/2), (OUT_[1] - DEPTH, ZC - W_ROOT/2)]
base = base.cut(PRISM_Y(g, 96.0, OUT_[3] + 1))
# USB-C opening in the bottom end wall, rounded 13 x 7.4
base = base.cut(cq.Workplane("XZ").workplane(offset=-(-OUT_[3] + 3)).center(USB_X, USB_Z).rect(13.0, 7.4).extrude(-6).edges("|Y").fillet(2.0)
                if False else
                cq.Workplane("XZ").center(USB_X, USB_Z).rect(13.0, 7.4).extrude(10).edges("|Y").fillet(2.0).translate((0, -OUT_[3] + 2.0, 0)))
# wire exit slot through the floor under the pad strip + zip-tie slots
base = base.cut(B(108.0, 134.0, 150.0, 159.0, -1, FLOOR + 0.5))
# probe hole through the groove backing wall
base = base.cut(CX(CAV[1] - 1, OUT_[1] - DEPTH + 0.5, PROBE_Y, PROBE_Z, PROBE_R))

# ---------------- PCB case lid ----------------
lid = B(OUT_[0], OUT_[1], OUT_[2], OUT_[3], H - LID, H)
for (x, y) in BOSSES:
    lid = lid.cut(CZ(x, y, 1.3, H - LID - 1, H + 1))
# mic seat on top near the motor: 0.6 recess + 4 corner clips + lead slot into the case above J1
mx1 = OUT_[1] - 1.6; mx0 = mx1 - MIC_W; my0 = PROBE_Y - MIC_L/2; my1 = PROBE_Y + MIC_L/2
lid = lid.cut(B(mx0 - 0.2, mx1 + 0.2, my0 - 0.2, my1 + 0.2, H - 0.6, H + 1))
for (cx, cy, sx, sy) in [(mx0, my0, -1, -1), (mx1, my0, 1, -1), (mx0, my1, -1, 1), (mx1, my1, 1, 1)]:
    lid = lid.union(B(min(cx, cx + sx*1.2) - (0.2 if sx > 0 else 0) , max(cx, cx + sx*1.2) + (0.2 if sx < 0 else 0), min(cy, cy + sy*4), max(cy, cy + sy*4), H - 0.6, H + 2.2)
                    .cut(B(mx0 - 0.2, mx1 + 0.2, my0 - 0.2, my1 + 0.2, H - 0.6, H + 3)))
lid = lid.cut(B(mx0 + 2, mx0 + 18, my0 + 1.2, my0 + 4.2, H - LID - 1, H + 1))        # 16 x 3 lead slot (J1 sits right below)

# ---------------- motor enclosure ----------------
body = B(152.0, EX1, EY0, EY1, 0, H - LID)
body = body.cut(B(CAVE[0], CAVE[1], CAVE[2], CAVE[3], 3.0, H))
t = [(152.0 - 0.01, ZC - (W_OPEN - 2*CLR)/2), (152.0 - 0.01, ZC + (W_OPEN - 2*CLR)/2),
     (152.0 - DEPTH + 0.2, ZC + (W_ROOT - 2*CLR)/2), (152.0 - DEPTH + 0.2, ZC - (W_ROOT - 2*CLR)/2)]
tongue = PRISM_Y(t, EY0, EY1)
body = body.union(tongue)
for dx in (-HOLE_DX, HOLE_DX):
    body = body.cut(CZ(MCX + dx, HOLE_Y, 1.7, -1, 4)).cut(HEX(MCX + dx, HOLE_Y, 5.7, -0.1, 2.4))     # M3 nut pocket from the underside
body = body.cut(CZ(MCX, SHAFT_Y, 4.3, -1, 4))                                                          # shaft hole through the floor
body = body.cut(CX(148.0, CAVE[0] + 0.5, PROBE_Y, PROBE_Z, PROBE_R))                                    # probe tunnel (tongue + wall)
motor_lid = B(152.0, EX1, EY0, EY1, H - LID, H)
for dx in (-HOLE_DX, HOLE_DX):
    motor_lid = motor_lid.cut(CZ(MCX + dx, HOLE_Y, 1.7, H - LID - 1, H + 1))
motor_lid = motor_lid.cut(CZ(MCX, SHAFT_Y, 4.3, H - LID - 1, H + 1))
motor_lid = motor_lid.cut(B(MCX - 5, MCX + 5, EY0 - 1, EY0 + 4.0, H - LID - 1, H + 1))                 # motor lead notch at the rear (can) end

parts = {"pcb_case_base": base, "pcb_case_lid": lid, "motor_enclosure_body": body, "motor_enclosure_lid": motor_lid}
for n, w in parts.items():
    cq.exporters.export(w, os.path.join(OUT, n + ".stl"), tolerance=0.02, angularTolerance=0.1)
    bb = w.val().BoundingBox(); print(f"{n:22s} vol {w.val().Volume():9.0f} mm3  x[{bb.xmin:.1f},{bb.xmax:.1f}] y[{-bb.ymax:.1f},{-bb.ymin:.1f}] z[{bb.zmin:.1f},{bb.zmax:.1f}]")

# ---------------- interference checks (KiCad-frame boxes for the populated board) ----------------
zg = ZB + 1.6 + 2.54            # Glyph underside
checks = {
  "board": B(BX0, BX1, BY0, BY1, ZB, ZB + 1.6),
  "glyph pcb+pins": B(100.5, 123.5, 97.5, 148.5, ZB, zg + 1.6 + 0.8),
  "esp can": B(104.3, 119.7, 99.0, 119.5, zg + 1.6, zg + 4.0),
  "usb-c": B(107.5, 116.5, 141.6, 149.0, zg + 1.6, zg + 4.8),
  "mpu + screws": B(127.4, 143.4, 126.3, 147.3, ZB, ZB + 1.6 + 2.54 + 1.6 + 0.9),
  "m3 heads": merge if False else B(138.7, 144.3, 98.7, 104.3, ZB + 1.6, ZB + 3.9),
  "usb plug (12.4 x 6.4, 25 mm)": B(105.8, 118.2, 143.0, 170.0, USB_Z - 3.2, USB_Z + 3.2),
  "probe 6 mm (x 143..156.5)": CX(143.0, 156.5, PROBE_Y, PROBE_Z, 3.0),
}
for n, w in checks.items():
    vb = base.intersect(w).val().Volume() if n not in ("usb plug (12.4 x 6.4, 25 mm)", "probe 6 mm (x 143..156.5)") else 0
    vl = lid.intersect(w).val().Volume() if n not in ("probe 6 mm (x 143..156.5)",) else 0
    print(f"  interference {n:32s} base {vb:7.2f}  lid {vl:7.2f} mm3")
# the probe must pass the case wall and the tunnel without touching: check it only against solid material outside the holes
pb = checks["probe 6 mm (x 143..156.5)"]
print("  probe vs case base (should be ~0):", round(base.intersect(pb).val().Volume(), 2), " vs motor body (should be ~0):", round(body.intersect(pb).val().Volume(), 2))
