// Runs the test's logic and draws its screens on a computer. See run.sh.
#include <cassert>
#include "../src/ui.h"

// Text outside the screen is an error, so this checks the layout too.
struct Screen : GFXcanvas16 {
  Screen() : GFXcanvas16(320, 240) {}
  size_t write(uint8_t c) override {
    assert(cursor_x >= 0 && cursor_y >= 0);
    assert(cursor_x + 5 * textsize_x <= 320 && cursor_y + 8 * textsize_y <= 240);
    drawn++;
    return Adafruit_GFX::write(c);
  }
  int drawn = 0;
};

static void save(Screen &g, const State &s, const char *name) {
  drawFrame(g);
  for (int i = 0; i < BUTTONS; i++) drawButton(g, s, i);
  drawStick(g, s);
  drawStatus(g, s);
  FILE *f = fopen(name, "wb");
  fprintf(f, "P6 320 240 255\n");
  for (int i = 0; i < 320 * 240; i++) {
    uint16_t c = g.getBuffer()[i];
    uint8_t p[3] = {uint8_t((c >> 11) * 255 / 31), uint8_t((c >> 5 & 63) * 255 / 63), uint8_t((c & 31) * 255 / 31)};
    fwrite(p, 1, 3, f);
  }
  fclose(f);
}

int main() {
  Screen g;
  State s;
  // Worst case at the start: nothing works, longest messages
  strcpy(s.psramText, "8 MB, TEST FAILED");
  strcpy(s.cardText, "NO CARD, OR NOT FAT32");
  assert(!allPassed(s));
  save(g, s, "start.ppm");

  s.psram = s.card = true;
  strcpy(s.psramText, "8 MB OK");
  strcpy(s.cardText, "30436 MB OK");
  updateButton(s, 0, true);
  assert(s.down[0] && !s.passed[0]);        // held down (or shorted) is not a pass
  updateButton(s, 0, true);
  assert(!s.passed[0]);
  updateButton(s, 0, false);
  assert(s.passed[0]);
  updateButton(s, 1, true);
  updateStick(s, 2300, 1900);
  for (bool d : s.dir) assert(!d);          // a small wobble counts for nothing
  updateStick(s, 0, 2048);
  assert(s.dir[0] && !s.dir[1] && !s.dir[2] && !s.dir[3]);
  updateStick(s, 3700, 400);
  assert(s.dir[1] && s.dir[2] && !s.dir[3]);
  save(g, s, "partway.ppm");

  updateStick(s, 4095, 4095);
  for (int i = 1; i < BUTTONS; i++) { assert(!allPassed(s)); updateButton(s, i, true); updateButton(s, i, false); }
  assert(allPassed(s));
  s.card = false;  assert(!allPassed(s));  s.card = true;
  s.midX = 0;      assert(!allPassed(s));   // VRx not connected
  s.midX = 4095;   assert(!allPassed(s));   // joystick on 5 V
  s.midX = 2048;   assert(allPassed(s));
  updateStick(s, 2048, 2048);
  save(g, s, "passed.ppm");
  assert(g.drawn > 600);                    // the text check really ran
  puts("OK: button, joystick and pass rules; all text fits the screen");
}
