#include "console.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "app.h"
#include "audio.h"
#include "bus.h"
#include "calibrate.h"
#include "esp_console.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "health.h"
#include "voice.h"
#include "net.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "scanner.h"
#include "st25r100.h"
#include "store.h"
#include "tuning.h"

static int arg_square(const char *s)
{
    int sq = square_parse(s);
    if (sq < 0) printf("'%s' is not a square\n", s);
    return sq;
}

static bool arg_onoff(int argc, char **argv, bool *on)
{
    if (argc == 2 && !strcmp(argv[1], "on")) *on = true;
    else if (argc == 2 && !strcmp(argv[1], "off")) *on = false;
    else {
        printf("use: %s on|off\n", argv[0]);
        return false;
    }
    return true;
}

/* Poking a reader while the scanner runs would be undone straight away. */
static bool scan_must_be_off(void)
{
    if (app.scanning) printf("run 'scan off' first\n");
    return !app.scanning;
}

static uint8_t present_mask_has(int sq)
{
    int tile, code;
    tile_map_locate(sq, &tile, &code);
    if (bus_present() & (1 << tile)) return 1;
    printf("tile %s is not there\n", TILE_MAP[tile].name);
    return 0;
}

/* ------------------------------------------------------------- bring-up */

static int cmd_status(int argc, char **argv)
{
    static const char *const PHASE[] = {"waiting for the pieces to be set up", "playing", "over"};
    restart_t r;
    health_log(&r, 1);
    char d[24];
    printf("start %u: %s, up %s", (unsigned)r.boot, health_reason_name(r.reason),
           health_duration((uint32_t)(esp_timer_get_time() / 1000000), d, sizeof d));
    if (r.prev_known) printf("; the run before lasted %s", health_duration(r.prev_up_s, d, sizeof d));
    printf("   ('restarts' lists the last %d)\n", HEALTH_LOG);
    for (int t = 0; t < TILE_COUNT; t++)
        printf("tile %s (expander %u): %s, %u LEDs, ~%d mA\n", TILE_MAP[t].name, TILE_MAP[t].exp_addr,
               bus_present() & (1 << t) ? "present" : "absent", TILE_MAP[t].led_count, app.led_ma[t]);
    printf("readers working: %d   scan: %s, round %u, %u field(s)   bus errors: %u\n",
           scanner_working_readers(), app.scanning ? "on" : "off", (unsigned)app.rounds,
           app.settings.fields, (unsigned)bus_error_count());
    int limited = 0;
    for (int s = 0; s < SQUARE_COUNT; s++) limited += readers[s].limit > 0;
    printf("drive limit: on %d of %d squares ('limit' shows them)\n", limited, SQUARE_COUNT);
    printf("pieces known: %u   volume %u   LED brightness %u%%, budget %u mA/tile, danger %s\n",
           app.pieces.count, app.settings.volume, app.settings.brightness,
           app.settings.led_budget_ma, app.settings.show_danger ? "on" : "off");
    char fen[96];
    chess_to_fen(&app.game.pos, fen, sizeof fen);
    printf("game: %s\nfen: %s\n", PHASE[app.game.phase], fen);
    return 0;
}

static int cmd_selftest(int argc, char **argv)
{
    uint8_t mask = bus_probe_tiles();
    if (!mask) {
        printf("no tile expander answers: check +5V, the link pads and the SPI lines\n");
        return 1;
    }
    for (int t = 0; t < TILE_COUNT; t++) {
        if (!(mask & (1 << t))) continue;
        int good = scanner_bring_up_tile(t);
        printf("tile %s: %d/16\n", TILE_MAP[t].name, good);
        for (int c = 0; c < READERS_PER_TILE; c++) {
            int sq = TILE_MAP[t].square_of_code[c];
            const reader_t *r = &readers[sq];
            char name[3];
            square_name(sq, name);
            printf("  %s (Y%-2d) id %02X  %s  regc %u  d_res %u  brownouts %u\n", name, c, r->id,
                   r->ok ? "ok  " : (r->id == 0 || r->id == 0xFF) ? "NO ANSWER" : "FAILED",
                   r->regc, r->tune.dres, (unsigned)r->brownouts);
        }
    }
    return 0;
}

