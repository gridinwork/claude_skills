// DMA output to the SPI panel through the ESP-IDF spi_master driver (SPI3_HOST).
// Strips are queued (window command + pixel data); the CPU renders the next strip while DMA sends the previous one.
// Use after all Arduino_GFX drawing is done: the display pins are re-routed to SPI3.
#pragma once
#include <Arduino.h>

bool lcdDmaInit(uint32_t hz, size_t maxStripBytes);
// Queue one window (x, y, w, h) with pixel bytes buf (native panel format). Non-blocking unless 2 strips already in flight.
void lcdDmaQueue(int x, int y, int w, int h, const uint8_t *buf, size_t bytes);
void lcdDmaWaitAll();          // wait until every queued strip is sent
