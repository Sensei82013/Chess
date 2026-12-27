/* SPI framing (DS14139 table 3):
 *   register write  0 A6..A0, data...      (address auto-increments)
 *   register read   1 A6..A0, data...
 *   direct command  C7 1 1 C4..C0
 *   FIFO write 0x5F, FIFO read 0xDF */
#include "st25r100.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "bus.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "tuning.h"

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
#define CMD_CLEAR_WU_CAL    0x76
#define CMD_IQ_MEASURE      0x7A

#define R_I_ADC       0x2C
#define R_Q_ADC       0x31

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

/* Limited before anything is loaded, so nothing saved means the safe setting. */
reader_t readers[SQUARE_COUNT] = {[0 ... SQUARE_COUNT - 1] = {.limit = DRIVE_LIMIT}};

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

static void write_reg(int sq, uint8_t reg, uint8_t value)
{
    uint8_t tx[2] = {(uint8_t)(reg & 0x7F), value};
    xfer(sq, tx, NULL, 2);
}

/* True once the chip itself says its driver is within the limit. A chip that has just
 * reset is at d_res 0, full drive, so one more write before giving up. Bits 4-7 always
 * read 0: FF is a bus nobody drives, not d_res 15. */
static bool driver_within_limit(int sq)
{
    const reader_t *r = &readers[sq];
    for (int tries = 0;; tries++) {
        uint8_t d = st_read(sq, R_DRIVER);
        if (d <= 0x0F && d >= r->limit) return true;
        if (tries == 2) return false;
        write_reg(sq, R_DRIVER, tuning_limited(r->tune.dres, r->limit));
    }
}

void st_write(int sq, uint8_t reg, uint8_t value)
{
    reg &= 0x7F;
    if (readers[sq].limit) {
        if (reg == R_DRIVER) value = tuning_limited(value & 0x0F, readers[sq].limit);
        if (reg == R_OPERATION && (value & OP_TX_EN) && !driver_within_limit(sq)) value &= ~OP_TX_EN;
    }
    write_reg(sq, reg, value);
}

/* Where a reader starts: its home, or its limit if home is stronger. Home itself is
 * kept, so taking the limit off brings a calibration back. */
static tune_t start_setting(int sq)
{
    tune_t t = readers[sq].home;
    t.dres = tuning_limited(t.dres, readers[sq].limit);
    return t;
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
    /* These two survive power-down (the PD domain), but not a reset of the chip */
    st_write(sq, R_DRIVER, readers[sq].tune.dres);
    st_write(sq, R_RX_ANALOG2, (uint8_t)(readers[sq].tune.gain << 4 | 0x08));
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
    return (st_read(sq, R_CORR5) & 0x07) == DEC_F && st_read(sq, R_DRIVER) == readers[sq].tune.dres;
}

bool st_ready(int sq)
{
    int64_t end = esp_timer_get_time() + 5000;
    while (!(st_read(sq, R_DISPLAY1) & 0x20)) {                       /* osc_ok */
        if (esp_timer_get_time() >= end) return false;
        esp_rom_delay_us(200);
    }
    /* The registers in the RD domain don't survive power-down (seen on Tile 1:
     * gone after every wake), so they are written again here. */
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
    st_write(sq, R_DRIVER, r->tune.dres);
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
           st_read(sq, R_DRIVER) == readers[sq].tune.dres;
}

/* True if the chip runs with its field on, isn't current-limiting and every
 * read gets through. On Tile 1 (2026-12-23) six squares fail this at full drive:
 * b1 resets, d1 hits the current limit and ~30 % of its SPI reads come back
 * empty. Their antennas draw far more than the healthy squares' (b1's own-field
 * I/Q at d_res 10 is larger than a1's at full drive), see README. */
#define FIELD_READS 32      /* spread over ~10 ms: d1's bad reads come in bursts */
static bool clean_with_field(int sq)
{
    if (!alive_with_field(sq)) return false;
    for (int i = 0; i < FIELD_READS; i++) {
        if ((st_read(sq, R_IC_IDENTITY) >> 3) != 0x15) return false;
        if (st_read(sq, R_DISPLAY1) & 0x80) return false;                   /* i_lim */
        esp_rom_delay_us(250);
    }
    return alive_with_field(sq);
}

bool st_bring_up(int sq)
{
    reader_t *r = &readers[sq];
    r->ok = false;
    /* A chip whose supply dips with its field on (test-board B2, Tile 1's b1 at
     * strong drive) resets itself: only then go weaker. One that keeps running but
     * lost a read or touched its current limit stays: a step weaker than needed
     * costs the tag (d1 at 12 read none of 226 on 2026-12-24). */
    for (r->tune = start_setting(sq); r->tune.dres < 15; r->tune.dres++) {
        int resets = 0;
        for (int tries = 0; tries < 3 && !r->ok; tries++) {
            if (!init_once(sq)) {
                r->tune = start_setting(sq);
                st_sleep(sq);
                return false;
            }
            st_field(sq, true);
            vTaskDelay(pdMS_TO_TICKS(6));
            if (clean_with_field(sq)) r->ok = true;
            else {
                r->brownouts++;
                resets += !alive_with_field(sq);
            }
            st_field(sq, false);
        }
        if (!resets) r->ok = true;
        if (r->ok) break;
    }
    if (!r->ok) r->tune = start_setting(sq);       /* nothing helped: start over next time */
    st_sleep(sq);
    return r->ok;
}

