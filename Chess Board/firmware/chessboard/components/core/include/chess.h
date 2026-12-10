/* Chess rules: legal moves, check, mate. Pure C, no ESP-IDF. */
#ifndef CHESS_H
#define CHESS_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum { PT_NONE = 0, PT_PAWN, PT_KNIGHT, PT_BISHOP, PT_ROOK, PT_QUEEN, PT_KING };
enum { WHITE = 0, BLACK = 1 };

/* A piece code: type in bits 0..2, colour in bit 3. 0 = empty. */
#define PIECE(color, type)  ((uint8_t)((type) | ((color) << 3)))
#define PIECE_TYPE(p)       ((p) & 7)
#define PIECE_COLOR(p)      (((p) >> 3) & 1)
#define PIECE_EMPTY         0
#define PIECE_UNKNOWN       0xFF      /* something is there, not identified */

enum { CASTLE_WK = 1, CASTLE_WQ = 2, CASTLE_BK = 4, CASTLE_BQ = 8 };
enum { MF_CAPTURE = 1, MF_EP = 2, MF_CASTLE = 4, MF_DOUBLE = 8 };

typedef struct {
    uint8_t sq[64];
    uint8_t side;         /* WHITE or BLACK to move */
    uint8_t castle;       /* CASTLE_* */
    int8_t ep;            /* en passant target square, or -1 */
    uint16_t halfmove;    /* plies since a capture or pawn move */
    uint16_t fullmove;
} position_t;

typedef struct {
    uint8_t from, to;
    uint8_t promo;        /* PT_* or 0 */
    uint8_t flags;        /* MF_* */
} move_t;

#define CHESS_MAX_MOVES 256

typedef enum {
    CHESS_ONGOING = 0,
    CHESS_CHECK,
    CHESS_CHECKMATE,
    CHESS_STALEMATE,
    CHESS_DRAW_50,
} chess_status_t;

void chess_start(position_t *p);
bool chess_from_fen(position_t *p, const char *fen);
void chess_to_fen(const position_t *p, char *buf, size_t len);   /* len >= 90 */

bool chess_attacked(const position_t *p, int square, int by_color);
int  chess_king_square(const position_t *p, int color);          /* -1 if none */
bool chess_in_check(const position_t *p, int color);
int  chess_legal_moves(const position_t *p, move_t out[CHESS_MAX_MOVES]);
void chess_make(position_t *p, move_t m);                        /* m must be legal */
chess_status_t chess_status(const position_t *p);

/* Squares holding pieces of colour `color` that are in danger: attacked and
 * either undefended or attacked by something worth less. Bit n = square n. */
uint64_t chess_danger(const position_t *p, int color);

/* "e2e4", "e7e8q"; buf needs 6 bytes. */
void chess_move_str(move_t m, char *buf);
/* Finds the legal move written like that. */
bool chess_parse_move(const position_t *p, const char *s, move_t *out);

/* 'P'..'K' white, 'p'..'k' black, '.' empty, '?' unknown. */
char chess_piece_char(uint8_t piece);
uint8_t chess_piece_from_char(char c);   /* PIECE_EMPTY if not a piece letter */

#endif
