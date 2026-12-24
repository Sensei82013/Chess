#include "tracker.h"
#include <string.h>

void tracker_reset(tracker_t *t)
{
    memset(t, 0, sizeof *t);
}

bool tracker_atqa_valid(const uint8_t *a, int len)
{
    if (len != 2) return false;
    uint8_t ac = a[0] & 0x1F;
    return ac && !(ac & (ac - 1)) && !(a[0] & 0x20) && (a[0] >> 6) != 3 && !(a[1] & 0xF0);
}

bool tag_uid_equal(const tag_uid_t *a, const tag_uid_t *b)
{
    return a->len == b->len && memcmp(a->b, b->b, a->len) == 0;
}

static void clear_square(tracker_t *t, int s)
{
    t->sq[s].occupied = false;
    t->sq[s].uid.len = 0;
    t->sq[s].misses = 0;
    t->sq[s].unident = 0;
}

bool tracker_feed(tracker_t *t, int square, read_t result, const tag_uid_t *uid)
{
    __typeof__(t->sq[0]) *q = &t->sq[square];
    q->fault = result == READ_FAULT;

    switch (result) {
    case READ_FAULT:
        return false;

    case READ_NONE:
        q->unident = 0;
        if (!q->occupied || ++q->misses < TRACKER_MISSES_TO_REMOVE) return false;
        clear_square(t, square);
        return true;

    case READ_NOISE:
        /* Not an answer: it breaks a run of unidentified answers on an empty square,
         * and neither keeps nor removes a piece. */
        if (!q->occupied) q->unident = 0;
        return false;

    case READ_UNIDENTIFIED:
        /* Noise that passes the reader's check can still look like this, so it
         * neither proves a known tag is still there (only its own UID does) nor that
         * it has gone. For an unknown occupant it is all there ever is, so there it
         * counts as present. */
        if (q->occupied) {
            if (!q->uid.len) q->misses = 0;
            return false;
        }
        if (++q->unident < TRACKER_UNIDENT_TO_ADD) return false;
        q->occupied = true;
        return true;

    case READ_TAG:
        q->misses = 0;
        q->unident = 0;
        if (q->occupied && tag_uid_equal(&q->uid, uid)) return false;
        /* The same tag cannot be on two squares. If the other square still reads
         * it, believe that one; once it has missed, the piece has moved. */
        for (int s = 0; s < SQUARE_COUNT; s++) {
            if (s == square || !t->sq[s].occupied || !tag_uid_equal(&t->sq[s].uid, uid)) continue;
            if (!t->sq[s].misses && !t->sq[s].fault) return false;
            clear_square(t, s);
        }
        q->occupied = true;
        q->uid = *uid;
        return true;
    }
    return false;
}

uint8_t piece_table_lookup(const piece_table_t *t, const tag_uid_t *uid)
{
    for (int i = 0; i < t->count; i++)
        if (tag_uid_equal(&t->entry[i].uid, uid)) return t->entry[i].piece;
    return PIECE_UNKNOWN;
}

bool piece_table_set(piece_table_t *t, const tag_uid_t *uid, uint8_t piece)
{
    if (!uid->len) return false;
    for (int i = 0; i < t->count; i++)
        if (tag_uid_equal(&t->entry[i].uid, uid)) {
            t->entry[i].piece = piece;
            return true;
        }
    if (t->count >= PIECE_TABLE_MAX) return false;
    t->entry[t->count].uid = *uid;
    t->entry[t->count].piece = piece;
    t->count++;
    return true;
}

bool piece_table_remove(piece_table_t *t, const tag_uid_t *uid)
{
    for (int i = 0; i < t->count; i++)
        if (tag_uid_equal(&t->entry[i].uid, uid)) {
            t->entry[i] = t->entry[--t->count];
            return true;
        }
    return false;
}

void tracker_board(const tracker_t *t, const piece_table_t *table, uint8_t out[SQUARE_COUNT])
{
    for (int s = 0; s < SQUARE_COUNT; s++) {
        if (!t->sq[s].occupied) out[s] = PIECE_EMPTY;
        else if (!t->sq[s].uid.len) out[s] = PIECE_UNKNOWN;
        else out[s] = piece_table_lookup(table, &t->sq[s].uid);
    }
}

bool piece_table_learn_start(piece_table_t *t, const tracker_t *seen, int *bad)
{
    position_t start;
    chess_start(&start);
    for (int s = 0; s < SQUARE_COUNT; s++) {
        bool want = start.sq[s] != PIECE_EMPTY;
        if (seen->sq[s].fault || seen->sq[s].occupied != want || (want && !seen->sq[s].uid.len)) {
            if (bad) *bad = s;
            return false;
        }
    }
    /* Spares that are not on the board now keep their entries if there is room. */
    piece_table_t next = {0};
    for (int s = 0; s < SQUARE_COUNT; s++)
        if (start.sq[s]) piece_table_set(&next, &seen->sq[s].uid, start.sq[s]);
    for (int i = 0; i < t->count; i++)
        if (piece_table_lookup(&next, &t->entry[i].uid) == PIECE_UNKNOWN)
            piece_table_set(&next, &t->entry[i].uid, t->entry[i].piece);
    *t = next;
    return true;
}
