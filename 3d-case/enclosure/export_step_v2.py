"""STEP export of the v2 enclosure: base and slider as true solids, plus a positioned assembly (base, slider, motor from the downloaded STEP).
Run: ~/venvs/cq/bin/python -I export_step_v2.py"""
import os, sys, cadquery as cq
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); OUT = os.path.join(HERE, "out")
import build_v2 as E
for n, w in E.parts.items():
    cq.exporters.export(w, os.path.join(OUT, n + ".step")); print("step", n)
m = cq.importers.importStep(os.path.join(HERE, "..", "motor_model", "dc_motor_5v_yellow.step"))
bb = m.val().BoundingBox(); print("motor bbox x[%.1f,%.1f] y[%.1f,%.1f] z[%.1f,%.1f]" % (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax))
# model y -> KiCad y = MY(y); 3D y = -KiCad y. 180 deg about z maps (x, y) -> (-x, -y); the motor is symmetric in x, so this is the same placement as the STL scene.
m = m.rotate((0, 0, 0), (0, 0, 1), 180).translate((E.MCX, -(E.PROBE_Y + 40.9), E.MZ0))
asm = cq.Assembly(name="machine_ecg_v2")
asm.add(E.base, name="pcb_case_base", color=cq.Color(0.30, 0.50, 0.75))
asm.add(E.sl, name="slider", color=cq.Color(0.88, 0.50, 0.22))
asm.add(m, name="bo_motor_unverified", color=cq.Color(0.95, 0.80, 0.15))
asm.save(os.path.join(OUT, "full_assembly_v2.step")); print("assembly saved")
mb = m.val().BoundingBox(); print("motor placed x[%.1f,%.1f] y[%.1f,%.1f] z[%.1f,%.1f]" % (mb.xmin, mb.xmax, -mb.ymax, -mb.ymin, mb.zmin, mb.zmax))
print("interference motor vs slider mm3:", round(E.sl.intersect(m).val().Volume(), 2))
