"""Stage 2: 2-layer grid A* router (fallback to Freerouting, which is not installed).
   usage: python3 route.py   (reads pcb/pads.json, writes pcb/routes.json)
   Grid 0.1 mm; F.Cu prefers horizontal, B.Cu prefers vertical; nets routed shortest-bbox first, power last."""
import json, os, sys, heapq, math, time
import numpy as np
from scipy.ndimage import binary_dilation

HW = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
D = json.load(open(HW + '/pcb/pads.json'))
OX, OY, BW, BH = D['OX'], D['OY'], D['BW'], D['BH']
G = 0.1
NX, NY = int(round(BW / G)) + 1, int(round(BH / G)) + 1
CLR, TW, VIA_D = 0.25, 0.3, 0.6
HALF = TW / 2
F, B = 0, 1


def cx(x): return int(round((x - OX) / G))
def cy(y): return int(round((y - OY) / G))


XS = OX + np.arange(NX) * G
YS = OY + np.arange(NY) * G
XX, YY = np.meshgrid(XS, YS, indexing='ij')   # [ix, iy]

owner = [np.zeros((NX, NY), np.int32), np.zeros((NX, NY), np.int32)]
via_ban = np.zeros((NX, NY), bool)

nets = {}
nid_of = {}
pads = D['pads']
for p in pads:
    n = p['net']
    if not n:
        n = 'nonet-%s-%s' % (p['ref'], p['num'])
    p['netname'] = n
    nid_of.setdefault(n, len(nid_of) + 1)
    p['nid'] = nid_of[n]
    nets.setdefault(n, []).append(p)


def sdf_pad(p, win):
    """distance from window cells to pad shape (0 inside)"""
    x0, x1, y0, y1 = win
    X = XX[x0:x1, y0:y1] - p['x']
    Y = YY[x0:x1, y0:y1] - p['y']
    hw, hh = p['w'] / 2, p['h'] / 2
    if p['shape'] == 'circle':
        return np.maximum(np.hypot(X, Y) - hw, 0)
    if p['shape'] == 'oval':
        r = min(hw, hh)
        if hw >= hh:
            dx = np.maximum(np.abs(X) - (hw - r), 0); return np.maximum(np.hypot(dx, Y) - r, 0)
        dy = np.maximum(np.abs(Y) - (hh - r), 0); return np.maximum(np.hypot(X, dy) - r, 0)
    dx = np.maximum(np.abs(X) - hw, 0); dy = np.maximum(np.abs(Y) - hh, 0)
    return np.hypot(dx, dy)


def window(x, y, rad):
    return (max(cx(x - rad), 0), min(cx(x + rad) + 1, NX), max(cy(y - rad), 0), min(cy(y + rad) + 1, NY))


def stamp(layer, mask, win, nid):
    x0, x1, y0, y1 = win
    sub = owner[layer][x0:x1, y0:y1]
    other = (sub != 0) & (sub != nid)
    free = sub == 0
    sub[mask & free] = nid
    sub[mask & other] = -1


# edge clearance
cxm, cym = OX + BW / 2, OY + BH / 2
qx = np.abs(XX - cxm) - (BW / 2 - 3.0)
qy = np.abs(YY - cym) - (BH / 2 - 3.0)
sdf = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - 3.0
edge = sdf > -(0.5 + HALF + 0.02)
for l in (F, B):
    owner[l][edge] = -1
# hole keep-outs (r 3.5)
for hx, hy in [(3.5, 3.5), (90.5, 3.5), (3.5, 60.5), (90.5, 60.5)]:
    kx, ky = OX + hx, OY + BH - hy
    m = np.hypot(XX - kx, YY - ky) < 3.5 + HALF
    for l in (F, B):
        owner[l][m] = -1
# K1 antenna keep-out (plan x 41-62, y 32-64)
def plan_rect(xa, xb, ya, yb):
    return (XX >= OX + xa) & (XX <= OX + xb) & (YY >= OY + BH - yb) & (YY <= OY + BH - ya)
k1 = plan_rect(47.6, 62, 32, 64)
for l in (F, B):
    owner[l][k1 & (owner[l] == 0)] = -1
via_ban |= plan_rect(41, 47.6, 32, 64)

