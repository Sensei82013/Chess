/* Finds the settings each reader reads its tag best with. Needs a tag on the square. */
#ifndef CALIBRATE_H
#define CALIBRATE_H
#include "st25r100.h"

#define CAL_STRONGEST 4          /* never drives harder than this (or the square's limit): more only costs supply */

typedef struct {
    tune_t tune;                 /* the choice */
    int d_lo, d_hi;              /* drive levels that read every time (d_lo is the strongest) */
    int g_lo, g_hi;              /* start gains that did, at the chosen level */
    int ready_ms;                /* shortest field-on time that still read every time */
    trial_t check;               /* a longer run at the choice */
} calibration_t;

/* Takes ~3 s and leaves the reader running at the choice, or as it was if it can't
 * read a tag (false). Scanning must be off. */
bool calibrate_square(int sq, calibration_t *out);

#endif