static int cmd_scan(int argc, char **argv)
{
    bool on;
    if (!arg_onoff(argc, argv, &on)) return 1;
    app_set_scanning(on);
    return 0;
}

static int cmd_watch(int argc, char **argv)
{
    bool on;
    if (!arg_onoff(argc, argv, &on)) return 1;
    app.watching = on;
    return 0;
}

static int cmd_board(int argc, char **argv)
{
    uint8_t board[SQUARE_COUNT];
    tracker_board(&app.tracker, &app.pieces, board);
    for (int r = 7; r >= 0; r--) {
        printf("%d ", r + 1);
        for (int f = 0; f < 8; f++) {
            int s = SQ(f, r);
            printf(" %c", app.tracker.sq[s].fault ? '!' : chess_piece_char(board[s]));
        }
        printf("\n");
    }
    printf("   a b c d e f g h      ('?' unknown tag, '!' reader not working)\n");
    return 0;
}

static int cmd_stats(int argc, char **argv)
{
    printf("square  polls   tags errors  noise brownouts lost-settings d_res gain\n");
    for (int s = 0; s < SQUARE_COUNT; s++) {
        if (!readers[s].polls) continue;
        char name[3];
        square_name(s, name);
        printf("%s  %8u %6u %6u %6u %9u %13u %5u %4u%s\n", name, (unsigned)readers[s].polls,
               (unsigned)readers[s].tags, (unsigned)readers[s].errors, (unsigned)readers[s].noise,
               (unsigned)readers[s].brownouts,
               (unsigned)readers[s].resets, readers[s].tune.dres, readers[s].tune.gain,
               readers[s].calibrated ? "" : "  not calibrated");
    }
    return 0;
}

static int cmd_reg(int argc, char **argv)
{
    if (argc < 3) {
        printf("use: reg <square> <reg hex> [value hex]\n");
        return 1;
    }
    int sq = arg_square(argv[1]);
    if (sq < 0 || !scan_must_be_off() || !present_mask_has(sq)) return 1;
    uint8_t reg = (uint8_t)strtoul(argv[2], NULL, 16) & 0x7F;
    if (argc > 3) st_write(sq, reg, (uint8_t)strtoul(argv[3], NULL, 16));
    printf("reg %02X = %02X\n", reg, st_read(sq, reg));
    bus_deselect();
    return 0;
}

static int cmd_diag(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "off")) {
        printf(bus_is_held() ? "released\n" : "nothing was held\n");
        bus_release();
        return 0;
    }
    int sq = argc >= 2 ? arg_square(argv[1]) : 0;
    if (sq < 0) return 1;
    int tile, code;
    tile_map_locate(sq, &tile, &code);
    if (tile < 0) return 1;
    if (argc == 3 && !strcmp(argv[2], "hold")) {
        if (!scan_must_be_off()) return 1;
        bus_hold(tile, code);
        if (!bus_is_held()) { printf("could not select that reader's tile\n"); return 1; }
        /* reader n is row-major from the tile's NW square; U4 pins 1-11 = Y0-Y10,
         * 13-17 = Y11-Y15 */
        int f = sq % 8 % 4, r = sq / 8 % 4, n = (3 - r) * 4 + f + 1;
        int ypin = code <= 10 ? code + 1 : code + 2;
        printf("holding square %c%d selected (reader U%d01, decoder output Y%d) until 'diag off'.\n"
               "LEDs are paused. With a meter, black probe on ground (the USB-C shell), expect:\n"
               "  U5 pin 9 and pin 8 (reader select in and out)  0 V\n"
               "  U4 pin 19 (E2) and pin 18 (E1)                 0 V\n"
               "  U4 pin %-2d (Y%-2d, this reader's BSS)           0 V\n"
               "  any other U4 output, e.g. pin %-2d              3.3 V\n"
               "  U4 pin 24, U5 pin 14 (their supply)            3.3 V\n"
               "  reader U%d01's capacitors C%d27, C%d15 (supply) 3.3 V\n",
               'a' + sq % 8, sq / 8 + 1, n, code, ypin, code, ypin == 1 ? 2 : 1, n, n, n);
        return 0;
    }
    if (argc == 3 && !strcmp(argv[2], "timing")) {
        if (!scan_must_be_off()) return 1;
        bus_diag_timing(tile, code);
        return 0;
    }
    bus_diag(tile, code);
    return 0;
}

