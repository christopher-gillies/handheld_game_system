"""3D-printed case for the handheld game system.

Usage:  pip install manifold3d numpy pillow     (once, in a virtual environment)
        python3 case/generate_case.py
Writes case/stl/*.stl, checks that the parts fit, and (with KiCad installed) draws
the pictures in docs/case/.

Based on PitchDetector/case/generate_case.py. All parts print without supports and
already lie the right way: shell (face and walls, printed face down), bottom,
battery door and five buttons. Seven M3 x 16 screws go up through the bottom into the
shell, six of them through the PCB. Two M3 x 6 screws hold the free end of the screen.
The batteries sit in the PCB's notch, behind the screen, and have their own door.

Coordinates: x and y as on the PCB (mm from its top left corner, y toward the
player), z = 0 at the top of the PCB. y is flipped when solids are made, so the
finished parts are not mirror images.
"""
import json
import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from manifold3d import CrossSection, Manifold, OpType
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# ------------------------------------------------------ measure these ---
# Marked (m): measure your own part and change the number before printing.
HOLDER = (58, 48, 16)          # (m) 3 x AA holder: width, depth, height
SPEAKER = (20, 40, 5.8)        # (m) speaker: width, depth, height
STICK_BODY = 14.0              # (m) top of the joystick's square body above the PCB
STICK_CAP = (25.0, 31.0)       # (m) joystick cap: widest diameter, top above the PCB
STICK_HOLE = 28.0              # hole in the face for the cap
ESP_GAP = 2.54                 # (m) between the PCB and the ESP32-S3 board: its pins' plastic strip
ESP_PARTS = 3.2                # (m) tallest part on the ESP32-S3 board: its USB ports
USB = (37.0, 63.0)             # (m) both USB ports with their plugs: x from, to
AMP_TOP = 13.0                 # (m) top of the amplifier's screw terminal above the PCB
BUTTON_TOP = 5.0               # top of the push buttons' stems above the PCB
# The screen, from the maker's drawing (MSP2807_Size.pdf), pushed fully into its socket
SCREEN = (4.0, 8.5, 90.0, 58.5)              # its circuit board
SCREEN_GLASS = (10.4, 8.5, 79.6, 58.5)
SCREEN_WINDOW = (12.7, 11.2, 71.6, 55.8)     # just inside the glass's black border
SCREEN_Z = 8.5 + 2.54          # underside of its board: the socket, then its pins' plastic strip
SCREEN_TOP = SCREEN_Z + 5.6
SCREEN_HOLES = [(7.0, 11.5), (7.0, 55.5), (83.08, 11.5), (83.08, 55.5)]

# ------------------------------------------------------- the case itself ---
PCB_W, PCB_H, PCB_T = 90.0, 152.6, 1.6       # as in pcb/generate_pcb.py, like the places below
NOTCH = (66.5, 60.0)
HOLES = [(86.5, 3.7), (3.5, 64.0), (86.5, 66.0), (3.5, 149.1), (83.6, 146.4), (4.0, 116.0)]
STICK, STICK_OFF = (20.0, 90.0), 1.5
POWER = 76.0                   # power switch: x
# letter on the face: x, y of the button, diameter of its cap, y of its label
BUTTONS = {"A": (81.5, 85.5, 11, 95.2), "B": (66.5, 92.0, 11, 101.7), "START": (56.5, 128.0, 8, 135.6),
           "SELECT": (43.5, 128.0, 8, 135.6), "OPTION": (50.0, 109.0, 8, 116.6)}
GAP, WALL = 1.3, 2.4           # around the PCB (the switch lever sticks out 0.9)
TOP_IN = SCREEN_TOP + .56      # under side of the face
TOP = TOP_IN + 2.0
ESP_BOTTOM = -PCB_T - ESP_GAP - 1.6 - ESP_PARTS
Z_FLOOR = ESP_BOTTOM - .86     # inside of the bottom
FLOOR = 2.0
Z_BOTTOM = Z_FLOOR - FLOOR
USB_Z = (-PCB_T - ESP_GAP - 1.6 - 1.6 - 3.5, -PCB_T - ESP_GAP - 1.6 - 1.6 + 3.5)     # room for a plug's plastic body
BAY_HOLES = [(2.3, 3.0)]       # the corner where there is no PCB
OPENING = (4.8, 6.0, 66.2, 55.8)             # battery door
HOLDER_AT = (36.3, 30.9)       # middle of the battery holder
SPEAKER_AT = (80.7, 121.0)     # middle of the speaker, under the face
DOOR_SCREW = (71.0, 30.9)
SCREW_PILOT = 2.6              # M3 cuts its own thread in this
CORNERS = (6, 6, 15, 6)        # radius: top left, top right, bottom right, bottom left
OUTSIDE = (-GAP - WALL, -GAP - WALL, PCB_W + GAP + WALL, PCB_H + GAP + WALL)
N = 64


