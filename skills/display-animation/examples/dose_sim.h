// Stand-in for the dispenser control loop: 1 kHz task on core 1 with ~150 µs of work per tick.
// Measures how late each tick wakes up while the display test runs on core 0.
// If the animation disturbs real-time work, max lateness grows.
#pragma once
#include <Arduino.h>

void doseSimStart();
void doseSimReset();
uint32_t doseSimMaxLateUs();     // worst wake-up lateness since reset
uint32_t doseSimTicks();         // ticks since reset
