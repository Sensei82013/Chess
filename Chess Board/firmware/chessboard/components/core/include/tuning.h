/* Picking a reader's settings from what it could read. Pure C, no ESP-IDF. */
#ifndef TUNING_H
#define TUNING_H
#include <stdbool.h>

/* The middle of the longest run of passes in pass[0..n-1] (the lower index if the
 * run is even, the first run if two are as long), or -1 if nothing passed.
 * *lo and *hi, if given, get the ends of that run. */
int tuning_middle(const bool *pass, int n, int *lo, int *hi);

#endif
