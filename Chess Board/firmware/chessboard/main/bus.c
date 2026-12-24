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

/* A reader's select (BSS) is RD_CS_N passed through U5 and the decoder U4, so it
 * goes low ~50 ns after IO9 does. With no setup phase the SPI hardware clocks
 * right after its chip select falls, before BSS has, and the ST25R100 never
 * answers (Tile 1, 2026-12-23: all 16 silent; with the select 2 clocks early they
 * all answer). So every chip select leads and trails the clock by 2 clocks. */
#define CS_LEAD_CLOCKS 2

static spi_device_handle_t add_device(int hz, int mode, int cs)
{
    spi_device_interface_config_t cfg = {
        .clock_speed_hz = hz, .mode = mode, .spics_io_num = cs, .queue_size = 1,
        .cs_ena_pretrans = cs >= 0 ? CS_LEAD_CLOCKS : 0,
        .cs_ena_posttrans = cs >= 0 ? CS_LEAD_CLOCKS : 0,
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

static bool held;       /* bus_hold(): one reader's select held on for a meter */

bool bus_send_leds(int tile, const uint8_t *buf, size_t len)
{
    if (held || !(present & (1 << tile)) || !len) return false;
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
    /* 4. Does the reader drive MISO at all? The tile's MISO line has no pull
     * resistor (the ST25R100 leaves MISO floating except while it sends data), so
     * with nothing driving it the line keeps the last level put on it. The
     * expander puts a known level there (the last bit of a register read), then a
     * read with nothing selected (the control: it must give that level back) and a
     * read of the reader show whether the reader overwrote it. */
    spi_device_handle_t none = add_device(READER_SPI_HZ, 1, -1);
    printf("4. tile MISO left high or low by the expander, then read:\n");
    for (int lvl = 0; lvl < 2; lvl++) {
        uint8_t v = lvl ? 0x00 : 0xFF;
        bus_select(tile, code);
        exp_write(a, X_DEFVALA, v);
        exp_read(a, X_DEFVALA);
        uint8_t ctl = reader_read_with(none, 0x3F);
        exp_read(a, X_DEFVALA);
        uint8_t rdv = reader_read_with(dev_rd, 0x3F);
        bus_deselect();
        printf("   left %s: nothing selected %02X, reader %02X\n", lvl ? "low " : "high", ctl, rdv);
    }
    /* how fast the line falls once the expander lets go: 32 bits clocked out
     * right after it, nothing selected, at three speeds */
    {
        static const int dhz[3] = {8000000, 1000000, 100000};
        for (int s = 0; s < 3; s++) {
            spi_device_handle_t d = add_device(dhz[s], 1, -1);
            bus_select(tile, code);
            exp_write(a, X_DEFVALA, 0xFF);
            uint8_t back = exp_read(a, X_DEFVALA);
            uint8_t tx[4] = {0}, rx[4] = {0};
            spi_transaction_t tr = {.length = 32, .tx_buffer = tx, .rx_buffer = rx};
            spi_device_polling_transmit(d, &tr);
            bus_deselect();
            spi_bus_remove_device(d);
            printf("   expander read back %02X, then 32 bits at %4d kHz (%3d us): %02X %02X %02X %02X\n",
                   back, dhz[s] / 1000, 32000 / (dhz[s] / 1000), rx[0], rx[1], rx[2], rx[3]);
        }
    }
    printf("   every reader, left high:");
    for (int c = 0; c < 16; c++) {
        bus_select(tile, c);
        exp_write(a, X_DEFVALA, 0xFF);
        exp_read(a, X_DEFVALA);
        printf(" %02X", reader_read_with(dev_rd, 0x3F));
    }
    bus_deselect();
    printf("\n");
    /* 5. the same control with every reader held in reset (all their blocks off):
     * a pull-down that goes away in reset comes from a reader that is alive */
    for (int pass = 0; pass < 2; pass++) {
        bus_select(tile, code);
        exp_write(a, X_OLATB, pass == 0 ? B_RD_RESET : 0);
        esp_rom_delay_us(pass == 0 ? 200 : 2000);
        exp_write(a, X_DEFVALA, 0xFF);
        uint8_t back = exp_read(a, X_DEFVALA);
        uint8_t tx[4] = {0}, rx[4] = {0};
        spi_transaction_t tr = {.length = 32, .tx_buffer = tx, .rx_buffer = rx};
        spi_device_polling_transmit(none, &tr);
        uint8_t rdv = reader_read_with(dev_rd, 0x3F);
        bus_deselect();
        printf("5. readers %s: expander %02X, then nothing selected %02X %02X %02X %02X, reader %02X\n",
               pass == 0 ? "in reset " : "released ", back, rx[0], rx[1], rx[2], rx[3], rdv);
    }
    printf("   bus errors so far (expander read-backs that came back wrong): %lu\n", (unsigned long)errors);
    spi_bus_remove_device(none);
    printf("   control right (FF then 00) and reader FF/00 = it never drives MISO: not selected,\n"
           "   not powered or held in reset. Reader 00 both times = it is selected and sends\n"
           "   zeros, so it is alive but reads our command wrong. A working ST25R100 answers\n"
           "   0x3F with its IC type in bits 7..3.\n");
}

/* 6. The reader's chip select reaches it through U5 and U4, ~50 ns after IO9,
 * and the SPI driver starts clocking right after IO9 falls; the readers are also
 * at the far ends of ~1 m of branching bus. Reads the reader's identity with other
 * timings, to see if any of them gets an answer (console: diag <square> timing). */
static void bb_init(void)
{
    const int out[2] = {PIN_SCLK, PIN_MOSI};
    for (int i = 0; i < 2; i++) {
        gpio_reset_pin(out[i]);
        gpio_set_level(out[i], 0);
        gpio_set_direction(out[i], GPIO_MODE_OUTPUT);
        gpio_set_drive_capability(out[i], GPIO_DRIVE_CAP_1);
    }
    gpio_reset_pin(PIN_MISO);
    gpio_set_direction(PIN_MISO, GPIO_MODE_INPUT);
    gpio_set_pull_mode(PIN_MISO, GPIO_PULLDOWN_ONLY);
}

/* SPI mode 1 by hand: SCLK idles low, the reader shifts out on the rising edge
 * and samples MOSI on the falling edge. MOSI changes in the middle of the low
 * phase, away from both edges. MISO is sampled just before each falling edge
 * (where the bit belongs) and just before each rising edge (anything driven). */
static void bb_xfer(const uint8_t *tx, int n, int half_us, uint8_t *at_fall, uint8_t *at_rise)
{
    gpio_set_level(PIN_RD_CS, 0);
    esp_rom_delay_us(50);
    for (int i = 0; i < n; i++) {
        uint8_t f = 0, r = 0;
        for (int b = 7; b >= 0; b--) {
            gpio_set_level(PIN_MOSI, (tx[i] >> b) & 1);
            esp_rom_delay_us(half_us);
            r |= gpio_get_level(PIN_MISO) << b;
            gpio_set_level(PIN_SCLK, 1);
            esp_rom_delay_us(half_us);
            f |= gpio_get_level(PIN_MISO) << b;
            gpio_set_level(PIN_SCLK, 0);
            esp_rom_delay_us(half_us);
        }
        at_fall[i] = f;
        at_rise[i] = r;
    }
    gpio_set_level(PIN_MOSI, 0);
    esp_rom_delay_us(50);
    gpio_set_level(PIN_RD_CS, 1);
    esp_rom_delay_us(50);
}

void bus_diag_timing(int tile, int code)
{
    bus_release();
    if (!bus_select(tile, code)) { printf("tile %d not present\n", tile); return; }
    printf("6. reader (code %d) IC identity 0x3F with other timings; a working ST25R100\n"
           "   answers A8..AF (and the byte after it repeats the next registers)\n", code);
    static const int hz[3] = {1000000, 100000, 20000};
    uint8_t tx[4] = {0xBF, 0, 0, 0}, rx[4];

    /* a. the driver's chip select, held 16 clocks before and after */
    spi_bus_remove_device(dev_rd);
    for (int s = 0; s < 3; s++) {
        spi_device_interface_config_t cfg = {
            .clock_speed_hz = hz[s], .mode = 1, .spics_io_num = PIN_RD_CS, .queue_size = 1,
            .cs_ena_pretrans = 16, .cs_ena_posttrans = 16,
        };
        spi_device_handle_t d;
        ESP_ERROR_CHECK(spi_bus_add_device(SPI2_HOST, &cfg, &d));
        memset(rx, 0, sizeof rx);
        spi_transaction_t t = {.length = 32, .tx_buffer = tx, .rx_buffer = rx};
        spi_device_polling_transmit(d, &t);
        spi_bus_remove_device(d);
        printf("   a. select 16 clocks early, %4d kHz:          %02X %02X %02X %02X\n",
               hz[s] / 1000, rx[0], rx[1], rx[2], rx[3]);
    }

    /* b. IO9 as a plain pin, low 50 us before the first clock and after the last */
    spi_device_handle_t none;
    gpio_reset_pin(PIN_RD_CS);
    gpio_set_level(PIN_RD_CS, 1);
    gpio_set_direction(PIN_RD_CS, GPIO_MODE_OUTPUT);
    for (int s = 0; s < 3; s++) {
        none = add_device(hz[s], 1, -1);
        memset(rx, 0, sizeof rx);
        gpio_set_level(PIN_RD_CS, 0);
        esp_rom_delay_us(50);
        spi_transaction_t t = {.length = 32, .tx_buffer = tx, .rx_buffer = rx};
        spi_device_polling_transmit(none, &t);
        esp_rom_delay_us(50);
        gpio_set_level(PIN_RD_CS, 1);
        spi_bus_remove_device(none);
        printf("   b. select by hand, 50 us margins, %4d kHz:  %02X %02X %02X %02X\n",
               hz[s] / 1000, rx[0], rx[1], rx[2], rx[3]);
    }

    /* c. the whole transfer by hand, MOSI never changing near a clock edge */
    spi_bus_remove_device(dev_exp);
    spi_bus_remove_device(dev_led);
    spi_bus_free(SPI2_HOST);
    bb_init();
    static const int half[3] = {5, 50, 500};
    for (int s = 0; s < 3; s++) {
        uint8_t f[4], r[4];
        bb_xfer(tx, 4, half[s], f, r);
        printf("   c. by hand, %3d us per half clock: at falling %02X %02X %02X %02X, at rising %02X %02X %02X %02X\n",
               half[s], f[0], f[1], f[2], f[3], r[0], r[1], r[2], r[3]);
    }
    /* the same, with every reader on the tile */
    printf("   c. every reader by hand, 50 us:");
    gpio_set_level(PIN_RD_CS, 1);
    gpio_set_direction(PIN_RD_CS, GPIO_MODE_OUTPUT);
    ESP_ERROR_CHECK(bus_init());
    int a = TILE_MAP[tile].exp_addr;
    for (int c = 0; c < 16; c++) {
        bus_select(tile, c);
        spi_bus_remove_device(dev_exp);
        spi_bus_remove_device(dev_rd);
        spi_bus_remove_device(dev_led);
        spi_bus_free(SPI2_HOST);
        bb_init();
        gpio_reset_pin(PIN_RD_CS);
        gpio_set_level(PIN_RD_CS, 1);
        gpio_set_direction(PIN_RD_CS, GPIO_MODE_OUTPUT);
        uint8_t f[4], r[4];
        bb_xfer(tx, 2, 50, f, r);
        printf(" %02X", f[1]);
        ESP_ERROR_CHECK(bus_init());
        enabled = -1;                     /* bus_init forgot nothing on the tile: deselect it */
        exp_write(a, X_OLATA, A_TILE_EN_N);
    }
    printf("\n");
    bus_deselect();
    printf("   bus errors so far: %lu\n", (unsigned long)errors);
}

/* Holds one reader selected, with RD_CS driven low as a plain pin, so every level
 * on the select path is steady for a meter (console: diag <square> hold). The
 * LEDs stop meanwhile; bus_release() hands RD_CS back to the SPI driver. */
void bus_hold(int tile, int code)
{
    bus_release();
    if (!bus_select(tile, code)) return;
    spi_bus_remove_device(dev_rd);
    gpio_reset_pin(PIN_RD_CS);
    gpio_set_level(PIN_RD_CS, 0);
    gpio_set_direction(PIN_RD_CS, GPIO_MODE_OUTPUT);
    held = true;
}

void bus_release(void)
{
    if (!held) return;
    gpio_set_level(PIN_RD_CS, 1);
    dev_rd = add_device(READER_SPI_HZ, 1, PIN_RD_CS);
    held = false;
    bus_deselect();
}

bool bus_is_held(void)
{
    return held;
}

uint32_t bus_error_count(void)
{
    return errors;
}
