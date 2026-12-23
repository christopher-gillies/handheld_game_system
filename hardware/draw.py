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
BY, N = 400, 30
STEP = dict(zip('abcdefghij', (0, 1, 2, 3, 4, 7, 8, 9, 10, 11)))   # columns, in 0.1 inch steps
A1 = 250                               # x of column a, board 1
A2 = A1 + 11*P + 10*P                  # board 2: the ESP32's rows are 1.0 inch apart
RAIL = {'L+': A1 - 4*P + 8, 'L-': A1 - 3*P + 8}
def X(b, c): return RAIL[c] if c in RAIL else (A1 if b == 1 else A2) + STEP[c]*P
def Y(r): return BY + r*P

# Freenove ESP32-S3 WROOM, antenna end first: left row in board 1 column j, right row in board 2 column a
ESP_L = ['3V3', 'EN', '4', '5', '6', '7', '15', '16', '17', '18', '8', '3', '46', '9', '10', '11', '12', '13', '14', '5V']
ESP_R = ['TX', 'RX', '1', '2', '42', '41', '40', '39', '38', '37', '36', '35', '0', '45', '48', '47', '21', '20', '19', 'GND']
AMP = ['LRC', 'BCLK', 'DIN', 'GAIN', 'SD', 'GND', 'VIN']                      # board 2, column j, from row 22
AMP_ROW = 22
JOY = ['SW', 'VRy', 'VRx', '+5V', 'GND']                                      # drawn upside down: fewer crossings
SCREEN = ['VCC', 'GND', 'CS', 'RESET', 'DC', 'SDI', 'SCK', 'LED', 'SDO', 'T_CLK', 'T_CS', 'T_DIN', 'T_DO', 'T_IRQ']
BUTTONS = [('A', 2), ('B', 7), ('START', 12), ('SELECT', 17), ('OPTION', 22)]  # board 1, legs in b and e, rows r and r+2
JX, JY, SX, SY = 330, 140, 850, 1150
def XY(end):
    if end[0] == 'JOY': return JX, JY + JOY.index(end[1])*P
    if end[0] == 'SCREEN': return SX, SY + SCREEN.index(end[1])*P
    return X(end[0], end[1]), Y(end[2])


# ---------------------------------------------------------------- wires ---
F1, E1, E2 = X(1, 'f'), X(1, 'e'), X(2, 'e')
BUS = Y(N) + 44                        # the lane just below the boards
def button_wire(row, r, x):            # ESP row -> left, along the gap above the button, down to a
    return [(x, Y(row)), (x, Y(r-1)), (X(1, 'a'), Y(r-1))]
def down(x, row, pin): return [(x, Y(row)), (x, XY(('SCREEN', pin))[1])]
def up(x, row, pin): return [(x, Y(row)), (x, XY(('JOY', pin))[1])]


def _g(r, k):
    a, b = (1, 'a', r+2), (1, 'L-', k)
    return (a, b, [], BLK, 'black', f'a{r+2} (button)', 'Left − rail', .5)


