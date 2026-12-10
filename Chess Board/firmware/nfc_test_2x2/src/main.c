/* NFC 2x2 test board: tag-presence test.
 *
 * Polls the four squares (A2, B2, A1, B1) one at a time with ISO14443A WUPA.
 * Only the polled square's field is on, so the readers never run together.
 *   LED D1 on  = a tag answers on at least one square
 *   LED D1 off = no tag
 * At start-up the LED blinks 3 times. If no reader answers on SPI, it blinks
 * fast (5 Hz) and the readers are retried every 2 s.
 *
 * The ST-Link's virtual COM port (115200 8N1) shows a self-test of each
 * reader and every change: which square, the tag's UID, ATQA and SAK.
 */
#include "board.h"
#include "st25r100.h"

extern int console_auto;
void console_poll(void);
void console_init(void);

static void print_reader(int n)
{
    uart_puts("  ");
    uart_puts(SQUARE[n]);
    uart_puts(": id 0x");
    uart_hex8(rd[n].id);
    if (!rd[n].ok) {
        uart_puts(rd[n].id == 0x00 || rd[n].id == 0xFF
                  ? "  NO ANSWER on SPI (check BSS, MISO, power, RESET)\n"
                  : "  not an ST25R100, or the oscillator did not start\n");
        return;
    }
    uart_puts(" (ST25R100 rev ");
    uart_dec(rd[n].id & 7);
    uart_puts(")  osc ok  regc ");
    uart_dec(rd[n].regc);
    uart_puts("  d_res ");
    uart_dec(rd[n].dres);
    if (rd[n].dres) uart_puts(" (reduced: full drive resets this chip)");
    uart_puts(rd[n].irq_seen ? "  IRQ pin ok\n" : "  IRQ pin never went high (polling instead)\n");
}

static int init_all(void)
{
    readers_reset(1);
    delay_ms(2);
    readers_reset(0);
    delay_ms(10);
    int good = 0;
    uart_puts("Reader self-test:\n");
    for (int n = 0; n < N_READERS; n++) {
        /* Start at full drive (d_res 0). If turning the field on resets the
         * chip (its supply dips: B2 on the first test board does this), step
         * the driver resistance up until it survives. */
        int ok = 0;
        for (int d = 0; d < 15; d++) {
            rd[n].dres = (uint8_t)d;
            ok = st_init(n);
            if (!ok || !rd[n].reset_seen) break;
        }
        if (ok && rd[n].reset_seen) ok = 0;
        rd[n].ok = (uint8_t)ok;
        good += ok;
        print_reader(n);
    }
    return good;
}

static void print_tag(int n, const uint8_t *atqa, const uint8_t *uid, int ulen, uint8_t sak)
{
    uart_puts(SQUARE[n]);
    uart_puts(": TAG  uid ");
    if (ulen) {
        for (int i = 0; i < ulen; i++) {
            if (i) uart_putc(':');
            uart_hex8(uid[i]);
        }
    } else {
        uart_puts("(not read)");
    }
    uart_puts("  atqa ");
    uart_hex8(atqa[0]);
    uart_hex8(atqa[1]);
    if (ulen) {
        uart_puts("  sak ");
        uart_hex8(sak);
    }
    uart_puts("\n");
}