PADM = CLR + HALF
for p in pads:
    rad = max(p['w'], p['h']) / 2 + 1.0
    win = window(p['x'], p['y'], rad)
    d = sdf_pad(p, win)
    if p['npth']:
        m = d < (0.25 + HALF)
        for l in (F, B):
            stamp(l, m, win, -1) if False else None
            x0, x1, y0, y1 = win
            owner[l][x0:x1, y0:y1][m] = -1
        continue
    m = d < PADM + 0.005
    layers = [F, B] if p['layers'] == 'FB' else ([F] if p['layers'] == 'F' else [B])
    for l in layers:
        stamp(l, m, win, p['nid'])

# ---- stamps for routed copper
def disc(rcells):
    r = int(math.ceil(rcells))
    ii, jj = np.mgrid[-r:r + 1, -r:r + 1]
    m = (ii * ii + jj * jj) <= rcells * rcells + 1e-9
    return ii[m], jj[m]


def stamp_cells(layer, cells, nid, rmm):
    ii, jj = disc(rmm / G)
    for (x, y) in cells:
        X = np.clip(x + ii, 0, NX - 1); Y = np.clip(y + jj, 0, NY - 1)
        sub = owner[layer][X, Y]
        other = (sub != 0) & (sub != nid)
        sub2 = np.where(sub == 0, nid, sub)
        sub2 = np.where(other, -1, sub2)
        owner[layer][X, Y] = sub2


def dilate(mask, rmm):
    if rmm <= 0: return mask
    ii, jj = disc(rmm / G)
    r = int(math.ceil(rmm / G))
    st = np.zeros((2 * r + 1, 2 * r + 1), bool)
    st[ii + r, jj + r] = True
    return binary_dilation(mask, structure=st)


def route_net(name, width, via_ok=True, extra_tree=None):
    """route all pads of net; returns (segments, vias) or None"""
    plist = nets[name]
    nid = nid_of[name]
    wext = max(width - TW, 0) / 2
    blk = []
    for l in (F, B):
        b = (owner[l] != 0) & (owner[l] != nid)
        blk.append(dilate(b, wext) if wext > 0 else b)
    vblk = dilate(blk[F] | blk[B], 0.15) | via_ban if True else None
    # via also needs both layers free (blk dilated by track-halfwidth difference)
    segs, vias = [], []
    # pad cell regions
    def pad_cells(p):
        win = window(p['x'], p['y'], max(p['w'], p['h']) / 2 + 0.5)
        d = sdf_pad(p, win)
        x0, x1, y0, y1 = win
        m = d <= -0.0 + 1e-9
        out = []
        ls = [F, B] if p['layers'] == 'FB' else ([F] if p['layers'] == 'F' else [B])
        # allow cells inside the pad shrunk by half track width where possible, else any inside cell
        inner = sdf_inner(p, win) >= HALF
        sel = inner if inner.any() else m
        for l in ls:
            ii, jj = np.nonzero(sel & ~blk[l][x0:x1, y0:y1])
            out += [(l, x0 + a, y0 + b2) for a, b2 in zip(ii, jj)]
        return out
    def sdf_inner(p, win):
        x0, x1, y0, y1 = win
        X = np.abs(XX[x0:x1, y0:y1] - p['x']); Y = np.abs(YY[x0:x1, y0:y1] - p['y'])
        hw, hh = p['w'] / 2, p['h'] / 2
        if p['shape'] == 'circle':
            return hw - np.hypot(X, Y)
        return np.minimum(hw - X, hh - Y)
    tree = {}   # (l,x,y) -> True
    placed = []
    order = sorted(plist, key=lambda p: p['x'] + 1000 * 0)
    first = order[0]
    for c in pad_cells(first):
        tree[c] = True
    remaining = [p for p in order[1:]]
    # copy of paths
    while remaining:
        # nearest remaining pad to the tree centroid-of-pads connected
        conn = placed + [first]
        remaining.sort(key=lambda p: min(abs(p['x'] - q['x']) + abs(p['y'] - q['y']) for q in conn))
        tgt = remaining.pop(0)
        goals = set(pad_cells(tgt))
        if not goals:
            return None
        tx, ty = tgt['x'], tgt['y']
        res = astar(tree, goals, tx, ty, blk, vblk, via_ok)
        if res is None:
            res = astar(tree, goals, tx, ty, blk, vblk, via_ok, W=3.0, cap=900000)
        if res is None:
            return None
        path = res
        # emit geometry
        gseg, gvia = path_geometry(path, first_pad_lookup=None)
        segs += gseg; vias += gvia
        for c in path:
            tree[c] = True
        # stubs from the pad centres to the end nodes
        for end, pp in ((path[-1], tgt),):
            l, x, y = end
            px_, py_ = pp['x'], pp['y']
            nx_, ny_ = OX + x * G, OY + y * G
            if abs(px_ - nx_) > 1e-6 or abs(py_ - ny_) > 1e-6:
                segs.append((l, px_, py_, nx_, ny_))
        placed.append(tgt)
    # stub for the first pad (start of first path is inside first pad or on the tree)
    return segs, vias, tree