# (from, to, corner points, color, color name, from in words, to in words, badge position along the wire)
WIRES = [
    # Board 1: ground and buttons
    ((2, 'b', 20), (1, 'L-', 30), [(X(2, 'b'), BUS), (RAIL['L-'], BUS)], BLK, 'black', 'Board 2 b20 (ESP32 GND)', 'Board 1 left − rail', .75),
    ((1, 'f', 5), (1, 'a', 2), button_wire(5, 2, E1+16), GRN, 'green', 'f5 (GPIO 6)', 'a2 (A)', .75),
    _g(2, 4),
    ((1, 'f', 6), (1, 'a', 7), [(X(1, 'a'), Y(6))], GRN, 'green', 'f6 (GPIO 7)', 'a7 (B)', .62),
    _g(7, 9),
    ((1, 'f', 7), (1, 'a', 12), button_wire(7, 12, E1+16), GRN, 'green', 'f7 (GPIO 15)', 'a12 (START)', .8),
    _g(12, 14),
    ((1, 'f', 8), (1, 'a', 17), button_wire(8, 17, E1+28), GRN, 'green', 'f8 (GPIO 16)', 'a17 (SELECT)', .85),
    _g(17, 20),
    ((1, 'f', 11), (1, 'a', 22), button_wire(11, 22, E1+40), GRN, 'green', 'f11 (GPIO 8)', 'a22 (OPTION)', .85),
    _g(22, 24),
    # Joystick
    ((1, 'f', 1), ('JOY', '+5V'), up(F1, 1, '+5V'), ORG, 'orange', '<b>f1 (ESP32 3V3)</b>', 'Joystick <b>+5V</b> pin', .5),
    ((1, 'L-', 3), ('JOY', 'GND'), [(RAIL['L-'], BY-48), (JX+30, BY-48), (JX+30, JY+4*P)], BLK, 'black', 'Left − rail', 'Joystick GND', .45),
    ((1, 'f', 3), ('JOY', 'VRx'), up(F1+14, 3, 'VRx'), YEL, 'yellow', 'f3 (GPIO 4)', 'Joystick VRx', .6),
    ((1, 'f', 4), ('JOY', 'VRy'), up(F1+28, 4, 'VRy'), BRN, 'brown', 'f4 (GPIO 5)', 'Joystick VRy', .7),
    ((2, 'c', 3), ('JOY', 'SW'), up(X(2, 'c'), 3, 'SW'), PNK, 'pink', 'Board 2 c3 (GPIO 1)', 'Joystick SW', .7),
    # Amp
    ((2, 'e', 5), (2, 'f', 22), [(E2+36, Y(5)), (E2+36, Y(22))], LIM, 'lime', 'e5 (GPIO 42)', 'f22 (amp LRC)', .25),
    ((2, 'e', 6), (2, 'f', 23), [(E2+24, Y(6)), (E2+24, Y(23))], SLT, 'dark gray', 'e6 (GPIO 41)', 'f23 (amp BCLK)', .4),
    ((1, 'f', 10), (2, 'f', 24), [(F1+42, Y(10)), (F1+42, BY-74), (E2+50, BY-74), (E2+50, Y(24))], GRY, 'gray', '<b>Board 1</b> f10 (GPIO 18)', 'f24 (amp DIN)', .4),
    ((2, 'e', 20), (2, 'f', 27), [(E2+12, Y(20)), (E2+12, Y(27))], BLK, 'black', 'e20 (ESP32 GND)', 'f27 (amp GND)', .55),
    ((1, 'f', 20), (2, 'f', 28), [(F1-14, Y(20)), (F1-14, Y(28))], RED, 'red', '<b>Board 1</b> f20 (ESP32 5V)', 'f28 (amp VIN)', .5),
    # Screen
    ((1, 'g', 20), ('SCREEN', 'VCC'), down(F1+22, 20, 'VCC'), RED, 'red', 'g20 (ESP32 5V)', 'Screen VCC', .75),
    ((2, 'c', 20), ('SCREEN', 'GND'), down(X(2, 'c'), 20, 'GND'), BLK, 'black', '<b>Board 2</b> c20 (ESP32 GND)', 'Screen GND', .6),
    ((1, 'f', 15), ('SCREEN', 'CS'), down(F1+64.5, 15, 'CS'), CYN, 'cyan', 'f15 (GPIO 10)', 'Screen CS', .8),
    ((1, 'f', 19), ('SCREEN', 'RESET'), down(F1+32.5, 19, 'RESET'), SLT, 'dark gray', 'f19 (GPIO 14)', 'Screen RESET', .77),
    ((1, 'f', 14), ('SCREEN', 'DC'), down(F1+75, 14, 'DC'), PUR, 'purple', 'f14 (GPIO 9)', 'Screen DC', .85),
    ((1, 'f', 16), ('SCREEN', 'SDI'), down(F1+54, 16, 'SDI'), GRN, 'green', 'f16 (GPIO 11)', 'Screen SDI (MOSI)', .82),
    ((1, 'f', 17), ('SCREEN', 'SCK'), down(F1+43, 17, 'SCK'), BLU, 'blue', 'f17 (GPIO 12)', 'Screen SCK', .85),
    ((2, 'd', 17), ('SCREEN', 'LED'), down(X(2, 'd')+4, 17, 'LED'), PNK, 'pink', '<b>Board 2</b> d17 (GPIO 21)', 'Screen LED', .75),
]
GROUPS = {'buttons': range(1, 12), 'joystick': range(12, 17), 'amp': range(17, 22), 'screen': range(22, 30)}
_holes = [e for w in WIRES for e in w[:2]]
assert len(set(_holes)) == len(_holes), 'two wires share a hole'
assert not any(e[1] in RAIL and e[2] % 6 == 1 for e in _holes), 'a wire ends where the rail has no hole'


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
    for k in (-42, 42): s += R(m+k-27, Y(18)-6, 54, 2.6*P+12, '#b5b5b5', '#666', 4) + T(m+k, Y(19)+8, 'USB-C', 11, 'middle', '700')
    used = {e[2] for w in WIRES for e in w[:2] if e[0] == 1 and e[1] in 'fghi'}, {e[2] for w in WIRES for e in w[:2] if e[0] == 2 and e[1] in 'abcde'}
    for names, x, a, k, u in ((ESP_L, x0, 'start', 9, used[0]), (ESP_R, x1, 'end', -9, used[1])):
        for i, n in enumerate(names, 1):
            on = i in u
            s += C(x, Y(i), 4.5, '#e0b040' if on else '#8a8f96') + T(x+k, Y(i)+4, n, 11, a, '700' if on else '400', '#fff' if on else '#a5a5ad')
    return s


