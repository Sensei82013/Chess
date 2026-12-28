/* Wheel motion, no hardware: how far each motor turns for a leg, and where it should be at every tick.
 * Unit u = 1/64 of a full motor step; 20 steps a turn, so 1280 u a turn; 256 u = one electrical cycle. */
#ifndef MOTION_H
#define MOTION_H
#include <stdint.h>
#include "cmd.h"
#define U_PER_TURN 1280
#define TICK_HZ    4000

typedef struct {
    int32_t l_total, r_total, dist;         /* u; dist = the longer of the two */
    int32_t l, r;                           /* now */
    uint32_t kl, kr;                        /* share of dist each wheel turns, 16.16 */
    int64_t pos, vel, acc, vmax;            /* along dist, 40.24, per tick */
} motion_t;

void leg_to_u(const leg_t *leg, const config_t *c, int32_t *l, int32_t *r);
void motion_begin(motion_t *m, int32_t l, int32_t r, uint32_t mm_s, uint32_t mm_s2, const config_t *c);
int motion_tick(motion_t *m);               /* 1 = still moving */
int32_t wave(int32_t u);                    /* sine, -32767..32767, 256 u a cycle; the other coil is wave(u + 64) */
#endif
