"""Stage 1 (run with KiCad python): build board outline, footprints, nets, keep-outs, silk; export pads.json for the router.
   usage: $KPY gen_pcb.py"""
import os, sys, json, math
import pcbnew
from pcbnew import FromMM, ToMM, VECTOR2I
sys.path.insert(0, os.path.dirname(__file__))
from sexp import parse, find, find1

HW = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
KFP = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'
OX, OY, BW, BH = 20.0, 20.0, 94.0, 64.0


def K(px, py):
    """plan frame (origin bottom-left, y up) -> KiCad board coords (mm)"""
    return OX + px, OY + BH - py


def V(px, py):
    x, y = K(px, py)
    return VECTOR2I(FromMM(x), FromMM(y))


# ---- netlist
net = parse(open(HW + '/schematic/machine_ecg.net').read())
comps = {}
for c in find(find1(net, 'components'), 'comp'):
    ref = str(find1(c, 'ref')[1])
    fpid = str(find1(c, 'footprint')[1])
    ts = find1(c, 'tstamps')
    comps[ref] = dict(fp=fpid, uuid=str(ts[1]), val=str(find1(c, 'value')[1]))
nets = {}
for n in find(find1(net, 'nets'), 'net'):
    nets[str(find1(n, 'name')[1])] = [(str(find1(x, 'ref')[1]), str(find1(x, 'pin')[1])) for x in find(n, 'node')]

board = pcbnew.BOARD()
board.SetCopperLayerCount(2)
ds = board.GetDesignSettings()

# ---- Edge.Cuts rounded rect
def seg(x1, y1, x2, y2):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
    s.SetStart(VECTOR2I(FromMM(x1), FromMM(y1))); s.SetEnd(VECTOR2I(FromMM(x2), FromMM(y2)))
    board.Add(s)


def arc(cx, cy, a0, a1):
    r = 3.0
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_ARC); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
    sx, sy = cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0))
    mx, my = cx + r * math.cos(math.radians((a0 + a1) / 2)), cy + r * math.sin(math.radians((a0 + a1) / 2))
    ex, ey = cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1))
    s.SetArcGeometry(VECTOR2I(FromMM(sx), FromMM(sy)), VECTOR2I(FromMM(mx), FromMM(my)), VECTOR2I(FromMM(ex), FromMM(ey)))
    board.Add(s)


r = 3.0
x0, y0, x1, y1 = OX, OY, OX + BW, OY + BH
seg(x0 + r, y0, x1 - r, y0); seg(x1, y0 + r, x1, y1 - r); seg(x1 - r, y1, x0 + r, y1); seg(x0, y1 - r, x0, y0 + r)
arc(x0 + r, y0 + r, 180, 270); arc(x1 - r, y0 + r, 270, 360); arc(x1 - r, y1 - r, 0, 90); arc(x0 + r, y1 - r, 90, 180)

# ---- nets
netobj = {}
for name in nets:
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    netobj[name] = ni
ref2net = {}
for name, nodes in nets.items():
    for ref, pin in nodes:
        ref2net[(ref, pin)] = name

# ---- placement (plan frame).  (cx, cy, rot, side) ; 'org' = offset of footprint origin from the stated centre (plan frame)
import design  # noqa
P = {
 'U1': (27.5, 45.2, 0), 'U2': (18.0, 17.0, 0), 'U3': (44.0, 19.0, 0), 'U4': (72.0, 19.0, 0),
 'J3': (89.0, 39.54, 90), 'J4': (89.0, 46.5, 90),
 'BZ1': (66.2, 37.0, 0), 'D1': (66.1, 56.0, 0),
 'J6': (82.73, 42.0, 90), 'J7': (3.5, 20.6, 0), 'J10': (3.5, 29.08, 0),
 'J8': (76.2, 57.0, 90), 'J9': (64.5, 61.5, 90),
 'J5': (21.6, 47.5, 0), 'R3': (74.92, 30.5, 0),
 'TP1': (23.66, 52.8, 0), 'TP2': (40.0, 40.5, 0),
 'H1': (3.5, 3.5, 0), 'H2': (90.5, 3.5, 0), 'H3': (3.5, 60.5, 0), 'H4': (90.5, 60.5, 0),
 # SMD under the Glyph (between socket rows)
 'R16': (18.6, 38.7, 270), 'R11a': (21.12, 38.7, 90), 'R11b': (23.2, 41.4, 90),
 'R7': (28.76, 38.7, 90), 'R6': (31.3, 38.7, 270),
 'R13': (26.2, 51.4, 90), 'R9': (28.74, 51.4, 270), 'R5': (33.8, 51.4, 90), 'R4': (36.36, 51.4, 90), 'R10': (38.9, 51.4, 270),
 'Q1': (28.5, 45.0, 0), 'R8': (25.6, 43.8, 90), 'D2': (34.0, 45.5, 0),
 'R1': (37.6, 45.0, 90), 'R2': (39.6, 41.0, 90), 'C1': (31.0, 41.0, 90), 'C2': (34.0, 41.0, 90),
 # decoupling
 'C4': (10.4, 27.0, 0), 'C6': (61.4, 29.6, 0), 'C5': (64.9, 58.4, 0), 'C3': (73.0, 33.0, 0),
 'R14': (9.6, 31.0, 0), 'R15': (13.6, 31.0, 0),
}
if os.path.exists(HW + '/scripts/place_override.json'):
    for k, v in json.load(open(HW + '/scripts/place_override.json')).items():
        P[k] = tuple(v)