static int cmd_dump(int argc, char **argv)
{
    int sq = argc == 2 ? arg_square(argv[1]) : -1;
    if (sq < 0 || !scan_must_be_off() || !present_mask_has(sq)) return 1;
    for (int reg = 0; reg < 0x40; reg++)
        printf("%s%02X%s", reg % 8 ? " " : "", st_read(sq, (uint8_t)reg), reg % 8 == 7 ? "\n" : "");
    bus_deselect();
    return 0;
}

static int cmd_field(int argc, char **argv)
{
    if (argc != 3) {
        printf("use: field <square> on|off\n");
        return 1;
    }
    int sq = arg_square(argv[1]);
    if (sq < 0 || !scan_must_be_off() || !present_mask_has(sq)) return 1;
    if (!strcmp(argv[2], "on")) {
        st_wake(sq);
        vTaskDelay(pdMS_TO_TICKS(2));
        if (!st_ready(sq)) printf("reader not ready (run selftest)\n");
        st_field(sq, true);
    } else {
        st_field(sq, false);
        st_sleep(sq);
    }
    bus_deselect();
    return 0;
}

static int cmd_poll(int argc, char **argv)
{
    if (argc < 2) {
        printf("use: poll <square> [times]\n");
        return 1;
    }
    int sq = arg_square(argv[1]), times = argc > 2 ? atoi(argv[2]) : 10, hits = 0;
    if (sq < 0 || !scan_must_be_off() || !present_mask_has(sq)) return 1;
    if (times < 1 || times > 500) times = 10;
    tag_uid_t uid = {0}, last = {0};
    for (int i = 0; i < times; i++) {
        st_wake(sq);
        vTaskDelay(pdMS_TO_TICKS(2));
        if (!st_ready(sq)) break;
        st_field(sq, true);
        vTaskDelay(pdMS_TO_TICKS(6));
        if (st_field_survived(sq) && st_poll_tag(sq, &uid) == READ_TAG) {
            hits++;
            last = uid;
        }
        st_field(sq, false);
        st_sleep(sq);
    }
    bus_deselect();
    printf("%d of %d read", hits, times);
    if (hits) {
        printf(", uid ");
        for (int i = 0; i < last.len; i++) printf("%02X", last.b[i]);
    }
    printf("\n");
    return 0;
}

static void say_if_limited(int sq, int dres)
{
    if (dres < readers[sq].limit)
        printf("d_res %d is stronger than this square's limit: using %u ('limit' changes it)\n",
               dres, readers[sq].limit);
}

/* Readers with the charging capacitors must not be driven hard (DRIVE_LIMIT in
 * st25r100.h). Takes effect at once and is kept. */
static void set_limit(int from, int to, int only_tile, uint8_t limit)
{
    bool scanning = app.scanning;
    app_set_scanning(false);
    for (int s = from; s <= to; s++) {
        int tile, code;
        tile_map_locate(s, &tile, &code);
        if ((only_tile >= 0 && tile != only_tile) || readers[s].limit == limit) continue;
        readers[s].limit = limit;
        if (bus_present() & (1 << tile)) st_bring_up(s);
    }
    bus_deselect();
    store_save_limits();
    app_set_scanning(scanning);
}

