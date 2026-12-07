#include "display.h"
#include "config.h"

static Arduino_DataBus *bus = new Arduino_ESP32SPI(PIN_LCD_DC, PIN_LCD_CS, PIN_LCD_SCK, PIN_LCD_MOSI, GFX_NOT_DEFINED);
#if PANEL == PANEL_ILI9488
static Arduino_TFT *g = new Arduino_ILI9488_18bit(bus, PIN_LCD_RST, 0 /* portrait 320x480 */, false);
#elif PANEL == PANEL_ST7789
static Arduino_TFT *g = new Arduino_ST7789(bus, PIN_LCD_RST, 0 /* portrait 240x320 */, false, 240, 320);
#else
static Arduino_TFT *g = new Arduino_ILI9341(bus, PIN_LCD_RST, 0 /* portrait 240x320 */, false);
#endif
static uint32_t curHz = 0;

void displaySetup(uint32_t spiHz) {
  pinMode(PIN_LCD_BL, OUTPUT);
  digitalWrite(PIN_LCD_BL, HIGH);
  g->begin(spiHz);
  curHz = spiHz;
  g->setTextWrap(false);
  g->fillScreen(C_BLACK);
}

Arduino_GFX *gfx() { return g; }
uint32_t displaySpiHz() { return curHz; }

void displayCenterText(const char *s, int y, uint16_t color, uint8_t size) {
  g->setTextSize(size);
  int w = strlen(s) * 6 * size;              // built-in 6x8 font
  g->setTextColor(color, C_BLACK);
  g->setCursor((SCR_W - w) / 2, y);
  g->print(s);
}

void displayHeader(const char *title, const char *sub) {
  g->fillRect(0, 0, SCR_W, 40, C_DARK);
  g->setTextSize(2);
  g->setTextColor(C_WHITE, C_DARK);
  g->setCursor(6, 4);
  g->print(title);
  g->setTextSize(1);
  g->setTextColor(C_GOLD, C_DARK);
  g->setCursor(6, 26);
  g->printf("%s  SPI %lu MHz", sub, (unsigned long)(curHz / 1000000));
}

void displayFooter(const char *line) {
  g->fillRect(0, SCR_H - 22, SCR_W, 22, C_DARK);
  g->setTextSize(1);
  g->setTextColor(C_WHITE, C_DARK);
  g->setCursor(6, SCR_H - 15);
  g->print(line);
}

// Raw window write in the panel's native pixel format (ILI9488 SPI: 3 bytes R,G,B per pixel, 6 bits used).
// Skips Arduino_GFX's per-pixel 16->18 bit conversion: one window command + one bulk SPI transfer.
void displayBlitRaw(int16_t x, int16_t y, uint16_t w, uint16_t h, uint8_t *buf, uint32_t len) {
  g->startWrite();
  g->writeAddrWindow(x, y, w, h);
  bus->writeBytes(buf, len);
  g->endWrite();
}
