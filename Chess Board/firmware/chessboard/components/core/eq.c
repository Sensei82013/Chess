#include "eq.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PI_F 3.14159265f

static const float BAND_HZ[EQ_BANDS] = {500, 900, 2000, 3900, 6200};
static const float BAND_Q[EQ_BANDS] = {1.2f, 1.4f, 1.2f, 1.1f, 1.5f};
static const float BUTTER4_Q[2] = {0.54120f, 1.30656f};     /* 4th order as two sections */

void eq_default(eq_settings_t *s)
{
    *s = (eq_settings_t){.hp_hz = 400, .gain = {0, -2, 0, 4, 0}, .lp_hz = 7500};
}

void eq_flat(eq_settings_t *s) { *s = (eq_settings_t){.hp_hz = 400, .lp_hz = EQ_LP_OFF}; }

static int within(long v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : (int)v; }

void eq_clean(eq_settings_t *s)
{
    s->hp_hz = (uint16_t)within(s->hp_hz, EQ_HP_MIN, EQ_HP_MAX);
    for (int i = 0; i < EQ_BANDS; i++) s->gain[i] = (int8_t)within(s->gain[i], -EQ_DB_MAX, EQ_DB_MAX);
    s->lp_hz = (uint16_t)within(s->lp_hz, EQ_LP_MIN, EQ_LP_OFF);
    s->unused = 0;
}

bool eq_parse(eq_settings_t *s, int n, char **words)
{
    if (n != EQ_BANDS + 2) return false;
    long v[EQ_BANDS + 2];
    for (int i = 0; i < n; i++) {
        char *end;
        v[i] = strtol(words[i], &end, 10);
        if (end == words[i] || *end) return false;
    }
    eq_settings_t t = {.hp_hz = (uint16_t)within(v[0], EQ_HP_MIN, EQ_HP_MAX),
                       .lp_hz = (uint16_t)within(v[EQ_BANDS + 1], EQ_LP_MIN, EQ_LP_OFF)};
    for (int i = 0; i < EQ_BANDS; i++) t.gain[i] = (int8_t)within(v[i + 1], -EQ_DB_MAX, EQ_DB_MAX);
    *s = t;
    return true;
}

void eq_format(const eq_settings_t *s, char *out, size_t len)
{
    snprintf(out, len, "%d %d %d %d %d %d %d", s->hp_hz, s->gain[0], s->gain[1], s->gain[2], s->gain[3],
             s->gain[4], s->lp_hz);
}

/* The Audio EQ Cookbook's biquads (R. Bristow-Johnson). */
static void add(eq_t *e, float b0, float b1, float b2, float a0, float a1, float a2)
{
    e->stage[e->stages++] = (biquad_t){.b0 = b0 / a0, .b1 = b1 / a0, .b2 = b2 / a0, .a1 = a1 / a0, .a2 = a2 / a0};
}

static void add_cut(eq_t *e, float hz, int rate, bool high_pass)
{
    float w = 2 * PI_F * hz / rate, c = cosf(w);
    for (int i = 0; i < 2; i++) {
        float al = sinf(w) / (2 * BUTTER4_Q[i]);
        float edge = high_pass ? (1 + c) / 2 : (1 - c) / 2;
        add(e, edge, high_pass ? -(1 + c) : 1 - c, edge, 1 + al, -2 * c, 1 - al);
    }
}

void eq_build(eq_t *e, const eq_settings_t *s, int rate)
{
    memset(e, 0, sizeof *e);
    add_cut(e, s->hp_hz, rate, true);
    for (int i = 0; i < EQ_BANDS; i++) {
        if (!s->gain[i] || BAND_HZ[i] >= 0.45f * rate) continue;
        float a = powf(10.0f, s->gain[i] / 40.0f), w = 2 * PI_F * BAND_HZ[i] / rate;
        float al = sinf(w) / (2 * BAND_Q[i]), c = cosf(w);
        add(e, 1 + al * a, -2 * c, 1 - al * a, 1 + al / a, -2 * c, 1 - al / a);
    }
    if (s->lp_hz < EQ_LP_OFF && s->lp_hz < 0.48f * rate) add_cut(e, s->lp_hz, rate, false);
    e->release = powf(10.0f, -150.0f / 20 / rate);      /* peaks recover at 150 dB a second */
    e->smooth = 1.0f - expf(-1.0f / (0.2f * rate));
}

void eq_reset(eq_t *e)
{
    for (int i = 0; i < e->stages; i++) e->stage[i].z1 = e->stage[i].z2 = 0;
    e->peak = e->power = 0;
}

void eq_run(eq_t *e, const int16_t *in, int16_t *out, int n, float gain, float ceiling, float loudest)
{
    const float most = loudest * loudest;
    for (int i = 0; i < n; i++) {
        float x = in[i] * gain;
        for (int k = 0; k < e->stages; k++) {
            biquad_t *q = &e->stage[k];
            float y = q->b0 * x + q->z1;
            q->z1 = q->b1 * x - q->a1 * y + q->z2;
            q->z2 = q->b2 * x - q->a2 * y;
            x = y;
        }
        float mag = fabsf(x);
        e->peak = mag > e->peak * e->release ? mag : e->peak * e->release;
        if (e->peak > ceiling) x *= ceiling / e->peak;
        e->power += (x * x - e->power) * e->smooth;
        if (e->power > most) x *= sqrtf(most / e->power);
        out[i] = (int16_t)(x > 32767.0f ? 32767.0f : x < -32767.0f ? -32767.0f : x);
    }
}