static int cmd_limit(int argc, char **argv)
{
    int n = -1;
    char *end;
    if (argc == 3) {
        n = (int)strtol(argv[2], &end, 10);
        if (end == argv[2] || *end) n = -1;
    }
    if (argc != 1 && (n < 0 || n > 14)) {
        printf("use: limit [<square>|<tile, e.g. A1-D4>|all <0..14>]\n"
               "     the strongest d_res allowed: %d for the charging capacitors (100p/47p), 0 = no limit\n", DRIVE_LIMIT);
        return 1;
    }
    if (argc == 3) {
        int tile = TILE_COUNT - 1;
        while (tile >= 0 && strcmp(argv[1], TILE_MAP[tile].name)) tile--;
        if (tile >= 0 || !strcmp(argv[1], "all")) set_limit(0, SQUARE_COUNT - 1, tile, (uint8_t)n);
        else {
            int sq = arg_square(argv[1]);
            if (sq < 0) return 1;
            set_limit(sq, sq, -1, (uint8_t)n);
        }
    }
    for (int r = 7; r >= 0; r--) {
        printf("%d ", r + 1);
        for (int f = 0; f < 8; f++) printf(" %2u", readers[SQ(f, r)].limit);
        printf("\n");
    }
    printf("    a  b  c  d  e  f  g  h     (the strongest d_res allowed, 0 = no limit)\n");
    return 0;
}

static int cmd_dres(int argc, char **argv)
{
    int sq = argc >= 2 ? arg_square(argv[1]) : -1;
    if (sq < 0) {
        printf("use: dres <square> [0..14]   (driver resistance: 0 = full drive)\n");
        return 1;
    }
    if (argc == 3) {
        if (!scan_must_be_off() || !present_mask_has(sq)) return 1;
        int n = atoi(argv[2]);
        n = n < 0 ? 0 : n > 14 ? 14 : n;
        say_if_limited(sq, n);
        readers[sq].home.dres = tuning_limited((uint8_t)n, readers[sq].limit);   /* until the next start */
        bool ok = st_bring_up(sq);                  /* goes weaker if the field resets the chip */
        bus_deselect();
        printf("%s: %s at d_res %d\n", argv[1], ok ? "ok" : "FAILED", readers[sq].tune.dres);
        return ok ? 0 : 1;
    }
    printf("%s: d_res %d\n", argv[1], readers[sq].tune.dres);
    return 0;
}

static int cmd_iq(int argc, char **argv)
{
    int sq = argc == 2 ? arg_square(argv[1]) : -1;
    if (sq < 0) {
        printf("use: iq <square>   (the reader's own field at each d_res)\n");
        return 1;
    }
    if (!scan_must_be_off() || !present_mask_has(sq)) return 1;
    st_iq_sweep(sq);
    bus_deselect();
    return 0;
}

/* Without a square: every square that shows a tag. A square at a time over Wi-Fi
 * keeps the web page answering. */
static int cmd_calibrate(int argc, char **argv)
{
    if (argc == 3 && !strcmp(argv[1], "forget")) {
        bool all = !strcmp(argv[2], "all");
        int sq = all ? 0 : arg_square(argv[2]);
        if (sq < 0) return 1;
        for (int s = all ? 0 : sq; s < (all ? SQUARE_COUNT : sq + 1); s++) {
            readers[s].calibrated = false;
            readers[s].home = TUNE_DEFAULT;
        }
        store_save_tuning();
        printf("forgotten; restart, or run selftest, to go back to the default\n");
        return 0;
    }
    int only = argc == 2 ? arg_square(argv[1]) : -1;
    if (argc > 2 || (argc == 2 && only < 0)) return 1;
    if (only >= 0 && !present_mask_has(only)) return 1;
    bool scanning = app.scanning;
    app_set_scanning(false);
    printf("square  drive (works)   gain (works)       ready    check\n");
    for (int s = 0; s < SQUARE_COUNT; s++) {
        if (only >= 0 ? s != only : !app.tracker.sq[s].occupied || !readers[s].ok) continue;
        char name[3];
        square_name(s, name);
        calibration_t c;
        if (!calibrate_square(s, &c)) {
            printf("%s      no setting read the tag every time: left at %u\n", name, readers[s].tune.dres);
            continue;
        }
        readers[s].calibrated = true;
        store_save_tuning();                        /* one at a time: a restart loses only this one */
        printf("%s      %2u   (%2d-%2d)   %2d dB (%2d to %2d)   %d ms   %u of %u, supply %d.%02d V\n", name,
               c.tune.dres, c.d_lo, c.d_hi, 46 - 3 * c.tune.gain, 46 - 3 * c.g_hi, 46 - 3 * c.g_lo,
               c.ready_ms, c.check.tag, c.check.n, (262 + 8 * c.check.regc) / 100, (262 + 8 * c.check.regc) % 100);
    }
    bus_deselect();
    app_set_scanning(scanning);
    return 0;
}

