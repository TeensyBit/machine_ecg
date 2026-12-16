#!/usr/bin/env python3
"""ngspice has no .step: expand each '.step param NAME list v1 v2..' into separate runs."""
import re, subprocess, sys, pathlib
here = pathlib.Path(__file__).parent
for f in sorted(here.glob("*.cir")):
    txt = f.read_text()
    m = re.search(r"^\.step param (\w+) list (.+?)(?:\s*;.*)?$", txt, re.M)
    vals = m.group(2).split() if m else [None]
    for v in vals:
        t = txt
        if m:
            t = t.replace(m.group(0), "")
            t = re.sub(r"(\.param[^\n]*?\b%s=)\{?[^\s}]+\}?" % m.group(1), r"\g<1>%s" % v, t, count=1)
        tmp = here / "_tmp.cir"; tmp.write_text(t)
        out = subprocess.run(["ngspice", "-b", str(tmp)], capture_output=True, text=True).stdout
        print(f"=== {f.name}  {m.group(1)+'='+v if m else ''}")
        for l in out.splitlines():
            if re.match(r"^\w+\s+=\s|Error|error|warning", l, re.I): print("  ", l.strip())
        tmp.unlink()