BOTTOM = {'J5'}

fps = {}
for ref, c in comps.items():
    nick, name = c['fp'].split(':')
    lib = HW + '/lib/machine_ecg.pretty' if nick == 'machine_ecg' else '%s/%s.pretty' % (KFP, nick)
    fp = pcbnew.FootprintLoad(lib, name)
    if fp is None:
        raise SystemExit('cannot load ' + c['fp'])
    fp.SetFPID(pcbnew.LIB_ID(nick, name))
    fp.SetReference(ref)
    fp.SetValue(c['val'])
    if ref not in P:
        raise SystemExit('no placement for ' + ref)
    cx, cy, rot = P[ref]
    fp.SetPosition(V(cx, cy))
    fp.SetOrientationDegrees(rot)
    fp.SetPath(pcbnew.KIID_PATH('/' + c['uuid']))
    board.Add(fp)
    if ref in BOTTOM:
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    for pad in fp.Pads():
        key = (ref, pad.GetNumber())
        if key in ref2net:
            pad.SetNet(netobj[ref2net[key]])
    fps[ref] = fp
    if ref.startswith('H'):
        fp.Reference().SetVisible(False)
    # reference text style
    fp.Reference().SetTextSize(VECTOR2I(FromMM(0.8), FromMM(0.8)))
    fp.Reference().SetTextThickness(FromMM(0.12))
    fp.Value().SetVisible(False)

# ---- keep-outs
def poly(pts, name, tracks=True, vias=True, pour=True, fpr=False):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetLayerSet(pcbnew.LSET.AllCuMask())
    z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowZoneFills(pour)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(fpr)
    z.SetZoneName(name)
    ol = z.Outline(); ol.NewOutline()
    for (x, y) in pts:
        ol.Append(FromMM(x), FromMM(y))
    board.Add(z)
    return z


def rect(xa, ya, xb, yb):
    return [K(xa, ya), K(xb, ya), K(xb, yb), K(xa, yb)]


poly(rect(47.6, 32, 62, 64), 'K1_ANTENNA_KEEPOUT')
poly(rect(41, 32, 47.6, 64), 'K1_ANTENNA_PADZONE', tracks=False, vias=True, pour=True)
for i, (hx, hy) in enumerate([(3.5, 3.5), (90.5, 3.5), (3.5, 60.5), (90.5, 60.5)], 1):
    pts = [K(hx + 3.5 * math.cos(math.radians(a)), hy + 3.5 * math.sin(math.radians(a))) for a in range(0, 360, 15)]
    poly(pts, 'H%d_KEEPOUT' % i)

# ---- silkscreen
def text(s, px, py, size=1.0, layer=pcbnew.F_SilkS, ang=0, mirror=False, justify=None):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetLayer(layer)
    t.SetPosition(V(px, py))
    t.SetTextSize(VECTOR2I(FromMM(size), FromMM(size))); t.SetTextThickness(FromMM(0.15))
    t.SetTextAngleDegrees(ang)
    if mirror:
        t.SetMirrored(True)
    board.Add(t)