def button(name, r):
    x, y = X(1, 'b'), Y(r); s = ''
    for c in 'be':
        for q in (r, r+2): s += C(X(1, c), Y(q), 4.5, '#ddd', '#555')
    return s + R(x+4, y-4, 3*P-8, 2*P+8, '#3a3f47', '#111', 5) + C(x+1.5*P, y+P, 19, '#e8e2d0', '#999') + T(x+1.5*P, y+P+3.5, name, 9 if len(name) > 1 else 15, 'middle', '700')


def joystick():
    s = R(JX-150, JY-24, 164, 5*P+26, '#24262b', '#000', 8) + C(JX-95, JY+2*P, 44, '#3b3e45', '#111', 2) + C(JX-95, JY+2*P, 25, '#54585f', '#222', 2)
    for i, n in enumerate(JOY): s += C(JX, JY+i*P, 5, '#e0b040') + T(JX-10, JY+i*P+4, n, 11, 'end', '700', '#fff')
    return s + T(JX-68, JY-34, 'Joystick (drawn upside down)', 14, 'middle', '700')


def amp():
    x, y = X(2, 'j'), Y(AMP_ROW); s = R(x-10, y-22, 170, 7*P+20, '#3b2466', '#221340', 8)
    for i, n in enumerate(AMP):
        u = n not in ('GAIN', 'SD'); s += C(x, y+i*P, 5, '#e0b040' if u else '#8a8f96') + T(x+11, y+i*P+4, n, 11, c='#fff' if u else '#a99cc4', w='700' if u else '400')
    s += T(x+82, y+30, 'MAX98357A', 12, 'middle', '700', '#fff') + T(x+78, y+46, 'I2S amp', 12, 'middle', c='#fff')
    e, q = x+138, x+250; s += R(e-14, y+36, 34, 62, '#2f9e4f', '#1b6430', 3)
    for k, t, c in ((52, '−', BLK), (82, '+', RED)): s += C(e+3, y+k, 7, '#ccc', '#666') + T(e-22, y+k+5, t, 15, 'middle', '700', '#fff') + L([(e+3, y+k), (q, y+k)], c, 4)
    return s + R(q-46, y+10, 92, 114, '#1a1a1a', '#000', 6) + C(q, y+67, 38, '#333', '#555') + C(q, y+67, 22, '#c4c8cc', '#888') + T(q, y+144, 'Speaker, 4–8 Ω', 13, 'middle', '700')


