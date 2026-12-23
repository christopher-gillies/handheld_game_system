#!/usr/bin/env python3
"""Printable step-by-step build sheet for the breadboard version (US Letter).

    python3 hardware/build_sheet.py     # writes hardware/build-sheet.pdf

Needs Chromium. The pictures and the wire tables both come from WIRES in draw.py.
Layout and style from PitchDetector/hardware/build_sheet.py.
"""
import os, sys, tempfile
sys.dont_write_bytecode = True
import draw
from draw import GROUPS, WIRES

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'build-sheet.pdf')


def picture(box, bold=(), faint=(), parts=draw.PARTS):
    x0, y0, x1, y1 = box
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {x1-x0} {y1-y0}">{draw.picture(bold, faint, parts, True)}</svg>'


def table(head, rows, cls=''):
    h = ''.join(f'<th>{c}</th>' for c in head)
    b = ''.join('<tr><td class="b"><i></i></td>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)
    return f'<table class="{cls}"><tr><th></th>{h}</tr>{b}</table>'
def plain(head, rows, cls='n'):
    return f'<table class="{cls}"><tr>' + ''.join(f'<th>{c}</th>' for c in head) + '</tr>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows) + '</table>'
def wires(g): return table(('Wire', 'From', 'To', 'Color'), [(f'<b>{i}</b>', WIRES[i-1][5], WIRES[i-1][6], WIRES[i-1][4]) for i in GROUPS[g]])
def note(t): return f'<div class="note">{t}</div>'


n_wires, loose = len(WIRES), len(GROUPS['joystick'])
RIGHT, TOP, BOTTOM = 1530, draw.BY - 72, draw.BUS + 10
CODE = lambda *rows: plain(('Type this', 'What it does'), [(f'<code>{a}</code>', b) for a, b in rows])
PAGES = []
PAGES.append(('Handheld game system: build sheet',
 f'Breadboard version, powered by USB, for use with NES emulator. {n_wires} wires and no loose components. Work through the pages in order and tick each box. '
 'Page 1: parts. 2: load the test program. 3: ESP32, amp and buttons. 4: checks with a meter. 5: joystick and screen. 6: last checks and the test.',
 f'<div class="sch">{draw.schematic()}</div><h2>Step 1. Gather the parts</h2><div class="two"><div>' + table(('Part', 'Details'), [
    ('ESP32-S3 board', 'Freenove WROOM, header pins fitted, with PSRAM (N8R8 or N16R8)'),
    ('Breadboards', '2 half-size, 30 rows each, with rail strips that come off'),
    ('Screen', '2.8" SPI, ILI9341, 14 header pins on the back'),
    ('Joystick', 'Module with 5 pins: GND, +5V, VRx, VRy, SW'),
    ('Buttons', '4 push buttons, 6 mm, 4 legs')], 'n') + '</div><div>' + table(('Part', 'Details'), [
    ('Speaker amp', 'MAX98357A, header pins and terminal fitted'),
    ('Speaker', '4–8 Ω, bare wire ends'),
    ('Jumper wires', f'{n_wires-loose} male to male; {loose} male to female, best as one flat strip'),
    ('Multimeter', 'For the checks on pages 4 and 6'),
    ('USB-C cable', 'One that carries data'),
    ('microSD card', 'Formatted as FAT32')], 'n') + '</div></div>'
 + note('<b>Why so few wires?</b> The screen and the amp plug into the ESP32’s own rows, the joystick is one straight strip, and OPTION is the ESP32 board’s BOOT button. '
        'The battery supply is only on the circuit board design: its parts are too small for a breadboard.')))

PAGES.append(('Step 2. Load the test program first',
 'The ESP32 board on its own, with nothing connected but USB.',
 note('<b>Do not skip this.</b> On this layout the screen grounds GPIO 14 and the amp sits on the USB pins. The test program is written for that. Another program could drive those pins and damage the ESP32. '
      'The same goes for later: <b>unplug the screen and amp before loading any program not made for this layout.</b>')
 + '<h2>A. Upload</h2><p>Plug in the USB. In a terminal, in the project’s <code>hardware_test</code> folder:</p>' + CODE(
    ('pio run -t upload', 'Build and upload. Ends with SUCCESS'), ('pio device monitor', 'Shows the program’s text. Ctrl+C stops it'))
 + '<h2>B. Find the right USB-C port</h2><p>The board has two. Press the EN/RST button while the monitor is running.</p>' + table(('Do this', 'Result'), [
    ('Text appears', 'This is the right port. <b>Mark it with tape and only ever use this one</b>'),
    ('No text', 'Move the cable to the other port, start the monitor again and press EN/RST')], 'n')
 + '<h2>C. Read the results</h2>' + table(('Line', 'Should say'), [
    ('Memory', '<b>8 MB OK.</b> If it says NO PSRAM FOUND, this board cannot run Retro-Go: stop here'),
    ('SD card', 'Its size and OK, with a FAT32 card in the slot'),
    ('Joystick', 'Anything. It is not connected yet')], 'n')
 + note('<b>Unplug the USB</b> and turn the page.')))

PAGES.append(('Step 3. ESP32, amp and buttons',
 'USB unplugged. Row 1 is at the top. A hole name is its column letter, then its row number. Wire colors are only a suggestion.',
 '<div class="wide p3">' + picture((520, TOP, RIGHT, BOTTOM), range(1, 9), (), ('boards', 'esp', 'buttons', 'amp')) + '</div>'
 '<div class="two"><div><h2>Parts</h2>' + table(('Part', 'Holes'), [
    ('Rail strips', 'Take off the ones between the boards'),
    ('ESP32 left row', 'Board 1, j1 to j20. <b>Antenna at the top</b>, 5V in j20'),
    ('ESP32 right row', 'Board 2, a1 to a20. GND in a20'),
    ('Amp', '<b>After the wires.</b> Board 2, e15 to e21: <b>LRC in e15, VIN in e21</b>'),
    ('Speaker', 'Amp’s terminal: red to +, black to −'),
  ] + [(n, f'Board 2, {c[0]} and {c[1]}, rows {min(p, q)} and {max(p, q)}') for n, (c, p, q) in draw.BUTTONS.items()], 'n') + '</div><div><h2>Wires</h2>'
 + table(('Wire', 'From', 'To', 'Color'), [(f'<b>{i}</b>', WIRES[i-1][5], WIRES[i-1][6], WIRES[i-1][4]) for i in range(1, 9)]) + '</div></div>'
 + note('<b>ESP32:</b> it is too wide for one breadboard. Slide the boards until all 40 pins line up, then press evenly on both edges. '
        '<b>Buttons:</b> the longer way between the legs goes across. They share ground rows, so each must be in exactly these holes.')
 + note('<b>Amp:</b> compare the names printed on it with the picture. If they are in another order, do not plug it in. <b>Neither speaker wire may touch ground</b> or the other wire.')))

PAGES.append(('Step 4. Checks with a multimeter',
 'USB still unplugged. The joystick and screen are not connected yet. To reach a hole, push a spare jumper into it and touch the probe to its other end.',
 '<h2>A. Look for shorts</h2><p>Meter on continuity (beep). A short chirp that stops is fine. Ground is <b>board 1, g19</b>.</p>'
 + table(('Probe', 'And', 'Should be'), [
    ('Board 1 h20 (5V)', 'Board 1 g19 (ground)', '<b>Not joined</b>: no steady beep'),
    ('Board 1 i1 (3V3)', 'Board 1 g19 (ground)', '<b>Not joined</b>: no steady beep'),
    ('Board 1 h20 (5V)', 'Board 1 i1 (3V3)', '<b>Not joined</b>: no steady beep'),
    ('Board 1 h20 (5V)', 'Board 2 c21 (amp VIN)', 'Joined (wire 2)'),
    ('Board 1 g19 (ground)', 'Board 2 d20 (ESP32 GND)', 'Joined (wire 1)')])
 + '<h2>B. Test every button</h2><p>One probe on board 1 g19, the other on the hole below. It should beep <b>only while the button is pressed</b>.</p>'
 + table(('Button', 'Hole', 'ESP32 pin', 'Wires'), [
    ('<b>START</b>', 'Board 2 d3', 'GPIO 1', '3 and 5'), ('<b>A</b>', 'Board 2 d5', 'GPIO 42', '4 and 6'), ('<b>B</b>', 'Board 2 d6', 'GPIO 41', '4 and 7'),
    ('<b>SELECT</b>', 'Board 1 h9', 'GPIO 17', '3 and 8'), ('<b>OPTION</b> (BOOT on the ESP32 board)', 'Board 2 d13', 'GPIO 0', 'None')])
 + note('<b>Beeps all the time?</b> Check that the button and its wires are in the holes listed on page 3. <b>Never beeps?</b> Push the legs fully in.')
 + '<h2>C. Measure the voltages</h2><p>Meter on DC volts, 20 V range. Plug in the USB, using the port you marked. Black probe on board 1 g19. Don’t let the red probe touch two holes at once.</p>'
 + table(('Red probe on board 1', 'Should read', 'If not'), [
    ('h20 (5V)', '4.4 to 5.2 V', '<b>Unplug.</b> Check that the ESP32 is in the right rows'),
    ('i1 (3V3)', '3.2 to 3.4 V', '<b>Unplug.</b> Check that the ESP32 is in the right rows'),
    ('h4 (will power the joystick)', '<b>3.2 to 3.4 V</b>', 'The test program is not loaded: do step 2 again'),
    ('h3 (joystick ground)', 'Under 0.1 V', 'The test program is not loaded: do step 2 again')])
 + '<h2>D. Hear it</h2><p>Press the buttons one at a time. Each plays its own note. No sound: check wire 2, the amp’s seating and the terminal screws.</p>'
 + note('<b>If anything gets hot or smells, unplug the USB.</b> When every box is ticked, <b>unplug the USB</b> and turn the page.')))

PAGES.append(('Step 5. Joystick and screen',
 'USB unplugged. Gray wires are already in.',
 '<div class="wide">' + picture((40, 18, RIGHT, BOTTOM), GROUPS['joystick'], range(1, 9), ('boards', 'screen', 'esp', 'buttons', 'joystick', 'amp')) + '</div><h2>A. Joystick</h2>'
 '<p>Male-to-female wires, kept together as one flat strip: the female ends go on the joystick.</p>' + wires('joystick')
 + note('The strip runs straight: joystick GND to row 3, then one row down for each pin. If the names on your joystick are in another order, follow the names.')
 + '<h2>B. Screen</h2>' + table(('Do this', ''), [
    ('Read the names', '<b>VCC, GND, CS, RESET, DC, SDI, SCK, LED, SDO, T_CLK, T_CS, T_DIN, T_DO, T_IRQ.</b> In any other order, do not plug it in'),
    ('Plug it in', 'Board 1, column f, rows 7 to 20, facing up and away from the ESP32. <b>VCC in f20, the 5V row. T_IRQ in f7</b>'),
    ('Look along the pins', 'All 14 in, none left over at either end'),
    ('Support the far end', 'It hangs over the edge of board 1: rest it on something of the same height')], 'n')
 + note('<b>One row off would put 5 V on the wrong pin.</b> Check that the pin named VCC is level with the ESP32’s 5V pin, and GND with 14. '
        'If the parts on the back of the screen keep it from going fully in, that is fine as long as every pin is firmly held.')))

PAGES.append(('Step 6. Last checks and the test',
 'USB still unplugged until part B.',
 '<h2>A. Unplugged: look for shorts again</h2><p>Meter on continuity.</p>' + table(('Probe', 'And', 'Should be'), [
    ('Board 1 h20 (5V)', 'Board 2 d20 (ground)', '<b>Not joined</b>: no steady beep'),
    ('Board 1 h20 (5V)', 'Board 1 i1 (3V3)', '<b>Not joined</b>: no steady beep'),
    ('Board 1 h20 (5V)', 'Board 1 h18 (CS)', '<b>Not joined</b>: no steady beep'),
    ('Screen VCC pin', 'Board 1 h20 (5V)', 'Joined'),
    ('Screen GND pin', 'Board 2 d20 (ground)', 'Joined')])
 + note('<b>If a “not joined” pair gives a steady beep, do not plug in the USB.</b> Take out the screen and check again.')
 + '<h2>B. Run the test</h2><p>Put the microSD card in. Plug in the USB, using the port you marked. Don’t touch the stick while it starts.</p>' + table(('Do this', 'You should get'), [
    ('Watch the screen', 'Red, green, blue, white, each with its name; then the test page'),
    ('Press A, B, START, SELECT, BOOT and the stick', 'Yellow while down, green after. Each plays its own note'),
    ('Push the stick to all four sides', 'All four names turn green'),
    ('Read the bottom lines', 'Memory and SD card green, then <b>ALL PASSED</b>')], 'n')
 + '<h2>If something is wrong</h2>' + plain(('You see', 'Check'), [
    ('Screen fully dark', 'Screen pins fully in; wire 1'),
    ('Lit but blank or white', 'Every screen pin is in its own row, VCC in row 20'),
    ('Picture upside down', 'In <code>src/main.cpp</code> set <code>SCREEN_ROTATION</code> to 1 and upload again'),
    ('No sound', 'Wire 2, the amp’s seating and the terminal screws'),
    ('A button does nothing', 'Its wires; test it again as on page 4'),
    ('A button stays yellow', 'Its signal wire touches ground. STICK: something is pressing on the touch screen'),
    ('VRx and VRy are red', 'Wires 9 to 12. Both should rest near 2000'),
    ('Directions swapped', 'Normal: it depends on how you hold the joystick. Software fixes it later'),
    ('Upload fails', 'Use the marked port. If it still fails, hold BOOT, tap EN/RST, let go of BOOT and try again')])
 + '<h2>What comes next</h2><p>The wiring is done. Retro-Go still has to be set up for these pins. It must also hold GPIO 5, 18 and 19 high and GPIO 4 low, and leave GPIO 14 alone, as the test program does.</p>'))

CSS = '''@page{size:Letter;margin:0}*{box-sizing:border-box}body{margin:0;font:8.6pt/1.22 "Liberation Sans",Arial,sans-serif;color:#000;-webkit-print-color-adjust:exact}
section{width:8.5in;height:11in;padding:.5in;position:relative;break-after:page;overflow:hidden}section:last-child{break-after:auto}
h1{font-size:15pt;margin:0 0 3pt}h2{font-size:10.5pt;margin:8pt 0 3pt}.sub{color:#444;margin:0 0 7pt}p{margin:0 0 3pt}code{font:8pt "Liberation Mono",monospace}
table{border-collapse:collapse;width:100%}th{background:#e8e8e8;text-align:left}td,th{padding:2.6pt 3pt;border-bottom:.5pt solid #aaa;vertical-align:middle}
td.b{width:15pt}td.b i{display:block;width:8.5pt;height:8.5pt;border:.8pt solid #000}.n td:nth-child(2){font-weight:700}table.n td:first-child:not(.b){font-weight:700;white-space:nowrap}
table.n tr td:first-child:not(.b)+td{font-weight:400}
.note{background:#fff4d6;border:.8pt solid #b98a1c;padding:4pt 6pt;margin-top:7pt}.two{display:grid;grid-template-columns:1fr 1fr;gap:.2in}
svg{display:block;width:100%;height:auto}.sch{border:.8pt solid #999;padding:3pt;width:7in;margin:0 auto}.wide{margin:0 auto 6pt}.wide.m{width:6.2in}.wide.p3{width:6.3in}.wide.s{width:6.6in}
footer{position:absolute;left:.5in;right:.5in;bottom:.3in;font-size:7.5pt;color:#555;display:flex;justify-content:space-between}'''


def main():
    n = len(PAGES)
    body = ''.join(f'<section><h1>{t}</h1><p class="sub">{s}</p>{b}<footer><span>Handheld game system, breadboard version. '
                   f'From hardware/build_sheet.py</span><span>Page {i} of {n}</span></footer></section>' for i, (t, s, b) in enumerate(PAGES, 1))
    with tempfile.TemporaryDirectory(dir=HERE, prefix='.sheet') as d:
        page = os.path.join(d, 'sheet.html')
        with open(page, 'w') as f:
            f.write(f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Handheld game system: build sheet</title><style>{CSS}</style><body>{body}</body></html>')
        draw.chromium('--no-pdf-header-footer', f'--print-to-pdf={OUT}', 'file://' + page)
    print('wrote', OUT)


if __name__ == '__main__':
    main()
