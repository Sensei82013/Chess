/* The whole main program against a make-believe board: tag memory, reader's field, capacitor, two motors. */
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
#include <math.h>
#include <stdlib.h>
#define BOARD_H                                     /* replaces board.h */
#include <stdint.h>
uint32_t RCC_CSR; 
#define RCC_CSR_IWWGRSTF (1u << 29)
#define RCC_CSR_RMVF (1u << 23)
void board_init(void); void watchdog(void); uint32_t millis(void); void delay_ms(uint32_t); void delay_us(uint32_t); int field_present(void); void board_sleep(uint32_t, int);
void led(int); void tag_power(int); uint16_t vcap_mv(void); void line_read(int16_t *, int16_t *); void drive_power(int); void coil(int, int32_t, int); void tick_start(void (*)(void)); void tick_stop(void);
#define main piece_main
#include "../src/main.c"
#undef main

static uint8_t tag[64][16]; static int field, powered, driving, writes, starts, resets_at = -1, tag_on, dog, sleeps, max_sleeps, blinks;
static double joule_mv = 2600, t_ms, drain = 0.0012;  /* x100 = mV lost per ms of driving: 1.5 W out of 5 F at 2.5 V (calculated, not measured) */
static int32_t rot[2]; static void (*tk)(void); static jmp_buf out; static void (*script)(int);
static int bad, n;
#define OK(x) do { n++; if (!(x)) { bad++; printf("FAIL line %d: %s\n", __LINE__, #x); } } while (0)
static void pass(uint32_t ms) { for (uint32_t i = 0; i < ms; i++) { t_ms++; if (driving) joule_mv -= drain * 100; for (int k = 0; tk && k < TICK_HZ / 1000; k++) tk(); if (t_ms - dog > 30000) { OK(!"watchdog bites"); longjmp(out, 3); } }
    if (resets_at >= 0 && driving && tk && starts > 0 && t_ms > resets_at) { resets_at = -1; longjmp(out, 2); } }
void board_init(void) { driving = 0; tk = 0; powered = 0; tag_on = 0; } void watchdog(void) { dog = (int)t_ms; } uint32_t millis(void) { return (uint32_t)t_ms; }
void delay_ms(uint32_t ms) { pass(ms); } void delay_us(uint32_t u) { (void)u; } int field_present(void) { return field; }
void board_sleep(uint32_t ms, int f) { OK(!driving); if (f && field) return; sleeps++; if (script) script(sleeps); if (sleeps > max_sleeps) longjmp(out, 1); pass(f && field ? 1 : ms); }
void led(int on) { blinks += on; } void tag_power(int on) { tag_on = on; } uint16_t vcap_mv(void) { return (uint16_t)joule_mv; }
void line_read(int16_t *f, int16_t *b) { OK(driving); *f = 700; *b = 90; }
void drive_power(int on) { driving = on; powered = on; } 
void coil(int m, int32_t u, int p) { OK(driving && p > 0); OK(abs(u - rot[m]) < 80); rot[m] = u; } void tick_start(void (*f)(void)) { tk = f; starts++; } void tick_stop(void) { tk = 0; }
int nfc_read(uint8_t b, uint8_t *d) { OK(tag_on); memcpy(d, tag[b], 16); return 1; } int nfc_write(uint8_t b, const uint8_t *d) { OK(tag_on && b); memcpy(tag[b], d, 16); writes++; return 1; } void nfc_release(void) { }

static int go(int max) { sleeps = 0; max_sleeps = max; memset(&st, 0, sizeof st); at_l = at_r = 0; rot[0] = rot[1] = 0; int r = setjmp(out); if (!r) piece_main(); return r; }
static status_t S(void) { status_t s; memset(&s, 0, sizeof s); OK(status_parse(tag[BLK_STATUS], &s)); return s; }
static void board_cmd(cmd_t c) { uint8_t b[32]; cmd_pack(&c, b); memcpy(tag[BLK_CMD], b, 16); memcpy(tag[BLK_CMD + 1], b + 16, 16); }
static void phone(const char *t) { uint8_t m[64] = {0}; int L = (int)strlen(t); m[0] = 3; m[1] = (uint8_t)(L + 7); m[2] = 0xD1; m[3] = 1; m[4] = (uint8_t)(L + 3); m[5] = 'T'; m[6] = 2; m[7] = 'e'; m[8] = 'n'; memcpy(m + 9, t, (size_t)L); m[9 + L] = 0xFE; memcpy(tag[1], m, 64); }
static void lift_after_20(int s) { if (s == 20) field = 0; }

