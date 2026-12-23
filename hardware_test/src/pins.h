// GPIO numbers, the same as in pcb/generate_schematic.py and hardware/draw.py
#pragma once
enum {
  TFT_CS = 13, TFT_DC = 11, TFT_RST = 12, TFT_MOSI = 10, TFT_SCK = 9, TFT_LED = 46,
  JOY_X = 6, JOY_Y = 7, JOY_SW = 15,
  BTN_A = 42, BTN_B = 41, BTN_START = 1, BTN_SELECT = 17,
  BTN_OPTION = 0,              // the ESP32 board's BOOT button
  AMP_BCLK = 47, AMP_LRC = 48, AMP_DIN = 21,
  SD_CMD = 38, SD_CLK = 39, SD_D0 = 40,

  // Breadboard only: these pins hold a module's pin high or low, which saves a wire
  JOY_GND = 4,                 // low
  JOY_VCC = 5,                 // high: 3.3 V for the joystick, under 1 mA
  TOUCH_CS = 18,               // high: keeps the touch chip off
  AMP_SD = 19,                 // high: amp on
};
// The screen grounds GPIO 14 on the breadboard. Never make it an output.
