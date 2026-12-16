"""Single command: python3.13 -I sim/run_all.py   (about 8 minutes on 8 cores).  ALL DATA SYNTHETIC."""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = [("circuit checks", ["circuit_checks.py"]), ("power budget", ["power_budget.py"]),
         ("SPICE (libngspice via ctypes)", ["spice/run_spice.py"]),
         ("scenarios, spec-literal EWMA (PRIMARY)", ["run_scenarios.py"]),
         ("scenarios, proposed clip |z|<=10 before EWMA", ["run_scenarios.py", "--zclip", "10"]),
         ("plots", ["plots.py"]), ("README", ["make_readme.py"])]
for name, args in STEPS:
    t = time.time(); print(f"== {name}", flush=True)
    subprocess.run([sys.executable, "-I", os.path.join(HERE, args[0])] + args[1:], check=True, stdout=subprocess.DEVNULL if args[0] in ("circuit_checks.py",) else None)
    print(f"   {time.time()-t:.0f} s", flush=True)
