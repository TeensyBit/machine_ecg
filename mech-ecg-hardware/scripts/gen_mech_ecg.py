"""Generate the mech-ecg-hardware KiCad project in place from the parts in order #1AF567D3 (docs/BOM_ORDER1.csv).

Run with KiCad's bundled python (it needs pcbnew):
    "<KiCad>/bin/python.exe" mech-ecg-hardware/scripts/gen_mech_ecg.py

Steps: schematic (.kicad_sch)  ->  kicad-cli netlist  ->  board (.kicad_pcb, placed)  ->  [--route: Specctra DSN ->
FreeRouting -> SES re-import -> zone fill]  ->  ERC + DRC reports.
The project file (.kicad_pro) is left alone; KiCad fills in its own defaults.
--route needs the FreeRouting CLI: set FREEROUTING to freerouting-cli.exe (github.com/freerouting/freerouting, v2.6.0).
"""
import os, sys, uuid, math, json, subprocess

PRJ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))          # mech-ecg-hardware/
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, dump, Str, find, find1  # noqa: E402

NAME = 'mech-ecg-hardware'
SCH = os.path.join(PRJ, NAME + '.kicad_sch')
PCB = os.path.join(PRJ, NAME + '.kicad_pcb')
NET = os.path.join(PRJ, 'out', NAME + '.net')
KICAD = os.environ.get('KICAD_DIR', r'D:\Users\dgcop\AppData\Local\Programs\KiCad\10.0')
CLI = os.path.join(KICAD, 'bin', 'kicad-cli.exe')
KFP = os.path.join(KICAD, 'share', 'kicad', 'footprints')
LIBS = {'machine_ecg': os.path.join(PRJ, 'lib', 'machine_ecg.kicad_sym'),
        'pcbcupid': os.path.join(PRJ, 'lib', 'pcbcupid', 'Gsense-1ch-mic.kicad_sym')}
FPLIB = {'machine_ecg': os.path.join(PRJ, 'lib', 'machine_ecg.pretty')}

# keep the root uuid of the sheet KiCad created, so the project's sheet path stays the same
ROOT = str(find1(parse(open(SCH).read()), 'uuid')[1]) if os.path.exists(SCH) else str(uuid.uuid4())
_n = [0]


def U():
    _n[0] += 1
    return str(uuid.uuid5(uuid.UUID(ROOT), 'mech-ecg-%d' % _n[0]))


# ============================ DESIGN (single source of truth) ============================
RT = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical'
C = {}


def add(ref, sym, val, fp, x, y, rot, pins, mpn='', note='', bom=True, exact=False):
    if not exact:                      # exact=True keeps a position the user placed by hand (e.g. on the 1.27 mm grid)
        x, y = round(x / 2.54) * 2.54, round(y / 2.54) * 2.54
    C[ref] = dict(ref=ref, sym=sym, val=val, fp=fp, x=x, y=y,
                  rot=rot, pins=pins, mpn=mpn, note=note, bom=bom)


# Glyph pad -> net (v5 map: IO4 SDA, IO5 SCL, IO8 INT, IO15/16/17 I2S, IO18 1-Wire; rev7 added IO2 = A2 (ADC1_CH1) ISENSE)
add('U1', 'machine_ecg:GD004-Glyph-S3', 'Glyph ESP32-S3 (HH4-GD004)', 'machine_ecg:GD004-Glyph-S3_M2', 110, 130, 0, {
    '1': 'NC', '2': '+3V3', '3': '+3V3', '4': 'GND', '16': 'GND',
    '5': 'NC', '6': 'NC', '7': 'I2S_SCK', '8': 'I2S_WS', '9': 'I2S_SD', '10': 'OW_DQ',
    '11': 'NC', '12': 'NC', '13': 'NC', '14': 'NC', '15': 'NC',
    '17': 'NC', '18': 'NC', '19': 'NC', '20': 'NC', '21': 'NC', '22': 'MPU_INT',
    '23': 'NC', '24': 'NC', '25': 'ISENSE', '26': 'NC', '27': 'I2C_SDA', '28': 'I2C_SCL'},
    mpn='PCB Cupid HH4-GD004', note='soldered on 2.54 mm male pins cut from the 2x40 header')
