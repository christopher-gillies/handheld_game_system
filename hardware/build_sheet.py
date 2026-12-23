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
def upto(g): return range(1, GROUPS[g][0])


n_wires, loose = len(WIRES), len(GROUPS['joystick']) + len(GROUPS['screen'])
TOP, BOTTOM = draw.BY - 85, draw.BUS + 14
B1, B2 = draw.RAIL['L+'] - 30, draw.X(2, 'j') + 34
PAGES = []
PAGES.append(('Handheld game system: build sheet',
 f'Breadboard version, powered by USB, for use with NES emulator. {n_wires} wires and no loose components. Work through the pages in order and tick each box. '
 'Page 1: parts. 2: ESP32 and buttons. 3: checks with a meter. 4: joystick. 5: amp and speaker. 6: screen. 7: first power-up and test program.',
 f'<div class="sch">{draw.schematic()}</div><h2>Step 1. Gather the parts</h2><div class="two"><div>' + table(('Part', 'Details'), [
    ('ESP32-S3 board', 'Freenove WROOM, header pins fitted, with PSRAM (N8R8 or N16R8)'),
    ('Breadboards', '2 half-size, 30 rows each, with rail strips that come off'),
    ('Screen', '2.8" SPI, ILI9341, 14 pins'),
    ('Joystick', 'Module with 5 pins: GND, +5V, VRx, VRy, SW'),
    ('Buttons', '5 push buttons, 6 mm, 4 legs')], 'n') + '</div><div>' + table(('Part', 'Details'), [
    ('Speaker amp', 'MAX98357A, header pins and terminal fitted'),
    ('Speaker', '4–8 Ω, bare wire ends'),
    ('Jumper wires, male to male', str(n_wires - loose)),
    ('Jumper wires, male to female', f'{loose}: {len(GROUPS["screen"])} for the screen, {len(GROUPS["joystick"])} for the joystick'),
    ('Multimeter', 'For the checks on pages 3 and 7'),
    ('USB-C cable', 'One that carries data')], 'n') + '</div></div>'
 + note('<b>The battery supply is not on this breadboard.</b> It uses tiny surface-mount parts, so it is only on the circuit board design. The capacitors there are left out too: the modules have their own.')))

PAGES.append(('Step 2. ESP32 board, ground and buttons',
 'USB unplugged. Row 1 is at the top. A hole name is its column letter, then its row number. Wire colors are only a suggestion.',
 '<div class="wide p2">' + picture((B1, TOP, B2, BOTTOM), GROUPS['buttons'], (), ('boards', 'esp', 'buttons')) + '</div>'
 '<div class="two"><div><h2>Parts</h2>' + table(('Part', 'Holes', 'Note'), [
    ('Rail strips', 'Between the boards', 'Take them off both boards. Keep board 1’s left one'),
    ('ESP32 left row', 'Board 1, j1 to j20', '<b>Antenna at the top.</b> 3V3 in j1, 5V in j20'),
    ('ESP32 right row', 'Board 2, a1 to a20', 'TX in a1, GND in a20'),
 ] + [(n, f'b, e; rows {r}, {r+2}', 'Button on board 1') for n, r in draw.BUTTONS], 'n') + '</div><div><h2>Wires</h2>' + wires('buttons') + '</div></div>'
 + note('<b>Why two boards?</b> This ESP32 is too wide for one: only one side would have free holes. Slide the boards until all 40 pins line up, then press evenly on both edges.')
 + note('<b>Buttons:</b> the longer way between the legs (7.6 mm) goes across, from b to e. <b>Rail:</b> any hole on the left − rail is fine. If its blue line has a break halfway down, join the two parts with an extra wire.')))

