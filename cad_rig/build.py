"""machine_ecg test rig v3: bare (de-geared) BO motor rig + puck mount. All dimensions mm. Global frame: x right, y back, z up; base bottom z=0."""
import numpy as np, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from meshkit import *

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
P = dict(
    base_x=170, base_y=110, base_t=6,
    plate_ox=10, plate_oy=15, plate_z0=14, plate_t=4,        # machine plate origin in global, underside z
    spring_len=10, bolt_pts=[(8,8),(130,8),(8,72),(130,72)],  # plate-local
    puck=(100.8, 70.8, 36.0), puck_loc=(1.5, 4.6),            # puck outer size; lower-left in plate-local
    cradle_x=(104, 138), cradle_y_c=40, cradle_w=32,          # plate-local
    zc=9.0, cap_t=10.0,                                       # motor axis height above plate top; cap thickness
    motor=dict(R=10.2, flat=7.7, L=25.0, shaft_d=2.0, shaft_l=8.0),
    clr=0.15, screw_dx=(6, 28), screw_dy=13.3, screw_hole=3.4,
    rotor=dict(R=15.0, disc_t=3.5, hub_d=8.0, hub_l=6.0, bore=1.9, nuts=6, nut_r=9.5, nut_af=5.8, nut_depth=2.4),
)
PX, PY, PZ0, PT = P['plate_ox'], P['plate_oy'], P['plate_z0'], P['plate_t']
PZ1 = PZ0 + PT                       # plate top (global z)
AXZ = PZ1 + P['zc']                  # motor axis global z
AXY = PY + P['cradle_y_c']           # motor axis global y
M = P['motor']

def clip(poly, axis, lo, hi):
    """Sutherland-Hodgman clip of a polygon to lo<=coord[axis]<=hi."""
    def one(poly, keep, edge):
        out = []
        for i in range(len(poly)):
            a, b = poly[i], poly[(i+1) % len(poly)]
            ia, ib = keep(a), keep(b)
            if ia: out.append(a)
            if ia != ib:
                t = (edge - a[axis])/(b[axis]-a[axis]); out.append(a + (b-a)*t)
        return np.array(out)
    poly = one(poly, lambda p: p[axis] >= lo, lo)
    if len(poly) < 3: return None
    poly = one(poly, lambda p: p[axis] <= hi, hi)
    return poly if len(poly) >= 3 else None

def can_profile_half(sign, R, flat, zc_rel, outer_w, top):
    """Profile in (y,z) local to the clamp: sign=-1 lower half-body (z from 0 to zc_rel), +1 cap (zc_rel to zc_rel+top)."""
    # pocket outline for the can (R+clr, flats +/-flat+clr) on one side of the axis
    Rr, fl = R+P['clr'], flat+P['clr']
    ang = np.linspace(0, np.pi, 40)
    pocket = []
    for a in ang:           # from +y side around to -y side
        y = Rr*np.cos(a); z = Rr*np.sin(a)
        pocket.append((y, min(z, fl)))
    pocket = np.array(pocket)                      # upper half, y from +Rr to -Rr
    if sign < 0:    # body: notch opens upward, pocket below axis
        pk = np.c_[pocket[:,0], -pocket[:,1]]       # lower half, y from +R to -R
        pts = [(-outer_w, 0), (outer_w, 0), (outer_w, zc_rel), (Rr, zc_rel)]
        pts += [(y, zc_rel+z) for y, z in pk]
        pts += [(-Rr, zc_rel), (-outer_w, zc_rel)]
        # the loop above goes: bottom-left -> bottom-right -> up right side -> left along top to the pocket -> around pocket -> left top
        return np.array(pts, float)
    pk = pocket                                      # upper half, +R -> -R, notch opens downward
    pts = [(-outer_w, zc_rel), (-Rr, zc_rel)]
    pts += [(y, zc_rel+z) for y, z in pk[::-1]]      # from -R to +R through the top of the pocket
    pts += [(Rr, zc_rel), (outer_w, zc_rel), (outer_w, zc_rel+top), (-outer_w, zc_rel+top)]
    return np.array(pts, float)

