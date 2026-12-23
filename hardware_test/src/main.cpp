// Tests the screen, buttons, joystick, sound, memory and SD card.
// Everything is also printed over USB at 115200 baud, in case the screen is the
// part that does not work. It only reads the SD card and never writes to it.
#include <Arduino.h>
#include <Adafruit_ILI9341.h>
#include <ESP_I2S.h>
#include <SD_MMC.h>
#include <SPI.h>
#include "pins.h"
#include "ui.h"

const int BUTTON_PIN[BUTTONS] = {BTN_A, BTN_B, BTN_START, BTN_SELECT, BTN_OPTION, JOY_SW};
const int NOTE[BUTTONS] = {523, 587, 659, 784, 880, 1047};   // Hz
const int SCREEN_ROTATION = 3; // use 1 if the picture is upside down
const int RATE = 22050;
const int VOLUME = 3000;       // of 32767: quiet, for a small speaker on USB power

Adafruit_ILI9341 tft(&SPI, TFT_DC, TFT_CS, TFT_RST);
I2SClass i2s;
State s;
volatile int toneHz = 0;       // 0 is silence

// Runs on its own, so drawing never interrupts the sound.
void soundTask(void *) {
  static int16_t buf[256 * 2];
  float phase = 0, level = 0;
  int hz = 0;
  for (;;) {
    int want = toneHz;
    if (want) hz = want;
    for (int i = 0; i < 256; i++) {
      level += ((want ? VOLUME : 0) - level) * 0.005f;   // fade in and out: no clicks
      phase += 2 * PI * hz / RATE;
      if (phase > 2 * PI) phase -= 2 * PI;
      buf[2 * i] = buf[2 * i + 1] = level * sinf(phase);
    }
    i2s.write((uint8_t *)buf, sizeof buf);               // waits until there is room
  }
}

void checkMemory() {
  size_t size = ESP.getPsramSize();
  if (!size) {
    snprintf(s.psramText, sizeof s.psramText, "NO PSRAM FOUND");
  } else {
    const size_t n = 1 << 18;                            // 1 MB of 32-bit numbers
    uint32_t *p = (uint32_t *)ps_malloc(n * 4);
    bool ok = p;
    for (size_t i = 0; ok && i < n; i++) p[i] = i * 2654435761u;
    for (size_t i = 0; ok && i < n; i++) ok = p[i] == (uint32_t)(i * 2654435761u);
    free(p);
    s.psram = ok;
    snprintf(s.psramText, sizeof s.psramText, ok ? "%u MB OK" : "%u MB, TEST FAILED", (unsigned)((size + (1 << 19)) >> 20));
  }
  Serial.printf("Memory: %s\n", s.psramText);
}

void checkCard() {
  SD_MMC.end();
  s.card = SD_MMC.setPins(SD_CLK, SD_CMD, SD_D0) && SD_MMC.begin("/sdcard", true);   // true: 1 data line
  if (s.card) {
    File root = SD_MMC.open("/");
    s.card = root;
    snprintf(s.cardText, sizeof s.cardText, root ? "%u MB OK" : "CANNOT READ", (unsigned)(SD_MMC.cardSize() >> 20));
  } else {
    snprintf(s.cardText, sizeof s.cardText, "NO CARD, OR NOT FAT32");
  }
  Serial.printf("SD card: %s\n", s.cardText);
}

void colorTest() {
  const struct { uint16_t color; const char *name; } C[] = {{RED, "RED"}, {GREEN, "GREEN"}, {0x001F, "BLUE"}, {WHITE, "WHITE"}};
  for (auto &c : C) {
    tft.fillScreen(c.color);
    label(tft, 20, 20, c.name, c.color == WHITE || c.color == GREEN ? BLACK : WHITE, c.color, 4);
    Serial.printf("The screen should be %s\n", c.name);
    delay(900);
  }
}

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("\nHandheld game system: hardware test");
  for (int p : {TOUCH_CS, JOY_VCC}) { pinMode(p, OUTPUT); digitalWrite(p, HIGH); }
  pinMode(JOY_GND, OUTPUT);
  digitalWrite(JOY_GND, LOW);
  for (int p : BUTTON_PIN) pinMode(p, INPUT_PULLUP);
  pinMode(TFT_LED, OUTPUT);
  digitalWrite(TFT_LED, HIGH);
  SPI.begin(TFT_SCK, -1, TFT_MOSI, -1);
  tft.begin(20000000);         // slower than it can go: kinder to jumper wires
  tft.setRotation(SCREEN_ROTATION);
  colorTest();

  pinMode(AMP_SD, OUTPUT);     // GPIO 19 and 20 are the USB port's pins: upload through the UART port
  digitalWrite(AMP_SD, HIGH);
  pinMode(20, INPUT);
  i2s.setPins(AMP_BCLK, AMP_LRC, AMP_DIN);
  if (i2s.begin(I2S_MODE_STD, RATE, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO))
    xTaskCreate(soundTask, "sound", 4096, nullptr, 5, nullptr);
  else
    Serial.println("Sound: could not start");

  checkMemory();
  checkCard();
  long x = 0, y = 0;           // where the stick rests; leave it alone during start-up
  for (int i = 0; i < 32; i++) { x += analogRead(JOY_X); y += analogRead(JOY_Y); delay(2); }
  s.midX = x / 32;
  s.midY = y / 32;
  Serial.printf("Joystick at rest: VRx %d, VRy %d (%s)\n", s.midX, s.midY, stickCentered(s) ? "OK" : "should be about 2000");

  updateStick(s, s.midX, s.midY);
  drawFrame(tft);
  for (int i = 0; i < BUTTONS; i++) drawButton(tft, s, i);
  drawStick(tft, s);
  drawStatus(tft, s);
}

void loop() {
  bool wasDone = allPassed(s);
  int hz = 0;
  for (int i = 0; i < BUTTONS; i++) {
    bool down = digitalRead(BUTTON_PIN[i]) == LOW, before = s.down[i];
    if (down) hz = NOTE[i];
    if (down == before) continue;
    updateButton(s, i, down);
    drawButton(tft, s, i);
    Serial.printf("%s %s\n", BUTTON_NAME[i], down ? "pressed" : "released");
    if (i == 4 && down) { checkCard(); drawStatus(tft, s); }
  }
  toneHz = hz;

  bool before[4];
  memcpy(before, s.dir, sizeof before);
  int x = 0, y = 0;
  for (int i = 0; i < 8; i++) { x += analogRead(JOY_X); y += analogRead(JOY_Y); }
  x /= 8;
  y /= 8;
  if (abs(x - s.x) > 20 || abs(y - s.y) > 20) {
    updateStick(s, x, y);
    drawStick(tft, s);
    for (int i = 0; i < 4; i++)
      if (s.dir[i] && !before[i]) Serial.printf("Joystick %s (VRx %d, VRy %d)\n", DIR_NAME[i], x, y);
  }
  if (allPassed(s) != wasDone) {
    drawStatus(tft, s);
    if (!wasDone) Serial.println("ALL PASSED. Did you see the colors and hear the notes?");
  }
  delay(20);                   // also hides button bounce
}