add('U2', 'machine_ecg:GY-521_MPU6050', 'GY-521 MPU-6050', 'machine_ecg:GY521_1x08_M2', 215, 45, 0, {
    '1': '+3V3', '2': 'GND', '3': 'I2C_SCL', '4': 'I2C_SDA', '5': 'NC', '6': 'NC', '7': 'GND', '8': 'MPU_INT'},
    mpn='InvenSense MPU-6050 on GY-521', note='top side, clear of the Glyph; 8 pins + 2 M2 screws through its corner holes (rigid). AD0 tied low -> I2C 0x68; board has its own 4.7k I2C pull-ups')
add('J1', 'pcbcupid:Gsense-1CH-MIC', 'MIC (ICS-43434 G-SENSE)', 'Connector_PinSocket_2.54mm:PinSocket_1x06_P2.54mm_Vertical', 300, 100, 0, {
    '1': '+3V3', '2': 'I2S_SCK', '3': 'I2S_SD', '4': 'I2S_WS', '5': 'GND', '6': 'GND'},
    mpn='TDK ICS-43434 on G-SENSE 1ch (HH4-GS001)', note='off-board mic breakout: 6 plated 2.54 mm pads - solder a 6-wire lead to the motor (or a straight socket/header); LR=GND -> left channel')
add('J2', 'machine_ecg:Conn_01x03', 'TEMP DS18B20 (VDD, DQ, GND)', 'Connector_Wire:SolderWire-0.25sqmm_1x03_P4.2mm_D0.65mm_OD1.7mm', 300, 45, 0, {
    '1': '+3V3', '2': 'OW_DQ', '3': 'GND'}, mpn='solder pads (no connector)', bom=False, note='off-board waterproof probe wires soldered straight in (tape/clamp the probe to the motor): red=VDD, yellow=DQ, black=GND')
add('R1', 'machine_ecg:R', '4.7k', RT, 340, 45, 90, {'1': '+3V3', '2': 'OW_DQ'},
    mpn='4.7 kOhm 1/4 W axial', note='NOT IN ORDER #1AF567D3 - source locally (1-Wire pull-up)')
add('J3', 'machine_ecg:Conn_01x02', 'RIG 5V IN', 'Connector_Wire:SolderWire-0.5sqmm_1x02_P4.6mm_D0.9mm_OD2.1mm', 300, 160, 0, {
    '1': 'VM_IN', '2': 'GND'}, mpn='solder pads (no connector)', bom=False, note='from the team 5 V USB charger (cut USB-A cable), wires soldered in from the bottom: red=pin 1, black=pin 2')
add('D1', 'machine_ecg:D', 'M7 (1N4007 SMA)', 'Diode_SMD:D_SMA_Handsoldering', 335, 160, 0, {'1': 'MOT_D', '2': 'VM_IN'},
    mpn='M7 / 1N4007 SMA', note='reverse-polarity guard: motor always spins the same way')
add('J4', 'machine_ecg:Conn_01x02', 'MOTOR (via ACS712)', 'Connector_Wire:SolderWire-0.5sqmm_1x02_P4.6mm_D0.9mm_OD2.1mm', 370, 160, 180, {
    '1': 'MOT_D', '2': 'GND'}, mpn='solder pads (no connector)', bom=False,
    note='pin 1 -> off-board ACS712 IP- (its IP+ -> motor +); pin 2 <- motor -. Wires soldered in from the bottom (fixed speed, no driver ordered)')
add('J5', 'machine_ecg:Conn_01x03', 'ACS712 LEAD (VCC, OUT, GND)', 'Connector_Wire:SolderWire-0.25sqmm_1x03_P4.2mm_D0.65mm_OD1.7mm', 330, 205, 0, {
    '1': 'VM_IN', '2': 'ISENSE', '3': 'GND'}, mpn='solder pads (no connector)', bom=False,
    note='off-board ACS712T module (GES026) on a soldered 3-wire lead, taped to the motor body (it has no mounting holes). Current enters IP-, so OUT falls below VCC/2 (<=2.6 V, ADC safe)')
# mounting holes (no BOM). H2/H3 were placed by hand on the 1.27 mm grid: keep them (exact=True) and continue the row.
add('H1', 'machine_ecg:MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', 30.48, 274.32, 0, {}, bom=False, exact=True)
for i, (val, fp) in enumerate([('M2', 'MountingHole:MountingHole_2.2mm_M2')] * 4 + [('M3', 'MountingHole:MountingHole_3.2mm_M3')] * 2):
    add('H%d' % (i + 2), 'machine_ecg:MountingHole', val, fp, 30.48 + 11.43 * (i + 1), 274.32, 0, {}, bom=False, exact=True)