def screen():
    s = R(SX-16, SY-46, 520, 14*P+70, '#c5302b', '#7d1916', 10)
    for x, y in ((SX+16, SY-28), (SX+16, SY+14*P+6), (SX+488, SY-28), (SX+488, SY+14*P+6)): s += C(x, y, 8, '#fff', '#7d1916')
    for i, n in enumerate(SCREEN):
        u = i < 8; s += C(SX, SY+i*P, 5, '#e0b040' if u else '#8a8f96') + T(SX+11, SY+i*P+4, n, 11, c='#fff' if u else '#f0b5b2', w='700' if u else '400')
    a, b = SX+72, SY-32; s += R(a, b, 392, 14*P+42, '#0b0b0b', '#eee', 3, 5)
    return s + T(a+196, b+160, '2.8" screen, 320x240', 24, 'middle', '700', '#4dbeff') + T(a+196, b+190, 'ILI9341, SPI (front view)', 16, 'middle', c='#bbb')


def path(w): return [XY(w[0]), *w[2], XY(w[1])]
def along(p, t):
    d = [math.dist(a, b) for a, b in zip(p, p[1:])]; left = t*sum(d)
    for (a, b), n in zip(zip(p, p[1:]), d):
        if n and left <= n: return a[0]+(b[0]-a[0])*left/n, a[1]+(b[1]-a[1])*left/n
        left -= n
    return p[-1]


