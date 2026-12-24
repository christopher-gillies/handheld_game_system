"""Generate the handheld game system PCB (KiCad 9).

Usage:  python3 pcb/generate_pcb.py
Writes pcb/handheld_game_system.kicad_pcb and .kicad_pro. The matching schematic
comes from pcb/generate_schematic.py; compare them with
    kicad-cli pcb drc --schematic-parity pcb/handheld_game_system.kicad_pcb

Based on PitchDetector/pcb/generate_pcb.py. The board is L-shaped: the batteries sit
in the notch, behind the screen. The ESP32-S3 board is on the back with its USB
ports at the bottom edge. The boost converter follows TI's layout example
(TPS61023 datasheet, figure 10-1). pcb/router.py finds the other tracks.

Coordinates are in mm, seen from the front, origin at the top-left corner, y down
(toward the player). case/generate_case.py uses the same ones.
"""
import json
import math
import os
import shutil
import tempfile
import uuid

import pcbnew

from router import Router

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "handheld_game_system.kicad_pcb")
FPLIB = "/usr/share/kicad/footprints/"

W, H = 90.0, 152.6
NOTCH = (66.5, 60.0)            # the notch takes the top left corner, down to here
WIDTHS = {"+5V": 0.8, "+3V3": 0.4, "GND": 0.4, "BAT+": 1.0, "VBAT": 0.8}
POWER = ("GND", "+5V", "+3V3")


def symbol_path(ref):
    """Link a footprint to its symbol: the same UUID as in generate_schematic.py."""
    return pcbnew.KIID_PATH("/" + str(uuid.uuid5(uuid.UUID("8b1f6c0e-52d7-4f39-a1c4-7e90d3b86a25"), "symbol/" + ref)))


def mm(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


board = pcbnew.BOARD()
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)

nets = {}


def net(name):
    """Board net for a circuit net. Named as KiCad names them from the
    schematic: "/AUDIO" for a net label on the sheet; power symbols and
    unconnected-(...) pins as they are."""
    if name not in POWER and not name.startswith("unconnected-("):
        name = "/" + name
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]


# ---------------------------------------------------------------- parts ---
def gpio(names):
    return ["GPIO" + n if n.isdigit() else n for n in names.split()]


ESP_L = gpio("3V3 EN 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V")            # antenna end first
ESP_R = gpio("TX RX 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 GND")
SCREEN = "VCC GND CS RESET DC SDI SCK LED SDO T_CLK T_CS T_DIN T_DO T_IRQ".split()
JOYSTICK = "GND +5V VRx VRy SW".split()
AMP = "LRC BCLK DIN GAIN SD GND VIN".split()

# Where the modules go: pin 1 of each
ESP_X, ESP_Y = 50.0, 102.64          # middle of the board, and its first pins; seen from the back 3V3 is on the left
SCREEN_X, SCREEN_Y = 88.0, 50.01     # VCC at the bottom, the module reaches to the left
AMP_X, AMP_Y = 32.0, 148.0           # LRC at the bottom, the module reaches to the left
STICK = (20.0, 90.0)                 # where the joystick's stick comes through
STICK_OFF = 1.5                      # the module's holes are centred this much lower than the stick


def pinmap(ref, names, netmap):
    """Pad number -> net. Unused pins get KiCad's own name for a pin with nothing connected."""
    return {str(i + 1): netmap.get(n, f"unconnected-({ref}-{n}-Pad{i + 1})") for i, n in enumerate(names)}


R = ("Resistor_SMD", "R_0805_2012Metric")
C = ("Capacitor_SMD", "C_0805_2012Metric")
PUSH = ("Button_Switch_SMD", "SW_SPST_PTS645", "C127509")


def header(ref, value, n, x, y, rot, pins, socket=""):
    kind = "Socket" if socket else "Header"
    return (ref, value, f"Connector_Pin{kind}_2.54mm", f"Pin{kind}_1x{n:02d}_P2.54mm_Vertical", socket, x, y, rot, pins)


def cv(x, y):
    """The converter is laid out as a block, then moved into place."""
    return round(x + 6.5, 3), round(y - 7.5, 3)


BUTTONS = {"SW3": ("A", 81.5, 85.5, 0), "SW4": ("B", 66.5, 92.0, 0), "SW5": ("START", 56.5, 128.0, 90),
           "SW6": ("SELECT", 43.5, 128.0, 90), "SW7": ("OPTION", 50.0, 109.0, 0)}

