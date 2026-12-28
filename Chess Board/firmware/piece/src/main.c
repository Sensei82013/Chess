/* Self-moving chess piece: sleep until a reader's field, look in the tag for a command, do it, report. */
#include "board.h"
#include "cmd.h"
#include "motion.h"
#include "nfc.h"

static config_t cfg;
static status_t st;
static motion_t mot;
static int32_t at_l, at_r;                          /* where the two rotors are, in u */
static volatile int moving;

static void blink(int n, int ms) { while (n--) { led(1); delay_ms((uint32_t)ms); led(0); delay_ms((uint32_t)ms); } }

static void report(void)
{
    uint8_t b[16];
    st.mv = vcap_mv();
    status_pack(&st, b);
    tag_power(1); nfc_write(BLK_STATUS, b); nfc_release(); tag_power(0);
}

static void step(void)
{
    int more = motion_tick(&mot);
    coil(0, cfg.flags & 1 ? -(at_l + mot.l) : at_l + mot.l, cfg.power);
    coil(1, cfg.flags & 2 ? at_r + mot.r : -(at_r + mot.r), cfg.power);       /* the right motor faces the other way */
    if (!more) moving = 0;
}

/* drives the legs; the motors stay powered between them so nothing slips */
static int drive(const cmd_t *c)
{
    int ok = 1;
    drive_power(1);
    line_read(&st.line_f, &st.line_b);
    st.min_mv = vcap_mv();
    for (int i = 0; ok && i < c->n; i++) {
        int32_t l, r;
        leg_to_u(&c->leg[i], &cfg, &l, &r);
        motion_begin(&mot, l, r, c->speed ? c->speed : cfg.speed, cfg.accel * 10u, &cfg);
        moving = 1; tick_start(step);
        while (moving) {
            delay_ms(20); watchdog();
            uint16_t mv = vcap_mv();
            if (mv < st.min_mv) st.min_mv = mv;
            if (mv < cfg.stop_mv) { ok = 0; break; }                          /* nearly empty: stop where it stands */
        }
        tick_stop();
        at_l += mot.l; at_r += mot.r;
        if (ok) { st.legs++; delay_ms(40); }                                  /* let the wobble die down */
    }
    if (ok) line_read(&st.line_f, &st.line_b);
    drive_power(0);
    return ok;
}

static int selftest(void)
{
    static const cmd_t wiggle = {0, OP_PATH, 4, 30, 0, {{0, 50}, {0, -50}, {1, 150}, {1, -150}}};
    blink(3, 80);
    int ok = drive(&wiggle);
    blink(ok ? 1 : 6, ok ? 600 : 80);
    return ok;
}

static void run(const cmd_t *c)
{
    st.seq = c->seq ? c->seq : st.seq; st.legs = 0; st.error = ERR_NONE;
    if (c->flags & CMD_WAIT_FIELD) {                                          /* a phone: wait until it is gone, then 3 s to put the piece down */
        uint32_t gone = 0;
        for (int i = 0; i < 600 && gone < 30; i++) { board_sleep(100, 0); watchdog(); gone = field_present() ? 0 : gone + 1; led((int)(i & 1)); }
        led(0);
        if (gone < 30) return;
    }
    uint16_t mv = vcap_mv();
    st.min_mv = mv;
    if (c->op != OP_BLINK && mv < cfg.start_mv) { st.state = ST_ERROR; st.error = ERR_LOW; report(); blink(2, 300); return; }
    st.state = ST_MOVING; report();                                           /* written first: a reset half way never repeats the move */
    int ok = 1;
    if (c->op == OP_PATH) ok = drive(c);
    else if (c->op == OP_SELFTEST) ok = selftest();
    else if (c->op == OP_BLINK) blink(10, 100);
    else { st.state = ST_ERROR; st.error = ERR_BAD_CMD; report(); return; }
    st.state = ok ? ST_DONE : ST_ERROR; st.error = ok ? ERR_NONE : ERR_DRAINED;
    report();
}

int main(void)
{
    static uint8_t b[16 * TEXT_BLOCKS]; static cmd_t c;
    int looks = 0, from_dog = (RCC_CSR & RCC_CSR_IWWGRSTF) != 0;
    uint16_t told = 0;
    board_init();
    RCC_CSR |= RCC_CSR_RMVF;
    cfg = CONFIG_DEFAULT;
    tag_power(1); delay_ms(5);
    if (nfc_read(BLK_CONFIG, b)) config_parse(b, &cfg);
    if (nfc_read(BLK_STATUS, b)) status_parse(b, &st);                        /* remembers the last command done */
    nfc_release(); tag_power(0);
    if (st.state == ST_MOVING || from_dog) { st.state = ST_ERROR; st.error = from_dog ? ERR_WATCHDOG : ERR_DRAINED; }
    else st.state = ST_IDLE;
    report(); told = st.mv;
    blink(1, 50);

    for (;;) {
        watchdog();
        if (!field_present()) { looks = 0; board_sleep(16000, 1); continue; }
        /* a reader (the board scanning, or a phone) is here: anything new in the tag? */
        int got_cmd, got_text = 0;
        const char *t; int n;
        tag_power(1);
        got_cmd = nfc_read(BLK_CMD, b) && nfc_read(BLK_CMD + 1, b + 16) && cmd_parse(b, &c) && c.seq != st.seq;
        if (!got_cmd && looks < 25) {                                         /* a phone's text: only in the first 5 s of a field */
            looks++;
            got_text = 1;
            for (int i = 0; got_text && i < TEXT_BLOCKS; i++) got_text = nfc_read((uint8_t)(BLK_TEXT + i), b + 16 * i);
            got_text = got_text && (n = ndef_text(b, sizeof b, &t)) > 0 && text_parse(t, n, &c);
            if (got_text) {
                static const uint8_t none[16] = {0x03, 0x00, 0xFE};           /* erase it first, so it runs once */
                got_text = nfc_write(BLK_TEXT, none);
            }
        }
        if ((got_cmd || got_text) && nfc_read(BLK_CONFIG, b)) config_parse(b, &cfg);      /* settings may have changed */
        nfc_release(); tag_power(0);
        if (got_cmd || got_text) { run(&c); told = st.mv; continue; }
        uint16_t mv = vcap_mv();
        if (mv > told + 60 || mv + 60 < told) { report(); told = mv; }        /* sparing with the tag's memory: 500,000 writes */
        board_sleep(200, 0);
    }
}
