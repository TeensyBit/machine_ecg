"""Generate hardware/schematic/machine_ecg.kicad_sch (label-based style) from design.py."""
import os, sys, uuid, math, json
sys.path.insert(0, os.path.dirname(__file__))
from sexp import parse, dump, Str, find, find1
import design

HW = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
LIB = HW + '/lib/machine_ecg.kicad_sym'
OUT = HW + '/schematic/machine_ecg.kicad_sch'
ROOT = '7e3f5a10-0000-4000-8000-6d6563670001'
_n = [0]


def U():
    _n[0] += 1
    return str(uuid.uuid5(uuid.UUID(ROOT), str(_n[0])))


lib = parse(open(LIB).read())
SYMS = {s[1]: s for s in lib if isinstance(s, list) and s[0] == 'symbol'}


def pins_of(name):
    out = {}

    def walk(n):
        for c in n:
            if isinstance(c, list) and c:
                if c[0] == 'pin' and find1(c, 'number'):
                    at = find1(c, 'at')
                    out[str(find1(c, 'number')[1])] = (float(at[1]), float(at[2]), float(at[3]), str(find1(c, 'name')[1]))
                elif c[0] == 'symbol':
                    walk(c)
    walk(SYMS[name])
    return out


def rot(px, py, a):
    a = a % 360
    return {0: (px, py), 90: (-py, px), 180: (-px, -py), 270: (py, -px)}[a]


def r2(v):
    return round(v + 0.0, 3)


body = []
lib_syms = []
used = set()


def need(sym):
    if sym not in used:
        used.add(sym)
        s = parse(dump(SYMS[sym]))
        s[1] = Str('machine_ecg:' + sym)
        lib_syms.append(s)


def fmt(v):
    return ('%.3f' % v).rstrip('0').rstrip('.')


def prop(name, val, x, y, hide=False, size=1.27, ang=0):
    h = ' (hide yes)' if hide else ''
    return '(property "%s" "%s" (at %s %s %d) (effects (font (size %s %s))%s))' % (name, val, fmt(x), fmt(y), ang, size, size, h)


pwr_count = [0]


def power_sym(net, x, y):
    need(net)
    pwr_count[0] += 1
    body.append('(symbol (lib_id "machine_ecg:%s") (at %s %s 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "%s") %s %s %s %s (pin "1" (uuid "%s")) (instances (project "machine_ecg" (path "/%s" (reference "#PWR%02d") (unit 1)))))' % (
        net, fmt(x), fmt(y), U(), prop('Reference', '#PWR%02d' % pwr_count[0], x, y + 2, True), prop('Value', net, x + 2, y + (-3 if net == '+3V3' else 3.5)),
        prop('Footprint', '', x, y, True), prop('Datasheet', '', x, y, True), U(), ROOT, pwr_count[0]))


def wire(x1, y1, x2, y2):
    body.append('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))' % (fmt(x1), fmt(y1), fmt(x2), fmt(y2), U()))


def glabel(net, x, y, ang):
    body.append('(global_label "%s" (shape bidirectional) (at %s %s %d) (fields_autoplaced yes) (effects (font (size 1.27 1.27)) (justify %s)) (uuid "%s") (property "Intersheetrefs" "${INTERSHEET_REFS}" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes))))' % (
        net, fmt(x), fmt(y), ang, 'right' if ang == 180 else 'left', U()))


def noconn(x, y):
    body.append('(no_connect (at %s %s) (uuid "%s"))' % (fmt(x), fmt(y), U()))


STUB = 2.54


def connect(px, py, dx, dy, net):
    """px,py pin end; (dx,dy) outward unit vector in schematic coordinates."""
    if net == 'NC':
        noconn(px, py)
        return
    ex, ey = px + dx * STUB, py + dy * STUB
    wire(px, py, ex, ey)
    if net in ('+3V3', 'GND'):
        power_sym(net, ex, ey)
    else:
        ang = {(1, 0): 0, (-1, 0): 180, (0, -1): 90, (0, 1): 270}[(round(dx), round(dy))]
        glabel(net, ex, ey, ang)


