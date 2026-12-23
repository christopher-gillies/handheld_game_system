#!/usr/bin/env python3
"""Draws the breadboard layout and the plain schematic (SVG and PNG).

    python3 hardware/draw.py

WIRES below is the one list of breadboard wires: the drawing, the build sheet and
check_wiring.py all use it. PNGs need Chromium. Drawing style from PitchDetector.
"""
import math, os, shutil, subprocess, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
P = 22
RED, ORG, BLK, YEL, GRN, BLU, PUR, CYN, PNK, BRN, LIM, SLT, GRY = (
    '#c62222', '#d9660a', '#222', '#b58100', '#0f7a50', '#1f5fd0', '#7a3fb5', '#12879a',
    '#c2458b', '#8b5a2b', '#6b8e00', '#3d5a6c', '#8a9097')
F = 'font-family="Arial,Helvetica,sans-serif"'


def T(x, y, s, size=14, a='start', w='400', c='#111', rot=None):
    r = f' transform="rotate({rot} {x} {y})"' if rot is not None else ''
    return f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{a}" font-weight="{w}" fill="{c}" {F}{r}>{s}</text>'
def R(x, y, w, h, f, s='none', r=0, sw=1.5): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}" stroke="{s}" stroke-width="{sw}"/>'
def C(x, y, r, f, s='none', sw=1.5): return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" stroke="{s}" stroke-width="{sw}"/>'
def L(p, c='#111', w=2.2, r=0, halo=False):
    d = f'M{p[0][0]},{p[0][1]}'
    for i in range(1, len(p) - 1):
        (a, b), (x, y), (e, f) = p[i-1], p[i], p[i+1]
        l1, l2 = math.hypot(a-x, b-y), math.hypot(e-x, f-y)
        if not l1 or not l2: continue
        q = min(r, l1/2, l2/2)
        d += f' L{x+(a-x)/l1*q:.1f},{y+(b-y)/l1*q:.1f} Q{x},{y} {x+(e-x)/l2*q:.1f},{y+(f-y)/l2*q:.1f}'
    d += f' L{p[-1][0]},{p[-1][1]}'
    o = f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{w+3}" stroke-linecap="round"/>' if halo else ''
    return o + f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
def tag(x, y, s, c='#111'): return R(x, y-13, len(s)*7.6+12, 19, '#fff', c, 4, 1.2) + T(x+6, y+1.5, s, 13, w='700', c=c)
def svg(w, h, b): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{R(0,0,w,h,"#fff")}{b}</svg>'


# ------------------------------------------------------------ positions ---
BY, N = 230, 30
STEP = dict(zip('abcdefghij', (0, 1, 2, 3, 4, 7, 8, 9, 10, 11)))   # columns, in 0.1 inch steps
A1 = 640                               # x of column a, board 1
A2 = A1 + 11*P + 10*P                  # board 2: the ESP32's rows are 1.0 inch apart
RAIL = {'L+': A1 - 4*P + 8, 'L-': A1 - 3*P + 8}
def X(b, c): return RAIL[c] if c in RAIL else (A1 if b == 1 else A2) + STEP[c]*P
def Y(r): return BY + r*P

# Freenove ESP32-S3 WROOM, antenna end first: left row in board 1 column j, right row in board 2 column a
ESP_L = ['3V3', 'EN', '4', '5', '6', '7', '15', '16', '17', '18', '8', '3', '46', '9', '10', '11', '12', '13', '14', '5V']
ESP_R = ['TX', 'RX', '1', '2', '42', '41', '40', '39', '38', '37', '36', '35', '0', '45', '48', '47', '21', '20', '19', 'GND']
# The amp and the screen plug into the ESP32's own rows, so most of their pins need no wire
AMP = ['LRC', 'BCLK', 'DIN', 'GAIN', 'SD', 'GND', 'VIN']                      # board 2, column e, rows 15 to 21
AMP_ROW = 15
SCREEN = ['VCC', 'GND', 'CS', 'RESET', 'DC', 'SDI', 'SCK', 'LED', 'SDO', 'T_CLK', 'T_CS', 'T_DIN', 'T_DO', 'T_IRQ']
SCREEN_ROW = 20                        # board 1, column f, VCC in row 20 and going up
JOY = ['GND', '+5V', 'VRx', 'VRy', 'SW']                                      # a straight strip of 5 to rows 3 to 7
# Buttons on board 2: name -> the two columns, signal row, ground row
BUTTONS = {'START': ('ef', 23, 25), 'SELECT': ('ad', 27, 25), 'A': ('gj', 26, 28), 'B': ('ef', 30, 28)}
JX, JY = 720, 52
def XY(end):
    if end[0] == 'JOY': return JX, JY + JOY.index(end[1])*P
    return X(end[0], end[1]), Y(end[2])


