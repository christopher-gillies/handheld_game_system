"""Generate the handheld game system schematic (KiCad 9).

Usage:  python3 pcb/generate_schematic.py
Writes pcb/handheld_game_system.kicad_sch, plus the project's own symbols
(handheld_game_system.kicad_sym) and sym-lib-table.

Based on PitchDetector/pcb/generate_schematic.py. The modules are drawn as
they are seen from above. Before writing, the script traces its own wires and
checks that they join exactly the pins listed in NETS, and nothing else.

Coordinates are in mm, y down, on KiCad's 1.27 mm grid.
"""
import copy
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kicad_sch import (G, Q, dump, effects, find, key, lib_symbol, on_segment,  # noqa: E402
                       pins_of, place, stroke)

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = "handheld_game_system"
OUT = os.path.join(HERE, PROJECT + ".kicad_sch")
LIB_OUT = os.path.join(HERE, PROJECT + ".kicad_sym")
NS = uuid.UUID("8b1f6c0e-52d7-4f39-a1c4-7e90d3b86a25")


def uid(*parts):
    """Stable UUIDs, so regenerating gives the same file."""
    return str(uuid.uuid5(NS, "/".join(parts)))


def symbol_uuid(ref):
    """The PCB footprint for `ref` points at this (see generate_pcb.py)."""
    return uid("symbol", ref)


ROOT_UUID = uid("root")


def row_symbol(name, pins, side, descr):
    """One socket row: pins named after the module's, on the left or right
    side, pin 1 at the top. Two of these side by side make the module."""
    n = len(pins)
    sign = -1 if side == "left" else 1
    x0, x1 = (-1.27, 10.16) if side == "left" else (-10.16, 1.27)
    body = [["rectangle", ["start", x0, 1.27], ["end", x1, -(n - 1) * G - 1.27],
             ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]]
    pin_items = [
        ["pin", "passive", "line", ["at", sign * 5.08, -i * G, 0 if side == "left" else 180],
         ["length", 3.81],
         ["name", Q(p), ["effects", ["font", ["size", 1.27, 1.27]]]],
         ["number", Q(str(i + 1)), ["effects", ["font", ["size", 1.27, 1.27]]]]]
        for i, p in enumerate(pins)]

    def prop(k, v, x, y, hide=False):
        eff = ["effects", ["font", ["size", 1.27, 1.27]],
               ["justify", "left" if side == "left" else "right"]]
        if hide:
            eff.append(["hide", "yes"])
        return ["property", Q(k), Q(v), ["at", x, y, 0], eff]

    edge = x0 if side == "left" else x1
    return ["symbol", Q(name), ["pin_names", ["offset", 1.016]],
            ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            prop("Reference", "J", edge, 2.54), prop("Value", name, edge, -n * G - 0.635),
            prop("Footprint", "", 0, 0, True), prop("Datasheet", "", 0, 0, True),
            prop("Description", descr, 0, 0, True),
            ["symbol", Q(name + "_0_1")] + body,
            ["symbol", Q(name + "_1_1")] + pin_items,
            ["embedded_fonts", "no"]]


# Pin orders, top to bottom.
# Freenove ESP32-S3 WROOM: Freenove's ESP32S3_Pinout.png, antenna end first.
ESP_L = ["3V3", "EN", "4", "5", "6", "7", "15", "16", "17", "18", "8", "3", "46", "9",
         "10", "11", "12", "13", "14", "5V"]
ESP_R = ["TX", "RX", "1", "2", "42", "41", "40", "39", "38", "37", "36", "35", "0", "45",
         "48", "47", "21", "20", "19", "GND"]
# 2.8" ILI9341 module: lcdwiki.com, MSP2807
SCREEN = ["VCC", "GND", "CS", "RESET", "DC", "SDI", "SCK", "LED", "SDO",
          "T_CLK", "T_CS", "T_DIN", "T_DO", "T_IRQ"]
JOYSTICK = ["GND", "+5V", "VRx", "VRy", "SW"]
AMP_MODULE = "LRC BCLK DIN GAIN SD GND VIN".split()
POWER_SWITCH = ["ON", "COMMON", "OFF", "4", "5", "6"]