text('machine_ecg v1 - PCB Cupid HH4.0 - 2026', 47.0, 2.0, 1.1)
text('ANTENNA KEEP-OUT', 54.5, 60.5, 1.0)
text('CT: NEVER connect mains here - clamp only', 70.0, 25.0, 0.8)
text('J3 CT', 84.5, 43.0, 0.8, ang=0)
text('DS18B20', 84.0, 54.5, 0.8)
text('BTN', 84.0, 45.5, 0.8)
text('OLED GND 3V3 SCL SDA', 80.0, 54.5, 0.8)
text('MIC 3V3 SCK SD WS LR GND', 71.0, 64.0 - 0.4, 0.7)
text('I2C GND 3V3 SDA SCL', 9.0, 17.5, 0.8)
text('UART TX RX GND', 9.0, 26.5, 0.8)
text('U1 GLYPH S3 (USB at left)', 27.5, 33.2, 0.8)
text('LiPo + on pin 1 (bottom)', 27.5, 6.0, 0.9, layer=pcbnew.B_SilkS, mirror=True)

# ---- project file
pro = {
 "meta": {"filename": "machine_ecg.kicad_pro", "version": 3},
 "board": {"design_settings": {
    "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2, "copper_text_size_h": 1.5, "copper_text_size_v": 1.5, "copper_text_thickness": 0.3,
                 "silk_line_width": 0.12, "silk_text_size_h": 1.0, "silk_text_size_v": 1.0, "silk_text_thickness": 0.15, "other_line_width": 0.1, "fab_line_width": 0.1, "courtyard_line_width": 0.05},
    "rules": {"min_clearance": 0.2, "min_copper_edge_clearance": 0.5, "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25, "min_through_hole_diameter": 0.3,
              "min_track_width": 0.25, "min_via_annular_width": 0.1, "min_via_diameter": 0.5, "min_text_height": 0.8, "min_text_thickness": 0.12,
              "min_silk_clearance": 0.0, "min_resolved_spokes": 2, "min_microvia_diameter": 0.2, "min_microvia_drill": 0.1, "solder_mask_to_copper_clearance": 0.0, "min_connection": 0.0},
    "rule_severities": {}, "drc_exclusions": [], "track_widths": [0.0, 0.3, 0.6], "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}]}},
 "net_settings": {"classes": [
     {"name": "Default", "clearance": 0.2, "track_width": 0.3, "via_diameter": 0.6, "via_drill": 0.3, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2, "microvia_diameter": 0.3, "microvia_drill": 0.1, "wire_width": 6, "bus_width": 12, "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"},
     {"name": "Power", "clearance": 0.2, "track_width": 0.6, "via_diameter": 0.6, "via_drill": 0.3, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2, "microvia_diameter": 0.3, "microvia_drill": 0.1, "wire_width": 6, "bus_width": 12, "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)"}],
   "netclass_assignments": {"+3V3": "Power", "GND": "Power", "VBAT": "Power"}, "netclass_patterns": [], "meta": {"version": 3}},
 "sheets": [["7e3f5a10-0000-4000-8000-6d6563670001", "Root"]],
 "text_variables": {}
}
json.dump(pro, open(HW + '/pcb/machine_ecg.kicad_pro', 'w'), indent=2)
for t in ('fp-lib-table',):
    open(HW + '/pcb/fp-lib-table', 'w').write(open(HW + '/schematic/fp-lib-table').read())

board.Save(HW + '/pcb/stage1.kicad_pcb')

# ---- export pads for router (KiCad coordinates, mm)
pads = []
for ref, fp in fps.items():
    for p in fp.Pads():
        pos = p.GetPosition()
        sz = p.GetSize()
        ang = p.GetOrientationDegrees() % 360
        w, h = ToMM(sz.x), ToMM(sz.y)
        if abs(ang - 90) < 1 or abs(ang - 270) < 1:
            w, h = h, w
        shp = {pcbnew.PAD_SHAPE_CIRCLE: 'circle', pcbnew.PAD_SHAPE_RECT: 'rect', pcbnew.PAD_SHAPE_OVAL: 'oval', pcbnew.PAD_SHAPE_ROUNDRECT: 'rect'}.get(p.GetShape(), 'rect')
        npth = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
        tht = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
        drill = p.GetDrillSize()
        pads.append(dict(ref=ref, num=p.GetNumber(), net=p.GetNetname(), x=ToMM(pos.x), y=ToMM(pos.y), w=w, h=h, shape=shp,
                         layers=('FB' if tht else ('B' if p.IsOnLayer(pcbnew.B_Cu) else 'F')), npth=npth, drill=ToMM(drill.x)))
json.dump(dict(OX=OX, OY=OY, BW=BW, BH=BH, pads=pads), open(HW + '/pcb/pads.json', 'w'), indent=0)
print('stage1 ok', len(fps), 'footprints,', len(pads), 'pads')
