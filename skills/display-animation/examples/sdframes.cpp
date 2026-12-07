#include "sdframes.h"
#include "config.h"
#include <SPI.h>
#include <SD.h>

static SPIClass sdSPI(HSPI);   // display (Arduino_GFX) owns FSPI — SD must be on the other host (bug found 03.12)
static bool mounted = false;
static int nSpr = 0, nFull = 0;

static int countFrames(const char *prefix) {
  char p[40];
  int n = 0;
  while (n < MAX_FRAMES) {
    snprintf(p, sizeof(p), "/anim/%s_%03d.raw", prefix, n);
    if (!SD.exists(p)) break;
    n++;
  }
  return n;
}

bool sdSetup() {
  sdSPI.begin(PIN_SD_CLK, PIN_SD_MISO, PIN_SD_MOSI, PIN_SD_CS);
  mounted = SD.begin(PIN_SD_CS, sdSPI, SD_SPI_HZ);
  if (mounted) {
    nSpr = countFrames("spr");
    nFull = countFrames("full");
  }
  Serial.printf("[sd] mounted=%d sprites=%d full=%d\n", mounted, nSpr, nFull);
  return mounted;
}

bool sdMounted() { return mounted; }
int sdSpriteCount() { return nSpr; }
int sdFullCount() { return nFull; }

static int32_t readRaw(const char *prefix, int idx, uint16_t *buf, size_t bytes) {
  char p[40];
  snprintf(p, sizeof(p), "/anim/%s_%03d.raw", prefix, idx);
  uint32_t t0 = micros();
  File f = SD.open(p, FILE_READ);
  if (!f) return -1;
  size_t got = f.read((uint8_t *)buf, bytes);
  f.close();
  if (got != bytes) return -1;
  return (int32_t)(micros() - t0);
}

int32_t sdReadSprite(int idx, uint16_t *buf) { return readRaw("spr", idx, buf, SPR_W * SPR_H * 2); }
int32_t sdReadFull(int idx, uint16_t *buf) { return readRaw("full", idx, buf, SCR_W * SCR_H * 2); }