def boost_symbol():
    """TPS61023 (TI SLVSF14B): VIN, EN, GND on the left; SW, VOUT, FB on the right."""
    s = row_symbol("TPS61023", ["FB", "EN", "VIN", "GND", "SW", "VOUT"], "left",
                   "Boost converter, SOT-563")
    body, pins = find(s, "symbol")
    body[2] = ["rectangle", ["start", -8.89, 2.54], ["end", 8.89, -12.7],
               ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]
    where = {"VIN": (-1, 0), "EN": (-1, -5.08), "GND": (-1, -10.16),
             "SW": (1, 0), "VOUT": (1, -5.08), "FB": (1, -10.16)}
    for p in find(pins, "pin"):
        d, y = where[find(p, "name")[0][1]]
        find(p, "at")[0][1:] = [d * 12.7, y, 0 if d < 0 else 180]
    return s


def numbered_by_position(sym):
    """GPIO names look like pin numbers, so show them as GPIOn."""
    for sub in find(sym, "symbol"):
        for p in find(sub, "pin"):
            n = find(p, "name")[0]
            if n[1].isdigit():
                n[1] = Q("GPIO" + n[1])
    return sym


OWN = {
    "ESP_Left": numbered_by_position(row_symbol("ESP_Left", ESP_L, "left", "Freenove ESP32-S3 WROOM, 3V3 row (socket), antenna end first")),
    "ESP_Right": numbered_by_position(row_symbol("ESP_Right", ESP_R, "right", "Freenove ESP32-S3 WROOM, TX row (socket), antenna end first")),
    "Screen": row_symbol("Screen", SCREEN, "right", "2.8 inch SPI screen, ILI9341, 240x320 (socket)"),
    "Joystick": row_symbol("Joystick", JOYSTICK, "right", "Thumb joystick module (socket)"),
    "Amp": row_symbol("Amp", AMP_MODULE, "left", "MAX98357A I2S amplifier module (socket)"),
    "Power_Switch": row_symbol("Power_Switch", POWER_SWITCH, "right", "C&K JS202011AQN slide switch, one half used"),
    "TPS61023": boost_symbol(),
}


def get_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib == PROJECT:
        s = copy.deepcopy(OWN[name])
        s[1] = Q(lib_id)
        return s
    return lib_symbol(lib_id)


# --------------------------------------------------------------- parts ---
# ref: (lib_id, value, footprint, LCSC, (x, y), rotation, mirror,
#       {field: centre of its text relative to (x, y), or None to hide it})
SOCKET = "Connector_PinSocket_2.54mm:PinSocket_1x%02d_P2.54mm_Vertical"
R0805, C0805 = "Resistor_SMD:R_0805_2012Metric", "Capacitor_SMD:C_0805_2012Metric"
EX, EY = 157.48, 81.28               # J2 (3V3 row); J1 sits beside it
AX, AY = 243.84, 116.84              # amp
SX, SY = 111.76, 129.54              # screen, upside down: its pins line up with the ESP32's
UP = {"Reference": (3.81, -1.27), "Value": (5.08, 1.27)}

# Buttons, top to bottom: ref, name on the case, ESP32 row, GPIO. GPIO 0 is also the ESP32 board's BOOT button.
BUTTONS = [("SW3", "A", "J1", "42"), ("SW4", "B", "J1", "41"), ("SW5", "START", "J1", "1"),
           ("SW6", "SELECT", "J2", "17"), ("SW7", "OPTION", "J1", "0")]

