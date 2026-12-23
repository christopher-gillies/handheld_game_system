# Handheld game system

A battery-powered handheld built around a Freenove ESP32-S3 board, with a 2.8" color screen, a thumb joystick, five buttons and sound. For use with NES emulator.

**Status:** schematic only. It passes KiCad's electrical rules check, but it has not been built or tested on real hardware. There is no board layout, firmware setup or case yet.

## Schematic

[<img src="docs/pcb/schematic.png" alt="Schematic of the handheld game system" width="800">](docs/pcb/schematic.pdf)

([PDF](docs/pcb/schematic.pdf))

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
| 1 | Joystick SW (press) |
| 4, 5 | Joystick VRx, VRy |
| 6, 7 | Buttons A, B |
| 15, 16, 8 | Buttons Start, Select, Option |
| 9, 10 | Screen DC, CS |
| 11, 12 | Screen SDI (MOSI), SCK |
| 14, 21 | Screen RESET, LED (backlight) |
| 41, 42, 18 | Amplifier BCLK, LRC, DIN |
| 38, 39, 40 | microSD slot, on the ESP32-S3 board |

Buttons connect to ground and use the ESP32's own pull-ups.

## Before you connect power

- **Joystick:** power it from 3.3 V, even though its pin is printed "+5V".
- **Screen:** VCC takes 5 V; the signals are 3.3 V. The pin order is the [MSP2807 module's](http://www.lcdwiki.com/2.8inch_SPI_Module_ILI9341_SKU:MSP2807). Check it against the labels on yours.
- **USB:** switch the battery off before plugging in USB.

## Regenerating the schematic

The schematic is written by a Python script for KiCad 9, which checks its own wiring before saving:

```sh
python3 pcb/generate_schematic.py
kicad-cli sch erc pcb/handheld_game_system.kicad_sch
```

## Games

No games are included. Use homebrew games or copies of cartridges you own.

Not affiliated with or endorsed by Nintendo.

## License

[MIT](LICENSE)