void st_trial(int sq, tune_t tune, int n, int settle_ms, trial_t *out)
{
    reader_t *r = &readers[sq], before = *r;        /* trials don't count as polls */
    memset(out, 0, sizeof *out);
    out->n = (uint16_t)n;
    tune.dres = tuning_limited(tune.dres, r->limit);
    r->tune = tune;
    bool up = init_once(sq);
    out->regc = r->regc;
    for (int i = 0; i < n; i++) {
        if (!up) up = init_once(sq);
        if (!up || out->dead >= 3) {                /* it won't run like this: don't insist */
            out->dead = (uint16_t)(out->dead + n - i);
            break;
        }
        st_wake(sq);
        vTaskDelay(pdMS_TO_TICKS(2));
        if (!st_ready(sq)) {
            out->dead++;
            up = false;
            continue;
        }
        st_field(sq, true);
        vTaskDelay(pdMS_TO_TICKS(settle_ms));
        if (!alive_with_field(sq) && !alive_with_field(sq)) {
            out->dead++;
            up = false;
            continue;
        }
        for (int k = 0; k < 8; k++) out->spi += (st_read(sq, R_IC_IDENTITY) >> 3) != 0x15;
        out->limit += st_read(sq, R_DISPLAY1) >> 7;
        tag_uid_t uid;
        switch (st_poll_tag(sq, &uid)) {
        case READ_TAG:   out->tag++;   break;
        case READ_NONE:  out->none++;  break;
        case READ_NOISE: out->noise++; break;
        default:         out->error++; break;
        }
        st_field(sq, false);
        st_sleep(sq);
        vTaskDelay(1);
    }
    *r = before;
    r->tune = tune;
    st_sleep(sq);
}

/* Prints the I and Q of the reader's own field at every driver resistance its limit
 * allows (DS14139 5.14.10), at the lowest measurement gain, so squares can be
 * compared: a receiver swamped by its own field can't hear a tag. */
void st_iq_sweep(int sq)
{
    reader_t *r = &readers[sq];
    st_wake(sq);
    vTaskDelay(pdMS_TO_TICKS(2));
    if (!st_ready(sq)) {
        printf("reader not ready\n");
        return;
    }
    uint8_t rx2 = st_read(sq, R_RX_ANALOG2);
    st_write(sq, R_RX_ANALOG2, (uint8_t)((rx2 & 0xF0) | 10));        /* -4 dB */
    for (int d = 14; d >= r->limit; d--) {    /* up to the first one that resets it */
        st_write(sq, R_DRIVER, (uint8_t)d);
        st_field(sq, true);
        vTaskDelay(pdMS_TO_TICKS(2));
        command(sq, CMD_CLEAR_WU_CAL);
        read_irqs(sq);
        command(sq, CMD_IQ_MEASURE);
        uint32_t irq = wait_irq(sq, I_DCT, 50, 10000);
        int i = (int8_t)st_read(sq, R_I_ADC), q = (int8_t)st_read(sq, R_Q_ADC);
        uint8_t disp = st_read(sq, R_DISPLAY1);
        bool on = st_read(sq, R_OPERATION) & OP_TX_EN;
        st_field(sq, false);
        printf("d_res %2d  I %4d  Q %4d  |IQ| %3d%s%s%s\n", d, i, q, (int)lroundf(sqrtf((float)(i * i + q * q))),
               irq & I_DCT ? "" : "  no-dct", disp & 0x80 ? "  i_lim" : "", on ? "" : "  field-dropped");
        if (!on) break;
        vTaskDelay(pdMS_TO_TICKS(1));
    }
    st_write(sq, R_RX_ANALOG2, rx2);
    st_write(sq, R_DRIVER, r->tune.dres);
    st_sleep(sq);
}

bool st_field_survived(int sq)
{
    /* one lost read is not a reset: look again before turning the drive down */
    if (alive_with_field(sq) || alive_with_field(sq)) return true;
    readers[sq].brownouts++;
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
    /* A bad frame, a collision on the ATQA (our tags all send the same one) or a
     * frame no tag sends is the reader hearing its own noise, not a tag. */
    if (r != T_OK || !tracker_atqa_valid(atqa, len)) {
        readers[sq].noise++;
        return READ_NOISE;
    }
    if (read_uid(sq, uid)) {
        readers[sq].tags++;
        return READ_TAG;
    }
    readers[sq].errors++;                  /* a tag answered, its UID didn't come through */
    uid->len = 0;
    return READ_UNIDENTIFIED;
}