int main(void)
{
    cmd_t e2e4 = {1, OP_PATH, 1, 0, 0, {{0, 1000}}};
    memset(tag, 0, sizeof tag); go(5); OK(S().state == ST_IDLE && S().mv == 2600 && starts == 0);           /* first power-up, no field */
    field = 1; board_cmd(e2e4); starts = 0; go(20); OK(starts == 1); OK(S().state == ST_DONE && S().seq == 1 && S().legs == 1);
    double mm = rot[0] * 37.699 / 1280; OK(fabs(mm - 100) < 0.1 && rot[1] == -rot[0]);                       /* 100 mm; the motors face each other */
    printf("  e2-e4: %.2f mm, %d mV left, lowest %d mV\n", mm, S().mv, S().min_mv);
    starts = 0; go(20); OK(starts == 0 && S().seq == 1);                                                    /* after a reset the same command is not done again */
    cmd_t knight = {2, OP_PATH, 5, 0, 0, {{0, 250}, {1, 900}, {0, 500}, {1, -900}, {0, 750}}}; board_cmd(knight); joule_mv = 2600; starts = 0; go(20); OK(starts == 5 && S().legs == 5 && S().state == ST_DONE);
    tag[BLK_CMD][7] ^= 1; tag[BLK_CMD][1] = 9; starts = 0; go(20); OK(starts == 0);                          /* damaged command */
    joule_mv = 2050; e2e4.seq = 3; board_cmd(e2e4); starts = 0; go(20); OK(starts == 0 && S().state == ST_ERROR && S().error == ERR_LOW && S().seq == 3);
    joule_mv = 2200; drain = 0.02; e2e4.seq = 4; e2e4.leg[0].value = 4000; board_cmd(e2e4); starts = 0; go(20); OK(S().state == ST_ERROR && S().error == ERR_DRAINED && !driving && S().min_mv < 1900 && S().min_mv > 1840);
    joule_mv = 2600; drain = 0.0012; e2e4.seq = 5; board_cmd(e2e4); resets_at = (int)t_ms + 600; OK(go(20) == 2);      /* dies in the middle of a move ... */
    starts = 0; go(20); OK(starts == 0 && S().state == ST_ERROR && S().seq == 5);                            /* ... and doesn't start it again */
    phone("go 50 turn 90"); script = lift_after_20; joule_mv = 2600; starts = 0; go(80); OK(starts == 2 && S().state == ST_DONE && tag[1][1] == 0); script = 0;     /* phone: runs once it is taken away, once */
    field = 1; starts = 0; go(30); OK(starts == 0);
    phone("hello there"); go(60); OK(starts == 0 && tag[1][1] != 0);                                        /* someone's own text is left alone */
    config_t k = CONFIG_DEFAULT; k.circ_um = 40000; k.flags = 3; config_pack(&k, tag[BLK_CONFIG]); e2e4.seq = 6; e2e4.leg[0].value = 1000; board_cmd(e2e4); joule_mv = 2600; go(20); OK(rot[0] == -3200 && rot[1] == 3200);
    writes = 0; joule_mv = 2300; field = 1; go(500); OK(writes < 4);                                        /* a day on the board doesn't wear the tag out */
    starts = 0; e2e4.seq = 7; e2e4.op = OP_SELFTEST; board_cmd(e2e4); joule_mv = 2600; go(20); OK(starts == 4 && S().state == ST_DONE && S().line_f == 700);
    printf("%d checks, %d failed\n", n, bad); return bad != 0;
}
