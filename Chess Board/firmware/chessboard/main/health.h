/* Why the board last started, kept across restarts in NVS, so a board that went
 * quiet (off Wi-Fi, dark LEDs) can say afterwards what happened: a crash, a
 * watchdog, a supply dip, or lost power (Tile 1, 2026-12-24: it restarted
 * while on a laptop's USB and nothing said why). */
#ifndef HEALTH_H
#define HEALTH_H
#include <stdint.h>

#define HEALTH_LOG 8

typedef struct {
    uint32_t boot;       /* start number, counted since the log began */
    uint8_t reason;      /* esp_reset_reason_t */
    uint8_t prev_known;  /* the run before left its length behind (not after a loss of power) */
    uint32_t prev_up_s;  /* how long the run before it lasted */
} restart_t;

void health_start(void);                    /* first thing in app_main */
uint32_t health_boots(void);                /* this start's number */
const char *health_reason(void);            /* this start's reason, in words */
const char *health_reason_name(uint8_t reason);
int health_log(restart_t *out, int max);    /* newest first; returns the count */
/* "45 s", "12 min", "3 h 20 min" */
const char *health_duration(uint32_t s, char *buf, int len);

#endif
