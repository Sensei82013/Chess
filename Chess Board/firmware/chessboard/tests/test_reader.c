/* The reader driver and calibration against 64 simulated ST25R100s, mostly to prove
 * the drive limit: whatever asks, no field comes on (or stays on) stronger than its
 * square allows. The chip model: registers, a reset to defaults (d_res 0 = full
 * drive), a chip that browns out, a bus nobody drives, and a tag to read. */
#include <stdio.h>
#include <string.h>
#include "bus.h"
#include "calibrate.h"
#include "st25r100.h"

#define TX_EN 0x20
#define EN    0x02

static int checks, failures;
#define CHECK(x) do { checks++; if (!(x)) { failures++; printf("%s:%d: %s\n", __FILE__, __LINE__, #x); } } while (0)

typedef struct {
    uint8_t reg[0x40], fifo[32], n;
    uint32_t irq;
    bool tag;               /* a tag lies on it */
    int resets_below;       /* its supply dips and it resets with the field on at a stronger d_res */
    bool silent;            /* hears but doesn't answer: every read is FF */
    bool stuck_driver;      /* writes to the driver register get lost */
    int hardest;            /* the strongest d_res its field was ever on at; 99 = never on */
    int fields;             /* times the field came on */
} chip_t;
static chip_t chip[SQUARE_COUNT];
static int selected = -1;
static int64_t now;

int64_t esp_timer_get_time(void) { return now += 5; }
void esp_rom_delay_us(uint32_t us) { now += us; }
void vTaskDelay(int ticks) { now += 1000LL * ticks; }

static void defaults(chip_t *c)
{
    memset(c->reg, 0, sizeof c->reg);       /* d_res 0, field off */
    c->reg[R_CORR5] = 0x03;
    c->reg[R_IC_IDENTITY] = 0xA8;
    c->n = 0;
}

static void fresh(void)
{
    for (int s = 0; s < SQUARE_COUNT; s++) {
        chip[s] = (chip_t){.hardest = 99};
        defaults(&chip[s]);
        readers[s] = (reader_t){.limit = DRIVE_LIMIT, .home = TUNE_DEFAULT, .tune = TUNE_DEFAULT};
    }
}

/* Called after every write: the model's ammeter. */
static void look(chip_t *c, bool was_on)
{
    bool on = c->reg[R_OPERATION] & TX_EN;
    if (!on) return;
    int d = c->reg[R_DRIVER] & 0x0F;
    if (d < c->hardest) c->hardest = d;
    c->fields += !was_on;
    if (d < c->resets_below) defaults(c);
}

static void transmit(chip_t *c)
{
    static const uint8_t UID[5] = {0x04, 0x11, 0x22, 0x33, 0x04 ^ 0x11 ^ 0x22 ^ 0x33};
    uint8_t cmd = c->fifo[0], cmd2 = c->fifo[1];
    c->n = 0;
    c->irq = 1u << 1;                                               /* TXE */
    if (!(c->reg[R_OPERATION] & TX_EN) || !c->tag) { c->irq |= 1u << 14; return; }      /* NRE */
    if (cmd == 0x52) { c->fifo[0] = 0x04; c->fifo[1] = 0x00; c->n = 2; }                /* ATQA */
    else if (cmd2 == 0x20) { memcpy(c->fifo, UID, 5); c->n = 5; }
    else { c->fifo[0] = 0x08; c->n = 1; }                                               /* SAK */
    c->irq |= 1u << 3;                                              /* RXE */
}

bool bus_select(int tile, int code) { selected = TILE_MAP[tile].square_of_code[code]; return true; }

bool bus_reader_xfer(const uint8_t *tx, uint8_t *rx, size_t len)
{
    chip_t *c = &chip[selected];
    if (rx) memset(rx, c->silent ? 0xFF : 0, len);
    if (c->silent && tx[0] & 0x80) return true;
    bool was_on = c->reg[R_OPERATION] & TX_EN;
    if (tx[0] == 0x5F) {
        memcpy(c->fifo, tx + 1, c->n = (uint8_t)(len - 1));
    } else if (tx[0] == 0xDF) {
        memcpy(rx + 1, c->fifo, len - 1);
    } else if ((tx[0] & 0xE0) == 0x60) {                            /* direct commands */
        if (tx[0] == 0x60) defaults(c);
        if (tx[0] == 0x62) c->irq = 0;
        if (tx[0] == 0x6A) transmit(c);
        if (tx[0] == 0x68 || tx[0] == 0x7A) c->irq |= 1u << 20;     /* DCT */
    } else if (tx[0] & 0x80) {
        for (size_t i = 1; i < len; i++) {
            int r = (tx[0] & 0x7F) + (int)i - 1;
            uint8_t v = r < 0x40 ? c->reg[r] : 0;
            if (r == R_DISPLAY1 && (c->reg[R_OPERATION] & EN)) v |= 0x20;               /* osc_ok */
            if (r == R_FIFO_STATUS1) v = c->n;
            if (r >= R_IRQ_STATUS1 && r < R_IRQ_STATUS1 + 3) {
                v = (uint8_t)(c->irq >> (8 * (r - R_IRQ_STATUS1)));
                c->irq &= ~(0xFFu << (8 * (r - R_IRQ_STATUS1)));
            }
            rx[i] = v;
        }
    } else {
        for (size_t i = 1; i < len; i++) {
            int r = tx[0] + (int)i - 1;
            if (r < 0x40 && !(r == R_DRIVER && c->stuck_driver)) c->reg[r] = tx[i];
        }
        look(c, was_on);
    }
    return true;
}

