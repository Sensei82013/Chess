/* ST25R100 driver over SPI (mode 1), one chip select per reader.
 *
 * SPI framing (DS14139 table 3):
 *   register write  0 A6..A0, data...      (address auto-increments)
 *   register read   1 A6..A0, data...
 *   direct command  C7 1 1 C4..C0          (codes 0x60.. and 0xE0..)
 *   FIFO write 0x5F, FIFO read 0xDF
 */
#include "st25r100.h"
#include "board.h"

reader_t rd[N_READERS];

static uint32_t irq_pending[N_READERS];

static void sel(int n)   { bss(n, 1); }
static void desel(int n) { spi_wait_idle(); bss(n, 0); delay_us(1); }

uint8_t st_read(int n, uint8_t reg)
{
    sel(n);
    spi_xfer(0x80 | (reg & 0x7F));
    uint8_t v = spi_xfer(0);
    desel(n);
    return v;
}

void st_read_burst(int n, uint8_t reg, uint8_t *d, int len)
{
    sel(n);
    spi_xfer(0x80 | (reg & 0x7F));
    for (int i = 0; i < len; i++) d[i] = spi_xfer(0);
    desel(n);
}

void st_write(int n, uint8_t reg, uint8_t v)
{
    sel(n);
    spi_xfer(reg & 0x7F);
    spi_xfer(v);
    desel(n);
}

void st_cmd(int n, uint8_t cmd)
{
    sel(n);
    spi_xfer(cmd);
    desel(n);
}

static void fifo_write(int n, const uint8_t *d, int len)
{
    sel(n);
    spi_xfer(0x5F);
    for (int i = 0; i < len; i++) spi_xfer(d[i]);
    desel(n);
}

static void fifo_read(int n, uint8_t *d, int len)
{
    sel(n);
    spi_xfer(0xDF);
    for (int i = 0; i < len; i++) d[i] = spi_xfer(0);
    desel(n);
}

/* Reading the three IRQ status registers clears them (and drops the IRQ pin). */
static void irq_collect(int n)
{
    uint8_t s[3];
    st_read_burst(n, R_IRQ_STATUS1, s, 3);
    irq_pending[n] |= s[0] | ((uint32_t)s[1] << 8) | ((uint32_t)s[2] << 16);
}

/* Wait until any bit in mask is pending. Watches the IRQ pin, and also reads
 * the status registers every 500 us in case the IRQ line is broken (the
 * self-test reports whether the pin was ever seen high). Returns the bits. */
uint32_t irq_wait(int n, uint32_t mask, uint32_t timeout_us)
{
    uint32_t t0 = micros(), last = t0;
    for (;;) {
        uint32_t now = micros();
        if (irq_pin(n)) {
            rd[n].irq_seen = 1;
            irq_collect(n);
            last = now;
        } else if ((uint32_t)(now - last) >= 500u) {
            irq_collect(n);
            last = now;
        }
        if (irq_pending[n] & mask) {
            uint32_t hit = irq_pending[n] & mask;
            irq_pending[n] &= ~mask;
            return hit;
        }
        if ((uint32_t)(now - t0) >= timeout_us) {
            irq_collect(n);
            uint32_t hit = irq_pending[n] & mask;
            irq_pending[n] &= ~mask;
            return hit;
        }
    }
}

static uint8_t op_idle = OP_EN | OP_RX_EN | OP_AM_EN;     /* ready, receiver on, field off */

int st_init(int n)
{
    rd[n].ok = 0;
    rd[n].id = st_read(n, R_IC_IDENTITY);
    if ((rd[n].id >> 3) != 0x15)                  /* 10101b = ST25R100 */
        return 0;

    st_cmd(n, CMD_SET_DEFAULT);
    delay_ms(1);
    irq_pending[n] = 0;
    irq_collect(n);
    irq_pending[n] = 0;

    /* Power-down -> ready: start the 27.12 MHz oscillator, wait for I_osc */
    st_write(n, R_OPERATION, OP_EN);
    irq_wait(n, I_OSC, 20000);
    if (!(st_read(n, R_DISPLAY1) & 0x20))          /* osc_ok */
        return 0;

    /* Adjust the driver regulator under load (tx and rx on), DS14139 5.14.5,
     * at this reader's own driver strength. */
    st_write(n, R_DRIVER, rd[n].dres);
    st_write(n, R_OPERATION, OP_EN | OP_RX_EN | OP_TX_EN | OP_AM_EN);
    delay_ms(1);
    st_cmd(n, CMD_ADJUST_REGS);
    irq_wait(n, I_DCT, 10000);
    rd[n].regc = st_read(n, R_DISPLAY1) & 0x1F;
    st_write(n, R_OPERATION, op_idle);             /* field off until polled */

    /* If the field-on above browned the chip out, it is back in power-down
     * with default registers: start it again and keep the driver setting. */
    rd[n].reset_seen = 0;
    if (st_read(n, R_DRIVER) != rd[n].dres || !(st_read(n, R_DISPLAY1) & 0x20)) {
        rd[n].reset_seen = 1;
        irq_pending[n] = 0;
        st_write(n, R_OPERATION, op_idle);
        irq_wait(n, I_OSC, 20000);
        delay_ms(1);
        st_write(n, R_DRIVER, rd[n].dres);
        if (!(st_read(n, R_DISPLAY1) & 0x20))
            return 0;
    }

    /* ISO14443A, 106 kbit/s, OOK: these are the chip's defaults; written anyway */
    st_write(n, R_PROTOCOL, 0x01);

    /* Correlator decimation dec_f<2:0> = 2 (default 3). Found on the test board
     * 2026-11-26: with 3 the tag's subcarrier is seen but no frame is ever
     * decoded; with 2 ATQA 44 00 decodes every time. */
    uint8_t c5 = st_read(n, R_CORR5);
    st_write(n, R_CORR5, (uint8_t)((c5 & ~0x07) | 0x02));

    /* Mask receive timer: 10 x 64/fc = 47 us after end of tx (tag answers at ~86 us) */
    uint8_t c = st_read(n, R_MRT_SQT_CFG);
    st_write(n, R_MRT_SQT_CFG, (uint8_t)((c & ~0x30) | 0x20));
    st_write(n, R_MRT, 10);

    /* No-response timer: 212 x 64/fc = 1.0 ms after end of tx, normal mode */
    st_write(n, R_NRT_GPT_CFG, 0x00);
    st_write(n, R_NRT1, 0x00);
    st_write(n, R_NRT2, 212);

    rd[n].ok = 1;
    return 1;
}

