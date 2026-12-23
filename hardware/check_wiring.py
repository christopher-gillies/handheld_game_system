#!/usr/bin/env python3
"""Checks that the breadboard, and the hardware test's pin numbers, match the KiCad schematic.

    python3 hardware/check_wiring.py

Follows every wire in draw.WIRES and every breadboard strip, then compares the
result with the netlist KiCad exports. Needs kicad-cli.
"""
import os, re, subprocess, sys, tempfile
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path += [HERE, os.path.join(HERE, '..', 'pcb')]
import draw
from kicad_sch import find, parse

# KiCad reference -> part on the breadboard. Everything else (battery supply, capacitors,
# amp-to-speaker sockets) is only on the PCB.
REF = {'J1': 'ESP', 'J2': 'ESP', 'J3': 'SCREEN', 'J4': 'AMP', 'J5': 'JOY',
       'SW3': 'A', 'SW4': 'B', 'SW5': 'START', 'SW6': 'SELECT', 'SW7': 'OPTION'}


def strip(end):
    """What a wire end is joined to: a half row, a rail, or a module's pin."""
    if end[0] in ('JOY', 'SCREEN'): return end
    b, c, r = end
    return (b, c) if c in draw.RAIL else (b, 'a-e' if c in 'abcde' else 'f-j', r)


parent = {}
def root(k):
    while parent.setdefault(k, k) != k: k = parent[k]
    return k
def join(a, b): parent[root(a)] = root(b)


for w in draw.WIRES: join(strip(w[0]), strip(w[1]))
at = {('ESP', n): (1, 'f-j', i) for i, n in enumerate(draw.ESP_L, 1)}
at |= {('ESP', n): (2, 'a-e', i) for i, n in enumerate(draw.ESP_R, 1)}
at |= {('AMP', n): (2, 'f-j', draw.AMP_ROW + i) for i, n in enumerate(draw.AMP)}
at |= {('JOY', n): ('JOY', n) for n in draw.JOY} | {('SCREEN', n): ('SCREEN', n) for n in draw.SCREEN}
for n, r in draw.BUTTONS: at |= {(n, '2'): (1, 'a-e', r), (n, '1'): (1, 'a-e', r + 2)}
assert len(set(at.values())) == len(at), 'two parts share a strip'
got = {}
for pin, s in at.items(): got.setdefault(root(s), set()).add(pin)
got = {frozenset(v) for v in got.values() if len(v) > 1}

with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, 'n.net')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '-o', f, os.path.join(HERE, '..', 'pcb', 'handheld_game_system.kicad_sch')],
                   check=True, stdout=subprocess.DEVNULL)
    tree = parse(open(f).read())
want = set()
for net in find(find(tree, 'nets')[0], 'net'):
    pins = set()
    for n in find(net, 'node'):
        ref, num = find(n, 'ref')[0][1], find(n, 'pin')[0][1]
        if ref in REF:
            name = num if ref.startswith('SW') else find(n, 'pinfunction')[0][1].replace('GPIO', '')
            pins.add((REF[ref], name))
    if len(pins) > 1: want.add(frozenset(pins))
for n in want - got: print('KiCad joins, breadboard does not:', sorted(n))
for n in got - want: print('Breadboard joins, KiCad does not:', sorted(n))
if got != want: sys.exit(1)

# The test program's GPIO numbers. The SD card slot is on the ESP32 board, so KiCad has no wires for it.
PIN = {'TFT_CS': ('SCREEN', 'CS'), 'TFT_DC': ('SCREEN', 'DC'), 'TFT_RST': ('SCREEN', 'RESET'), 'TFT_MOSI': ('SCREEN', 'SDI'),
       'TFT_SCK': ('SCREEN', 'SCK'), 'TFT_LED': ('SCREEN', 'LED'), 'JOY_X': ('JOY', 'VRx'), 'JOY_Y': ('JOY', 'VRy'), 'JOY_SW': ('JOY', 'SW'),
       'AMP_BCLK': ('AMP', 'BCLK'), 'AMP_LRC': ('AMP', 'LRC'), 'AMP_DIN': ('AMP', 'DIN')} | {'BTN_' + n: (n, '2') for n, _ in draw.BUTTONS}
code = dict(re.findall(r'(\w+) = (\d+)', open(os.path.join(HERE, '..', 'hardware_test', 'src', 'pins.h')).read()))
assert set(code) == set(PIN) | {'SD_CMD', 'SD_CLK', 'SD_D0'}, 'pins.h has other names than expected'
bad = [n for n, p in PIN.items() if frozenset({p, ('ESP', code[n])}) not in want]
if bad: sys.exit(f'pins.h differs from KiCad: {bad}')
print(f'OK: {len(draw.WIRES)} wires make the same {len(want)} connections as the KiCad schematic, and pins.h matches')
