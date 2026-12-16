import csv, html, re
rows = list(csv.DictReader(open('../BOM_V4.csv')))
src = open('../report_rig_v3/index.html').read()
head = src.split('<h2>5. The PCB')[0]
head = head.replace('machine_ecg: bare BO motor rig, device mount, PCB and BOM', 'machine_ecg: rig, device mount, motor drive and BOM (v4)')
head = head.replace('the rig, the device mount, the PCB and the BOM', 'the rig, the device mount, the motor drive and the BOM (v4)')
head = head.replace('Use the buck converter\'s knob to stay low.', 'Keep the PWM duty at 60–80 % of a 5 V supply (about 3–4 V average).')
head = head.replace('Turn the buck converter knob.', 'Change the PWM duty from the Glyph (scripted, repeatable).')
head = head.replace('12 V adapter → buck converter (speed knob) → INA219 on the motor wire → bare motor. Connect the motor supply ground to the puck ground at one point only. Reverse polarity can kill the buck module.', 'see section 6 (12 V adapter → buck at 5 V → INA219 → TB6612 driver → bare motor).')
head = head.replace('The puck has four 10 mm magnets in its base. Magnets are the quickest way to fit it to a motor housing or a bearing cap. They cannot grip plastic or acrylic, so the rig uses straps.','Magnets were cut from this order to save money. For steel machines, add four 10 mm magnets (₹156) later; the rig uses straps.')
head = head.replace('four magnets cost ₹156 and only hold on steel. The rig plate is plastic, so they would do nothing, and the budget is tight.','magnets only hold on steel, the rig plate is plastic, and the budget is tight.')
def money(r): return int(r['line_rs'])
def tbl(sec):
    o = ['<table><tr>' + ''.join(f'<th>{c}</th>' for c in ('Ref','Item','Shop code','Qty','₹ each','₹ line','Mount','Role / note')) + '</tr>']
    for r in rows:
        if r['section'].startswith(sec):
            o.append('<tr>' + ''.join(f'<td>{html.escape(r[c])}</td>' for c in ('ref','item','shop_code','qty','unit_rs','line_rs','mount','role / note')) + '</tr>')
    o.append('</table>'); return '\n'.join(o)
tot = lambda s: sum(money(r) for r in rows if r['section'].startswith(s))
ordd, now = tot('1'), tot('2'); left = 5000 - ordd + 99  # budget shown 2,047 after order incl. delivery
left = 2047
tail = f"""
<h2>5. What changed in this version</h2>
<div class="card ok"><b>Removed from the puck:</b> microSD, RTC, buzzer (with its MOSFET and diode). Data is streamed over BLE; time comes from the phone at connect, or NTP over Wi-Fi. The clock is lost on power-off, which is fine for streaming.<br>
<b>Added:</b> a TB6612FNG motor driver on the rig, controlled by the Glyph; a 6-pad header J11 on the PCB; more through-hole parts.</div>
<table><tr><th>Glyph GPIO</th><th>Net</th><th>TB6612 pin</th><th>Note</th></tr>
<tr><td>IO9</td><td>MOT_PWM</td><td>PWMA</td><td>20 kHz, above the mic band</td></tr>
<tr><td>IO13</td><td>MOT_AIN1</td><td>AIN1</td><td></td></tr>
<tr><td>IO35</td><td>MOT_AIN2</td><td>AIN2</td><td></td></tr>
<tr><td>IO36</td><td>MOT_STBY</td><td>STBY</td><td>100 kΩ pull-down: driver off while the ESP32 boots</td></tr>
<tr><td>IO37</td><td>spare</td><td>-</td><td></td></tr></table>
<p>J11 carries 3V3, GND and those four signals. The driver sits on the rig, not on the puck, so the product stays clean.</p>

<h2>6. Powering the motor</h2>
<p><b>12 V adapter → buck converter set to 5.0 V → INA219 (current, I2C 0x40) → TB6612 VM → motor.</b></p>
<ul>
<li>Measure the buck output with a multimeter before connecting the driver.</li>
<li>Driver logic supply = 3.3 V from the puck (J11). Join driver, buck and puck grounds at the driver's GND pin only.</li>
<li>Never power the motor from the Glyph's 3.3 V or USB.</li>
<li>220 µF capacitor across VM–GND at the driver. A diode (spare M7) on the 12 V input protects against reversed polarity.</li>
<li>Free-running current is roughly 0.1–0.15 A (typical, unmeasured). The driver is rated 1.2 A per channel; a stall is about 1 A, so stalls only in short bursts.</li></ul>

<h2>7. The PCB</h2>
<figure><img src="pcb_basic_top.png" alt="old PCB render"><figcaption>OUTDATED layout: it still shows the SD, RTC and buzzer. It will be rebuilt.</figcaption></figure>
<div class="card warn">The board files still contain the removed parts and no J11 header. The netlist, placement and checker scripts have to be updated, then the board routed and Gerbers exported (deadline about 12:00 on 17 Dec). Not done yet.</div>

<h2>8. Bill of materials</h2>
<h3>1. Already ordered (order #1AF567D3, ₹{ordd:,} including ₹99 delivery)</h3>{tbl('1')}
<h3>2. Order now: ₹{now:,}</h3>{tbl('2')}
<h3>3 and 4. Outside parts and workshop (not paid from the component budget)</h3>{tbl('3')}{tbl('4')}
<div class="card"><span class="big">Budget left after order #1: ₹{left:,}. Order now: ₹{now:,}. Left: ₹{left-now}</span> (₹{left-now-99} if a second ₹99 delivery fee applies).<br>
Cut to fit: magnets, Anabond glue, M2 inserts, jumper wires (₹338). The puck mounts with cable ties and epoxy.<br>
Through-hole: screw terminals, JST connectors, headers, LED, button, all resistors and the bulk capacitors. Surface-mount: only four 0805 capacitors (the shop sells no through-hole at those values).<br>
Spare / not needed: BO motor wheel (₹129). The ₹199 "Current Sensor" is a placeholder: a real INA219 must be sourced outside.</div>

<h2>9. Still assumed or open</h2>
<ul>
<li>Motor size and speed are unmeasured. Open the BO motor and measure it.</li>
<li>Whether delivery is charged again on a second order.</li>
<li>Whether the Glyph has its own LiPo connector (then skip the 2-pin JST, ₹14).</li>
<li>2.2 kΩ LED resistors make the status LED dim (about 0.5 mA).</li>
<li>SY81103 adjustability, SMD capacitor ratings, JST series of the LiPo.</li>
<li>Print and cut prices, the INA219 source, and the SCT-013 clamp (₹350–450, outside).</li>
<li>Nothing has been printed, built or run. The rig exists only as geometry, and the PCB is not routed.</li></ul>
<p>Files: <code>docs/BOM_V4.csv</code>, <code>docs/MOTOR_DRIVE.md</code>, <code>cad_rig/out/*.stl</code>.</p>
</main></body></html>"""
open('index.html','w').write(head + tail)
print(ordd, now)
