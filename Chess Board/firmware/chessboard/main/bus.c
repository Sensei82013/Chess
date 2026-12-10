#include "bus.h"
#include <string.h>
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "ledfx.h"
#include "pins.h"

static const char *TAG = "bus";

/* MCP23S17 registers (IOCON.BANK = 0) */
#define X_IODIRA   0x00
#define X_IODIRB   0x01
#define X_DEFVALA  0x06     /* unused by us: a scratch register for presence checks */
#define X_IOCON    0x0A
#define X_OLATA    0x14
#define X_OLATB    0x15
#define IOCON_HAEN 0x08

#define A_TILE_EN_N 0x10    /* GPA4; GPA0..3 = decoder code */
#define B_RD_RESET  0x01    /* GPB0, active high */
#define B_LED_EN    0x02    /* GPB1 */

static spi_device_handle_t dev_exp, dev_rd, dev_led;
static uint8_t present;
static int enabled = -1;           /* tile with TILE_EN_N low */
static uint8_t enabled_code;
static uint32_t errors;

static void exp_write(int addr, uint8_t reg, uint8_t value)
{
    spi_transaction_t t = {.flags = SPI_TRANS_USE_TXDATA, .length = 24,
                           .tx_data = {(uint8_t)(0x40 | (addr << 1)), reg, value}};
    ESP_ERROR_CHECK(spi_device_polling_transmit(dev_exp, &t));
}

/* Only meaningful while that tile is enabled: otherwise nothing drives MISO. */
static uint8_t exp_read(int addr, uint8_t reg)
{
    spi_transaction_t t = {.flags = SPI_TRANS_USE_TXDATA | SPI_TRANS_USE_RXDATA, .length = 24,
                           .tx_data = {(uint8_t)(0x41 | (addr << 1)), reg, 0}};
    ESP_ERROR_CHECK(spi_device_polling_transmit(dev_exp, &t));
    return t.rx_data[2];
}

static void disable_tile(int tile)
{
    /* Sent twice: a corrupted "disable" would put two tiles on MISO and cannot
     * be read back. */
    for (int i = 0; i < 2; i++) exp_write(TILE_MAP[tile].exp_addr, X_OLATA, A_TILE_EN_N);
}

static spi_device_handle_t add_device(int hz, int mode, int cs)
{
    spi_device_interface_config_t cfg = {
        .clock_speed_hz = hz, .mode = mode, .spics_io_num = cs, .queue_size = 1,
        .cs_ena_posttrans = cs >= 0 ? 1 : 0,
    };
    spi_device_handle_t h;
    ESP_ERROR_CHECK(spi_bus_add_device(SPI2_HOST, &cfg, &h));
    return h;
}

esp_err_t bus_init(void)
{
    const gpio_num_t cs[2] = {PIN_EXP_CS, PIN_RD_CS};
    for (int i = 0; i < 2; i++) {
        gpio_set_level(cs[i], 1);
        gpio_set_direction(cs[i], GPIO_MODE_OUTPUT);
    }
    spi_bus_config_t bus = {
        .mosi_io_num = PIN_MOSI, .miso_io_num = PIN_MISO, .sclk_io_num = PIN_SCLK,
        .quadwp_io_num = -1, .quadhd_io_num = -1, .max_transfer_sz = SK6812_BUF_BYTES,
    };
    esp_err_t err = spi_bus_initialize(SPI2_HOST, &bus, SPI_DMA_CH_AUTO);
    if (err != ESP_OK) return err;
    gpio_set_pull_mode(PIN_MISO, GPIO_PULLDOWN_ONLY);       /* nobody there reads 0x00 */
    dev_exp = add_device(EXPANDER_SPI_HZ, 0, PIN_EXP_CS);
    dev_rd = add_device(READER_SPI_HZ, 1, PIN_RD_CS);
    dev_led = add_device(SK6812_SPI_HZ, 0, -1);
    /* gentle edges on the long bus */
    gpio_set_drive_capability(PIN_SCLK, GPIO_DRIVE_CAP_1);
    gpio_set_drive_capability(PIN_MOSI, GPIO_DRIVE_CAP_1);
    return ESP_OK;
}