# ---------------------------------------------------------------- wires ---
I1, E2, BUS = X(1, 'i'), X(2, 'e'), Y(N) + 32
def joy(k, col, name, frm, t):         # the five run side by side, up and to the left
    x = I1 + 10 - 9*k
    return ((1, 'i', 3+k), ('JOY', JOY[k]), [(x, Y(3+k)), (x, JY + k*P)], col, name, frm, t, .5)


# (from, to, corner points, color, color name, from in words, to in words, badge position along the wire)
WIRES = [
    # Power and ground
    ((2, 'b', 20), (1, 'i', 19), [(X(2, 'b'), Y(22)), (I1-11, Y(22)), (I1-11, Y(19))], BLK, 'black', 'Board 2 b20 (ESP32 GND)', '<b>Board 1</b> i19 (screen GND)', .5),
    ((1, 'i', 20), (2, 'b', 21), [(I1, Y(23)), (X(2, 'b'), Y(23))], RED, 'red', '<b>Board 1</b> i20 (ESP32 5V)', 'Board 2 b21 (amp VIN)', .5),
    # Buttons
    ((2, 'c', 20), (2, 'g', 25), [(X(2, 'c'), Y(21.9)), (X(2, 'g'), Y(21.9))], BLK, 'black', 'c20 (ESP32 GND)', 'g25 (START, SELECT)', .8),
    ((1, 'h', 19), (2, 'a', 28), [(X(1, 'h'), Y(28))], BLK, 'black', '<b>Board 1</b> h19 (ground)', 'Board 2 a28 (A, B)', .6),
    ((2, 'e', 3), (2, 'd', 23), [(A2+53, Y(3)), (A2+53, Y(23))], PUR, 'purple', 'e3 (GPIO 1)', 'd23 (START)', .3),
    ((2, 'e', 5), (2, 'f', 26), [(A2+63, Y(5)), (A2+63, Y(22.35)), (X(2, 'g')+11, Y(22.35)), (X(2, 'g')+11, Y(26))], GRN, 'green', 'e5 (GPIO 42)', 'f26 (A)', .35),
    ((2, 'e', 6), (2, 'j', 30), [(A2+73, Y(6)), (A2+73, Y(22.8)), (X(2, 'j')+34, Y(22.8)), (X(2, 'j')+34, Y(30))], BLU, 'blue', 'e6 (GPIO 41)', 'j30 (B)', .4),
    ((1, 'i', 9), (2, 'e', 27), [(I1+12, Y(9)), (I1+12, Y(29)), (X(2, 'd')+8, Y(29)), (X(2, 'd')+8, Y(27))], CYN, 'cyan', '<b>Board 1</b> i9 (GPIO 17)', 'Board 2 e27 (SELECT)', .6),
    # Joystick: one flat strip, in the module's own order
    joy(0, BLK, 'black', 'i3 (GPIO 4)', 'Joystick GND'),
    joy(1, ORG, 'orange', 'i4 (GPIO 5, 3.3 V)', 'Joystick +5V'),
    joy(2, YEL, 'yellow', 'i5 (GPIO 6)', 'Joystick VRx'),
    joy(3, BRN, 'brown', 'i6 (GPIO 7)', 'Joystick VRy'),
    joy(4, PNK, 'pink', 'i7 (GPIO 15)', 'Joystick SW'),
]
GROUPS = {'power': range(1, 3), 'buttons': range(3, 9), 'joystick': range(9, 14)}
_holes = [e for w in WIRES for e in w[:2]]
_holes += [(2, 'e', AMP_ROW+i) for i in range(7)] + [(1, 'f', SCREEN_ROW-i) for i in range(14)]
_holes += [(2, c, r) for cols, *rows in BUTTONS.values() for c in cols for r in rows]
_holes += [(1, 'j', r) for r in range(1, 21)] + [(2, 'a', r) for r in range(1, 21)]
assert len(set(_holes)) == len(_holes), 'two things share a hole'


