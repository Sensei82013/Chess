#include "app.h"
#include <stdio.h>
#include <string.h>
#include "audio.h"
#include "bus.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "scanner.h"
#include "voice.h"

#define LED_FRAME_MS     33
#define LED_REFRESH_MS   1000     /* resend an unchanged frame this often */
#define WARMUP_ROUNDS    2

app_t app;

static SemaphoreHandle_t lock;
static uint8_t shown[SQUARE_COUNT];
static uint8_t *led_buf, *led_sent[TILE_COUNT];
static uint32_t led_sent_at[TILE_COUNT];
static led_frame_t frame;
/* a light show running over the LEDs: it ends by itself and hands them back */
static enum { SHOW_NONE, SHOW_RIPPLE, SHOW_SWEEP } show;
static uint32_t show_at;
static uint32_t epoch;    /* the game's lights count their time from here (see ledfx_fade) */

uint32_t app_millis(void)
{
    return (uint32_t)(esp_timer_get_time() / 1000);
}

void app_lock(void)   { xSemaphoreTake(lock, portMAX_DELAY); }
void app_unlock(void) { xSemaphoreGive(lock); }

void app_set_scanning(bool on)
{
    if (on && !app.scanning) app.rounds = 0;
    app.scanning = on;
    bus_deselect();
}

static void on_read(int sq, read_t result, const tag_uid_t *uid)
{
    tracker_feed(&app.tracker, sq, result, uid);
}

static void print_changes(const uint8_t board[SQUARE_COUNT])
{
    for (int s = 0; s < SQUARE_COUNT; s++) {
        if (board[s] == shown[s]) continue;
        char name[3];
        square_name(s, name);
        if (!board[s]) {
            printf("%s: empty\n", name);
        } else {
            printf("%s: %c  uid ", name, chess_piece_char(board[s]));
            for (int i = 0; i < app.tracker.sq[s].uid.len; i++) printf("%02X", app.tracker.sq[s].uid.b[i]);
            printf("%s\n", app.tracker.sq[s].uid.len ? "" : "(not read)");
        }
    }
}

static void announce(game_event_t ev)
{
    char text[96];
    switch (ev.kind) {
    case EV_NONE:
        return;
    case EV_GAME_START:
        printf("game: ready, %s to move\n", app.game.pos.side ? "black" : "white");
        audio_play(SND_GAME_START);
        /* with no app open the board talks for itself */
        if (!voice_app_active() && !voice_event("start")) voice_say(NULL, "New game.");
        return;
    case EV_TAKEBACK:
        printf("game: move taken back\n");
        audio_play(SND_TAKEBACK);
        break;
    case EV_ILLEGAL:
        printf("game: that is not a legal move\n");
        audio_play(SND_ILLEGAL);
        return;
    case EV_MOVE:
        chess_move_str(ev.move, text);
        printf("game: %s%s\n", text,
               ev.status == CHESS_CHECKMATE ? "  checkmate" :
               ev.status == CHESS_STALEMATE ? "  stalemate" :
               ev.status == CHESS_DRAW_50   ? "  draw (50 moves)" :
               ev.status == CHESS_CHECK     ? "  check" : "");
        audio_play(ev.status == CHESS_CHECKMATE ? SND_MATE :
                   ev.status == CHESS_STALEMATE || ev.status == CHESS_DRAW_50 ? SND_DRAW :
                   ev.status == CHESS_CHECK ? SND_CHECK :
                   (ev.move.flags & MF_CAPTURE) ? SND_CAPTURE : SND_MOVE);
        if (!voice_app_active() && app.game.depth) {
            voice_move(&app.game.history[app.game.depth - 1], ev.move, ev.status);
            if (ev.status == CHESS_CHECKMATE) voice_say(NULL, app.game.pos.side ? "White wins." : "Black wins.");
            else if (ev.status == CHESS_STALEMATE) voice_say(NULL, "Stalemate.");
            else if (ev.status == CHESS_DRAW_50) voice_say(NULL, "Draw.");
        }
        break;
    }
    chess_to_fen(&app.game.pos, text, sizeof text);
    printf("fen: %s\n", text);
}

/* LEDS_WALK: one LED at a time in chain order, to check the map on the board.
 * Only tiles that answered: a missing tile would leave the board dark for minutes. */
