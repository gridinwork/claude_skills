#include "lcd_dma.h"
#include "config.h"
#include "driver/spi_master.h"
#include "driver/gpio.h"

static spi_device_handle_t dev = nullptr;
static const int SLOTS = 2;                 // strips in flight
static spi_transaction_t tr[SLOTS][6];
static int head = 0, inFlight = 0;          // ring of strip slots

static void IRAM_ATTR preCb(spi_transaction_t *t) {
  gpio_set_level((gpio_num_t)PIN_LCD_DC, (int)(intptr_t)t->user);   // 0 = command, 1 = data
}

bool lcdDmaInit(uint32_t hz, size_t maxStripBytes) {
  spi_bus_config_t bc = {};
  bc.mosi_io_num = PIN_LCD_MOSI;
  bc.miso_io_num = -1;
  bc.sclk_io_num = PIN_LCD_SCK;
  bc.quadwp_io_num = -1;
  bc.quadhd_io_num = -1;
  bc.max_transfer_sz = (int)maxStripBytes + 16;
  if (spi_bus_initialize(SPI3_HOST, &bc, SPI_DMA_CH_AUTO) != ESP_OK) return false;
  spi_device_interface_config_t dc = {};
  dc.clock_speed_hz = (int)hz;
  dc.mode = 0;
  dc.spics_io_num = PIN_LCD_CS;
  dc.queue_size = SLOTS * 6;
  dc.pre_cb = preCb;
  gpio_set_direction((gpio_num_t)PIN_LCD_DC, GPIO_MODE_OUTPUT);
  return spi_bus_add_device(SPI3_HOST, &dc, &dev) == ESP_OK;
}

static void waitOldest() {
  spi_transaction_t *r;
  for (int k = 0; k < 6; k++) spi_device_get_trans_result(dev, &r, portMAX_DELAY);
  inFlight--;
}

void lcdDmaQueue(int x, int y, int w, int h, const uint8_t *buf, size_t bytes) {
  if (inFlight == SLOTS) waitOldest();      // slot reuse: the oldest strip must be finished
  spi_transaction_t *t = tr[head];
  head = (head + 1) % SLOTS;
  memset(t, 0, sizeof(spi_transaction_t) * 6);
  // CASET, PASET, RAMWR + data (same sequence as the ESP-IDF spi_lcd example; ILI9341/ST7789/ST7796/ILI9488)
  t[0].length = 8;  t[0].flags = SPI_TRANS_USE_TXDATA; t[0].tx_data[0] = 0x2A; t[0].user = (void *)0;
  t[1].length = 32; t[1].flags = SPI_TRANS_USE_TXDATA; t[1].user = (void *)1;
  t[1].tx_data[0] = x >> 8; t[1].tx_data[1] = x & 0xFF; t[1].tx_data[2] = (x + w - 1) >> 8; t[1].tx_data[3] = (x + w - 1) & 0xFF;
  t[2].length = 8;  t[2].flags = SPI_TRANS_USE_TXDATA; t[2].tx_data[0] = 0x2B; t[2].user = (void *)0;
  t[3].length = 32; t[3].flags = SPI_TRANS_USE_TXDATA; t[3].user = (void *)1;
  t[3].tx_data[0] = y >> 8; t[3].tx_data[1] = y & 0xFF; t[3].tx_data[2] = (y + h - 1) >> 8; t[3].tx_data[3] = (y + h - 1) & 0xFF;
  t[4].length = 8;  t[4].flags = SPI_TRANS_USE_TXDATA; t[4].tx_data[0] = 0x2C; t[4].user = (void *)0;
  t[5].length = bytes * 8; t[5].tx_buffer = buf; t[5].user = (void *)1;
  for (int k = 0; k < 6; k++) spi_device_queue_trans(dev, &t[k], portMAX_DELAY);
  inFlight++;
}

void lcdDmaWaitAll() {
  while (inFlight > 0) waitOldest();
}
