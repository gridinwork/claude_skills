#include "can_demo.h"
#include "config.h"
#include "display.h"
#include "dose_sim.h"
#include "can_texture.h"
#include <esp_heap_caps.h>
#include "lcd_dma.h"

// ---------- geometry (~60 % of the screen) ----------
#if PANEL == PANEL_ILI9488
static const int R = 95, H = 280, TOP = 92;      // 320x480: can 190 x 280 px body
#else
static const int R = 64, H = 170, TOP = 50;      // 240x320: can 128 x 170 px body
#endif
static const int W = 2 * R;
static const int CX = SCR_W / 2;
static const int X0 = CX - R;
static const float LID_RY = R / 6.0f;            // lid / bottom ellipse half-height (perspective)
static const int Y0 = TOP - (int)LID_RY - 2;     // frame region: whole can incl. lid and bottom arcs
static const int FH = H + 2 * (int)LID_RY + 5;
static const uint32_t TURN_MS = 6000;            // one full turn, continuous (time based)
static const int GLOW_CY = TOP + H / 2;
static const int STRIP = 40;                     // rows per DMA strip (190 x 40 x 3 = 22.8 KB)
static const uint32_t FRAME_MS = 40;             // fixed pace: 25 frames/s
static bool dmaOn = false;

struct RGB { uint8_t r, g, b; };

static uint16_t *texT = nullptr;   // label texture, column-major (CAN_TEX_W x CAN_TEX_H), PSRAM
static uint8_t *frame8 = nullptr;  // FH x W x 3 bytes, internal RAM
static int16_t colOff[2 * 120];    // texture column offset for each screen column
static uint8_t colShade[2 * 120];
static float colTop[2 * 120], colLidLow[2 * 120], colBot[2 * 120];   // arcs (absolute screen y)
static uint16_t rowMap[400];
// per column: rows [rowS..rowE] change every frame (label); everything else in the frame is static
static int16_t rowS[2 * 120], rowE[2 * 120];
static float tS[2 * 120], tE[2 * 120];           // AA share of the label in the first / last changing row (1 = full)
static RGB lidCol[2 * 120], bgEnd[2 * 120];
static void prepareColumns();

// Smooth analytic background (dark warm gradient + soft orange glow): same function for the full
// screen and for anti-aliased edges inside the frame, so edges blend without steps.
static inline RGB bg(int x, int y) {
  float k = 12.0f + 26.0f * y / SCR_H;
  float dx = x - CX, dy = (y - GLOW_CY) * 0.8f;
  float d = sqrtf(dx * dx + dy * dy) / (R + 150.0f);
  float gl = d < 1 ? (1 - d) * (1 - d) : 0;
  float r = k + 150 * gl, g = k * 0.5f + 55 * gl, b = k * 0.3f;
  return RGB{(uint8_t)min(255.0f, r), (uint8_t)min(255.0f, g), (uint8_t)min(255.0f, b)};
}

static inline RGB mix(RGB a, RGB b, float t) {   // t = share of b
  return RGB{(uint8_t)(a.r + (b.r - a.r) * t), (uint8_t)(a.g + (b.g - a.g) * t), (uint8_t)(a.b + (b.b - a.b) * t)};
}

static inline RGB tex(uint16_t p, uint8_t sh) {
  uint32_t r = (((p >> 11) & 31) << 3) * sh >> 8, g = (((p >> 5) & 63) << 2) * sh >> 8, b = ((p & 31) << 3) * sh >> 8;
  return RGB{(uint8_t)(r > 255 ? 255 : r), (uint8_t)(g > 255 ? 255 : g), (uint8_t)(b > 255 ? 255 : b)};
}

static inline void put(uint8_t *o, RGB c) { o[0] = c.r; o[1] = c.g; o[2] = c.b; }

static void blitFrame(int x, int y, int w, int h) {
#if PANEL == PANEL_ILI9488
  displayBlitRaw(x, y, w, h, frame8, w * h * 3);
#else
  // 16-bit panels: pack RGB888 -> RGB565 in place, then send
  uint16_t *o = (uint16_t *)frame8;
  for (int i = 0; i < w * h; i++) {
    uint8_t *p = frame8 + i * 3;
    o[i] = (uint16_t)(((p[0] & 0xF8) << 8) | ((p[1] & 0xFC) << 3) | (p[2] >> 3));
  }
  gfx()->draw16bitRGBBitmap(x, y, o, w, h);
#endif
}

// transparent text (no black box over the gradient)
static void caption(const char *s, int y, uint16_t color, uint8_t size) {
  gfx()->setTextSize(size);
  gfx()->setTextColor(color);
  gfx()->setCursor((SCR_W - (int)strlen(s) * 6 * size) / 2, y);
  gfx()->print(s);
}

