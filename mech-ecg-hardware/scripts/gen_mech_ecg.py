"""Generate the mech-ecg-hardware KiCad project in place from the parts in order #1AF567D3 (docs/BOM_ORDER1.csv).

Run with KiCad's bundled python (it needs pcbnew):
    "<KiCad>/bin/python.exe" mech-ecg-hardware/scripts/gen_mech_ecg.py

Steps: schematic check  ->  kicad-cli netlist  ->  board (.kicad_pcb: placed AND routed from ROUTES/VIAS below, zones
filled)  ->  net classes into .kicad_pro  ->  ERC + DRC reports.
Since rev 10 the schematic layout is the user's (hand-arranged): the generator does NOT rewrite it. It exports the
netlist and checks every pin against C below (the electrical spec) and stops on any difference. Change nets in the
schematic and in C together. --rebuild-sch regenerates the schematic from C (this DISCARDS the hand layout).
--route additionally runs FreeRouting (FREEROUTING = freerouting-cli.exe v2.6.0) for anything ROUTES leaves open.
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


# Glyph pad -> net. Pad label Dn = GPIOn. Rev 11 pin map (any GPIO works for I2C/I2S/1-Wire on the S3 GPIO matrix),
# chosen so that no track has to pass between two header pins:
#  right row: the GY-521 header lines up with Glyph pads 3-10 at the same 2.54 mm pitch: 3V3, GND, SCL (D13), SDA (D14)
#  are straight 7.6 mm tracks; INT (D15, pad 7) jogs up inside the channel to MPU pin 8; I2S on the pads above it
#  (SCK D16, SD D17, WS D18) fans out over the MPU's top end to the mic pads.
#  left row: the two lowest GPIOs, ISENSE on D10 (GPIO10 = ADC1_CH9; ADC2 is unusable with the radio on) and 1-Wire on
#  D9, leave inward under the Glyph and exit past the end of the left row (no pins in the way).
add('U1', 'machine_ecg:GD004-Glyph-S3', 'Glyph ESP32-S3 (HH4-GD004)', 'machine_ecg:GD004-Glyph-S3_M2', 110, 130, 0, {
    '1': 'NC', '2': '+3V3', '3': '+3V3', '4': 'GND', '16': 'GND',
    '5': 'I2C_SCL', '6': 'I2C_SDA', '7': 'MPU_INT', '8': 'I2S_SCK', '9': 'I2S_SD', '10': 'I2S_WS',
    '11': 'NC', '12': 'NC', '13': 'NC', '14': 'NC', '15': 'NC',
    '17': 'NC', '18': 'NC', '19': 'NC', '20': 'ISENSE', '21': 'OW_DQ', '22': 'NC',
    '23': 'NC', '24': 'NC', '25': 'NC', '26': 'NC', '27': 'NC', '28': 'NC'},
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

# board placement: ref -> (x, y, rot[, 'B']) in KiCad board mm; 'B' = bottom side.
# Rev 11: board 45.5 x 62.5 mm (rev 10 outline). Rule (user, rev 11): no track ever passes between two pins of a
# header/pad row (etching defects -> shorts), and every track takes the shortest path its pads allow.
#  Left: Glyph (antenna up over the notch, USB-C down), 4 x M2 at its corner holes (H2-H5).
#  Right channel: GY-521 pins 8..1 face Glyph pads 10..3 (straight I2C/3V3/GND, INT jogs up inside the channel);
#  I2S fans up over the MPU's top end to the MIC pads (J1) right above it; 3V3 to J1 runs under the GY-521 body.
#  Under the Glyph's USB end, row A: ACS712 lead (J5) and TEMP probe (J2 + R1), fed by ISENSE / 1-Wire that leave the
#  left pad row inward and exit below its last pin between the M2 holes H4/H5.
#  Bottom edge, row B: the motor loop in one straight line, 5V IN (J3) -> D1 -> MOTOR (J4); its return current runs in
#  the B.Cu plane right under it. Main mounting: 3 x M3 (H1, H6, H7).
BX0, BY0, BX1, BY1 = 100.0, 97.5, 145.5, 160.0
# outline polygon (clockwise) with fillet radius per vertex; the notch frees the board from under the antenna
OUTLINE = [((100.0, 97.5), 3.0), ((106.0, 97.5), 0.0), ((106.0, 102.8), 0.0), ((118.0, 102.8), 0.0), ((118.0, 97.5), 0.0),
           ((145.5, 97.5), 3.0), ((145.5, 160.0), 3.0), ((100.0, 160.0), 3.0)]
P = {
    'U1': (112.0, 123.0, 90),        # Glyph: pads 1-16 on the right (x 122.17, pad 1 at the bottom), 17-28 on the left
    'H2': (103.0, 100.12, 0),        # Glyph antenna-end corner holes (placed by hand in rev 8m, kept)
    'H3': (120.91, 100.15, 0),
    'H4': (103.13, 145.86, 0),       # Glyph USB-end corner holes
    'H5': (120.92, 145.80, 0),
    'H1': (141.5, 101.5, 0),         # M3 main
    'J1': (138.36, 114.3, 270),      # MIC pads in a row over the MPU's top end: GND, GND, WS, SD, SCK, 3V3 left to right
    'U2': (136.1, 128.09, 90),       # GY-521: pins 8..1 at x 129.8 on the Glyph pad 10..3 rows; 2 M2 holes at x 141.6
    'J5': (111.2, 150.5, 180),       # ACS712 lead (row A): GND, OUT, VCC left to right
    'J2': (123.8, 150.5, 180),       # TEMP probe (row A): GND, DQ, VDD left to right
    'R1': (122.14, 154.0, 180),      # DS18B20 pull-up (NOT in the order), standing, under J2: DQ pad left, 3V3 pad right
    'J3': (113.6, 157.6, 180),       # 5V IN (row B): pin 2 (-) left, pin 1 (+) right
    'D1': (120.1, 157.6, 180),       # M7: anode (VM_IN) left, cathode right
    'J4': (127.1, 157.6, 0),         # MOTOR (row B): pin 1 (to ACS IP-) left, pin 2 (motor -) right
    'H6': (141.5, 156.5, 0),         # M3 main
    'H7': (103.5, 156.5, 0),         # M3 main
}
ANTENNA = (100.0, 97.0, 124.0, 102.8)    # no copper/pour under the Glyph antenna end (ends just before pads 16/28)
# no tracks/vias under screw heads, nuts and standoffs: M3 r 3.5 mm, M2 r 2.5 mm around each hole (pour allowed)
HOLE_KEEPOUT = {'M3': 3.5, 'M2': 2.5}
# net classes (mm): track width, clearance. Motor current (<~1 A) on Power and +3V3 on Supply, both 1.0 mm (user, rev 9m). GND is the B.Cu
# plane (unbroken: no signal is routed on B.Cu) plus the F.Cu pour.
NETCLASSES = {'Power': (1.0, 0.25, ['/VM_IN', '/MOT_D', 'GND']), 'Supply': (1.0, 0.2, ['+3V3'])}
DEFAULT_W = 0.25                          # signal tracks (DFM margin over the 0.127 mm fab minimum)
TRACK_PRESETS = [0.25, 0.3, 0.4, 0.5, 1.0]
# Routes: (net, width, [(x, y), ...]) on F.Cu, ends on pad centres, 45-degree corners. Every signal is on F.Cu over
# the unbroken B.Cu ground plane; no signal vias; no track between two pins of a row (rev 11 rule).
W, PW, SW = DEFAULT_W, 1.0, 1.0           # +3V3 at 1.0 mm (user, rev 9m hand routing)
ROUTES = [
    # MPU: straight 7.6 mm tracks pad -> pin across the channel
    ('+3V3', SW, [(122.17, 136.98), (129.8, 136.98)]),
    ('GND', 0.5, [(122.17, 134.44), (129.8, 134.44)]),
    ('/I2C_SCL', W, [(122.17, 131.9), (129.8, 131.9)]),
    ('/I2C_SDA', W, [(122.17, 129.36), (129.8, 129.36)]),
    # INT: pad 7 -> up inside the channel (right of the I2S lanes) -> MPU pin 8
    ('/MPU_INT', W, [(122.17, 126.82), (126.1, 126.82), (126.6, 126.32), (126.6, 119.7), (127.1, 119.2), (129.8, 119.2)]),
    # I2S: pads 8/9/10 -> nested lanes up the channel -> over the MPU's top end (above pin 8) -> up into the MIC pads
    ('/I2S_SCK', W, [(122.17, 124.28), (125.0, 124.28), (125.5, 123.78), (125.5, 118.1), (126.0, 117.6),
                     (135.32, 117.6), (135.82, 117.1), (135.82, 114.3)]),
    ('/I2S_SD', W, [(122.17, 121.74), (124.2, 121.74), (124.7, 121.24), (124.7, 117.3), (125.2, 116.8),
                    (132.78, 116.8), (133.28, 116.3), (133.28, 114.3)]),
    ('/I2S_WS', W, [(122.17, 119.2), (123.4, 119.2), (123.9, 118.7), (123.9, 116.5), (124.4, 116.0),
                    (130.24, 116.0), (130.74, 115.5), (130.74, 114.3)]),
    # 3V3 to the MIC: MPU pin 1 -> under the GY-521 body (between its pins and its M2 holes) -> J1 pin 1
    ('+3V3', SW, [(129.8, 136.98), (136.66, 136.98), (137.66, 135.98), (137.66, 115.0), (138.36, 114.3)]),
    # 3V3 to TEMP: Glyph pad 2 (tied to pad 3 along the row) -> down right of H5 -> J2 VDD -> R1
    ('+3V3', SW, [(122.17, 136.98), (122.17, 139.52)]),
    ('+3V3', SW, [(122.17, 139.52), (123.6, 139.52), (124.6, 140.52), (124.6, 149.7), (123.8, 150.5)]),
    ('+3V3', SW, [(123.8, 150.5), (123.8, 152.34), (122.14, 154.0)]),
    # ACS712 output: pad 20 (D10) inward, down under the Glyph, out below the left row, into J5 OUT
    ('/ISENSE', W, [(101.84, 124.3), (103.4, 124.3), (103.9, 124.8), (103.9, 139.9), (107.0, 143.0), (107.0, 150.5)]),
    # 1-Wire: pad 21 (D9) inward, a parallel lane 2 mm right of ISENSE, over row A to J2 DQ, on to R1
    ('/OW_DQ', W, [(101.84, 121.76), (105.4, 121.76), (105.9, 122.26), (105.9, 138.6), (109.4, 142.1), (109.4, 148.4),
                   (109.9, 148.9), (119.1, 148.9), (119.6, 149.4), (119.6, 150.5)]),
    ('/OW_DQ', W, [(119.6, 150.5), (119.6, 154.0)]),
    # motor loop along the bottom edge: J3+ -> D1 -> J4+ (return J4- -> J3- through the GND planes right under it)
    ('/VM_IN', PW, [(113.6, 157.6), (117.6, 157.6)]),
    ('/MOT_D', PW, [(122.6, 157.6), (127.1, 157.6)]),
    # ACS712 supply (5 V, ~10 mA) from J3+ up to J5 VCC
    ('/VM_IN', PW, [(113.6, 157.6), (113.6, 152.9), (111.2, 150.5)]),
]
# GND stitching vias (0.6 / 0.3 mm): tie F.Cu pour islands to the B.Cu plane
VIAS = [(125.98, 130.63), (124.6, 125.55), (123.9, 123.0),         # channel guards: SDA|SCL, SCK|INT, SD|SCK
        (134.55, 115.6), (132.0, 115.4),                              # between the I2S verticals under the MIC pads
        (104.9, 128.0), (104.9, 132.5), (104.9, 137.0),               # guard row between ISENSE and 1-Wire
        (110.0, 107.4), (110.0, 118.6), (115.6, 132.4), (117.0, 112.0), (114.0, 141.5), (108.2, 145.5),
        (128.0, 104.0), (136.0, 108.0), (143.4, 110.0),
        (128.0, 145.0), (134.0, 147.4), (139.4, 145.0), (143.4, 141.5), (136.5, 152.0),
        # edge fence (1.3 mm inside the outline, ~4 mm pitch) + 6 mm interior grid, rev 11 stitching
        (107.30, 104.10), (110.00, 104.10), (114.00, 104.10), (118.00, 104.10), (126.17, 98.80), (130.25, 98.80),
        (134.33, 98.80), (144.20, 112.61), (144.20, 116.64), (144.20, 124.71), (144.20, 128.75), (144.20, 132.79),
        (144.20, 144.89), (144.20, 148.93), (144.20, 152.96), (134.60, 158.70), (110.90, 158.70), (101.30, 148.93),
        (101.30, 140.86), (101.30, 136.82), (109.00, 112.50), (109.00, 124.50), (109.00, 130.50), (109.00, 136.50),
        (109.00, 154.50), (115.00, 118.50), (115.00, 124.50), (115.00, 136.50), (115.00, 148.50), (127.00, 112.50),
        (127.00, 154.50), (133.00, 118.50), (133.00, 124.50), (133.00, 130.50), (133.00, 142.50), (133.00, 154.50)]
# (text, x, y, size[, side, angle])  side 'B' = bottom silk (mirrored); the wire pads are soldered from the bottom
LABELS = [('MIC', 132.0, 112.2, 0.8), ('MIC', 132.0, 112.2, 0.8, 'B'),
          ('TEMP', 129.4, 150.5, 0.8), ('TEMP', 129.4, 150.5, 0.8, 'B'),
          ('ACS712', 108.6, 152.5, 0.8), ('ACS712', 108.6, 153.5, 0.8, 'B'),
          ('-  +5V', 111.3, 155.3, 0.8), ('+  MOT  -', 129.4, 155.3, 0.8),
          ('-  +5V', 111.3, 155.3, 0.8, 'B'), ('+  MOT  -', 129.4, 155.3, 0.8, 'B'),
          ('G', 125.66, 116.2, 0.8, 'B'), ('G', 128.2, 116.2, 0.8, 'B'), ('W', 130.74, 116.2, 0.8, 'B'),
          ('D', 133.28, 116.2, 0.8, 'B'), ('C', 135.82, 116.2, 0.8, 'B'), ('V', 138.36, 116.2, 0.8, 'B'),
          ('G', 102.8, 152.3, 0.8, 'B'), ('O', 107.0, 152.3, 0.8, 'B'), ('V', 111.2, 152.3, 0.8, 'B'),
          ('G', 115.4, 152.3, 0.8, 'B'), ('D', 119.6, 152.3, 0.8, 'B'), ('V', 123.8, 152.3, 0.8, 'B'),
          ('machine_ecg T53 rev11', 112.0, 123.0, 0.9, 'B', 90)]
REFPOS = {'J3': (110.2, 153.9), 'J4': (134.2, 157.6), 'U2': (136.1, 128.09), 'D1': (116.4, 154.6), 'J5': (103.6, 152.6),
          'J1': (141.3, 114.3), 'J2': (126.4, 150.5), 'R1': (125.0, 154.0)}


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
\t\t(rev "11")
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

    # ground pours on both layers, following the board outline (the fill keeps its edge clearance); B.Cu stays an
    # unbroken plane because no signal is routed on B.Cu
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer); z.SetNet(netobj['GND']); z.SetLocalClearance(FromMM(0.3))
        z.SetMinThickness(FromMM(0.25)); z.SetIsFilled(False)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(FromMM(0.4)); z.SetThermalReliefSpokeWidth(FromMM(0.5))
        o = z.Outline(); o.NewOutline()
        for (px, py), _ in OUTLINE:
            o.Append(FromMM(px), FromMM(py))
        board.Add(z)

    def rule_area(name, pts, layers=None, fills=False):
        ka = pcbnew.ZONE(board)
        ka.SetIsRuleArea(True); ka.SetLayerSet(layers or pcbnew.LSET.AllCuMask())
        ka.SetDoNotAllowTracks(True); ka.SetDoNotAllowVias(True); ka.SetDoNotAllowZoneFills(not fills)
        ka.SetDoNotAllowPads(False); ka.SetDoNotAllowFootprints(False); ka.SetZoneName(name)
        o = ka.Outline(); o.NewOutline()
        for px, py in pts:
            o.Append(FromMM(px), FromMM(py))
        board.Add(ka)

    ax0, ay0, ax1, ay1 = ANTENNA
    rule_area('ANTENNA_KEEPOUT', [(ax0, ay0), (ax1, ay0), (ax1, ay1), (ax0, ay1)])
    # hardware keep-outs: no tracks/vias under screw heads, nuts, standoffs (GND pour allowed)
    holes = [(fp.GetReference(), fp.GetValue(), fp.GetPosition()) for fp in board.GetFootprints() if fp.GetReference().startswith('H')]
    holes += [('U2', 'M2', pad.GetPosition()) for pad in board.FindFootprintByReference('U2').Pads()
              if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH]
    for ref, val, pos in holes:
        r, cx, cy = HOLE_KEEPOUT[val], pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
        rule_area('HOLE_%s_%s' % (ref, val), [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
                                              for a in range(0, 360, 15)], fills=True)

    # tracks and vias (F.Cu only for signals)
    for net_name, w, pts in ROUTES:
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(VECTOR2I(FromMM(ax), FromMM(ay))); t.SetEnd(VECTOR2I(FromMM(bx), FromMM(by)))
            t.SetWidth(FromMM(w)); t.SetLayer(pcbnew.F_Cu); t.SetNet(netobj[net_name])
            board.Add(t)
    for vx, vy in VIAS:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(VECTOR2I(FromMM(vx), FromMM(vy)))
        v.SetWidth(FromMM(0.6)); v.SetDrill(FromMM(0.3)); v.SetNet(netobj['GND'])
        board.Add(v)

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
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(PCB, board)
    print('board:', PCB, '-', sum(1 for t in board.GetTracks()), 'track/via items')


def sync_netclasses():
    """Write NETCLASSES into the .kicad_pro (KiCad keeps net classes in the project file, not the board)."""
    pro = os.path.join(PRJ, NAME + '.kicad_pro')
    j = json.load(open(pro))
    nset = j.setdefault('net_settings', {})
    classes = [c for c in nset.get('classes', []) if c.get('name') == 'Default']
    base = classes[0] if classes else {'name': 'Default', 'track_width': 0.2, 'clearance': 0.2, 'via_diameter': 0.6, 'via_drill': 0.3}
    base.update(track_width=DEFAULT_W, clearance=0.2, via_diameter=0.6, via_drill=0.3)
    if not classes:
        classes.append(base)
    for i, (cname, (w, clr, members)) in enumerate(NETCLASSES.items()):
        c = dict(base, name=cname, track_width=w, clearance=clr, via_diameter=0.8, via_drill=0.4, priority=i)
        classes.append(c)
    nset['classes'] = classes
    nset['netclass_patterns'] = [{'netclass': cname, 'pattern': m} for cname, (_, _, ms) in NETCLASSES.items() for m in ms]
    # rev 9: nothing sits under the Glyph any more -> a PTH inside another part's courtyard is an error again
    dset = j.setdefault('board', {}).setdefault('design_settings', {})
    sev = dset.setdefault('rule_severities', {})
    sev['pth_inside_courtyard'] = 'error'
    # track-width presets (user added 0.3 / 1.0 in rev 9m) and the via size; KiCad's first row (0) = "use net class"
    dset['track_widths'] = [0.0] + TRACK_PRESETS
    dset['via_dimensions'] = [{'diameter': 0.0, 'drill': 0.0}, {'diameter': 0.6, 'drill': 0.3}]
    tmp = pro + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(j, f, indent=2)
    os.replace(tmp, pro)


def check_sch():
    """The schematic is hand-laid (user-owned): check its netlist against C instead of rewriting it."""
    net = parse(open(NET).read())
    got = {}
    for n in find(find1(net, 'nets'), 'net'):
        name = str(find1(n, 'name')[1]).lstrip('/')
        for x in find(n, 'node'):
            got[(str(find1(x, 'ref')[1]), str(find1(x, 'pin')[1]))] = 'NC' if name.startswith('unconnected') else name
    want = {(ref, pin): netn for ref, c in C.items() for pin, netn in c['pins'].items()}
    bad = sorted(k for k in set(got) | set(want) if got.get(k, 'NC') != want.get(k, 'NC'))
    for k in bad:
        print('  %s.%s: schematic %s, spec %s' % (k[0], k[1], got.get(k, '-'), want.get(k, '-')))
    if bad:
        raise SystemExit('schematic and C (gen_mech_ecg.py) disagree on %d pins: fix one of them' % len(bad))
    print('schematic nets match the spec (%d pins)' % len(want))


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
    if '--rebuild-sch' in sys.argv or not os.path.exists(SCH):
        build_sch()
    run([CLI, 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', NET, SCH])
    check_sch()
    run([CLI, 'sch', 'erc', '--format', 'json', '--severity-all', '-o', os.path.join(PRJ, 'out', 'erc.json'), SCH])
    if '--sch-only' not in sys.argv:
        build_pcb()
        sync_netclasses()
        if '--route' in sys.argv:
            route()
        run([CLI, 'pcb', 'drc', '--format', 'json', '--severity-all', '--schematic-parity', '-o', os.path.join(PRJ, 'out', 'drc.json'), PCB])
