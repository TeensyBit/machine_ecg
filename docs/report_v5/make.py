import csv, html
rows = list(csv.DictReader(open('../BOM_MIN.csv')))
def tbl(sec):
    o = ['<table><tr>' + ''.join(f'<th>{c}</th>' for c in ('Ref','Item','Shop code','Qty','₹ each','₹ line','Mount','Use / note')) + '</tr>']
    for r in rows:
        if r['section'].startswith(sec):
            o.append('<tr>' + ''.join(f'<td>{html.escape(r[c])}</td>' for c in ('ref','item','shop_code','qty','unit_rs','line_rs','mount','use / note')) + '</tr>')
    return '\n'.join(o + ['</table>'])
tot = lambda s: sum(int(r['line_rs']) for r in rows if r['section'].startswith(s))
now = tot('2'); left = 2047
page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>machine_ecg v5: compact puck, PCB, motor rig, minimal BOM</title>
<style>
:root{{--ink:#1d2330;--mut:#5b6475;--bg:#f6f7fa;--acc:#2a5fa8;--warn:#b4531a;--ok:#2d7a46}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 -apple-system,Helvetica,Arial,sans-serif}}
main{{max-width:1000px;margin:0 auto;padding:28px 20px 80px}} h1{{font-size:30px;margin:0 0 4px}}
h2{{margin:42px 0 8px;font-size:23px;border-bottom:2px solid #dfe3ec;padding-bottom:6px}} .sub{{color:var(--mut)}}
figure{{margin:16px 0}} img{{max-width:100%;border:1px solid #dfe3ec;border-radius:8px;background:#fff}} figcaption{{color:var(--mut);font-size:14px}}
.card{{background:#fff;border:1px solid #dfe3ec;border-radius:10px;padding:14px 18px;margin:14px 0}} .warn{{border-left:5px solid var(--warn)}} .ok{{border-left:5px solid var(--ok)}}
table{{border-collapse:collapse;width:100%;font-size:14px;background:#fff;margin:10px 0}} th,td{{border:1px solid #dfe3ec;padding:5px 8px;text-align:left;vertical-align:top}} th{{background:#eef1f7}}
code{{background:#eef1f7;padding:1px 5px;border-radius:4px}} .big{{font-size:20px;font-weight:600}} .two{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
</style></head><body><main>
<h1>machine_ecg v5: a small puck, its PCB, the motor rig and the minimal BOM</h1>
<p class="sub">Team 53 · PCB Cupid Hardware Hackathon 4.0 · 16 Dec 2026</p>

<div class="card ok"><b>In one minute.</b> The product is a small clip-on puck, an "ECG for machines". It has an ESP32-S3 brain, a vibration sensor, a microphone and a temperature probe. It learns what a machine normally feels and sounds like, then flags sudden changes and slow drift. <b>No screen, no SD card, no clock chip, no buzzer, no current clamp.</b> Everything goes to your phone over Bluetooth, and one LED shows status. To demo it, a de-geared BO motor spins a rotor on a spring-mounted plate, and the puck is strapped to that plate.</div>

<h2>1. The device (the puck)</h2>
<div class="two"><figure><img src="pcb_v5_top.png" alt="PCB top"><figcaption>Top: Glyph sockets, MPU-6050 soldered underneath the Glyph, four resistors, status LED, probe pads (J4), mic pads (J9), motor-driver pads (J11).</figcaption></figure>
<figure><img src="pcb_v5_bottom.png" alt="PCB bottom"><figcaption>Bottom: routing and ground pour. Nothing is mounted on this side.</figcaption></figure></div>
<table><tr><th>What</th><th>Answer</th></tr>
<tr><td>PCB size</td><td><b>46 × 37 mm</b>, 2 layers, four M3 holes (the previous board was 94 × 64 mm, about 4× the area)</td></tr>
<tr><td>Estimated case</td><td>about 56 × 42 × 29 mm (my estimate: Glyph 51 mm long plus walls; Glyph, sockets and battery stack; not designed yet)</td></tr>
<tr><td>How it stays small</td><td>The MPU-6050 is soldered flat to the board <i>under</i> the Glyph; the four resistors sit there too. The mic is on 6 short jumpers so it can sit in the lid by a small sound hole.</td></tr>
<tr><td>Radio</td><td>The Glyph's antenna end overhangs the board edge, with a copper keep-out below it.</td></tr>
<tr><td>Power</td><td>USB-C or the 600 mAh LiPo, both on the Glyph (it has the charger). Nothing else on the PCB makes power.</td></tr></table>
<h3>Pin map (Glyph)</h3>
<table><tr><th>GPIO</th><th>Net</th><th>Goes to</th></tr>
<tr><td>IO4 / IO5</td><td>I2C SDA / SCL</td><td>MPU-6050</td></tr><tr><td>IO8</td><td>MPU_INT</td><td>MPU-6050 INT</td></tr>
<tr><td>IO15 / IO16 / IO17</td><td>I2S SCK / WS / SD</td><td>mic (J9), 100 kΩ pull-down on SD</td></tr>
<tr><td>IO18</td><td>1-Wire</td><td>DS18B20 (J4), 2.2 kΩ pull-up</td></tr>
<tr><td>IO2 / IO14</td><td>LED red / green</td><td>RGB LED, one 2.2 kΩ on the common cathode</td></tr>
<tr><td>IO9 / IO13 / IO35 / IO36</td><td>PWM / AIN1 / AIN2 / STBY</td><td>TB6612 driver (J11); STBY has a 100 kΩ pull-down</td></tr></table>
<div class="card warn"><b>PCB status: routed and checked, not yet fabricated.</b> KiCad design-rule check: 0 unconnected nets, schematic matches the board, 0 electrical errors. 26 "courtyard" warnings remain on purpose: the MPU and resistors sit inside the Glyph's footprint outline. Gerbers: <code>hardware/pcb/machine_ecg_v5_gerbers.zip</code> (9 files). I have not checked this against the board maker's rules. <b>Things to confirm before you upload:</b> (1) the Glyph has a LiPo connector of its own (this board has none); (2) the Glyph's underside is flat so the MPU fits beneath it (about 3 mm clearance by my arithmetic); (3) the GY-521 header runs along one long edge and is 17.8 mm wide, as the footprint assumes; (4) the status LED pin order (R, common, G) against the part in your hand.</div>

<h2>2. The test rig</h2>
<figure><img src="rigv3_assembly.png" alt="rig assembly"><figcaption>Rig geometry from the previous round. <b>Outdated for the new puck:</b> the plate is sized for the old 100.8 × 70.8 mm puck. The STLs will be redone later, as you said.</figcaption></figure>
<ul>
<li>A BO motor with the gearbox removed, in a two-piece clamp on a plate that floats on four springs. The puck is strapped to the same plate.</li>
<li><b>Faults you can inject:</b> remove a balance nut (imbalance), loosen the clamp (looseness), pinch the shaft with a finger or paper strip (load), and change PWM duty (a speed change, which must <i>not</i> alarm).</li>
<li><b>Fewer fasteners:</b> no brake (saves a screw, nut and spring), clamp with 2 screws, rotor with 4 nuts in opposite pairs, and screws threading straight into printed posts (no brass inserts, no OLED screws).</li></ul>
<h3>Motor power</h3>
<p><b>5 V USB charger → cut USB-A cable (red = VM, black = GND) → TB6612 → motor.</b> The driver's logic pin takes 3.3 V from J11; join grounds at the driver. 220 µF capacitor across VM–GND. Use PWM duty of 60–80 %. Never power the motor from the Glyph. Free-running current is roughly 0.1–0.15 A (typical, unmeasured); a stall is about 1 A.</p>

<h2>3. Minimal BOM</h2>
<div class="card"><span class="big">Order now: ₹{now:,}</span> · budget left after order #1: ₹{left:,} · left after this: <b>₹{left-now:,}</b> (₹{left-now-99:,} if a second ₹99 delivery fee applies).</div>
<h3>Order now</h3>{tbl('2')}
<h3>Already ordered and used</h3>{tbl('1 ')}
<h3>Ordered but not needed</h3>{tbl('1b')}
<h3>Team-owned and optional</h3>{tbl('3')}{tbl('4')}

<h2>4. Open items</h2>
<ul><li>Dropped features: no on-device screen or button (use the phone and the LED), no current channel (the clamp cannot be sourced).</li>
<li>Rig STLs still describe the old puck; the rotor, clamp and plate files need a refresh.</li>
<li>Motor size and speed are unmeasured; the USB charger and a cuttable cable are assumed to be available.</li>
<li>Whether delivery is charged again, and whether each header strip is 40 pins long.</li>
<li>Firmware has not been started; nothing has been built or powered.</li></ul>
<p>Files: <code>docs/BOM_MIN.csv</code>, <code>hardware/pcb/</code>, <code>hardware/schematic/</code>, <code>images/pcb_v5_*.png</code>.</p>
</main></body></html>"""
open('index.html','w').write(page); print(now)