def box(x1, y1, z1, x2, y2, z2):
    return Manifold.cube((x2 - x1, y2 - y1, z2 - z1)).translate((x1, -y2, z1))


def cyl(x, y, z1, z2, d1, d2=None):
    return Manifold.cylinder(z2 - z1, d1 / 2, (d2 or d1) / 2, N).translate((x, -y, z1))


def rounded(x1, y1, x2, y2, r, z1, z2):
    """A box with rounded corners. r: one radius, or (top left, top right, bottom right, bottom left)."""
    a, b, c, d = r if isinstance(r, tuple) else (r,) * 4
    spots = ((x1 + a, y1 + a, a), (x2 - b, y1 + b, b), (x2 - c, y2 - c, c), (x1 + d, y2 - d, d))
    return Manifold.extrude(CrossSection.batch_hull(
        [CrossSection.circle(q, N).translate((x, -y)) for x, y, q in spots]), z2 - z1).translate((0, 0, z1))


def body(d, z1, z2):
    """The case's outline moved out by d (in, if negative), from z1 to z2."""
    return rounded(*grow(OUTSIDE, d), tuple(q + d for q in CORNERS), z1, z2)


def frustum(low, z1, high, z2):
    pts = [(x, -y, z) for (x1, y1, x2, y2), z in ((low, z1), (high, z2)) for x in (x1, x2) for y in (y1, y2)]
    return Manifold.hull_points(np.array(pts, float))


def grow(r, d):
    return r[0] - d, r[1] - d, r[2] + d, r[3] + d


def text(s, x, y, size, z1, z2):
    """Letters `size` mm tall, centred on x, y."""
    px = 12                                                   # dots per mm
    font = ImageFont.truetype("DejaVuSans-Bold.ttf", int(size * px / .73))
    l, t, r, b = font.getbbox(s)
    im = Image.new("1", (r - l + 4, b - t + 4))
    ImageDraw.Draw(im).text((2 - l, 2 - t), s, 1, font)
    a = np.array(im)
    rects = []
    for j, row in enumerate(a):
        edges = np.flatnonzero(np.diff(np.concatenate([[0], row.astype(int), [0]])))
        for i, k in zip(edges[::2], edges[1::2]):
            y0 = -j - 1
            rects.append([(i, y0 - .01), (k, y0 - .01), (k, y0 + 1), (i, y0 + 1)])
    c = CrossSection.non_zero(rects).translate((-a.shape[1] / 2, a.shape[0] / 2)).scale((1 / px, 1 / px))
    return Manifold.extrude(c.simplify(0.05), z2 - z1).translate((x, -y, z1))