# --------------------------------------------------------------- pictures ---
def board(b):
    a, j = X(b, 'a'), X(b, 'j')
    x0, x1 = (RAIL['L+'] - 22, j + 26) if b == 1 else (a - 26, j + 26)
    s = R(x0, BY-18, x1-x0, (N+1)*P+36, '#f6f3ec', '#b9b3a5', 6) + R(X(b, 'e')+P*1.1, BY-18, P*.8, (N+1)*P+36, '#e4dfd2')
    if b == 1:
        for c, k, col, t in (('L+', -12, RED, '+'), ('L-', 12, BLU, '−')):
            s += L([(RAIL[c]+k, BY+22), (RAIL[c]+k, Y(N))], col, 2) + T(RAIL[c]+k, BY+14, t, 18, 'middle', '700', col)
            s += ''.join(R(RAIL[c]-3.5, Y(r)-3.5, 7, 7, '#8d8778', r=1) for r in range(2, N+1) if r % 6 != 1)
    for c in STEP:
        s += T(X(b, c), BY+4, c, 12, 'middle', c='#666') + ''.join(R(X(b, c)-3.5, Y(r)-3.5, 7, 7, '#8d8778', r=1) for r in range(1, N+1))
    return s + ''.join(T(a-9, Y(r)+4, r, 10, 'end', c='#666') + T(j+9, Y(r)+4, r, 10, c='#666') for r in range(1, N+1))


def esp():
    x0, x1 = X(1, 'j'), X(2, 'a'); m = (x0+x1)/2
    s = R(x0-9, Y(1)-14, x1-x0+18, 19*P+28, '#1b1b1f', '#000', 5) + R(m-78, Y(1)-3*P, 156, 9*P, '#c4c4c4', '#777', 3)
    s += R(m-78, Y(1)-3*P, 156, 2.3*P, '#222', '#000', 3) + T(m, Y(1)-1.7*P, 'antenna', 12, 'middle', c='#ddd')
    s += T(m, Y(4), 'ESP32-S3', 16, 'middle', '700') + T(m, Y(5), 'WROOM', 13, 'middle') + T(m, Y(9), 'Freenove', 14, 'middle', '700', '#fff')
    s += C(m+52, Y(15), 9, '#ddd', '#777') + T(m+36, Y(15)+4, 'BOOT = OPTION', 10, 'end', '700', '#fff')
    for k in (-42, 42): s += R(m+k-27, Y(18)-6, 54, 2.6*P+12, '#b5b5b5', '#666', 4) + T(m+k, Y(19)+8, 'USB-C', 11, 'middle', '700')
    for names, x, a, k, off in ((ESP_L, x0, 'start', 9, {'EN', '16', '18', '8', '3'}), (ESP_R, x1, 'end', -9, {'TX', 'RX', '2', '40', '39', '38', '37', '36', '35', '0', '45', '20'})):
        for i, n in enumerate(names, 1):
            on = n not in off
            s += C(x, Y(i), 4.5, '#e0b040' if on else '#8a8f96') + T(x+k, Y(i)+4, n, 11, a, '700' if on else '400', '#fff' if on else '#a5a5ad')
    return s


def button(name):
    cols, r1, r2 = BUTTONS[name]; x, y = X(2, cols[0]), Y(min(r1, r2))
    s = ''.join(C(X(2, c), Y(q), 4.5, '#ddd', '#555') for c in cols for q in (r1, r2))
    return s + R(x+4, y-4, 3*P-8, 2*P+8, '#3a3f47', '#111', 5) + C(x+1.5*P, y+P, 19, '#e8e2d0', '#999') + T(x+1.5*P, y+P+3.5, name, 9 if len(name) > 1 else 15, 'middle', '700')