# board placement: ref -> (x, y, rot[, 'B']) in KiCad board mm; 'B' = bottom side. Board ~40.5 x 62.5 mm (rev 9).
# Left column: Glyph (antenna up, USB-C down) held by 4 x M2 at its own corner holes (H2-H5). Antenna end sits over a
# notch in the outline between the two top hole ears. Right column, top to bottom: TEMP pads + R1 (low, next to the
# antenna end), MIC pads, MPU (GY-521, 2 x M2 + 8 pins, mid-board, away from the motor wiring), ACS712 lead pads.
# Bottom strip (USB end): D1 + 5V IN / MOTOR pads, the only motor-current copper, as far from the MPU as possible.
# Main board mounting: 3 x M3 (H1 top right, H6 bottom right, H7 bottom left).
BX0, BY0, BX1, BY1 = 100.0, 97.5, 140.5, 160.0
# outline polygon (clockwise) with fillet radius per vertex; the notch frees the board from under the antenna
OUTLINE = [((100.0, 97.5), 3.0), ((106.0, 97.5), 0.0), ((106.0, 102.8), 0.0), ((118.0, 102.8), 0.0), ((118.0, 97.5), 0.0),
           ((140.5, 97.5), 3.0), ((140.5, 160.0), 3.0), ((100.0, 160.0), 3.0)]
P = {
    'U1': (112.0, 123.0, 90),        # Glyph: pads 1-16 on the right (x 122.2), 17-28 on the left (x 101.8); antenna up
    'H2': (103.0, 100.12, 0),        # Glyph antenna-end corner holes (placed by hand in rev 8m, kept)
    'H3': (120.91, 100.15, 0),
    'H4': (103.13, 145.86, 0),       # Glyph USB-end corner holes
    'H5': (120.92, 145.80, 0),
    'J2': (125.6, 100.5, 270),       # TEMP probe pads (VDD, DQ, GND), top to bottom
    'R1': (129.8, 100.5, 270),       # DS18B20 pull-up (NOT in the order), standing
    'H1': (136.5, 101.5, 0),         # M3 main
    'J1': (125.8, 113.2, 90),        # MIC: 6 pads in a row, pin 1 left
    'U2': (132.1, 127.2, 90),        # GY-521: pins on the left (x 125.8), its 2 M2 holes on the right (x 137.6)
    'J5': (125.9, 141.3, 0),         # ACS712 lead: VCC, OUT, GND left to right
    'D1': (113.0, 151.5, 180),       # M7: anode (VM_IN) left toward J3, cathode right toward J4
    'J3': (109.0, 157.6, 0),         # 5V IN pads: pin 1 (+) left
    'J4': (124.4, 157.6, 180),       # MOTOR pads: pin 1 (to ACS IP-) right, pin 2 (motor -) left
    'H6': (136.5, 156.5, 0),         # M3 main
    'H7': (103.5, 156.5, 0),         # M3 main
}
ANTENNA = (100.0, 97.0, 124.0, 102.8)    # no copper/pour under the Glyph antenna end (ends just before pads 16/28)
# net classes (mm): track width, clearance. Motor current (<~1 A) runs on Power; GND is the pour on both layers.
NETCLASSES = {'Power': (0.8, 0.25, ['/VM_IN', '/MOT_D', 'GND']), 'Supply': (0.4, 0.2, ['+3V3'])}
# (text, x, y, size[, side, angle])  side 'B' = bottom silk (mirrored); the wire pads are soldered from the bottom
LABELS = [('TEMP', 127.9, 106.6, 0.8, 'F', 90), ('MIC', 132.6, 110.9, 0.8), ('ACS712', 130.1, 144.0, 0.8),
          ('+5V  -', 111.3, 154.9, 0.8), ('-  MOT  +', 122.1, 154.9, 0.8),
          ('+5V  -', 111.3, 154.9, 0.8, 'B'), ('-  MOT  +', 122.1, 154.9, 0.8, 'B'),
          ('V', 127.5, 100.5, 0.8, 'B'), ('D', 127.5, 104.7, 0.8, 'B'), ('G', 127.5, 108.9, 0.8, 'B'),
          ('V', 125.8, 111.0, 0.8, 'B'), ('C', 128.34, 111.0, 0.8, 'B'), ('D', 130.88, 111.0, 0.8, 'B'),
          ('W', 133.42, 111.0, 0.8, 'B'), ('G', 135.96, 111.0, 0.8, 'B'), ('G', 138.5, 111.0, 0.8, 'B'),
          ('V', 125.9, 143.6, 0.8, 'B'), ('O', 130.1, 143.6, 0.8, 'B'), ('G', 134.3, 143.6, 0.8, 'B'),
          ('ACS712', 130.1, 145.3, 0.8, 'B'), ('MIC', 132.6, 109.4, 0.8, 'B'),
          ('machine_ecg T53 rev9', 112.0, 123.0, 0.9, 'B', 90)]