PARTS = {
    "J2": ("handheld_game_system:ESP_Left", "ESP32-S3 left 1x20 F", SOCKET % 20, "",
           (EX, EY), 0, None, {"Reference": (1.27, -2.54), "Value": None}),
    "J1": ("handheld_game_system:ESP_Right", "ESP32-S3 right 1x20 F", SOCKET % 20, "",
           (EX + 20.32, EY), 0, None, {"Reference": (-1.27, -2.54), "Value": None}),
    "J3": ("handheld_game_system:Screen", "Screen 1x14 F", SOCKET % 14, "",
           (SX, SY), 0, "x", {"Reference": (-1.27, 2.54), "Value": None}),
    "J5": ("handheld_game_system:Joystick", "Joystick 1x5 F", SOCKET % 5, "",
           (40.64, EY + 2 * G), 0, None, {"Reference": (-1.27, -2.54), "Value": None}),
    "J4": ("handheld_game_system:Amp", "Amp 1x7 F", SOCKET % 7, "C22373893",
           (AX, AY), 0, None, {"Reference": (1.27, -2.54), "Value": None}),
    "J6": ("Connector_Generic:Conn_01x02", "From amp 1x2 F", SOCKET % 2, "C22373888",
           (246.38, 96.52), 0, "y", {"Reference": (0, -2.54), "Value": (0, 5.08)}),
    "J7": ("Connector_Generic:Conn_01x02", "Speaker (JST PH)",
           "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "C131337",
           (269.24, 96.52), 0, None, {"Reference": (0, -2.54), "Value": (-2.54, 5.08)}),
    "C1": ("Device:C", "100nF", C0805, "C49678", (195.58, 147.32), 0, None, UP),
    "C2": ("Device:C", "22uF", C0805, "C45783", (215.9, 147.32), 0, None, UP),
    "C3": ("Device:C", "22uF", C0805, "C45783", (246.38, 147.32), 0, None, UP),
    "C4": ("Device:C", "100nF", C0805, "C49678", (264.16, 147.32), 0, None, UP),
    # Battery: reverse protection, switch, boost to 5 V (as on the PitchDetector board)
    "J8": ("Connector:Screw_Terminal_01x02", "Battery 3xAA 4.5V",
           "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal",
           "C474881", (25.4, 38.1), 0, "y", {"Reference": (0, -3.81), "Value": (3.81, 6.35)}),
    "Q1": ("Transistor_FET:AO3401A", "AO3401A", "Package_TO_SOT_SMD:SOT-23", "C15127",
           (45.72, 40.64), 90, None, {"Reference": (-5.08, 3.81), "Value": (-6.35, 6.35)}),
    "C7": ("Device:C", "22uF", C0805, "C45783", (58.42, 41.91), 0, None, UP),
    "SW2": ("handheld_game_system:Power_Switch", "JS202011AQN",
            "Button_Switch_THT:SW_CK_JS202011AQN_DPDT_Angled", "C221662",
            (73.66, 48.26), 0, None, {"Reference": (-1.27, -2.54), "Value": (-3.81, 16.51)}),
    "L1": ("Device:L", "1uH", "Inductor_SMD:L_Sunlord_SWPA4030S", "C42193",
           (101.6, 38.1), 90, None, {"Reference": (0, -2.54), "Value": (0, 1.905)}),
    "U2": ("handheld_game_system:TPS61023", "TPS61023", "Package_TO_SOT_SMD:SOT-563", "C919459",
           (101.6, 45.72), 0, None, {"Reference": (-6.35, 15.24), "Value": (3.81, 15.24)}),
    "R4": ("Device:R", "732k", R0805, "C17816", (129.54, 54.61), 0, None, UP),
    "R5": ("Device:R", "100k", R0805, "C96346", (129.54, 62.23), 0, None, UP),
    "C8": ("Device:C", "22uF", C0805, "C45783", (144.78, 54.61), 0, None, UP),
    "C9": ("Device:C", "22uF", C0805, "C45783", (157.48, 54.61), 0, None, UP),
}
for _i, (_ref, _name, _row, _g) in enumerate(BUTTONS):
    PARTS[_ref] = ("Switch:SW_Push", _name, "Button_Switch_SMD:SW_SPST_PTS645", "C127509",
                   (55.88, 106.68 + 10.16 * _i), 0, None, {"Reference": (0, -3.81), "Value": (0, 2.54)})

