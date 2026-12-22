/* Host tests of components/core (no hardware). Run: python tests/run.py */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "chess.h"
#include "game.h"
#include "ledfx.h"
#include "dnswire.h"
#include "tile_map.h"
#include "tracker.h"

static int failures, checks;
#define CHECK(x) do { checks++; if (!(x)) { failures++; \
    printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, #x); } } while (0)

static long perft(const position_t *p, int depth)
{
    move_t m[CHESS_MAX_MOVES];
    int n = chess_legal_moves(p, m);
    if (depth == 1) return n;
    long total = 0;
    for (int i = 0; i < n; i++) {
        position_t q = *p;
        chess_make(&q, m[i]);
        total += perft(&q, depth - 1);
    }
    return total;
}

/* Reference counts: chessprogramming.org "Perft Results" */
static void test_perft(void)
{
    static const struct { const char *fen; int depth; long nodes; } T[] = {
        {"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", 4, 197281},
        {"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3, 97862},
        {"8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 5, 674624},
        {"r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 4, 422333},
        {"rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 3, 62379},
    };
    for (unsigned i = 0; i < sizeof T / sizeof T[0]; i++) {
        position_t p;
        CHECK(chess_from_fen(&p, T[i].fen));
        long n = perft(&p, T[i].depth);
        if (n != T[i].nodes) printf("perft %u: got %ld, want %ld\n", i, n, T[i].nodes);
        CHECK(n == T[i].nodes);
        char fen[96];
        chess_to_fen(&p, fen, sizeof fen);
        CHECK(!strcmp(fen, T[i].fen));
    }
}

/* ----------------------------------------------------------- game following */

static game_t g;
static uint8_t board[64];
static uint32_t now;

static int sq(const char *s) { return square_parse(s); }
static void lift(const char *s) { board[sq(s)] = PIECE_EMPTY; }
static void put(const char *s, char piece) { board[sq(s)] = chess_piece_from_char(piece); }

/* Holds the board still for ms; returns the (last) event raised meanwhile. */
static game_event_t hold(uint32_t ms)
{
    game_event_t last = {0};
    for (uint32_t t = 0; t <= ms; t += 50) {
        game_event_t ev = game_update(&g, board, now);
        if (ev.kind != EV_NONE) last = ev;
        now += 50;
    }
    return last;
}

static void start_from(const char *fen)
{
    position_t p;
    if (fen) CHECK(chess_from_fen(&p, fen));
    else chess_start(&p);
    game_init(&g);
    game_setup(&g, &p);
    memcpy(board, p.sq, 64);
    CHECK(hold(1500).kind == EV_GAME_START);
}

static bool moved(game_event_t ev, const char *uci)
{
    char buf[6] = "";
    if (ev.kind == EV_MOVE) chess_move_str(ev.move, buf);
    if (strcmp(buf, uci)) printf("  expected %s, got kind %d '%s'\n", uci, ev.kind, buf);
    return !strcmp(buf, uci);
}

static void test_simple_move_and_takeback(void)
{
    start_from(NULL);
    lift("e2");
    CHECK(hold(3000).kind == EV_NONE);
    board_view_t v;
    game_view(&g, &v);
    CHECK(v.lifted == sq("e2"));
    CHECK(v.targets == ((1ULL << sq("e3")) | (1ULL << sq("e4"))));
    put("e4", 'P');
    CHECK(moved(hold(1000), "e2e4"));
    CHECK(g.pos.side == BLACK);
    lift("e4");
    put("e2", 'P');
    CHECK(hold(2000).kind == EV_TAKEBACK);
    CHECK(g.pos.side == WHITE && g.depth == 0);
}

static void test_capture_either_order(void)
{
    const char *fen = "4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1";
    start_from(fen);
    lift("d5");                                   /* victim off first */
    CHECK(hold(3000).kind == EV_NONE);
    board_view_t v;
    game_view(&g, &v);
    CHECK(v.attackers == 1ULL << sq("e4"));
    lift("e4");
    CHECK(hold(1000).kind == EV_NONE);
    game_view(&g, &v);
    CHECK(v.lifted == sq("e4") && v.targets == 1ULL << sq("d5"));
    put("d5", 'P');
    CHECK(moved(hold(1000), "e4d5"));

    start_from(fen);
    lift("e4");                                   /* attacker in hand first */
    hold(1000);
    put("d5", 'P');                               /* swapped in one go */
    CHECK(moved(hold(1000), "e4d5"));
}

static void test_castling(void)
{
    const char *fen = "4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1";
    start_from(fen);                              /* king first */
    lift("e1");
    put("g1", 'K');
    CHECK(hold(1500).kind == EV_NONE);
    lift("h1");
    put("f1", 'R');
    CHECK(moved(hold(1000), "e1g1"));

    start_from(fen);                              /* rook first, with a pause */
    lift("a1");
    put("d1", 'R');
    CHECK(moved(hold(1500), "a1d1"));
    lift("e1");
    CHECK(hold(1000).kind == EV_NONE);
    put("c1", 'K');
    CHECK(moved(hold(1000), "e1c1"));
    CHECK(g.pos.side == BLACK && g.depth == 1);
}

static void test_slide_paused(void)
{
    start_from("4k3/8/8/8/8/8/8/R3K3 w - - 0 1");
    lift("a1");
    put("a4", 'R');
    CHECK(moved(hold(1000), "a1a4"));
    lift("a4");
    put("a7", 'R');
    CHECK(moved(hold(1000), "a1a7"));
    CHECK(g.depth == 1 && g.pos.side == BLACK);
}

static void test_en_passant_and_promotion(void)
{
    start_from("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2");
    lift("e5");
    put("d6", 'P');
    CHECK(hold(1500).kind == EV_NONE);
    lift("d5");
    CHECK(moved(hold(1000), "e5d6"));

    start_from("4k3/1P6/8/8/8/8/8/4K3 w - - 0 1");
    lift("b7");
    put("b8", 'P');                               /* pawn not yet exchanged */
    CHECK(hold(1500).kind == EV_NONE);
    put("b8", 'Q');
    game_event_t ev = hold(1000);
    CHECK(moved(ev, "b7b8q"));
    CHECK(ev.status == CHESS_CHECK);
}

static void test_mate_illegal_restart(void)
{
    start_from(NULL);
    static const char *const M[4][2] = {{"f2", "f3"}, {"e7", "e5"}, {"g2", "g4"}, {"d8", "h4"}};
    game_event_t ev = {0};
    for (int i = 0; i < 4; i++) {
        uint8_t pc = board[sq(M[i][0])];
        lift(M[i][0]);
        hold(600);
        board[sq(M[i][1])] = pc;
        ev = hold(1000);
        CHECK(ev.kind == EV_MOVE);
    }
    CHECK(ev.status == CHESS_CHECKMATE && g.phase == GAME_OVER);

    position_t start;
    chess_start(&start);
    memcpy(board, start.sq, 64);
    CHECK(hold(3500).kind == EV_GAME_START);
    CHECK(g.phase == GAME_PLAY && g.pos.side == WHITE && g.depth == 0);

    lift("a1");
    put("a5", 'R');                               /* rooks do not jump pawns */
    CHECK(hold(3000).kind == EV_ILLEGAL);
    CHECK(hold(3000).kind == EV_NONE);            /* reported once */
    board_view_t v;
    game_view(&g, &v);
    CHECK(v.wrong == 1ULL << sq("a5") && v.missing == 1ULL << sq("a1"));
}

static void test_danger_and_hint(void)
{
    position_t p;
    CHECK(chess_from_fen(&p, "4k3/8/5p2/4N3/8/8/3r4/3RK3 w - - 0 1"));
    uint64_t d = chess_danger(&p, WHITE);
    CHECK(d & (1ULL << sq("e5")));                /* knight attacked by a pawn */
    CHECK(!(d & (1ULL << sq("d1"))));             /* rook attacked by a rook, defended */
    start_from(NULL);
    CHECK(game_set_hint(&g, "g1f3"));
    CHECK(!game_set_hint(&g, "g1g3"));
}

/* ----------------------------------------------------------- tracker, pieces */

static tag_uid_t uid_of(int n)
{
    return (tag_uid_t){.len = 7, .b = {4, (uint8_t)n, 1, 2, 3, 4, 5}};
}

static void test_tracker(void)
{
    static tracker_t t;
    tracker_reset(&t);
    tag_uid_t a = uid_of(1);
    CHECK(tracker_feed(&t, 8, READ_TAG, &a));
    CHECK(!tracker_feed(&t, 8, READ_NONE, NULL));
    CHECK(!tracker_feed(&t, 8, READ_NONE, NULL));
    CHECK(!tracker_feed(&t, 8, READ_TAG, &a));    /* one good read resets the count */
    CHECK(!tracker_feed(&t, 8, READ_NONE, NULL));
    CHECK(!tracker_feed(&t, 8, READ_FAULT, NULL));
    CHECK(!tracker_feed(&t, 8, READ_UNIDENTIFIED, NULL));
    CHECK(t.sq[8].occupied && t.sq[8].uid.len == 7);
    CHECK(!tracker_feed(&t, 16, READ_TAG, &a));   /* still read on 8: ignore */
    tracker_feed(&t, 8, READ_NONE, NULL);
    CHECK(tracker_feed(&t, 16, READ_TAG, &a));    /* now it has moved */
    CHECK(!t.sq[8].occupied && t.sq[16].occupied);

    static tracker_t full;
    static piece_table_t table;
    tracker_reset(&full);
    int bad = -1, n = 0;
    CHECK(!piece_table_learn_start(&table, &full, &bad) && bad == 0);
    for (int s = 0; s < 64; s++)
        if (SQ_RANK(s) < 2 || SQ_RANK(s) > 5) {
            tag_uid_t u = uid_of(100 + n++);
            tracker_feed(&full, s, READ_TAG, &u);
        }
    CHECK(piece_table_learn_start(&table, &full, &bad) && table.count == 32);
    uint8_t seen[64];
    position_t start;
    chess_start(&start);
    tracker_board(&full, &table, seen);
    CHECK(!memcmp(seen, start.sq, 64));
}

/* ----------------------------------------------------------- map, LEDs */

static void test_tile_map(void)
{
    int used[64] = {0};
    for (int t = 0; t < TILE_COUNT; t++)
        for (int c = 0; c < READERS_PER_TILE; c++) used[TILE_MAP[t].square_of_code[c]]++;
    for (int s = 0; s < 64; s++) CHECK(used[s] == 1);
    CHECK(TILE_MAP[0].exp_addr == 0 && !strcmp(TILE_MAP[0].name, "A1-D4"));
    CHECK(TILE_MAP[0].square_of_code[4] == square_parse("a1"));
    CHECK(TILE_MAP[0].led_count == 63);
    for (int i = 0; i < TILE_MAP[0].led_count; i++) {
        led_pos_t p = TILE_MAP[0].leds[i];
        CHECK(SQ_FILE(p.square) < 4 && SQ_RANK(p.square) < 4);
        CHECK(!(p.square == square_parse("d4") && p.corner == CORNER_NE));
    }
    int tile, code;
    tile_map_locate(square_parse("h8"), &tile, &code);
    CHECK(tile >= 0 && !strcmp(TILE_MAP[tile].name, "E5-H8"));
}

static int led_byte(const uint8_t *p)
{
    int v = 0;
    for (int i = 0; i < 4; i++) {
        CHECK((p[i] & 0x88) == 0x88 && (p[i] & 0x33) == 0);
        v = (v << 2) | ((p[i] >> 5) & 2) | ((p[i] >> 2) & 1);
    }
    return v;
}

static void test_leds(void)
{
    static led_frame_t f;
    static uint8_t buf[SK6812_BUF_BYTES];
    const tile_info_t *t = &TILE_MAP[0];
    int ma;
    memset(&f, 0, sizeof f);
    f.px[t->leds[0].square][t->leds[0].corner] = (rgb_t){0x12, 0xA5, 0x3C};
    size_t len = ledfx_encode(t, &f, 250, 100, buf, &ma);
    CHECK(len == 2 * SK6812_LATCH_BYTES + 63 * SK6812_BYTES_PER_LED);
    CHECK(led_byte(buf + SK6812_LATCH_BYTES) == 0xA5);          /* G first */
    CHECK(led_byte(buf + SK6812_LATCH_BYTES + 4) == 0x12);
    CHECK(led_byte(buf + SK6812_LATCH_BYTES + 8) == 0x3C);
    for (int i = 0; i < SK6812_LATCH_BYTES; i++) CHECK(!buf[i] && !buf[len - 1 - i]);

    memset(&f, 255, sizeof f);                                   /* everything white */
    ledfx_encode(t, &f, 250, 100, buf, &ma);
    CHECK(ma <= 250 && ma > 230);
    int r = led_byte(buf + SK6812_LATCH_BYTES + 4);
    ledfx_encode(t, &f, 10000, 100, buf, &ma);                   /* per-LED 70 % cap */
    CHECK(led_byte(buf + SK6812_LATCH_BYTES + 4) <= LED_SUM_MAX / 3);
    CHECK(led_byte(buf + SK6812_LATCH_BYTES + 4) > r);
    ledfx_encode(t, &f, 0, 100, buf, &ma);
    CHECK(led_byte(buf + SK6812_LATCH_BYTES) == 0);

    start_from(NULL);
    lift("b1");
    hold(1000);
    board_view_t v;
    game_view(&g, &v);
    ledfx_render(&v, g.seen, 100, 1, &f);
    CHECK(f.px[sq("c3")][0].g > 0);
    CHECK(f.px[sq("b3")][0].g == 0);
}

static void test_dns(void)
{
    static const uint8_t ip[4] = {192, 168, 4, 1};
    /* "connectivitycheck.gstatic.com" A IN, id 0x1234, recursion desired, with an EDNS record */
    uint8_t q[512] = {0x12, 0x34, 0x01, 0x00, 0, 1, 0, 0, 0, 0, 0, 1};
    int n = 12;
    const char *labels[] = {"connectivitycheck", "gstatic", "com"};
    for (int i = 0; i < 3; i++) { q[n++] = (uint8_t)strlen(labels[i]); memcpy(q + n, labels[i], strlen(labels[i])); n += (int)strlen(labels[i]); }
    q[n++] = 0; q[n++] = 0; q[n++] = 1; q[n++] = 0; q[n++] = 1;
    int qend = n;
    const uint8_t edns[11] = {0, 0, 41, 4, 0, 0, 0, 0, 0, 0, 0};
    memcpy(q + n, edns, sizeof edns); n += sizeof edns;
    int len = dns_answer(q, n, sizeof q, ip);
    CHECK(len == qend + 16);
    CHECK(q[0] == 0x12 && q[1] == 0x34);                 /* same id */
    CHECK(q[2] == 0x85 && q[3] == 0x80);                 /* response, authoritative, RD kept */
    CHECK(q[5] == 1 && q[7] == 1 && q[11] == 0);         /* 1 question, 1 answer, EDNS dropped */
    CHECK(q[qend] == 0xC0 && q[qend + 1] == 0x0C);       /* name points at the question */
    CHECK(!memcmp(q + qend + 12, ip, 4));
    /* AAAA: answered, but empty (so phones fall back to IPv4) */
    q[2] = 0x01; q[3] = 0; q[7] = 0; q[11] = 0; q[qend - 3] = 28;
    CHECK(dns_answer(q, qend, sizeof q, ip) == qend && q[7] == 0);
    /* responses, two questions and truncated packets get no reply */
    uint8_t r[64] = {0, 1, 0x81, 0x80, 0, 1};
    CHECK(dns_answer(r, 20, sizeof r, ip) == 0);
    uint8_t two[64] = {0, 1, 0x01, 0, 0, 2};
    CHECK(dns_answer(two, 20, sizeof two, ip) == 0);
    uint8_t cut[64] = {0, 1, 0x01, 0, 0, 1, 0, 0, 0, 0, 0, 0, 5, 'a', 'b'};
    CHECK(dns_answer(cut, 15, sizeof cut, ip) == 0);
    CHECK(dns_answer(cut, 8, sizeof cut, ip) == 0);
}

int main(void)
{
    test_perft();
    test_simple_move_and_takeback();
    test_capture_either_order();
    test_castling();
    test_slide_paused();
    test_en_passant_and_promotion();
    test_mate_illegal_restart();
    test_danger_and_hint();
    test_tracker();
    test_tile_map();
    test_leds();
    test_dns();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}