def joystick():
    s = R(JX-150, JY-20, 164, 5*P+18, '#24262b', '#000', 8) + C(JX-95, JY+2*P, 40, '#3b3e45', '#111', 2) + C(JX-95, JY+2*P, 23, '#54585f', '#222', 2)
    for i, n in enumerate(JOY): s += C(JX, JY+i*P, 5, '#e0b040') + T(JX-10, JY+i*P+4, n, 11, 'end', '700', '#fff')
    return s + T(JX-160, JY+2*P+5, 'Joystick', 14, 'end', '700')


def amp():
    x, y = E2, Y(AMP_ROW); s = R(x-10, y-14, 170, 7*P+6, '#3b2466', '#221340', 8)
    for i, n in enumerate(AMP):
        u = n != 'GAIN'; s += C(x, y+i*P, 5, '#e0b040' if u else '#8a8f96') + T(x+11, y+i*P+4, n, 11, c='#fff' if u else '#a99cc4', w='700' if u else '400')
    s += T(x+82, y+30, 'MAX98357A', 12, 'middle', '700', '#fff') + T(x+78, y+46, 'I2S amp', 12, 'middle', c='#fff')
    e, q = x+138, x+270; s += R(e-14, y+36, 34, 62, '#2f9e4f', '#1b6430', 3)
    for k, t, c in ((52, '−', BLK), (82, '+', RED)): s += C(e+3, y+k, 7, '#ccc', '#666') + T(e-22, y+k+5, t, 15, 'middle', '700', '#fff') + L([(e+3, y+k), (q, y+k)], c, 4)
    return s + R(q-46, y+10, 92, 114, '#1a1a1a', '#000', 6) + C(q, y+67, 38, '#333', '#555') + C(q, y+67, 22, '#c4c8cc', '#888') + T(q, y+144, 'Speaker, 4–8 Ω', 13, 'middle', '700')


def screen():     # real size on the breadboard's scale: 86 x 50 mm, pins 2.1 mm from the edge
    x, y0 = X(1, 'f'), Y(SCREEN_ROW-13); k = P/2.54
    r, w, t, h = x+2.1*k, 86*k, y0-8.5*k, 50*k; l = r-w
    s = R(l, t, w, h, '#c5302b', '#7d1916', 8)
    for a in (l+4*k, r-3.3*k):
        for b in (t+3.3*k, t+h-3.3*k): s += C(a, b, 9, '#fff', '#7d1916')
    for i, n in enumerate(SCREEN):
        u = i < 8; y = Y(SCREEN_ROW-i)
        s += C(x, y, 5, '#e0b040' if u else '#8a8f96') + T(x-9, y+4, n, 11, 'end', c='#fff' if u else '#f0b5b2', w='700' if u else '400')
    a, b = l+7*k, t+2; s += R(a, b, 69*k, h-4, '#0b0b0b', '#eee', 3, 4)
    return s + T(a+34*k, b+190, '2.8" screen, 320x240', 26, 'middle', '700', '#4dbeff') + T(a+34*k, b+222, 'ILI9341. Its 14 pins plug straight into column f, rows 7 to 20,', 14, 'middle', c='#bbb') + T(a+34*k, b+242, 'next to the ESP32. It covers most of board 1.', 14, 'middle', c='#bbb')


def path(w): return [XY(w[0]), *w[2], XY(w[1])]
def along(p, t):
    d = [math.dist(a, b) for a, b in zip(p, p[1:])]; left = t*sum(d)
    for (a, b), n in zip(zip(p, p[1:]), d):
        if n and left <= n: return a[0]+(b[0]-a[0])*left/n, a[1]+(b[1]-a[1])*left/n
        left -= n
    return p[-1]


PARTS = {'boards': lambda: board(1) + board(2), 'esp': esp, 'buttons': lambda: ''.join(button(b) for b in BUTTONS),
         'joystick': joystick, 'amp': amp, 'screen': screen}


