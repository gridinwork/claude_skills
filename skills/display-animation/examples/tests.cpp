#include "tests.h"
#include "config.h"
#include "display.h"
#include "sdframes.h"
#include "dose_sim.h"
#include "touch.h"
#include <esp_heap_caps.h>

static uint16_t *sprBuf = nullptr;      // SPR_W*SPR_H, internal RAM (fast, DMA-able)
static uint16_t *fullBuf = nullptr;     // SCR_W*SCR_H, PSRAM
static uint16_t *sprCache = nullptr;    // all sprite frames, PSRAM
static uint8_t *angTab = nullptr, *radTab = nullptr;   // procedural ring lookup, PSRAM
static uint16_t goldPal[256];

static const int SPR_X = (SCR_W - SPR_W) / 2;
static const int SPR_Y = 70;

bool testsAlloc() {
  sprBuf = (uint16_t *)heap_caps_malloc(SPR_W * SPR_H * 2, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
  fullBuf = (uint16_t *)heap_caps_malloc(SCR_W * SCR_H * 2, MALLOC_CAP_SPIRAM);
  angTab = (uint8_t *)heap_caps_malloc(SPR_W * SPR_H, MALLOC_CAP_SPIRAM);
  radTab = (uint8_t *)heap_caps_malloc(SPR_W * SPR_H, MALLOC_CAP_SPIRAM);
  if (!sprBuf || !fullBuf || !angTab || !radTab) return false;
  for (int y = 0; y < SPR_H; y++)
    for (int x = 0; x < SPR_W; x++) {
      float dx = x - SPR_W / 2 + 0.5f, dy = y - SPR_H / 2 + 0.5f;
      float r = sqrtf(dx * dx + dy * dy);
      float a = atan2f(dy, dx);                                     // -pi..pi
      angTab[y * SPR_W + x] = (uint8_t)((a + PI) * 255.0f / (2 * PI));
      radTab[y * SPR_W + x] = (uint8_t)min(255.0f, r);
    }
  for (int i = 0; i < 256; i++) goldPal[i] = rgb565(212 * i / 255, 175 * i / 255, 55 * i / 255);
  return true;
}

// ---------- helpers ----------
static void begin(const char *title, const char *sub) {
  Serial.printf("--- %s (%s), SPI %lu MHz\n", title, sub, (unsigned long)(displaySpiHz() / 1000000));
  gfx()->fillScreen(C_BLACK);
  displayHeader(title, sub);
  doseSimReset();
  delay(5);
}

static void footer(float fps, float rd, float bl) {
  char s[64];
  snprintf(s, sizeof(s), "%.1f fps  read %.1f ms  draw %.1f ms  late %lu us", fps, rd, bl,
           (unsigned long)doseSimMaxLateUs());
  displayFooter(s);
}

static TestResult finish(const char *name, uint32_t frames, uint32_t t0, uint64_t rdUs, uint64_t blUs) {
  float sec = (millis() - t0) / 1000.0f;
  TestResult r{name, frames / sec, frames ? rdUs / 1000.0f / frames : 0, frames ? blUs / 1000.0f / frames : 0,
               doseSimMaxLateUs(), false};
  footer(r.fps, r.readMs, r.blitMs);
  Serial.printf("[%s] SPI %lu MHz: %.1f fps, read %.2f ms, draw %.2f ms, dosing late max %lu us\n", name,
                (unsigned long)(displaySpiHz() / 1000000), r.fps, r.readMs, r.blitMs, (unsigned long)r.lateUs);
  delay(1500);
  return r;
}

static TestResult skipped(const char *name, const char *why) {
  begin(name, "SKIPPED");
  displayCenterText(why, SCR_H / 2, C_AMBER, 1);
  Serial.printf("[%s] skipped: %s\n", name, why);
  delay(1500);
  return TestResult{name, 0, 0, 0, 0, true};
}

// ---------- T0: touch, screen split in two halves ----------
static void drawHalf(bool top, bool active) {
  int y0 = top ? 44 : 44 + (SCR_H - 66) / 2, h = (SCR_H - 66) / 2 - 4;
  uint16_t frame = active ? C_GREEN : C_GOLD;
  gfx()->fillRect(4, y0, SCR_W - 8, h, active ? rgb565(10, 50, 25) : C_BLACK);
  gfx()->drawRoundRect(4, y0, SCR_W - 8, h, 12, frame);
  gfx()->drawRoundRect(5, y0 + 1, SCR_W - 10, h - 2, 11, frame);
  gfx()->setTextColor(C_WHITE);
  gfx()->setTextSize(3);
  const char *t = top ? "1 SCOOP" : "2 SCOOPS";
  gfx()->setCursor((SCR_W - strlen(t) * 18) / 2, y0 + h / 2 - 22);
  gfx()->print(t);
  gfx()->setTextSize(2);
  const char *s = top ? "30g  2.75" : "60g  5.50";
  gfx()->setCursor((SCR_W - strlen(s) * 12) / 2, y0 + h / 2 + 12);
  gfx()->print(s);
}

TestResult testTouchHalves() {
#if !TOUCH_ENABLED
  return skipped("T0 touch", "touch disabled in config.h");
#else
  begin("T0 touch", "press with a FINGER");
  drawHalf(true, false); drawHalf(false, false);
  int sel = -1; uint32_t t0 = millis(), presses = 0; bool was = false;
  while (millis() - t0 < TEST_MS + 8000) {
    TouchPoint p = touchRead();
    if (p.pressed) {
      int half = p.y < SCR_H / 2 ? 0 : 1;
      if (half != sel) { sel = half; drawHalf(true, sel == 0); drawHalf(false, sel == 1); }
      if (!was) { presses++; Serial.printf("[touch] raw x=%d y=%d z=%d -> x=%d y=%d half=%d\n", p.rawX, p.rawY, p.z, p.x, p.y, half + 1); }
      char s[64]; snprintf(s, sizeof(s), "raw %4d %4d z %4d -> %d portion", p.rawX, p.rawY, p.z, half + 1);
      displayFooter(s);
    }
    was = p.pressed;
    delay(15);
  }
  Serial.printf("[T0 touch] presses=%lu, last selection=%d\n", (unsigned long)presses, sel + 1);
  return TestResult{"T0 touch", (float)presses, 0, 0, doseSimMaxLateUs(), false};
#endif
}

// ---------- T1: Premium Basic UI + progress bar ----------
TestResult testProgressUi() {
  begin("T1 basic UI", "static + progress bar");
  int cx = SCR_W / 2;
  gfx()->drawRoundRect(cx - 30, 70, 60, 80, 6, C_WHITE);          // simple line icon: cup
  gfx()->drawFastHLine(cx - 36, 70, 72, C_WHITE);
  displayCenterText("DISPENSING", 170, C_WHITE, 2);
  displayCenterText("WHEY PROTEIN  VANILLA", 196, C_GOLD, 1);
  int bx = 20, by = 240, bw = SCR_W - 40, bh = 16;
  gfx()->drawRoundRect(bx - 2, by - 2, bw + 4, bh + 4, 4, C_GREY);
  uint32_t t0 = millis(), frames = 0; uint64_t bl = 0; int lastFill = 0;
  while (millis() - t0 < TEST_MS) {
    float grams = fmodf((millis() - t0) / 200.0f, 30.0f);       // 0…30 g repeating
    int fill = (int)(bw * grams / 30.0f);
    uint32_t s = micros();
    if (fill < lastFill) gfx()->fillRect(bx, by, bw, bh, C_DARK);
    gfx()->fillRect(bx, by, fill, bh, C_GREEN);
    char g[24]; snprintf(g, sizeof(g), "%4.1fg / 30g", grams);
    displayCenterText(g, 270, C_WHITE, 2);
    bl += micros() - s; lastFill = fill; frames++;
    vTaskDelay(1);                                   // yield: real firmware must let IDLE/other tasks run
  }
  return finish("T1 basic UI", frames, t0, 0, bl);
}

// ---------- T2: procedural gold ring (comet), computed per frame ----------
TestResult testProcedural() {
  begin("T2 procedural", "ring computed in RAM");
  displayCenterText("TAP TO START", SPR_Y + SPR_H + 20, C_WHITE, 2);
  uint32_t t0 = millis(), frames = 0; uint64_t bl = 0, calc = 0;
  while (millis() - t0 < TEST_MS) {
    uint32_t s = micros();
    uint8_t phase = (uint8_t)(frames * 6);
    int pulse = 4 + (int)(3 * sinf(frames * 0.15f));
    int rIn = 58 - pulse, rOut = 66 + pulse;
    for (int i = 0; i < SPR_W * SPR_H; i++) {
      uint8_t r = radTab[i];
      if (r < rIn || r > rOut) { sprBuf[i] = C_BLACK; continue; }
      uint8_t d = (uint8_t)(angTab[i] - phase);                 // 0 at the comet head
      sprBuf[i] = goldPal[255 - d];
    }
    uint32_t m = micros(); calc += m - s;
    gfx()->draw16bitRGBBitmap(SPR_X, SPR_Y, sprBuf, SPR_W, SPR_H);
    bl += micros() - m; frames++;
    vTaskDelay(1);
  }
  Serial.printf("[T2] calc %.2f ms per frame\n", frames ? calc / 1000.0f / frames : 0);
  return finish("T2 procedural", frames, t0, 0, bl);
}

// ---------- T3: sprite frames streamed from SD ----------
TestResult testSdSprite() {
  if (!sdMounted() || sdSpriteCount() == 0) return skipped("T3 SD sprite", "no /anim/spr_*.raw on SD");
  begin("T3 SD sprite", "160x160 from SD");
  uint32_t t0 = millis(), frames = 0; uint64_t rd = 0, bl = 0; int n = sdSpriteCount();
  while (millis() - t0 < TEST_MS) {
    int32_t r = sdReadSprite(frames % n, sprBuf);
    if (r < 0) return skipped("T3 SD sprite", "read error");
    rd += r;
    uint32_t s = micros();
    gfx()->draw16bitRGBBitmap(SPR_X, SPR_Y, sprBuf, SPR_W, SPR_H);
    bl += micros() - s; frames++;
    vTaskDelay(1);
  }
  return finish("T3 SD sprite", frames, t0, rd, bl);
}

// ---------- T4: same sprite frames preloaded into PSRAM ----------
TestResult testSdSpritePsram() {
  int n = sdSpriteCount();
  if (!sdMounted() || n == 0) return skipped("T4 PSRAM sprite", "no /anim/spr_*.raw on SD");
  size_t fb = SPR_W * SPR_H;
  if (!sprCache) sprCache = (uint16_t *)heap_caps_malloc(fb * 2 * n, MALLOC_CAP_SPIRAM);
  if (!sprCache) return skipped("T4 PSRAM sprite", "PSRAM alloc failed");
  begin("T4 PSRAM sprite", "preloaded frames");
  uint32_t l0 = millis();
  for (int i = 0; i < n; i++) sdReadSprite(i, sprCache + fb * i);
  Serial.printf("[T4] preload %d frames: %lu ms\n", n, (unsigned long)(millis() - l0));
  uint32_t t0 = millis(), frames = 0; uint64_t bl = 0;
  while (millis() - t0 < TEST_MS) {
    uint32_t s = micros();
    gfx()->draw16bitRGBBitmap(SPR_X, SPR_Y, sprCache + fb * (frames % n), SPR_W, SPR_H);
    bl += micros() - s; frames++;
    vTaskDelay(1);
  }
  return finish("T4 PSRAM sprite", frames, t0, 0, bl);
}

// ---------- T5: full-screen frames streamed from SD ----------
TestResult testSdFull() {
  if (!sdMounted() || sdFullCount() == 0) return skipped("T5 SD full", "no /anim/full_*.raw on SD");
  begin("T5 SD full", "full screen from SD");
  uint32_t t0 = millis(), frames = 0; uint64_t rd = 0, bl = 0; int n = sdFullCount();
  while (millis() - t0 < TEST_MS) {
    int32_t r = sdReadFull(frames % n, fullBuf);
    if (r < 0) return skipped("T5 SD full", "read error");
    rd += r;
    uint32_t s = micros();
    gfx()->draw16bitRGBBitmap(0, 0, fullBuf, SCR_W, SCR_H);
    bl += micros() - s; frames++;
    vTaskDelay(1);
  }
  return finish("T5 SD full", frames, t0, rd, bl);
}