# Which pins share a net (the circuit). Pins by symbol pin name or number.
NETS = {
    "JOY_X": [("J5", "VRx"), ("J2", "GPIO6")],
    "JOY_Y": [("J5", "VRy"), ("J2", "GPIO7")],
    "JOY_SW": [("J5", "SW"), ("J2", "GPIO15")],
    "TFT_CS": [("J3", "CS"), ("J2", "GPIO13")],
    "TFT_RST": [("J3", "RESET"), ("J2", "GPIO12")],
    "TFT_DC": [("J3", "DC"), ("J2", "GPIO11")],
    "TFT_MOSI": [("J3", "SDI"), ("J2", "GPIO10")],
    "TFT_SCK": [("J3", "SCK"), ("J2", "GPIO9")],
    "TFT_BL": [("J3", "LED"), ("J2", "GPIO46")],
    "LRC": [("J1", "GPIO48"), ("J4", "LRC")],
    "BCLK": [("J1", "GPIO47"), ("J4", "BCLK")],
    "DIN": [("J1", "GPIO21"), ("J4", "DIN")],
    "SPK1": [("J6", "1"), ("J7", "1")],
    "SPK2": [("J6", "2"), ("J7", "2")],
    "BAT+": [("J8", "1"), ("Q1", "D")],
    "VBAT": [("Q1", "S"), ("C7", "1"), ("SW2", "ON"), ("L1", "1"), ("U2", "VIN")],
    "EN": [("SW2", "COMMON"), ("U2", "EN")],
    "SW": [("L1", "2"), ("U2", "SW")],
    "FB": [("U2", "FB"), ("R4", "2"), ("R5", "1")],
    "+5V": [("U2", "VOUT"), ("R4", "1"), ("C8", "1"), ("C9", "1"), ("J2", "5V"), ("J3", "VCC"),
            ("J4", "VIN"), ("C1", "1"), ("C2", "1"), ("C3", "1")],
    "+3V3": [("J2", "3V3"), ("J5", "+5V"), ("C4", "1")],
    "GND": [("J1", "GND"), ("J3", "GND"), ("J4", "GND"), ("J5", "GND"), ("J8", "2"), ("Q1", "G"),
            ("C7", "2"), ("SW2", "OFF"), ("U2", "GND"), ("R5", "2"), ("C8", "2"), ("C9", "2"),
            ("C1", "2"), ("C2", "2"), ("C3", "2"), ("C4", "2")],
}
for _ref, _name, _row, _g in BUTTONS:
    NETS["BTN_" + _name] = [(_ref, "2"), (_row, "GPIO" + _g)]
    NETS["GND"].append((_ref, "1"))

# ------------------------------------------------- pin positions on the sheet
syms = {ref: get_symbol(p[0]) for ref, p in PARTS.items()}
pinpos = {}        # (ref, number) -> (x, y)
pin_number = {}    # ref -> {name or number -> number}
for ref, (lib_id, _v, _f, _l, (x, y), rot, mir, _fl) in PARTS.items():
    pins = pins_of(syms[ref])
    names = [p["name"] for p in pins]
    pin_number[ref] = {p["number"]: p["number"] for p in pins}
    pin_number[ref].update({p["name"]: p["number"] for p in pins if names.count(p["name"]) == 1})
    for p in pins:
        dx, dy = place(p["x"], p["y"], rot, mir)
        pinpos[(ref, p["number"])] = (round(x + dx, 3), round(y + dy, 3))


def P(ref, pin):
    return pinpos[(ref, pin_number[ref][pin])]


# ------------------------------------------------------------- wiring ---
# Each net: polylines through pin positions and corner points. Where a
# line ends on another line of the same net, the script adds the junction.
def elbow(a, x, b):
    """From a across to x, up or down, then across to b."""
    return [a, (x, a[1]), (x, b[1]), b]


