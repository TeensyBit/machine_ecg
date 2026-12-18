import math, html

CSS = """
:root{--bg:#fafafa;--fg:#1c1c1c;--mut:#666;--card:#fff;--line:#d8d8d8;--a:#2563eb;--b:#16a34a;--c:#dc2626;--d:#d97706;--e:#7c3aed}
@media(prefers-color-scheme:dark){:root{--bg:#161616;--fg:#e8e8e8;--mut:#9a9a9a;--card:#202020;--line:#3a3a3a;--a:#60a5fa;--b:#4ade80;--c:#f87171;--d:#fbbf24;--e:#a78bfa}}
body{font-family:system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--fg);max-width:980px;margin:0 auto;padding:1.5rem 1rem 4rem;line-height:1.6}
h1{font-size:1.9rem;margin-bottom:.2rem}h2{margin-top:2.6rem;font-size:1.35rem;border-bottom:2px solid var(--line);padding-bottom:.3rem}
h3{margin-top:1.4rem;font-size:1.05rem}
.sub{color:var(--mut)}.note{background:var(--card);border-left:4px solid var(--d);padding:.6rem .9rem;border-radius:4px;margin:1rem 0}
figure{margin:1.2rem 0;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:.8rem}
figcaption{color:var(--mut);font-size:.88rem;margin-top:.4rem}
svg{width:100%;height:auto;display:block}
svg text{fill:var(--fg);font-family:system-ui,Segoe UI,sans-serif;font-size:13px}
svg .m{fill:var(--mut)}svg .t{font-weight:600}svg .s{font-size:11px}
code{background:var(--line);padding:1px 5px;border-radius:3px;font-size:.9em}
li{margin:.3rem 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:.8rem}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:.7rem .9rem}
.card b{display:block;margin-bottom:.2rem}
"""

def box(x, y, w, h, label, sub="", col="var(--a)", fill=None):
    f = fill or "none"
    s = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{f}" fill-opacity=".12" stroke="{col}" stroke-width="2"/>'
    s += f'<text x="{x+w/2}" y="{y+h/2-(4 if sub else -4)}" text-anchor="middle" class="t">{html.escape(label)}</text>'
    if sub:
        s += f'<text x="{x+w/2}" y="{y+h/2+13}" text-anchor="middle" class="m s">{html.escape(sub)}</text>'
    return s

def arrow(x1, y1, x2, y2, col="var(--mut)"):
    a = math.atan2(y2 - y1, x2 - x1)
    hx = [x2 - 9*math.cos(a-.4), y2 - 9*math.sin(a-.4), x2 - 9*math.cos(a+.4), y2 - 9*math.sin(a+.4)]
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="2"/>'
            f'<polygon points="{x2},{y2} {hx[0]:.1f},{hx[1]:.1f} {hx[2]:.1f},{hx[3]:.1f}" fill="{col}"/>')

def svg(w, h, body):
    return f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">{body}</svg>'

# ---------- Fig 1: pipeline ----------
def fig_pipeline():
    b = ""
    b += box(10, 60, 150, 90, "Gearbox rig", "BO motor + gear pair + load cap", "var(--d)")
    b += box(220, 10, 150, 40, "MPU-6050", "vibration 1 kHz", "var(--a)")
    b += box(220, 60, 150, 40, "Mic ICS-43434", "sound 16 kHz", "var(--a)")
    b += box(220, 110, 150, 40, "ACS712", "motor current 4 kHz", "var(--a)")
    b += box(220, 160, 150, 40, "DS18B20", "temperature 1 Hz", "var(--a)")
    b += box(430, 60, 140, 90, "ESP32-S3 puck", "windows of 1 s", "var(--e)")
    b += box(630, 10, 180, 40, "Features (~25)", "mesh, sidebands, envelope", "var(--b)")
    b += box(630, 60, 180, 40, "Models", "gear ID, score, chip, load", "var(--b)")
    b += box(630, 110, 180, 40, "Rules", "jam, shock, unknown", "var(--b)")
    b += box(630, 160, 180, 40, "BLE to phone", "score, meter, alerts", "var(--c)")
    for y in (30, 80, 130, 180):
        b += arrow(160, 105, 220, y)
        b += arrow(370, y, 430, 105)
    for y in (30, 80, 130):
        b += arrow(570, 105, 630, y)
    b += arrow(570, 105, 630, 180)
    return svg(820, 215, b)

