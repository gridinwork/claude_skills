// Display driver wrapper (Arduino_GFX, ILI9488 18-bit over SPI). Knows nothing about tests.
#pragma once
#include <Arduino_GFX_Library.h>

void displaySetup(uint32_t spiHz);          // (re)initialise panel at the given SPI clock
Arduino_GFX *gfx();
uint32_t displaySpiHz();
void displayCenterText(const char *s, int y, uint16_t color, uint8_t size);
void displayHeader(const char *title, const char *sub);   // top bar: test name + SPI clock
void displayFooter(const char *line);                     // bottom bar: live stats
void displayBlitRaw(int16_t x, int16_t y, uint16_t w, uint16_t h, uint8_t *buf, uint32_t len);
