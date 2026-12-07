#include "dose_sim.h"
#include "config.h"

static volatile uint32_t maxLate = 0;
static volatile uint32_t ticks = 0;
static volatile bool resetReq = false;

static void doseTask(void *) {
  TickType_t last = xTaskGetTickCount();
  uint32_t expected = micros();
  for (;;) {
    vTaskDelayUntil(&last, pdMS_TO_TICKS(1));        // 1 ms tick (Arduino-ESP32: 1000 Hz RTOS tick)
    expected += DOSE_PERIOD_US;
    uint32_t now = micros();
    if (resetReq) {
      resetReq = false; maxLate = 0; ticks = 0; expected = now;
      continue;
    }
    int32_t late = (int32_t)(now - expected);
    if (late > 0 && (uint32_t)late > maxLate) maxLate = late;
    if (late > 5000) expected = now;                  // resync after a long stall (still recorded)
    ticks++;
    uint32_t t0 = micros();                           // ~150 µs of "work" (HX711 read, PID, PWM)
    volatile uint32_t acc = 0;
    while (micros() - t0 < 150) acc++;
  }
}

void doseSimStart() {
  xTaskCreatePinnedToCore(doseTask, "doseSim", 4096, nullptr, configMAX_PRIORITIES - 2, nullptr, 1);
}
void doseSimReset() { resetReq = true; }
uint32_t doseSimMaxLateUs() { return maxLate; }
uint32_t doseSimTicks() { return ticks; }
