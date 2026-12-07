#include "touch.h"
#include "config.h"

#if TOUCH_ENABLED
// XPT2046 control bytes: start bit, channel, 12-bit, differential, power-down between conversions
static const uint8_t CMD_X  = 0xD0;   // A2..A0 = 101 (X+)
static const uint8_t CMD_Y  = 0x90;   // 001 (Y+)
static const uint8_t CMD_Z1 = 0xB0;   // 011
static const uint8_t CMD_Z2 = 0xC0;   // 100

static uint16_t xfer(uint8_t cmd) {
  // send 8-bit command, then clock in 16 bits (12-bit result left-aligned after 1 busy bit)
  for (int i = 7; i >= 0; i--) {
    digitalWrite(PIN_T_DIN, (cmd >> i) & 1);
    digitalWrite(PIN_T_CLK, HIGH); delayMicroseconds(1);
    digitalWrite(PIN_T_CLK, LOW);  delayMicroseconds(1);
  }
  digitalWrite(PIN_T_DIN, LOW);
  uint16_t v = 0;
  for (int i = 0; i < 16; i++) {
    digitalWrite(PIN_T_CLK, HIGH); delayMicroseconds(1);
    v = (v << 1) | (digitalRead(PIN_T_DO) & 1);
    digitalWrite(PIN_T_CLK, LOW);  delayMicroseconds(1);
  }
  return (v >> 3) & 0x0FFF;
}

static int median3(int a, int b, int c) {
  if (a > b) { int t = a; a = b; b = t; }
  if (b > c) { int t = b; b = c; c = t; }
  if (a > b) { int t = a; a = b; b = t; }
  return b;
}

void touchSetup() {
  pinMode(PIN_T_CLK, OUTPUT); digitalWrite(PIN_T_CLK, LOW);
  pinMode(PIN_T_DIN, OUTPUT); digitalWrite(PIN_T_DIN, LOW);
  pinMode(PIN_T_CS, OUTPUT);  digitalWrite(PIN_T_CS, HIGH);
  pinMode(PIN_T_DO, INPUT);
  pinMode(PIN_T_IRQ, INPUT_PULLUP);     // PENIRQ: open-drain, LOW while pressed
}

TouchPoint touchRead() {
  TouchPoint p{false, 0, 0, 0, 0, 0};
  if (digitalRead(PIN_T_IRQ) == HIGH) return p;          // nothing touches the panel
  digitalWrite(PIN_T_CS, LOW);
  int z1 = xfer(CMD_Z1), z2 = xfer(CMD_Z2);
  p.z = z1 + 4095 - z2;
  int x1 = xfer(CMD_X), x2 = xfer(CMD_X), x3 = xfer(CMD_X);
  int y1 = xfer(CMD_Y), y2 = xfer(CMD_Y), y3 = xfer(CMD_Y);
  xfer(0x00);                                            // power down, PENIRQ re-enabled
  digitalWrite(PIN_T_CS, HIGH);
  p.rawX = median3(x1, x2, x3);
  p.rawY = median3(y1, y2, y3);
  if (p.z < TOUCH_Z_MIN) return p;
  p.pressed = true;
  p.x = constrain(map(p.rawX, TOUCH_X_MIN, TOUCH_X_MAX, 0, SCR_W - 1), 0, SCR_W - 1);
  p.y = constrain(map(p.rawY, TOUCH_Y_MIN, TOUCH_Y_MAX, 0, SCR_H - 1), 0, SCR_H - 1);
  return p;
}
#else
void touchSetup() {}
TouchPoint touchRead() { return TouchPoint{false, 0, 0, 0, 0, 0}; }
#endif