def place(c):
    sym = c['sym']
    need(sym)
    pins = pins_of(sym)
    x, y, a = c['x'], c['y'], c['rot']
    pinuuids = ''.join('(pin "%s" (uuid "%s")) ' % (n, U()) for n in pins)
    ref = c['ref']
    # property positions: reference above, value below the symbol body extents
    xs, ys = [], []
    for n, (px, py, pa, nm) in pins.items():
        rx, ry = rot(px, py, a)
        xs.append(rx); ys.append(-ry)
    top, bot = (min(ys) if ys else 0), (max(ys) if ys else 0)
    cx = (min(xs) + max(xs)) / 2 if xs else 0
    ty = y + top - 2.5 if len(pins) > 2 or a in (0, 270, 90) else y - 3
    refp = prop('Reference', ref, x + (min(xs) + max(xs)) / 2 if xs else x, y + top - 2.0 - (3.5 if a in (0, 180) and len(pins) <= 2 and False else 0))
    if len(pins) <= 2 and a in (0, 180):
        refp = prop('Reference', ref, x + 2.5, y - 0.7, False)
        valp = prop('Value', c['val'], x + 2.5, y + 1.0, False)
    elif len(pins) <= 2:
        refp = prop('Reference', ref, x, y - 2.5)
        valp = prop('Value', c['val'], x, y + 2.5)
    else:
        refp = prop('Reference', ref, x + cx, y + top - 1.5)
        valp = prop('Value', c['val'], x + cx, y + bot + 2.5)
    if sym == 'MountingHole':
        refp = prop('Reference', ref, x + 4, y - 1)
        valp = prop('Value', c['val'], x + 4, y + 1)
    fp = prop('Footprint', c['fp'], x, y, True)
    body.append('(symbol (lib_id "machine_ecg:%s") (at %s %s %d) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp %s) (uuid "%s") %s %s %s %s %s (instances (project "machine_ecg" (path "/%s" (reference "%s") (unit 1)))))' % (
        sym, fmt(x), fmt(y), a, 'yes' if c['dnp'] else 'no', U(), refp, valp, fp, prop('Datasheet', '', x, y, True), pinuuids.strip(), ROOT, ref))
    # fix: pinuuids after properties
    for n, (px, py, pa, nm) in pins.items():
        net = c['pins'].get(n)
        if net is None:
            raise SystemExit('%s pin %s (%s) has no net assignment' % (ref, n, nm))
        rx, ry = rot(px, py, a)
        ax, ay = x + rx, y - ry
        # outward direction: opposite of the pin angle (pin points toward body)
        vx, vy = rot(math.cos(math.radians(pa + 180)), math.sin(math.radians(pa + 180)), a)
        connect(r2(ax), r2(ay), round(vx), -round(vy), net)
    extra = set(c['pins']) - set(pins)
    if extra:
        raise SystemExit('%s has assignments for unknown pins %s' % (ref, extra))


for c in design.C.values():
    place(c)

# PWR_FLAGs on +3V3 and GND
def flag(net, x, y, up):
    need('PWR_FLAG')
    pwr_count[0] += 1
    n = pwr_count[0]
    if net == '+3V3':
        power_sym('+3V3', x, y)
        wire(x, y, x, y + 5.08)
        fy, fa = y + 5.08, 180
    else:
        power_sym('GND', x, y)
        wire(x, y, x, y - 5.08)
        fy, fa = y - 5.08, 0
    pwr_count[0] += 1
    body.append('(symbol (lib_id "machine_ecg:PWR_FLAG") (at %s %s %d) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "%s") %s %s %s %s (pin "1" (uuid "%s")) (instances (project "machine_ecg" (path "/%s" (reference "#FLG%02d") (unit 1)))))' % (
        fmt(x), fmt(fy), fa, U(), prop('Reference', '#FLG%02d' % pwr_count[0], x, fy, True), prop('Value', 'PWR_FLAG', x + 2, fy), prop('Footprint', '', x, y, True), prop('Datasheet', '', x, y, True), U(), ROOT, pwr_count[0]))


flag('+3V3', 129.54, 274.32, True)
flag('GND', 152.4, 279.4, False)

# blocks and notes
def box(x1, y1, x2, y2, title):
    body.append('(rectangle (start %s %s) (end %s %s) (stroke (width 0.254) (type dash)) (fill (type none)) (uuid "%s"))' % (fmt(x1), fmt(y1), fmt(x2), fmt(y2), U()))
    body.append('(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size 2.54 2.54) bold) (justify left bottom)) (uuid "%s"))' % (title, fmt(x1 + 1.5), fmt(y1 + 5), U()))


def note(txt, x, y, size=1.8):
    body.append('(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size %s %s)) (justify left top)) (uuid "%s"))' % (txt, fmt(x), fmt(y), size, size, U()))


box(8, 8, 165, 200, 'MCU - Glyph ESP32-S3 (socketed, 1x16 + 1x12 female)')
box(8, 205, 185, 295, 'UI - LED, button, status')
box(190, 8, 412, 108, 'Sensors / storage / RTC')
box(190, 112, 345, 190, 'Current front end (CT burden + 1.65 V bias)')
box(190, 195, 345, 260, 'Buzzer driver')
box(350, 112, 412, 285, 'Connectors and expansion')
note('IO0/IO3/IO45/IO46 (strapping) are not exposed on the Glyph and are not used. IO1 (battery measure) reserved.\\nAll analog on ADC1. IO35-37 free (N8 module, no PSRAM). ANTENNA KEEP-OUT on PCB: x 41-62, y 32-64.', 14, 188, 1.6)
note('CT SAFETY: SCT-013-000 clamps ONE insulated conductor only. Never connect mains to this board.\\nOpen-burden clamp zeners are inside the CT; R3 must always be fitted.', 194, 188 - 0.0, 1.5)
note('I2C pull-ups R14/R15 are DNP by default (modules carry their own). Populate only if a bus scan fails.', 355, 190, 1.4)
note('Power: 5 V USB-C -> Glyph (charger + 3V3 LDO). LiPo on J5 (VBAT, bottom side). Check polarity before connecting.', 195, 100, 1.4)

sch = '''(kicad_sch
	(version 20260101)
	(generator "machine_ecg gen_sch")
	(generator_version "10.0")
	(uuid "%s")
	(paper "A3")
	(title_block
		(title "machine_ecg v1 - retrofit predictive-maintenance puck carrier")
		(date "2026-12-16")
		(rev "1")
		(company "PCB Cupid Hardware Hackathon 4.0")
	)
	(lib_symbols
%s
	)
%s
	(sheet_instances (path "/" (page "1")))
	(embedded_fonts no)
)
''' % (ROOT, '\n'.join(dump(s, 2) for s in lib_syms), '\n'.join('\t' + b for b in body))
open(OUT, 'w').write(sch)
print('wrote', OUT, len(body), 'elements')