REFPOS = {'J3': (106.0, 151.5), 'J4': (128.6, 157.6), 'U2': (134.6, 127.2), 'D1': (120.0, 151.5), 'J5': (138.2, 141.3),
          'J1': (138.4, 109.6), 'J2': (131.6, 107.6), 'R1': (131.6, 105.0)}


# ============================ SCHEMATIC ============================
SYMLIB = {}
for nick, path in LIBS.items():
    for s in parse(open(path).read()):
        if isinstance(s, list) and s and s[0] == 'symbol':
            SYMLIB['%s:%s' % (nick, s[1])] = s

body, lib_syms, used = [], [], set()


def need(lid):
    if lid not in used:
        used.add(lid)
        s = parse(dump(SYMLIB[lid]))
        s[1] = Str(lid)
        lib_syms.append(s)


def pins_of(lid):
    out = {}

    def walk(n):
        for c in n:
            if isinstance(c, list) and c:
                if c[0] == 'pin' and find1(c, 'number'):
                    at = find1(c, 'at')
                    out[str(find1(c, 'number')[1])] = (float(at[1]), float(at[2]), float(at[3]), str(find1(c, 'name')[1]))
                elif c[0] == 'symbol':
                    walk(c)
    walk(SYMLIB[lid])
    return out


def rot(px, py, a):
    return {0: (px, py), 90: (-py, px), 180: (-px, -py), 270: (py, -px)}[a % 360]


def fmt(v):
    return ('%.3f' % v).rstrip('0').rstrip('.')


def prop(name, val, x, y, hide=False, size=1.27):
    h = ' (hide yes)' if hide else ''
    return '(property "%s" "%s" (at %s %s 0) (effects (font (size %s %s))%s))' % (name, val, fmt(x), fmt(y), size, size, h)


def inst(ref):
    return '(instances (project "%s" (path "/%s" (reference "%s") (unit 1))))' % (NAME, ROOT, ref)


pwr = [0]


def power_sym(net, x, y):
    lid = 'machine_ecg:' + net
    need(lid)
    pwr[0] += 1
    ref = '#PWR%02d' % pwr[0]
    body.append('(symbol (lib_id "%s") (at %s %s 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "%s") %s %s %s %s (pin "1" (uuid "%s")) %s)' % (
        lid, fmt(x), fmt(y), U(), prop('Reference', ref, x, y + 2, True), prop('Value', net, x + 2, y + (-3 if net == '+3V3' else 3.5)),
        prop('Footprint', '', x, y, True), prop('Datasheet', '', x, y, True), U(), inst(ref)))


def wire(x1, y1, x2, y2):
    body.append('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))' % (fmt(x1), fmt(y1), fmt(x2), fmt(y2), U()))


def label(net, x, y, ang):
    body.append('(label "%s" (at %s %s %d) (effects (font (size 1.27 1.27)) (justify %s bottom)) (uuid "%s"))' % (
        net, fmt(x), fmt(y), ang, 'right' if ang == 180 else 'left', U()))


def connect(px, py, dx, dy, net):
    if net == 'NC':
        body.append('(no_connect (at %s %s) (uuid "%s"))' % (fmt(px), fmt(py), U()))
        return
    ex, ey = px + dx * 2.54, py + dy * 2.54
    wire(px, py, ex, ey)
    if net in ('+3V3', 'GND'):
        power_sym(net, ex, ey)
    else:
        label(net, ex, ey, {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(round(dx), round(dy))])


