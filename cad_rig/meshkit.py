"""Tiny mesh kit: extruded 2-D regions (outer + holes) -> watertight triangle meshes, STL + DXF writers.
Pure numpy/scipy/matplotlib. Units mm."""
import numpy as np, struct
from scipy.spatial import Delaunay
from matplotlib.path import Path

def circle(cx, cy, r, n=48, ccw=True):
    a = np.linspace(0, 2*np.pi, n, endpoint=False)
    p = np.c_[cx + r*np.cos(a), cy + r*np.sin(a)]
    return p if ccw else p[::-1]

def rect(x0, y0, x1, y1):
    return np.array([[x0,y0],[x1,y0],[x1,y1],[x0,y1]], float)

def rrect(x0, y0, x1, y1, r, n=10):
    pts = []
    for (cx, cy, a0) in [(x1-r,y0+r,-90),(x1-r,y1-r,0),(x0+r,y1-r,90),(x0+r,y0+r,180)]:
        for a in np.linspace(a0, a0+90, n):
            pts.append([cx + r*np.cos(np.radians(a)), cy + r*np.sin(np.radians(a))])
    return np.array(pts)

def hexagon(cx, cy, af, rot=0.0):
    r = af/np.sqrt(3)
    a = np.radians(rot) + np.linspace(0, 2*np.pi, 6, endpoint=False)
    return np.c_[cx + r*np.cos(a), cy + r*np.sin(a)]

def area(p):
    x, y = p[:,0], p[:,1]
    return 0.5*np.sum(x*np.roll(y,-1) - np.roll(x,-1)*y)

def orient(p, ccw=True):
    return p if (area(p) > 0) == ccw else p[::-1]

def dedupe(p, tol=1e-6):
    keep = [0]
    for i in range(1, len(p)):
        if np.hypot(*(p[i]-p[keep[-1]])) > tol: keep.append(i)
    if len(keep) > 1 and np.hypot(*(p[keep[-1]]-p[keep[0]])) <= tol: keep.pop()
    return p[keep]

def densify(p, ds):
    p = dedupe(np.asarray(p, float))
    out = []
    n = len(p)
    for i in range(n):
        a, b = p[i], p[(i+1) % n]
        L = np.hypot(*(b-a)); k = max(1, int(np.ceil(L/ds)))
        for j in range(k):
            out.append(a + (b-a)*j/k)
    return np.array(out)

def extrude(outer, holes, z0, z1, ds=1.5):
    """Return (N,3,3) triangles; local frame u,v,w=z."""
    o = densify(orient(np.asarray(outer, float), True), ds)
    hs = [densify(orient(np.asarray(h, float), False), ds) for h in holes]
    pts = np.vstack([o] + hs)
    idx_o = np.arange(len(o)); off = len(o); idx_h = []
    for h in hs:
        idx_h.append(np.arange(off, off+len(h))); off += len(h)
    tri = Delaunay(pts, qhull_options="Qbb Qc Qz Q12").simplices
    po = Path(np.vstack([o, o[:1]]))
    ph = [Path(np.vstack([h, h[:1]])) for h in hs]
    c = pts[tri].mean(axis=1)
    keep = po.contains_points(c)
    for p in ph: keep &= ~p.contains_points(c)
    a = pts[tri]
    ar = 0.5*((a[:,1,0]-a[:,0,0])*(a[:,2,1]-a[:,0,1]) - (a[:,2,0]-a[:,0,0])*(a[:,1,1]-a[:,0,1]))
    keep &= np.abs(ar) > 1e-9
    tri = tri[keep]; ar = ar[keep]
    tri = np.where((ar < 0)[:,None], tri[:, ::-1], tri)  # make ccw
    T = []
    for t in tri:
        p = pts[t]
        T.append([[*p[0], z1], [*p[1], z1], [*p[2], z1]])
        T.append([[*p[0], z0], [*p[2], z0], [*p[1], z0]])
    loops = [idx_o] + idx_h
    for L in loops:
        n = len(L)
        for i in range(n):
            a_, b_ = pts[L[i]], pts[L[(i+1) % n]]
            a0=[*a_,z0]; b0=[*b_,z0]; b1=[*b_,z1]; a1=[*a_,z1]
            T.append([a0,b0,b1]); T.append([a0,b1,a1])
    return np.array(T, float)

def to_frame(tris, axis):
    """Map local (u,v,w) to global. axis 'z': (u,v,w); 'x': (w,u,v); 'y': (u,w,v) (orientation fixed)."""
    t = tris
    if axis == 'z': return t.copy()
    if axis == 'x': return t[:,:,[2,0,1]].copy()
    if axis == 'y': return t[:,:,[0,2,1]][:, :, :][:, ::-1, :].copy()
    raise ValueError

def solid(outer, holes, a, b, axis='z', ds=1.5, shift=(0,0,0)):
    t = to_frame(extrude(outer, holes, a, b, ds), axis)
    return t + np.array(shift, float)

def merge(*meshes):
    return np.concatenate([m for m in meshes if len(m)], axis=0)

def check(tris, tol=1e-4):
    """Return (watertight, volume mm3). Edge counts must pair up with opposite direction."""
    v = np.round(tris.reshape(-1,3)/tol).astype(np.int64)
    key = {}
    ids = np.unique(v, axis=0, return_inverse=True)[1].reshape(-1,3)
    from collections import Counter
    e = Counter()
    for a, b, c in ids:
        for p, q in ((a,b),(b,c),(c,a)):
            e[(p,q)] += 1
    bad = sum(1 for (p,q),n in e.items() if n != 1 or e.get((q,p),0) != 1)
    vol = np.sum(np.einsum('ij,ij->i', tris[:,0], np.cross(tris[:,1], tris[:,2])))/6.0
    return bad == 0, float(vol), bad

def write_stl(path, tris, name="part"):
    n = np.cross(tris[:,1]-tris[:,0], tris[:,2]-tris[:,0])
    ln = np.linalg.norm(n, axis=1, keepdims=True); ln[ln==0] = 1
    n = n/ln
    with open(path, 'wb') as f:
        f.write(name.encode()[:80].ljust(80, b' '))
        f.write(struct.pack('<I', len(tris)))
        for t, nn in zip(tris, n):
            f.write(struct.pack('<12fH', *nn, *t.reshape(-1), 0))

def write_dxf(path, outer, holes_polys=(), circles=()):
    """Minimal R12 DXF: closed outline as LINE entities + CIRCLEs (laser-cut ready, mm)."""
    L = ["0","SECTION","2","ENTITIES"]
    def line(a,b):
        L.extend(["0","LINE","8","CUT","10",f"{a[0]:.4f}","20",f"{a[1]:.4f}","30","0","11",f"{b[0]:.4f}","21",f"{b[1]:.4f}","31","0"])
    for poly in [outer] + list(holes_polys):
        n=len(poly)
        for i in range(n): line(poly[i], poly[(i+1)%n])
    for (cx,cy,r) in circles:
        L.extend(["0","CIRCLE","8","CUT","10",f"{cx:.4f}","20",f"{cy:.4f}","30","0","40",f"{r:.4f}"])
    L.extend(["0","ENDSEC","0","EOF"])
    open(path,'w').write("\n".join(L)+"\n")
