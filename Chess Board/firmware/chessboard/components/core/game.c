#include "game.h"
#include <string.h>
#include "tile_map.h"

void game_setup(game_t *g, const position_t *target)
{
    uint8_t seen[64];
    uint32_t since = g->seen_since;
    memcpy(seen, g->seen, sizeof seen);
    memset(g, 0, sizeof *g);
    memcpy(g->seen, seen, sizeof seen);
    g->seen_since = since;
    g->pos = *target;
    g->phase = GAME_SETUP;
}

void game_init(game_t *g)
{
    position_t start;
    chess_start(&start);
    memset(g, 0, sizeof *g);
    game_setup(g, &start);
}

static bool placed(const position_t *p, const uint8_t seen[64])
{
    return memcmp(p->sq, seen, 64) == 0;
}

static void push(game_t *g, move_t m)
{
    if (g->depth == GAME_HISTORY) {
        memmove(&g->history[0], &g->history[1], (GAME_HISTORY - 1) * sizeof g->history[0]);
        memmove(&g->moves[0], &g->moves[1], (GAME_HISTORY - 1) * sizeof g->moves[0]);
        g->depth--;
    }
    g->history[g->depth] = g->pos;
    g->moves[g->depth] = m;
    g->depth++;
    chess_make(&g->pos, m);
}

static game_event_t played(game_t *g, move_t m)
{
    game_event_t ev = {EV_MOVE, m, chess_status(&g->pos)};
    g->phase = (ev.status == CHESS_CHECKMATE || ev.status == CHESS_STALEMATE ||
                ev.status == CHESS_DRAW_50) ? GAME_OVER : GAME_PLAY;
    g->has_hint = false;
    g->illegal_reported = false;
    return ev;
}

/* Finds the legal move from p that produces `seen`. */
static bool find_move(const position_t *p, const uint8_t seen[64], move_t *out)
{
    move_t moves[CHESS_MAX_MOVES];
    int n = chess_legal_moves(p, moves);
    for (int i = 0; i < n; i++) {
        position_t after = *p;
        chess_make(&after, moves[i]);
        if (placed(&after, seen)) {
            *out = moves[i];
            return true;
        }
    }
    return false;
}

/* May the last move `last` be turned into `m` before the opponent replies?
 * Yes if it is the same piece put elsewhere (a slide that paused on the way),
 * or castling where the rook was moved first. */
static bool revises(move_t last, move_t m)
{
    if (m.from == last.from) return true;
    if (!(m.flags & MF_CASTLE)) return false;
    bool king_side = SQ_FILE(m.to) == 6;
    int rank = SQ_RANK(m.from);
    return last.from == SQ(king_side ? 7 : 0, rank) && last.to == SQ(king_side ? 5 : 3, rank);
}

