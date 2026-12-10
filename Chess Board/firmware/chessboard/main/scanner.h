/* Polls the 64 squares. A "slot" is the same position on every tile: one field
 * per tile at a time, so neighbours on a tile never run together and fields
 * that do are 200 mm apart. 16 slots make a round. */
#ifndef SCANNER_H
#define SCANNER_H
#include <stdint.h>
#include "tracker.h"

#define SCAN_SLOTS 16

typedef void (*scan_report_t)(int sq, read_t result, const tag_uid_t *uid);

/* Finds tiles and brings up their readers. */
void scanner_start(void);
/* Starts every reader on a present tile again. Returns how many work. */
int scanner_bring_up_tile(int tile);
void scanner_slot(int slot, scan_report_t report);
/* Call once a round: notices tiles that vanish or appear and retries failed readers. */
void scanner_maintain(uint32_t now_ms);
/* How many fields may be on at once (1..4, one per tile). */
void scanner_set_fields(int n);
int scanner_working_readers(void);

#endif