# (ref, value, lib, footprint, lcsc, x, y, rotation, {pad: net})
PARTS = [
    header("J1", "ESP32-S3 right 1x20", 20, ESP_X - 12.7, ESP_Y, 0, pinmap("J1", ESP_R, {
        "GPIO1": "BTN_START", "GPIO42": "BTN_A", "GPIO41": "BTN_B", "GPIO0": "BTN_OPTION",
        "GPIO48": "LRC", "GPIO47": "BCLK", "GPIO21": "DIN", "GND": "GND"})),
    header("J2", "ESP32-S3 left 1x20", 20, ESP_X + 12.7, ESP_Y, 0, pinmap("J2", ESP_L, {
        "3V3": "+3V3", "GPIO6": "JOY_X", "GPIO7": "JOY_Y", "GPIO15": "JOY_SW", "GPIO17": "BTN_SELECT",
        "GPIO46": "TFT_BL", "GPIO9": "TFT_SCK", "GPIO10": "TFT_MOSI", "GPIO11": "TFT_DC", "GPIO12": "TFT_RST",
        "GPIO13": "TFT_CS", "5V": "+5V"})),
    header("J3", "Screen 1x14 F", 14, SCREEN_X, SCREEN_Y, 180, pinmap("J3", SCREEN, {
        "VCC": "+5V", "GND": "GND", "CS": "TFT_CS", "RESET": "TFT_RST", "DC": "TFT_DC", "SDI": "TFT_MOSI",
        "SCK": "TFT_SCK", "LED": "TFT_BL"}), "C22373900"),
    header("J4", "Amp 1x7", 7, AMP_X, AMP_Y, 180, pinmap("J4", AMP, {
        "LRC": "LRC", "BCLK": "BCLK", "DIN": "DIN", "GND": "GND", "VIN": "+5V"})),
    header("J5", "Joystick 1x5 wires", 5, STICK[0] - 5.08, 119.0, 90, pinmap("J5", JOYSTICK, {
        "GND": "GND", "+5V": "+3V3", "VRx": "JOY_X", "VRy": "JOY_Y", "SW": "JOY_SW"})),
    ("J8", "Battery 3xAA 4.5V", "TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal",
     "C474881", 56.0, 67.6, 180, {"1": "BAT+", "2": "GND"}),
    ("SW2", "JS202011AQN", "Button_Switch_THT", "SW_CK_JS202011AQN_DPDT_Angled", "C221662", 78.5, 4.8, 180,
     {"1": "VBAT", "2": "EN", "3": "GND", **{n: f"unconnected-(SW2-Pad{n})" for n in "456"}}),
    *[(ref, name, PUSH[0], PUSH[1], PUSH[2], x, y, rot, {"1": "GND", "2": "BTN_" + name})
      for ref, (name, x, y, rot) in BUTTONS.items()],
    # Battery: reverse protection, then the boost converter
    ("Q1", "AO3401A", "Package_TO_SOT_SMD", "SOT-23", "C15127", *cv(70.0, 53.0), 0,
     {"1": "GND", "2": "VBAT", "3": "BAT+"}),
    ("C7", "22uF", *C, "C45783", *cv(66.4, 44.2), 180, {"1": "VBAT", "2": "GND"}),
    ("L1", "1uH", "Inductor_SMD", "L_Sunlord_SWPA4030S", "C42193", *cv(70.0, 48.0), 0, {"1": "VBAT", "2": "SW"}),
    ("U2", "TPS61023", "Package_TO_SOT_SMD", "SOT-563", "C919459", *cv(70.0, 43.0), 0,
     {"1": "FB", "2": "EN", "3": "VBAT", "4": "GND", "5": "SW", "6": "+5V"}),
    ("R4", "732k", *R, "C17816", *cv(69.2, 39.9), 270, {"1": "+5V", "2": "FB"}),
    ("R5", "100k", *R, "C96346", *cv(66.7, 39.9), 90, {"1": "FB", "2": "GND"}),
    ("C8", "22uF", *C, "C45783", *cv(73.6, 43.0), 270, {"1": "+5V", "2": "GND"}),
    ("C9", "22uF", *C, "C45783", *cv(76.0, 43.0), 270, {"1": "+5V", "2": "GND"}),
    ("C1", "100nF", *C, "C49678", 67.0, 149.6, 0, {"1": "+5V", "2": "GND"}),
    ("C2", "22uF", *C, "C45783", 67.0, 146.6, 0, {"1": "+5V", "2": "GND"}),
    ("C3", "22uF", *C, "C45783", 28.0, 128.4, 180, {"1": "+5V", "2": "GND"}),
    ("C4", "100nF", *C, "C49678", 18.6, 122.6, 180, {"1": "+3V3", "2": "GND"}),
]
REF_POS = {**{r: None for r in ("J1", "J2", "J3", "J4", "J5", "J8", *BUTTONS, "SW2")},
           "Q1": cv(72.4, 54.6), "C7": cv(63.8, 44.2), "L1": cv(73.6, 48), "U2": cv(66.6, 42.2), "R4": cv(69.2, 37.5),
           "R5": cv(66.7, 37.5), "C8": cv(73.6, 45.4), "C9": cv(76.0, 45.4), "C1": (70.2, 149.6), "C2": (70.2, 146.6),
           "C3": (24.8, 128.4), "C4": (15.4, 122.6)}