game_event_t game_update(game_t *g, const uint8_t seen[64], uint32_t now_ms)
{
    game_event_t none = {EV_NONE, {0, 0, 0, 0}, CHESS_ONGOING};
    if (memcmp(g->seen, seen, 64) != 0) {
        memcpy(g->seen, seen, 64);
        g->seen_since = now_ms;
        g->illegal_reported = false;
        return none;
    }
    uint32_t still = now_ms - g->seen_since;

    if (g->phase == GAME_SETUP) {
        if (still < GAME_SETUP_SETTLE_MS || !placed(&g->pos, seen)) return none;
        g->phase = GAME_PLAY;
        game_event_t ev = {EV_GAME_START, {0, 0, 0, 0}, chess_status(&g->pos)};
        if (ev.status == CHESS_CHECKMATE || ev.status == CHESS_STALEMATE) g->phase = GAME_OVER;
        return ev;
    }

    if (placed(&g->pos, seen)) return none;

    move_t m;
    if (still >= GAME_MOVE_SETTLE_MS) {
        if (g->phase == GAME_PLAY && find_move(&g->pos, seen, &m)) {
            push(g, m);
            return played(g, m);
        }
        if (g->depth) {
            const position_t *before = &g->history[g->depth - 1];
            if (find_move(before, seen, &m) && revises(g->moves[g->depth - 1], m)) {
                g->pos = *before;
                chess_make(&g->pos, m);
                g->moves[g->depth - 1] = m;
                return played(g, m);
            }
        }
    }
    if (g->depth && still >= GAME_TAKEBACK_SETTLE_MS && placed(&g->history[g->depth - 1], seen)) {
        g->pos = g->history[--g->depth];
        g->phase = GAME_PLAY;
        g->has_hint = false;
        return (game_event_t){EV_TAKEBACK, {0, 0, 0, 0}, chess_status(&g->pos)};
    }
    if (still >= GAME_RESTART_SETTLE_MS) {
        position_t start;
        chess_start(&start);
        if (placed(&start, seen)) {
            game_setup(g, &start);
            g->phase = GAME_PLAY;
            return (game_event_t){EV_GAME_START, {0, 0, 0, 0}, CHESS_ONGOING};
        }
    }
    if (g->phase == GAME_PLAY && still >= GAME_ILLEGAL_SETTLE_MS && !g->illegal_reported) {
        for (int s = 0; s < 64; s++)
            if (seen[s] && seen[s] != g->pos.sq[s]) {      /* pieces merely lifted are fine */
                g->illegal_reported = true;
                return (game_event_t){EV_ILLEGAL, {0, 0, 0, 0}, chess_status(&g->pos)};
            }
    }
    return none;
}

void game_view(const game_t *g, board_view_t *v)
{
    memset(v, 0, sizeof *v);
    v->phase = g->phase;
    v->lifted = v->check_square = -1;
    v->hint_from = v->hint_to = v->last_from = v->last_to = -1;

    int missing_us = 0, missing_them = 0, us_sq = -1, them_sq = -1;
    for (int s = 0; s < 64; s++) {
        uint8_t want = g->pos.sq[s], got = g->seen[s];
        if (want == got) continue;
        if (got) {
            v->wrong |= 1ULL << s;
        } else {
            v->missing |= 1ULL << s;
            if (PIECE_COLOR(want) == g->pos.side) { missing_us++; us_sq = s; }
            else { missing_them++; them_sq = s; }
        }
    }
    if (g->phase == GAME_SETUP) {
        v->guide = g->guide;
        return;
    }

    v->status = chess_status(&g->pos);
    if (v->status == CHESS_CHECK || v->status == CHESS_CHECKMATE)
        v->check_square = chess_king_square(&g->pos, g->pos.side);
    if (g->depth) {
        v->last_from = g->moves[g->depth - 1].from;
        v->last_to = g->moves[g->depth - 1].to;
    }
    if (g->phase != GAME_PLAY) return;

    v->danger = chess_danger(&g->pos, g->pos.side);
    if (g->has_hint) {
        v->hint_from = g->hint.from;
        v->hint_to = g->hint.to;
    }
    if (v->wrong) return;

    move_t moves[CHESS_MAX_MOVES];
    int n = chess_legal_moves(&g->pos, moves);
    if (missing_us == 1 && missing_them <= 1) {
        v->lifted = us_sq;
        for (int i = 0; i < n; i++) {
            if (moves[i].from != us_sq) continue;
            if (missing_them && moves[i].to != them_sq) continue;
            v->targets |= 1ULL << moves[i].to;
            if (moves[i].flags & MF_CAPTURE) v->captures |= 1ULL << moves[i].to;
        }
    } else if (!missing_us && missing_them == 1) {
        for (int i = 0; i < n; i++)
            if (moves[i].to == them_sq && (moves[i].flags & MF_CAPTURE))
                v->attackers |= 1ULL << moves[i].from;
    }
}

bool game_set_hint(game_t *g, const char *uci)
{
    if (g->phase != GAME_PLAY || !chess_parse_move(&g->pos, uci, &g->hint)) return false;
    g->has_hint = true;
    return true;
}

bool game_set_guide(game_t *g, uint64_t squares)
{
    if (g->phase != GAME_SETUP) return false;
    g->guide = squares;
    return true;
}