void st_field(int n, int on)
{
    st_write(n, R_OPERATION, on ? (uint8_t)(op_idle | OP_TX_EN) : op_idle);
}

int st_transceive(int n, const uint8_t *tx, int nbytes, int nbits, int tx_crc, int rx_crc,
                  uint8_t *rx, int rxmax, int *rxlen)
{
    *rxlen = 0;
    st_cmd(n, CMD_STOP);                 /* clears FIFO and IRQ status */
    st_cmd(n, CMD_CLEAR_RX_GAIN);
    irq_pending[n] = 0;

    uint8_t t1 = st_read(n, R_PROTO_TX1);
    st_write(n, R_PROTO_TX1, (uint8_t)((t1 & ~0x20) | (tx_crc ? 0x20 : 0)));
    uint8_t r1 = st_read(n, R_PROTO_RX1);
    st_write(n, R_PROTO_RX1, (uint8_t)((r1 & ~0x04) | (rx_crc ? 0x04 : 0)));

    st_write(n, R_TX_FRAME1, (uint8_t)(nbytes >> 5));
    st_write(n, R_TX_FRAME2, (uint8_t)(((nbytes & 0x1F) << 3) | (nbits & 7)));
    st_cmd(n, CMD_CLEAR_FIFO);
    fifo_write(n, tx, nbytes + (nbits ? 1 : 0));
    st_cmd(n, CMD_TRANSMIT);

    uint32_t seen = 0;
    if (!irq_wait(n, I_TXE, 3000)) {
        rd[n].last_irq = irq_pending[n];
        return T_TIMEOUT;
    }
    seen |= I_TXE;
    uint32_t got = irq_wait(n, I_RXE | I_NRE, 5000);
    seen |= got | irq_pending[n];
    rd[n].last_irq = seen;
    irq_pending[n] = 0;
    if (!got) return T_TIMEOUT;
    if (!(got & I_RXE)) return T_NO_RESPONSE;

    uint8_t fs[2];
    st_read_burst(n, R_FIFO_STATUS1, fs, 2);
    int count = fs[0] | ((fs[1] & 0x40) << 2);
    if (count > rxmax) count = rxmax;
    fifo_read(n, rx, count);
    *rxlen = count;

    if (seen & I_COL) return T_COLLISION;
    if (seen & I_ERRS) return T_RX_ERROR;
    return T_OK;
}

/* WUPA (0x52, 7-bit short frame). Answer: 2-byte ATQA, no CRC. */
int iso14443a_wupa(int n, uint8_t atqa[2])
{
    uint8_t cmd = 0x52, rx[4];
    int len;
    int r = st_transceive(n, &cmd, 0, 7, 0, 0, rx, sizeof rx, &len);
    if (r == T_OK && len < 2) r = T_RX_ERROR;
    if (len >= 2) { atqa[0] = rx[0]; atqa[1] = rx[1]; }
    return r;
}

/* Anticollision + select, cascade levels 1..3. One tag on the square. */
int iso14443a_read_uid(int n, uint8_t uid[10], uint8_t *sak)
{
    static const uint8_t SEL[3] = {0x93, 0x95, 0x97};
    int ulen = 0;
    for (int lvl = 0; lvl < 3; lvl++) {
        uint8_t tx[9], rx[8];
        int len;
        tx[0] = SEL[lvl];
        tx[1] = 0x20;
        if (st_transceive(n, tx, 2, 0, 0, 0, rx, sizeof rx, &len) != T_OK || len < 5) return 0;
        if ((rx[0] ^ rx[1] ^ rx[2] ^ rx[3]) != rx[4]) return 0;          /* BCC */

        tx[1] = 0x70;
        for (int i = 0; i < 5; i++) tx[2 + i] = rx[i];
        uint8_t s[4];
        if (st_transceive(n, tx, 7, 0, 1, 1, s, sizeof s, &len) != T_OK || len < 1) return 0;
        *sak = s[0];

        if (rx[0] == 0x88 && (s[0] & 0x04)) {          /* cascade tag: UID continues */
            for (int i = 1; i < 4; i++) uid[ulen++] = rx[i];
        } else {
            for (int i = 0; i < 4; i++) uid[ulen++] = rx[i];
            return ulen;
        }
    }
    return 0;
}