def picture(bold=(), faint=(), parts=PARTS, badges=False):
    """The layout with the asked-for parts and wires (numbers from 1)."""
    s, b = ''.join(PARTS[k]() for k in parts), ''
    for n, w in enumerate(WIRES, 1):
        p = path(w)
        if n in bold:
            s += L(p, w[3], 5, 9, True) + C(*p[0], 4.5, w[3], '#fff') + C(*p[-1], 4.5, w[3], '#fff')
            if badges:
                x, y = along(p, w[7]); b += C(x, y, 10, '#fff', w[3], 2) + T(x, y+4, n, 11, 'middle', '700')
        elif n in faint: s += L(p, '#c4c4c4', 3, 9)
    return s + b


def breadboard():
    s = T(35, 42, 'Handheld game system: breadboard layout', 24, w='700')
    s += T(35, 66, f'{len(WIRES)} wires, no loose components.', 14, c='#444') + T(35, 86, 'Powered by USB. For use with NES emulator.', 14, c='#444')
    s += picture(range(1, len(WIRES)+1), parts=('boards', 'screen', 'esp', 'buttons', 'joystick', 'amp'))
    s += T(X(2, 'f'), BY-28, 'Board 2', 16, w='700') + T(RAIL['L+']-32, Y(30)+4, 'Board 1', 16, 'end', '700')
    y = Y(26)
    for t in ('Load the test program before plugging in the screen:', 'other programs could drive a pin that is grounded here.', '',
              'Take off the rail strips between the two boards, so the', 'ESP32 can reach across. Rest the free end of the screen', 'on something of the same height.', '',
              'The amp uses the ESP32’s USB pins. Use the USB-C port', 'where the test program’s text appears, never the other one.'):
        s += T(35, y, t, 14); y += 21
    return svg(1540, 1010, s)


# -------------------------------------------------------- plain schematic ---
def gnd(x, y): return L([(x, y), (x, y+14)]) + ''.join(L([(x-k, y+14+i*6), (x+k, y+14+i*6)]) for i, k in enumerate((14, 9, 4)))
def rail(x, y, v): return L([(x, y), (x, y-14)]) + L([(x-12, y-14), (x+12, y-14)], w=3) + T(x, y-21, v, 14, 'middle', '700')


