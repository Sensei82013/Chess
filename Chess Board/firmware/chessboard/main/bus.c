#include "bus.h"
#include <string.h>
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_log.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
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
#define X_GPIOA    0x12     /* the pins as they really are */
#define X_GPIOB    0x13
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

/* ---------------------------------------------------------- wiring checks
 * For a board with no meter at hand (console: diag). */

/* Pulls a chip-select pin low, lets go, and times how long it takes to read high
 * again. On the tile each select has a 100k pull-up (R13 on RD_CS, R14 on EXP_CS)
 * behind two 33R resistors, so a connected line is back up in tens of
 * microseconds; a pin whose solder joint is open has nothing pulling it and stays
 * low (-1 = still low after 5 ms). The ESP32's own pulls are off meanwhile. */
static int rise_time_us(int pin)
{
    gpio_reset_pin(pin);
    gpio_set_pull_mode(pin, GPIO_FLOATING);
    gpio_set_level(pin, 0);
    gpio_set_direction(pin, GPIO_MODE_OUTPUT);
    esp_rom_delay_us(200);
    int64_t t0 = esp_timer_get_time();
    gpio_set_direction(pin, GPIO_MODE_INPUT);
    int us = -1;
    while (esp_timer_get_time() - t0 < 5000)
        if (gpio_get_level(pin)) { us = (int)(esp_timer_get_time() - t0); break; }
    gpio_set_level(pin, 1);
    gpio_set_direction(pin, GPIO_MODE_OUTPUT);
    return us;
}

static uint8_t reader_read_with(spi_device_handle_t d, uint8_t reg)
{
    uint8_t tx[2] = {(uint8_t)(0x80 | reg), 0}, rx[2] = {0, 0};
    spi_transaction_t t = {.length = 16, .tx_buffer = tx, .rx_buffer = rx};
    spi_device_polling_transmit(d, &t);
    return rx[1];
}

void bus_diag(int tile, int code)
{
    bus_deselect();
    /* 1. the two chip selects, the reader's against the expander's */
    spi_bus_remove_device(dev_exp);
    spi_bus_remove_device(dev_rd);
    int rd = rise_time_us(PIN_RD_CS), ex = rise_time_us(PIN_EXP_CS);
    int rd_pd = -2;
    {   /* and with the ESP32's own pulls: an open pin follows them, a connected one
         * is held by R13 (100k up) against the ~45k pull-down */
        gpio_reset_pin(PIN_RD_CS);
        gpio_set_direction(PIN_RD_CS, GPIO_MODE_INPUT);
        gpio_set_pull_mode(PIN_RD_CS, GPIO_PULLUP_ONLY);
        esp_rom_delay_us(500);
        int up = gpio_get_level(PIN_RD_CS);
        gpio_set_pull_mode(PIN_RD_CS, GPIO_PULLDOWN_ONLY);
        esp_rom_delay_us(500);
        rd_pd = gpio_get_level(PIN_RD_CS) | (up << 1);
        gpio_set_pull_mode(PIN_RD_CS, GPIO_FLOATING);
        gpio_set_level(PIN_RD_CS, 1);
        gpio_set_direction(PIN_RD_CS, GPIO_MODE_OUTPUT);
    }
    gpio_set_level(PIN_EXP_CS, 1);
    dev_exp = add_device(EXPANDER_SPI_HZ, 0, PIN_EXP_CS);
    dev_rd = add_device(READER_SPI_HZ, 1, PIN_RD_CS);
    printf("1. chip selects: let go after being held low, back high after\n");
    if (ex >= 0) printf("   EXP_CS (IO10, works): %d us\n", ex);
    else printf("   EXP_CS (IO10, works): still low after 5 ms\n");
    if (rd >= 0) printf("   RD_CS  (IO9):         %d us\n", rd);
    else printf("   RD_CS  (IO9):         still low after 5 ms\n");
    printf("   RD_CS with the ESP32's pull-up: %s, with its pull-down: %s\n",
           (rd_pd & 2) ? "high" : "low", (rd_pd & 1) ? "high" : "low");
    if (rd < 0 && ex >= 0)
        printf("   -> IO9 has nothing on it: check the ESP32 module's IO9 joint (pin 17) and R33\n");

    /* 2. what the expander's pins really do, for every decoder code */
    if (!(present & (1 << tile))) { printf("2. tile %d not present\n", tile); return; }
    int a = TILE_MAP[tile].exp_addr, bad = 0;
    printf("2. expander %d pins (wanted -> read): ", a);
    for (int c = 0; c < 16; c++) {
        bus_select(tile, c);
        uint8_t ga = exp_read(a, X_GPIOA), gb = exp_read(a, X_GPIOB);
        if ((ga & 0x1F) != c || (gb & 0x03)) { printf("%s%02X->%02X/%02X", bad ? ", " : "", c, ga & 0x1F, gb & 0x03); bad++; }
    }
    printf("%s\n", bad ? "" : "all 16 codes as wanted, reset low, LED gate off");

    /* 3. one reader, its identity register, in every SPI mode, fast and slow,
     * before and after a reset pulse */
    printf("3. reader (code %d) IC identity (0x3F), mode 0..3:\n", code);
    static const int hz[2] = {1000000, 100000};
    for (int pass = 0; pass < 2; pass++) {
        if (pass) bus_reset_readers(tile);
        for (int s = 0; s < 2; s++) {
            printf("   %s, %3d kHz:", pass ? "after reset" : "as is      ", hz[s] / 1000);
            for (int m = 0; m < 4; m++) {
                spi_device_handle_t d = add_device(hz[s], m, PIN_RD_CS);
                bus_select(tile, code);
                printf("  %02X", reader_read_with(d, 0x3F));
                bus_deselect();
                spi_bus_remove_device(d);
            }
            printf("\n");
        }
    }
    /* 4. does anything drive MISO while the reader is selected? */
    gpio_set_pull_mode(PIN_MISO, GPIO_PULLUP_ONLY);
    bus_select(tile, code);
    uint8_t up = reader_read_with(dev_rd, 0x3F);
    bus_deselect();
    gpio_set_pull_mode(PIN_MISO, GPIO_PULLDOWN_ONLY);
    printf("4. same read with MISO pulled up instead of down: %02X (FF = nothing answers, 00 = something holds it low)\n", up);
    printf("   (a working ST25R100 answers 0x3F with its IC type in bits 7..3)\n");
}

uint32_t bus_error_count(void)
{
    return errors;
}
