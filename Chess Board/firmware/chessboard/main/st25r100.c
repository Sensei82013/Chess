/* SPI framing (DS14139 table 3):
 *   register write  0 A6..A0, data...      (address auto-increments)
 *   register read   1 A6..A0, data...
 *   direct command  C7 1 1 C4..C0
 *   FIFO write 0x5F, FIFO read 0xDF */
#include "st25r100.h"
#include <string.h>
#include "bus.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define OP_TX_EN  0x20
#define OP_RX_EN  0x10
#define OP_AM_EN  0x08
#define OP_EN     0x02
#define OP_IDLE   (OP_EN | OP_RX_EN | OP_AM_EN)     /* ready, field off */

#define CMD_SET_DEFAULT     0x60
#define CMD_STOP            0x62
#define CMD_CLEAR_FIFO      0x64
#define CMD_CLEAR_RX_GAIN   0x66
#define CMD_ADJUST_REGS     0x68
#define CMD_TRANSMIT        0x6A

/* IRQ bits as one 24-bit word: status1 | status2 << 8 | status3 << 16 */
#define I_TXE   (1u << 1)
#define I_RXE   (1u << 3)
#define I_COL   (1u << 6)
#define I_SFE   (1u << 8)
#define I_HFE   (1u << 9)
#define I_PAR   (1u << 10)
#define I_CRC   (1u << 11)
#define I_NRE   (1u << 14)
#define I_DCT   (1u << 20)
#define I_ERRS  (I_CRC | I_PAR | I_HFE | I_SFE)

#define DEC_F   2       /* correlator decimation: the default 3 decodes nothing */

enum { T_OK, T_NO_RESPONSE, T_RX_ERROR, T_COLLISION, T_FAIL };

reader_t readers[SQUARE_COUNT];

static bool xfer(int sq, const uint8_t *tx, uint8_t *rx, int len)
{
    int tile, code;
    tile_map_locate(sq, &tile, &code);
    if (tile < 0 || !bus_select(tile, code) || !bus_reader_xfer(tx, rx, len)) {
        if (rx) memset(rx, 0, len);
        return false;
    }
    return true;
}

static void read_burst(int sq, uint8_t reg, uint8_t *d, int len)
{
    uint8_t tx[32] = {(uint8_t)(0x80 | reg)}, rx[32];
    if (len > 31) len = 31;
    xfer(sq, tx, rx, len + 1);
    memcpy(d, rx + 1, len);
}

uint8_t st_read(int sq, uint8_t reg)
{
    uint8_t v;
    read_burst(sq, reg, &v, 1);
    return v;
}

void st_write(int sq, uint8_t reg, uint8_t value)
{
    uint8_t tx[2] = {(uint8_t)(reg & 0x7F), value};
    xfer(sq, tx, NULL, 2);
}

static void command(int sq, uint8_t cmd)
{
    xfer(sq, &cmd, NULL, 1);
}

/* Reading the IRQ status registers clears them, so collect into one word. */
static uint32_t read_irqs(int sq)
{
    uint8_t s[3];
    read_burst(sq, R_IRQ_STATUS1, s, 3);
    return s[0] | ((uint32_t)s[1] << 8) | ((uint32_t)s[2] << 16);
}

/* Stays off the bus for quiet_us (so as not to disturb the receiver), then
 * polls until a bit in mask shows up. Returns every bit seen. */
static uint32_t wait_irq(int sq, uint32_t mask, uint32_t quiet_us, uint32_t timeout_us)
{
    int64_t end = esp_timer_get_time() + timeout_us;
    uint32_t seen = 0;
    esp_rom_delay_us(quiet_us);
    for (;;) {
        seen |= read_irqs(sq);
        if ((seen & mask) || esp_timer_get_time() >= end) return seen;
        esp_rom_delay_us(200);
    }
}

void st_wake(int sq)
{
    st_write(sq, R_OPERATION, OP_EN);
}

