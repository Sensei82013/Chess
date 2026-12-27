/* Picking a reader's settings from what it could read. Pure C, no ESP-IDF. */
#ifndef TUNING_H
#define TUNING_H
#include <stdbool.h>
#include <stdint.h>

/* The middle of the longest run of passes in pass[0..n-1] (the lower index if the
 * run is even, the first run if two are as long), or -1 if nothing passed.
 * *lo and *hi, if given, get the ends of that run. */
int tuning_middle(const bool *pass, int n, int *lo, int *hi);

/* A driver resistance (0 = full drive) held at or weaker than `limit`. */
static inline uint8_t tuning_limited(uint8_t dres, uint8_t limit) { return dres < limit ? limit : dres; }

#endif
