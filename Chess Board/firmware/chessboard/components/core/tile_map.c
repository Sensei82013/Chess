#include "tile_map.h"

void tile_map_locate(int square, int *tile, int *code)
{
    for (int t = 0; t < TILE_COUNT; t++)
        for (int c = 0; c < READERS_PER_TILE; c++)
            if (TILE_MAP[t].square_of_code[c] == square) {
                *tile = t;
                *code = c;
                return;
            }
    *tile = -1;
    *code = -1;
}

void square_name(int square, char *buf)
{
    buf[0] = (char)('a' + SQ_FILE(square));
    buf[1] = (char)('1' + SQ_RANK(square));
    buf[2] = 0;
}

int square_parse(const char *s)
{
    int f = (s[0] | 0x20) - 'a';
    if (f < 0 || f > 7 || s[1] < '1' || s[1] > '8') return -1;
    return SQ(f, s[1] - '1');
}