WIRES = {
    "JOY_X": [[P("J5", "VRx"), P("J2", "GPIO6")]],
    "JOY_Y": [[P("J5", "VRy"), P("J2", "GPIO7")]],
    "TFT_CS": [[P("J3", "CS"), P("J2", "GPIO13")]],
    "TFT_RST": [[P("J3", "RESET"), P("J2", "GPIO12")]],
    "TFT_DC": [[P("J3", "DC"), P("J2", "GPIO11")]],
    "TFT_MOSI": [[P("J3", "SDI"), P("J2", "GPIO10")]],
    "TFT_SCK": [[P("J3", "SCK"), P("J2", "GPIO9")]],
    "TFT_BL": [[P("J3", "LED"), P("J2", "GPIO46")]],
    "LRC": [[P("J1", "GPIO48"), P("J4", "LRC")]],
    "BCLK": [[P("J1", "GPIO47"), P("J4", "BCLK")]],
    "DIN": [[P("J1", "GPIO21"), P("J4", "DIN")]],
    "SPK1": [[P("J6", "1"), P("J7", "1")]],
    "SPK2": [[P("J6", "2"), P("J7", "2")]],
    "BAT+": [[P("J8", "1"), P("Q1", "D")]],
    "VBAT": [[P("Q1", "S"), P("L1", "1")], [(58.42, 38.1), P("C7", "1")],
             [P("SW2", "ON"), (81.28, 48.26), (81.28, 38.1)],
             [(86.36, 38.1), (86.36, 45.72), P("U2", "VIN")]],
    "EN": [[P("SW2", "COMMON"), P("U2", "EN")]],
    "SW": [[P("L1", "2"), (119.38, 38.1), (119.38, 45.72), P("U2", "SW")]],
    "FB": [[P("U2", "FB"), (121.92, 55.88), (121.92, 58.42), P("R4", "2")]],
    "+5V": [[(129.54, 50.8), P("R4", "1")], [(144.78, 50.8), P("C8", "1")], [(157.48, 50.8), P("C9", "1")]],
    "+3V3": [], "GND": [],
}

LABELS = []


def stub(net, ref, pin, dx):
    """A short wire with the net's name on it; the same name joins elsewhere."""
    x, y = P(ref, pin)
    WIRES.setdefault(net, []).append([(x, y), (x + dx, y)])
    LABELS.append((net, (x + dx, y)))


stub("JOY_SW", "J5", "SW", G)
stub("JOY_SW", "J2", "GPIO15", -10.16)
for _ref, _name, _row, _g in BUTTONS:
    stub("BTN_" + _name, _ref, "2", G)
    stub("BTN_" + _name, _row, "GPIO" + _g, G if _row == "J1" else -15.24)

# Power symbols: (net, point, rotation), joined to the pin by the wire.
SYMBOLS = []


def power(net, pin_xy, *path, rot=0):
    """Wire a pin to a power symbol at the last point of path."""
    WIRES[net].append([pin_xy, *path])
    SYMBOLS.append((net, path[-1], rot))


def side(ref, pin, dx):
    """Ground symbol lying sideways beside a pin."""
    x, y = P(ref, pin)
    power("GND", (x, y), (x + dx, y), rot=90 if dx > 0 else 270)


def down(ref, pin):
    x, y = P(ref, pin)
    power("GND", (x, y), (x, y + G))


for ref in ("C1", "C2", "C3", "C4", "C7", "C8", "C9", "R5"):
    down(ref, "2")
down("Q1", "G")
side("SW2", "OFF", G)
side("J1", "GND", G)
side("J3", "GND", G)
side("J4", "GND", -G)
side("J5", "GND", G)
for _ref, *_ in BUTTONS:
    side(_ref, "1", -G)
x, y = P("J8", "2")
power("GND", (x, y), (x + G, y), (x + G, y + 5.08))
x, y = P("U2", "GND")
power("GND", (x, y), (x - G, y), (x - G, y + G))
power("+5V", P("U2", "VOUT"), (167.64, 50.8), (167.64, 48.26))
for ref in ("C1", "C2", "C3"):
    x, y = P(ref, "1")
    power("+5V", (x, y), (x, y - G))
x, y = P("C4", "1")
power("+3V3", (x, y), (x, y - G))
x, y = P("J2", "3V3")
power("+3V3", (x, y), (x - 10.16, y), (x - 10.16, y - G))
x, y = P("J2", "5V")
power("+5V", (x, y), (x - 5.08, y), (x - 5.08, y + G), rot=180)
WIRES["+5V"].append([P("J3", "VCC"), (P("J2", "5V")[0] - 5.08, P("J2", "5V")[1])])
x, y = P("J4", "VIN")
power("+5V", (x, y), (x - 5.08, y), (x - 5.08, y + G), rot=180)
x, y = P("J5", "+5V")
power("+3V3", (x, y), (x + 12.7, y), (x + 12.7, y - G))