# ---------- Fig 2: gearbox cartoon ----------
def gear(cx, cy, r, n, col):
    pts = []
    for i in range(n*2):
        a = math.pi*i/n
        rr = r if i % 2 == 0 else r*0.82
        a2 = a
        pts.append(f"{cx+rr*math.cos(a2):.1f},{cy+rr*math.sin(a2):.1f}")
        a3 = a + math.pi/(2*n)
        pts.append(f"{cx+rr*math.cos(a3):.1f},{cy+rr*math.sin(a3):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{col}" fill-opacity=".18" stroke="{col}" stroke-width="2"/>'

def fig_gearbox():
    b = ""
    b += '<rect x="20" y="95" width="190" height="90" rx="10" fill="var(--d)" fill-opacity=".15" stroke="var(--d)" stroke-width="2"/>'
    b += '<text x="115" y="145" text-anchor="middle" class="t">BO motor</text>'
    b += '<text x="115" y="163" text-anchor="middle" class="m s">drives input shaft</text>'
    b += gear(290, 140, 42, 18, "var(--a)")
    b += '<text x="290" y="145" text-anchor="middle" class="s t">18 T</text>'
    b += '<text x="290" y="80" text-anchor="middle" class="m s">input gear</text>'
    b += gear(375, 140, 58, 25, "var(--b)")
    b += '<text x="375" y="145" text-anchor="middle" class="s t">25 T</text>'
    b += '<text x="375" y="60" text-anchor="middle" class="m s">output gear</text>'
    b += '<circle cx="375" cy="140" r="64" fill="none" stroke="var(--c)" stroke-width="3" stroke-dasharray="6 4"/>'
    b += '<text x="470" y="95" class="s t" fill="var(--c)">load cap L1/L2/L3</text>'
    b += '<text x="470" y="112" class="m s">friction band pressed on the</text><text x="470" y="127" class="m s">output hub (more drag = more load)</text>'
    b += arrow(468, 105, 436, 125, "var(--c)")
    b += '<rect x="215" y="215" width="120" height="34" rx="6" fill="var(--e)" fill-opacity=".15" stroke="var(--e)" stroke-width="2"/>'
    b += '<text x="275" y="237" text-anchor="middle" class="t">Puck (clipped on)</text>'
    b += arrow(275, 215, 275, 185, "var(--e)")
    b += '<text x="470" y="215" class="s t">Gear states</text>'
    b += '<text x="470" y="232" class="m s">G0 healthy, G1-G4 worn (thinner, rounder teeth),</text>'
    b += '<text x="470" y="247" class="m s">GX one input tooth 60% removed (knock once per turn)</text>'
    return svg(780, 270, b)

# ---------- Fig 3: spectrum cartoon ----------
def fig_spectrum():
    W, H = 780, 300
    b = ""
    left, right, top, bot = 50, 750, 30, 250
    b += f'<line x1="{left}" y1="{bot}" x2="{right}" y2="{bot}" stroke="var(--mut)"/><line x1="{left}" y1="{top}" x2="{left}" y2="{bot}" stroke="var(--mut)"/>'
    b += f'<text x="{(left+right)/2}" y="{bot+32}" text-anchor="middle" class="m">frequency</text>'
    b += f'<text x="14" y="{(top+bot)/2}" class="m" transform="rotate(-90 14 {(top+bot)/2})">vibration amplitude (illustration)</text>'
    fm = 150  # mesh fundamental px offset
    states = [("G0 healthy", "var(--b)", 0.0), ("G2 worn", "var(--d)", 0.5), ("G4 worn", "var(--c)", 1.0)]
    for si, (name, col, w) in enumerate(states):
        pts = []
        for x in range(left, right+1, 2):
            f = x - left
            v = 4
            for k, amp in ((1, 120), (2, 60), (3, 30)):
                c = fm*k
                v += amp*(1+0.35*w*k)*math.exp(-((f-c)/5)**2)
                for sb in (-1, 1):
                    v += amp*0.18*(0.3+1.8*w)*math.exp(-((f-(c+sb*28))/4)**2)
            v *= 1 - 0.0*si
            pts.append(f"{x},{bot - v*0.85:.1f}")
        b += f'<polyline points="{" ".join(pts)}" fill="none" stroke="{col}" stroke-width="2"/>'
        b += f'<text x="{right-110}" y="{top+16+si*18}" fill="{col}" class="t" style="fill:{col}">{name}</text>'
    for k in (1, 2, 3):
        b += f'<text x="{left+fm*k}" y="{bot+16}" text-anchor="middle" class="s m">{k}x mesh</text>'
    b += f'<text x="{left+fm+28}" y="{top+120}" class="s m">sidebands</text>'
    b += f'<text x="{left+fm+28}" y="{top+134}" class="s m">grow with wear</text>'
    return svg(W, H, b)

# ---------- Fig 4: chip envelope ----------
def fig_chip():
    W, H = 780, 240
    b = ""
    left, right = 50, 750
    for row, (name, col, chip) in enumerate((("Healthy: smooth envelope", "var(--b)", False), ("Chipped (GX): one knock per input turn", "var(--c)", True))):
        y0 = 70 + row*100
        b += f'<text x="{left}" y="{y0-42}" class="t" style="fill:{col}">{name}</text>'
        pts = []
        for x in range(left, right+1, 2):
            v = 10 + 4*math.sin(x/9) + 3*math.sin(x/4.3)
            if chip:
                ph = (x-left) % 140
                v += 55*math.exp(-((ph-20)/3)**2)
            pts.append(f"{x},{y0 + 30 - v*0.9:.1f}")
        b += f'<polyline points="{" ".join(pts)}" fill="none" stroke="{col}" stroke-width="2"/>'
        b += f'<line x1="{left}" y1="{y0+30}" x2="{right}" y2="{y0+30}" stroke="var(--line)"/>'
    b += f'<text x="{left}" y="228" class="m s">time (illustration)</text>'
    for k in range(5):
        b += f'<line x1="{left+20+k*140}" y1="105" x2="{left+20+k*140}" y2="205" stroke="var(--c)" stroke-dasharray="3 4" opacity=".5"/>'
    return svg(W, H, b)

# ---------- Fig 5: run matrix ----------
def fig_matrix():
    gears = ["G0 healthy", "G1 wear 1", "G2 wear 2", "G3 wear 3", "G4 wear 4", "GX chipped"]
    loads = ["No load", "L1", "L2", "L3"]
    stage1 = {(g, 0) for g in range(5)}
    stage2 = {(g, l) for g in (0, 1, 2, 3, 5) for l in (1, 2, 3)} | {(5, 0)}
    b = ""
    x0, y0, cw, ch = 130, 40, 120, 38
    for j, l in enumerate(loads):
        b += f'<text x="{x0+j*cw+cw/2}" y="{y0-12}" text-anchor="middle" class="t">{l}</text>'
    for i, g in enumerate(gears):
        b += f'<text x="{x0-10}" y="{y0+i*ch+ch/2+4}" text-anchor="end" class="t">{g}</text>'
        for j in range(4):
            if (i, j) in stage1:
                col, lab = "var(--a)", "Stage 1"
            elif (i, j) in stage2:
                col, lab = "var(--b)", "Stage 2"
            else:
                col, lab = None, "not run"
            if col:
                b += f'<rect x="{x0+j*cw+3}" y="{y0+i*ch+3}" width="{cw-6}" height="{ch-6}" rx="5" fill="{col}" fill-opacity=".22" stroke="{col}" stroke-width="1.5"/>'
                b += f'<text x="{x0+j*cw+cw/2}" y="{y0+i*ch+ch/2+4}" text-anchor="middle" class="s">{lab}</text>'
            else:
                b += f'<rect x="{x0+j*cw+3}" y="{y0+i*ch+3}" width="{cw-6}" height="{ch-6}" rx="5" fill="none" stroke="var(--line)" stroke-dasharray="3 3"/>'
                b += f'<text x="{x0+j*cw+cw/2}" y="{y0+i*ch+ch/2+4}" text-anchor="middle" class="s m">{lab}</text>'
    b += f'<text x="{x0+4*cw+20}" y="{y0+20}" class="s m">Each filled cell =</text>'
    b += f'<text x="{x0+4*cw+20}" y="{y0+36}" class="s m">3 remounts x 60 s</text>'
    return svg(780, 290, b)

# ---------- Fig 6: thupid score ----------
def fig_score():
    W, H = 780, 280
    left, right, top, bot = 70, 740, 30, 230
    b = f'<line x1="{left}" y1="{bot}" x2="{right}" y2="{bot}" stroke="var(--mut)"/><line x1="{left}" y1="{top}" x2="{left}" y2="{bot}" stroke="var(--mut)"/>'
    pts = []
    xs = {}
    for i in range(5):
        xs[i] = left + 40 + i*(right-left-80)/4
    scores = [100, 78, 52, 27, 4]
    for i in range(5):
        y = bot - scores[i]/100*(bot-top)
        pts.append((xs[i], y))
    b += '<polyline points="' + " ".join(f"{x:.0f},{y:.0f}" for x, y in pts) + '" fill="none" stroke="var(--a)" stroke-width="2" stroke-dasharray="5 4"/>'
    for i, (x, y) in enumerate(pts):
        b += f'<circle cx="{x:.0f}" cy="{y:.0f}" r="7" fill="var(--a)"/>'
        b += f'<text x="{x:.0f}" y="{bot+20}" text-anchor="middle" class="t">G{i}</text>'
        b += f'<text x="{x:.0f}" y="{y-12:.0f}" text-anchor="middle" class="s">{scores[i]}</text>'
    mx = (xs[1]+xs[2])/2
    my = (pts[1][1]+pts[2][1])/2
    b += f'<circle cx="{mx:.0f}" cy="{my:.0f}" r="8" fill="none" stroke="var(--d)" stroke-width="3"/>'
    b += f'<text x="{mx+14:.0f}" y="{my-8:.0f}" class="s t" style="fill:var(--d)">a half-worn gear lands between G1 and G2</text>'
    b += f'<text x="{mx+14:.0f}" y="{my+8:.0f}" class="s m">score about 65: this is the interpolation</text>'
    b += f'<text x="26" y="{(top+bot)/2}" class="m" transform="rotate(-90 26 {(top+bot)/2})">thupid score</text>'
    b += f'<text x="{(left+right)/2}" y="{H-8}" text-anchor="middle" class="m">measured wear steps (values illustrative, set by the fitted model)</text>'
    return svg(W, H, b)

# ---------- Fig 7: meter ----------
def fig_meter():
    W, H = 780, 230
    b = ""
    cx, cy, r = 190, 180, 130
    for k, col in enumerate(("var(--b)", "var(--d)", "var(--c)")):
        a1 = math.pi + k*math.pi/3
        a2 = math.pi + (k+1)*math.pi/3
        x1, y1 = cx + r*math.cos(a1), cy + r*math.sin(a1)
        x2, y2 = cx + r*math.cos(a2), cy + r*math.sin(a2)
        b += f'<path d="M{x1:.1f},{y1:.1f} A{r},{r} 0 0 1 {x2:.1f},{y2:.1f}" fill="none" stroke="{col}" stroke-width="22"/>'
    a = math.pi + 0.62*math.pi
    b += f'<line x1="{cx}" y1="{cy}" x2="{cx+r*0.85*math.cos(a):.1f}" y2="{cy+r*0.85*math.sin(a):.1f}" stroke="var(--fg)" stroke-width="4"/>'
    b += f'<circle cx="{cx}" cy="{cy}" r="9" fill="var(--fg)"/>'
    b += f'<text x="{cx-r-8}" y="{cy+18}" class="s m">0%</text><text x="{cx+r-14}" y="{cy+18}" class="s m">100%</text>'
    b += f'<text x="{cx}" y="{cy+30}" text-anchor="middle" class="t">load / predicted max</text>'
    b += '<text x="400" y="50" class="t">How the meter works</text>'
    lines = ["1. Mount a gear. The model reads its thupid score.",
             "2. For that gear it knows the max load: the load where current or",
             "   vibration would cross the limit (worn gears have a lower max).",
             "3. Add L1, L2, L3: live current says how much load is applied.",
             "4. Needle = applied load / predicted max.",
             "Green safe, amber close, red at the limit."]
    for i, t in enumerate(lines):
        b += f'<text x="400" y="{78+i*22}" class="s">{html.escape(t)}</text>'
    return svg(W, H, b)

# ---------- Fig 8: sensor-vs-signature ----------
def fig_sensors():
    rows = ["MPU-6050 vibration", "Mic sound", "ACS712 current", "DS18B20 temp"]
    cols = ["Gear ID", "Wear level", "Chipped", "Load", "Jam / shock"]
    # 0 weak, 1 maybe, 2 strong (hypotheses to be confirmed by ablation)
    hyp = [[2, 2, 2, 1, 2], [2, 2, 2, 0, 1], [1, 0, 0, 2, 2], [0, 0, 0, 1, 0]]
    b = ""
    x0, y0, cw, ch = 190, 50, 115, 42
    for j, c in enumerate(cols):
        b += f'<text x="{x0+j*cw+cw/2}" y="{y0-14}" text-anchor="middle" class="t">{c}</text>'
    for i, r in enumerate(rows):
        b += f'<text x="{x0-10}" y="{y0+i*ch+ch/2+4}" text-anchor="end" class="t">{r}</text>'
        for j in range(5):
            v = hyp[i][j]
            op = (".06", ".3", ".65")[v]
            b += f'<rect x="{x0+j*cw+3}" y="{y0+i*ch+3}" width="{cw-6}" height="{ch-6}" rx="5" fill="var(--a)" fill-opacity="{op}" stroke="var(--line)"/>'
            b += f'<text x="{x0+j*cw+cw/2}" y="{y0+i*ch+ch/2+4}" text-anchor="middle" class="s">{("weak","maybe","strong")[v]}</text>'
    return svg(780, 240, b)

# ---------- Fig 9: timeline ----------
def fig_timeline():
    b = ""
    items = [("18 Dec, now to night", "Logger firmware, logger.py, gearbox features, synthetic run, bare-motor tests, verify prints", "var(--a)"),
             ("19 Dec, early", "Stage 1 + 2 collection (about 3 h), train, validate, rank sensors", "var(--b)"),
             ("19 Dec, midday", "Port score and jam rules to the device, BLE meter, rehearse", "var(--e)"),
             ("Freeze, 2 h before judging", "No more changes; demo only", "var(--c)")]
    for i, (t, d, col) in enumerate(items):
        x = 20 + i*190
        b += f'<rect x="{x}" y="30" width="180" height="150" rx="8" fill="{col}" fill-opacity=".12" stroke="{col}" stroke-width="2"/>'
        b += f'<text x="{x+90}" y="55" text-anchor="middle" class="t">{t.split(",")[0]}</text>'
        sub = t.split(",")[1].strip() if "," in t else ""
        b += f'<text x="{x+90}" y="72" text-anchor="middle" class="s m">{sub}</text>'
        words = d.split()
        line, ly = "", 98
        for w in words:
            if len(line)+len(w) > 24:
                b += f'<text x="{x+90}" y="{ly}" text-anchor="middle" class="s">{html.escape(line)}</text>'
                ly += 16; line = w
            else:
                line = (line+" "+w).strip()
        b += f'<text x="{x+90}" y="{ly}" text-anchor="middle" class="s">{html.escape(line)}</text>'
        if i < 3:
            b += arrow(x+181, 105, x+189, 105)
    return svg(780, 200, b)

def fig(svgtxt, cap):
    return f"<figure>{svgtxt}<figcaption>{cap}</figcaption></figure>"

PAGE = f"""<!doctype html><html><head><meta charset="utf-8"><title>Thupid model report: gearbox</title><style>{CSS}</style></head><body>
<h1>Thupid model report and plan</h1>
<div class="sub">Gearbox rig only &middot; 18 Dec 2026 &middot; hackathon ends 19 Dec</div>

<div class="note"><b>Status.</b> The gearbox parts (v5) are at the 3D printer, so no gear is in hand yet. The firmware is not done, and only a <code>mic_test</code> stub exists. Every picture below is a schematic or an illustration of the idea. None of it is measured data. Real signatures come after the first runs.</div>

<h2>1. The idea in one picture</h2>
<p>A geared motor has a gear pair that wears. The puck clips onto the machine, listens, feels the vibration, and watches the motor current. It learns what <i>this</i> machine normally looks like, then reports how worn the gear is, how much load it can still take, and whether something violent just happened.</p>
{fig(fig_pipeline(), "Fig 1. Data path from the machine to the phone. Four sensors feed the puck, which turns 1-second windows into features, then models and rules.")}

<h2>2. What we are testing on</h2>
<p>The motor drives an 18-tooth input gear that meshes with a 25-tooth output gear. A friction cap on the output hub adds load. Swapping the gear pair changes the wear state, so the same rig stands in for a machine at different ages.</p>
{fig(fig_gearbox(), "Fig 2. The rig. Gear set: healthy G0, worn G1 to G4, chipped GX. Load caps L1, L2, L3 press on the output hub.")}
<div class="grid">
<div class="card"><b>Wear steps G1-G4</b>Teeth thinned by 0.10 to 0.40 mm and tips rounded by 0.15 to 0.60 mm. Four discrete steps stand in for "wear over time".</div>
<div class="card"><b>Chipped GX</b>One input-gear tooth 60% removed. It knocks once per input revolution.</div>
<div class="card"><b>Loads L1-L3</b>Estimated 25, 50, 75 N.mm. These are unverified, so we measure the real load with motor current.</div>
</div>

<h2>3. What the sensors can see</h2>
<p>When two gears mesh they make a vibration at the <b>mesh frequency</b> (input speed times 18 teeth) and at its multiples. Wear spreads energy into <b>sidebands</b> around those peaks. A chipped tooth adds a sharp knock once per turn, which shows up in the envelope of the signal and not in the average level.</p>
{fig(fig_spectrum(), "Fig 3. Illustration only. As the gear wears, the mesh peaks rise and sidebands grow. The model learns this pattern per machine.")}
{fig(fig_chip(), "Fig 4. Illustration only. A healthy gear gives a smooth envelope. A chipped tooth adds one spike per input revolution, so envelope kurtosis and impulse energy flag it.")}
<h3>Features per 1-second window (about 25)</h3>
<ul>
<li>Vibration, 3 axes: RMS, kurtosis, crest factor, mesh harmonics 1x/2x/3x, sidebands, envelope peak at once-per-turn.</li>
<li>Sound: band powers, mesh-band level, spectral centroid.</li>
<li>Current: mean (load), ripple, commutation frequency (gives motor speed, so no tachometer needed), spectral peak at once-per-turn.</li>
<li>Temperature rise.</li>
</ul>

<h2>4. The four stages</h2>
<div class="grid">
<div class="card"><b style="color:var(--a)">Stage 1: which gear, how worn</b>Run G0 to G4 with no load. Train a gear classifier. Then fit a wear axis so in-between wear can be placed.</div>
<div class="card"><b style="color:var(--b)">Stage 2: thupid score and chip</b>Repeat with L1-L3 on G0, G1, G2, G3 and GX. Score is learned from baseline plus loaded runs. A chip detector raises a flag.</div>
<div class="card"><b style="color:var(--e)">Stage 3: max load and meter</b>For each gear, predict the load at which current or vibration hits the limit. Show applied load as a share of that max.</div>
<div class="card"><b style="color:var(--c)">Stage 4: extreme anomalies</b>Jam or stall, violent shock, and anything unlike every recorded signature.</div>
</div>

<h2>5. Data collection plan</h2>
{fig(fig_matrix(), "Fig 5. Run matrix. Blue cells are Stage 1, green cells are Stage 2. G4 with loads is not run, since a badly worn gear under load risks breaking the print.")}
<ul>
<li>Same frame, motor, supply and puck position every run. Mark the clip position on the frame.</li>
<li>Per filled cell: 3 full remounts (swap the gear each time) of 60 s each. Drop the first 10 s as warm-up.</li>
<li>At least 2 sessions, in shuffled order, so wear does not line up with time or temperature.</li>
<li>Windows of 1 s with 50% overlap give about 100 windows per run. Labels come from a <code>runs.csv</code> row per run, never typed per window.</li>
<li>Take caps off between sessions (PLA creeps). Log current as the real load measure.</li>
<li>Total: 25 cells x 3 remounts x 1 min is about 75 min of running, plus swaps. Budget about 3 h.</li>
</ul>

<h2>6. Models</h2>
<ul>
<li><b>Baseline:</b> z-score every feature against the healthy G0 runs on this machine. This is the "it learns your machine" step.</li>
<li><b>Gear ID (Stage 1):</b> LDA first, then k-NN or a small random forest. Small enough to export to the ESP32-S3.</li>
<li><b>Thupid score:</b> project features onto one wear axis (LDA or PLS fitted to wear 0 to 4), then map with a monotonic curve so G0 is 100 and G4 is 0. A gear between two steps lands between their scores.</li>
<li><b>Chip detector:</b> envelope kurtosis plus once-per-turn impulse energy, trained on non-chipped data, flags CHIPPED and overrides the score.</li>
<li><b>Max load:</b> per gear, fit how current and vibration grow with load, extrapolate to a limit (current near 80% of stall, or a kurtosis limit), as a function of the thupid score.</li>
<li><b>Stage 4:</b> rules for JAM (current above stall level or speed under 30% for 200 ms) and SHOCK (vibration peak over 6 sigma), plus distance from all known signatures for UNKNOWN.</li>
</ul>
{fig(fig_score(), "Fig 6. The thupid score. Measured steps give anchor points. A worn gear that falls between steps gets an interpolated score, which is how it predicts wear over time.")}
{fig(fig_meter(), "Fig 7. The load meter.")}

<h2>7. Which sensor carries the signature?</h2>
<p>We do not assume. We test: retrain with each sensor group removed, and with each alone, and rank by how much leave-one-session-out accuracy drops (and load error rises). Permutation importance is a second check. The picture below is our <b>guess</b> to be confirmed by that test.</p>
{fig(fig_sensors(), "Fig 8. Hypothesis, not a result. Vibration and sound are expected to carry gear wear and chip. Current is expected to carry load and jam.")}

<h2>8. Validation</h2>
<ul>
<li>Leave-one-session-out and leave-one-remount-out, with confusion matrices.</li>
<li>If accuracy drops sharply across remounts, the model learned the mounting and not the gear. Fix: more remounts and per-run normalisation.</li>
<li>Report the sensor ranking from section 7 as a chart for the judges.</li>
</ul>

<h2>9. Work while prints and firmware are pending</h2>
<ul>
<li>Firmware v0 logger, grown from <code>mic_test</code>: MPU 1 kHz, mic 16 kHz, ACS712 4 kHz, DS18B20 1 Hz, one shared timestamp, binary frames over USB serial.</li>
<li>Laptop <code>logger.py</code> writes one file per run plus a <code>runs.csv</code> row (gear, load, session, remount, supply voltage, ambient temperature, notes).</li>
<li>Rewrite <code>sim/features.py</code> for a gearbox (mesh harmonics, sidebands, envelope, current ripple). The old features assume a different machine and are dropped.</li>
<li>Build a synthetic gearbox signal generator, so features, models, meter and report run end to end before real data.</li>
<li>Try the logger on the bare motor with hand-made faults (a nick in the BO wheel, tape mass, finger braking). This tests sensor sync and the jam rule today.</li>
</ul>

<h2>10. Demo flow</h2>
<ol>
<li>Clip on, 60 s baseline with G0.</li>
<li>Swap gears in front of the judges. Live gear ID and thupid score update.</li>
<li>Add L1, L2, L3. The meter rises toward the max for that gear.</li>
<li>Swap in GX. The CHIPPED flag appears.</li>
<li>Pinch the shaft. JAM alert.</li>
<li>Show the sensor-ranking chart.</li>
</ol>

<h2>11. Risks and fallbacks</h2>
<ul>
<li><b>Prints late or bad fit:</b> use BO-wheel faults (filed nicks, added mass, friction band) as the wear steps. The pipeline is the same.</li>
<li><b>Wear steps not separable:</b> merge to healthy, mid, worn and chipped.</li>
<li><b>Frame resonance near the mesh frequency:</b> change the motor voltage. Keep the same frame for all runs.</li>
<li><b>Load values wrong:</b> they are estimates, so calibrate each cap from measured current.</li>
<li><b>Firmware slips:</b> run features and models on the laptop from the serial stream. Keep only the jam rule on the device.</li>
</ul>

<h2>12. Timeline</h2>
{fig(fig_timeline(), "Fig 9. Remaining time.")}
</body></html>"""

open("report.html", "w", encoding="utf-8").write(PAGE)
print(len(PAGE))