PAGES.append(('Step 3. Checks with a multimeter',
 'USB still unplugged. The joystick, amp and screen are not connected yet. To reach a hole, push a spare jumper into it and touch the probe to its other end.',
 '<h2>A. Look for shorts</h2><p>Meter on continuity (beep). A short chirp that stops is fine.</p>'
 + table(('Probe', 'And', 'Should be'), [
    ('Board 1 g20 (5V)', 'Left − rail', '<b>Not joined</b>: no steady beep'),
    ('Board 1 g1 (3V3)', 'Left − rail', '<b>Not joined</b>: no steady beep'),
    ('Board 1 g20 (5V)', 'Board 1 g1 (3V3)', '<b>Not joined</b>: no steady beep'),
    ('Board 2 c20 (ESP32 GND)', 'Left − rail', 'Joined (wire 1)')])
 + '<h2>B. Test every button</h2><p>One probe on the left − rail, the other on the hole below. It should beep <b>only while the button is pressed</b>.</p>'
 + table(('Button', 'Hole on board 1', 'ESP32 pin', 'Wires'), [
    (f'<b>{n}</b>', f'g{draw.ESP_L.index(g)+1}', f'GPIO {g}', f'{2+2*i} and {3+2*i}') for i, ((n, _), g) in enumerate(zip(draw.BUTTONS, ('6', '7', '15', '16', '8')))])
 + note('<b>Beeps all the time?</b> Check that its two wires are in the rows listed on page 2, then try another button. <b>Never beeps?</b> Push the legs fully in and check its two wires.')
 + '<h2>C. Measure the voltages</h2><p>Meter on DC volts, 20 V range. Plug in the USB. Black probe on the left − rail. Don’t let the red probe touch two holes at once.</p>'
 + table(('Red probe', 'Should read', 'If not'), [
    ('Board 1 g20 (5V)', '4.4 to 5.2 V', 'Unplug. Check that the ESP32 is in the right rows'),
    ('Board 1 g1 (3V3)', '<b>3.2 to 3.4 V</b>', '<b>Unplug at once.</b> Check that the ESP32 is in the right rows')])
 + note('<b>If anything gets hot or smells, unplug the USB.</b> When every box is ticked, <b>unplug the USB</b> and turn the page. It stays out until page 7.')))

PAGES.append(('Step 4. Joystick',
 'USB unplugged. Use male-to-female wires: the female end goes on the joystick’s pins. Gray wires are already in.',
 '<div class="wide m">' + picture((B1, 80, B2, draw.Y(13)), GROUPS['joystick'], upto('joystick'), ('boards', 'esp', 'buttons', 'joystick')) + '</div>' + wires('joystick')
 + note('<b>Wire 12 goes to the ESP32’s 3V3 pin, even though the joystick’s pin says +5V.</b> With 5 V, the joystick would send up to 5 V into GPIO 4 and 5, which can only take 3.3 V.')
 + note('The joystick is drawn upside down so the wires don’t cross. Follow the names printed on yours: some say VCC, X and Y instead of +5V, VRx and VRy. If a direction comes out reversed later, that is fixed in software.')))

PAGES.append(('Step 5. Amp and speaker',
 'USB unplugged. Fit the amp first, then the wires. Gray wires are already in.',
 '<div class="wide m">' + picture((B1, TOP, draw.X(2, 'j') + 310, BOTTOM), GROUPS['amp'], upto('amp'), ('boards', 'esp', 'buttons', 'amp')) + '</div><div class="two"><div><h2>Parts</h2>'
 + table(('Part', 'Holes', 'Note'), [
    ('Amp', f'Board 2, j{draw.AMP_ROW} to j{draw.AMP_ROW+6}', f'<b>LRC in j{draw.AMP_ROW}, VIN in j{draw.AMP_ROW+6}</b>'),
    ('Speaker', 'Green terminal', 'Red to +, black to −')], 'n')
 + note('<b>Neither speaker wire may touch ground</b>, any rail, or the other speaker wire.') + '</div><div><h2>Wires</h2>' + wires('amp') + '</div></div>'
 + note('<b>Two wires start on board 1:</b> 19 (sound data) and 21 (5 V). GAIN and SD stay unconnected. Compare the names on your amp with the picture: if they are in another order, follow the names.')))

PAGES.append(('Step 6. Screen',
 'USB unplugged. Use male-to-female wires: the female end goes on the screen’s pins. Gray wires are already in.',
 '<div class="wide s">' + picture((B1, draw.Y(12), 1370, 1520), GROUPS['screen'], upto('screen'), ('boards', 'esp', 'buttons', 'amp', 'screen')) + '</div>' + wires('screen')
 + note('<b>Read the names printed on your screen</b> and follow those, not the position. This is the usual order for this module, with VCC at the top when the pins are on the left and you face the screen. Leave the last six pins (SDO and the T_ pins) empty.')
 + note('<b>VCC goes to 5 V</b> (the module makes its own 3.3 V). Everything else on the screen gets 3.3 V signals, so no other screen wire may go to row 20 of board 1.')))