# Flags that tell the rules check these nets are powered
FLAGS = [("+5V", (P("J2", "5V")[0] - 5.08, P("J2", "5V")[1]), 90),
         ("+3V3", (P("J2", "3V3")[0] - 10.16, P("J2", "3V3")[1]), 90),
         ("GND", (P("U2", "GND")[0] - G, P("U2", "GND")[1]), 90)]

# Net names, on the wires
LABELS += [("JOY_X", (99.06, P("J2", "GPIO6")[1])), ("JOY_Y", (99.06, P("J2", "GPIO7")[1])),
           ("LRC", (P("J4", "LRC")[0] - 7.62, AY)), ("BCLK", (P("J4", "BCLK")[0] - 7.62, AY + G)),
           ("DIN", (P("J4", "DIN")[0] - 7.62, AY + 2 * G)),
           ("SPK1", (P("J7", "1")[0] - 5.08, P("J7", "1")[1])), ("SPK2", (P("J7", "2")[0] - 5.08, P("J7", "2")[1])),
           ("BAT+", (33.02, 38.1)), ("VBAT", (63.5, 38.1)), ("EN", (82.55, 50.8)),
           ("SW", (111.76, 38.1)), ("FB", (116.84, 55.88))]
LABELS += [(n, (128.27, P("J2", "GPIO" + g)[1])) for n, g in
           (("TFT_BL", "46"), ("TFT_SCK", "9"), ("TFT_MOSI", "10"), ("TFT_DC", "11"), ("TFT_RST", "12"), ("TFT_CS", "13"))]


# --------------------------------------------------------- check wiring ---
segments = []                       # (net, a, b)
for net, lines in WIRES.items():
    for line in lines:
        segments += [(net, a, b) for a, b in zip(line, line[1:]) if key(a) != key(b)]

# Split every segment where another segment of the same net ends on it, or a
# ground or label sits on it.
stops = {}
for net, a, b in segments:
    stops.setdefault(net, set()).update({key(a), key(b)})
for net, p, _r in SYMBOLS + FLAGS:
    stops[net].add(key(p))
for net, p in LABELS:
    stops[net].add(key(p))
for net, members in NETS.items():      # pins that sit along a wire
    stops[net].update(key(P(ref, pin)) for ref, pin in members)
split = []
for net, a, b in segments:
    pts = sorted([key(a), key(b)] + [s for s in stops[net] if on_segment(s, a, b)])
    split += [(net, p, q) for p, q in zip(pts, pts[1:])]
segments = split

# Union the wiring; every pin must land on its own net and no other.
parent = {}


def root(k):
    while parent.setdefault(k, k) != k:
        k = parent[k]
    return k


for net, a, b in segments:
    parent[root(a)] = root(b)
for net, p, _r in SYMBOLS:            # power symbols with the same name join
    parent[root(key(p))] = root(key(next(q for n, q, _s in SYMBOLS if n == net)))
for net, p in LABELS:                 # labels with the same name join too
    first = next(q for n, q in LABELS if n == net)
    parent[root(key(p))] = root(key(first))
ends = {}
for net, a, b in segments:
    for p in (a, b):
        ends.setdefault(p, []).append(net)
errors = []
for p, nets_here in ends.items():
    if len(set(nets_here)) > 1:
        errors.append(f"nets {set(nets_here)} meet at {p}")
for net, a, b in segments:              # an end that touches another net's wire joins it in KiCad
    for p, nets_here in ends.items():
        if on_segment(p, a, b) and set(nets_here) != {net}:
            errors.append(f"a {nets_here[0]} wire ends on a {net} wire at {p}")
for net, a, b in segments:
    for (ref, num), pp in pinpos.items():
        if on_segment(pp, a, b):
            errors.append(f"{ref} pin {num} sits on a {net} wire")
seen = {}
for net, members in NETS.items():
    groups = set()
    for ref, pin in members:
        k = key(P(ref, pin))
        if k not in ends:
            errors.append(f"{net}: {ref}.{pin} has no wire at {k}")
            continue
        groups.add(root(k))
    if len(groups) > 1:
        errors.append(f"{net}: wiring is in {len(groups)} separate pieces")
