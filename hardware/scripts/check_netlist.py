"""Assert the built netlist (schematic .net AND routed PCB) against BUILD_PLAN section 2.4 / 2.1.  python3 check_netlist.py"""
import os, sys, re
sys.path.insert(0, os.path.dirname(__file__))
from sexp import parse, find, find1

HW = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
# ---- literal of plan 2.4: ref -> {pin: net}
PLAN = {
 'U1': {'2': '+3V3', '3': '+3V3', '4': 'GND', '16': 'GND', '17': 'VBAT', '19': 'VBUS', '27': 'I2C_SDA', '28': 'I2C_SCL', '24': 'CT_ADC', '23': 'VMID_ADC',
        '22': 'MPU_INT', '21': 'BUZ_DRV', '20': 'BTN', '25': 'LED_R', '6': 'LED_G', '5': 'SD_CS', '11': 'SPI_SCK', '12': 'SPI_MOSI', '13': 'SPI_MISO',
        '7': 'I2S_SCK', '8': 'I2S_WS', '9': 'I2S_SD', '10': 'OW_DQ', '15': 'U0TX', '14': 'U0RX'},
 'U2': {'1': '+3V3', '2': 'GND', '3': 'I2C_SCL', '4': 'I2C_SDA', '7': 'GND', '8': 'MPU_INT'},
 'U3': {'1': '+3V3', '2': 'GND', '5': 'I2C_SDA', '6': 'I2C_SCL'},
 'U4': {'1': '+3V3', '8': 'GND', '3': 'SPI_SCK', '4': 'SPI_MOSI', '5': 'SPI_MISO', '6': 'SD_CS'},
 'R1': {'1': '+3V3', '2': 'VMID'}, 'R2': {'1': 'VMID', '2': 'GND'}, 'C1': {'1': 'VMID', '2': 'GND'}, 'C2': {'1': 'VMID', '2': 'GND'},
 'R3': {'1': 'CT_A', '2': 'VMID'}, 'J3': {'1': 'CT_A', '2': 'VMID'}, 'R4': {'1': 'CT_A', '2': 'CT_ADC'}, 'R5': {'1': 'VMID', '2': 'VMID_ADC'},
 'R6': {'1': '+3V3', '2': 'OW_DQ'}, 'J4': {'1': '+3V3', '2': 'OW_DQ', '3': 'GND'}, 'R7': {'1': 'I2S_SD', '2': 'GND'},
 'Q1': {'1': 'BUZ_G', '2': 'GND', '3': 'BUZ_N'}, 'R8': {'1': 'BUZ_G', '2': 'GND'}, 'R9': {'1': 'BUZ_DRV', '2': 'BUZ_G'},
 'BZ1': {'1': '+3V3', '2': 'BUZ_N'}, 'D2': {'1': '+3V3', '2': 'BUZ_N'}, 'C3': {'1': '+3V3', '2': 'GND'}, 'C4': {'1': '+3V3', '2': 'GND'},
 'C6': {'1': '+3V3', '2': 'GND'}, 'C5': {'1': '+3V3', '2': 'GND'},
 'D1': {'1': 'LED_R_A', '2': 'GND', '3': 'LED_G_A'}, 'R10': {'1': 'LED_R', '2': 'LED_R_A'}, 'R11a': {'1': 'LED_G', '2': 'LED_G_A'}, 'R11b': {'1': 'LED_G', '2': 'LED_G_A'},
 'R13': {'1': '+3V3', '2': 'BTN'}, 'R16': {'1': '+3V3', '2': 'SD_CS'}, 'R14': {'1': '+3V3', '2': 'I2C_SDA'}, 'R15': {'1': '+3V3', '2': 'I2C_SCL'},
 'J5': {'1': 'VBAT', '2': 'GND'}, 'J6': {'1': 'BTN', '2': 'GND'}, 'J7': {'1': 'GND', '2': '+3V3', '3': 'I2C_SDA', '4': 'I2C_SCL'},
 'J8': {'1': 'GND', '2': '+3V3', '3': 'I2C_SCL', '4': 'I2C_SDA'}, 'J9': {'1': '+3V3', '2': 'I2S_SCK', '3': 'I2S_SD', '4': 'I2S_WS', '5': 'GND', '6': 'GND'},
 'J10': {'1': 'U0TX', '2': 'U0RX', '3': 'GND'}, 'TP1': {'1': 'VBUS'}, 'TP2': {'1': 'VMID'},
}
# plan 2.1: net -> (GPIO, Glyph pad)
GPIO = {'I2C_SDA': (4, 27), 'I2C_SCL': (5, 28), 'CT_ADC': (6, 24), 'VMID_ADC': (7, 23), 'MPU_INT': (8, 22), 'BUZ_DRV': (9, 21), 'BTN': (10, 20),
        'LED_R': (2, 25), 'LED_G': (14, 6), 'SD_CS': (13, 5), 'SPI_SCK': (35, 11), 'SPI_MOSI': (36, 12), 'SPI_MISO': (37, 13), 'I2S_SCK': (15, 7),
        'I2S_WS': (16, 8), 'I2S_SD': (17, 9), 'OW_DQ': (18, 10), 'U0TX': (43, 15), 'U0RX': (44, 14)}
ADC1 = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10}
STRAP = {0, 3, 45, 46}
err = []


def pin_nets_from_netlist():
    t = parse(open(HW + '/schematic/machine_ecg.net').read())
    out = {}
    for n in find(find1(t, 'nets'), 'net'):
        nm = str(find1(n, 'name')[1])
        for x in find(n, 'node'):
            out[(str(find1(x, 'ref')[1]), str(find1(x, 'pin')[1]))] = nm
    return out


def pin_nets_from_pcb():
    t = parse(open(HW + '/pcb/machine_ecg.kicad_pcb').read())
    out = {}
    for fp in find(t, 'footprint'):
        ref = None
        for pr in find(fp, 'property'):
            if pr[1] == 'Reference':
                ref = str(pr[2])
        for pd in find(fp, 'pad'):
            nt = find1(pd, 'net')
            if nt:
                out[(ref, str(pd[1]))] = str(nt[-1])
    return out


for label, got in (('schematic netlist', pin_nets_from_netlist()), ('routed PCB', pin_nets_from_pcb())):
    for ref, pins in PLAN.items():
        for pin, net in pins.items():
            g = got.get((ref, pin))
            if g != net:
                err.append('%s: %s.%s expected %s got %s' % (label, ref, pin, net, g))
    print(label, 'checked', sum(len(v) for v in PLAN.values()), 'pin->net assertions')

gp = [v[0] for v in GPIO.values()]
if len(gp) != len(set(gp)): err.append('duplicate GPIO use')
pads = [v[1] for v in GPIO.values()]
if len(pads) != len(set(pads)): err.append('duplicate Glyph pad use')
if set(gp) & STRAP: err.append('strapping pin used: %s' % (set(gp) & STRAP))
if 1 in gp: err.append('IO1 (battery measure) used')
for n in ('CT_ADC', 'VMID_ADC'):
    if GPIO[n][0] not in ADC1: err.append(n + ' not on ADC1')
for n, (g, p) in GPIO.items():
    if PLAN['U1'][str(p)] != n: err.append('pad map mismatch ' + n)
print('GPIO count', len(gp), 'unique', len(set(gp)), '| strapping used: none' if not (set(gp) & STRAP) else '')
print('PASS' if not err else 'FAIL')
for e in err: print(' ', e)
sys.exit(1 if err else 0)
