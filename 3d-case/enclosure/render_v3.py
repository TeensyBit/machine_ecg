"""v3 renders straight from the assembly parts (tessellated). Run: ~/venvs/cq/bin/python -I render_v3.py"""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "cad_rig"))
sys.argv = [sys.argv[0], "--no-step"]
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): import assembly_v3 as A
from render import render
SLIDE = ("slider", "bo_motor_UNVERIFIED", "acs712_pcb", "acs712_terminal", "ds18b20_probe", "ds18b20_lead", "M2x6_slider_lock")
def isS(n): return n in SLIDE or "clamp" in n
def tri(w):
    v, t = w.val().tessellate(0.05, 0.3); v = np.array([[p.x, p.y, p.z] for p in v]); return v[np.array(t)]
tris = {n: tri(w) for n, (w, c) in A.P.items()}
def scene(slide=0.0, lift=0.0):
    it = []
    for n, (w, c) in A.P.items():
        t = tris[n]
        if isS(n): t = t + np.array([0, -slide, lift], float)
        it.append((t, c))
    return it
cases = [("assembled", dict(), dict(az=-38, el=34), "v3: slider closed on the PCB case (end walls removed)"),
         ("partly_open", dict(slide=40), dict(az=-38, el=34), "v3: slider pulled 40 mm out along the dovetails"),
         ("exploded", dict(slide=75, lift=26), dict(az=-45, el=34), "v3: exploded"),
         ("top", dict(), dict(az=-90, el=89), "v3: top view")]
for n, kw, cam, title in cases:
    render(scene(**kw), W=1700, H=1250, title=title, **cam).save(os.path.join(OUT, f"v3_{n}.png")); print("rendered", n)