def shell():
    s = body(0, Z_FLOOR, TOP - 1.2) + Manifold.batch_hull([body(0, TOP - 1.3, TOP - 1.2), body(-1.2, TOP - .1, TOP)])
    s -= body(-WALL, Z_FLOOR - 1, TOP_IN)
    # pillars that press on the PCB and take the screws
    for x, y in HOLES + BAY_HOLES:
        s += cyl(x, y, 0, TOP_IN + .5, 6.0)
        s -= cyl(x, y, -1, 14, SCREW_PILOT)
    # shorter ones on the screen's corners; the two over the batteries take a screw from below
    for x, y in SCREEN_HOLES:
        s += cyl(x, y, SCREEN_Z + PCB_T, TOP_IN + .5, 5.8)
    for x, y in SCREEN_HOLES[:2]:
        s -= cyl(x, y, SCREEN_Z, TOP - 1.2, SCREW_PILOT)
    # the screen's window, with sloped sides
    k = .02
    s -= frustum(grow(SCREEN_WINDOW, -k), TOP_IN - .02, grow(SCREEN_WINDOW, 2 + k), TOP + .02)
    # joystick and buttons
    s -= cyl(*STICK, TOP_IN - 1, TOP + 1, STICK_HOLE) + cyl(*STICK, TOP - 1.2, TOP + .01, STICK_HOLE, STICK_HOLE + 2.4)
    for x, y, d, _ in BUTTONS.values():
        s -= cyl(x, y, TOP_IN - 1, TOP + 1, d + .6)
    # speaker: three low walls to sit in (the case's side is the fourth), slanted slots above it
    x, y = SPEAKER_AT
    w, h = SPEAKER[0] / 2 + .3, SPEAKER[1] / 2 + .3
    frame = box(x - w - 1.4, y - h - 1.4, TOP_IN - 4, PCB_W + GAP + .5, y + h + 1.4, TOP_IN + .5) - \
        box(x - w, y - h, TOP_IN - 5, PCB_W + GAP, y + h, TOP_IN)
    s += frame ^ body(-.5, TOP_IN - 5, TOP)
    slots = [box(-9.5, 5.2 * i - 1, TOP_IN - 1, 9.5, 5.2 * i + 1, TOP + 1) for i in range(-3, 4)]
    slots = Manifold.batch_boolean(slots, OpType.Add).rotate((0, 0, 28)).translate((x, -y, 0))
    s -= slots ^ box(x - 8.3, y - 18.5, 0, x + 8.3, y + 18.5, 99)
    # bottom edge: the USB ports. Top edge: the power switch, with sloped sides for a fingertip
    s -= box(USB[0], PCB_H + GAP - 1, Z_FLOOR - 1, USB[1], OUTSIDE[3] + 1, USB_Z[1])
    yi, yo = -GAP, -GAP - WALL
    s -= Manifold.hull_points(np.array([(POWER + sx * (5.5 + e), -y, 2.2 + sz * (4 + e))
                                        for y, e in ((yi + .5, 0), (yo - .1, 2.4)) for sx in (-1, 1)
                                        for sz in (-1, 1)], float))
    # labels, 0.6 mm deep
    labels = [("OFF", 67.5, 3.4, 2.4), ("ON", 83.5, 3.4, 2.4), ("HANDHELD GAME SYSTEM", 45, 65.5, 3.2), ("USB", 50, 149.5, 2.4)]
    labels += [(t, x, y, 3.0 if len(t) == 1 else 2.0) for t, (x, _, _, y) in BUTTONS.items()]
    for t, x, y, size in labels:
        s -= text(t, x, y, size, TOP - .6, TOP + 1)
    return s


def bottom():
    s = Manifold.batch_hull([body(-1, Z_BOTTOM, Z_BOTTOM + .1), body(0, Z_BOTTOM + 1, Z_FLOOR)])
    s += body(-WALL - .25, Z_FLOOR - .1, Z_FLOOR + 2.4) - body(-WALL - 1.65, Z_FLOOR - 1, Z_FLOOR + 4)
    for x, y in HOLES:
        s += cyl(x, y, Z_FLOOR - .1, -PCB_T, 8)
    for x, y in BAY_HOLES:
        s += cyl(x, y, Z_FLOOR - .1, -.1, 7.4) ^ body(-WALL - .25, Z_FLOOR - 1, 1)
    x, y = DOOR_SCREW
    s += cyl(x, y, Z_FLOOR - .1, Z_FLOOR + 6, 7.4) + box(OPENING[2], y - 8, Z_FLOOR - .1, x + 6, y + 8, Z_FLOOR + 2)
    s -= box(OPENING[0], OPENING[1], Z_BOTTOM - 1, OPENING[2], OPENING[3], Z_FLOOR + 4)
    s -= box(OPENING[2] - 1, y - 6, Z_BOTTOM - 1, x + 4.2, y + 6, Z_BOTTOM + 1.8)
    s -= cyl(x, y, Z_BOTTOM, Z_FLOOR + 5, SCREW_PILOT)
    s -= box(USB[0], PCB_H - 1.5, USB_Z[0], USB[1], OUTSIDE[3] + 1, Z_FLOOR + 5)
    for x, y in HOLES + BAY_HOLES:                     # M3 x 16, head sunk into the bottom
        s -= cyl(x, y, Z_BOTTOM - 1, 1, 3.4)
        s -= cyl(x, y, Z_BOTTOM - 1, Z_BOTTOM + 2.5, 6.2) + cyl(x, y, Z_BOTTOM + 2.49, Z_BOTTOM + 3.9, 6.2, 3.4)
    return s