def place(c):
    lid = c['sym']
    need(lid)
    pins = pins_of(lid)
    x, y, a = c['x'], c['y'], c['rot']
    xs = [rot(p[0], p[1], a)[0] for p in pins.values()] or [0]
    ys = [-rot(p[0], p[1], a)[1] for p in pins.values()] or [0]
    cx = (min(xs) + max(xs)) / 2
    if lid.endswith('MountingHole'):
        refp, valp = prop('Reference', c['ref'], x + 4, y - 1), prop('Value', c['val'], x + 4, y + 1)
    elif len(pins) <= 2 and a in (90, 270):
        refp, valp = prop('Reference', c['ref'], x + 2.5, y - 0.7), prop('Value', c['val'], x + 2.5, y + 1.0)
    else:
        refp, valp = prop('Reference', c['ref'], x + cx, y + min(ys) - 3), prop('Value', c['val'], x + cx, y + max(ys) + 3)
    extra = ' '.join([prop('Footprint', c['fp'], x, y, True), prop('Datasheet', '', x, y, True),
                      prop('MPN', c['mpn'], x, y, True), prop('Note', c['note'], x, y, True)])
    pinuuids = ' '.join('(pin "%s" (uuid "%s"))' % (n, U()) for n in pins)
    body.append('(symbol (lib_id "%s") (at %s %s %d) (unit 1) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp no) (uuid "%s") %s %s %s %s %s)' % (
        lid, fmt(x), fmt(y), a, 'yes' if c['bom'] else 'no', U(), refp, valp, extra, pinuuids, inst(c['ref'])))
    for n, (px, py, pa, nm) in pins.items():
        net = c['pins'].get(n)
        if net is None:
            raise SystemExit('%s pin %s (%s) has no net' % (c['ref'], n, nm))
        rx, ry = rot(px, py, a)
        vx, vy = rot(math.cos(math.radians(pa + 180)), math.sin(math.radians(pa + 180)), a)
        connect(round(x + rx, 3), round(y - ry, 3), round(vx), -round(vy), net)
    if set(c['pins']) - set(pins):
        raise SystemExit('%s: unknown pins %s' % (c['ref'], set(c['pins']) - set(pins)))


def flag(net, x, y):
    need('machine_ecg:PWR_FLAG')
    power_sym(net, x, y)
    dy = 5.08 if net == '+3V3' else -5.08
    wire(x, y, x, y + dy)
    pwr[0] += 1
    ref = '#FLG%02d' % pwr[0]
    body.append('(symbol (lib_id "machine_ecg:PWR_FLAG") (at %s %s %d) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "%s") %s %s %s %s (pin "1" (uuid "%s")) %s)' % (
        fmt(x), fmt(y + dy), 180 if dy > 0 else 0, U(), prop('Reference', ref, x, y + dy, True), prop('Value', 'PWR_FLAG', x + 2, y + dy),
        prop('Footprint', '', x, y, True), prop('Datasheet', '', x, y, True), U(), inst(ref)))


def net_flag(net, x, y):
    """PWR_FLAG on a labelled net (rig supply)."""
    need('machine_ecg:PWR_FLAG')
    pwr[0] += 1
    ref = '#FLG%02d' % pwr[0]
    wire(x, y, x, y + 5.08)
    label(net, x, y + 5.08, 0)
    body.append('(symbol (lib_id "machine_ecg:PWR_FLAG") (at %s %s 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "%s") %s %s %s %s (pin "1" (uuid "%s")) %s)' % (
        fmt(x), fmt(y), U(), prop('Reference', ref, x, y, True), prop('Value', 'PWR_FLAG', x + 2, y - 3),
        prop('Footprint', '', x, y, True), prop('Datasheet', '', x, y, True), U(), inst(ref)))


def box(x1, y1, x2, y2, title):
    body.append('(rectangle (start %s %s) (end %s %s) (stroke (width 0.254) (type dash)) (fill (type none)) (uuid "%s"))' % (fmt(x1), fmt(y1), fmt(x2), fmt(y2), U()))
    body.append('(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size 2.54 2.54) bold) (justify left bottom)) (uuid "%s"))' % (title, fmt(x1 + 1.5), fmt(y1 + 5), U()))


def note(txt, x, y, size=1.6):
    body.append('(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size %s %s)) (justify left top)) (uuid "%s"))' % (txt, fmt(x), fmt(y), size, size, U()))


