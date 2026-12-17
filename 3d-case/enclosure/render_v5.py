"""v5 renders straight from the assembly parts (tessellated). Run: python -I render_v5.py (needs cadquery, numpy, pillow)"""
import sys, os, io, contextlib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "cad_rig"))
sys.argv = [sys.argv[0], "--no-step"]
with contextlib.redirect_stdout(io.StringIO()): import assembly_v5 as A
from render import render
SLIDE = ("slider", "bo_motor_UNVERIFIED", "acs712_pcb", "acs712_terminal", "ds18b20_probe", "ds18b20_lead", "M2x6_slider_lock")
def isS(n): return n in SLIDE or "clamp" in n or n.startswith("M2x5_top")
def tri(w):
    v, t = w.val().tessellate(0.08, 0.4); v = np.array([[p.x, p.y, p.z] for p in v]); return v[np.array(t)]
tris = {n: tri(w) for n, (w, c) in A.P.items()}
def scene(slide=0.0, lift=0.0):
    it = []
    for n, (w, c) in A.P.items():
        t = tris[n]
        if isS(n): t = t + np.array([0, -slide, lift], float)
        it.append((t, c))
    return it
cases = [("assembled", dict(), dict(az=-38, el=30), "v5: slider closed (Glyph on female headers, 7 mm LiPo bay left empty)"),
         ("partly_open", dict(slide=45), dict(az=-38, el=30), "v5: slider pulled 45 mm out along the dovetails"),
         ("exploded", dict(slide=0, lift=45), dict(az=-45, el=30), "v5: exploded (LiPo bay above the Glyph left empty)"),
         ("top", dict(lift=45), dict(az=-90, el=89), "v5: top view, slider lifted")]
for n, kw, cam, title in cases:
    render(scene(**kw), W=1700, H=1250, title=title, **cam).save(os.path.join(OUT, f"v5_{n}.png")); print("rendered", n)