static void drawBackground() {
  const int strip = 16;                               // full screen in strips through the frame buffer
  for (int y0 = 0; y0 < SCR_H; y0 += strip) {
    int h = min(strip, SCR_H - y0);
    for (int y = 0; y < h; y++)
      for (int x = 0; x < SCR_W; x++) put(frame8 + (y * SCR_W + x) * 3, bg(x, y0 + y));
    blitFrame(0, y0, SCR_W, h);
  }
  int yb = TOP + H + (int)LID_RY;
  caption("FUEL WALL", SCR_H > 400 ? 18 : 8, C_GOLD, SCR_H > 400 ? 3 : 2);
  caption("FUEL ORANGE FIZZ", yb + 22, C_WHITE, 2);
  caption("330 ml  ZERO SUGAR", yb + 44, C_GOLD, 1);
  caption("TAP TO START", yb + 62, C_GREEN, 2);
}

bool canDemoSetup() {
  texT = (uint16_t *)heap_caps_malloc(CAN_TEX_W * CAN_TEX_H * 2, MALLOC_CAP_SPIRAM);
  size_t fb = max(W * FH * 3, SCR_W * 16 * 3);
  frame8 = (uint8_t *)heap_caps_malloc(fb, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);   // DMA reads strips straight from here
  if (!frame8) frame8 = (uint8_t *)heap_caps_malloc(fb, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
  if (!frame8) frame8 = (uint8_t *)heap_caps_malloc(fb, MALLOC_CAP_SPIRAM);
  if (!texT || !frame8) return false;
  for (int y = 0; y < CAN_TEX_H; y++)                 // transpose: column reads become sequential
    for (int x = 0; x < CAN_TEX_W; x++) texT[x * CAN_TEX_H + y] = CAN_TEX[y * CAN_TEX_W + x];
  for (int x = 0; x < W; x++) {
    float nx = (x - R + 0.5f) / R;                    // -1 .. 1 across the can
    float th = asinf(constrain(nx, -0.999f, 0.999f)); // angle on the cylinder
    colOff[x] = (int16_t)lroundf(th / (2 * PI) * CAN_TEX_W);
    float c = cosf(th + 0.35f);                       // soft light from the front-left, no highlight stripe
    float sh = 0.62f + 0.48f * (c > 0 ? c : 0);       // bright, contrasty; only gentle darkening at the edges
    colShade[x] = (uint8_t)constrain(sh * 235, 0, 255);
    float e = LID_RY * sqrtf(max(0.0f, 1 - nx * nx));
    colTop[x] = TOP - e; colLidLow[x] = TOP + e; colBot[x] = TOP + H + e * 0.9f;
  }
  for (int y = 0; y < H; y++) rowMap[y] = (uint16_t)(y * CAN_TEX_H / H);
  drawBackground();
  prepareColumns();
#if PANEL == PANEL_ILI9488
  dmaOn = lcdDmaInit(LCD_SPI_FAST_HZ, STRIP * W * 3);   // from here on the panel is fed by DMA (SPI3)
  if (dmaOn) {
    for (int i0 = 0; i0 < FH; i0 += STRIP) {
      int rows = min(STRIP, FH - i0);
      lcdDmaQueue(X0, Y0 + i0, W, rows, frame8 + i0 * W * 3, rows * W * 3);
    }
    lcdDmaWaitAll();
  }
  Serial.printf("[can] DMA output: %s\n", dmaOn ? "ON (SPI3, strips of 40 rows)" : "OFF");
#endif
  return true;
}

// Slow, exact pixel (used once to build the static parts of the frame)
static RGB pixelAt(int x, int i, int base) {
  const uint16_t *col = texT + ((base + colOff[x]) & (CAN_TEX_W - 1)) * CAN_TEX_H;
  float yT = colTop[x], yL = colLidLow[x], yB = colBot[x];
  RGB lidC = lidCol[x], rimC{235, 235, 240};
  int y = Y0 + i;
  float yc = y + 0.5f;
  if (yc < yT - 0.5f) return bg(X0 + x, y);
  if (yc < yT + 0.5f) return mix(bg(X0 + x, y), rimC, yc - (yT - 0.5f));    // AA upper lid arc
  if (yc < yT + 2.5f) return rimC;
  if (yc < yL - 0.5f) return lidC;
  int ty = y - TOP; ty = ty < 0 ? 0 : (ty >= H ? H - 1 : ty);
  RGB body = tex(col[rowMap[ty]], colShade[x]);
  if (yc < yL + 0.5f) return mix(lidC, body, yc - (yL - 0.5f));           // AA lid / label seam
  if (yc < yB - 0.5f) return body;
  if (yc < yB + 0.5f) return mix(body, bg(X0 + x, y), yc - (yB - 0.5f)); // AA bottom arc
  return bg(X0 + x, y);
}

static void prepareColumns() {
  for (int x = 0; x < W; x++) {
    float nx = (x - R + 0.5f) / R;
    uint8_t lv = (uint8_t)(165 + 45 * (1 - fabsf(nx)));     // brushed aluminium lid
    lidCol[x] = RGB{lv, lv, (uint8_t)min(255, lv + 8)};
    float yL = colLidLow[x], yB = colBot[x];
    rowS[x] = -1; rowE[x] = -1;
    for (int i = 0; i < FH; i++) {
      float yc = Y0 + i + 0.5f;
      if (rowS[x] < 0 && yc >= yL - 0.5f) { rowS[x] = i; tS[x] = yc < yL + 0.5f ? yc - (yL - 0.5f) : 1.0f; }
      if (yc < yB + 0.5f) rowE[x] = i;
    }
    float yc = Y0 + rowE[x] + 0.5f;
    tE[x] = yc >= yB - 0.5f ? 1.0f - (yc - (yB - 0.5f)) : 1.0f;
    bgEnd[x] = bg(X0 + x, Y0 + rowE[x]);
  }
  for (int x = 0; x < W; x++)                            // static parts once
    for (int i = 0; i < FH; i++) put(frame8 + (i * W + x) * 3, pixelAt(x, i, 0));
}

static inline void renderRows(int base, int r0, int r1) {     // rows r0..r1 of the frame region
  for (int x = 0; x < W; x++) {
    int i0 = max((int)rowS[x], r0), i1 = min((int)rowE[x], r1);
    if (i0 > i1) continue;
    const uint16_t *col = texT + ((base + colOff[x]) & (CAN_TEX_W - 1)) * CAN_TEX_H;
    uint8_t sh = colShade[x];
    uint8_t *dst = frame8 + (i0 * W + x) * 3;
    for (int i = i0; i <= i1; i++, dst += W * 3) {
      int ty = Y0 + i - TOP; ty = ty < 0 ? 0 : (ty >= H ? H - 1 : ty);
      RGB c = tex(col[rowMap[ty]], sh);
      if (i == rowS[x] && tS[x] < 1.0f) c = mix(lidCol[x], c, tS[x]);   // AA lid / label seam
      if (i == rowE[x] && tE[x] < 1.0f) c = mix(bgEnd[x], c, tE[x]);    // AA bottom arc
      put(dst, c);
    }
  }
}

void canDemoRun() {
  uint32_t t0 = millis(), frames = 0, drawUs = 0, calcUs = 0, lastRep = millis();
  TickType_t pace = xTaskGetTickCount();
  doseSimReset();
  for (;;) {
    int base = (int)((uint64_t)(millis() % TURN_MS) * CAN_TEX_W / TURN_MS);
    if (dmaOn) {
      // render strip k while DMA sends strip k-1 (max 2 strips in flight)
      for (int i0 = 0; i0 < FH; i0 += STRIP) {
        int rows = min(STRIP, FH - i0);
        uint32_t s = micros();
        renderRows(base, i0, i0 + rows - 1);
        calcUs += micros() - s;
        lcdDmaQueue(X0, Y0 + i0, W, rows, frame8 + i0 * W * 3, rows * W * 3);
      }
      frames++;
      vTaskDelayUntil(&pace, pdMS_TO_TICKS(FRAME_MS));   // fixed 25 fps; CPU sleeps while DMA finishes
    } else {
      uint32_t s = micros();
      renderRows(base, 0, FH - 1);
      uint32_t m = micros(); calcUs += m - s;
      blitFrame(X0, Y0, W, FH);
      drawUs += micros() - m; frames++;
      vTaskDelay(1);
    }
    if (millis() - lastRep >= 2000) {
      // only if the USB port is open: a blocked CDC write froze the animation every 2 s (03.12)
      if (Serial && Serial.availableForWrite() > 80) {
        float sec = (millis() - t0) / 1000.0f, fps = frames / sec, calc = calcUs / 1000.0f / frames;
        Serial.printf("[can] %s %.1f fps  calc %.1f ms  draw %.1f ms  core0 load ~%.0f%%  late %lu us\n",
                      dmaOn ? "DMA" : "CPU", fps, calc, drawUs / 1000.0f / frames,
                      dmaOn ? calc * fps / 10.0f : 100.0f, (unsigned long)doseSimMaxLateUs());
      }
      t0 = millis(); frames = 0; drawUs = calcUs = 0; lastRep = millis(); doseSimReset();
    }
  }
}
