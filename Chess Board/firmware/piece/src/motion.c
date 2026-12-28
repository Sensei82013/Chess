#include "motion.h"

static const uint16_t QUARTER[65] = {
#include "sine.inc"
};

int32_t wave(int32_t u)
{
    uint32_t a = (uint32_t)u & 255, q = a & 63;
    int32_t v = QUARTER[a & 64 ? 64 - q : q];
    return a & 128 ? -v : v;
}

static int32_t div_round(int64_t a, int64_t b) { return (int32_t)((a >= 0 ? a + b / 2 : a - b / 2) / b); }

void leg_to_u(const leg_t *leg, const config_t *c, int32_t *l, int32_t *r)
{
    if (!leg->turn) {
        *l = *r = div_round((int64_t)leg->value * 100 * U_PER_TURN, c->circ_um);
    } else {                                /* each wheel runs along a circle of the track's width: + = left = right wheel forward */
        int32_t u = div_round((int64_t)leg->value * c->track_um * 31416 / 10000 * U_PER_TURN, (int64_t)3600 * c->circ_um);
        *l = -u; *r = u;
    }
}

static int32_t mag(int32_t v) { return v < 0 ? -v : v; }

void motion_begin(motion_t *m, int32_t l, int32_t r, uint32_t mm_s, uint32_t mm_s2, const config_t *c)
{
    int32_t al = mag(l), ar = mag(r);
    m->l_total = l; m->r_total = r; m->l = m->r = 0;
    m->dist = al > ar ? al : ar;
    m->kl = m->dist ? (uint32_t)(((uint64_t)al << 16) / (uint32_t)m->dist) : 0;
    m->kr = m->dist ? (uint32_t)(((uint64_t)ar << 16) / (uint32_t)m->dist) : 0;
    m->pos = 0; m->vel = 0;
    m->vmax = (((int64_t)mm_s * 1000 * U_PER_TURN << 24) / c->circ_um) / TICK_HZ;
    m->acc = ((((int64_t)mm_s2 * 1000 * U_PER_TURN << 24) / c->circ_um) / TICK_HZ) / TICK_HZ;
    if (m->acc < 1) m->acc = 1;
}

int motion_tick(motion_t *m)
{
    int64_t left = ((int64_t)m->dist << 24) - m->pos;
    if (left <= 0) { m->l = m->l_total; m->r = m->r_total; return 0; }
    /* brake once v*v/2a reaches what is left (all in 40.24; >>12 twice keeps the square inside 64 bits) */
    int64_t v = m->vel >> 6, need = (v * v) / (2 * m->acc);         /* = v^2/2a in 2^-12 of a 40.24 step */
    if (need >= left >> 12) { m->vel -= m->acc; if (m->vel < 4 * m->acc) m->vel = 4 * m->acc; }
    else if (m->vel < m->vmax) { m->vel += m->acc; if (m->vel > m->vmax) m->vel = m->vmax; }
    m->pos += m->vel;
    if (m->pos >= (int64_t)m->dist << 24) { m->pos = (int64_t)m->dist << 24; m->l = m->l_total; m->r = m->r_total; return 1; }
    uint32_t p = (uint32_t)(m->pos >> 20);                          /* 28.4 */
    int32_t l = (int32_t)(((uint64_t)p * m->kl) >> 20), r = (int32_t)(((uint64_t)p * m->kr) >> 20);
    m->l = m->l_total < 0 ? -l : l; m->r = m->r_total < 0 ? -r : r;
    return 1;
}