def build_sch():
    for c in C.values():
        place(c)
    flag('+3V3', 129.54, 274.32)
    flag('GND', 152.4, 279.4)
    net_flag('VM_IN', 287.02, 180.34)
    box(8, 8, 165, 200, 'MCU - Glyph ESP32-S3 (HH4-GD004)')
    box(190, 8, 412, 130, 'Sensors - vibration (on board), sound + temperature (off-board, wires soldered to pads J1, J2)')
    box(190, 140, 412, 235, 'Rig motor supply + current sense (ACS712T)')
    note('Order #1AF567D3 only. R1 is NOT in the order (source a 4.7k). LiPo 600 mAh plugs into the Glyph battery connector (not on this board).', 14, 205)
    note('Not used from the order: BO wheel, 9 spare M7 diodes. No motor driver ordered: motor runs at fixed speed.', 14, 212)
    note('Rig GND is joined to puck GND (needed for the ACS712 output). J3 polarity matters: pin 1 = +5 V (red). J1-J4 are plain solder pads (no terminals).', 195, 222)
    note('Motor current: J3 -> D1 -> J4.1 -> off-board ACS712 IP- -> IP+ -> motor + ; motor - -> J4.2. ACS712 VCC/OUT/GND on J5. Reversed through the sensor on purpose: OUT = VCC/2 - 0.185 V/A (5 A part), so ISENSE never exceeds ~2.6 V.', 195, 228)
    sch = '''(kicad_sch
\t(version 20260101)
\t(generator "eeschema")
\t(generator_version "10.0")
\t(uuid "%s")
\t(paper "A3")
\t(title_block
\t\t(title "machine_ecg - mech-ecg-hardware (order #1AF567D3 parts, off-board ACS712T current sense)")
\t\t(date "2026-12-16")
\t\t(rev "9")
\t\t(company "PCB Cupid Hardware Hackathon 4.0 - Team 53")
\t)
\t(lib_symbols
%s
\t)
%s
\t(sheet_instances (path "/" (page "1")))
\t(embedded_fonts no)
)
''' % (ROOT, '\n'.join(dump(s, 2) for s in lib_syms), '\n'.join('\t' + b for b in body))
    open(SCH, 'w', newline='\n').write(sch)
    print('schematic:', SCH)