def door():
    x1, y1, x2, y2 = grow(OPENING, -.3)
    x, y = DOOR_SCREW
    s = box(x1, y1, Z_BOTTOM, x2, y2, Z_FLOOR) + box(x2 - 1, y - 5.7, Z_BOTTOM, x + 3.9, y + 5.7, Z_BOTTOM + 1.6)
    # hook on the left: its underside slopes, so that it prints without support
    z = Z_FLOOR
    s += Manifold.hull_points(np.array([(px, -py, pz) for py in (y - 12, y + 12) for px, pz in (
        (x1 + .5, z - .5), (x1 + 2, z - .5), (x1 + 2, z + 3.6), (x1, z), (x1 - 2.6, z + 2.6), (x1 - 2.6, z + 3.6))], float))
    s -= cyl(x, y, Z_BOTTOM - 1, Z_FLOOR, 3.4) + cyl(x, y, Z_BOTTOM - .01, Z_BOTTOM + 1.3, 6.2, 3.6)
    s -= text("3 x AA", 0, 0, 6, 0, .6).mirror((1, 0, 0)).translate((HOLDER_AT[0], -HOLDER_AT[1], Z_BOTTOM - .1))
    return s


def button(name):
    """Drops into the face from inside: its cone keeps it from falling out, its stem rests on the switch."""
    x, y, d, _ = BUTTONS[name]
    return cyl(x, y, TOP_IN - .4, TOP + 1.6, d) + cyl(x, y, TOP_IN - 2.4, TOP_IN - .3, d + 3.4, d) + \
        cyl(x, y, BUTTON_TOP + .1, TOP_IN - 2, 6)


def contents():
    """The PCB and what is on it, as simple solids: for checking the fit."""
    sx, sy = STICK
    pcb = rounded(0, 0, PCB_W, PCB_H, (0.5, 3, 12.5, 3), -PCB_T, 0) - box(-1, -1, -3, *NOTCH, 1)
    pcb -= box(sx - 13.5, sy - 7.7, -3, sx + 13.5, sy + 7.7, 1) + box(sx - 6.8, sy - 11.5, -3, sx + 6.8, sy + 19.5, 1)
    for x, y in HOLES:
        pcb -= cyl(x, y, -3, 1, 3.2)
    screen = box(*SCREEN[:2], SCREEN_Z, *SCREEN[2:], SCREEN_Z + PCB_T) + \
        box(*SCREEN_GLASS[:2], SCREEN_Z + PCB_T, *SCREEN_GLASS[2:], SCREEN_TOP) + \
        box(14, 10, SCREEN_Z - 2.2, 80, 57, SCREEN_Z) + box(86.7, 15.7, SCREEN_Z, 89.3, 51.3, SCREEN_Z + 3)
    for x, y in SCREEN_HOLES:
        screen -= cyl(x, y, 0, SCREEN_Z + PCB_T, 3.2)
    z = -PCB_T - ESP_GAP
    c = {"PCB": pcb,
         "solder joints": box(72, 1.5, -PCB_T - 2.4, 80, 6.3, -PCB_T) + box(86.5, 15.5, -PCB_T - 2.4, 89.5, 51.5, -PCB_T) +
         box(49, 65.5, -PCB_T - 2.4, 58, 69.7, -PCB_T) + box(13.4, 117.5, -PCB_T - 2.4, 26.6, 120.5, -PCB_T) +
         box(30.5, 131.2, -PCB_T - 2.4, 33.5, 149.5, -PCB_T),
         "ESP32-S3": box(35.9, 101.3, z - 1.6, 64.1, 152.4, z) + box(41, 95, z - 4.7, 59, 120.6, z - 1.6) +
         box(36, 101.3, z, 38.6, 152.2, -PCB_T) + box(61.4, 101.3, z, 64, 152.2, -PCB_T) +
         box(39.5, 145.2, ESP_BOTTOM, 60.5, 153.2, z - 1.6),
         "ESP32-S3 pins": box(36.6, 101.9, 0, 38, 151.6, 2.5) + box(62, 101.9, 0, 63.4, 151.6, 2.5),
         "screen": screen,
         "screen screws": cyl(*SCREEN_HOLES[0], SCREEN_Z - 2.4, SCREEN_Z, 5.8) + cyl(*SCREEN_HOLES[1], SCREEN_Z - 2.4, SCREEN_Z, 5.8),
         "screen socket": box(86.7, 15.7, 0, 89.3, 51.3, SCREEN_Z),
         "joystick": box(sx - 13, sy + STICK_OFF - 17, 0, sx + 13, sy + STICK_OFF + 17, 1.6) +
         box(sx - 11, sy - 11, 1.6, sx + 11, sy + 11, STICK_BODY) + cyl(sx, sy, STICK_BODY, STICK_BODY + 2, 8) +
         cyl(sx, sy, STICK_BODY + .5, STICK_CAP[1], STICK_CAP[0]),
         "battery terminal": box(48.4, 63, 0, 58.6, 73.4, 14.5),
         "power switch": box(POWER - 4.6, 1.1, 0, POWER + 4.6, 5.4, 3.7) + box(POWER - 1.8, -.9, 1, POWER + 1.8, 1.1, 2.6),
         "amplifier": box(13.7, 131, 2.54, 33.7, 149.7, 4.14) + box(30.7, 131, 0, 33.3, 149.4, 2.54) +
         box(14, 135, 4.14, 22, 146, AMP_TOP),
         "converter": box(71, 31, 0, 84, 48, 4.2),
         "batteries": box(HOLDER_AT[0] - HOLDER[0] / 2, HOLDER_AT[1] - HOLDER[1] / 2, Z_FLOOR + .01,
                          HOLDER_AT[0] + HOLDER[0] / 2, HOLDER_AT[1] + HOLDER[1] / 2, Z_FLOOR + HOLDER[2]),
         "speaker": box(SPEAKER_AT[0] - SPEAKER[0] / 2, SPEAKER_AT[1] - SPEAKER[1] / 2, TOP_IN - SPEAKER[2],
                        SPEAKER_AT[0] + SPEAKER[0] / 2, SPEAKER_AT[1] + SPEAKER[1] / 2, TOP_IN)}
    for name, (x, y, _, _) in BUTTONS.items():
        c["switch " + name] = box(x - 5, y - 5, 0, x + 5, y + 5, 3.6) + cyl(x, y, 3.5, BUTTON_TOP, 3.5)
    return c