static void configure(int tile)
{
    int a = TILE_MAP[tile].exp_addr;
    exp_write(a, X_OLATA, A_TILE_EN_N);       /* output levels first, then directions */
    exp_write(a, X_OLATB, 0);
    exp_write(a, X_IODIRA, 0x00);
    exp_write(a, X_IODIRB, 0x00);
}

uint8_t bus_probe_tiles(void)
{
    /* After power-up HAEN is off and every expander ignores its address, except
     * that one with A2 high must still be addressed with A2 = 1 (Microchip
     * errata DS80311A). So write IOCON.HAEN to addresses 0 and 4. If HAEN is
     * already on (ESP32 restarted on its own) these writes are harmless. */
    exp_write(0, X_IOCON, IOCON_HAEN);
    exp_write(4, X_IOCON, IOCON_HAEN);
    for (int t = 0; t < TILE_COUNT; t++) configure(t);      /* all disabled first */
    enabled = -1;

    present = 0;
    for (int t = 0; t < TILE_COUNT; t++) {
        int a = TILE_MAP[t].exp_addr;
        uint8_t mark = (uint8_t)(0xA5 ^ a);
        exp_write(a, X_OLATA, 0);                           /* enable: MISO driven */
        exp_write(a, X_DEFVALA, mark);
        if (exp_read(a, X_DEFVALA) == mark && exp_read(a, X_IOCON) == IOCON_HAEN)
            present |= 1 << t;
        disable_tile(t);
    }
    return present;
}

uint8_t bus_present(void)
{
    return present;
}

bool bus_select(int tile, int code)
{
    if (!(present & (1 << tile))) return false;
    if (enabled == tile && enabled_code == code) return true;
    if (enabled >= 0 && enabled != tile) bus_deselect();
    for (int attempt = 0; attempt < 3; attempt++) {
        exp_write(TILE_MAP[tile].exp_addr, X_OLATA, (uint8_t)code);
        enabled = tile;
        enabled_code = (uint8_t)code;
        if (exp_read(TILE_MAP[tile].exp_addr, X_OLATA) == code) return true;
        errors++;
    }
    bus_deselect();
    return false;
}

void bus_deselect(void)
{
    if (enabled < 0) return;
    disable_tile(enabled);
    enabled = -1;
}

bool bus_check_tile(int tile)
{
    if (!(present & (1 << tile))) return false;
    int a = TILE_MAP[tile].exp_addr;
    bool ok = bus_select(tile, 0) && exp_read(a, X_IOCON) == IOCON_HAEN &&
              exp_read(a, X_IODIRA) == 0x00 && exp_read(a, X_DEFVALA) == (uint8_t)(0xA5 ^ a);
    bus_deselect();
    if (!ok) {
        present &= (uint8_t)~(1 << tile);
        ESP_LOGW(TAG, "tile %s stopped answering", TILE_MAP[tile].name);
    }
    return ok;
}

void bus_reset_readers(int tile)
{
    int a = TILE_MAP[tile].exp_addr;
    bus_deselect();
    exp_write(a, X_OLATB, B_RD_RESET);
    vTaskDelay(pdMS_TO_TICKS(3));
    exp_write(a, X_OLATB, 0);
    vTaskDelay(pdMS_TO_TICKS(11));
}

bool bus_reader_xfer(const uint8_t *tx, uint8_t *rx, size_t len)
{
    if (enabled < 0 || len > 32) return false;
    uint8_t in[32];
    spi_transaction_t t = {.length = 8 * len, .tx_buffer = tx, .rx_buffer = in};
    if (spi_device_polling_transmit(dev_rd, &t) != ESP_OK) return false;
    if (rx) memcpy(rx, in, len);
    return true;
}

bool bus_send_leds(int tile, const uint8_t *buf, size_t len)
{
    if (!(present & (1 << tile)) || !len) return false;
    int a = TILE_MAP[tile].exp_addr;
    bus_deselect();
    /* LED_DIN = MOSI AND LED_EN AND EXP_CS: the chain only hears bytes sent
     * while this bit is set and no expander is selected. */
    exp_write(a, X_OLATB, B_LED_EN);
    spi_transaction_t t = {.length = 8 * len, .tx_buffer = buf};
    esp_err_t err = spi_device_transmit(dev_led, &t);
    exp_write(a, X_OLATB, 0);
    exp_write(a, X_OLATB, 0);
    return err == ESP_OK;
}

uint32_t bus_error_count(void)
{
    return errors;
}