static int cmd_trial(int argc, char **argv)
{
    int sq = argc == 6 ? arg_square(argv[1]) : -1;
    if (sq < 0) {
        printf("use: trial <square> <reads> <d_res 0..14> <gain 0..15> <settle ms>\n");
        return 1;
    }
    if (!scan_must_be_off() || !present_mask_has(sq)) return 1;
    tune_t tune = {(uint8_t)(atoi(argv[3]) & 15), (uint8_t)(atoi(argv[4]) & 15)};
    trial_t t;
    int n = atoi(argv[2]), ms = atoi(argv[5]);
    say_if_limited(sq, tune.dres);
    st_trial(sq, tune, n < 1 ? 1 : n > 1000 ? 1000 : n, ms < 1 ? 1 : ms > 50 ? 50 : ms, &t);
    printf("%u of %u read; none %u, noise %u, errors %u, dead %u, spi %u, limit %u, regc %u\n",
           t.tag, t.n, t.none, t.noise, t.error, t.dead, t.spi, t.limit, t.regc);
    st_bring_up(sq);
    bus_deselect();
    return 0;
}

static int cmd_fields(int argc, char **argv)
{
    int n = argc == 2 ? atoi(argv[1]) : 0;
    if (n < 1 || n > TILE_COUNT) {
        printf("use: fields 1..4   (reader fields on at once, one per tile)\n");
        return 1;
    }
    app.settings.fields = (uint8_t)n;
    scanner_set_fields(n);
    store_save_settings(&app.settings);
    return 0;
}

/* ------------------------------------------------------------- pieces */

static int cmd_learn(int argc, char **argv)
{
    int bad = 0;
    if (!app.scanning || app.rounds < 5) {
        printf("scanning must have run for a few rounds\n");
        return 1;
    }
    if (!piece_table_learn_start(&app.pieces, &app.tracker, &bad)) {
        char name[3];
        square_name(bad, name);
        printf("set up the starting position first: %s is %s\n", name,
               app.tracker.sq[bad].fault ? "a reader that does not work" :
               !app.tracker.sq[bad].occupied ? "empty" :
               !app.tracker.sq[bad].uid.len ? "occupied but unreadable" : "occupied but should be empty");
        return 1;
    }
    store_save_pieces(&app.pieces);
    printf("learned 32 pieces (%u known in total)\n", app.pieces.count);
    return 0;
}

static int cmd_assign(int argc, char **argv)
{
    if (argc != 3) {
        printf("use: assign <square> <P N B R Q K | p n b r q k>\n");
        return 1;
    }
    int sq = arg_square(argv[1]);
    uint8_t piece = chess_piece_from_char(argv[2][0]);
    if (sq < 0 || !piece) return 1;
    if (!app.tracker.sq[sq].uid.len) {
        printf("no tag read on %s\n", argv[1]);
        return 1;
    }
    if (!piece_table_set(&app.pieces, &app.tracker.sq[sq].uid, piece)) {
        printf("piece table is full\n");
        return 1;
    }
    store_save_pieces(&app.pieces);
    return 0;
}

static int cmd_forget(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "all")) {
        app.pieces.count = 0;
    } else {
        int sq = argc == 2 ? arg_square(argv[1]) : -1;
        if (sq < 0 || !piece_table_remove(&app.pieces, &app.tracker.sq[sq].uid)) {
            printf("use: forget <square with a known piece> | all\n");
            return 1;
        }
    }
    store_save_pieces(&app.pieces);
    return 0;
}

