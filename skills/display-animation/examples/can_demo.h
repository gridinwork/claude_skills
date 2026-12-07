// Full-screen colour demo: a drink can (fictional "FUEL ORANGE") rotating 360 degrees.
// Rendered live: label texture (unrolled 360 deg, in flash -> PSRAM, column-major) mapped onto a cylinder
// column by column, with diffuse light and a specular highlight. No SD card needed.
#pragma once
#include <Arduino.h>

bool canDemoSetup();      // allocate buffers, copy texture, draw static background
void canDemoRun();        // never returns: renders frames, prints fps every 2 s