# ============================ BOARD ============================
def build_pcb():
    import pcbnew
    from pcbnew import FromMM, VECTOR2I
    net = parse(open(NET).read())
    comps = {}
    for c in find(find1(net, 'components'), 'comp'):
        fl = {str(find1(f, 'name')[1]): str(f[2]) if len(f) > 2 else '' for f in find(find1(c, 'fields') or [], 'field')}
        comps[str(find1(c, 'ref')[1])] = dict(fp=str(find1(c, 'footprint')[1]), uuid=str(find1(c, 'tstamps')[1]), val=str(find1(c, 'value')[1]),
                                              mpn=fl.get('MPN', ''), note=fl.get('Note', ''))
    nets = {str(find1(n, 'name')[1]): [(str(find1(x, 'ref')[1]), str(find1(x, 'pin')[1])) for x in find(n, 'node')]
            for n in find(find1(net, 'nets'), 'net')}

    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    r = 3.0

    def shape(kind, pts):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(kind); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
        v = [VECTOR2I(FromMM(a), FromMM(b)) for a, b in pts]
        if kind == pcbnew.SHAPE_T_SEGMENT:
            s.SetStart(v[0]); s.SetEnd(v[1])
        else:
            s.SetArcGeometry(*v)
        board.Add(s)

    x0, y0, x1, y1 = BX0, BY0, BX1, BY1
    # outline: polygon with filleted vertices (90-degree corners only)
    n = len(OUTLINE)
    ends = []
    for i, ((vx, vy), rad) in enumerate(OUTLINE):
        (px, py), (nx_, ny_) = OUTLINE[i - 1][0], OUTLINE[(i + 1) % n][0]
        u1 = ((px - vx) / math.hypot(px - vx, py - vy), (py - vy) / math.hypot(px - vx, py - vy))
        u2 = ((nx_ - vx) / math.hypot(nx_ - vx, ny_ - vy), (ny_ - vy) / math.hypot(nx_ - vx, ny_ - vy))
        t1, t2 = (vx + u1[0] * rad, vy + u1[1] * rad), (vx + u2[0] * rad, vy + u2[1] * rad)
        if rad:
            cx_, cy_ = vx + (u1[0] + u2[0]) * rad, vy + (u1[1] + u2[1]) * rad
            k = math.hypot(u1[0] + u2[0], u1[1] + u2[1])
            mid = (cx_ - (u1[0] + u2[0]) / k * rad, cy_ - (u1[1] + u2[1]) / k * rad)
            shape(pcbnew.SHAPE_T_ARC, [t1, mid, t2])
        ends.append((t1, t2))
    for i in range(n):
        shape(pcbnew.SHAPE_T_SEGMENT, [ends[i][1], ends[(i + 1) % n][0]])

    netobj = {}
    for name in nets:
        netobj[name] = pcbnew.NETINFO_ITEM(board, name)
        board.Add(netobj[name])
    pin2net = {(ref, pin): name for name, nodes in nets.items() for ref, pin in nodes}

    for ref, c in sorted(comps.items()):
        nick, fname = c['fp'].split(':')
        lib = FPLIB.get(nick, os.path.join(KFP, nick + '.pretty'))
        fp = pcbnew.FootprintLoad(lib, fname)
        if fp is None:
            raise SystemExit('cannot load footprint ' + c['fp'])
        fp.SetFPID(pcbnew.LIB_ID(nick, fname))
        fp.SetReference(ref); fp.SetValue(c['val'])
        x, y, a = P[ref][:3]
        fp.SetPosition(VECTOR2I(FromMM(x), FromMM(y)))
        fp.SetOrientationDegrees(a)
        fp.SetPath(pcbnew.KIID_PATH('/' + c['uuid']))
        board.Add(fp)
        if len(P[ref]) > 3 and P[ref][3] == 'B':   # bottom-side part (flip once it belongs to the board)
            fp.SetLayerAndFlip(pcbnew.B_Cu)
        for pad in fp.Pads():
            k = (ref, pad.GetNumber())
            if k in pin2net:
                pad.SetNet(netobj[pin2net[k]])
                if ref in ('U1', 'U2') and pin2net[k] == 'GND':   # header GND pins: solid to the pour (thermal spokes get
                    pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)  # starved by the tracks between 2.54 mm pins)
        if ref.startswith('H'):
            fp.Reference().SetVisible(False)
        if ref == 'U1':            # Glyph on male headers: its 4 corner holes are separate M2 footprints (H2-H5), so drop its NPTH
            for pad in list(fp.Pads()):
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                    fp.Remove(pad)
        if ref in REFPOS:
            fp.Reference().SetPosition(VECTOR2I(FromMM(REFPOS[ref][0]), FromMM(REFPOS[ref][1])))
            fp.Reference().SetTextAngleDegrees(0)
        for fname_, fval in (('MPN', c['mpn']), ('Note', c['note'])):
            fp.SetField(fname_, fval)
            f = fp.GetField(fname_)
            f.SetVisible(False); f.SetLayer(pcbnew.F_Fab); f.SetPosition(fp.GetPosition())

    # silkscreen labels
    def silk(txt, x, y, size=1.0, side='F', angle=0):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(txt); t.SetLayer(pcbnew.B_SilkS if side == 'B' else pcbnew.F_SilkS)
        t.SetMirrored(side == 'B'); t.SetTextAngleDegrees(angle)
        t.SetPosition(VECTOR2I(FromMM(x), FromMM(y)))
        t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); t.SetTextThickness(FromMM(0.15))
        board.Add(t)
    for lab in LABELS:
        silk(*lab)

    # ground zone (both layers)
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer); z.SetNet(netobj['GND']); z.SetLocalClearance(FromMM(0.4))
        z.SetMinThickness(FromMM(0.25)); z.SetIsFilled(False)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        o = z.Outline(); o.NewOutline()
        for px, py in [(x0 + 0.5, y0 + 0.5), (x1 - 0.5, y0 + 0.5), (x1 - 0.5, y1 - 0.5), (x0 + 0.5, y1 - 0.5)]:
            o.Append(FromMM(px), FromMM(py))
        board.Add(z)

    ka = pcbnew.ZONE(board)
    ka.SetIsRuleArea(True); ka.SetLayerSet(pcbnew.LSET.AllCuMask())
    ka.SetDoNotAllowTracks(True); ka.SetDoNotAllowVias(True); ka.SetDoNotAllowZoneFills(True)
    ka.SetDoNotAllowPads(False); ka.SetDoNotAllowFootprints(False); ka.SetZoneName('ANTENNA_KEEPOUT')
    o = ka.Outline(); o.NewOutline()
    ax0, ay0, ax1, ay1 = ANTENNA
    for px, py in [(ax0, ay0), (ax1, ay0), (ax1, ay1), (ax0, ay1)]:
        o.Append(FromMM(px), FromMM(py))
    board.Add(ka)

    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    ns = ds.m_NetSettings
    for cname, (w, clr, members) in NETCLASSES.items():
        nc = pcbnew.NETCLASS(cname)
        nc.SetTrackWidth(FromMM(w)); nc.SetClearance(FromMM(clr))
        nc.SetViaDiameter(FromMM(0.8)); nc.SetViaDrill(FromMM(0.4))
        ns.SetNetclass(cname, nc)
        for m in members:
            ns.SetNetclassPatternAssignment(m, cname)
    ns.RecomputeEffectiveNetclasses()
    pcbnew.SaveBoard(PCB, board)
    print('board:', PCB)