def check(parts, things):
    errors = []
    for n, p in parts.items():
        if p.is_empty() or p.status().name != "NoError" or len(p.decompose()) != 1:
            errors.append(f"{n} is not one closed solid")
    names, others = list(parts), list(things)
    pairs = [(a, parts[a], b, parts[b]) for i, a in enumerate(names) for b in names[i + 1:]]
    pairs += [(a, parts[a], b, t) for a in names for b, t in things.items()]
    pairs += [(a, things[a], b, things[b]) for i, a in enumerate(others) for b in others[i + 1:]]
    # The loaded PCB goes into the shell from below, straight up: look for collisions on the way
    up = [t for n, t in things.items() if n not in ("batteries", "speaker", "screen screws")]
    loaded = Manifold.batch_boolean(up, OpType.Add)
    pairs += [("shell", parts["shell"], f"PCB on its way in, {d} mm down", loaded.translate((0, 0, -d)))
              for d in range(1, 41)]
    # and the batteries out through the door
    pairs += [("bottom", parts["bottom"], f"batteries {d} mm down", things["batteries"].translate((0, 0, -d)))
              for d in range(1, 20)]
    for a, p, b, q in pairs:
        v = (p ^ q).volume()
        if v > .05 and {a, b} != {"screen", "screen socket"}:
            errors.append(f"{a} and {b} overlap by {v:.1f} mm3")
    return errors


def mesh(m):
    k = m.to_mesh()
    return np.asarray(k.vert_properties)[:, :3], np.asarray(k.tri_verts)


def write_stl(m, path):
    v, t = mesh(m)
    p = v[t]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(t), np.dtype([("f", "<f4", (4, 3)), ("a", "<u2")]))
    rec["f"][:, 0], rec["f"][:, 1:] = n, p
    with open(path, "wb") as f:
        f.write(b"handheld game system case".ljust(80) + np.uint32(len(t)).tobytes() + rec.tobytes())


def write_wrl(m, path, color):
    v, t = mesh(m)
    pts = ",".join("%.4f %.4f %.4f" % tuple(q / 2.54) for q in v)
    idx = ",".join("%d,%d,%d,-1" % tuple(q) for q in t)
    c = "%.2f %.2f %.2f" % color
    with open(path, "w") as f:
        f.write(f"#VRML V2.0 utf8\nShape {{ appearance Appearance {{ material Material {{ diffuseColor {c} "
                f"specularColor .1 .1 .1 shininess .2 }} }} geometry IndexedFaceSet {{ solid FALSE "
                f"coord Coordinate {{ point [{pts}] }} coordIndex [{idx}] }} }}\n")