PAGES.append(('Step 7. Last checks and first power-up',
 'USB still unplugged until part B.',
 '<h2>A. Unplugged: look for shorts again</h2><p>Meter on continuity.</p>' + table(('Probe', 'And', 'Should be'), [
    ('Board 1 h20 (5V)', 'Left − rail', '<b>Not joined</b>: no steady beep'),
    ('Board 1 g1 (3V3)', 'Left − rail', '<b>Not joined</b>: no steady beep'),
    ('Board 1 h20 (5V)', 'Board 1 g1 (3V3)', '<b>Not joined</b>: no steady beep'),
    ('Joystick +5V pin', 'Board 1 g1 (3V3)', 'Joined'),
    ('Screen VCC pin', 'Board 1 h20 (5V)', 'Joined'),
    ('Screen GND, amp GND (g27), joystick GND', 'Left − rail', 'Joined, all three')])
 + note('<b>If a “not joined” pair gives a steady beep, do not plug in the USB.</b> Take out wires 12, 21 and 22 one at a time to find the short.')
 + '<h2>B. Plugged in</h2><p>Meter on DC volts, black probe on the left − rail.</p>' + table(('Red probe', 'Should read', 'If not'), [
    ('Board 1 g1 (3V3)', '3.2 to 3.4 V', '<b>Unplug at once.</b> Wire 12'),
    ('Board 1 h20 (5V)', '4.4 to 5.2 V', '<b>Unplug at once.</b> Wires 21 and 22'),
    ('Board 1 g3 (VRx), then g4 (VRy)', 'About 1.6 V; moves between 0 and 3.3 V with the stick', 'Wires 12 to 15'),
    ('The same, stick pushed all the way', '<b>Never above 3.4 V</b>', '<b>Unplug at once.</b> Wire 12 is on 5 V')])
 + '<h2>C. Load the test program</h2><p>Put a FAT32 microSD card in the ESP32 board’s slot. On your computer, in the project’s <code>hardware_test</code> folder:</p>'
 + plain(('Type this', 'What it does'), [
    ('<code>pio run -t upload</code>', 'Build and upload. Ends with SUCCESS. If no board is found, use the other USB-C port'),
    ('<code>pio device monitor</code>', 'Shows the results as text too. Ctrl+C stops it')])
 + '<h2>D. Run the test</h2><p>Don’t touch the stick while it starts.</p>' + table(('Do this', 'You should get'), [
    ('Watch the screen', 'Red, green, blue, white, each with its name; then the test page'),
    ('Press all 5 buttons and the stick', 'Yellow while down, green after. Each plays its own note'),
    ('Push the stick to all four sides', 'All four names turn green'),
    ('Read the bottom lines', 'Memory and SD card green, then <b>ALL PASSED</b>')], 'n')
 + '<h2>If something is wrong</h2>' + plain(('You see', 'Check'), [
    ('Screen fully dark', 'Wires 22, 23 and 29'),
    ('Lit but blank or white', 'Wires 24 to 28'),
    ('No sound', 'Wires 17 to 21, and the terminal screws'),
    ('A button does nothing', 'Its two wires; test it again as on page 3'),
    ('A button stays yellow', 'Its signal wire touches ground'),
    ('VRx and VRy are red', 'Wires 12 to 15. Both should rest near 2000'),
    ('UP and DOWN swapped', 'Normal: the module is turned round. Software fixes it later'),
    ('NO PSRAM FOUND', 'The ESP32 is not an N8R8 or N16R8 version. Retro-Go needs that memory')])))

CSS = '''@page{size:Letter;margin:0}*{box-sizing:border-box}body{margin:0;font:8.6pt/1.22 "Liberation Sans",Arial,sans-serif;color:#000;-webkit-print-color-adjust:exact}
section{width:8.5in;height:11in;padding:.5in;position:relative;break-after:page;overflow:hidden}section:last-child{break-after:auto}
h1{font-size:15pt;margin:0 0 3pt}h2{font-size:10.5pt;margin:8pt 0 3pt}.sub{color:#444;margin:0 0 7pt}p{margin:0 0 3pt}code{font:8pt "Liberation Mono",monospace}
table{border-collapse:collapse;width:100%}th{background:#e8e8e8;text-align:left}td,th{padding:2.6pt 3pt;border-bottom:.5pt solid #aaa;vertical-align:middle}
td.b{width:15pt}td.b i{display:block;width:8.5pt;height:8.5pt;border:.8pt solid #000}.n td:nth-child(2){font-weight:700}table.n td:first-child:not(.b){font-weight:700;white-space:nowrap}
table.n tr td:first-child:not(.b)+td{font-weight:400}
.note{background:#fff4d6;border:.8pt solid #b98a1c;padding:4pt 6pt;margin-top:7pt}.two{display:grid;grid-template-columns:1fr 1fr;gap:.2in}
svg{display:block;width:100%;height:auto}.sch{border:.8pt solid #999;padding:3pt;width:7in;margin:0 auto}.wide{margin:0 auto 6pt}.wide.m{width:6.2in}.wide.p2{width:5.1in}.wide.s{width:6.6in}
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
