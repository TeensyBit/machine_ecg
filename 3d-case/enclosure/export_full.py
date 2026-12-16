"""Write one STL with everything assembled (case, board assembly, motor enclosure, motor, probe, mic, screws)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0]]
import render_enclosure as R           # builds parts; the module-level renders only run with --all (top/end views still render)
from meshkit import merge, write_stl
items = R.scene() + R.probe_items
write_stl(os.path.join(R.OUT, "full_assembly_enclosures.stl"), merge(*[t for t, c in items]), "machine_ecg_full_assembly")
print("written")