SCENE = '''
import json, sys
import pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
fp = pcbnew.FOOTPRINT(b); fp.SetReference("CASE"); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
fp.SetPosition(pcbnew.VECTOR2I(0, 0)); b.Add(fp)
for path in json.loads(sys.argv[3]):
    m = pcbnew.FP_3DMODEL(); m.m_Filename = path; fp.Add3DModel(m)
b.Save(sys.argv[2])
'''


def pictures(parts, things):
    docs = os.path.join(ROOT, "docs", "case")
    os.makedirs(docs, exist_ok=True)
    gray, black = (.74, .73, .69), (.12, .12, .13)
    solids = {n: (p, {"shell": gray, "bottom": (.62, .61, .58), "door": (.52, .51, .49)}.get(n, (.62, .10, .30)), 0)
              for n, p in parts.items()}
    lit = box(13.3, 11.9, SCREEN_TOP, 70.9, 55.1, SCREEN_TOP + .05)
    for n, color in (("screen", black), ("joystick", black), ("amplifier", (.15, .2, .5)), ("ESP32-S3", (.2, .2, .22)),
                     ("batteries", black), ("speaker", black)):
        solids[n] = (things[n], color, 0)
    solids["picture"] = (lit, (.25, .45, .75), 0)
    apart = {"shell": 46, "bottom": -30, "door": -56, "batteries": -40, "speaker": 26, "screen": 14, "picture": 14, "ESP32-S3": -10}
    with tempfile.TemporaryDirectory() as tmp:
        for n, (p, c, _) in solids.items():
            write_wrl(p, os.path.join(tmp, n + ".wrl"), c)
            write_wrl(p.translate((0, 0, apart.get(n, 62 if n in BUTTONS else 0))), os.path.join(tmp, n + "_x.wrl"), c)
        with open(os.path.join(tmp, "scene.py"), "w") as f:
            f.write(SCENE)

        def draw(name, end, view, zoom):
            path = os.path.join(tmp, name + ".kicad_pcb")
            files = json.dumps([os.path.join(tmp, n + end + ".wrl") for n in solids])
            subprocess.run(["python3", os.path.join(tmp, "scene.py"), os.path.join(ROOT, "pcb", "handheld_game_system.kicad_pcb"),
                            path, files], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            out = os.path.join(docs, name + ".png")
            subprocess.run(["kicad-cli", "pcb", "render", "--side", "top", "--perspective", "--rotate", view, "--zoom", zoom,
                            "--quality", "basic", "-w", "1000", "-h", "1200", "-o", out, path], check=True, stdout=subprocess.DEVNULL)
            im = Image.open(out).convert("RGBA")            # white background instead of a see-through one
            Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB").save(out)

        views = (("front", "", "0,0,0", ".75"), ("closed", "", "325,0,330", ".7"), ("back", "", "145,0,210", ".7"),
                 ("exploded", "_x", "300,0,40", ".5"))
        with ThreadPoolExecutor(len(views)) as pool:
            list(pool.map(lambda v: draw(*v), views))


if __name__ == "__main__":
    parts = {"shell": shell(), "bottom": bottom(), "door": door(), **{n: button(n) for n in BUTTONS}}
    things = contents()
    errors = check(parts, things)
    stl = os.path.join(HERE, "stl")
    os.makedirs(stl, exist_ok=True)
    for n, p in parts.items():
        q = p if n in ("bottom", "door") else p.rotate((180, 0, 0))      # printed face down
        b = q.bounding_box()
        q = q.translate((-(b[0] + b[3]) / 2, -(b[1] + b[4]) / 2, -b[2]))
        name = f"button-{n.lower()}" if n in BUTTONS else n
        write_stl(q, os.path.join(stl, name + ".stl"))
        print(f"{name:13} {b[3] - b[0]:6.1f} x {b[4] - b[1]:5.1f} x {b[5] - b[2]:5.1f} mm, {p.volume() / 1000:5.1f} cm3")
    print(f"closed: {TOP - Z_BOTTOM:.1f} mm thick, without the buttons and joystick")
    if errors:
        raise SystemExit("PROBLEMS:\n  " + "\n  ".join(errors))
    print("OK: every part is one closed solid, nothing overlaps, the loaded PCB slides in from below")
    if shutil.which("kicad-cli"):
        pictures(parts, things)
        print("wrote docs/case")
