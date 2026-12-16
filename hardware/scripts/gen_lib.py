"""Build hardware/lib/machine_ecg.kicad_sym and machine_ecg.pretty (system python3)."""
import os, re, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from sexp import extract_symbol_text, parse, dump

HW = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
KI = '/Applications/KiCad/KiCad.app/Contents/SharedSupport'
KCLI = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
PC = HW + '/lib/pcbcupid'
OUT = HW + '/lib/machine_ecg.kicad_sym'
PRETTY = HW + '/lib/machine_ecg.pretty'

parts = []
for lib, names in {'Device': ['R', 'C', 'D', 'Buzzer'], 'Transistor_FET': ['Q_NMOS_GSD'],
                   'Connector': ['TestPoint'], 'Mechanical': ['MountingHole'],
                   'Connector_Generic': ['Conn_01x02', 'Conn_01x03', 'Conn_01x04', 'Conn_01x06'],
                   'power': ['+3V3', 'GND', 'PWR_FLAG']}.items():
    for n in names:
        parts.append(extract_symbol_text('%s/symbols/%s.kicad_sym' % (KI, lib), n))


def custom(name, ref, fp, desc, pins, w, h):
    """pins: (num, name, type, side, idx); side L, idx counts down from top."""
    top = (len(pins) - 1) * 1.27 + 0  # pin pitch 2.54
    s = ['\t(symbol "%s"' % name,
         '\t\t(exclude_from_sim no)(in_bom yes)(on_board yes)',
         '\t\t(property "Reference" "%s" (at 0 %.2f 0) (effects (font (size 1.27 1.27))))' % (ref, h / 2 + 1.5),
         '\t\t(property "Value" "%s" (at 0 %.2f 0) (effects (font (size 1.27 1.27))))' % (name, -h / 2 - 1.5),
         '\t\t(property "Footprint" "%s" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))' % fp,
         '\t\t(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
         '\t\t(property "Description" "%s" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))' % desc,
         '\t\t(symbol "%s_0_1"' % name,
         '\t\t\t(rectangle (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.254) (type default)) (fill (type background)))' % (-w / 2, h / 2, w / 2, -h / 2),
         '\t\t)', '\t\t(symbol "%s_1_1"' % name]
    n = len(pins)
    for i, (num, pn, pt, side, idx) in enumerate(pins):
        y = (n - 1) * 1.27 - idx * 2.54
        s.append('\t\t\t(pin %s line (at %.2f %.2f 0) (length 2.54) (name "%s" (effects (font (size 1.27 1.27)))) (number "%s" (effects (font (size 1.27 1.27)))))' % (pt, -w / 2 - 2.54, y, pn, num))
    s += ['\t\t)', '\t)']
    return '\n'.join(s)


gy = [('1', 'VCC', 'power_in', 'L', 0), ('2', 'GND', 'power_in', 'L', 1), ('3', 'SCL', 'passive', 'L', 2),
      ('4', 'SDA', 'passive', 'L', 3), ('5', 'XDA', 'passive', 'L', 4), ('6', 'XCL', 'passive', 'L', 5),
      ('7', 'AD0', 'passive', 'L', 6), ('8', 'INT', 'passive', 'L', 7)]
parts.append(custom('GY-521_MPU6050', 'U', 'machine_ecg:GY521_1x08', 'MPU-6050 breakout GY-521 (shop GES013)', gy, 12.7, 22.86))
led = [('1', 'R', 'passive', 'L', 0), ('2', 'K', 'passive', 'L', 1), ('3', 'G', 'passive', 'L', 2), ('4', 'B', 'passive', 'L', 3)]
parts.append(custom('LED_RGB_CC', 'D', 'LED_THT:LED_D5.0mm-4_RGB', '5mm RGB LED common cathode; pin1 R, pin2 K, pin3 G, pin4 B (verify with meter)', led, 7.62, 10.16))

# PCBCupid symbols
for f, n in [('GD004-Glyph-S3', 'GD004-Glyph-S3'), ('GM008-RTC-MCP', 'GM008-RTC-MCP'), ('GM003-MicroSD', 'GM003-MicroSD')]:
    t = open('%s/%s.kicad_sym' % (PC, f)).read()
    t = t.replace('pcbcupid_footprint:', 'machine_ecg:')
    i = t.index('(symbol "%s"' % n)
    body = t[i:t.rindex(')')]
    body = body.rstrip()
    parts.append('\t' + body)

lib = '(kicad_symbol_lib\n\t(version 20231120)\n\t(generator "machine_ecg gen_lib")\n' + '\n'.join(parts) + '\n)\n'
open(OUT, 'w').write(lib)
subprocess.run([KCLI, 'sym', 'upgrade', OUT], check=True)

# footprints
os.makedirs(PRETTY, exist_ok=True)
for f in ['GD004-Glyph-S3', 'GM008-RTC-MCP', 'GM003-MicroSD']:
    t = open('%s/%s.kicad_mod' % (PC, f)).read()
    i = t.find('(model ')
    while i >= 0:
        d = 0; j = i
        while True:
            if t[j] == '(': d += 1
            elif t[j] == ')':
                d -= 1
                if d == 0: break
            j += 1
        t = t[:i] + t[j + 1:]
        i = t.find('(model ')
    open('%s/%s.kicad_mod' % (PRETTY, f), 'w').write(t)

# GY-521 footprint: header row at top edge, body 21 x 16 mm
pads = ''
names = ['VCC', 'GND', 'SCL', 'SDA', 'XDA', 'XCL', 'AD0', 'INT']
for i in range(8):
    shape = 'rect' if i == 0 else 'circle'
    pads += '  (pad "%d" thru_hole %s (at %.2f -6.3) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask"))\n' % (i + 1, shape, -8.89 + 2.54 * i)
    pads += '  (fp_text user "%s" (at %.2f -4.3 90) (layer "F.SilkS") (effects (font (size 0.7 0.7) (thickness 0.12))))\n' % (names[i], -8.89 + 2.54 * i)
gy_fp = '''(footprint "GY521_1x08"
  (version 20240108)
  (generator "machine_ecg")
  (layer "F.Cu")
  (descr "GY-521 MPU-6050 module, 1x8 2.54mm header soldered flush, body 21x16")
  (attr through_hole)
  (fp_text reference "REF**" (at 0 -9.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text value "GY521_1x08" (at 0 9.5) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (fp_rect (start -10.5 -8.0) (end 10.5 8.0) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS"))
  (fp_rect (start -10.75 -8.25) (end 10.75 8.25) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
%s)
''' % pads
open(PRETTY + '/GY521_1x08.kicad_mod', 'w').write(gy_fp)

for sub in ['sym-lib-table', 'fp-lib-table']:
    pass
print('lib ok')
