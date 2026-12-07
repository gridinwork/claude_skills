// FUEL WALL — display animation test on the PRJ board (ESP32-S3).
// Question it answers: can the module controller drive a small TFT with animation (from SD or computed)
// and read the touch panel WITHOUT disturbing the dispensing control loop?
// Core 0: this test (display, SD, touch). Core 1: 1 kHz "dosing" loop that measures its own lateness.
// Results: on screen and on USB serial (115200). Each suite runs at 20 MHz, then 40 MHz SPI.
#include <Arduino.h>
#include "config.h"
#include "display.h"
#include "sdframes.h"
#include "dose_sim.h"
#include "touch.h"
#include "tests.h"
#include "can_demo.h"

#ifndef DEMO_CAN
#define DEMO_CAN 0      // 1 = only the full-screen rotating can demo (env:ora_can_demo)
#endif

static void canTask(void *) { canDemoRun(); }

static void printSummary(TestResult *r, int n) {
  Serial.println("\n===== SUMMARY =====");
  gfx()->fillScreen(C_BLACK);
  displayHeader("SUMMARY", "fps / dosing late");
  gfx()->setTextSize(1);
  int y = 52;
  for (int i = 0; i < n; i++) {
    char s[80];
    if (r[i].skipped) snprintf(s, sizeof(s), "%-16s skipped", r[i].name);
    else snprintf(s, sizeof(s), "%-16s %5.1f fps  late %lu us", r[i].name, r[i].fps, (unsigned long)r[i].lateUs);
    Serial.println(s);
    gfx()->setTextColor(r[i].skipped ? C_GREY : C_WHITE, C_BLACK);
    gfx()->setCursor(6, y); gfx()->print(s); y += 14;
  }
  Serial.println("===================\n");
}

// Pass counter survives esp_restart(): pass 0 = 20 MHz SPI, pass 1 = 40 MHz.
// (Re-initialising the panel with a second gfx->begin() hung the task — found 03.12 on the PRJ board.)
RTC_NOINIT_ATTR static uint32_t passMagic, passNo;

static void appTask(void *) {
  uint32_t hz = displaySpiHz();
  TestResult r[6];
  int n = 0;
  if (passNo == 0) r[n++] = testTouchHalves();
  r[n++] = testProgressUi();
  r[n++] = testProcedural();
  r[n++] = testSdSprite();
  r[n++] = testSdSpritePsram();
  r[n++] = testSdFull();
  printSummary(r, n);
  Serial.printf("pass %lu done at %lu MHz\n", (unsigned long)passNo, (unsigned long)(hz / 1000000));
  delay(8000);
  passNo = (passNo + 1) % 2;
  esp_restart();
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\nFUEL WALL display animation test (PRJ board)");
  // keep PRJ lamp and audio off
  for (int p : {PIN_LED_WARM, PIN_LED_COOL, PIN_AMP_CTRL, PIN_CODEC_XSMT}) { pinMode(p, OUTPUT); digitalWrite(p, LOW); }
  Serial.printf("PSRAM %u bytes free, internal %u bytes free\n", (unsigned)ESP.getFreePsram(), (unsigned)ESP.getFreeHeap());
  if (passMagic != 0xF0E1D2C3) { passMagic = 0xF0E1D2C3; passNo = 0; }
  Serial.printf("pass %lu\n", (unsigned long)passNo);
#if DEMO_CAN
  Serial.setTxTimeoutMs(0);          // never block the animation when no PC reads the USB port
  displaySetup(LCD_SPI_FAST_HZ);
  doseSimStart();
  if (!canDemoSetup()) {
    displayCenterText("CAN DEMO: ALLOC FAILED", SCR_H / 2, C_RED, 1);
    for (;;) delay(1000);
  }
  xTaskCreatePinnedToCore(canTask, "can", 8192, nullptr, 1, nullptr, 0);
  return;
#endif
  displaySetup(passNo == 0 ? LCD_SPI_HZ : LCD_SPI_FAST_HZ);
  displayCenterText("FUEL WALL", SCR_H / 2 - 30, C_GOLD, 3);
  displayCenterText("display test", SCR_H / 2 + 6, C_WHITE, 2);
  touchSetup();
  sdSetup();
  if (!testsAlloc()) {
    displayCenterText("BUFFER ALLOC FAILED", SCR_H / 2 + 40, C_RED, 1);
    Serial.println("buffer alloc failed");
    for (;;) delay(1000);
  }
  delay(1200);
  doseSimStart();
  xTaskCreatePinnedToCore(appTask, "app", 16384, nullptr, 1, nullptr, 0);
}

void loop() { vTaskDelete(nullptr); }   // all work is in tasks