ON_BACK = {"J1", "J2"}
ANCHOR_PIN1 = {"J1", "J2", "J3", "J4", "J5", "J8", "SW2"}     # placed so that pad "1" lands exactly on (x, y)

footprints = {}
for ref, value, lib, name, lcsc, x, y, rot, padnets in PARTS:
    fp = pcbnew.FootprintLoad(FPLIB + lib + ".pretty", name)
    assert fp is not None, name
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetPath(symbol_path(ref))
    fp.SetSheetname("Root")
    fp.SetSheetfile("handheld_game_system.kicad_sch")
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetPosition(mm(x, y))
    if ref in ON_BACK:
        board.Add(fp)               # flipping needs to know the board
        fp.Flip(mm(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot + 180 if ref in ON_BACK else rot)
    if ref in ANCHOR_PIN1:
        p1 = next(p for p in fp.Pads() if p.GetNumber() == "1")
        d = p1.GetPosition() - fp.GetPosition()
        fp.SetPosition(mm(x, y) - d)
    fp.SetField("LCSC", lcsc)
    fp.GetFieldByName("LCSC").SetVisible(False)
    fp.Reference().SetTextSize(mm(0.8, 0.8))
    fp.Reference().SetTextThickness(pcbnew.FromMM(0.12))
    if ref in REF_POS:
        if REF_POS[ref] is None:
            fp.Reference().SetVisible(False)
        else:
            fp.Reference().SetPosition(mm(*REF_POS[ref]))
            fp.Reference().SetTextAngleDegrees(0)
    for p in fp.Pads():
        if p.GetNumber() in padnets:
            p.SetNet(net(padnets[p.GetNumber()]))
    if ref not in ON_BACK:
        board.Add(fp)
    footprints[ref] = fp


def pad_xy(ref, num):
    p = next(p for p in footprints[ref].Pads() if p.GetNumber() == str(num))
    v = p.GetPosition()
    return round(pcbnew.ToMM(v.x), 2), round(pcbnew.ToMM(v.y), 2)


for _ref, _num, _want in (("J1", 20, (37.3, 150.9)), ("J2", 20, (62.7, 150.9)), ("J3", 14, (88.0, 16.99)),
                          ("J4", 7, (32.0, 132.76)), ("J5", 5, (25.08, 119.0))):
    assert pad_xy(_ref, _num) == _want, (_ref, pad_xy(_ref, _num))


# ------------------------------------------------------------- outline ---
def shape(kind, layer, width):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(kind)
    s.SetLayer(layer)
    s.SetWidth(pcbnew.FromMM(width))
    return s


def seg(x1, y1, x2, y2, layer=pcbnew.Edge_Cuts, width=0.1):
    s = shape(pcbnew.SHAPE_T_SEGMENT, layer, width)
    s.SetStart(mm(x1, y1))
    s.SetEnd(mm(x2, y2))
    board.Add(s)


def outline(corners):
    """Board edge through (x, y, radius) corners, in order."""
    n, ends = len(corners), []
    for i, (x, y, r) in enumerate(corners):
        (px, py, _), (qx, qy, _) = corners[i - 1], corners[(i + 1) % n]
        a, b = math.dist((x, y), (px, py)), math.dist((x, y), (qx, qy))
        p, q = (x + (px - x) * r / a, y + (py - y) * r / a), (x + (qx - x) * r / b, y + (qy - y) * r / b)
        ends.append((p, q))
        if r:
            k = r * (1 - math.sqrt(.5))
            u = ((px - x) / a + (qx - x) / b, (py - y) / a + (qy - y) / b)
            arc = shape(pcbnew.SHAPE_T_ARC, pcbnew.Edge_Cuts, 0.1)
            arc.SetArcGeometry(mm(*p), mm(x + u[0] * k, y + u[1] * k), mm(*q))
            board.Add(arc)
    for i in range(n):
        if math.dist(ends[i - 1][1], ends[i][0]) > 1e-6:
            seg(*ends[i - 1][1], *ends[i][0])


outline([(NOTCH[0], 0, 1.5), (W, 0, 3), (W, H, 12.5), (0, H, 3), (0, NOTCH[1], 3), (*NOTCH, 1.0)])
# Opening under the joystick module, for the pins that stick out below it: a cross, so its screws have board around them
sx, sy = STICK
wide, tall = (sx - 13.5, sy - 7.7, sx + 13.5, sy + 7.7), (sx - 6.8, sy - 11.5, sx + 6.8, sy + 19.5)
outline([(tall[0], tall[1], 1), (tall[2], tall[1], 1), (tall[2], wide[1], .5), (wide[2], wide[1], 1), (wide[2], wide[3], 1),
         (tall[2], wide[3], .5), (tall[2], tall[3], 1), (tall[0], tall[3], 1), (tall[0], wide[3], .5), (wide[0], wide[3], 1),
         (wide[0], wide[1], 1), (tall[0], wide[1], .5)])
# The module's four M3 screws, in slots so that the stick can be centred
SLOTS = [(sx + a * 10.15, sy + STICK_OFF + b * 13.35) for a in (-1, 1) for b in (-1, 1)]
SLOT = 1.5                      # it can move this far either way
for x, y in SLOTS:
    outline([(x - 1.65, y - SLOT - 1.65, 1.649), (x + 1.65, y - SLOT - 1.65, 1.649),
             (x + 1.65, y + SLOT + 1.65, 1.649), (x - 1.65, y + SLOT + 1.65, 1.649)])

HOLES = [(86.5, 3.7), (3.5, 64.0), (86.5, 66.0), (3.5, 149.1), (83.6, 146.4), (4.0, 116.0)]
for i, (x, y) in enumerate(HOLES):
    fp = pcbnew.FootprintLoad(FPLIB + "MountingHole.pretty", "MountingHole_3.2mm_M3")
    fp.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_3.2mm_M3"))
    fp.SetBoardOnly(True)       # not in the schematic
    fp.SetReference(f"H{i + 1}")
    fp.SetPosition(mm(x, y))
    fp.Reference().SetVisible(False)
    board.Add(fp)

# -------------------------------------------------------------- tracks ---
F, B = pcbnew.F_Cu, pcbnew.B_Cu
router = Router(W, H)
for x, y in HOLES:
    router.keepout.append((x - 1.6, y - 1.6, x + 1.6, y + 1.6, 1.6))   # leave room for a screw head

router.keepout += [(-1, -1, *NOTCH, 0.5), (*wide, 0.5), (*tall, 0.5)]
router.keepout += [(x - 1.65, y - SLOT - 1.65, x + 1.65, y + SLOT + 1.65, 1.0) for x, y in SLOTS]   # the screws' nuts
ANTENNA = (ESP_X - 10, 92.5, ESP_X + 10, 102.0)      # no copper near the ESP32's antenna
router.keepout.append((*ANTENNA, 0.0))
router.keepout.append((W - 4, H - 4, W + 1, H + 1, 0.5))        # the rounded corner

pad_index = {}                  # (ref, pad) -> its place in the router's list for the net
nc = 0
for ref, fp in footprints.items():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        box = tuple(pcbnew.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
        layer = 0 if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD else None
        name = p.GetNetname()
        if not name:
            nc += 1
            name = f"none{nc}"
        pad_index.setdefault((ref, p.GetNumber()), len(router.pads.get(name, [])))
        router.add_pad(name, layer, box)


def board_net(name):
    return name if name in POWER else "/" + name


def track(points, name, width, layer=F):
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(mm(x1, y1))
        t.SetEnd(mm(x2, y2))
        t.SetWidth(pcbnew.FromMM(width))
        t.SetLayer(layer)
        t.SetNet(net(name))
        board.Add(t)


def via(x, y, name, size=0.8, drill=0.4):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(mm(x, y))
    v.SetDrill(pcbnew.FromMM(drill))
    v.SetWidth(F, pcbnew.FromMM(size))
    v.SetNet(net(name))
    board.Add(v)


def fixed(points, name, width):
    """A hand-placed track, which the router then works around."""
    track(points, name, width)
    for p, q in zip(points, points[1:]):
        router.add_line(board_net(name), 0, *p, *q, width)


def zone(points, name, layer, clearance, priority=0, solid=False):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net(name))
    z.SetLocalClearance(pcbnew.FromMM(clearance))
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetAssignedPriority(priority)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
    o = z.Outline()
    o.NewOutline()
    for x, y in points:
        o.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(z)


# The converter's fast, high-current paths, kept short and wide.
P = pad_xy
fixed([P("U2", 5), cv(70.0, 43.0), cv(70.0, 44.5), cv(71.5, 46.0), P("L1", 2)], "SW", 0.3)
fixed([P("U2", 3), cv(68.5, 43.5), cv(68.5, 48.0)], "VBAT", 0.35)
fixed([P("U2", 2), cv(67.8, 43.0)], "EN", 0.25)
fixed([P("U2", 1), cv(69.2, 42.4), P("R4", 2)], "FB", 0.25)
fixed([P("U2", 4), cv(72.6, 43.5), P("C8", 2), P("C9", 2)], "GND", 0.35)
fixed([P("Q1", 2), (cv(67.4, 0)[0], P("Q1", 2)[1]), cv(67.4, 49.0), P("L1", 1)], "VBAT", 0.8)
fixed([P("Q1", 3), cv(73.0, 53.0)], "BAT+", 0.8)
for x1, y1, x2, y2, name in [(70.4, 38.2, 77.2, 42.62, "+5V"), (68.3, 38.2, 71.0, 39.6, "+5V"),
                             (66.8, 43.9, 69.0, 49.8, "VBAT")]:
    (x1, y1), (x2, y2) = cv(x1, y1), cv(x2, y2)
    zone([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], name, F, 0.2, priority=2, solid=True)
    router.copper.append((board_net(name), 0, x1, y1, x2, y2, 0.0))
GND_VIAS = [(72.4, 45.0), (73.6, 46.0), (75.2, 46.0), (64.4, 45.6), (64.4, 43.0)]
for x, y in (cv(*v) for v in GND_VIAS):
    via(x, y, "GND")
    router.copper.append(("GND", None, x, y, x, y, 0.4))

router.add_pad("/EN", 0, (*cv(67.7, 42.9), *cv(67.9, 43.1)))        # carry on from the end of that track
router.add_pad("/BAT+", 0, (*cv(72.9, 52.9), *cv(73.1, 53.1)))
joined = {"/BAT+": [[pad_index["Q1", "3"], len(router.pads["/BAT+"]) - 1]],
          "/EN": [[pad_index["U2", "2"], len(router.pads["/EN"]) - 1]],
          "/FB": [[pad_index["U2", "1"], pad_index["R4", "2"]]],
          "/SW": [[pad_index["U2", "5"], pad_index["L1", "2"]]],
          "/VBAT": [[pad_index[p] for p in (("U2", "3"), ("L1", "1"), ("C7", "1"), ("Q1", "2"))]],
          "+5V": [[pad_index[p] for p in (("U2", "6"), ("R4", "1"), ("C8", "1"), ("C9", "1"))]],
          "GND": [[pad_index[p] for p in (("U2", "4"), ("C8", "2"), ("C9", "2"))]]}
ORDER = ["FB", "EN", "BAT+", "VBAT", "TFT_CS", "TFT_RST", "TFT_DC", "TFT_MOSI", "TFT_SCK", "TFT_BL", "LRC", "BCLK", "DIN",
         "JOY_X", "JOY_Y", "JOY_SW", "BTN_A", "BTN_B", "BTN_START", "BTN_SELECT", "BTN_OPTION", "+3V3", "+5V", "GND"]
tracks, vias = router.route([board_net(n) for n in ORDER],
                            lambda n: WIDTHS.get(n.lstrip("/"), 0.25), joined,
                            avoid={(board_net(n), pad_index["U2", p]) for n, p in
                                   (("FB", "1"), ("EN", "2"), ("VBAT", "3"), ("GND", "4"), ("SW", "5"), ("+5V", "6"))} |
                                  {("/BAT+", pad_index["Q1", "3"])})
for name, layer, x1, y1, x2, y2, w in tracks:
    track([(x1, y1), (x2, y2)], name.lstrip("/"), w, (F, B)[layer])
for name, x, y in vias:
    via(x, y, name.lstrip("/"))
print(f"routed {len(ORDER)} nets: {len(tracks)} tracks, {len(vias)} vias")

# ------------------------------------------------------- ground pours ---
for layer in (F, B):
    zone([(0, 0), (W, 0), (W, H), (0, H)], "GND", layer, 0.25)
keep = pcbnew.ZONE(board)         # and none under the antenna
keep.SetIsRuleArea(True)
keep.SetDoNotAllowTracks(True)
keep.SetDoNotAllowVias(True)
keep.SetDoNotAllowCopperPour(True)
keep.SetDoNotAllowPads(False)
keep.SetDoNotAllowFootprints(False)
keep.SetLayerSet(pcbnew.LSET.AllCuMask(2))
keep.SetZoneName("ESP32 antenna")
o = keep.Outline()
o.NewOutline()
for x, y in ((0, 1), (2, 1), (2, 3), (0, 3)):
    o.Append(pcbnew.FromMM(ANTENNA[x]), pcbnew.FromMM(ANTENNA[y]))
board.Add(keep)
# Vias that tie the two pours together, wherever there is room
_m, room = router.blocked("GND", 0.4)
n = 0
for i in range(4, int(W), 9):
    for j in range(4, int(H), 9):
        a, b = round(i / 0.2), round(j / 0.2)
        if not room[a, b]:
            via(i, j, "GND")
            n += 1
print(f"{n} ground vias")


# ------------------------------------------------------------- silkscreen ---
def text(s, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(mm(x, y))
    t.SetLayer(layer)
    t.SetTextSize(mm(size, size))
    t.SetTextThickness(pcbnew.FromMM(size * 0.15))
    t.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    board.Add(t)


def box(x1, y1, x2, y2, layer=pcbnew.F_SilkS):
    for p, q in [((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))]:
        seg(*p, *q, layer=layer, width=0.15)


# Module outlines and pin names, so it's obvious which way each one goes in
BS = pcbnew.B_SilkS
for p, q in (((-14.5, 152.2), (-14.5, 100.9)), ((-14.5, 100.9), (14.5, 100.9)), ((14.5, 100.9), (14.5, 152.2)),
             ((-9, 100.9), (-9, 95)), ((-9, 95), (9, 95)), ((9, 95), (9, 100.9))):   # the board's edge is its fourth side
    seg(ESP_X + p[0], p[1], ESP_X + q[0], q[1], layer=BS, width=0.15)
text("ESP32-S3", ESP_X, 107.5, 1.8, BS)
text("parts facing you", ESP_X, 110.5, 1.1, BS)
text("USB at this edge", ESP_X, 146, 1.1, BS)
for names, x, k in ((ESP_L, ESP_X + 12.7, 1), (ESP_R, ESP_X - 12.7, -1)):
    for i, n in enumerate(names):
        text(n.replace("GPIO", ""), x + k * 3.3, ESP_Y + i * 2.54, 0.8, BS)
text("Handheld game system", 28, 69.5, 2.0, BS)
text("ESP32-S3, for use with NES emulator", 28, 73, 1.1, BS)
text("3 x AA (4.5 V) or USB, not both", 72, 74, 1.0, BS, 0)
for i, n in enumerate(SCREEN):
    text(n, SCREEN_X - 3.2, SCREEN_Y - i * 2.54, 0.8)
text("SCREEN PLUGS IN HERE", 82.0, 21.5, 0.9, rot=90)
for i, n in enumerate(AMP):
    text(n, AMP_X - 3.0, AMP_Y - i * 2.54, 0.8)
box(AMP_X - 18.3, AMP_Y - 17.0, AMP_X + 1.7, AMP_Y + 1.7)
text("AMP", 21.0, 138, 1.5)
text("speaker wires", 19.6, 140.6, 0.8)
text("go in its terminal", 19.6, 142.0, 0.8)
top, bottom = sy + STICK_OFF - 17, sy + STICK_OFF + 17
seg(sx - 13, top, sx + 13, top, layer=pcbnew.F_SilkS, width=0.15)
for k in (-1, 1):               # the rest of the outline, where the opening leaves board to print on
    for p, q in (((13, top), (13, wide[1] - 0.6)), ((13, wide[3] + 0.6), (13, bottom)), ((13, bottom), (7.4, bottom))):
        seg(sx + k * p[0], p[1], sx + k * q[0], q[1], layer=pcbnew.F_SilkS, width=0.15)
text("JOYSTICK", sx, sy - 13.2, 1.2)
for i, n in enumerate(JOYSTICK):
    text(n, sx - 5.08 + i * 2.54, 116.6, 0.8)
text("5 wires", 30.4, 119, 0.9)
text("+", P("J8", 1)[0], 75.2, 1.5)
text("-", P("J8", 2)[0], 75.2, 1.5)
text("3 x AA", 53.5, 77.2, 1.0)
for ref, (name, x, y, rot) in BUTTONS.items():
    text(name, x, y + (6.4 if rot else 4.4), 1.0)
text("ON", 82.0, 9.8, 0.9)
text("OFF", 69.8, 9.8, 0.9)
text("SPEAKER", 81, 121, 1.2)
text("in the case, above here", 78, 123, 0.8)
text("Handheld game system", 54, 83, 1.2)

# Board rules for KiCad's checks: what JLCPCB can make, with some margin.
pro = OUT.replace(".kicad_pcb", ".kicad_pro")
with open(pro) as fh:
    p = json.load(fh)
p["board"]["design_settings"]["rules"].update(
    min_clearance=0.13, min_track_width=0.2, min_through_hole_diameter=0.3,
    min_via_diameter=0.5, min_copper_edge_clearance=0.3, min_hole_to_hole=0.25,
    min_resolved_spokes=1)
p["net_settings"]["classes"][0].update(clearance=0.15, track_width=0.25, via_diameter=0.8, via_drill=0.4)
with open(pro, "w") as fh:
    json.dump(p, fh, indent=2)
    fh.write("\n")

# Save, then reload to fill the ground pours (filling a board built in memory crashes
# pcbnew). This happens in a temporary folder, so that stopping early can't leave a
# board without its ground pours in place of the finished one.
work = tempfile.TemporaryDirectory()
DRAFT = os.path.join(work.name, os.path.basename(OUT))
pcbnew.SaveBoard(DRAFT, board)
shutil.copy(pro, work.name)     # the board rules
filled = pcbnew.LoadBoard(DRAFT)
pcbnew.ZONE_FILLER(filled).Fill(filled.Zones())


def join_patches(b):
    """Tracks can cut the ground pour into patches. Find patches that are not joined to the
    rest, and put a via where one lies over (or under) another. Returns how many it added."""
    patches = []
    for z in b.Zones():
        if z.GetNetname() == "GND":
            layer = z.GetLayer()
            poly = z.GetFilledPolysList(layer)
            for i in range(poly.OutlineCount()):
                one = pcbnew.SHAPE_POLY_SET(poly.Outline(i))
                for k in range(poly.HoleCount(i)):
                    one.AddHole(poly.Hole(i, k), 0)
                patches.append((layer, one))
    parent = list(range(len(patches)))

    def top(i):
        while parent[i] != i:
            i = parent[i]
        return i

    def touching(point, reach):
        return [i for i, (_layer, poly) in enumerate(patches)
                if poly.Collide(point, pcbnew.FromMM(reach))]

    ground = [(t.GetPosition(), 0.42) for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
    ground += [(q.GetPosition(), 0.87) for q in b.GetPads()
               if q.GetNetname() == "GND" and q.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    for point, reach in ground:
        on = touching(point, reach)
        for i in on[1:]:
            parent[top(i)] = top(on[0])
    added = 0
    for a, c in zip(*(~room).nonzero()):
        point = mm(float(a) * 0.2, float(c) * 0.2)
        on = [i for i, (_layer, poly) in enumerate(patches) if poly.Contains(point)]
        if len(on) == 2 and top(on[0]) != top(on[1]):
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(point)
            v.SetDrill(pcbnew.FromMM(0.4))
            v.SetWidth(F, pcbnew.FromMM(0.8))
            v.SetNet(b.FindNet("GND"))
            b.Add(v)
            parent[top(on[0])] = top(on[1])
            added += 1
    return added


n = join_patches(filled)
if n:
    pcbnew.ZONE_FILLER(filled).Fill(filled.Zones())
print(f"{n} more vias to join patches of ground")
pcbnew.SaveBoard(DRAFT, filled)
shutil.copy(DRAFT, OUT)

print("wrote", OUT)
