"""Stage 3 (KiCad python): add tracks/vias from routes.json, GND zones, fill, save pcb/machine_ecg.kicad_pcb"""
import os, sys, json
import pcbnew
from pcbnew import FromMM, VECTOR2I

HW = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
board = pcbnew.LoadBoard(HW + '/pcb/stage1.kicad_pcb')
R = json.load(open(HW + '/pcb/routes.json'))
netc = board.GetNetInfo().NetsByName()


def N(name):
    return netc[name]


def track(l, x1, y1, x2, y2, w, net):
    if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
        return
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(VECTOR2I(FromMM(x1), FromMM(y1))); t.SetEnd(VECTOR2I(FromMM(x2), FromMM(y2)))
    t.SetWidth(FromMM(w)); t.SetLayer(pcbnew.F_Cu if l == 0 else pcbnew.B_Cu); t.SetNet(N(net))
    board.Add(t)


def via(x, y, net):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(VECTOR2I(FromMM(x), FromMM(y)))
    v.SetWidth(FromMM(0.6)); v.SetDrill(FromMM(0.3))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNet(N(net))
    board.Add(v)


for name, r in R['nets'].items():
    for (l, x1, y1, x2, y2) in r['segs']:
        track(l, x1, y1, x2, y2, r['width'], name)
    for (x, y) in r['vias']:
        via(x, y, name)
for (l, x1, y1, x2, y2) in R['gnd_tracks']:
    track(l, x1, y1, x2, y2, 0.3, 'GND')
import math
HOLES = [(23.5 - 20 + 20, 0)] if False else [(3.5, 3.5), (42.5, 3.5), (3.5, 33.5), (42.5, 33.5)]


def near_hole(x, y):
    return any(math.hypot(x - (20.0 + hx), y - (20.0 + 37.0 - hy)) < 4.2 for hx, hy in HOLES)


for (x, y) in R['gnd_vias']:
    if not near_hole(x, y):
        via(x, y, 'GND')

OX, OY, BW, BH = 20.0, 20.0, 46.0, 37.0
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer); z.SetNet(N('GND'))
    z.SetMinThickness(FromMM(0.25))
    z.SetLocalClearance(FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(FromMM(0.3)); z.SetThermalReliefSpokeWidth(FromMM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = z.Outline(); ol.NewOutline()
    for (x, y) in [(OX, OY), (OX + BW, OY), (OX + BW, OY + BH), (OX, OY + BH)]:
        ol.Append(FromMM(x), FromMM(y))
    board.Add(z)
filler = pcbnew.ZONE_FILLER(board)
filler.Fill(board.Zones())
pcbnew.SaveBoard(HW + '/pcb/machine_ecg.kicad_pcb', board)
print('saved')