static int cmd_pieces(int argc, char **argv)
{
    for (int i = 0; i < app.pieces.count; i++) {
        printf("%c  ", chess_piece_char(app.pieces.entry[i].piece));
        for (int k = 0; k < app.pieces.entry[i].uid.len; k++) printf("%02X", app.pieces.entry[i].uid.b[k]);
        printf("\n");
    }
    printf("%u known\n", app.pieces.count);
    return 0;
}

/* ------------------------------------------------------------- game */

static int cmd_new(int argc, char **argv)
{
    game_init(&app.game);
    printf("set up the starting position\n");
    return 0;
}

static int cmd_fen(int argc, char **argv)
{
    char fen[100] = "";
    for (int i = 1; i < argc; i++) {
        if (i > 1) strlcat(fen, " ", sizeof fen);
        strlcat(fen, argv[i], sizeof fen);
    }
    position_t p;
    if (argc < 3 || !chess_from_fen(&p, fen)) {
        printf("use: fen <board> <w|b> [castling] [ep] [halfmove] [move]\n");
        return 1;
    }
    game_setup(&app.game, &p);
    printf("set up that position\n");
    return 0;
}

static int cmd_hint(int argc, char **argv)
{
    if (argc != 2 || !game_set_hint(&app.game, argv[1])) {
        printf("use: hint <legal move, e.g. g1f3> during a game\n");
        return 1;
    }
    return 0;
}

/* The app's lessons: which square the next piece goes on, while setting up */
static int cmd_guide(int argc, char **argv)
{
    uint64_t squares = 0;
    bool off = argc == 2 && !strcmp(argv[1], "off");
    if (argc < 2) {
        printf("use: guide <square> [<square> ...] | 0x<mask, bit 0 = a1> | off, while setting up\n");
        return 1;
    }
    for (int i = 1; i < argc && !off; i++) {
        if (!strncmp(argv[i], "0x", 2)) {                    /* many squares: a line holds ~30 words */
            squares |= strtoull(argv[i] + 2, NULL, 16);
            continue;
        }
        int sq = arg_square(argv[i]);
        if (sq < 0) return 1;
        squares |= 1ULL << sq;
    }
    if (!game_set_guide(&app.game, squares)) {
        printf("nothing is being set up\n");
        return 1;
    }
    return 0;
}

static int cmd_danger(int argc, char **argv)
{
    bool on;
    if (!arg_onoff(argc, argv, &on)) return 1;
    app.settings.show_danger = on;
    store_save_settings(&app.settings);
    return 0;
}

/* ------------------------------------------------------------- lights, sound */

static int cmd_led(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "game")) {
        if (app.led_mode != LEDS_GAME) app_fade_in();
        app.led_mode = LEDS_GAME;
    }
    else if (argc == 2 && !strcmp(argv[1], "off")) app.led_mode = LEDS_OFF;
    else if (argc == 2 && !strcmp(argv[1], "walk")) app.led_mode = LEDS_WALK;
    else if (argc == 2 && !strcmp(argv[1], "ripple")) app_ripple();
    else if (argc == 2 && !strcmp(argv[1], "sweep")) {
        app.led_mode = LEDS_GAME;                     /* after the check, the game's lights */
        app_sweep();
    }
    else if (argc == 5 && !strcmp(argv[1], "fill")) {
        app.fill = (rgb_t){(uint8_t)atoi(argv[2]), (uint8_t)atoi(argv[3]), (uint8_t)atoi(argv[4])};
        app.led_mode = LEDS_FILL;
    } else {
        printf("use: led game | off | sweep | ripple | walk | fill <r> <g> <b>\n");
        return 1;
    }
    return 0;
}

static int setting(int argc, char **argv, int max, const char *unit)
{
    int v = argc == 2 ? atoi(argv[1]) : -1;
    if (v < 0 || v > max) {
        printf("use: %s 0..%d %s\n", argv[0], max, unit);
        return -1;
    }
    return v;
}

