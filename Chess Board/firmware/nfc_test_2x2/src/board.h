/* STM32G070RBT6 registers and the NFC 2x2 test board's pin map.
 *
 * Bare metal: only the few peripherals this test uses, no CMSIS or HAL.
 * Register offsets from RM0454 (STM32G0x0). Pin map from tools/nfc_netlist.py:
 *
 *   PA4   LED (D1, active high, 1k to GND)
 *   PA5   SPI1 SCK    AF0   (SCLK, shared by the 4 readers)
 *   PA6   SPI1 MISO   AF0
 *   PA7   SPI1 MOSI   AF0
 *   PA8   RD_RESET    (all readers, active high: high = held in reset)
 *   PA2   USART2 TX   AF1   (VCP_TX, to the ST-Link's virtual COM port)
 *   PA3   USART2 RX   AF1
 *   PB0, PB1, PB2, PB10   BSS (chip select, active low) of A2, B2, A1, B1
 *   PB3, PB4, PB5, PB6    IRQ (active high) of A2, B2, A1, B1
 */
#ifndef BOARD_H
#define BOARD_H
#include <stdint.h>

#define REG(addr) (*(volatile uint32_t *)(addr))

/* RCC */
#define RCC_BASE      0x40021000u
#define RCC_IOPENR    REG(RCC_BASE + 0x34)
#define RCC_APBENR1   REG(RCC_BASE + 0x3C)
#define RCC_APBENR2   REG(RCC_BASE + 0x40)

/* GPIO */
typedef struct {
    volatile uint32_t MODER, OTYPER, OSPEEDR, PUPDR, IDR, ODR, BSRR, LCKR, AFRL, AFRH, BRR;
} gpio_t;
#define GPIOA ((gpio_t *)0x50000000u)
#define GPIOB ((gpio_t *)0x50000400u)

/* SPI1 */
typedef struct {
    volatile uint32_t CR1, CR2, SR, DR;
} spi_t;
#define SPI1 ((spi_t *)0x40013000u)

/* USART2 */
typedef struct {
    volatile uint32_t CR1, CR2, CR3, BRR, GTPR, RTOR, RQR, ISR, ICR, RDR, TDR, PRESC;
} usart_t;
#define USART2 ((usart_t *)0x40004400u)

/* SysTick */
#define SYST_CSR   REG(0xE000E010u)
#define SYST_RVR   REG(0xE000E014u)
#define SYST_CVR   REG(0xE000E018u)

#define CPU_HZ     16000000u          /* HSI16, the reset default */

/* Pins */
#define LED_PIN    4                  /* PA4 */
#define RESET_PIN  8                  /* PA8 */

#define N_READERS  4
extern const char *const SQUARE[N_READERS];   /* "A2", "B2", "A1", "B1" */
extern const uint8_t BSS_PIN[N_READERS];      /* on GPIOB */
extern const uint8_t IRQ_PIN[N_READERS];      /* on GPIOB */

/* board.c */
void board_init(void);
uint32_t millis(void);
uint32_t micros(void);
void delay_us(uint32_t us);
void delay_ms(uint32_t ms);
void led(int on);
void readers_reset(int hold);
void bss(int n, int selected);
int  irq_pin(int n);
uint8_t spi_xfer(uint8_t b);
void spi_wait_idle(void);

void uart_putc(char c);
void uart_puts(const char *s);
void uart_hex8(uint8_t v);
void uart_dec(uint32_t v);

#endif