static void apply_settings(int sq)
{
    st_write(sq, R_DRIVER, readers[sq].dres);
    /* ISO14443A, 106 kbit/s (the default, written anyway) */
    st_write(sq, R_PROTOCOL, 0x01);
    st_write(sq, R_CORR5, (uint8_t)((st_read(sq, R_CORR5) & ~0x07) | DEC_F));
    /* mask receive timer 47 us, no-response timer 1.0 ms after end of transmit */
    st_write(sq, R_MRT_SQT_CFG, (uint8_t)((st_read(sq, R_MRT_SQT_CFG) & ~0x30) | 0x20));
    st_write(sq, R_MRT, 10);
    st_write(sq, R_NRT_GPT_CFG, 0x00);
    st_write(sq, R_NRT1, 0x00);
    st_write(sq, R_NRT2, 212);
}

static bool settings_kept(int sq)
{
    return (st_read(sq, R_CORR5) & 0x07) == DEC_F && st_read(sq, R_DRIVER) == readers[sq].dres;
}

bool st_ready(int sq)
{
    int64_t end = esp_timer_get_time() + 5000;
    while (!(st_read(sq, R_DISPLAY1) & 0x20)) {                       /* osc_ok */
        if (esp_timer_get_time() >= end) return false;
        esp_rom_delay_us(200);
    }
    /* Registers should survive power-down (not yet seen on hardware: the test
     * board never powered its readers down). If not, write them again. */
    if (settings_kept(sq)) return true;
    readers[sq].resets++;
    apply_settings(sq);
    return settings_kept(sq);
}

void st_field(int sq, bool on)
{
    st_write(sq, R_OPERATION, on ? (OP_IDLE | OP_TX_EN) : OP_IDLE);
}

void st_sleep(int sq)
{
    st_write(sq, R_OPERATION, 0);
}

static bool oscillator_started(int sq)
{
    for (int i = 0; i < 20; i++) {
        if (st_read(sq, R_DISPLAY1) & 0x20) return true;
        vTaskDelay(1);
    }
    return false;
}

static bool init_once(int sq)
{
    reader_t *r = &readers[sq];
    r->id = st_read(sq, R_IC_IDENTITY);
    if ((r->id >> 3) != 0x15) return false;                  /* 10101b = ST25R100 */

    command(sq, CMD_SET_DEFAULT);
    vTaskDelay(pdMS_TO_TICKS(2));
    read_irqs(sq);
    st_wake(sq);
    if (!oscillator_started(sq)) return false;

    /* Adjust the driver regulator under load (DS14139 5.14.5) */
    st_write(sq, R_DRIVER, r->dres);
    st_write(sq, R_OPERATION, OP_IDLE | OP_TX_EN);
    vTaskDelay(pdMS_TO_TICKS(2));
    command(sq, CMD_ADJUST_REGS);
    wait_irq(sq, I_DCT, 100, 10000);
    r->regc = st_read(sq, R_DISPLAY1) & 0x1F;
    st_write(sq, R_OPERATION, OP_IDLE);
    apply_settings(sq);
    return true;
}

/* True if the chip kept running with its field on. */
static bool alive_with_field(int sq)
{
    return (st_read(sq, R_OPERATION) & OP_TX_EN) && (st_read(sq, R_DISPLAY1) & 0x20) &&
           st_read(sq, R_DRIVER) == readers[sq].dres;
}

bool st_bring_up(int sq)
{
    reader_t *r = &readers[sq];
    r->ok = false;
    /* A reader whose supply dips with the field on (seen on test-board B2)
     * resets itself: raise the driver resistance until it survives. */
    for (; r->dres < 15; r->dres++) {
        if (!init_once(sq)) break;
        st_field(sq, true);
        vTaskDelay(pdMS_TO_TICKS(6));
        bool alive = alive_with_field(sq);
        st_field(sq, false);
        if (alive) {
            r->ok = true;
            break;
        }
        r->brownouts++;
    }
    if (r->dres >= 15) r->dres = 0;               /* nothing helped: start over next time */
    st_sleep(sq);
    return r->ok;
}

bool st_field_survived(int sq)
{
    if (alive_with_field(sq)) return true;
    readers[sq].brownouts++;
    if (readers[sq].dres < 14) readers[sq].dres++;
    st_bring_up(sq);
    return false;
}