static int cmd_bright(int argc, char **argv)
{
    int v = setting(argc, argv, 100, "%");
    if (v < 0) return 1;
    app.settings.brightness = (uint8_t)v;
    store_save_settings(&app.settings);
    return 0;
}

static int cmd_budget(int argc, char **argv)
{
    /* the user's limit is 0.5 A per tile with the readers; ~0.2-0.35 A is theirs */
    int v = setting(argc, argv, 300, "mA of LED current per tile");
    if (v < 0) return 1;
    app.settings.led_budget_ma = (uint16_t)v;
    store_save_settings(&app.settings);
    return 0;
}

static int cmd_volume(int argc, char **argv)
{
    int v = setting(argc, argv, 100, "");
    if (v < 0) return 1;
    app.settings.volume = (uint8_t)v;
    audio_set_volume(v);
    audio_play(SND_MOVE);
    store_save_settings(&app.settings);
    return 0;
}

static int cmd_eq(int argc, char **argv)
{
    eq_settings_t s = app.eq;
    if (argc == 2 && !strcmp(argv[1], "default")) eq_default(&s);
    else if (argc == 2 && !strcmp(argv[1], "flat")) eq_flat(&s);
    else if (argc > 1 && !eq_parse(&s, argc - 1, argv + 1)) {
        printf("use: eq [default | flat | <bass cut Hz> <500> <900> <2k> <3.9k> <6.2k dB> <treble cut Hz>]\n");
        return 1;
    }
    if (argc > 1) {
        app.eq = s;
        audio_set_eq(&s);
        store_save_eq(&s);
    }
    char text[64];
    eq_format(&app.eq, text, sizeof text);
    printf("eq %s%s\n", text, voice_shapeable() ? "" : " (not applied: this voice pack has its tone built in)");
    return 0;
}

static int cmd_beep(int argc, char **argv)
{
    int v = setting(argc, argv, SND_COUNT - 1, "(sound number)");
    if (v < 0) return 1;
    audio_play((sound_t)v);
    return 0;
}

static int cmd_voice(int argc, char **argv)
{
    if (argc == 2 && !voice_set(argv[1])) printf("no voice called %s\n", argv[1]);
    char info[200];
    voice_info(info, sizeof info);
    printf("%s\n", info);
    return 0;
}

static int cmd_say(int argc, char **argv)
{
    char text[240] = "";
    for (int i = 1; i < argc; i++) {
        if (i > 1) strncat(text, " ", sizeof text - strlen(text) - 1);
        strncat(text, argv[i], sizeof text - strlen(text) - 1);
    }
    if (!voice_say(NULL, text)) { printf("the voice has no clips for that\n"); return 1; }
    return 0;
}

static int cmd_wifi(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "forget")) {
        net_set_home("", "");
    } else if (argc == 2 || argc == 3) {
        net_set_home(argv[1], argc == 3 ? argv[2] : "");
        printf("joining %s\n", argv[1]);
    } else if (argc != 1) {
        printf("use: wifi [<ssid> [password]] | wifi forget\n");
        return 1;
    }
    char ap[33], home[33], ip[16];
    net_info(ap, sizeof ap, home, sizeof home, ip, sizeof ip);
    printf("own network %s (password %s) at 192.168.4.1; home network %s%s%s\n", ap, NET_AP_PASSWORD,
           home[0] ? home : "none", ip[0] ? " at " : "", ip);
    if (home[0]) {
        net_stats_t s;
        net_stats(&s);
        uint32_t up = (uint32_t)(esp_timer_get_time() / 1000000);
        if (ip[0]) printf("on it for %u min", (unsigned)((up - s.joined_at_s) / 60));
        else printf("not on it: %u tries so far", (unsigned)s.tries);
        printf("; since this start: joined %u, lost %u", (unsigned)s.joins, (unsigned)s.drops);
        if (s.drops) printf(", last %u min ago (%s)", (unsigned)((up - s.lost_at_s) / 60),
                            net_reason_name(s.last_reason));
        printf("\n");
    }
    return 0;
}

