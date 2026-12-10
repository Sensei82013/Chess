/* Serial console for tuning the readers live (ST-Link VCP, 115200).
 * One command per line; numbers are hex except the reader number n (0..3 =
 * A2, B2, A1, B1). Every reply ends with a line "OK" or "ERR".
 *
 *   a 0|1            auto poll loop off / on (LED follows it)
 *   i n              re-initialise reader n
 *   d n              dump registers 00..3B
 *   r n RR           read register      w n RR VV   write register
 *   c n CC           direct command
 *   f n 0|1          field off / on
 *   D n V            set reader n's driver resistance d_res (0 strongest..F) and re-init
 *   p n [k] [g]      probe: field on, g ms guard (default 5), k x WUPA, full status
 *   q n              I/Q and RF-level measurement with the field on
 */
#include "board.h"
#include "st25r100.h"

int console_auto = 1;

static char line[64];
static int llen;

/* Received bytes go into a ring buffer from the USART2 interrupt, so nothing
 * is lost while the poll loop is busy. */
static volatile uint8_t rxbuf[256];
static volatile uint8_t rx_head, rx_tail;

void USART2_IRQHandler(void)
{
    if (USART2->ISR & (1u << 3)) USART2->ICR = 1u << 3;      /* clear overrun */
    while (USART2->ISR & (1u << 5))
        rxbuf[rx_head++] = (uint8_t)USART2->RDR;
}

void console_init(void)
{
    USART2->CR1 |= 1u << 5;                                   /* RXNEIE */
    REG(0xE000E100u) = 1u << 28;                              /* NVIC: USART2 = IRQ 28 */
}

static int uart_getc(void)
{
    if (rx_tail == rx_head) return -1;
    return rxbuf[rx_tail++];
}

static int parse_hex(const char **s, uint32_t *v)
{
    while (**s == ' ') (*s)++;
    int digits = 0;
    *v = 0;
    for (;;) {
        char c = **s;
        int d;
        if (c >= '0' && c <= '9') d = c - '0';
        else if (c >= 'a' && c <= 'f') d = c - 'a' + 10;
        else if (c >= 'A' && c <= 'F') d = c - 'A' + 10;
        else break;
        *v = (*v << 4) | (uint32_t)d;
        (*s)++;
        digits++;
    }
    return digits > 0;
}

static void kv(const char *k, uint8_t v)
{
    uart_puts(k);
    uart_puts("=");
    uart_hex8(v);
    uart_puts(" ");
}

static void print_irq(uint32_t irq)
{
    uart_puts("irq=");
    uart_hex8((uint8_t)(irq >> 16));
    uart_hex8((uint8_t)(irq >> 8));
    uart_hex8((uint8_t)irq);
    uart_puts(" ");
}

static void probe(int n, int k, int guard_ms)
{
    st_field(n, 1);
    delay_ms((uint32_t)guard_ms);
    for (int j = 0; j < k; j++) {
        uint8_t cmd = 0x52, rx[8];
        int len;
        int r = st_transceive(n, &cmd, 0, 7, 0, 0, rx, sizeof rx, &len);
        uint8_t fs2 = st_read(n, R_FIFO_STATUS2);
        static const char *const names[] = {"OK", "NORESP", "RXERR", "COLL", "TIMEOUT"};
        uart_puts("res=");
        uart_puts(names[r]);
        uart_puts(" ");
        print_irq(rd[n].last_irq);
        kv("st", st_read(n, R_STATUS));
        kv("d1", st_read(n, R_DISPLAY1));
        kv("gain", st_read(n, 0x10));
        kv("fs2", fs2);
        uart_puts("rx=");
        for (int i = 0; i < len; i++) uart_hex8(rx[i]);
        uart_puts("\n");
        delay_ms(1);
    }
    st_field(n, 0);
}

static int8_t s8(uint8_t v) { return (int8_t)v; }

static void print_s8(const char *k, uint8_t v)
{
    uart_puts(k);
    uart_puts("=");
    int x = s8(v);
    if (x < 0) { uart_putc('-'); x = -x; }
    uart_dec((uint32_t)x);
    uart_puts(" ");
}

static void iq(int n)
{
    st_cmd(n, 0x76);                       /* clear WU calibration */
    delay_us(100);
    st_field(n, 1);
    delay_ms(2);
    st_cmd(n, 0x7A);                       /* I/Q measurement */
    uint32_t a = irq_wait(n, I_DCT, 10000);
    uint8_t i_adc = st_read(n, 0x2C), q_adc = st_read(n, 0x31);
    st_cmd(n, 0x7C);                       /* sense RF */
    uint32_t b = irq_wait(n, I_DCT, 10000);
    uint8_t rf = st_read(n, 0x23);
    st_field(n, 0);
    print_s8("i", i_adc);
    print_s8("q", q_adc);
    uart_puts("rf=");
    uart_dec(rf & 0x7F);
    uart_puts(a && b ? "\n" : " (no I_dct)\n");
}

static int run(const char *s)
{
    char op = *s++;
    uint32_t n = 0, x = 0, y = 0;
    if (op == 'a') {
        if (!parse_hex(&s, &x)) return 0;
        console_auto = (int)x;
        return 1;
    }
    if (!parse_hex(&s, &n) || n >= N_READERS) return 0;
    switch (op) {
    case 'D':                              /* D n v: set the reader's d_res and re-init */
        if (!parse_hex(&s, &x)) return 0;
        rd[n].dres = (uint8_t)(x & 15);
        /* fall through */
    case 'i':
        st_init((int)n);
        if (rd[n].reset_seen) uart_puts("(chip reset during field-on) ");
        uart_puts(rd[n].ok ? "init ok regc=" : "init FAILED regc=");
        uart_dec(rd[n].regc);
        uart_puts("\n");
        return 1;
    case 'd':
        for (int r = 0; r < 0x3C; r++) {
            if ((r & 15) == 0) { uart_hex8((uint8_t)r); uart_puts(":"); }
            uart_puts(" ");
            uart_hex8(st_read((int)n, (uint8_t)r));
            if ((r & 15) == 15) uart_puts("\n");
        }
        uart_puts("\n");
        return 1;
    case 'r':
        if (!parse_hex(&s, &x)) return 0;
        uart_hex8(st_read((int)n, (uint8_t)x));
        uart_puts("\n");
        return 1;
    case 'w':
        if (!parse_hex(&s, &x) || !parse_hex(&s, &y)) return 0;
        st_write((int)n, (uint8_t)x, (uint8_t)y);
        return 1;
    case 'c':
        if (!parse_hex(&s, &x)) return 0;
        st_cmd((int)n, (uint8_t)x);
        return 1;
    case 'f':
        if (!parse_hex(&s, &x)) return 0;
        st_field((int)n, (int)x);
        return 1;
    case 'p':
        if (!parse_hex(&s, &x)) x = 1;
        if (!parse_hex(&s, &y)) y = 5;
        probe((int)n, (int)x, (int)y);
        return 1;
    case 'q':
        iq((int)n);
        return 1;
    }
    return 0;
}

void console_poll(void)
{
    int c;
    while ((c = uart_getc()) >= 0) {
        if (c == '\r' || c == '\n') {
            if (llen) {
                line[llen] = 0;
                uart_puts(run(line) ? "OK\n" : "ERR\n");
                llen = 0;
            }
        } else if (llen < (int)sizeof line - 1) {
            line[llen++] = (char)c;
        }
    }
}