for (ref, num), pp in pinpos.items():
    k = key(pp)
    wanted = [n for n, ms in NETS.items() if (ref, num) in
              [(r, pin_number[r][p]) for r, p in ms]]
    got = set(ends.get(k, []))
    if got and got != set(wanted):
        errors.append(f"{ref} pin {num} is wired to {got}, should be {wanted}")
for net, p in LABELS:
    if key(p) not in ends or net not in ends[key(p)]:
        errors.append(f"label {net} at {p} is not on a {net} wire")
assert not errors, "\n".join(errors)


# ------------------------------------------------------------- build ---
items = []
lib_syms = {}


def instance(ref, lib_id, sym, value, x, y, rot, mir, fields, extra_props=()):
    lib_syms[lib_id] = sym
    inst = ["symbol", ["lib_id", Q(lib_id)], ["at", x, y, rot]]
    if mir:
        inst.append(["mirror", mir])
    is_power = ref.startswith("#")
    inst += [["unit", 1], ["exclude_from_sim", "no"],
             ["in_bom", "no" if is_power else "yes"], ["on_board", "no" if is_power else "yes"],
             ["dnp", "no"], ["uuid", Q(symbol_uuid(ref) if not is_power else uid("power", ref))]]
    props = {p[1]: p for p in find(sym, "property")}
    shown = {"Reference": not is_power, "Value": True}
    # Field text turns with the symbol: give turned symbols' fields 90 degrees
    # so they read horizontally. Centred text stays put when mirrored.
    ang = 90 if rot in (90, 270) else 0
    for k, v in [("Reference", ref), ("Value", value)] + list(extra_props):
        if fields.get(k) is not None:
            dx, dy = fields[k]
            eff = effects(hide=not shown.get(k, False))
            inst.append(["property", Q(k), Q(v), ["at", x + dx, y + dy, ang], eff])
        else:
            inst.append(["property", Q(k), Q(v), ["at", x, y, 0], effects(hide=True)])
    for p in pins_of(sym):
        inst.append(["pin", Q(p["number"]), ["uuid", Q(uid("pin", ref, p["number"]))]])
    inst.append(["instances", ["project", Q(PROJECT),
                 ["path", Q("/" + ROOT_UUID), ["reference", Q(ref)], ["unit", 1]]]])
    items.append(inst)


for ref, (lib_id, value, fpname, lcsc, (x, y), rot, mir, fields) in PARTS.items():
    sym = syms[ref]
    props = {p[1]: p[2] for p in find(sym, "property")}
    instance(ref, lib_id, sym, value, x, y, rot, mir, fields,
             [("Footprint", fpname), ("Datasheet", props.get("Datasheet", "")),
              ("Description", props.get("Description", "")), ("LCSC", lcsc)])

for i, (net, (x, y), rot) in enumerate(SYMBOLS):
    # Sideways grounds (between socket pins) go without their GND text.
    dy = 3.81 if net == "GND" or rot == 180 else -3.556
    instance(f"#PWR{i + 1:02d}", "power:" + net, lib_symbol("power:" + net), net, x, y, rot, None,
             {"Value": (0, dy) if rot in (0, 180) else None})
for i, (net, (x, y), rot) in enumerate(FLAGS):
    instance(f"#FLG{i + 1:02d}", "power:PWR_FLAG", lib_symbol("power:PWR_FLAG"), "PWR_FLAG",
             x, y, rot, None, {"Value": None})

for i, (net, a, b) in enumerate(segments):
    items.append(["wire", ["pts", ["xy", a[0], a[1]], ["xy", b[0], b[1]]], stroke(),
                  ["uuid", Q(uid("wire", net, str(a), str(b)))]])

# Junction dots where three or more things meet.
degree = {}
for net, a, b in segments:
    for p in (a, b):
        degree[p] = degree.get(p, 0) + 1
for k in [key(v) for v in pinpos.values()] + [key(p) for _n, p, _r in SYMBOLS + FLAGS]:
    if k in degree:
        degree[k] += 1
for p, d in sorted(degree.items()):
    if d >= 3:
        items.append(["junction", ["at", p[0], p[1]], ["diameter", 0], ["color", 0, 0, 0, 0],
                      ["uuid", Q(uid("junction", str(p)))]])

