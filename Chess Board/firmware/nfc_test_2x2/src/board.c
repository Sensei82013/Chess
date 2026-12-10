/* Clocks, GPIO, SPI1, USART2 and SysTick for the NFC 2x2 test board. */
#include "board.h"

const char *const SQUARE[N_READERS] = {"A2", "B2", "A1", "B1"};
const uint8_t BSS_PIN[N_READERS] = {0, 1, 2, 10};
const uint8_t IRQ_PIN[N_READERS] = {3, 4, 5, 6};

static volatile uint32_t ms_ticks;

void SysTick_Handler(void) { ms_ticks++; }

uint32_t millis(void) { return ms_ticks; }

uint32_t micros(void)
{
    uint32_t ms, val;
    do {
        ms = ms_ticks;
        val = SYST_CVR;
    } while (ms != ms_ticks);          /* a tick landed between the two reads */
    return ms * 1000u + ((CPU_HZ / 1000u - 1u) - val) / (CPU_HZ / 1000000u);
}

void delay_us(uint32_t us)
{
    uint32_t t0 = micros();
    while ((uint32_t)(micros() - t0) < us) { }
}

void delay_ms(uint32_t ms) { delay_us(ms * 1000u); }

static void pin_mode(gpio_t *g, int pin, uint32_t mode)       /* 0 in, 1 out, 2 AF */
{
    g->MODER = (g->MODER & ~(3u << (2 * pin))) | (mode << (2 * pin));
}

static void pin_af(gpio_t *g, int pin, uint32_t af)
{
    volatile uint32_t *r = pin < 8 ? &g->AFRL : &g->AFRH;
    int s = 4 * (pin & 7);
    *r = (*r & ~(0xFu << s)) | (af << s);
    pin_mode(g, pin, 2);
}

static void pin_pull(gpio_t *g, int pin, uint32_t pull)       /* 0 none, 1 up, 2 down */
{
    g->PUPDR = (g->PUPDR & ~(3u << (2 * pin))) | (pull << (2 * pin));
}

static void pin_speed(gpio_t *g, int pin, uint32_t s)
{
    g->OSPEEDR = (g->OSPEEDR & ~(3u << (2 * pin))) | (s << (2 * pin));
}

void board_init(void)
{
    RCC_IOPENR |= (1u << 0) | (1u << 1);            /* GPIOA, GPIOB */
    RCC_APBENR2 |= (1u << 12);                      /* SPI1 */
    RCC_APBENR1 |= (1u << 17);                      /* USART2 */
    (void)RCC_APBENR1;

    /* SysTick: 1 ms */
    SYST_RVR = CPU_HZ / 1000u - 1u;
    SYST_CVR = 0;
    SYST_CSR = 7;                                    /* processor clock, interrupt, enable */

    /* LED off */
    GPIOA->BRR = 1u << LED_PIN;
    pin_mode(GPIOA, LED_PIN, 1);

    /* Readers held in reset until reader code releases them */
    GPIOA->BSRR = 1u << RESET_PIN;
    pin_mode(GPIOA, RESET_PIN, 1);

    /* Chip selects high (deselected) before they become outputs; IRQs in with pull-down */
    for (int n = 0; n < N_READERS; n++) {
        GPIOB->BSRR = 1u << BSS_PIN[n];
        pin_mode(GPIOB, BSS_PIN[n], 1);
        pin_mode(GPIOB, IRQ_PIN[n], 0);
        pin_pull(GPIOB, IRQ_PIN[n], 2);
    }

    /* SPI1 on PA5/6/7, AF0. MISO pulled down so an empty bus reads 0x00 */
    pin_af(GPIOA, 5, 0);
    pin_af(GPIOA, 6, 0);
    pin_af(GPIOA, 7, 0);
    pin_speed(GPIOA, 5, 1);
    pin_speed(GPIOA, 7, 1);
    pin_pull(GPIOA, 6, 2);
    /* Master, mode 1 (CPOL 0, CPHA 1: ST25R100 samples MOSI on the falling edge),
     * 16 MHz / 8 = 2 MHz (chip allows 6), software NSS, MSB first. */
    SPI1->CR1 = (1u << 9) | (1u << 8) | (2u << 3) | (1u << 2) | (1u << 0);
    SPI1->CR2 = (1u << 12) | (7u << 8);             /* FRXTH, 8-bit frames */
    SPI1->CR1 |= 1u << 6;                           /* SPE */

    /* USART2 on PA2/PA3, AF1, 115200 8N1 */
    pin_af(GPIOA, 2, 1);
    pin_af(GPIOA, 3, 1);
    pin_pull(GPIOA, 3, 1);
    USART2->BRR = (CPU_HZ + 57600u) / 115200u;
    USART2->CR1 = (1u << 3) | (1u << 2) | (1u << 0);   /* TE, RE, UE */
}

void led(int on)
{
    if (on) GPIOA->BSRR = 1u << LED_PIN;
    else    GPIOA->BRR = 1u << LED_PIN;
}

void readers_reset(int hold)
{
    if (hold) GPIOA->BSRR = 1u << RESET_PIN;
    else      GPIOA->BRR = 1u << RESET_PIN;
}

void bss(int n, int selected)
{
    if (selected) GPIOB->BRR = 1u << BSS_PIN[n];
    else          GPIOB->BSRR = 1u << BSS_PIN[n];
}

int irq_pin(int n) { return (GPIOB->IDR >> IRQ_PIN[n]) & 1u; }

uint8_t spi_xfer(uint8_t b)
{
    while (!(SPI1->SR & (1u << 1))) { }              /* TXE */
    *(volatile uint8_t *)&SPI1->DR = b;              /* 8-bit access: no data packing */
    while (!(SPI1->SR & (1u << 0))) { }              /* RXNE */
    return *(volatile uint8_t *)&SPI1->DR;
}

void spi_wait_idle(void)
{
    while (SPI1->SR & (1u << 7)) { }                 /* BSY */
}

void uart_putc(char c)
{
    while (!(USART2->ISR & (1u << 7))) { }           /* TXE */
    USART2->TDR = (uint8_t)c;
}

void uart_puts(const char *s)
{
    while (*s) {
        if (*s == '\n') uart_putc('\r');
        uart_putc(*s++);
    }
}

void uart_hex8(uint8_t v)
{
    static const char h[] = "0123456789ABCDEF";
    uart_putc(h[v >> 4]);
    uart_putc(h[v & 15]);
}

void uart_dec(uint32_t v)
{
    char b[11];
    int i = 0;
    do { b[i++] = (char)('0' + v % 10u); v /= 10u; } while (v);
    while (i) uart_putc(b[--i]);
}
