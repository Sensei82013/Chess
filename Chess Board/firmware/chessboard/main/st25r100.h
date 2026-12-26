/* ST25R100 NFC reader driver, one reader per square, ported from the 2x2 test
 * board firmware (../nfc_test_2x2). Readers are addressed by square 0..63.
 * Addresses and bits from DS14139 rev 5 (Chess Board/datasheets/).
 * The IRQ lines are not wired on the tiles: status is polled over SPI. */
#ifndef ST25R100_H
#define ST25R100_H
#include <stdbool.h>
#include <stdint.h>
#include "tracker.h"

#define R_OPERATION     0x00
#define R_DRIVER        0x03
#define R_RX_ANALOG2    0x07    /* afe_gain_rw<7:4>, afe_gain_td<3:0> (gain for I/Q measurements) */
#define R_CORR5         0x0D    /* dec_f<2:0> */
#define R_DISPLAY1      0x0F    /* i_lim, agd_ok, osc_ok, regc<4:0> */
#define R_PROTOCOL      0x12
#define R_PROTO_TX1     0x13    /* tx_crc (5) */
#define R_PROTO_RX1     0x16    /* rx_crc (2) */
#define R_MRT_SQT_CFG   0x1B
#define R_MRT           0x1C
#define R_NRT_GPT_CFG   0x1E
#define R_NRT1          0x1F
#define R_NRT2          0x20
#define R_TX_FRAME1     0x34
#define R_TX_FRAME2     0x35
#define R_FIFO_STATUS1  0x36
#define R_IRQ_STATUS1   0x3C
#define R_IC_IDENTITY   0x3F

/* How hard a reader drives its antenna and how much it amplifies the answer. */
typedef struct {
    uint8_t dres;        /* driver resistance d_res<3:0>: 0 = full drive, 14 = weakest */
    uint8_t gain;        /* receiver start gain afe_gain_rw<3:0>: 46 dB - 3 dB each */
} tune_t;

/* For a reader that hasn't been calibrated: every square of Tile 1 read every time
 * here (2026-12-25), and nothing draws much. Full drive is no place to start: on
 * d1 it pulled the whole board's supply down. */
#define TUNE_DEFAULT ((tune_t){.dres = 11, .gain = 4})

typedef struct {
    bool ok;             /* answered, started, and survives its own field */
    uint8_t id;          /* IC identity register */
    uint8_t regc;        /* regulator setting after adjust */
    bool calibrated;     /* home was measured with a tag on the square, and is saved */
    tune_t home;         /* where it starts: its calibration, or TUNE_DEFAULT */
    tune_t tune;         /* where it runs now: home, or weaker if the chip reset there */
    uint32_t polls, tags, errors, brownouts;
    uint32_t noise;                     /* answers no tag sends: not counted as errors */
    uint32_t resets;     /* woke from power-down with its settings gone */
} reader_t;

extern reader_t readers[SQUARE_COUNT];

uint8_t st_read(int sq, uint8_t reg);
void st_write(int sq, uint8_t reg, uint8_t value);

/* Full start-up at its home setting: identity, defaults, oscillator, regulator
 * adjust, settings. Steps the drive down if the field resets the chip. Leaves it
 * powered down. */
bool st_bring_up(int sq);
/* n reads at one setting, each a full field-on, read, field-off cycle as the
 * scanner does it. Leaves the reader at that setting, powered down. */
typedef struct {
    uint16_t n, tag, none, noise, error;
    uint16_t dead;                      /* the chip reset or didn't start */
    uint16_t spi;                       /* identity reads that came back wrong with the field on, of 8 per read */
    uint16_t limit;                     /* times the driver supply was at its current limit */
    uint8_t regc;                       /* driver supply after adjust: 2.62 V + 80 mV each */
} trial_t;
void st_trial(int sq, tune_t tune, int n, int settle_ms, trial_t *out);
void st_iq_sweep(int sq);              /* console: I/Q of the own field at each d_res */

void st_wake(int sq);               /* start the oscillator (allow ~1 ms) */
bool st_ready(int sq);              /* waits for the oscillator, checks the settings */
void st_field(int sq, bool on);
void st_sleep(int sq);              /* power-down */
/* Field on and settled for 5 ms: true if the chip is still alive. If it reset
 * itself, steps its drive down and re-initialises it. */
bool st_field_survived(int sq);

/* With the field on: looks for an ISO14443A tag (WUPA, anticollision, select). */
read_t st_poll_tag(int sq, tag_uid_t *uid);

#endif