def schematic():
    s = T(35, 42, 'Handheld game system: schematic', 24, w='700') + T(35, 66, 'Breadboard version, powered by USB. For use with NES emulator.', 14, c='#444')
    ux, uw = 540, 220
    s += R(ux, 150, uw, 770, '#eef8fa', '#111', 2, 2.2) + T(ux-8, 142, 'U1', 16, 'end', '700')
    s += T(ux+142, 630, 'ESP32-S3', 18, 'middle', '700') + T(ux+142, 652, 'Freenove WROOM', 13, 'middle') + T(ux+142, 674, 'microSD slot built in', 12, 'middle', c='#444') + T(ux+142, 691, '(GPIO 38, 39, 40)', 12, 'middle', c='#444')
    s += rail(ux+60, 150, '+5V') + T(ux+60, 170, '5V', 14, 'middle')
    s += gnd(ux+uw/2, 920) + T(ux+uw/2, 910, 'GND', 14, 'middle') + T(ux+uw/2, 972, 'Powered by its USB port', 12, 'middle', c='#444')
    # joystick
    s += R(110, 190, 170, 270, '#fdf3f8', '#111', 2, 2.2) + T(280, 180, 'JOY1', 16, 'end', '700') + T(165, 330, 'Joystick', 15, 'middle', '700')
    for y, a, b in ((225, 'GND', '4'), (275, '+5V', '5'), (325, 'VRx', '6'), (375, 'VRy', '7'), (425, 'SW', '15')):
        s += L([(280, y), (ux, y)]) + T(272, y+5, a, 13, 'end') + T(ux+9, y+5, 'GPIO '+b, 14)
    s += T(410, 217, 'held at 0 V', 12, 'middle', c='#444') + T(410, 267, 'held at 3.3 V', 12, 'middle', c='#444')
    # buttons
    for i, (n, g) in enumerate((('A', '42'), ('B', '41'), ('START', '1'), ('SELECT', '17'), ('OPTION', '0'))):
        y = 530 + 84*i
        s += L([(ux, y), (350, y)]) + C(346, y, 4, '#fff', '#111', 2) + C(300, y, 4, '#fff', '#111', 2) + L([(296, y), (230, y)]) + gnd(230, y)
        s += L([(298, y-12), (348, y-12)], w=3) + L([(323, y-12), (323, y-24)]) + T(323, y-32, n, 15, 'middle', '700') + T(ux+9, y+5, 'GPIO '+g, 14)
    s += T(110, 940, 'OPTION is the ESP32 board’s own BOOT button. All use the ESP32’s pull-ups.', 12, c='#444')
    # screen
    s += R(980, 180, 230, 390, '#fffbea', '#111', 2, 2.2) + T(1210, 170, 'LCD1', 16, 'end', '700') + T(1140, 350, 'ILI9341', 15, 'middle', '700') + T(1140, 370, '2.8" screen', 13, 'middle') + T(1140, 388, '320x240 SPI', 12, 'middle')
    s += rail(1030, 180, '+5V') + T(1030, 200, 'VCC', 13, 'middle') + gnd(1095, 570) + T(1095, 560, 'GND', 13, 'middle')
    for i, (g, n) in enumerate((('13', 'CS'), ('12', 'RESET'), ('11', 'DC'), ('10', 'SDI (MOSI)'), ('9', 'SCK'), ('46', 'LED'), ('18', 'T_CS'))):
        y = 235 + 47*i; s += L([(ux+uw, y), (980, y)]) + T(ux+uw-9, y+5, 'GPIO '+g, 14, 'end') + T(989, y+5, n, 13)
    s += T(980, 628, 'GPIO 18 holds T_CS high, so touch stays off.', 12, c='#444')
    # amp
    s += R(980, 720, 170, 175, '#f4effb', '#111', 2, 2.2) + T(975, 712, 'U2', 16, 'end', '700') + T(1082, 790, 'MAX98357A', 14, 'middle', '700') + T(1082, 808, 'I2S amp', 12, 'middle')
    s += rail(1065, 720, '+5V') + T(1065, 738, 'VIN', 13, 'middle') + gnd(1065, 895) + T(1065, 887, 'GND', 13, 'middle')
    for y, g, n in ((750, '48', 'LRC'), (785, '47', 'BCLK'), (820, '21', 'DIN'), (855, '19', 'SD')): s += L([(ux+uw, y), (980, y)]) + T(ux+uw-9, y+5, 'GPIO '+g, 14, 'end') + T(987, y+5, n, 13)
    s += T(1142, 768, '+', 16, 'end', '700') + T(1142, 828, '−', 16, 'end', '700') + L([(1150, 762), (1230, 762), (1230, 780)]) + L([(1150, 822), (1230, 822), (1230, 805)])
    s += R(1218, 778, 24, 30, '#fff', '#111', 0, 2.2) + '<path d="M1242,778 L1270,756 V830 L1242,808 Z" fill="#fff" stroke="#111" stroke-width="2.2"/>' + T(1258, 735, 'LS1', 16, 'middle', '700') + T(1250, 853, 'Speaker, 4–8 Ω', 13, 'middle')
    return svg(1330, 1000, s)


def chromium(*args):
    exe = shutil.which('chromium') or shutil.which('chromium-browser') or shutil.which('google-chrome')
    assert exe, 'Chromium not found'
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([exe, '--headless', '--disable-gpu', f'--user-data-dir={d}', *args], check=True, timeout=60, stderr=subprocess.DEVNULL)


def main():
    for name, s in (('breadboard', breadboard()), ('schematic', schematic())):
        f = os.path.join(HERE, name)
        with open(f + '.svg', 'w') as out: out.write(s)
        w, h = s.split('viewBox="0 0 ')[1].split('"')[0].split()
        chromium('--hide-scrollbars', '--force-device-scale-factor=2', f'--window-size={w},{h}', f'--screenshot={f}.png', 'file://' + f + '.svg')
        print('wrote', f + '.svg and .png')


if __name__ == '__main__':
    main()