def clamp_half(sign):
    x0, x1 = PX+P['cradle_x'][0], PX+P['cradle_x'][1]
    w = P['cradle_w']/2
    prof = can_profile_half(sign, M['R'], M['flat'], P['zc'], w, P['cap_t'])
    # pieces: split at screw hole strips so square 3.4 mm holes exist
    h = P['screw_hole']/2; sy = P['screw_dy']
    xs = sorted([x0, x1] + [PX+P['cradle_x'][0]+d+s*h for d in P['screw_dx'] for s in (-1, 1)])
    shells = []
    for i in range(len(xs)-1):
        a, b = xs[i], xs[i+1]
        mid = 0.5*(a+b)
        has_hole = any(abs(mid-(PX+P['cradle_x'][0]+d)) < h for d in P['screw_dx'])
        pieces = []
        if has_hole:
            for lo, hi in [(-w, -sy-h), (-sy+h, sy-h), (sy+h, w)]:
                q = clip(prof, 0, lo, hi)
                if q is not None: pieces.append(q)
            # note: the -sy+h..sy-h piece is the one with the pocket; the outer strips carry no pocket
            # (hole strips at y=+-sy leave 3.4 mm square holes)
            # but the strip between -sy+h and sy-h still covers the pocket: fine
            # add the two strips between the holes and the pocket? the pocket lies in |y|<R+clr<sy-h, so it is inside the middle piece.
        else:
            pieces = [prof]
        for q in pieces:
            shells.append(solid(q, [], a, b, 'x', ds=1.0, shift=(0,0,0)))
    # shift profile (y,z-local) -> global: y += AXY, z += PZ1
    out = []
    for s in shells:
        s = s.copy(); s[:,:,1] += AXY; s[:,:,2] += PZ1; out.append(s)
    return out

def plate_outline():
    return np.array([(0,0),(158,0),(158,16),(138,16),(138,80),(0,80)], float)