static void walk_frame(uint32_t now)
{
    static const char *const CORNER[4] = {"NW", "NE", "SE", "SW"};
    static int last = -1;
    int total = 0;
    for (int t = 0; t < TILE_COUNT; t++)
        if (bus_present() & (1 << t)) total += TILE_MAP[t].led_count;
    memset(&frame, 0, sizeof frame);
    if (!total) return;
    int i = (int)(now / 700) % total, index = i;
    for (int t = 0; t < TILE_COUNT; t++) {
        if (!(bus_present() & (1 << t))) continue;
        if (i >= TILE_MAP[t].led_count) {
            i -= TILE_MAP[t].led_count;
            continue;
        }
        led_pos_t p = TILE_MAP[t].leds[i];
        frame.px[p.square][p.corner] = (rgb_t){120, 120, 120};
        if (index != last) {
            char name[3];
            square_name(p.square, name);
            printf("led: tile %s chain %d = %s %s\n", TILE_MAP[t].name, i, name, CORNER[p.corner]);
            last = index;
        }
        return;
    }
}

void app_ripple(void)
{
    show_at = app_millis();
    show = SHOW_RIPPLE;
}

void app_fade_in(void)
{
    epoch = app_millis();
}

void app_sweep(void)
{
    show_at = app_millis();
    show = SHOW_SWEEP;
}

static void update_leds(uint32_t now)
{
    /* a light show goes over whatever the LEDs show, then hands them back: the
     * game's lights fade in from dark and start breathing from their dimmest */
    if ((show == SHOW_RIPPLE && !ledfx_ripple(now - show_at, &frame)) ||
        (show == SHOW_SWEEP && !ledfx_sweep(now - show_at, &frame))) {
        show = SHOW_NONE;
        epoch = now;
    }
    if (show == SHOW_NONE) switch (app.led_mode) {
    case LEDS_OFF:
        memset(&frame, 0, sizeof frame);
        break;
    case LEDS_FILL:
        for (int s = 0; s < SQUARE_COUNT; s++)
            for (int k = 0; k < CORNERS_PER_SQUARE; k++) frame.px[s][k] = app.fill;
        break;
    case LEDS_WALK:
        walk_frame(now);
        break;
    case LEDS_GAME: {
        board_view_t view;
        game_view(&app.game, &view);
        ledfx_render(&view, app.game.seen, now - epoch, app.settings.show_danger, &frame);
        break;
    }
    }
    if (show == SHOW_NONE) ledfx_fade(&frame, now - epoch);
    for (int t = 0; t < TILE_COUNT; t++) {
        if (!(bus_present() & (1 << t))) continue;
        size_t len = ledfx_encode(&TILE_MAP[t], &frame, app.settings.led_budget_ma,
                                  app.settings.brightness, led_buf, &app.led_ma[t]);
        if (!len) continue;
        if (!memcmp(led_buf, led_sent[t], len) && now - led_sent_at[t] < LED_REFRESH_MS) continue;
        if (bus_send_leds(t, led_buf, len)) {
            memcpy(led_sent[t], led_buf, len);
            led_sent_at[t] = now;
        }
    }
}

static void board_task(void *arg)
{
    int slot = 0;
    uint32_t led_at = 0;
    for (;;) {
        app_lock();
        uint32_t now = app_millis();
        if (app.scanning) {
            scanner_slot(slot, on_read);
            slot = (slot + 1) % SCAN_SLOTS;
            if (!slot) {
                app.rounds++;
                scanner_maintain(app_millis());
            }
            if (app.rounds >= WARMUP_ROUNDS) {
                uint8_t board[SQUARE_COUNT];
                tracker_board(&app.tracker, &app.pieces, board);
                if (app.watching) print_changes(board);
                memcpy(shown, board, sizeof shown);
                announce(game_update(&app.game, board, app_millis()));
            }
        }
        if (now - led_at >= LED_FRAME_MS) {
            led_at = now;
            update_leds(app_millis());
        }
        app_unlock();
        /* the pause lets the console in; with nothing to scan, idle longer */
        vTaskDelay(app.scanning && bus_present() ? 1 : pdMS_TO_TICKS(LED_FRAME_MS));
    }
}

void app_start(void)
{
    lock = xSemaphoreCreateMutex();
    led_buf = heap_caps_malloc(SK6812_BUF_BYTES, MALLOC_CAP_DMA);
    for (int t = 0; t < TILE_COUNT; t++) led_sent[t] = heap_caps_calloc(1, SK6812_BUF_BYTES, MALLOC_CAP_INTERNAL);
    configASSERT(led_buf && led_sent[TILE_COUNT - 1]);
    tracker_reset(&app.tracker);
    game_init(&app.game);
    app.watching = true;
    app.scanning = true;
    scanner_set_fields(app.settings.fields);
    scanner_start();
    app_ripple();                     /* red rings out from the USB-C socket: power is good */
    xTaskCreatePinnedToCore(board_task, "board", 8192, NULL, 5, NULL, 1);
}
