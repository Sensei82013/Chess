/* ST25R100 NFC reader: registers, commands and a small ISO14443A driver.
 * Addresses and bits from DS14139 rev 5 (Chess Board/datasheets/). */
#ifndef ST25R100_H
#define ST25R100_H
#include <stdint.h>

/* Registers */
#define R_OPERATION     0x00
#define R_GENERAL       0x01
#define R_REGULATOR     0x02
#define R_DRIVER        0x03
#define R_CORR5         0x0D    /* dis_soft_sq (5), dec_f<2:0> */
#define R_DISPLAY1      0x0F    /* i_lim, agd_ok, osc_ok, regc<4:0> */
#define R_STATUS        0x11
#define R_PROTOCOL      0x12    /* om<3:0> = 1: ISO14443A (default) */
#define R_PROTO_TX1     0x13    /* a_tx_par (6), tx_crc (5), tr_am (4) */
#define R_PROTO_RX1     0x16    /* a_rx_par (3), rx_crc (2), antcl (0) */
#define R_MRT_SQT_CFG   0x1B    /* mrt_step<1:0> in bits 5:4 */
#define R_MRT           0x1C
#define R_NRT_GPT_CFG   0x1E
#define R_NRT1          0x1F
#define R_NRT2          0x20
#define R_TX_FRAME1     0x34
#define R_TX_FRAME2     0x35
#define R_FIFO_STATUS1  0x36
#define R_FIFO_STATUS2  0x37
#define R_COLLISION     0x38
#define R_IRQ_STATUS1   0x3C
#define R_IC_IDENTITY   0x3F    /* ic_type<4:0> = 10101b, ic_rev<2:0> */

/* Operation register bits */
#define OP_TX_EN  0x20
#define OP_RX_EN  0x10
#define OP_AM_EN  0x08
#define OP_EN     0x02

/* Direct commands */
#define CMD_SET_DEFAULT     0x60
#define CMD_STOP            0x62
#define CMD_CLEAR_FIFO      0x64
#define CMD_CLEAR_RX_GAIN   0x66
#define CMD_ADJUST_REGS     0x68
#define CMD_TRANSMIT        0x6A

/* IRQ bits as one 24-bit word: status1 | status2 << 8 | status3 << 16 */
#define I_COL   (1u << 6)
#define I_RXE   (1u << 3)
#define I_RXS   (1u << 2)
#define I_TXE   (1u << 1)
#define I_NRE   (1u << 14)
#define I_CRC   (1u << 11)
#define I_PAR   (1u << 10)
#define I_HFE   (1u << 9)
#define I_SFE   (1u << 8)
#define I_DCT   (1u << 20)
#define I_OSC   (1u << 16)
#define I_ERRS  (I_CRC | I_PAR | I_HFE | I_SFE)

/* Transceive results */
enum { T_OK = 0, T_NO_RESPONSE, T_RX_ERROR, T_COLLISION, T_TIMEOUT };

typedef struct {
    uint8_t ok;          /* passed the identity check and started */
    uint8_t id;          /* IC identity register */
    uint8_t regc;        /* regulator setting after adjust */
    uint8_t irq_seen;    /* the IRQ pin has gone high at least once */
    uint8_t dres;        /* RFO driver resistance d_res<3:0> used for this reader */
    uint8_t reset_seen;  /* the chip reset itself during init (supply dip) */
    uint32_t last_irq;   /* IRQ bits seen in the last transceive */
} reader_t;

extern reader_t rd[];

uint8_t st_read(int n, uint8_t reg);
void st_write(int n, uint8_t reg, uint8_t v);
void st_cmd(int n, uint8_t cmd);
void st_read_burst(int n, uint8_t reg, uint8_t *d, int len);
uint32_t irq_wait(int n, uint32_t mask, uint32_t timeout_us);

int  st_init(int n);                    /* 1 = reader answered and started */
void st_field(int n, int on);
int  st_transceive(int n, const uint8_t *tx, int nbytes, int nbits, int tx_crc, int rx_crc,
                   uint8_t *rx, int rxmax, int *rxlen);

/* ISO14443A */
int iso14443a_wupa(int n, uint8_t atqa[2]);
int iso14443a_read_uid(int n, uint8_t uid[10], uint8_t *sak);   /* returns UID length, 0 on failure */

#endif
