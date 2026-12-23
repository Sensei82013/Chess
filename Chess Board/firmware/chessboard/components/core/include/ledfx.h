/* LED pictures: from the game view to colours, and from colours to the SPI bytes
 * a tile's SK6812 chain takes, within the tile's current budget.
 * Pure C, no ESP-IDF. */
#ifndef LEDFX_H
#define LEDFX_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "game.h"
#include "tile_map.h"

typedef struct { uint8_t r, g, b; } rgb_t;
typedef struct { rgb_t px[SQUARE_COUNT][CORNERS_PER_SQUARE]; } led_frame_t;

/* SPI at 3.2 MHz, 4 SPI bits per LED bit. Zero bytes before and after hold the
 * data line low for 100 us, longer than the 80 us latch. */
#define SK6812_SPI_HZ        3200000
#define SK6812_LATCH_BYTES   40
#define SK6812_BYTES_PER_LED 12
#define SK6812_BUF_BYTES     (2 * SK6812_LATCH_BYTES + LEDS_PER_TILE_MAX * SK6812_BYTES_PER_LED)

/* Current model (SK6812SIDE-A: 12 mA per colour at 255) */
#define LED_CHANNEL_UA   12000
#define LED_IDLE_UA      1000     /* per LED, dark. Assumed, not measured */
#define LED_SUM_MAX      535      /* r+g+b per LED: 70 % of full white (datasheet) */

void ledfx_render(const board_view_t *v, const uint8_t seen[64], uint32_t now_ms,
                  int show_danger, led_frame_t *out);

/* Power-on ripple: red rings run out from the USB-C socket (J2, on A1-D4's west
 * edge) across the board, so one look shows the cable gives steady power and
 * every tile's lights answer. t_ms counts from the start; returns false, with the
 * frame dark, once it is over. */
#define LEDFX_RIPPLE_MS 2400
bool ledfx_ripple(uint32_t t_ms, led_frame_t *out);

/* The light check (setup's "Check the lights"): a band of white runs over every
 * square, a1-h1, then h2-a2 and so on, 20 squares a second, the same as the app
 * shows. Returns false, with the frame dark, once it is over. */
#define LEDFX_SWEEP_MS 3600
bool ledfx_sweep(uint32_t t_ms, led_frame_t *out);

/* After a light show the game's lights come back gently: the frame is scaled up from
 * dark over LEDFX_FADE_MS (an S-curve), and their time starts again at 0, so a
 * breathing square starts at its dimmest and swells: dark, dim, bright, breathing. */
#define LEDFX_FADE_MS 1000
void ledfx_fade(led_frame_t *f, uint32_t t_ms);

/* Where an LED sits on the board: mm from a1's south-west corner, x east, y north. */
void ledfx_led_mm(int square, int corner, float *x, float *y);

/* Encodes one tile's chain, scaling it down if it would draw more than
 * budget_ma. Returns the byte count (0 if the tile has no LEDs); *est_ma gets
 * the estimated draw after scaling. out must hold SK6812_BUF_BYTES. */
size_t ledfx_encode(const tile_info_t *tile, const led_frame_t *frame, int budget_ma,
                    uint8_t brightness_pct, uint8_t *out, int *est_ma);

#endif