int main(void)
{
    board_init();
    console_init();
    uart_puts("\n\nChess board NFC 2x2 test - tag presence (ISO14443A)\n");

    for (int i = 0; i < 3; i++) {
        led(1); delay_ms(120);
        led(0); delay_ms(120);
    }

    int good = init_all();
    uint32_t retry_at = millis() + 2000u;

    uint8_t present[N_READERS] = {0};
    uint8_t last_uid[N_READERS][10];
    uint8_t last_ulen[N_READERS] = {0};

    uint8_t timed_out[N_READERS] = {0};
    uint32_t polls[N_READERS] = {0}, reads[N_READERS] = {0}, brownouts[N_READERS] = {0};
    uint32_t stats_at = millis() + 5000u;

    for (;;) {
        console_poll();
        if (!console_auto) continue;
        if (!good) {                               /* nothing on the bus: fast blink, retry */
            led((millis() / 100u) & 1u);
            if ((int32_t)(millis() - retry_at) >= 0) {
                good = init_all();
                retry_at = millis() + 2000u;
            }
            continue;
        }

        int any = 0;
        for (int n = 0; n < N_READERS; n++) {
            if (!rd[n].ok) continue;

            st_field(n, 1);
            delay_ms(5);                           /* ISO14443 guard time: tag powers up */
            polls[n]++;

            /* Brownout check: a chip that reset while its field was on reads
             * back the default operation register (0) and has no oscillator. */
            uint8_t op = st_read(n, R_OPERATION), d1 = st_read(n, R_DISPLAY1);
            if (!(op & OP_TX_EN) || !(d1 & 0x20)) {
                brownouts[n]++;
                uart_puts(SQUARE[n]);
                uart_puts(": BROWNOUT with field on (op ");
                uart_hex8(op);
                uart_puts(", d1 ");
                uart_hex8(d1);
                uart_puts(", d_res ");
                uart_dec(rd[n].dres);
                uart_puts(")");
                if (rd[n].dres < 15) {
                    rd[n].dres++;
                    uart_puts(", stepping driver down");
                }
                uart_puts("\n");
                st_init(n);
                continue;
            }

            uint8_t atqa[2] = {0, 0}, uid[10], sak = 0;
            int r = iso14443a_wupa(n, atqa);
            /* A collision or a garbled answer still means a tag is there */
            int here = (r == T_OK || r == T_COLLISION || r == T_RX_ERROR);
            int ulen = 0;
            if (here && r == T_OK)
                ulen = iso14443a_read_uid(n, uid, &sak);
            st_field(n, 0);                        /* field off resets the tag for next time */

            if (r == T_TIMEOUT && !timed_out[n]) {       /* reported once, not every round */
                uart_puts(SQUARE[n]);
                uart_puts(": reader timeout (no end of transmit/receive), irq 0x");
                uart_hex8((uint8_t)(rd[n].last_irq >> 16));
                uart_hex8((uint8_t)(rd[n].last_irq >> 8));
                uart_hex8((uint8_t)rd[n].last_irq);
                uart_puts("\n");
            }
            timed_out[n] = (r == T_TIMEOUT);

            int changed = here != present[n];
            if (here && ulen && (ulen != last_ulen[n] ||
                                 __builtin_memcmp(uid, last_uid[n], (unsigned)ulen) != 0))
                changed = 1;
            if (changed) {
                if (here) {
                    print_tag(n, atqa, uid, ulen, sak);
                    if (r != T_OK) uart_puts(r == T_COLLISION ? "    (collision: more than one tag?)\n"
                                                              : "    (answer had errors)\n");
                } else {
                    uart_puts(SQUARE[n]);
                    uart_puts(": no tag\n");
                }
                present[n] = (uint8_t)here;
                if (ulen) {
                    last_ulen[n] = (uint8_t)ulen;
                    for (int i = 0; i < ulen; i++) last_uid[n][i] = uid[i];
                }
            }
            if (!here) last_ulen[n] = 0;
            if (here) reads[n]++;
            any |= here;
        }
        led(any);

        if ((int32_t)(millis() - stats_at) >= 0) {        /* every 5 s */
            stats_at = millis() + 5000u;
            uart_puts("stats:");
            for (int n = 0; n < N_READERS; n++) {
                uart_puts("  ");
                uart_puts(SQUARE[n]);
                uart_puts(" ");
                uart_dec(reads[n]);
                uart_puts("/");
                uart_dec(polls[n]);
                uart_puts(" read, brownouts ");
                uart_dec(brownouts[n]);
                uart_puts(", d_res ");
                uart_dec(rd[n].dres);
                polls[n] = reads[n] = 0;
            }
            uart_puts("\n");
        }
        delay_ms(2);                               /* keeps the last square's field off a moment */
    }
}
