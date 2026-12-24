# Handheld game system

A battery-powered handheld built around a Freenove ESP32-S3 board, with a 2.8" color screen, a thumb joystick, five buttons and sound. For use with NES emulator.

**Status:** design only. There is a breadboard version to build, and a circuit board with a 3D-printed case. None of it has been built or tested on real hardware. There is no Retro-Go setup yet.

## Breadboard version

13 wires, no loose components, powered by USB. The screen and amplifier plug straight into the ESP32-S3's own rows. **[Printable build sheet](hardware/build-sheet.pdf)**: parts, step-by-step wiring and meter checks.

![Breadboard layout](hardware/breadboard.png)

![Breadboard schematic](hardware/schematic.png)

**Load the hardware test before plugging in the screen and amplifier.** On this layout the screen grounds GPIO 14 and the amplifier sits on the USB pins, so a program made for something else could damage the ESP32. Use only the USB-C port where the test's text appears.

It uses two half-size breadboards, because the ESP32-S3 board is too wide for one. The battery supply is left out: its parts are too small for a breadboard.

## Hardware test

[`hardware_test/`](hardware_test) checks the finished wiring: screen, buttons, joystick, sound, memory and SD card. It also prints its results over USB, in case the screen is the part that doesn't work. It never writes to the SD card.

![The test at the start, partway and passed](hardware_test/screens.png)

```sh
cd hardware_test
pio run -t upload        # needs PlatformIO
pio device monitor
sim/run.sh               # runs the logic and draws these screens without a board
```

It compiles, and its logic passes on a computer. It has not been run on the real board yet.

## Circuit board

This version adds power from 3 AA batteries. The board is 90 × 152.6 mm with two copper layers. The batteries go in the notch, behind the screen.

| Front | Back |
|---|---|
| ![Front of the board](docs/pcb/front.png) | ![Back of the board](docs/pcb/back.png) |

The screen plugs into a socket. The ESP32-S3 board (on the back) and the amplifier are soldered in by their own pins, the joystick connects with five wires, and the speaker's wires go into the amplifier's screw terminal.

The layout passes KiCad's design rules check and matches the schematic. Check the module sizes and hole positions against your own parts before ordering one.

[<img src="docs/pcb/schematic.png" alt="Schematic of the handheld game system" width="800">](docs/pcb/schematic.pdf)

([PDF](docs/pcb/schematic.pdf))

## 3D-printed case

| Front | Back | Parts |
|---|---|---|
| ![Case, front](docs/case/closed.png) | ![Case, back](docs/case/back.png) | ![Case, taken apart](docs/case/exploded.png) |

97 × 160 × 31 mm, plus the joystick. The files to print are in [`case/stl`](case/stl): shell, bottom, battery door and five buttons. They print without supports, already lying the right way.

**Measure your own parts before printing.** Only the screen's sizes come from its maker's drawing. The joystick, battery holder, speaker, amplifier and ESP32-S3 heights are estimates, marked `(m)` at the top of [`case/generate_case.py`](case/generate_case.py). Change them there and run it again; it checks that everything still fits.

**Check the microSD slot before soldering the ESP32-S3 board.** The slot is on the back of that board, facing the circuit board 2.5 mm away. A card that slides out toward the USB or antenna end should be reachable with the case open. One that slides out toward a row of pins would be stuck.

To put it together:

1. Drop the buttons into the shell from inside and fix the speaker in its frame with thin double-sided tape.
2. Connect the speaker, joystick and battery wires, plug in the screen, and lay the circuit board in the shell.
3. Hold the screen's free end with two M3 × 6 screws. Don't tighten them hard: the glass is just above.
4. Close the bottom with seven M3 × 16 screws. The battery door hooks in on one side and takes one M3 × 6 screw.

To make the files again:

```sh
pip install manifold3d numpy pillow      # in a virtual environment
python3 case/generate_case.py
```

## Main parts

| Part | Notes |
|---|---|
| Freenove ESP32-S3 WROOM | Needs PSRAM (N8R8 or N16R8). Its built-in microSD slot holds the games |
| 2.8" SPI screen, ILI9341, 320x240 | 14-pin module |
| Thumb joystick module | Direction control; pressing it in is a sixth button |
| 5 push buttons | A, B, Start, Select, Option |
| MAX98357A amplifier module | I2S sound |
| Speaker | 4 to 8 Ω |
| 3 × AA batteries and holder | 4.5 V, boosted to 5 V by a TPS61023 |

## Pin map

| GPIO | Goes to |
|---|---|
| 6, 7, 15 | Joystick VRx, VRy, SW (press) |
| 42, 41 | Buttons A, B |
| 1, 17, 0 | Buttons Start, Select, Option (0 is also the board's BOOT button) |
| 13, 12, 11 | Screen CS, RESET, DC |
| 10, 9, 46 | Screen SDI (MOSI), SCK, LED (backlight) |
| 48, 47, 21 | Amplifier LRC, BCLK, DIN |
| 38, 39, 40 | microSD slot, on the ESP32-S3 board |

On the breadboard only, to save wires:

| GPIO | Must be |
|---|---|
| 4, 5 | Low and high: they power the joystick (under 1 mA) |
| 18, 19 | High: touch chip off, amplifier on |
| 14 | **Never an output:** the screen's GND pin grounds it |
| 3, 8, 16, 20 | Inputs: they touch unused screen and amplifier pins |

Buttons connect to ground and use the ESP32's own pull-ups.

## Before you connect power

- **Joystick:** power it from 3.3 V, even though its pin is printed "+5V". On the breadboard, GPIO 5 does this.
- **Screen:** VCC takes 5 V; the signals are 3.3 V. The pin order is the [MSP2807 module's](http://www.lcdwiki.com/2.8inch_SPI_Module_ILI9341_SKU:MSP2807). Check it against the labels on yours.
- **USB:** switch the battery off before plugging in USB.

## Regenerating the breadboard drawings

```sh
python3 hardware/draw.py           # breadboard and schematic drawings (needs Chromium)
python3 hardware/build_sheet.py    # the build sheet
python3 hardware/check_wiring.py   # checks the breadboard and the test's pins against the KiCad schematic
```

## Regenerating the KiCad files

Python scripts write the schematic and the board for KiCad 9. The schematic script checks its own wiring before saving. The board script needs numpy and gcc, and takes about half a minute:

```sh
python3 pcb/generate_schematic.py
kicad-cli sch erc pcb/handheld_game_system.kicad_sch
python3 pcb/generate_pcb.py
kicad-cli pcb drc --schematic-parity pcb/handheld_game_system.kicad_pcb
```

## Games

No games are included. Use homebrew games or copies of cartridges you own.

Not affiliated with or endorsed by Nintendo.

## License

[MIT](LICENSE)
