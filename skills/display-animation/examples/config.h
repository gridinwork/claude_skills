// FUEL WALL display animation test — pins and constants.
// Board: PRJ PCB1 Rev B (ESP32-S3-WROOM-1-N16R8). Pins from the live netlist
// (copy: Claude/PCB/Основа_ORA_PCB1_RevB/Docs/02_Firmware_Pinout_Map.md).
#pragma once
#include <Arduino.h>

// ---------- Which panel is plugged into H9 ----------
// PANEL_ILI9341 = Oleg's red modules "2.8\" TFT 240xRGBx320 V1.1" / "3.2 TFT SPI 240X320 V1.0"
//                 (ILI9341 expected — ПРОВЕРИТЬ: if the image is grey/garbled, try PANEL_ST7789),
//                 resistive touch XPT2046 on T_* pins.
// PANEL_ILI9488 = the 3.5" 320x480 already on PRJ (18-bit SPI, no touch).
#define PANEL_ILI9341 1
#define PANEL_ST7789  2
#define PANEL_ILI9488 3
#ifndef PANEL
#define PANEL PANEL_ILI9341
#endif

#if PANEL == PANEL_ILI9488
static const int SCR_W = 320, SCR_H = 480;
#else
static const int SCR_W = 240, SCR_H = 320;
#endif

// ---------- Display on PRJ header H9 (8 pins: GND, +5V, MOSI, SCK, CS, DC, RST, LED) ----------
// Module pin -> PRJ: VCC->+5V, GND->GND, CS->IO1, RESET->IO47, DC->IO42, SDI(MOSI)->IO15, SCK->IO2, LED->IO48.
// SDO(MISO) of the module is NOT used (H9 has no MISO).
#define PIN_LCD_CS   1
#define PIN_LCD_DC   42
#define PIN_LCD_RST  47
#define PIN_LCD_BL   48
#define PIN_LCD_SCK  2
#define PIN_LCD_MOSI 15
// 20 MHz was the safe value on hand-wired jumpers (PRJ, 2026-11-17). The test also runs at FAST_HZ.
static const uint32_t LCD_SPI_HZ      = 20000000;
static const uint32_t LCD_SPI_FAST_HZ = 40000000;

// ---------- Resistive touch XPT2046 (module pins T_CLK, T_CS, T_DIN, T_DO, T_IRQ) ----------
// PRJ has no free GPIO, so we borrow the encoder header H8 and button header H11 (encoder/buttons unplugged):
//   T_CLK->IO10 (H8.1), T_DIN->IO11 (H8.2), T_DO->IO12 (H8.4), T_CS->IO13 (H11.1), T_IRQ->IO14 (H11.2).
// Bit-banged SPI (XPT2046 is happy at <=2 MHz), so it needs no SPI host.
// ПРОВЕРИТЬ: pull-ups / RC filters on these PRJ inputs must not fight the XPT2046 outputs.
// Never enable while the PRJ encoder/buttons are still plugged into H8/H11: driven outputs would short through their contacts.
#ifndef TOUCH_ENABLED
#define TOUCH_ENABLED 1
#endif
#define PIN_T_CLK  10
#define PIN_T_DIN  11
#define PIN_T_DO   12
#define PIN_T_CS   13
#define PIN_T_IRQ  14
// Raw ADC window of the panel (typical XPT2046 values; refine with the calibration printout)
static const int TOUCH_X_MIN = 300, TOUCH_X_MAX = 3800;
static const int TOUCH_Y_MIN = 300, TOUCH_Y_MAX = 3800;
static const int TOUCH_Z_MIN = 300;      // pressure threshold for a finger press

// ---------- microSD: PRJ's own slot (separate SPI bus) ----------
// (The display module also has an SD slot on pads SD_CS/SD_MOSI/SD_MISO/SD_SCK — not used here.)
#define PIN_SD_CS   4
#define PIN_SD_MOSI 5
#define PIN_SD_CLK  6
#define PIN_SD_MISO 7
static const uint32_t SD_SPI_HZ = 20000000;

// ---------- PRJ parts kept OFF during the test ----------
#define PIN_LED_WARM   16
#define PIN_LED_COOL   17
#define PIN_AMP_CTRL   41   // HT6872 CTRL: LOW = shutdown
#define PIN_CODEC_XSMT 46   // PCM5102A: LOW = mute

// ---------- Sprite area for SD / procedural animation ----------
static const int SPR_W = 160;
static const int SPR_H = 160;

// ---------- Animation files on SD (made by tools/make_frames.py for this SCR_W x SCR_H) ----------
// /anim/spr_000.raw …  — SPR_W x SPR_H RGB565 little-endian
// /anim/full_000.raw … — SCR_W x SCR_H RGB565 little-endian
static const int MAX_FRAMES = 60;

// ---------- Test timing ----------
static const uint32_t TEST_MS = 12000;   // each test runs this long

// ---------- "Dosing" load emulation on core 1 ----------
static const uint32_t DOSE_PERIOD_US = 1000;   // 1 kHz control loop (motor / HX711 polling stand-in)

// ---------- Colours (RGB565) ----------
constexpr uint16_t rgb565(uint8_t r, uint8_t g, uint8_t b) {
  return (uint16_t)(((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3));
}
static const uint16_t C_BLACK = 0x0000;
static const uint16_t C_WHITE = 0xFFFF;
static const uint16_t C_GOLD  = rgb565(212, 175, 55);   // warm gold (idle ring)
static const uint16_t C_GREEN = rgb565(46, 204, 113);   // ready / dispensing
static const uint16_t C_GREY  = rgb565(60, 60, 64);
static const uint16_t C_DARK  = rgb565(24, 24, 28);
static const uint16_t C_AMBER = rgb565(255, 176, 0);
static const uint16_t C_RED   = rgb565(230, 40, 40);
