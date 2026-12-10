/* What each tile's wiring is. The table (tile_map_gen.c) is generated from the
 * schematics by tools/gen_tile_map.py.
 *
 * Squares are numbered 0..63: a1 = 0, b1 = 1, ... h1 = 7, a2 = 8, ... h8 = 63. */
#ifndef TILE_MAP_H
#define TILE_MAP_H
#include <stdint.h>

#define SQUARE_COUNT      64
#define TILE_COUNT        4
#define READERS_PER_TILE  16
#define LEDS_PER_TILE_MAX 64
#define CORNERS_PER_SQUARE 4

#define SQ(file, rank)  ((file) + 8 * (rank))      /* both 0..7 */
#define SQ_FILE(sq)     ((sq) & 7)
#define SQ_RANK(sq)     ((sq) >> 3)

/* LED corner of a square, clockwise seen from above with rank 8 at the top */
enum { CORNER_NW = 0, CORNER_NE, CORNER_SE, CORNER_SW };

typedef struct {
    uint8_t square;
    uint8_t corner;
} led_pos_t;

typedef struct {
    const char *name;
    uint8_t exp_addr;                               /* MCP23S17 A2:A0 */
    uint8_t square_of_code[READERS_PER_TILE];       /* 74HC154 output Yk -> square */
    uint8_t led_count;                              /* 0 = no LEDs on this tile yet */
    led_pos_t leds[LEDS_PER_TILE_MAX];              /* chain order, first = fed by R16 */
} tile_info_t;

extern const tile_info_t TILE_MAP[TILE_COUNT];

/* Finds a square's tile (index into TILE_MAP) and decoder code. */
void tile_map_locate(int square, int *tile, int *code);

/* "e4" for square 28; buf needs 3 bytes. */
void square_name(int square, char *buf);
/* "e4" / "E4" -> 28, or -1. */
int square_parse(const char *s);

#endif
