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
#include "tuning.h"
#include "voicepack.h"
#include "eq.h"
#include <math.h>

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
    CHECK(t.sq[8].misses == 1);                   /* a garbled answer is not a good read */
    CHECK(!tracker_feed(&t, 8, READ_TAG, &a));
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

/* Noisy readers (Tile 1, 2026-12-23): a3 with nothing on it decoded noise as a
 * garbled answer on ~16 % of polls, d1 with its tag read it 76 % of polls,
 * answered garbled 22 % and was silent 2 %. */
static uint32_t lcg = 12345;
static int roll(void)                               /* 0..99 */
{
    lcg = lcg * 1103515245u + 12345u;
    return (int)((lcg >> 16) % 100);
}

static void test_tracker_noise(void)
{
    static tracker_t t;
    tag_uid_t a = uid_of(1);

    /* an empty noisy square never shows a piece */
    tracker_reset(&t);
    bool ghost = false;
    for (int i = 0; i < 200000; i++) {
        tracker_feed(&t, 20, roll() < 16 ? READ_UNIDENTIFIED : READ_NONE, NULL);
        ghost |= t.sq[20].occupied;
    }
    CHECK(!ghost);
    /* nor with noise in bursts, up to one short of the limit, faults in between */
    tracker_reset(&t);
    for (int i = 0; i < 1000; i++) {
        for (int k = 0; k < TRACKER_UNIDENT_TO_ADD - 1; k++) {
            tracker_feed(&t, 20, READ_UNIDENTIFIED, NULL);
            if (k == 3) tracker_feed(&t, 20, READ_FAULT, NULL);
        }
        tracker_feed(&t, 20, READ_NONE, NULL);
        ghost |= t.sq[20].occupied;
    }
    CHECK(!ghost);

    /* a real piece that never gives its UID still shows, after the limit */
    tracker_reset(&t);
    for (int k = 1; k < TRACKER_UNIDENT_TO_ADD; k++) CHECK(!tracker_feed(&t, 20, READ_UNIDENTIFIED, NULL));
    CHECK(tracker_feed(&t, 20, READ_UNIDENTIFIED, NULL));
    CHECK(t.sq[20].occupied && !t.sq[20].uid.len);
    for (int i = 0; i < 50; i++) tracker_feed(&t, 20, i % 10 ? READ_UNIDENTIFIED : READ_NONE, NULL);
    CHECK(t.sq[20].occupied);                       /* its answers keep it */

    /* a piece lifted off a noisy square goes within a few polls */
    int worst = 0;
    for (int trial = 0; trial < 2000; trial++) {
        tracker_reset(&t);
        tracker_feed(&t, 20, READ_TAG, &a);
        int n = 0;
        while (t.sq[20].occupied && n < 100) {
            tracker_feed(&t, 20, roll() < 16 ? READ_UNIDENTIFIED : READ_NONE, NULL);
            n++;
        }
        if (n > worst) worst = n;
    }
    CHECK(worst <= 10);                             /* 3 is the least, 2.5 s at worst */

    /* the reader's noise check: real ATQAs pass, nearly all random frames don't */
    const uint8_t ntag[2] = {0x44, 0x00}, mifare1k[2] = {0x04, 0x00}, desfire[2] = {0x44, 0x03};
    CHECK(tracker_atqa_valid(ntag, 2) && tracker_atqa_valid(mifare1k, 2) && tracker_atqa_valid(desfire, 2));
    CHECK(!tracker_atqa_valid(ntag, 1) && !tracker_atqa_valid(ntag, 3));
    const uint8_t bad[][2] = {{0x00, 0x00}, {0x46, 0x00}, {0x64, 0x00}, {0xC4, 0x00}, {0x44, 0x10}};
    for (int i = 0; i < 5; i++) CHECK(!tracker_atqa_valid(bad[i], 2));
    int pass = 0;
    for (int i = 0; i < 65536; i++) {
        uint8_t f[2] = {(uint8_t)i, (uint8_t)(i >> 8)};
        pass += tracker_atqa_valid(f, 2);
    }
    CHECK(pass == 5 * 3 * 16);                      /* 240 of 65536 two-byte frames */

    /* what the reader now sorts out as noise never adds, keeps or removes a piece */
    tracker_reset(&t);
    for (int i = 0; i < 1000; i++) tracker_feed(&t, 20, READ_NOISE, NULL);
    CHECK(!t.sq[20].occupied);
    for (int k = 1; k < TRACKER_UNIDENT_TO_ADD; k++) tracker_feed(&t, 20, READ_UNIDENTIFIED, NULL);
    tracker_feed(&t, 20, READ_NOISE, NULL);          /* breaks the run */
    CHECK(!tracker_feed(&t, 20, READ_UNIDENTIFIED, NULL) && !t.sq[20].occupied);
    tracker_reset(&t);
    tracker_feed(&t, 20, READ_TAG, &a);
    for (int i = 0; i < 1000; i++) tracker_feed(&t, 20, READ_NOISE, NULL);
    CHECK(t.sq[20].occupied && !t.sq[20].misses);   /* noise is not a miss */
    for (int i = 0; i < 2; i++) tracker_feed(&t, 20, READ_NONE, NULL);
    for (int i = 0; i < 20; i++) tracker_feed(&t, 20, READ_NOISE, NULL);
    CHECK(tracker_feed(&t, 20, READ_NONE, NULL) && !t.sq[20].occupied);   /* nor a good read */

    /* a piece on d1's reader stays put (by chance it drops about once in 9 hours) */
    tracker_reset(&t);
    tracker_feed(&t, 3, READ_TAG, &a);
    bool dropped = false;
    for (int i = 0; i < 20000; i++) {
        int r = roll();
        if (r < 76) tracker_feed(&t, 3, READ_TAG, &a);
        else if (r < 98) tracker_feed(&t, 3, READ_UNIDENTIFIED, NULL);
        else tracker_feed(&t, 3, READ_NONE, NULL);
        dropped |= !t.sq[3].occupied;
    }
    CHECK(!dropped);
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

/* The power-on ripple: red only, out from the USB-C socket, never all on, in budget */
static void test_ripple(void)
{
    static led_frame_t f;
    static uint8_t buf[SK6812_BUF_BYTES];
    float x, y;
    ledfx_led_mm(sq("a2"), CORNER_NW, &x, &y);                   /* D901 on A1-D4 */
    CHECK(fabsf(x - 8.75f) < 0.01f && fabsf(y - 91.25f) < 0.01f);
    ledfx_led_mm(sq("h8"), CORNER_SE, &x, &y);
    CHECK(fabsf(x - 391.25f) < 0.01f && fabsf(y - 358.75f) < 0.01f);

    static int first[64][4];
    memset(first, -1, sizeof first);
    int max_lit = 0, max_bright = 0, max_ma = 0, max_ma_full = 0, not_red = 0, late = 0;
    for (uint32_t t = 0; t <= LEDFX_RIPPLE_MS + 200; t += 10) {
        bool on = ledfx_ripple(t, &f);
        int lit = 0, bright = 0;
        for (int s = 0; s < 64; s++)
            for (int k = 0; k < 4; k++) {
                rgb_t c = f.px[s][k];
                if (c.g || c.b) not_red++;
                if (!c.r) continue;
                lit++;
                if (c.r >= 64) bright++;
                if (first[s][k] < 0) first[s][k] = (int)t;
            }
        if (t >= LEDFX_RIPPLE_MS && (on || lit)) late++;
        if (t < LEDFX_RIPPLE_MS - 500) CHECK(on);
        if (lit > max_lit) max_lit = lit;
        if (bright > max_bright) max_bright = bright;
        for (int tile = 0; tile < TILE_COUNT; tile++) {
            int ma;
            ledfx_encode(&TILE_MAP[tile], &f, 100000, 40, buf, &ma);    /* default brightness */
            if (ma > max_ma) max_ma = ma;
            ledfx_encode(&TILE_MAP[tile], &f, 100000, 100, buf, &ma);
            if (ma > max_ma_full) max_ma_full = ma;
        }
    }
    CHECK(!not_red);
    CHECK(!late);
    CHECK(max_lit < 256 / 2);                                    /* never all on */
    CHECK(max_bright < 256 / 4);                                 /* and only a ring bright */
    CHECK(max_ma <= 250);                                        /* the default budget never dims it */
    CHECK(max_ma_full <= 500);
    int never = 0, out_of_order = 0;
    float d[64][4];
    for (int s = 0; s < 64; s++)
        for (int k = 0; k < 4; k++) {
            if (first[s][k] < 0) never++;
            ledfx_led_mm(s, k, &x, &y);
            d[s][k] = sqrtf((x + 24.0f) * (x + 24.0f) + (y - 183.8f) * (y - 183.8f));
        }
    CHECK(!never);                                               /* reaches every LED */
    for (int a = 0; a < 256; a++)
        for (int b = 0; b < 256; b++)
            if (d[a >> 2][a & 3] > d[b >> 2][b & 3] + 12.0f && first[a >> 2][a & 3] <= first[b >> 2][b & 3])
                out_of_order++;
    CHECK(!out_of_order);                                        /* nearer LEDs light first */
    CHECK(first[sq("a4")][CORNER_NW] < 150);                     /* starts by the socket */
    CHECK(first[sq("h8")][CORNER_NE] > 1300);
    ledfx_ripple(112, &f);                                       /* the web app checks the same point */
    CHECK(abs(f.px[sq("a4")][CORNER_NW].r - 248) <= 1);
    printf("ripple: at most %d LEDs lit, %d over a quarter, %d mA per tile (%d at full brightness)\n", max_lit, max_bright, max_ma, max_ma_full);
}

/* The light check: one white band over every square in order, then dark */
static void test_sweep(void)
{
    static led_frame_t f;
    static int first[64];
    int max_lit = 0, late = 0, colour = 0;
    for (int s = 0; s < 64; s++) first[s] = -1;
    for (uint32_t t = 0; t <= LEDFX_SWEEP_MS + 100; t += 10) {
        bool on = ledfx_sweep(t, &f);
        int lit = 0;
        for (int s = 0; s < 64; s++) {
            rgb_t c = f.px[s][0];
            if (c.r != c.g || c.g != c.b || memcmp(&f.px[s][0], &f.px[s][3], sizeof c)) colour++;
            if (!c.r) continue;
            lit++;
            if (first[s] < 0) first[s] = (int)t;
        }
        if (t >= LEDFX_SWEEP_MS && (on || lit)) late++;
        if (lit > max_lit) max_lit = lit;
    }
    CHECK(!late && !colour);
    CHECK(max_lit <= 8);
    for (int s = 0; s < 64; s++) CHECK(first[s] >= 0);
    CHECK(first[sq("a1")] < first[sq("h1")] && first[sq("h1")] < first[sq("h2")]);
    CHECK(first[sq("h2")] < first[sq("a2")] && first[sq("a2")] < first[sq("a3")]);
    CHECK(first[sq("a8")] > 3000);
}

/* Setting up on an empty board: the 32 starting squares glow, nothing else */
static void test_setup_lights(void)
{
    static led_frame_t f;
    game_t e;
    game_init(&e);
    board_view_t v;
    game_view(&e, &v);
    CHECK(v.phase == GAME_SETUP);
    ledfx_render(&v, e.seen, 500, 1, &f);
    int lit = 0, wrong = 0;
    for (int s = 0; s < 64; s++) {
        int on = f.px[s][0].r > 0;
        lit += on;
        if (on != (SQ_RANK(s) < 2 || SQ_RANK(s) > 5)) wrong++;
    }
    CHECK(lit == 32 && !wrong);
}

/* A guided set-up: the step's square is bright, the others faint, and a new position forgets it */
static void test_guide(void)
{
    static led_frame_t f;
    game_t e;
    game_init(&e);
    position_t p;
    CHECK(chess_from_fen(&p, "8/8/8/8/8/K7/7R/k7 w - - 0 1"));
    game_setup(&e, &p);
    uint8_t seen[64] = {0};
    seen[sq("d4")] = p.sq[sq("a3")];                               /* the white king, two squares off */
    game_update(&e, seen, 10);
    CHECK(game_set_guide(&e, 1ULL << sq("a1")));
    board_view_t v;
    game_view(&e, &v);
    int now = 0, later = 0, off = 0, red = 0;
    for (uint32_t t = 0; t < 1200; t += 50) {
        ledfx_render(&v, e.seen, t, 1, &f);
        for (int k = 0; k < CORNERS_PER_SQUARE; k++) if (f.px[sq("a1")][k].g > now) now = f.px[sq("a1")][k].g;
        if (f.px[sq("h2")][0].g > later) later = f.px[sq("h2")][0].g;
        if (f.px[sq("d4")][0].r > red) red = f.px[sq("d4")][0].r;
        off |= f.px[sq("e5")][0].r | f.px[sq("d4")][0].g;
    }
    CHECK(now > 150 && later > 0 && later < 30 && red > 0 && red < 30 && !off);
    CHECK(game_set_guide(&e, (1ULL << sq("d4")) | (1ULL << sq("a3"))));  /* move it from d4 to a3 */
    game_view(&e, &v);
    ledfx_render(&v, e.seen, 500, 1, &f);
    CHECK(f.px[sq("d4")][0].r > 100 && !f.px[sq("d4")][0].g);
    CHECK(f.px[sq("a1")][0].g < 30);
    CHECK(game_set_guide(&e, 0));                                  /* off: all alike again */
    game_view(&e, &v);
    ledfx_render(&v, e.seen, 1200, 1, &f);
    CHECK(f.px[sq("a1")][0].g == f.px[sq("h2")][0].g && f.px[sq("a1")][0].g > 60);
    game_set_guide(&e, 1ULL << sq("a1"));
    game_setup(&e, &p);
    game_view(&e, &v);
    CHECK(!v.guide);
    memcpy(seen, p.sq, 64);
    game_update(&e, seen, 100);
    CHECK(game_update(&e, seen, 100 + GAME_SETUP_SETTLE_MS).kind == EV_GAME_START);
    CHECK(!game_set_guide(&e, 1));                                 /* only while setting up */
}

/* After a show: dark, then dim, then bright, then the breathing goes on unscaled */
static void test_fade_in(void)
{
    static led_frame_t f;
    game_t e;
    game_init(&e);
    board_view_t v;
    game_view(&e, &v);
    int a1 = sq("a1"), prev = -1, rising = 1;
    for (uint32_t t = 0; t <= 1200; t += 50) {
        ledfx_render(&v, e.seen, t, 1, &f);
        ledfx_fade(&f, t);
        int r = f.px[a1][0].r;
        if (t == 0) CHECK(r == 0);
        if (t == 300) CHECK(r > 0 && r < 30);                       /* dim */
        if (r < prev) rising = 0;
        prev = r;
    }
    CHECK(rising);                                               /* swells all the way */
    CHECK(prev >= 85);                                           /* bright: C_PLACE is 90 */
    ledfx_render(&v, e.seen, 2000, 1, &f);
    led_frame_t g = f;
    ledfx_fade(&f, 2000);
    CHECK(!memcmp(&f, &g, sizeof f));                             /* after the fade, untouched */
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

/* ---- voice pack ---- */

typedef struct { int voice; const char *key, *event; int kind; } tclip_t;

static void put16(uint8_t *p, unsigned v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
static void put32(uint8_t *p, uint32_t v) { for (int i = 0; i < 4; i++) p[i] = (uint8_t)(v >> (8 * i)); }

/* A small pack like make_voice_pack.py writes: every clip is 2 samples */
static size_t build_pack(uint8_t *out, const char *const *voices, int nv, const tclip_t *c, int nc)
{
    uint32_t tables = VP_HEADER_SIZE + nv * VP_VOICE_SIZE + nc * VP_CLIP_SIZE;
    char strings[2048];
    uint32_t slen = 1, koff[64], eoff[64];
    strings[0] = 0;
    for (int i = 0; i < nc; i++) {
        char norm[160];
        vpack_norm(c[i].key, norm, sizeof norm);
        koff[i] = slen;
        strcpy(strings + slen, norm);
        slen += (uint32_t)strlen(norm) + 1;
        eoff[i] = 0xFFFFFFFFu;
        if (c[i].event) { eoff[i] = slen; strcpy(strings + slen, c[i].event); slen += (uint32_t)strlen(c[i].event) + 1; }
    }
    uint32_t data_off = tables + slen;
    memset(out, 0, data_off + nc * 5);
    memcpy(out, "CBV1", 4);
    put16(out + 4, 1); put16(out + 6, 16000); put16(out + 8, (unsigned)nv);
    put32(out + 12, (uint32_t)nc); put32(out + 16, tables); put32(out + 20, slen);
    put32(out + 24, data_off); put32(out + 28, (uint32_t)nc * 5);
    for (int v = 0; v < nv; v++) {
        uint8_t *p = out + VP_HEADER_SIZE + v * VP_VOICE_SIZE;
        strncpy((char *)p, voices[v], 16);
        uint32_t first = 0, count = 0;
        for (int i = 0; i < nc; i++) if (c[i].voice == v) { if (!count) first = (uint32_t)i; count++; }
        put32(p + 16, first); put32(p + 20, count);
    }
    for (int i = 0; i < nc; i++) {
        uint8_t *p = out + VP_HEADER_SIZE + nv * VP_VOICE_SIZE + i * VP_CLIP_SIZE;
        put32(p, koff[i]); put32(p + 4, eoff[i]); put32(p + 8, (uint32_t)i * 5); put32(p + 12, 2);
        p[16] = (uint8_t)c[i].kind;
    }
    memcpy(out + tables, strings, slen);
    return data_off + nc * 5;
}

static void test_voice_norm(void)
{
    char b[96];
    vpack_norm("Let\xE2\x80\x99s go!", b, sizeof b);            CHECK(!strcmp(b, "lets go"));
    vpack_norm("What a [bleep:damn] move!", b, sizeof b);       CHECK(!strcmp(b, "what a bleep move"));
    vpack_norm("[bleep:heck]!", b, sizeof b);                   CHECK(!strcmp(b, "bleep"));
    vpack_norm("  Knight takes g4, check  ", b, sizeof b);      CHECK(!strcmp(b, "knight takes g4 check"));
    vpack_norm("Rook's \xE2\x80\x94 \xC3\x89t\xC3\xA9...", b, sizeof b); CHECK(!strcmp(b, "rooks t"));
    vpack_norm("abcdef", b, 4);                                 CHECK(!strcmp(b, "abc"));
}

static void test_voice_resolve(void)
{
    static const char *const V[] = {"pbp", "zen"};
    static const tclip_t C[] = {
        {0, "knight to", 0, VP_KIND_WORD}, {0, "knight", 0, VP_KIND_WORD}, {0, "takes", 0, VP_KIND_WORD},
        {0, "g4", 0, VP_KIND_WORD}, {0, "check", 0, VP_KIND_WORD}, {0, "e pawn takes", 0, VP_KIND_WORD},
        {0, "d5", 0, VP_KIND_WORD}, {0, "promotes to", 0, VP_KIND_WORD}, {0, "queen", 0, VP_KIND_WORD},
        {0, "Let\xE2\x80\x99s go!", "start", VP_KIND_LINE}, {0, "Oh no. That hurt.", "theyCapture", VP_KIND_LINE},
        {0, "What a [bleep:damn] move!", "blunder", VP_KIND_LINE}, {0, "Here we go.", "start", VP_KIND_LINE},
        {1, "knight to", 0, VP_KIND_WORD},
    };
    static uint8_t pack[4096];
    size_t len = build_pack(pack, V, 2, C, (int)(sizeof C / sizeof C[0]));
    vpack_t v;
    CHECK(vpack_index_size(pack, len) > 0);
    CHECK(vpack_open(&v, pack, len));
    CHECK(v.rate == 16000 && v.voices == 2 && v.clips == 14);
    CHECK(vpack_voice(&v, "zen") == 1 && vpack_voice(&v, "opera") == -1);
    CHECK(!strcmp(vpack_voice_id(&v, 0), "pbp"));
    CHECK(!vpack_index_size((const uint8_t *)"CBV2xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx", 36));

    int32_t it[VP_MAX_ITEMS];
    int n = vpack_resolve(&v, 0, "Knight to g4.", it, VP_MAX_ITEMS);
    CHECK(n == 3 && it[0] == 0 && it[1] == -VP_GAP_WORD_MS && it[2] == 3);
    n = vpack_resolve(&v, 0, "Knight takes g4, check", it, VP_MAX_ITEMS);
    CHECK(n == 7 && it[0] == 1 && it[2] == 2 && it[4] == 3 && it[6] == 4);
    n = vpack_resolve(&v, 0, "e pawn takes d5, promotes to queen, check", it, VP_MAX_ITEMS);
    CHECK(n == 9 && it[0] == 5 && it[2] == 6 && it[4] == 7 && it[6] == 8 && it[8] == 4);
    n = vpack_resolve(&v, 0, "Knight to g4. Let's go!", it, VP_MAX_ITEMS);
    CHECK(n == 5 && it[2] == 3 && it[3] == -VP_GAP_SENTENCE_MS && it[4] == 9);
    n = vpack_resolve(&v, 0, "Oh no. That hurt.", it, VP_MAX_ITEMS);           /* one line, two sentences */
    CHECK(n == 1 && it[0] == 10);
    n = vpack_resolve(&v, 0, "What a [bleep:damn] move!", it, VP_MAX_ITEMS);
    CHECK(n == 1 && it[0] == 11);
    CHECK(vpack_resolve(&v, 0, "Knight to g4. Something new.", it, VP_MAX_ITEMS) == -1);
    CHECK(vpack_resolve(&v, 1, "Knight to g4.", it, VP_MAX_ITEMS) == -1);     /* zen has no g4 */
    CHECK(vpack_resolve(&v, 0, "...", it, VP_MAX_ITEMS) == -1);
    CHECK(vpack_resolve(&v, 0, "Knight to g4.", it, 2) == -1);                /* no room */
    int e = vpack_event(&v, 0, "start", 0), f = vpack_event(&v, 0, "start", 1);
    CHECK(e == 9 && f == 12);
    CHECK(vpack_event(&v, 0, "win", 3) == -1 && vpack_event(&v, 1, "start", 0) == -1);
    vp_clip_t c;
    CHECK(vpack_clip(&v, 13, &c) && c.samples == 2 && !strcmp(vpack_str(&v, c.key), "knight to"));
}

static void test_move_words(void)
{
    static const struct { const char *fen, *move, *words; } T[] = {
        {"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "e2e4", "Pawn to e4"},
        {"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "g1f3", "Knight to f3"},
        {"4k3/8/8/8/8/5N2/8/1N2K3 w - - 0 1", "b1d2", "Knight from b to d2"},
        {"4k3/8/8/8/8/8/8/R3K3 w Q - 0 1", "e1c1", "Castles queenside"},
        {"4k3/8/8/8/8/8/8/4K2R w K - 0 1", "e1g1", "Castles kingside"},
        {"1n2k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7b8q", "a pawn takes b8, promotes to queen, check"},
        {"rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2", "d8h4", "Queen to h4, checkmate"},
        {"4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1", "e4d5", "e pawn takes d5"},
        {"4k3/8/8/R7/8/8/8/R3K3 w - - 0 1", "a1a3", "Rook from 1 to a3"},
    };
    for (unsigned i = 0; i < sizeof T / sizeof T[0]; i++) {
        position_t p, q;
        move_t m;
        char buf[80];
        CHECK(chess_from_fen(&p, T[i].fen));
        CHECK(chess_parse_move(&p, T[i].move, &m));
        q = p;
        chess_make(&q, m);
        chess_move_words(&p, m, chess_status(&q), buf, sizeof buf);
        if (strcmp(buf, T[i].words)) printf("  move words: got \"%s\", want \"%s\"\n", buf, T[i].words);
        CHECK(!strcmp(buf, T[i].words));
    }
}

static void test_adpcm(void)
{
    enum { N = 1600 };
    static int16_t in[N], out[N];
    static uint8_t code[N / 2];
    for (int i = 0; i < N; i++) in[i] = (int16_t)(10000 * sin(6.2831853 * 440 * i / 16000.0));
    adpcm_t e = {0, 0}, d = {0, 0};
    adpcm_encode(&e, in, N, code);
    int phase = 0;
    adpcm_decode(&d, code, 701, out, &phase);           /* in two parts, odd split */
    adpcm_decode(&d, code + 350, N - 701, out + 701, &phase);
    double sig = 0, err = 0;
    for (int i = 100; i < N; i++) { sig += (double)in[i] * in[i]; err += (double)(in[i] - out[i]) * (in[i] - out[i]); }
    CHECK(10 * log10(sig / err) > 20);
    CHECK(d.pred == e.pred && d.index == e.index);
    /* the same codes through make_voice_pack.py's decoder (tools/voice) */
    static const uint8_t V[] = {0x17, 0x3c, 0x80, 0xf2, 0x45, 0x9e, 0x07, 0x7a};
    static const int16_t WANT[] = {11, 17, 2, 16, 18, 17, 24, 2, 36, 77, 5, -25, 111, 130, 42, 285};
    int16_t got[16];
    adpcm_t s = {0, 0};
    phase = 0;
    adpcm_decode(&s, V, 16, got, &phase);
    CHECK(!memcmp(got, WANT, sizeof got));
}

/* what Tile 1's readers read on 2026-12-25, '*' = every time */
static int middle_of(const char *map, int *lo, int *hi)
{
    bool pass[32];
    int n = (int)strlen(map);
    for (int i = 0; i < n; i++) pass[i] = map[i] == '*';
    return tuning_middle(pass, n, lo, hi);
}

static void test_tuning(void)
{
    int lo = -9, hi = -9;
    CHECK(middle_of("....********...", &lo, &hi) == 7 && lo == 4 && hi == 11);     /* a healthy square */
    CHECK(middle_of("...........**..", &lo, &hi) == 11 && lo == 11 && hi == 12);   /* b1: the stronger of two */
    CHECK(middle_of("...........*...", &lo, &hi) == 11 && lo == 11 && hi == 11);   /* a3: only one */
    CHECK(middle_of(".........***...", &lo, &hi) == 10 && lo == 9 && hi == 11);    /* d1 */
    CHECK(middle_of("***********.....", &lo, &hi) == 5 && lo == 0 && hi == 10);    /* gain, from the top */
    CHECK(middle_of("**.*****..***", &lo, &hi) == 5 && lo == 3 && hi == 7);        /* the longest run wins */
    CHECK(middle_of("**..**", &lo, &hi) == 0 && lo == 0 && hi == 1);              /* equal: the first */
    CHECK(middle_of("***", NULL, NULL) == 1);
    lo = hi = -9;
    CHECK(middle_of("...............", &lo, &hi) == -1 && lo == -9 && hi == -9);   /* no tag */
    CHECK(middle_of("", &lo, &hi) == -1);
}

/* one tone through the equaliser: its level out over in, in dB, once settled */
static float eq_gain_db(const eq_settings_t *set, float hz, float amp, float *top, float *mean_rms)
{
    static int16_t in[16000], out[16000];
    eq_t e;
    eq_build(&e, set, 16000);
    for (int i = 0; i < 16000; i++) in[i] = (int16_t)(amp * sinf(6.2831853f * hz * i / 16000));
    eq_run(&e, in, out, 16000, 1.0f, 29490.0f, 12779.0f);
    double a = 0, b = 0;
    float peak = 0;
    for (int i = 8000; i < 16000; i++) { a += (double)in[i] * in[i]; b += (double)out[i] * out[i]; }
    for (int i = 0; i < 16000; i++) if (fabsf((float)out[i]) > peak) peak = fabsf((float)out[i]);
    if (top) *top = peak;
    if (mean_rms) *mean_rms = (float)sqrt(b / 8000);
    return 10.0f * (float)log10(b / a);
}

static void test_equaliser(void)
{
    eq_settings_t def, flat;
    eq_default(&def);
    eq_flat(&flat);
    /* flat: only the bass cut */
    CHECK(fabsf(eq_gain_db(&flat, 1500, 3000, NULL, NULL)) < 0.3f);
    CHECK(eq_gain_db(&flat, 100, 3000, NULL, NULL) < -40);
    /* the default lifts 3.9 kHz about 4 dB and eases 900 Hz */
    float high = eq_gain_db(&def, 3900, 3000, NULL, NULL), mid = eq_gain_db(&def, 900, 3000, NULL, NULL);
    CHECK(high > 3.0f && high < 4.5f);
    CHECK(mid > -2.6f && mid < -1.4f);
    CHECK(eq_gain_db(&def, 7900, 3000, NULL, NULL) < -10);
    /* every band as high as it goes: the peaks and the average still stay inside the speaker's limits */
    eq_settings_t loud = def;
    for (int i = 0; i < EQ_BANDS; i++) loud.gain[i] = EQ_DB_MAX;
    float top, rms;
    eq_gain_db(&loud, 3900, 30000, &top, &rms);
    CHECK(top <= 29491);
    CHECK(rms < 12779 * 1.02f);
    /* parsing, formatting, ranges */
    char *ok[] = {"250", "1", "-2", "3", "-4", "5", "6000"}, *bad[] = {"250", "x", "0", "0", "0", "0", "6000"};
    char *wild[] = {"5", "40", "-40", "0", "0", "0", "99999"};
    eq_settings_t s;
    char text[64];
    CHECK(eq_parse(&s, 7, ok));
    eq_format(&s, text, sizeof text);
    CHECK(!strcmp(text, "250 1 -2 3 -4 5 6000"));
    CHECK(!eq_parse(&s, 7, bad) && !eq_parse(&s, 6, ok));
    CHECK(eq_parse(&s, 7, wild));
    CHECK(s.hp_hz == EQ_HP_MIN && s.gain[0] == EQ_DB_MAX && s.gain[1] == -EQ_DB_MAX && s.lp_hz == EQ_LP_OFF);
}

int main(void)
{
    test_perft();
    test_equaliser();
    test_simple_move_and_takeback();
    test_capture_either_order();
    test_castling();
    test_slide_paused();
    test_en_passant_and_promotion();
    test_mate_illegal_restart();
    test_danger_and_hint();
    test_tracker();
    test_tracker_noise();
    test_tile_map();
    test_leds();
    test_ripple();
    test_sweep();
    test_setup_lights();
    test_guide();
    test_fade_in();
    test_dns();
    test_voice_norm();
    test_voice_resolve();
    test_move_words();
    test_adpcm();
    test_tuning();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}
