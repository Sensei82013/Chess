#include "nfc.h"
#include "board.h"
#define SA 0xAAu                                    /* 7-bit address 55h, shifted */

static int wait(uint32_t flag)
{
    uint32_t t = millis();
    for (;;) {
        uint32_t s = I2C1_ISR;
        if (s & I2C1_ISR_NACKF) { I2C1_ICR = I2C1_ISR_NACKF; return 0; }
        if (s & flag) return 1;
        if (millis() - t > 5) return 0;             /* bus stuck */
    }
}

static void on(void)
{
    I2C1_CR1 = 0;
    I2C1_TIMINGR = 0x10320309;                      /* 400 kHz from 16 MHz (RM0444's table) */
    I2C1_CR1 = I2C1_CR1_PE;
}

static int end(int ok)
{
    if (ok) ok = wait(I2C1_ISR_STOPF);
    I2C1_ICR = I2C1_ISR_STOPF | I2C1_ISR_NACKF;
    I2C1_CR1 = 0;                                   /* also clears a stuck transfer */
    return ok;
}

static int put(const uint8_t *p, int n)
{
    on();
    I2C1_CR2 = SA | (uint32_t)n << I2C1_CR2_NBYTES | I2C1_CR2_AUTOEND | I2C1_CR2_START;
    int ok = 1;
    for (int i = 0; ok && i < n; i++) if ((ok = wait(I2C1_ISR_TXIS)) != 0) I2C1_TXDR = p[i];
    return end(ok);
}

static int get(uint8_t *p, int n)
{
    on();
    I2C1_CR2 = SA | (uint32_t)n << I2C1_CR2_NBYTES | I2C1_CR2_RD_WRN | I2C1_CR2_AUTOEND | I2C1_CR2_START;
    int ok = 1;
    for (int i = 0; ok && i < n; i++) if ((ok = wait(I2C1_ISR_RXNE)) != 0) p[i] = (uint8_t)I2C1_RXDR;
    return end(ok);
}

int nfc_read(uint8_t block, uint8_t *b)
{
    for (int i = 0; i < 4; i++) {
        if (put(&block, 1) && get(b, 16)) return 1;
        delay_ms(2);
    }
    return 0;
}

int nfc_write(uint8_t block, const uint8_t *b)
{
    uint8_t w[17];
    if (block == 0) return 0;                       /* block 0 holds the tag's address and lock bits: never written */
    w[0] = block;
    for (int i = 0; i < 16; i++) w[i + 1] = b[i];
    for (int i = 0; i < 10; i++) {
        if (put(w, 17)) { delay_ms(6); return 1; }  /* storing takes ~4 ms and must not be disturbed */
        delay_ms(5);
    }
    return 0;
}

void nfc_release(void)
{
    static const uint8_t w[4] = {0xFE, 0x06, 0x40, 0x00};     /* session register NS_REG: clear I2C_LOCKED */
    put(w, 4);
}