static int transceive(int sq, const uint8_t *tx, int nbytes, int nbits, bool tx_crc, bool rx_crc,
                      uint8_t *rx, int rxmax, int *rxlen)
{
    *rxlen = 0;
    command(sq, CMD_STOP);                       /* clears FIFO and IRQ status */
    command(sq, CMD_CLEAR_RX_GAIN);
    read_irqs(sq);

    st_write(sq, R_PROTO_TX1, (uint8_t)((st_read(sq, R_PROTO_TX1) & ~0x20) | (tx_crc ? 0x20 : 0)));
    st_write(sq, R_PROTO_RX1, (uint8_t)((st_read(sq, R_PROTO_RX1) & ~0x04) | (rx_crc ? 0x04 : 0)));
    st_write(sq, R_TX_FRAME1, (uint8_t)(nbytes >> 5));
    st_write(sq, R_TX_FRAME2, (uint8_t)(((nbytes & 0x1F) << 3) | (nbits & 7)));
    command(sq, CMD_CLEAR_FIFO);

    uint8_t frame[16] = {0x5F};
    int len = nbytes + (nbits ? 1 : 0);
    memcpy(frame + 1, tx, len);
    xfer(sq, frame, NULL, len + 1);
    command(sq, CMD_TRANSMIT);

    /* transmit + tag answer takes 0.4 to 1.3 ms here: stay quiet, then look */
    uint32_t seen = wait_irq(sq, I_RXE | I_NRE, 600, 6000);
    if (!(seen & I_TXE) || !(seen & (I_RXE | I_NRE))) return T_FAIL;
    if (!(seen & I_RXE)) return T_NO_RESPONSE;

    uint8_t fs[2];
    read_burst(sq, R_FIFO_STATUS1, fs, 2);
    int count = fs[0] | ((fs[1] & 0x40) << 2);
    if (count > rxmax) count = rxmax;
    uint8_t cmd[16] = {0xDF}, in[16];
    if (count > 15) count = 15;
    xfer(sq, cmd, in, count + 1);
    memcpy(rx, in + 1, count);
    *rxlen = count;

    if (seen & I_COL) return T_COLLISION;
    if (seen & I_ERRS) return T_RX_ERROR;
    return T_OK;
}

/* Anticollision + select, cascade levels 1..3. Returns false if unreadable. */
static bool read_uid(int sq, tag_uid_t *uid)
{
    static const uint8_t SEL[3] = {0x93, 0x95, 0x97};
    uid->len = 0;
    for (int level = 0; level < 3; level++) {
        uint8_t tx[7] = {SEL[level], 0x20}, rx[8], sak[4];
        int len;
        if (transceive(sq, tx, 2, 0, false, false, rx, sizeof rx, &len) != T_OK || len < 5) return false;
        if ((rx[0] ^ rx[1] ^ rx[2] ^ rx[3]) != rx[4]) return false;        /* BCC */
        tx[1] = 0x70;
        memcpy(tx + 2, rx, 5);
        if (transceive(sq, tx, 7, 0, true, true, sak, sizeof sak, &len) != T_OK || len < 1) return false;
        bool more = rx[0] == 0x88 && (sak[0] & 0x04);                      /* cascade tag */
        int from = more ? 1 : 0;
        if (uid->len + 4 - from > TAG_UID_MAX) return false;
        memcpy(uid->b + uid->len, rx + from, 4 - from);
        uid->len += 4 - from;
        if (!more) return true;
    }
    return false;
}

read_t st_poll_tag(int sq, tag_uid_t *uid)
{
    uint8_t wupa = 0x52, atqa[4];
    int len;
    uid->len = 0;
    readers[sq].polls++;
    int r = transceive(sq, &wupa, 0, 7, false, false, atqa, sizeof atqa, &len);
    if (r == T_NO_RESPONSE) return READ_NONE;
    if (r == T_FAIL) {
        readers[sq].errors++;
        return READ_FAULT;
    }
    /* a collision or a garbled answer still means something is there */
    if (r == T_OK && len >= 2 && read_uid(sq, uid)) {
        readers[sq].tags++;
        return READ_TAG;
    }
    readers[sq].errors++;
    uid->len = 0;
    return READ_UNIDENTIFIED;
}