def sync_netclasses():
    """Write NETCLASSES into the .kicad_pro (KiCad keeps net classes in the project file, not the board)."""
    pro = os.path.join(PRJ, NAME + '.kicad_pro')
    j = json.load(open(pro))
    nset = j.setdefault('net_settings', {})
    classes = [c for c in nset.get('classes', []) if c.get('name') == 'Default']
    base = classes[0] if classes else {'name': 'Default', 'track_width': 0.2, 'clearance': 0.2, 'via_diameter': 0.6, 'via_drill': 0.3}
    for i, (cname, (w, clr, members)) in enumerate(NETCLASSES.items()):
        c = dict(base, name=cname, track_width=w, clearance=clr, via_diameter=0.8, via_drill=0.4, priority=i)
        classes.append(c)
    nset['classes'] = classes
    nset['netclass_patterns'] = [{'netclass': cname, 'pattern': m} for cname, (_, _, ms) in NETCLASSES.items() for m in ms]
    # rev 9: nothing sits under the Glyph any more -> a PTH inside another part's courtyard is an error again
    sev = j.setdefault('board', {}).setdefault('design_settings', {}).setdefault('rule_severities', {})
    sev['pth_inside_courtyard'] = 'error'
    json.dump(j, open(pro, 'w'), indent=2)


def route():
    """Specctra DSN -> FreeRouting -> SES -> back into the board, then fill zones."""
    import pcbnew
    fr = os.environ.get('FREEROUTING')
    if not fr or not os.path.exists(fr):
        raise SystemExit('set FREEROUTING to freerouting-cli.exe to use --route')
    dsn, ses = os.path.join(PRJ, 'out', NAME + '.dsn'), os.path.join(PRJ, 'out', NAME + '.ses')
    board = pcbnew.LoadBoard(PCB)
    if not pcbnew.ExportSpecctraDSN(board, dsn):
        raise SystemExit('DSN export failed')
    if os.path.exists(ses):
        os.remove(ses)
    p = subprocess.run([fr, '-de', dsn, '-do', ses, '-mp', '40'], capture_output=True, text=True)
    open(os.path.join(PRJ, 'out', 'freerouting.log'), 'w').write(p.stdout + p.stderr)
    if not os.path.exists(ses):
        raise SystemExit('FreeRouting produced no SES (see out/freerouting.log)')
    board = pcbnew.LoadBoard(PCB)
    if not pcbnew.ImportSpecctraSES(board, ses):
        raise SystemExit('SES import failed')
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print('routed:', len(board.GetTracks()), 'track/via items')


def run(args):
    print('>', ' '.join(args[1:3]))
    p = subprocess.run(args, capture_output=True, text=True)
    print((p.stdout + p.stderr).strip()[-1500:])
    return p.returncode


if __name__ == '__main__':
    os.makedirs(os.path.join(PRJ, 'out'), exist_ok=True)
    build_sch()
    run([CLI, 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', NET, SCH])
    run([CLI, 'sch', 'erc', '--format', 'json', '--severity-all', '-o', os.path.join(PRJ, 'out', 'erc.json'), SCH])
    if '--sch-only' not in sys.argv:
        build_pcb()
        sync_netclasses()
        if '--route' in sys.argv:
            route()
        run([CLI, 'pcb', 'drc', '--format', 'json', '--severity-all', '--schematic-parity', '-o', os.path.join(PRJ, 'out', 'drc.json'), PCB])
