// Display / animation test cases. Each runs TEST_MS and returns its numbers.
#pragma once
#include <Arduino.h>

struct TestResult {
  const char *name;
  float fps;          // frames (or bar updates) per second
  float readMs;       // average SD read per frame, ms (0 if not used)
  float blitMs;       // average draw per frame, ms
  uint32_t lateUs;    // worst lateness of the 1 kHz "dosing" loop on core 1, µs
  bool skipped;
};

bool testsAlloc();                 // buffers in internal RAM / PSRAM
TestResult testTouchHalves();      // touch: screen split in two (1 / 2 servings) + raw values
TestResult testProgressUi();       // Premium Basic: static UI + measured progress bar
TestResult testProcedural();       // gold ring animation computed in RAM, 160x160
TestResult testSdSprite();         // 160x160 frames streamed from SD
TestResult testSdSpritePsram();    // same frames preloaded to PSRAM
TestResult testSdFull();           // full-screen frames streamed from SD
