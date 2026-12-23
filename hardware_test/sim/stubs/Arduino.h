// Just enough of Arduino for Adafruit_GFX to compile on a computer
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include <string>
#define PROGMEM
#define pgm_read_byte(p) (*(const uint8_t *)(p))
#define pgm_read_word(p) (*(const uint16_t *)(p))
#define pgm_read_dword(p) (*(const uint32_t *)(p))
#define constrain(v, a, b) ((v) < (a) ? (a) : (v) > (b) ? (b) : (v))
typedef bool boolean;
inline void yield() {}
class __FlashStringHelper;
struct String : std::string { using std::string::string; };
struct Print {
  virtual ~Print() {}
  virtual size_t write(uint8_t) = 0;
  size_t print(const char *t) { size_t n = 0; while (*t) n += write(*t++); return n; }
};
