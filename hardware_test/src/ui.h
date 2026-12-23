// What the test keeps track of, and how it is drawn. No hardware access here,
// so sim/ can run the same code on a computer.
#pragma once
#include <Adafruit_GFX.h>

const uint16_t BLACK = 0x0000, WHITE = 0xFFFF, GRAY = 0x8410, DARK = 0x2945,
               GREEN = 0x07E0, YELLOW = 0xFFE0, RED = 0xF800;
const int BUTTONS = 6;
const char *const BUTTON_NAME[BUTTONS] = {"A", "B", "START", "SELECT", "OPTION", "STICK"};
const char *const DIR_NAME[4] = {"LEFT", "RIGHT", "UP", "DOWN"};

struct State {
  bool down[BUTTONS] = {};     // pressed now
  bool passed[BUTTONS] = {};   // was pressed, then let go
  int x = 2048, y = 2048;      // joystick, 0 to 4095
  int midX = 2048, midY = 2048;
  bool dir[4] = {};            // each direction reached
  bool psram = false, card = false;
  char psramText[27] = "", cardText[27] = "";
};

// A button wired straight to ground is always down, so it never passes.
inline void updateButton(State &s, int i, bool down) {
  if (s.down[i] && !down) s.passed[i] = true;
  s.down[i] = down;
}

inline void updateStick(State &s, int x, int y) {
  const int FAR = 1200;        // counts from the middle; the stick reaches about 2000
  s.x = x;
  s.y = y;
  if (x < s.midX - FAR) s.dir[0] = true;
  if (x > s.midX + FAR) s.dir[1] = true;
  if (y < s.midY - FAR) s.dir[2] = true;
  if (y > s.midY + FAR) s.dir[3] = true;
}

// The stick should rest near half of 3.3 V.
inline bool stickCentered(const State &s) {
  return s.midX > 1300 && s.midX < 2800 && s.midY > 1300 && s.midY < 2800;
}

inline bool allPassed(const State &s) {
  bool ok = s.psram && s.card && stickCentered(s);
  for (bool b : s.passed) ok = ok && b;
  for (bool d : s.dir) ok = ok && d;
  return ok;
}

inline void label(Adafruit_GFX &g, int x, int y, const char *t, uint16_t c, uint16_t bg = BLACK, int size = 1) {
  g.setTextSize(size);
  g.setTextColor(c, bg);
  g.setCursor(x, y);
  g.print(t);
}

const int PAD_X = 12, PAD_Y = 122, PAD = 88;   // the joystick square

inline void drawFrame(Adafruit_GFX &g) {
  g.fillScreen(BLACK);
  label(g, 12, 8, "Hardware test", WHITE, BLACK, 2);
  label(g, 12, 30, "Press every button. Each plays a different note.", GRAY);
  label(g, 12, 108, "Move the stick to all four sides.", GRAY);
  g.drawRect(PAD_X - 1, PAD_Y - 1, PAD + 2, PAD + 2, GRAY);
}

inline void drawButton(Adafruit_GFX &g, const State &s, int i) {
  const int w = 94, h = 24, x = 12 + (i % 3) * 101, y = 44 + (i / 3) * 30;
  uint16_t bg = s.down[i] ? YELLOW : s.passed[i] ? GREEN : DARK;
  g.fillRect(x, y, w, h, bg);
  label(g, x + (w - 12 * (int)strlen(BUTTON_NAME[i])) / 2 + 1, y + 5, BUTTON_NAME[i], bg == DARK ? WHITE : BLACK, bg, 2);
}

inline int dot(int v) { return 4 + (long)constrain(v, 0, 4095) * (PAD - 9) / 4095; }

inline void drawStick(Adafruit_GFX &g, const State &s) {
  static int ox = -1, oy;
  if (ox >= 0) g.fillCircle(ox, oy, 4, BLACK);
  ox = PAD_X + dot(s.x);
  oy = PAD_Y + dot(s.y);
  g.fillCircle(ox, oy, 4, YELLOW);
  char t[27];
  snprintf(t, sizeof t, "VRx %4d  VRy %4d", s.x, s.y);
  label(g, 116, 124, t, stickCentered(s) ? WHITE : RED);
  for (int i = 0; i < 4; i++) label(g, 116 + i * 48, 140, DIR_NAME[i], s.dir[i] ? GREEN : GRAY);
}

inline void drawStatus(Adafruit_GFX &g, const State &s) {
  char t[40];
  snprintf(t, sizeof t, "Memory  %-24s", s.psramText);
  label(g, 116, 162, t, s.psram ? GREEN : RED);
  snprintf(t, sizeof t, "SD card %-24s", s.cardText);
  label(g, 116, 178, t, s.card ? GREEN : RED);
  label(g, 116, 194, "OPTION checks the card again", GRAY);
  bool ok = allPassed(s);
  g.fillRect(0, 216, 320, 24, ok ? GREEN : DARK);
  label(g, 12, 221, ok ? "ALL PASSED. Sound OK?" : "Not finished yet", ok ? BLACK : WHITE, ok ? GREEN : DARK, 2);
}
