/* Turns noisy single reads into a steady picture of which tag is on each square,
 * and holds the UID -> piece table. Pure C, no ESP-IDF. */
#ifndef TRACKER_H
#define TRACKER_H
#include <stdbool.h>
#include <stdint.h>
#include "chess.h"
#include "tile_map.h"

#define TAG_UID_MAX 10
#define TRACKER_MISSES_TO_REMOVE 3    /* silent reads since the last good one; the weakest test-board square read 8 of 10 */
/* Unidentified answers in a row before an empty square counts as taken by an
 * unknown piece. A troubled reader decodes its own noise as an answer: on Tile 1,
 * a3 with nothing on it did so on ~16 % of polls, and at 2 in a row its LEDs lit
 * now and then. The reader now sorts most noise out (READ_NOISE); this is the
 * second guard. A real piece that can't be identified answers every poll (~2 s at
 * 4 polls/s). */
#define TRACKER_UNIDENT_TO_ADD 8
#define PIECE_TABLE_MAX 48            /* 32 pieces plus spares (extra queens) */

typedef struct {
    uint8_t len;
    uint8_t b[TAG_UID_MAX];
} tag_uid_t;

typedef enum {
    READ_NONE,              /* no answer: nothing there */
    READ_TAG,               /* UID read */
    READ_UNIDENTIFIED,      /* a tag answered (a well-formed ATQA) but its UID was not read */
    READ_FAULT,             /* the reader did not work: says nothing about the square */
    READ_NOISE,             /* something came back that no tag sends (noise): no evidence either way */
} read_t;

typedef struct {
    struct {
        tag_uid_t uid;      /* len 0 while occupied = unidentified */
        bool occupied;
        bool fault;
        uint8_t misses;
        uint8_t unident;
    } sq[SQUARE_COUNT];
} tracker_t;

typedef struct {
    uint16_t count;
    struct {
        tag_uid_t uid;
        uint8_t piece;
    } entry[PIECE_TABLE_MAX];
} piece_table_t;

void tracker_reset(tracker_t *t);
/* True if a reply to WUPA is a tag's ATQA (ISO/IEC 14443-3, 6.4.2): 16 bits, exactly
 * one bit-frame anticollision bit (b1-b5) set, the RFU bits (b6, b13-b16) zero and
 * the UID size (b7-b8) not 11. Our NTAG213s send 44 00. Random bytes pass ~1 in 270. */
bool tracker_atqa_valid(const uint8_t *atqa, int len);
/* Feeds one read of one square; true if the picture changed. */
bool tracker_feed(tracker_t *t, int square, read_t result, const tag_uid_t *uid);
/* The board as piece codes: PIECE_EMPTY, a known piece, or PIECE_UNKNOWN. */
void tracker_board(const tracker_t *t, const piece_table_t *table, uint8_t out[SQUARE_COUNT]);

bool tag_uid_equal(const tag_uid_t *a, const tag_uid_t *b);
uint8_t piece_table_lookup(const piece_table_t *t, const tag_uid_t *uid);   /* PIECE_UNKNOWN if absent */
bool piece_table_set(piece_table_t *t, const tag_uid_t *uid, uint8_t piece);
bool piece_table_remove(piece_table_t *t, const tag_uid_t *uid);
/* Learns all 32 pieces from the starting position. Needs an identified tag on
 * every square of ranks 1, 2, 7 and 8 and nothing elsewhere; otherwise returns
 * false, sets *bad to the first wrong square and leaves the table unchanged. */
bool piece_table_learn_start(piece_table_t *t, const tracker_t *seen, int *bad);

#endif
