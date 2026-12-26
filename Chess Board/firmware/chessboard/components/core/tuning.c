#include "tuning.h"

int tuning_middle(const bool *pass, int n, int *lo, int *hi)
{
    int best = 0, start = 0;
    for (int i = 0, run = 0; i < n; i++) {
        run = pass[i] ? run + 1 : 0;
        if (run > best) {
            best = run;
            start = i - run + 1;
        }
    }
    if (!best) return -1;
    if (lo) *lo = start;
    if (hi) *hi = start + best - 1;
    return start + (best - 1) / 2;
}
