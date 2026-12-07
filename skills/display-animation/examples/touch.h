// XPT2046 resistive touch, bit-banged SPI (own code, no library).
#pragma once
#include <Arduino.h>

struct TouchPoint {
  bool pressed;
  int x, y;      // screen pixels (portrait)
  int rawX, rawY, z;
};

void touchSetup();
TouchPoint touchRead();
