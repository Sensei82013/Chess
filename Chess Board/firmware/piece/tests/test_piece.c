#include <math.h>
#include <stdio.h>
#include <string.h>
#include "../src/cmd.h"
#include "../src/motion.h"
static int bad, n;
#define OK(x) do { n++; if (!(x)) { bad++; printf("FAIL line %d: %s\n", __LINE__, #x); } } while (0)

static void run(int turn, int value, int speed, double want_mm_or_deg)
{
    const config_t *c = &CONFIG_DEFAULT; leg_t g = {(uint8_t)turn, (int16_t)value}; motion_t m; int32_t l, r;
    leg_to_u(&g, c, &l, &r); motion_begin(&m, l, r, (uint32_t)speed, c->accel * 10u, c);
    int t = 0, pl = 0, pr = 0; double vmax = 0, amax = 0, pv = 0;
    double um = c->circ_um / (double)U_PER_TURN; double last = 0;
    while (motion_tick(&m)) {
        OK(abs(m.l - pl) <= 8 && abs(m.r - pr) <= 8);               /* never jumps more than 1/8 step a tick */
        pl = m.l; pr = m.r; t++;
        if (t % 40 == 0) { double d = (turn ? m.r : (m.l + m.r) / 2.0) * um / 1000, v = fabs(d - last) * TICK_HZ / 40; last = d;
            if (v > vmax) vmax = v; if (t > 40 && fabs(v - pv) * 100 > amax) amax = fabs(v - pv) * 100; pv = v; }
        if (t > TICK_HZ * 60) break;
    }
    OK(m.l == l && m.r == r);
    double L = l * um / 1000, R = r * um / 1000, got = turn ? (R - L) / 2 / (M_PI * c->track_um / 1000) * 360 : (L + R) / 2;
    OK(fabs(got - want_mm_or_deg) < (turn ? 0.1 : 0.03)); OK(vmax < speed * 1.06); OK(amax < c->accel * 10 * 2.2);
    double dist = fabs(turn ? R : got), ta = speed / (c->accel * 10.0), ideal = dist > speed * ta ? dist / speed + ta : 2 * sqrt(dist / (c->accel * 10.0));
    OK(t / (double)TICK_HZ < ideal * 1.1 + 0.05);
    printf("  %s %6.1f: got %8.3f in %.2f s (ideal %.2f), top %.0f mm/s\n", turn ? "turn" : "go  ", want_mm_or_deg, got, t / (double)TICK_HZ, ideal, vmax);
}

int main(void)
{
    cmd_t c = {7, OP_PATH, 4, 90, 1, {{0, 500}, {1, -900}, {0, -1250}, {1, 1800}}}, d; uint8_t b[32], s[16];
    OK(crc16((const uint8_t *)"123456789", 9) == 0x29B1);           /* the standard check value */
    cmd_pack(&c, b); OK(cmd_parse(b, &d)); OK(d.seq == 7 && d.n == 4 && d.speed == 90 && d.flags == 1);
    for (int i = 0; i < 4; i++) OK(d.leg[i].turn == c.leg[i].turn && d.leg[i].value == c.leg[i].value);
    for (int i = 0; i < 32; i++) { b[i] ^= 0x10; OK(!cmd_parse(b, &d)); b[i] ^= 0x10; }       /* any damaged byte is refused */
    status_t st = {3, ST_DONE, ERR_NONE, 2, 2510, 2333, -120, 88}, su; status_pack(&st, s); OK(status_parse(s, &su) && su.seq == 3 && su.line_f == -120 && su.min_mv == 2333 && su.mv == 2510);
    config_t k; config_pack(&CONFIG_DEFAULT, s); OK(config_parse(s, &k) && k.circ_um == 37699 && k.stop_mv == 1900);
    config_t z = CONFIG_DEFAULT; z.stop_mv = 1200; config_pack(&z, s); OK(!config_parse(s, &k));
    /* a phone's text message */
    uint8_t m[64] = {0x03, 0x17, 0xD1, 0x01, 0x13, 'T', 2, 'e', 'n'}; memcpy(m + 9, "Go 50 turn -90 g", 16); m[25] = 0xFE;
    const char *t; OK(ndef_text(m, 64, &t) == 16 && !memcmp(t, "Go 50", 5));
    m[1] = 0x40; OK(ndef_text(m, 64, &t) == 0);                     /* longer than what was read */
    uint8_t e[64] = {0x03, 0x00, 0xFE}; OK(ndef_text(e, 64, &t) == 0); memset(e, 0xFF, 64); OK(ndef_text(e, 64, &t) == 0); memset(e, 0, 64); OK(ndef_text(e, 64, &t) == 0);
#define T(x) text_parse(x, (int)strlen(x), &d)
    OK(T("go 50 turn -90, Go -125") && d.n == 3 && d.leg[0].value == 500 && d.leg[1].turn && d.leg[1].value == -900 && d.leg[2].value == -1250 && d.flags == CMD_WAIT_FIELD);
    OK(T("test") && d.op == OP_SELFTEST); OK(T("speed 40 go 10") && d.speed == 40 && d.n == 1);
    OK(!T("")); OK(!T("go")); OK(!T("go fast")); OK(!T("hello")); OK(!T("go 99999")); OK(!T("go 1 go 1 go 1 go 1 go 1 go 1 go 1 go 1 go 1 go 1 go 1 go 1 go 1")); OK(!T("speed 0 go 5"));
    for (int i = 0; i < 1024; i++) OK(abs(wave(i) - (int)lround(32767 * sin(2 * M_PI * i / 256))) <= 1);
    OK(wave(-64) == -32767);
    run(0, 500, 80, 50); run(0, -500, 80, -50); run(0, 3500, 100, 350); run(0, 10, 80, 1); run(0, 1, 80, 0.1);
    run(1, 900, 80, 90); run(1, -1800, 80, -180); run(1, 450, 40, 45); run(1, 10, 80, 1); run(0, 5000, 250, 500);
    motion_t q; motion_begin(&q, 0, 0, 80, 300, &CONFIG_DEFAULT); OK(!motion_tick(&q));
    printf("%d checks, %d failed\n", n, bad); return bad != 0;
}
