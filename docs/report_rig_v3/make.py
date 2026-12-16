import csv, html, json
rows = list(csv.DictReader(open('../BOM_FULL.csv')))
est = json.load(open('../../cad_rig/out/print_estimate.json'))
def tbl(sections, cols=("ref","item","shop_code","qty","unit_rs","line_rs","notes")):
    out = ['<table><tr>' + ''.join(f'<th>{c}</th>' for c in ("Ref","Item","Shop code","Qty","₹ each","₹ line","Notes")) + '</tr>']
    for r in rows:
        if r['section'][0] in sections:
            dropped = 'DROPPED' in r['notes']
            out.append('<tr%s>' % (' class="drop"' if dropped else '') + ''.join(f'<td>{html.escape(r[c])}</td>' for c in cols) + '</tr>')
    out.append('</table>'); return '\n'.join(out)
def total(secs):
    return sum(int(r['line_rs']) for r in rows if r['section'][0] in secs and 'DROPPED' not in r['notes'])
A,B,C,D,E = (total(x) for x in 'ABCDE'); shop = A+B+C+D+E
prints = ''.join(f"<tr><td>{p['part']}</td><td>{p['volume_cm3']}</td><td>{p['est_grams']}</td></tr>" for p in est['parts'])
page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>machine_ecg: bare BO motor rig, device mount, PCB and BOM</title>
<style>
:root{{--ink:#1d2330;--mut:#5b6475;--bg:#f6f7fa;--card:#fff;--acc:#2a5fa8;--warn:#b4531a;--ok:#2d7a46}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 -apple-system,Helvetica,Arial,sans-serif}}
main{{max-width:1000px;margin:0 auto;padding:28px 20px 80px}}
h1{{font-size:30px;margin:0 0 4px}} h2{{margin:42px 0 8px;font-size:23px;border-bottom:2px solid #dfe3ec;padding-bottom:6px}} h3{{margin:22px 0 6px}}
.sub{{color:var(--mut)}} figure{{margin:16px 0}} img{{max-width:100%;border:1px solid #dfe3ec;border-radius:8px;background:#fff}}
figcaption{{color:var(--mut);font-size:14px;margin-top:4px}}
.card{{background:var(--card);border:1px solid #dfe3ec;border-radius:10px;padding:14px 18px;margin:14px 0}}
.warn{{border-left:5px solid var(--warn)}} .ok{{border-left:5px solid var(--ok)}}
table{{border-collapse:collapse;width:100%;font-size:14px;background:#fff;margin:10px 0}} th,td{{border:1px solid #dfe3ec;padding:5px 8px;text-align:left;vertical-align:top}} th{{background:#eef1f7}}
tr.drop td{{color:#8a8f9c;text-decoration:line-through}} code{{background:#eef1f7;padding:1px 5px;border-radius:4px}}
.big{{font-size:20px;font-weight:600}} .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}}
</style></head><body><main>
<h1>machine_ecg: the rig, the device mount, the PCB and the BOM</h1>
<p class="sub">Team 53 · PCB Cupid Hardware Hackathon 4.0 · 16 Dec 2026 · the puck is the product; the BO-motor rig only simulates a machine so we can show it working.</p>

<div class="card ok"><b>In one minute.</b> We take a cheap BO motor, <b>take the gearbox out</b> and use the bare motor as a miniature machine. It spins a small red rotor with six nuts on it. The motor sits in a printed clamp on a plate that floats on four springs, and <b>our puck is strapped to that same plate</b>, so it feels what the motor feels. Remove a nut and the rotor is unbalanced. Loosen the clamp and the mount is loose. Tighten the brake bolt and the motor is loaded. The puck learns the healthy signature first, then flags those changes.</div>

<h2>1. Why a bare motor, and what it means for the puck</h2>
<p>A BO motor is a tiny motor plus a plastic gearbox. The gearbox slows it to a few turns per second, which is too slow for the puck's accelerometer to learn anything useful. With the gears out, the motor spins at its natural speed. For a typical 130-size can that is roughly <b>8,000 to 13,000 rpm at 3 to 6 V</b>, so a rotation frequency of about <b>130 to 220 Hz</b>. These numbers are typical, not measured on our motor. Measure yours with the mic app or a phone tachometer once it runs.</p>
<ul>
<li><b>Vibration (MPU-6050):</b> sampled at 1 kHz with a 260 Hz filter, so it sees the rotation frequency as long as we run at <b>about 4 V or less</b>. Above that, the fundamental can slip past the filter. Use the buck converter's knob to stay low.</li>
<li><b>Sound (ICS-43434 mic):</b> sees brush and bearing noise well above that, up to 8 kHz.</li>
<li><b>Current (INA219):</b> a free-running bare motor draws roughly 70 to 150 mA. Loading it with the brake shows up here first.</li>
<li><b>Temperature (DS18B20):</b> tape the probe to the motor can.</li>
</ul>
<div class="card warn"><b>What I could not verify.</b> The real size of the bare motor inside your BO motor is unknown until you open it. The CAD assumes a common 130-size can: 20.4 × 15.4 × 25 mm with a 2 mm shaft. If yours differs, change the motor numbers at the top of <code>cad_rig/build.py</code> and run it again.</div>

<h3>Opening the BO motor</h3>
<ol>
<li>Unscrew or unclip the gearbox cover and lift the gears out. Keep the small screws.</li>
<li>The motor is the metal can. Free it from its plastic seat. Some are held by two screws, some are simply clipped.</li>
<li>A small plastic or brass pinion gear is pressed on the 2 mm shaft. Pull it off with pliers, rocking it slowly. Do not bend the shaft.</li>
<li>Solder (or clip) two thin wires to the two tabs on the back of the can.</li>
<li>Measure the can: width across the round sides, width across the flats, length, shaft length. Put the numbers in <code>build.py</code> if they differ.</li>
</ol>
<p>If the motor will not come out without breaking, buy a second one. At ₹129 it is cheaper than losing a day.</p>

<h2>2. The rig</h2>
<figure><img src="rigv3_assembly.png" alt="Rig assembly"><figcaption>Whole rig: base, floating machine plate, motor clamp, rotor, brake and the puck strapped on. The green sheet is the power deck for the buck converter and the INA219.</figcaption></figure>
<figure><img src="rigv3_exploded.png" alt="Exploded view"><figcaption>Exploded: base, plate, cradle body, bare motor, cradle cap, rotor, brake, puck and the two straps.</figcaption></figure>
<div class="grid">
<figure><img src="rigv3_side.png" alt="Side"><figcaption>Side view</figcaption></figure>
<figure><img src="rigv3_top.png" alt="Top"><figcaption>Top view</figcaption></figure>
</div>

<h3>Parts and the STL files</h3>
<table><tr><th>STL (in <code>cad_rig/out/</code>)</th><th>What it is</th><th>How to make it</th></tr>
<tr><td>base_plate.stl</td><td>170 × 110 × 6 mm. Four M3 bolt holes with counterbores for the bolt heads underneath.</td><td>Print flat. Alternative: <code>dxf/base_plate_acrylic.dxf</code> on 3 mm clear acrylic (see the note below).</td></tr>
<tr><td>machine_plate.stl</td><td>The "machine". L-shaped 158 × 80 × 4 mm. Floats on four springs. Has hex nut pockets underneath, four strap slots and four corner lips that locate the puck.</td><td>Print flat, top up.</td></tr>
<tr><td>motor_cradle_body.stl, motor_cradle_cap.stl</td><td>Two-piece clamp for the bare motor. Four M3 × 25 screws go through both, through the plate, into nuts sunk under the plate.</td><td>Print each on its flat face.</td></tr>
<tr><td>rotor.stl</td><td>30 mm disc on a 8 mm hub with a 1.9 mm bore. Six hex pockets hold M3 nuts as balance masses.</td><td>Print with the nut-pocket face up. Press on the shaft; add a drop of Anabond if loose.</td></tr>
<tr><td>brake_post.stl, brake_pad.stl</td><td>An M3 screw with a spring pushes the pad onto the rotor rim. That is the load knob.</td><td>Epoxy the post to the plate tab. Glue a strip of felt on the pad.</td></tr>
<tr><td>power_deck.stl</td><td>120 × 70 × 3 mm sheet with tie slots for the buck module, INA219 and perfboard.</td><td>Print, or <code>dxf/power_deck_acrylic.dxf</code> on acrylic.</td></tr>
<tr><td>bo_motor_bare.stl, puck_proxy.stl</td><td><b>Not printed.</b> Stand-ins for the motor and the puck so you can check fit in any CAD viewer.</td><td>Reference only.</td></tr></table>
<div class="card warn"><b>Print estimate.</b> About <b>{est['total_g']} g</b> of PLA, roughly <b>₹{est['est_cost_rs']}</b>, against the ₹2,000 workshop budget. That uses <b>assumed</b> prices (₹8 per gram and a ₹150 setup fee); the workshop has not published its rates. The reference PDF says prints longer than about 4 hours may be rejected. The base plate is the biggest piece, so ask for its print time. If it is too long, use the acrylic DXF files (3 mm clear acrylic only). The acrylic base has no counterbores, so bolt heads would stick out underneath. Put the base on four stick-on feet.</div>
<table><tr><th>Part</th><th>Solid volume cm³</th><th>Est. grams</th></tr>{prints}</table>
<p class="sub">Every STL was checked by script: each shell is closed with no stray edges (the cradle and rotor are made of several touching shells, which slicers merge). I did not slice them, so the first print is the real test.</p>

<h2>3. How the device attaches</h2>
<figure><img src="rigv3_device_mount.png" alt="Device mount"><figcaption>The device on the machine plate: four corner lips locate it, two cable-tie straps hold it down through slots in the plate.</figcaption></figure>
<figure><img src="rigv3_plate.png" alt="Plate"><figcaption>Plate without the puck: lips, strap slots, the motor cradle and the rotor.</figcaption></figure>
<div class="grid">
<div class="card"><b>On the rig</b><br>Set the puck between the four lips. Thread two cable ties through each pair of slots, over the lid and back under the plate. A single 100 mm tie is too short: chain two. Pull tight. The puck now moves with the plate, which is the whole point: the plate carries the motor's vibration straight into the puck.</div>
<div class="card"><b>On a real steel machine</b><br>The puck has four 10 mm magnets in its base. Magnets are the quickest way to fit it to a motor housing or a bearing cap. They cannot grip plastic or acrylic, so the rig uses straps.</div>
<div class="card"><b>On any other machine</b><br>Epoxy a small flat pad (G-Seal) to the housing and strap the puck onto it. An epoxied pad transmits vibration far better than a magnet on a painted cover.</div></div>
<p><b>Why the strap and not magnets here:</b> four magnets cost ₹156 and only hold on steel. The rig plate is plastic, so they would do nothing, and the budget is tight.</p>

<h2>4. What you can break on purpose</h2>
<table><tr><th>Fault</th><th>What you do</th><th>What the puck should see</th></tr>
<tr><td>Imbalance</td><td>Lift one nut out of the rotor.</td><td>A stronger spike at the rotation frequency. Slightly higher noise.</td></tr>
<tr><td>Loose mount</td><td>Loosen two clamp nuts, or the nut on top of one spring bolt.</td><td>Harmonics and a wider hump around the rotation frequency; rattling in the mic.</td></tr>
<tr><td>Load / drag</td><td>Wind the brake screw in a little at a time.</td><td>Current up (INA219), speed down, sound changes, then the motor warms.</td></tr>
<tr><td>Overheating</td><td>Hold the motor against a load for several minutes, or warm it from outside with a hair dryer if the team has one (not bought).</td><td>Temperature climbs on the DS18B20.</td></tr>
<tr><td><b>Not a fault</b>: speed change</td><td>Turn the buck converter knob.</td><td>The puck must <b>not</b> alarm: the frequency moves but the machine is fine. This is the test that shows it learned the machine rather than one number.</td></tr></table>
<p><b>Power chain:</b> 12 V adapter → buck converter (speed knob) → INA219 on the motor wire → bare motor. Connect the motor supply ground to the puck ground at one point only. Reverse polarity can kill the buck module.</p>

<h2>5. The PCB (basic version, as you asked)</h2>
<figure><img src="pcb_basic_top.png" alt="PCB top render"><figcaption>94 × 64 mm board with four M3 holes. Sockets for the Glyph and the sensor modules, the buzzer, the CT screw terminal, the probe connector and the headers for OLED, mic and UART.</figcaption></figure>
<div class="card warn"><b>Honest status.</b> This is the carrier board from the earlier run. The outline, mounting holes and part placement are done and fit inside the puck's 96 × 66 mm cavity. The tracks are <b>not finished</b> (an earlier routing run left a few nets unrouted) and there are <b>no Gerber files</b> yet. The upload deadline is about 12:00 on 17 Dec. This board was kept as a placeholder because you said not to spend time on it. When you want it finished, that is the first thing to do.</div>

<h2>6. Full BOM</h2>
<p>Everything below is from the shop except where marked. The shop codes were checked against the catalog earlier. Struck-through rows are dropped from the total.</p>
<h3>A. PCB and electronics (the puck): ₹{A}</h3>{tbl('A')}
<h3>B. Puck mechanical: ₹{B}</h3>{tbl('B')}
<h3>C. Rig current sensor: ₹{C}</h3>{tbl('C')}
<h3>D. Rig electrics: ₹{D}</h3>{tbl('D')}
<h3>E. Rig hardware: ₹{E}</h3>{tbl('E')}
<h3>F to H. Fee, outside parts, workshop</h3>{tbl('FGH')}
<div class="card"><span class="big">Shop total ₹{shop:,}</span> of the ₹5,000 component budget.<br>
With the unverified ₹99 order fee: <b>₹{shop+99:,}</b> (headroom ₹{5000-shop-99}).<br>
Putting the LiPo and its connector back (₹313) would make it ₹{shop+313:,}, which is over the budget. So the puck runs from USB for now. The PCB still has the LiPo connector, so adding a battery later needs no redesign.<br>
Workshop budget: about ₹{est['est_cost_rs']} of ₹2,000 (estimate). PCB fabrication: not priced.</div>
<div class="card warn"><b>Your cart.</b> I added most of the section A parts to the event shop cart before you stopped me, including the LiPo and the 2-pin JST. I never confirmed the final cart. Check it and remove the LiPo and JST if you want to stay in budget. Nothing is ordered. The rig, mechanical and hardware rows are not in the cart yet.</div>

<h2>7. Files</h2>
<ul>
<li><code>cad_rig/out/*.stl</code>: the print files; <code>cad_rig/dxf/</code>: acrylic fallbacks; <code>cad_rig/build.py</code>: edit the numbers here; <code>cad_rig/render.py</code>: makes the images</li>
<li><code>docs/BOM_FULL.csv</code>: the BOM above, spreadsheet-ready</li>
<li><code>hardware/pcb/</code> and <code>hardware/schematic/</code>: the KiCad files</li>
<li><code>images/rigv3_*.png</code>, <code>images/pcb_basic_top.png</code></li></ul>

<h2>8. What is still assumed</h2>
<ul>
<li>Bare motor size and speed (needs a measurement once the BO motor is open).</li>
<li>The workshop's print and cut prices, and whether prints of this size are accepted.</li>
<li>That the SY81103 buck module has an adjustable output (the shop pages disagree). Check for the trimpot and measure with no motor connected.</li>
<li>That GES026 can be replaced by an INA219 bought outside, and its price.</li>
<li>That shop ordering is open and outside parts are allowed. Without that, the SCT-013 clamp and INA219 are blocked.</li>
<li>Nothing has been sliced, printed, built or run. The rig exists only as geometry and renders.</li></ul>
</main></body></html>"""
open('index.html','w').write(page)
print(shop, shop+99, A,B,C,D,E)
