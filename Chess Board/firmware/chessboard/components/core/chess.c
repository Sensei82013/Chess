#include "chess.h"
#include "tile_map.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const int8_t KNIGHT[8][2] = {{1,2},{2,1},{2,-1},{1,-2},{-1,-2},{-2,-1},{-2,1},{-1,2}};
static const int8_t KING[8][2]   = {{1,0},{1,1},{0,1},{-1,1},{-1,0},{-1,-1},{0,-1},{1,-1}};
static const int8_t ROOK_D[4][2]   = {{1,0},{0,1},{-1,0},{0,-1}};
static const int8_t BISHOP_D[4][2] = {{1,1},{-1,1},{-1,-1},{1,-1}};
static const int VALUE[7] = {0, 1, 3, 3, 5, 9, 100};
static const char LETTER[] = ".PNBRQK";

static int offset(int sq, int df, int dr)
{
    int f = SQ_FILE(sq) + df, r = SQ_RANK(sq) + dr;
    return (f < 0 || f > 7 || r < 0 || r > 7) ? -1 : SQ(f, r);
}

char chess_piece_char(uint8_t piece)
{
    if (piece == PIECE_UNKNOWN) return '?';
    char c = LETTER[PIECE_TYPE(piece)];
    return (piece && PIECE_COLOR(piece) == BLACK) ? (char)(c | 0x20) : c;
}

uint8_t chess_piece_from_char(char c)
{
    for (int t = PT_PAWN; t <= PT_KING; t++) {
        if (c == LETTER[t]) return PIECE(WHITE, t);
        if (c == (char)(LETTER[t] | 0x20)) return PIECE(BLACK, t);
    }
    return PIECE_EMPTY;
}

bool chess_from_fen(position_t *p, const char *fen)
{
    memset(p, 0, sizeof *p);
    p->ep = -1;
    p->fullmove = 1;
    int f = 0, r = 7;
    while (*fen && *fen != ' ') {
        char c = *fen++;
        if (c == '/') {
            if (f != 8 || r == 0) return false;
            f = 0;
            r--;
        } else if (c >= '1' && c <= '8') {
            f += c - '0';
        } else {
            uint8_t pc = chess_piece_from_char(c);
            if (!pc || f > 7) return false;
            p->sq[SQ(f++, r)] = pc;
        }
        if (f > 8) return false;
    }
    if (r != 0 || f != 8 || *fen++ != ' ') return false;
    if (*fen != 'w' && *fen != 'b') return false;
    p->side = (*fen++ == 'b') ? BLACK : WHITE;
    while (*fen == ' ') fen++;
    for (; *fen && *fen != ' '; fen++) {
        if (*fen == 'K') p->castle |= CASTLE_WK;
        if (*fen == 'Q') p->castle |= CASTLE_WQ;
        if (*fen == 'k') p->castle |= CASTLE_BK;
        if (*fen == 'q') p->castle |= CASTLE_BQ;
    }
    while (*fen == ' ') fen++;
    if (*fen && *fen != '-') {
        int s = square_parse(fen);
        if (s < 0) return false;
        p->ep = (int8_t)s;
        fen += 2;
    } else if (*fen) {
        fen++;
    }
    unsigned half = 0, full = 1;
    if (sscanf(fen, "%u %u", &half, &full) >= 1) {
        p->halfmove = (uint16_t)half;
        p->fullmove = (uint16_t)full;
    }
    return chess_king_square(p, WHITE) >= 0 && chess_king_square(p, BLACK) >= 0;
}