for net, (x, y) in LABELS:
    items.append(["label", Q(net), ["at", x, y, 0], ["fields_autoplaced", "yes"],
                  effects(justify="left bottom"), ["uuid", Q(uid("label", net, str(x), str(y)))]])

# Unused socket pins get no-connect flags.
wired = {key(p) for p in ends}
for (ref, num), pp in sorted(pinpos.items()):
    if key(pp) not in wired:
        items.append(["no_connect", ["at", pp[0], pp[1]], ["uuid", Q(uid("nc", ref, num))]])

# Notes and module outlines
NOTES = [
    ("Handheld game system: ESP32-S3 with 2.8 inch screen", 20.32, 22.86, 3.0),
    ("The ESP32-S3 board, screen, joystick and amplifier plug into sockets. For use with NES emulator.", 20.32, 27.94, 1.5),
    ("Battery power: Q1 blocks a reversed battery, U2 makes a steady 5 V from 4.5 V down to about 2.5 V.\n"
     "Off, it disconnects the battery. Switch it off while USB is plugged in.", 175.26, 33.02, 1.27),
    ("Freenove ESP32-S3 WROOM", EX - 7.62, EY - 6.35, 1.8),
    ("USB", EX + 8.255, EY + 54.61, 1.27),
    ("Joystick", 30.48, EY, 1.8),
    ("Powered from 3.3 V, although\nits pin is printed +5V", 20.32, 102.87, 1.27),
    ("Buttons", 25.4, 110.49, 1.8),
    ("No resistors needed:\nuse the ESP32's\nown pull-ups", 20.32, 119.38, 1.27),
    ("OPTION shares GPIO 0 with\nthe board's BOOT button", 20.32, 153.67, 1.27),
    ("Screen\n2.8 inch SPI, ILI9341", 99.06, SY + 12.7, 1.8),
    ("VCC takes 5 V; the signals are 3.3 V.\nTouch and SDO are not used.", 99.06, SY + 19.05, 1.27),
    ("Amp MAX98357A", AX, AY - 5.08, 1.8),
    ("GPIO 38, 39, 40: SD card slot\non the ESP32-S3 board (games)", 187.96, 102.87, 1.27),
    ("Two short wires from the amp's screw terminal to J6", 213.36, 107.95, 1.27),
    ("C1 and C2 at the ESP32-S3 5V pin, C3 at the amp, C4 at the joystick", 193.04, 162.56, 1.27),
    ("Generated by pcb/generate_schematic.py", 20.32, 193.04, 1.27),
]
for i, (s, x, y, size) in enumerate(NOTES):
    items.append(["text", Q(s), ["exclude_from_sim", "no"], ["at", x, y, 0],
                  effects(size, "left bottom"), ["uuid", Q(uid("text", str(i)))]])
items.append(["rectangle", ["start", EX + 6.35, EY + 49.53], ["end", EX + 13.97, EY + 55.88],
              stroke("dash"), ["fill", ["type", "none"]], ["uuid", Q(uid("outline", "usb"))]])

sch = ["kicad_sch", ["version", "20250114"], ["generator", Q("generate_schematic.py")],
       ["generator_version", Q("9.0")], ["uuid", Q(ROOT_UUID)], ["paper", Q("A4")],
       ["title_block", ["title", Q("Handheld game system")],
        ["comment", 1, Q("Plug-in version: ESP32-S3, screen, joystick and amplifier modules")]],
       ["lib_symbols"] + list(lib_syms.values())]
sch += items
sch += [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]

with open(OUT, "w") as f:
    f.write(dump(sch) + "\n")

lib = ["kicad_symbol_lib", ["version", "20241209"], ["generator", Q("generate_schematic.py")],
       ["generator_version", Q("9.0")]] + list(OWN.values())
with open(LIB_OUT, "w") as f:
    f.write(dump(lib) + "\n")
with open(os.path.join(HERE, "sym-lib-table"), "w") as f:
    f.write('(sym_lib_table\n\t(version 7)\n\t(lib (name "handheld_game_system")(type "KiCad")'
            '(uri "${KIPRJMOD}/handheld_game_system.kicad_sym")(options "")'
            '(descr "Module sockets and power parts"))\n)\n')
print("wrote", OUT, f"({len(segments)} wires)")