static int cmd_restarts(int argc, char **argv)
{
    restart_t log[HEALTH_LOG];
    int n = health_log(log, HEALTH_LOG);
    char d[24];
    printf("start  why                                       the run before lasted\n");
    for (int i = 0; i < n; i++)
        printf("%5u  %-40s  %s\n", (unsigned)log[i].boot, health_reason_name(log[i].reason),
               log[i].prev_known ? health_duration(log[i].prev_up_s, d, sizeof d) : "not known");
    return 0;
}

/* Every command runs with the board task held off. */
#define COMMANDS(X) \
    X(status,   "tiles, readers, settings, game") \
    X(restarts, "why the board last started, newest first") \
    X(selftest, "restart and test every reader") \
    X(scan,     "on|off") \
    X(watch,    "on|off: print squares as they change") \
    X(board,    "what is on each square") \
    X(stats,    "per-reader poll counts") \
    X(reg,      "<sq> <reg> [val]: read/write a reader register") \
    X(dump,     "<sq>: all reader registers") \
    X(diag,     "[sq] [hold|timing] | off: check the bus wiring; hold keeps one reader selected for a meter; timing tries other read timings") \
    X(field,    "<sq> on|off") \
    X(poll,     "<sq> [n]: read the tag n times") \
    X(fields,   "1..4: fields on at once") \
    X(iq,       "<sq>: I/Q of the reader's own field at each d_res allowed") \
    X(limit,    "[<sq>|<tile>|all <0..14>]: the strongest d_res a reader may use, 0 = no limit") \
    X(dres,     "<sq> [0..14]: a reader's driver resistance (0 = full drive)") \
    X(trial,    "<sq> <reads> <d_res> <gain> <settle ms>: count reads at one setting") \
    X(calibrate, "[<sq>] | forget <sq>|all: find and save the settings that read the tag best") \
    X(learn,    "learn all 32 pieces from the starting position") \
    X(assign,   "<sq> <piece>: name the tag on a square") \
    X(forget,   "<sq>|all") \
    X(pieces,   "list known tags") \
    X(new,      "new game") \
    X(fen,      "<fen>: set up a position") \
    X(hint,     "<move>: light a suggested move") \
    X(guide,    "<square>... | off: while setting up, light these brighter than the rest") \
    X(danger,   "on|off: light pieces in danger") \
    X(led,      "game|off|sweep|ripple|walk|fill r g b") \
    X(bright,   "0..100: LED brightness") \
    X(budget,   "LED mA per tile") \
    X(volume,   "0..100") \
    X(eq,       "[default|flat|<7 numbers>]: the speaker's equaliser") \
    X(beep,     "<n>: play a sound") \
    X(voice,    "[<id>]: the speaker's voice (a personality)") \
    X(say,      "<words>: e.g. say Knight to g4. Check!") \
    X(wifi,     "[<ssid> [password]] | forget: home Wi-Fi")

#define WRAP(name, help) \
    static int locked_##name(int argc, char **argv) \
    { app_lock(); int r = cmd_##name(argc, argv); app_unlock(); return r; }
COMMANDS(WRAP)

void console_start(void)
{
    esp_console_repl_t *repl = NULL;
    esp_console_repl_config_t config = ESP_CONSOLE_REPL_CONFIG_DEFAULT();
    config.prompt = "chess>";
    config.task_stack_size = 8192;
    esp_console_dev_usb_serial_jtag_config_t usb = ESP_CONSOLE_DEV_USB_SERIAL_JTAG_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_console_new_repl_usb_serial_jtag(&usb, &config, &repl));
    esp_console_register_help_command();
#define REGISTER(name, text) { \
        const esp_console_cmd_t c = {.command = #name, .help = text, .func = locked_##name}; \
        ESP_ERROR_CHECK(esp_console_cmd_register(&c)); }
    COMMANDS(REGISTER)
    ESP_ERROR_CHECK(esp_console_start_repl(repl));
}