PARTS = {'boards': lambda: board(1) + board(2), 'esp': esp, 'buttons': lambda: ''.join(button(*b) for b in BUTTONS),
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
    s += T(35, 66, f'{len(WIRES)} wires, no loose components. Powered by USB. For use with NES emulator.', 14, c='#444')
    s += picture(range(1, len(WIRES)+1))
    s += tag(F1+60, JY+3*P+4, '3.3 V, although the pin says +5V', ORG)
    s += T(X(1, 'b'), BY-26, 'Board 1', 16, w='700') + T(X(2, 'g'), BY-26, 'Board 2', 16, w='700')
    y = BUS + 50
    for t in ('Two half-size breadboards. Take off the', 'power rail strips between them, so the', 'ESP32 can reach across the gap.', '',
              'Orange is 3.3 V and red is 5 V. They must', 'never touch.', '', 'Games go in the microSD slot on the', 'ESP32 board. It needs no wires.'):
        s += T(35, y, t, 14); y += 21
    y += 12
    for i, (n, c) in enumerate((('5 V', RED), ('3.3 V', ORG), ('Ground', BLK), ('Buttons, SDI', GRN), ('SCK', BLU), ('DC', PUR), ('CS', CYN),
                                ('RESET, BCLK', SLT), ('LED, SW', PNK), ('VRx', YEL), ('VRy', BRN), ('LRC', LIM), ('DIN', GRY))):
        x0, y0 = 35 + 170*(i % 2), y + 22*(i//2); s += L([(x0, y0), (x0+26, y0)], c, 5) + T(x0+34, y0+5, n, 14)
    return svg(1390, 1530, s)


# -------------------------------------------------------- plain schematic ---
def gnd(x, y): return L([(x, y), (x, y+14)]) + ''.join(L([(x-k, y+14+i*6), (x+k, y+14+i*6)]) for i, k in enumerate((14, 9, 4)))
def rail(x, y, v): return L([(x, y), (x, y-14)]) + L([(x-12, y-14), (x+12, y-14)], w=3) + T(x, y-21, v, 14, 'middle', '700')


def schematic():
    s = T(35, 42, 'Handheld game system: schematic', 24, w='700') + T(35, 66, 'Breadboard version, powered by USB. For use with NES emulator.', 14, c='#444')
    ux, uw = 540, 220
    s += R(ux, 150, uw, 770, '#eef8fa', '#111', 2, 2.2) + T(ux-8, 142, 'U1', 16, 'end', '700')
    s += T(ux+142, 608, 'ESP32-S3', 18, 'middle', '700') + T(ux+142, 630, 'Freenove WROOM', 13, 'middle') + T(ux+142, 652, 'microSD slot built in', 12, 'middle', c='#444') + T(ux+142, 669, '(GPIO 38, 39, 40)', 12, 'middle', c='#444')
    s += rail(ux+60, 150, '+5V') + T(ux+60, 170, '5V', 14, 'middle') + rail(ux+160, 150, '+3.3V') + T(ux+160, 170, '3V3', 14, 'middle')
    s += gnd(ux+uw/2, 920) + T(ux+uw/2, 910, 'GND', 14, 'middle') + T(ux+uw/2, 972, 'Powered by its USB port', 12, 'middle', c='#444')
    # joystick
    s += R(110, 200, 170, 190, '#fdf3f8', '#111', 2, 2.2) + T(280, 190, 'JOY1', 16, 'end', '700') + T(165, 300, 'Joystick', 15, 'middle', '700')
    s += rail(150, 200, '+3.3V') + T(150, 220, '+5V pin', 12, 'middle') + gnd(195, 390) + T(195, 380, 'GND', 13, 'middle')
    for y, a, b in ((245, 'VRx', '4'), (295, 'VRy', '5'), (345, 'SW', '1')):
        s += L([(280, y), (ux, y)]) + T(272, y+5, a, 13, 'end') + T(ux+9, y+5, 'GPIO '+b, 14)
    # buttons
    for i, (n, g) in enumerate((('A', '6'), ('B', '7'), ('START', '15'), ('SELECT', '16'), ('OPTION', '8'))):
        y = 500 + 88*i
        s += L([(ux, y), (350, y)]) + C(346, y, 4, '#fff', '#111', 2) + C(300, y, 4, '#fff', '#111', 2) + L([(296, y), (230, y)]) + gnd(230, y)
        s += L([(298, y-12), (348, y-12)], w=3) + L([(323, y-12), (323, y-24)]) + T(323, y-32, n, 15, 'middle', '700') + T(ux+9, y+5, 'GPIO '+g, 14)
    s += T(110, 940, 'The buttons use the pull-ups inside the ESP32.', 12, c='#444')
    # screen
    s += R(980, 180, 230, 390, '#fffbea', '#111', 2, 2.2) + T(1210, 170, 'LCD1', 16, 'end', '700') + T(1140, 350, 'ILI9341', 15, 'middle', '700') + T(1140, 370, '2.8" screen', 13, 'middle') + T(1140, 388, '320x240 SPI', 12, 'middle')
    s += rail(1030, 180, '+5V') + T(1030, 200, 'VCC', 13, 'middle') + gnd(1095, 570) + T(1095, 560, 'GND', 13, 'middle')
    for i, (g, n) in enumerate((('10', 'CS'), ('14', 'RESET'), ('9', 'DC'), ('11', 'SDI (MOSI)'), ('12', 'SCK'), ('21', 'LED'))):
        y = 240 + 52*i; s += L([(ux+uw, y), (980, y)]) + T(ux+uw-9, y+5, 'GPIO '+g, 14, 'end') + T(989, y+5, n, 13)
    s += T(980, 628, 'Touch pins and SDO are not used.', 12, c='#444')
    # amp
    s += R(980, 720, 170, 150, '#f4effb', '#111', 2, 2.2) + T(975, 712, 'U2', 16, 'end', '700') + T(1082, 790, 'MAX98357A', 14, 'middle', '700') + T(1082, 808, 'I2S amp', 12, 'middle')
    s += rail(1065, 720, '+5V') + T(1065, 738, 'VIN', 13, 'middle') + gnd(1065, 870) + T(1065, 862, 'GND', 13, 'middle')
    for y, g, n in ((755, '42', 'LRC'), (795, '41', 'BCLK'), (835, '18', 'DIN')): s += L([(ux+uw, y), (980, y)]) + T(ux+uw-9, y+5, 'GPIO '+g, 14, 'end') + T(987, y+5, n, 13)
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