/* One turn of the scanner (scanner.c, poll_group) */
static read_t scan(int sq)
{
    tag_uid_t uid;
    read_t r = READ_FAULT;
    st_wake(sq);
    vTaskDelay(2);
    if (!st_ready(sq)) return r;
    st_field(sq, true);
    vTaskDelay(6);
    if (st_field_survived(sq)) {
        r = st_poll_tag(sq, &uid);
        st_field(sq, false);
        st_sleep(sq);
    }
    return r;
}

static void test_new_board(void)
{
    CHECK(readers[0].limit == DRIVE_LIMIT && readers[SQUARE_COUNT - 1].limit == DRIVE_LIMIT);  /* before anything loads */
    fresh();
    for (int s = 0; s < SQUARE_COUNT; s++) {
        chip[s].tag = s % 2;
        CHECK(st_bring_up(s));
        CHECK(scan(s) == (s % 2 ? READ_TAG : READ_NONE));
        CHECK(chip[s].fields > 0 && chip[s].hardest == TUNE_DEFAULT.dres);
    }
}

static void test_saved_too_strong(void)
{
    fresh();
    for (int d = 0; d < 15; d++) {
        readers[d].home = readers[d].tune = (tune_t){(uint8_t)d, 4};        /* as store_load_tuning leaves it */
        chip[d].tag = true;
        CHECK(st_bring_up(d));
        CHECK(scan(d) == READ_TAG);
        CHECK(chip[d].hardest == (d < 9 ? 9 : d));
        CHECK(readers[d].tune.dres == (d < 9 ? 9 : d) && !readers[d].brownouts && !readers[d].resets);
        CHECK(readers[d].home.dres == d);                                   /* kept for when the limit goes */
    }
    readers[4].limit = 0;
    CHECK(st_bring_up(4) && readers[4].tune.dres == 4 && chip[4].hardest == 4);
}

static void test_reset_chip(void)
{
    /* a chip that has just reset is at full drive; the field is asked for without a look */
    fresh();
    st_wake(0);
    st_field(0, true);
    CHECK(chip[0].fields == 1 && chip[0].hardest == TUNE_DEFAULT.dres);
    /* resets between turns */
    fresh();
    chip[0].tag = true;
    st_bring_up(0);
    for (int i = 0; i < 10; i++) {
        defaults(&chip[0]);
        CHECK(scan(0) == READ_TAG);
    }
    CHECK(chip[0].hardest == TUNE_DEFAULT.dres);
    /* one that browns out goes weaker, never stronger, and starts over at the same place */
    fresh();
    chip[0].resets_below = 13;
    CHECK(st_bring_up(0) && readers[0].tune.dres == 13);
    chip[0].resets_below = 99;
    for (int i = 0; i < 3; i++) CHECK(!st_bring_up(0));
    CHECK(readers[0].tune.dres == TUNE_DEFAULT.dres && chip[0].hardest == TUNE_DEFAULT.dres);
}

static void test_no_proof_no_field(void)
{
    fresh();
    chip[0].stuck_driver = true;
    st_bring_up(0);
    st_wake(0);
    st_field(0, true);
    CHECK(chip[0].fields == 0);
    /* one that can't answer: FF is not a d_res */
    fresh();
    chip[1].silent = true;
    st_field(1, true);
    CHECK(!st_bring_up(1));
    CHECK(chip[1].fields == 0);
    chip[1].silent = false;
    st_wake(1);
    st_field(1, true);
    CHECK(chip[1].fields == 1 && chip[1].hardest == TUNE_DEFAULT.dres);
}

static void test_console(void)
{
    for (int limit = 0; limit <= 9; limit += 9) {
        fresh();
        readers[0].limit = (uint8_t)limit;
        chip[0].tag = true;
        st_bring_up(0);
        st_iq_sweep(0);                                         /* iq */
        CHECK(chip[0].hardest == limit);
        CHECK(!(chip[0].reg[R_OPERATION] & TX_EN));
        chip[0].hardest = 99;
        trial_t t;
        st_trial(0, (tune_t){0, 4}, 5, 6, &t);                  /* trial */
        CHECK(t.tag == 5 && chip[0].hardest == limit);
        chip[0].hardest = 99;
        st_wake(0);
        st_field(0, true);
        for (int v = 0; v < 256; v++) st_write(0, R_DRIVER, (uint8_t)v);        /* reg, field on */
        CHECK(chip[0].hardest == limit);
    }
}

static void test_calibrate(void)
{
    calibration_t c;
    fresh();
    chip[0].tag = true;
    CHECK(calibrate_square(0, &c));
    CHECK(c.d_lo == 9 && c.d_hi == 14 && c.tune.dres == 11 && chip[0].hardest == 9);
    fresh();                                                    /* no limit: as before */
    readers[0].limit = 0;
    chip[0].tag = true;
    CHECK(calibrate_square(0, &c));
    CHECK(c.d_lo == CAL_STRONGEST && c.d_hi == 14 && c.tune.dres == 9 && chip[0].hardest == CAL_STRONGEST);
    fresh();                                                    /* no tag: nothing changes */
    CHECK(!calibrate_square(0, &c) && readers[0].home.dres == TUNE_DEFAULT.dres && chip[0].hardest == 9);
}

int main(void)
{
    test_new_board();
    test_saved_too_strong();
    test_reset_chip();
    test_no_proof_no_field();
    test_console();
    test_calibrate();
    printf("reader driver: %d checks, %d failures\n", checks, failures);
    return failures != 0;
}