DS = 4


def hmap_for(goals, blk):
    """optimistic BFS distance (in cells) on a 4x down-sampled free map, layers merged"""
    nx, ny = NX // DS + 1, NY // DS + 1
    pad_ = np.zeros((nx * DS, ny * DS), bool)
    fr = []
    for l in (F, B):
        f = ~blk[l]
        t = np.ones((nx * DS, ny * DS), bool)
        t[:NX, :NY] = False
        t[:NX, :NY] = f
        fr.append(t.reshape(nx, DS, ny, DS).any(axis=(1, 3)))
    free = fr[0] | fr[1]
    dist = np.full((nx, ny), 32000, np.int32)
    front = np.zeros((nx, ny), bool)
    for (l, x, y) in goals:
        front[x // DS, y // DS] = True
    free = free | front
    dist[front] = 0
    visited = front.copy()
    d = 0
    while front.any():
        d += 1
        nb = np.zeros_like(front)
        nb[1:, :] |= front[:-1, :]; nb[:-1, :] |= front[1:, :]
        nb[:, 1:] |= front[:, :-1]; nb[:, :-1] |= front[:, 1:]
        nb &= free & ~visited
        dist[nb] = d
        visited |= nb
        front = nb
    return dist


def astar(tree, goals, tx, ty, blk, vblk, via_ok, W=1.3, cap=300000):
    VIA_COST = 30.0
    hm = hmap_for(goals, blk)
    tgx, tgy = cx(tx), cy(ty)
    def H(x, y):
        return hm[x // DS, y // DS] * DS
    pq = []
    g = {}
    par = {}
    for c in tree:
        g[c] = 0.0
        heapq.heappush(pq, (H(c[1], c[2]), 0.0, c))
    n = 0
    while pq:
        f, gc, cur = heapq.heappop(pq)
        if gc > g.get(cur, 1e18) + 1e-9:
            continue
        if cur in goals:
            path = [cur]
            while cur in par:
                cur = par[cur]
                path.append(cur)
            return path[::-1]
        n += 1
        if n > cap:
            return None
        l, x, y = cur
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx_, ny_ = x + dx, y + dy
            if 0 <= nx_ < NX and 0 <= ny_ < NY and not blk[l][nx_, ny_]:
                pref = (l == F and dy == 0) or (l == B and dx == 0)
                c2 = gc + 1.0 + (0 if pref else 0.7)
                nb = (l, nx_, ny_)
                if c2 < g.get(nb, 1e18):
                    g[nb] = c2; par[nb] = cur
                    heapq.heappush(pq, (c2 + W * H(nx_, ny_), c2, nb))
        if via_ok and not vblk[x, y] and not blk[1 - l][x, y]:
            nb = (1 - l, x, y)
            c2 = gc + VIA_COST
            if c2 < g.get(nb, 1e18):
                g[nb] = c2; par[nb] = cur
                heapq.heappush(pq, (c2 + W * H(x, y), c2, nb))
    return None


def path_geometry(path, first_pad_lookup=None):
    segs, vias = [], []
    i = 0
    cur = [path[0]]
    pts = []
    # split into per-layer runs
    runs = []
    run = [path[0]]
    for a, b in zip(path, path[1:]):
        if a[0] != b[0]:
            runs.append(run); vias.append((OX + a[1] * G, OY + a[2] * G)); run = [b]
        else:
            run.append(b)
    runs.append(run)
    for run in runs:
        l = run[0][0]
        # compress colinear
        pts = [run[0]]
        for k in range(1, len(run) - 1):
            a, b, c = run[k - 1], run[k], run[k + 1]
            if (b[1] - a[1], b[2] - a[2]) != (c[1] - b[1], c[2] - b[2]):
                pts.append(b)
        if len(run) > 1:
            pts.append(run[-1])
        for a, b in zip(pts, pts[1:]):
            segs.append((l, OX + a[1] * G, OY + a[2] * G, OX + b[1] * G, OY + b[2] * G))
    return segs, vias


def commit(name, width, segs, vias, tree):
    nid = nid_of[name]
    r = width / 2 + CLR + HALF
    for l in (F, B):
        cells = [(c[1], c[2]) for c in tree if c[0] == l]
        stamp_cells(l, cells, nid, r)
    for (vx, vy) in vias:
        for l in (F, B):
            stamp_cells(l, [(cx(vx), cy(vy))], nid, 0.3 + CLR + HALF)


def cells_of_segs(segs):
    out = {F: set(), B: set()}
    for (l, x1, y1, x2, y2) in segs:
        n = int(round(max(abs(x2 - x1), abs(y2 - y1)) / G))
        for k in range(n + 1):
            t = k / max(n, 1)
            out[l].add((cx(x1 + (x2 - x1) * t), cy(y1 + (y2 - y1) * t)))
    return out


# ---------------- main
POWER = {'+3V3': 0.6, 'VBAT': 0.6}
names = [n for n, pl in nets.items() if len(pl) >= 2 and n != 'GND' and not n.startswith('unconnected') and not n.startswith('nonet')]


def span(n):
    pl = nets[n]
    xs = [p['x'] for p in pl]; ys = [p['y'] for p in pl]
    return (max(xs) - min(xs)) + (max(ys) - min(ys))


sig = sorted([n for n in names if n not in POWER], key=span)
order = sig + [n for n in names if n in POWER]
if os.path.exists(HW + '/scripts/route_order.json'):
    o = json.load(open(HW + '/scripts/route_order.json'))
    order = o + [n for n in order if n not in o]
base_owner = [owner[0].copy(), owner[1].copy()]
import random


def attempt(order):
    owner[0][:] = base_owner[0]; owner[1][:] = base_owner[1]
    result = {}
    fails = []
    for n in order:
        w = POWER.get(n, TW)
        res = route_net(n, w)
        if res is None and w > TW:
            for w2 in (0.45, TW):
                res = route_net(n, w2)
                if res:
                    w = w2
                    break
        if res is None:
            fails.append(n)
            continue
        segs, vias, tree = res
        cs = cells_of_segs(segs)
        nid = nid_of[n]
        r = w / 2 + CLR + HALF
        for l in (F, B):
            stamp_cells(l, list(cs[l]), nid, r)
        for (vx, vy) in vias:
            for l in (F, B):
                stamp_cells(l, [(cx(vx), cy(vy))], nid, 0.3 + CLR + HALF)
        result[n] = dict(width=w, segs=segs, vias=vias)
    return result, fails


t0 = time.time()
HARD = ['I2S_SCK', 'I2S_WS', 'I2S_SD', 'LED_G_A', 'VMID', 'CT_A', 'LED_R_A', 'BUZ_N', 'OW_DQ', 'BTN']
best = None
rnd = random.Random(1)
tries = int(sys.argv[1]) if len(sys.argv) > 1 else 6
for k in range(tries):
    if k == 0:
        o = [n for n in HARD if n in names and n not in POWER] + [n for n in sig if n not in HARD] + [n for n in names if n in POWER]
    elif k == 1:
        o = [n for n in names if n in POWER] + [n for n in HARD if n in names and n not in POWER] + [n for n in sig if n not in HARD]
    else:
        hs = [n for n in HARD if n in names and n not in POWER]
        rnd.shuffle(hs)
        rest = [n for n in sig if n not in HARD]
        o = hs[:] + rest + [n for n in names if n in POWER]
        if k % 2 == 0:
            o = [n for n in names if n in POWER][::-1] + o
    res, fl = attempt(o)
    print('attempt', k, 'fails', fl, '%.0fs' % (time.time() - t0), flush=True)
    if best is None or len(fl) < len(best[1]):
        best = (res, fl, o)
    if not fl:
        break
result, fails, order = best
attempt(order)   # rebuild owner state for the best order
# ---- GND: via-to-pour for SMD pads, stitching vias
gnd_vias = []
nid = nid_of['GND']
blkvia = None


def via_legal(vx, vy):
    x, y = cx(vx), cy(vy)
    if not (0 <= x < NX and 0 <= y < NY): return False
    for l in (F, B):
        o = owner[l][x, y]
        if o not in (0, nid): return False
    # via circle 0.3 + clearance 0.2 to other-net copper: owner maps already include HALF; need 0.15 extra
    rr = int(math.ceil(0.15 / G)) + 1
    for l in (F, B):
        sub = owner[l][max(x - rr, 0):x + rr + 1, max(y - rr, 0):y + rr + 1]
        if np.any((sub != 0) & (sub != nid)): return False
    if via_ban[x, y]: return False
    return True


def add_gnd_via(vx, vy):
    gnd_vias.append((vx, vy))
    for l in (F, B):
        stamp_cells(l, [(cx(vx), cy(vy))], nid, 0.3 + CLR + HALF)


gnd_tracks = []
for p in nets['GND']:
    if p['layers'] in ('F', 'B') and not p['npth']:
        done = False
        lay = F if p['layers'] == 'F' else B
        for dist in (1.2, 1.5, 1.8, 2.2, 2.6, 3.0):
            for ang in range(0, 360, 45):
                vx = p['x'] + dist * math.cos(math.radians(ang)); vy = p['y'] + dist * math.sin(math.radians(ang))
                vx = OX + round((vx - OX) / G) * G; vy = OY + round((vy - OY) / G) * G
                if not via_legal(vx, vy): continue
                # straight L-path from pad centre to via on the pad's layer: check cells free for GND
                pts = [(p['x'], p['y']), (vx, p['y']), (vx, vy)]
                ok = True
                cells = []
                for (a, b) in zip(pts, pts[1:]):
                    n_ = int(round(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / G)) + 1
                    for k in range(n_ + 1):
                        t = k / max(n_, 1)
                        c = (cx(a[0] + (b[0] - a[0]) * t), cy(a[1] + (b[1] - a[1]) * t))
                        o = owner[lay][c]
                        if o not in (0, nid): ok = False; break
                        cells.append(c)
                    if not ok: break
                if ok:
                    add_gnd_via(vx, vy)
                    stamp_cells(lay, cells, nid, 0.15 + CLR + HALF)
                    gnd_tracks.append((lay, pts[0][0], pts[0][1], pts[1][0], pts[1][1]))
                    gnd_tracks.append((lay, pts[1][0], pts[1][1], pts[2][0], pts[2][1]))
                    done = True
                    break
            if done: break
        if not done:
            print('GND pad without via', p['ref'], p['num'])

# stitching vias on a ~9 mm lattice (search nearby for a legal spot)
for gx in np.arange(OX + 4, OX + BW - 3, 9.0):
    for gy in np.arange(OY + 4, OY + BH - 3, 9.0):
        for dist in [0] + [0.5 * k for k in range(1, 12)]:
            found = False
            for ang in (range(0, 360, 45) if dist else [0]):
                vx = gx + dist * math.cos(math.radians(ang)); vy = gy + dist * math.sin(math.radians(ang))
                vx = OX + round((vx - OX) / G) * G; vy = OY + round((vy - OY) / G) * G
                if via_legal(vx, vy):
                    add_gnd_via(vx, vy); found = True; break
            if found: break

out = dict(nets=result, gnd_vias=gnd_vias, gnd_tracks=gnd_tracks, fails=fails)
json.dump(out, open(HW + '/pcb/routes.json', 'w'))
print('done; fails =', fails, 'gnd vias', len(gnd_vias), 'time %.0fs' % (time.time() - t0))