def build():
    parts = {}
    # ---------------- base plate: counterbores for bolt heads under the base ----------------
    base_o = rect(0, 0, P['base_x'], P['base_y'])
    bolts = [(PX+u, PY+v) for u, v in P['bolt_pts']]
    cb = [circle(x, y, 3.2, 28) for x, y in bolts]; th = [circle(x, y, 1.7, 20) for x, y in bolts]
    parts['base_plate'] = dict(shells=[solid(base_o, cb, 0, 2.2, ds=3), solid(base_o, th, 2.2, P['base_t'], ds=3)],
                               color=(0.30,0.33,0.38), printed=True, note="print flat; M3 bolt heads sit in the bottom counterbores")
    # ---------------- machine plate (floats on springs): L shape; bottom layer has hex nut pockets ----------------
    po = plate_outline() + np.array([PX, PY])
    scr = [(PX+P['cradle_x'][0]+d, AXY+s*P['screw_dy']) for d in P['screw_dx'] for s in (-1, 1)]
    spr = [circle(x, y, 1.9, 20) for x, y in bolts]
    slots = [rect(PX+sx-3, PY+sy-1.5, PX+sx+3, PY+sy+1.5) for sx in (30, 75) for sy in (2.2, 77.8)]
    hexes = [hexagon(x, y, 5.9, 0) for x, y in scr]
    scr_h = [circle(x, y, 1.7, 20) for x, y in scr]
    A = solid(po, hexes + spr + slots, PZ0, PZ0+2.6, ds=2.5)
    B = solid(po, scr_h + spr + slots, PZ0+2.6, PZ1, ds=2.5)
    # puck locator lips (4 corner L brackets, 2.5 mm high, 0.4 mm clearance)
    px0, py0 = PX+P['puck_loc'][0]-0.4, PY+P['puck_loc'][1]-0.4
    px1, py1 = px0+P['puck'][0]+0.8, py0+P['puck'][1]+0.8
    t, arm = 2.0, 16
    def Lc(cx, cy, sx, sy):
        pts = [(cx,cy),(cx+sx*arm,cy),(cx+sx*arm,cy+sy*t),(cx+sx*t,cy+sy*t),(cx+sx*t,cy+sy*arm),(cx,cy+sy*arm)]
        # corner point lies *outside* the footprint: shift outward by t
        pts = [(x - sx*t, y - sy*t) for x, y in pts]
        return np.array(pts, float)
    lips = [solid(orient(Lc(cx, cy, sx, sy), True), [], PZ1, PZ1+2.5, ds=3) for cx, sx in ((px0, 1), (px1, -1)) for cy, sy in ((py0, 1), (py1, -1))]
    parts['machine_plate'] = dict(shells=[A, B]+lips, color=(0.20,0.45,0.78), printed=True,
                                  note="print flat, top up; hex pockets on the underside take the 4 clamp nuts; slots are for cable-tie straps")
    # ---------------- motor cradle: body + cap ----------------
    parts['motor_cradle_body'] = dict(shells=clamp_half(-1), color=(0.95,0.60,0.15), printed=True, note="print flat on its bottom face; pocket opens upward")
    parts['motor_cradle_cap'] = dict(shells=[s.copy() for s in clamp_half(+1)], color=(0.95,0.75,0.25), printed=True, note="print upside-down (pocket side up is not needed; flat top on the bed)")
    # ---------------- rotor (fan/flywheel): disc with 6 hex nut pockets, hub with 1.9 mm bore ----------------
    r = P['rotor']
    cx, cz = AXY, AXZ
    xh0 = PX+138+1.0                  # hub start: 1 mm beyond plate end, plate-local x=138
    nutp = [hexagon(cx + r['nut_r']*np.cos(a), cz + r['nut_r']*np.sin(a), r['nut_af'], np.degrees(a)) for a in np.linspace(np.pi/6, 2*np.pi+np.pi/6, r['nuts'], endpoint=False)]
    disc_x0 = xh0 + (r['hub_l']-r['disc_t'])/2
    bore = circle(cx, cz, r['bore']/2, 24)
    shell_d1 = solid(circle(cx, cz, r['R'], 72), [bore], disc_x0, disc_x0 + r['disc_t']-r['nut_depth'], 'x', ds=2.0)
    shell_d2 = solid(circle(cx, cz, r['R'], 72), [bore]+nutp, disc_x0 + r['disc_t']-r['nut_depth'], disc_x0 + r['disc_t'], 'x', ds=1.5)
    hub1 = solid(circle(cx, cz, r['hub_d']/2, 32), [bore], xh0, disc_x0, 'x', ds=1.0)
    hub2 = solid(circle(cx, cz, r['hub_d']/2, 32), [bore], disc_x0 + r['disc_t'], xh0 + r['hub_l'], 'x', ds=1.0)
    parts['rotor'] = dict(shells=[shell_d1, shell_d2, hub1, hub2], color=(0.85,0.30,0.30), printed=True,
                          note="print with the nut-pocket face up; press on the 2 mm shaft (add a drop of Anabond if loose)")
    # ---------------- brake post + pad ----------------
    bx = (PX+148, PX+158); bz0, bz1 = PZ1, AXZ+7
    bp = rect(bx[0], bz0, bx[1], bz1)
    bhole = circle((bx[0]+bx[1])/2, AXZ, 1.45, 24)
    parts['brake_post'] = dict(shells=[solid(bp, [bhole], PY+3, PY+15, 'y', ds=1.5)], color=(0.55,0.35,0.75), printed=True,
                               note="epoxy to the plate tab; M3 screw threads into the 2.9 mm hole (self-tap)")
    pad = rect((bx[0]+bx[1])/2-5, AXZ-5, (bx[0]+bx[1])/2+5, AXZ+5)
    parts['brake_pad'] = dict(shells=[solid(pad, [circle((bx[0]+bx[1])/2, AXZ, 1.6, 20)], PY+20, PY+24, 'y', ds=1.5)], color=(0.40,0.40,0.45), printed=True,
                              note="glue a 1 mm felt / rubber strip on the rotor-facing side")
    # ---------------- power deck ----------------
    dk = rect(0, 0, 120, 70)
    dslots = [rect(x-3, y-1.5, x+3, y+1.5) for x in (20, 60, 100) for y in (12, 22, 48, 58)]
    parts['power_deck'] = dict(shells=[solid(dk, dslots, 0, 3, ds=3)], color=(0.35,0.55,0.40), printed=True,
                               note="strap the buck module, INA219 board and the perfboard down with cable ties through the slots")
    # ---------------- non-printed proxies (render only) ----------------
    can = []
    ang = np.linspace(0, 2*np.pi, 90, endpoint=False)
    prof = np.array([(M['R']*np.cos(a), np.clip(M['R']*np.sin(a), -M['flat'], M['flat'])) for a in ang])
    prof = orient(prof, True)
    mx1 = PX+P['cradle_x'][1]; mx0 = mx1-M['L']
    can_s = solid(prof + np.array([AXY, AXZ]), [], mx0, mx1, 'x', ds=1.5)
    shaft = solid(circle(AXY, AXZ, M['shaft_d']/2, 20), [], mx1, mx1+M['shaft_l'], 'x', ds=1.0)
    boss = solid(circle(AXY, AXZ, 2.5, 24), [], mx1, mx1+1.0, 'x', ds=1.0)
    tabs = [solid(rect(AXY+dy-1.0, AXZ-3, AXY+dy+1.0, AXZ+3), [], mx0-4, mx0, 'x', ds=1.0) for dy in (-3.5, 3.5)]
    parts['bo_motor_bare'] = dict(shells=[can_s, shaft, boss]+tabs, color=(0.75,0.78,0.82), printed=False,
                                  note="PROXY of a bare 130-size can (20.4 x 15.4 x 25, 2 mm shaft): measure yours after opening the gearbox")
    pu0 = PX+P['puck_loc'][0]; pv0 = PY+P['puck_loc'][1]
    pw, pd, ph = P['puck']
    body = solid(rrect(pu0, pv0, pu0+pw, pv0+pd, 6), [], PZ1, PZ1+ph-2.4, ds=2.5)
    def pcb(x, y): return (pu0+3.4+x, pv0+3.4+y)
    lid_holes = [rect(*[v for v in (pcb(44-13, 19-7.5) + pcb(44+13, 19+7.5))]),
                 circle(*pcb(20, 15), 0.75, 16), circle(*pcb(70, 37), 1.5, 16),
                 circle(*pcb(68, 56), 2.6, 20), circle(*pcb(78, 47), 3.5, 24)]
    lid = solid(rrect(pu0, pv0, pu0+pw, pv0+pd, 6), lid_holes, PZ1+ph-2.4, PZ1+ph, ds=1.5)
    parts['puck_proxy'] = dict(shells=[body, lid], color=(0.30,0.32,0.37), printed=False,
                               note="PROXY of the 100.8 x 70.8 x 36 mm puck (outside shape + lid openings only)")
    # hardware proxies
    hw = []
    for (x, y) in bolts:
        hw.append(solid(circle(x, y, 1.5, 16), [], 0, 27, ds=2))       # M3x25 bolt (head in the base counterbore)
        hw.append(solid(circle(x, y, 2.75, 16), [circle(x, y, 1.9, 16)], PZ0-8, PZ0, ds=1))   # spring (compressed to 8 mm)
        hw.append(solid(hexagon(x, y, 5.5), [circle(x, y, 1.5, 16)], PZ1, PZ1+2.4, ds=2))      # retaining nut
    for (x, y) in scr:
        hw.append(solid(circle(x, y, 1.5, 16), [], PZ0+1, PZ1+P['zc']+P['cap_t']+2, ds=2))    # clamp screw
        hw.append(solid(circle(x, y, 2.75, 20), [], PZ1+P['zc']+P['cap_t'], PZ1+P['zc']+P['cap_t']+2, ds=1.5))
    parts['hardware'] = dict(shells=hw, color=(0.80,0.80,0.84), printed=False, note="M3x25 screws, nuts and SS304 springs (render only)")
    # strap (2 cable ties daisy-chained, drawn as bands)
    st = []
    for sx in (30, 75):
        xg = PX+sx
        y0 = PY+2.2; y1 = PY+77.8; zt = PZ1+P['puck'][2]+1.0
        st.append(solid(rect(y0-0.5, PZ0-4, y0+0.5, zt+0.8), [], xg-1.25, xg+1.25, 'x', ds=3))
        st.append(solid(rect(y1-0.5, PZ0-4, y1+0.5, zt+0.8), [], xg-1.25, xg+1.25, 'x', ds=3))
        st.append(solid(rect(y0-0.5, zt, y1+0.5, zt+0.8), [], xg-1.25, xg+1.25, 'x', ds=3))
    parts['strap'] = dict(shells=st, color=(0.95,0.95,0.95), printed=False, note="2 x cable-tie bands (2.5 mm, daisy-chained to length), render only")
    return parts

if __name__ == '__main__':
    parts = build(); rep = {}
    for k, v in parts.items():
        ok_all = True; vol = 0; bad = 0
        for s in v['shells']:
            ok, vv, b = check(s); ok_all &= ok; vol += vv; bad += b
        tris = merge(*v['shells'])
        bb = (tris.reshape(-1,3).min(0), tris.reshape(-1,3).max(0))
        rep[k] = dict(printed=v['printed'], triangles=int(len(tris)), shells=len(v['shells']), shells_watertight=bool(ok_all), bad_edges=int(bad),
                      volume_cm3=round(vol/1000,2), size_mm=[round(float(x),1) for x in (bb[1]-bb[0])], note=v['note'])
        if v['printed'] or k in ('bo_motor_bare','puck_proxy'):
            write_stl(os.path.join(OUT, f"{k}.stl"), tris, k)
    json.dump(rep, open(os.path.join(OUT, "parts_report.json"), 'w'), indent=1)
    for k, r in rep.items(): print(f"{k:20s} {r['triangles']:6d} tri  shells={r['shells']:2d} watertight={r['shells_watertight']} bad={r['bad_edges']:4d} vol={r['volume_cm3']:7.2f} cm3 size={r['size_mm']}")