void chess_start(position_t *p)
{
    chess_from_fen(p, "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
}

void chess_to_fen(const position_t *p, char *buf, size_t len)
{
    char b[100];
    int n = 0;
    for (int r = 7; r >= 0; r--) {
        int gap = 0;
        for (int f = 0; f < 8; f++) {
            uint8_t pc = p->sq[SQ(f, r)];
            if (!pc) { gap++; continue; }
            if (gap) b[n++] = (char)('0' + gap);
            gap = 0;
            b[n++] = chess_piece_char(pc);
        }
        if (gap) b[n++] = (char)('0' + gap);
        if (r) b[n++] = '/';
    }
    b[n] = 0;
    char castle[5], ep[3] = "-";
    int c = 0;
    if (p->castle & CASTLE_WK) castle[c++] = 'K';
    if (p->castle & CASTLE_WQ) castle[c++] = 'Q';
    if (p->castle & CASTLE_BK) castle[c++] = 'k';
    if (p->castle & CASTLE_BQ) castle[c++] = 'q';
    if (!c) castle[c++] = '-';
    castle[c] = 0;
    if (p->ep >= 0) square_name(p->ep, ep);
    snprintf(buf, len, "%s %c %s %s %u %u", b, p->side ? 'b' : 'w', castle, ep,
             (unsigned)p->halfmove, (unsigned)p->fullmove);
}

/* Cheapest piece of colour `by` attacking `square` (its value), 0 if none. */
static int cheapest_attacker(const position_t *p, int square, int by)
{
    int best = 0;
#define FOUND(t) do { if (!best || VALUE[t] < best) best = VALUE[t]; } while (0)
    int back = (by == WHITE) ? -1 : 1;      /* a pawn attacks from the rank behind */
    for (int df = -1; df <= 1; df += 2) {
        int s = offset(square, df, back);
        if (s >= 0 && p->sq[s] == PIECE(by, PT_PAWN)) FOUND(PT_PAWN);
    }
    for (int i = 0; i < 8; i++) {
        int s = offset(square, KNIGHT[i][0], KNIGHT[i][1]);
        if (s >= 0 && p->sq[s] == PIECE(by, PT_KNIGHT)) FOUND(PT_KNIGHT);
        s = offset(square, KING[i][0], KING[i][1]);
        if (s >= 0 && p->sq[s] == PIECE(by, PT_KING)) FOUND(PT_KING);
    }
    for (int i = 0; i < 8; i++) {
        const int8_t *d = i < 4 ? ROOK_D[i] : BISHOP_D[i - 4];
        for (int s = offset(square, d[0], d[1]); s >= 0; s = offset(s, d[0], d[1])) {
            uint8_t pc = p->sq[s];
            if (!pc) continue;
            if (PIECE_COLOR(pc) == by) {
                int t = PIECE_TYPE(pc);
                if (t == PT_QUEEN || t == (i < 4 ? PT_ROOK : PT_BISHOP)) FOUND(t);
            }
            break;
        }
    }
#undef FOUND
    return best;
}

bool chess_attacked(const position_t *p, int square, int by_color)
{
    return cheapest_attacker(p, square, by_color) != 0;
}

int chess_king_square(const position_t *p, int color)
{
    for (int s = 0; s < 64; s++)
        if (p->sq[s] == PIECE(color, PT_KING)) return s;
    return -1;
}

bool chess_in_check(const position_t *p, int color)
{
    int k = chess_king_square(p, color);
    return k >= 0 && chess_attacked(p, k, !color);
}

static void add(move_t *out, int *n, int from, int to, int promo, int flags)
{
    if (*n < CHESS_MAX_MOVES)
        out[(*n)++] = (move_t){(uint8_t)from, (uint8_t)to, (uint8_t)promo, (uint8_t)flags};
}

static void add_pawn(move_t *out, int *n, int from, int to, int flags)
{
    if (SQ_RANK(to) == 0 || SQ_RANK(to) == 7)
        for (int t = PT_QUEEN; t >= PT_KNIGHT; t--) add(out, n, from, to, t, flags);
    else
        add(out, n, from, to, 0, flags);
}

static void castle(const position_t *p, move_t *out, int *n, int right, int rank,
                   int rook_file, int king_to, int pass)
{
    int us = p->side, k = SQ(4, rank);
    if (!(p->castle & right) || p->sq[k] != PIECE(us, PT_KING) ||
        p->sq[SQ(rook_file, rank)] != PIECE(us, PT_ROOK))
        return;
    int lo = rook_file < 4 ? rook_file : 4, hi = rook_file < 4 ? 4 : rook_file;
    for (int f = lo + 1; f < hi; f++)
        if (p->sq[SQ(f, rank)]) return;
    if (chess_attacked(p, k, !us) || chess_attacked(p, SQ(pass, rank), !us) ||
        chess_attacked(p, SQ(king_to, rank), !us))
        return;
    add(out, n, k, SQ(king_to, rank), 0, MF_CASTLE);
}

static int pseudo_moves(const position_t *p, move_t *out)
{
    int n = 0, us = p->side;
    for (int from = 0; from < 64; from++) {
        uint8_t pc = p->sq[from];
        if (!pc || PIECE_COLOR(pc) != us) continue;
        int type = PIECE_TYPE(pc);
        if (type == PT_PAWN) {
            int dir = us == WHITE ? 1 : -1;
            int one = offset(from, 0, dir);
            if (one >= 0 && !p->sq[one]) {
                add_pawn(out, &n, from, one, 0);
                if (SQ_RANK(from) == (us == WHITE ? 1 : 6)) {
                    int two = offset(from, 0, 2 * dir);
                    if (!p->sq[two]) add(out, &n, from, two, 0, MF_DOUBLE);
                }
            }
            for (int df = -1; df <= 1; df += 2) {
                int to = offset(from, df, dir);
                if (to < 0) continue;
                if (p->sq[to] && PIECE_COLOR(p->sq[to]) != us)
                    add_pawn(out, &n, from, to, MF_CAPTURE);
                else if (to == p->ep)
                    add(out, &n, from, to, 0, MF_CAPTURE | MF_EP);
            }
        } else if (type == PT_KNIGHT || type == PT_KING) {
            const int8_t (*d)[2] = type == PT_KNIGHT ? KNIGHT : KING;
            for (int i = 0; i < 8; i++) {
                int to = offset(from, d[i][0], d[i][1]);
                if (to < 0 || (p->sq[to] && PIECE_COLOR(p->sq[to]) == us)) continue;
                add(out, &n, from, to, 0, p->sq[to] ? MF_CAPTURE : 0);
            }
        } else {
            for (int i = 0; i < 8; i++) {
                if (type == PT_ROOK && i >= 4) break;
                if (type == PT_BISHOP && i < 4) continue;
                const int8_t *d = i < 4 ? ROOK_D[i] : BISHOP_D[i - 4];
                for (int to = offset(from, d[0], d[1]); to >= 0; to = offset(to, d[0], d[1])) {
                    if (!p->sq[to]) { add(out, &n, from, to, 0, 0); continue; }
                    if (PIECE_COLOR(p->sq[to]) != us) add(out, &n, from, to, 0, MF_CAPTURE);
                    break;
                }
            }
        }
    }
    int rank = us == WHITE ? 0 : 7;
    castle(p, out, &n, us == WHITE ? CASTLE_WK : CASTLE_BK, rank, 7, 6, 5);
    castle(p, out, &n, us == WHITE ? CASTLE_WQ : CASTLE_BQ, rank, 0, 2, 3);
    return n;
}

void chess_make(position_t *p, move_t m)
{
    uint8_t pc = p->sq[m.from];
    int us = p->side, rank = SQ_RANK(m.from);
    p->halfmove = (PIECE_TYPE(pc) == PT_PAWN || (m.flags & MF_CAPTURE)) ? 0 : p->halfmove + 1;
    p->sq[m.from] = 0;
    if (m.flags & MF_EP) p->sq[SQ(SQ_FILE(m.to), rank)] = 0;
    p->sq[m.to] = m.promo ? PIECE(us, m.promo) : pc;
    if (m.flags & MF_CASTLE) {
        int rf = SQ_FILE(m.to) == 6 ? 7 : 0, rt = SQ_FILE(m.to) == 6 ? 5 : 3;
        p->sq[SQ(rt, rank)] = p->sq[SQ(rf, rank)];
        p->sq[SQ(rf, rank)] = 0;
    }
    if (PIECE_TYPE(pc) == PT_KING)
        p->castle &= us == WHITE ? ~(CASTLE_WK | CASTLE_WQ) : ~(CASTLE_BK | CASTLE_BQ);
    static const struct { uint8_t sq, right; } CORNER[4] = {
        {0, CASTLE_WQ}, {7, CASTLE_WK}, {56, CASTLE_BQ}, {63, CASTLE_BK}};
    for (int i = 0; i < 4; i++)
        if (m.from == CORNER[i].sq || m.to == CORNER[i].sq) p->castle &= (uint8_t)~CORNER[i].right;
    p->ep = (m.flags & MF_DOUBLE) ? (int8_t)((m.from + m.to) / 2) : -1;
    if (us == BLACK) p->fullmove++;
    p->side = (uint8_t)!us;
}

int chess_legal_moves(const position_t *p, move_t out[CHESS_MAX_MOVES])
{
    int n = pseudo_moves(p, out), kept = 0;
    for (int i = 0; i < n; i++) {
        position_t after = *p;
        chess_make(&after, out[i]);
        if (!chess_in_check(&after, p->side)) out[kept++] = out[i];
    }
    return kept;
}

static bool has_legal_move(const position_t *p)
{
    move_t moves[CHESS_MAX_MOVES];
    return chess_legal_moves(p, moves) > 0;
}

chess_status_t chess_status(const position_t *p)
{
    bool check = chess_in_check(p, p->side);
    if (!has_legal_move(p)) return check ? CHESS_CHECKMATE : CHESS_STALEMATE;
    if (p->halfmove >= 100) return CHESS_DRAW_50;
    return check ? CHESS_CHECK : CHESS_ONGOING;
}

uint64_t chess_danger(const position_t *p, int color)
{
    uint64_t mask = 0;
    for (int s = 0; s < 64; s++) {
        uint8_t pc = p->sq[s];
        if (!pc || PIECE_COLOR(pc) != color || PIECE_TYPE(pc) == PT_KING) continue;
        int attacker = cheapest_attacker(p, s, !color);
        if (!attacker) continue;
        position_t without = *p;              /* defenders see through the piece itself */
        without.sq[s] = PIECE(!color, PT_PAWN);
        if (attacker < VALUE[PIECE_TYPE(pc)] || !chess_attacked(&without, s, color))
            mask |= 1ULL << s;
    }
    return mask;
}

void chess_move_str(move_t m, char *buf)
{
    square_name(m.from, buf);
    square_name(m.to, buf + 2);
    if (m.promo) {
        buf[4] = (char)(LETTER[m.promo] | 0x20);
        buf[5] = 0;
    }
}

bool chess_parse_move(const position_t *p, const char *s, move_t *out)
{
    move_t moves[CHESS_MAX_MOVES];
    int n = chess_legal_moves(p, moves);
    for (int i = 0; i < n; i++) {
        char buf[6];
        chess_move_str(moves[i], buf);
        if (!strcmp(buf, s)) {
            *out = moves[i];
            return true;
        }
    }
    return false;
}
