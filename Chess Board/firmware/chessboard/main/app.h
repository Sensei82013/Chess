/* The shared state and the board task that scans, follows the game and drives
 * the LEDs. Anything else (console, later the web app) takes app_lock first. */
#ifndef APP_H
#define APP_H
#include <stdbool.h>
#include <stdint.h>
#include "game.h"
#include "ledfx.h"
#include "tracker.h"
#include "eq.h"

typedef struct {
    uint8_t volume;          /* 0..100 */
    uint8_t brightness;      /* LED, 0..100 */
    uint16_t led_budget_ma;  /* per tile; 0.5 A per tile covers readers and LEDs */
    uint8_t show_danger;
    uint8_t fields;          /* reader fields on at once, 1..4 */
} settings_t;

typedef enum { LEDS_GAME, LEDS_OFF, LEDS_FILL, LEDS_WALK } led_mode_t;

typedef struct {
    settings_t settings;
    eq_settings_t eq;        /* the speaker's equaliser */
    piece_table_t pieces;
    tracker_t tracker;
    game_t game;
    bool scanning;
    bool watching;           /* print squares as they change */
    uint32_t rounds;         /* full scan rounds since scanning started */
    led_mode_t led_mode;
    rgb_t fill;
    int led_ma[TILE_COUNT];  /* estimated draw of the last frame */
} app_t;

extern app_t app;

void app_start(void);
void app_lock(void);
void app_unlock(void);
void app_set_scanning(bool on);
/* Plays the power-on ripple (from the USB-C socket outwards) over the LEDs. */
void app_ripple(void);
/* Plays the light check: a white band over every square in 3.6 s. */
void app_sweep(void);
/* The game's lights fade in again from dark (as after a light show). */
void app_fade_in(void);
uint32_t app_millis(void);

#endif
