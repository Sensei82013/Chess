#include "calibrate.h"
#include <string.h>
#include "tuning.h"

#define READS       8            /* per setting while searching */
#define CHECK_READS 60
#define SETTLE_MS   6            /* as the scanner */
#define LEVELS      15
#define GAINS       16

static bool passes(int sq, tune_t tune, int settle_ms)
{
    trial_t t;
    st_trial(sq, tune, READS, settle_ms, &t);
    return t.tag == t.n && !t.spi && !t.limit;
}

bool calibrate_square(int sq, calibration_t *out)
{
    tune_t before = readers[sq].home;
    bool level[LEVELS] = {0}, gain[GAINS] = {0}, seen = false;
    memset(out, 0, sizeof *out);

    int strongest = readers[sq].limit > CAL_STRONGEST ? readers[sq].limit : CAL_STRONGEST;
    /* From the weakest drive up, stopping where it fails after having worked: a
     * troubled antenna driven harder resets its chip, or the whole board. One
     * retry, so a stray miss doesn't cut the window short. */
    for (int d = LEVELS - 1; d >= strongest; d--) {
        tune_t t = {.dres = (uint8_t)d, .gain = TUNE_DEFAULT.gain};
        level[d] = passes(sq, t, SETTLE_MS) || (seen && passes(sq, t, SETTLE_MS));
        if (seen && !level[d]) break;
        seen |= level[d];
    }
    int d = tuning_middle(level, LEVELS, &out->d_lo, &out->d_hi);
    if (d >= 0) {
        for (int g = 0; g < GAINS; g++) gain[g] = passes(sq, (tune_t){(uint8_t)d, (uint8_t)g}, SETTLE_MS);
        int g = tuning_middle(gain, GAINS, &out->g_lo, &out->g_hi);
        out->tune = (tune_t){(uint8_t)d, (uint8_t)(g < 0 ? TUNE_DEFAULT.gain : g)};
        for (int ms = SETTLE_MS; ms > 0 && passes(sq, out->tune, ms); ms--) out->ready_ms = ms;
        st_trial(sq, out->tune, CHECK_READS, SETTLE_MS, &out->check);
    }
    bool good = d >= 0 && out->check.tag * 100 >= out->check.n * 95;
    readers[sq].home = good ? out->tune : before;
    st_bring_up(sq);
    return good;
}
