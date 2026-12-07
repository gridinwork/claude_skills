// microSD frame reader: raw RGB565 frames made by tools/make_frames.py.
#pragma once
#include <Arduino.h>

bool sdSetup();                              // mount card on its own SPI bus, count frames
bool sdMounted();
int sdSpriteCount();                         // /anim/spr_NNN.raw
int sdFullCount();                           // /anim/full_NNN.raw
// Read frame idx into buf (size bytes). Returns read time in µs, or -1 on error.
int32_t sdReadSprite(int idx, uint16_t *buf);
int32_t sdReadFull(int idx, uint16_t *buf);
