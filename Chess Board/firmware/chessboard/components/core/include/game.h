/* Follows a game from what the readers see: works out which move was made, and
 * what the board should be showing. Pure C, no ESP-IDF. */
#ifndef GAME_H
#define GAME_H
#include <stdbool.h>
#include <stdint.h>
#include "chess.h"

/* How long the board has to stay unchanged before it is acted on (ms) */
#define GAME_MOVE_SETTLE_MS      800
#define GAME_TAKEBACK_SETTLE_MS  1500
#define GAME_SETUP_SETTLE_MS     1000
#define GAME_RESTART_SETTLE_MS   3000
#define GAME_ILLEGAL_SETTLE_MS   2500

#define GAME_HISTORY 32          /* plies that can be taken back */

typedef enum { GAME_SETUP, GAME_PLAY, GAME_OVER } game_phase_t;

typedef enum {
    EV_NONE = 0,
    EV_GAME_START,       /* the pieces are set up: play */
    EV_MOVE,             /* a move was made (or the last one corrected) */
    EV_TAKEBACK,
    EV_ILLEGAL,          /* the board shows something that is not a legal move */
} game_event_kind_t;

typedef struct {
    game_event_kind_t kind;
    move_t move;                 /* EV_MOVE */
    chess_status_t status;       /* of the position now */
} game_event_t;

typedef struct {
    game_phase_t phase;
    position_t pos;              /* SETUP: the position to set up */
    position_t history[GAME_HISTORY];
    move_t moves[GAME_HISTORY];  /* moves[i] led from history[i] onwards */
    int depth;
    uint8_t seen[64];
    uint32_t seen_since;
    bool illegal_reported;
    bool has_hint;
    move_t hint;
    uint64_t guide;              /* SETUP: the squares of the step being guided, or 0 */
} game_t;

/* What the LEDs (and later the web app) should show. Bit n = square n. */
typedef struct {
    game_phase_t phase;
    chess_status_t status;
    uint64_t wrong;              /* a piece that does not belong there */
    uint64_t missing;            /* a piece that should be there */
    uint64_t guide;              /* setting up: these squares now, the others later (0: all alike) */
    int lifted;                  /* square of the piece in hand, or -1 */
    uint64_t targets;            /* where it may go */
    uint64_t captures;           /* targets that capture */
    uint64_t attackers;          /* with a victim lifted off first: who may take it */
    int check_square;            /* king in check, or -1 */
    uint64_t danger;             /* side to move: pieces in danger */
    int hint_from, hint_to;      /* suggested move, or -1 */
    int last_from, last_to;      /* previous move, or -1 */
} board_view_t;

/* Wait for the starting position. */
void game_init(game_t *g);
/* Wait for this position to be set up instead. */
void game_setup(game_t *g, const position_t *target);
/* Call often with the board as seen; returns at most one event. */
game_event_t game_update(game_t *g, const uint8_t seen[64], uint32_t now_ms);
void game_view(const game_t *g, board_view_t *v);
/* Shows a move for the side to move to make (remote opponent, engine, helper). */
bool game_set_hint(game_t *g, const char *uci);
/* While setting up: light these squares brighter than the rest (0: all alike again).
 * Forgotten when another position is set up. False if nothing is being set up. */
bool game_set_guide(game_t *g, uint64_t squares);

#endif
