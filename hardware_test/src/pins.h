// GPIO numbers, the same as in pcb/generate_schematic.py and hardware/draw.py
#pragma once
enum {
  TFT_CS = 10, TFT_DC = 9, TFT_RST = 14, TFT_MOSI = 11, TFT_SCK = 12, TFT_LED = 21,
  JOY_X = 4, JOY_Y = 5, JOY_SW = 1,
  BTN_A = 6, BTN_B = 7, BTN_START = 15, BTN_SELECT = 16, BTN_OPTION = 8,
  AMP_BCLK = 41, AMP_LRC = 42, AMP_DIN = 18,
  SD_CMD = 38, SD_CLK = 39, SD_D0 = 40,
};
