#include "ledfx.h"
#include <math.h>
#include <string.h>

/* Colours (full scale; brightness and the current budget scale them down) */
static const rgb_t C_PLACE  = { 90,  90,  90};   /* put a piece here */
static const rgb_t C_WRONG  = {200,   0,   0};
static const rgb_t C_NOW    = {200, 200, 200};   /* guided: the square to fill now */
static const rgb_t C_SOURCE = {160, 160, 160};
static const rgb_t C_TARGET = {  0, 200,  40};
static const rgb_t C_TAKE   = {220,  70,   0};
static const rgb_t C_CHECK  = {255,   0,   0};
static const rgb_t C_DANGER = {180,  90,   0};
static const rgb_t C_HINT   = {  0,  60, 255};
static const rgb_t C_LAST   = { 18,  18,  24};

/* 0..255..0 triangle, squared so it spends longer dim */
static int wave(uint32_t now_ms, uint32_t period_ms, int offset_256)
{
    int ph = (int)((now_ms % period_ms) * 256u / period_ms);
    ph = (ph - offset_256) & 255;
    int tri = ph < 128 ? ph * 2 : (255 - ph) * 2;
    return tri * tri / 254;
}

static void paint(led_frame_t *f, int sq, int corner, rgb_t c, int level)
{
    f->px[sq][corner] = (rgb_t){(uint8_t)(c.r * level / 255), (uint8_t)(c.g * level / 255),
                                (uint8_t)(c.b * level / 255)};
}

static void solid(led_frame_t *f, int sq, rgb_t c, int level)
{
    for (int k = 0; k < CORNERS_PER_SQUARE; k++) paint(f, sq, k, c, level);
}

static void breathe(led_frame_t *f, int sq, rgb_t c, uint32_t now, uint32_t period)
{
    solid(f, sq, c, 40 + wave(now, period, 0) * 215 / 255);
}

/* Brightness running round the coil: NW -> NE -> SE -> SW */
static void flow(led_frame_t *f, int sq, rgb_t c, uint32_t now, uint32_t period)
{
    for (int k = 0; k < CORNERS_PER_SQUARE; k++)
        paint(f, sq, k, c, 20 + wave(now, period, k * 64) * 235 / 255);
}

#define FOR_EACH_SQUARE(mask, s) \
    for (int s = 0; s < 64; s++) if ((mask) & (1ULL << s))

void ledfx_render(const board_view_t *v, const uint8_t seen[64], uint32_t now,
                  int show_danger, led_frame_t *f)
{
    memset(f, 0, sizeof *f);

    if (v->phase == GAME_SETUP) {
        /* every square still waiting for its piece glows, even on an empty board */
        (void)seen;
        if (v->guide) {
            /* one step at a time: its squares bright, the others faint */
            FOR_EACH_SQUARE(v->missing, s) {
                if (v->guide & (1ULL << s)) flow(f, s, C_NOW, now, 1200);
                else solid(f, s, C_PLACE, 40);
            }
            FOR_EACH_SQUARE(v->wrong, s) {
                if (v->guide & (1ULL << s)) breathe(f, s, C_WRONG, now, 1000);
                else solid(f, s, C_WRONG, 25);
            }
            return;
        }
        FOR_EACH_SQUARE(v->missing, s) breathe(f, s, C_PLACE, now, 2400);
        FOR_EACH_SQUARE(v->wrong, s) breathe(f, s, C_WRONG, now, 800);
        return;
    }

    /* later layers win */
    if (v->last_from >= 0) {
        solid(f, v->last_from, C_LAST, 255);
        solid(f, v->last_to, C_LAST, 255);
    }
    if (show_danger) FOR_EACH_SQUARE(v->danger, s) breathe(f, s, C_DANGER, now, 3000);
    if (v->hint_from >= 0) {
        flow(f, v->hint_from, C_HINT, now, 1600);
        flow(f, v->hint_to, C_HINT, now, 800);
    }
    if (v->check_square >= 0)
        breathe(f, v->check_square, C_CHECK, now, v->status == CHESS_CHECKMATE ? 2000 : 700);

    if (v->wrong) {
        FOR_EACH_SQUARE(v->wrong, s) breathe(f, s, C_WRONG, now, 600);
        FOR_EACH_SQUARE(v->missing, s) breathe(f, s, C_PLACE, now, 1200);
    } else if (v->lifted >= 0) {
        solid(f, v->lifted, C_SOURCE, 160);
        FOR_EACH_SQUARE(v->targets, s)
            flow(f, s, (v->captures & (1ULL << s)) ? C_TAKE : C_TARGET, now, 1200);
    } else if (v->attackers) {
        FOR_EACH_SQUARE(v->attackers, s) flow(f, s, C_TAKE, now, 1200);
        FOR_EACH_SQUARE(v->missing, s) solid(f, s, C_TAKE, 100);
    } else if (v->missing) {
        FOR_EACH_SQUARE(v->missing, s) breathe(f, s, C_PLACE, now, 1200);
    }
}

/* ------------------------------------------------------------------ fade in */

void ledfx_fade(led_frame_t *f, uint32_t t_ms)
{
    if (t_ms >= LEDFX_FADE_MS) return;
    uint32_t x = t_ms * 256 / LEDFX_FADE_MS;                  /* 0..255 */
    uint32_t k = x * x * (768 - 2 * x) / 65536;                /* smoothstep, 0..255 */
    for (int s = 0; s < SQUARE_COUNT; s++)
        for (int c = 0; c < CORNERS_PER_SQUARE; c++) {
            rgb_t *p = &f->px[s][c];
            *p = (rgb_t){(uint8_t)(p->r * k / 255), (uint8_t)(p->g * k / 255), (uint8_t)(p->b * k / 255)};
        }
}

/* -------------------------------------------------------------- light check */

static const rgb_t C_SWEEP = {150, 150, 150};
#define SWEEP_PER_MS  0.020f    /* squares per ms */
#define SWEEP_HALF    4.0f      /* the band fades over 4 squares each side */

bool ledfx_sweep(uint32_t t_ms, led_frame_t *f)
{
    memset(f, 0, sizeof *f);
    if (t_ms >= LEDFX_SWEEP_MS) return false;
    float pos = SWEEP_PER_MS * (float)t_ms - SWEEP_HALF;
    for (int s = 0; s < SQUARE_COUNT; s++) {
        int r = SQ_RANK(s), file = SQ_FILE(s);
        float order = (float)(r * 8 + (r & 1 ? 7 - file : file));   /* a1-h1, h2-a2, ... */
        float d = order > pos ? order - pos : pos - order;
        if (d < SWEEP_HALF) solid(f, s, C_SWEEP, (int)(255.0f * (1.0f - d / SWEEP_HALF)));
    }
    return true;
}

/* ----------------------------------------------------------- power-on ripple */

/* Geometry, mm from a1's south-west corner (x east, y north). An LED's footprint
 * centre is 16.25 mm from its square's centre on each axis (A1-D4: a2 NW, D901, at
 * (52.75, 128.75) on the tile's page). J2's mouth is on the west edge, 207.8 mm up
 * from the board's south edge (tools/make_base.py USB_C), and the border is 24 mm. */
#define LED_OFFSET_MM  16.25f
#define USB_X_MM      (-24.0f)
#define USB_Y_MM      (207.8f - 24.0f)

#define RIPPLE_SPEED   0.30f    /* mm per ms */
#define RIPPLE_FRONT   20.0f    /* a ring rises over this distance ahead of its crest */
#define RIPPLE_TAIL    40.0f    /* and fades over this one behind it */
#define RIPPLE_GAP     90.0f    /* crest to crest */
#define RIPPLE_RINGS   3
#define RIPPLE_FAR     470.0f   /* farthest LED (h8 NE) from the socket is ~465 mm */
static const float RING_LEVEL[RIPPLE_RINGS] = {255.0f, 140.0f, 70.0f};
static const rgb_t C_POWER = {255, 0, 0};

void ledfx_led_mm(int square, int corner, float *x, float *y)
{
    static const signed char DX[4] = {-1, 1, 1, -1}, DY[4] = {1, 1, -1, -1};   /* NW NE SE SW */
    *x = 25.0f + 50.0f * (float)SQ_FILE(square) + LED_OFFSET_MM * DX[corner & 3];
    *y = 25.0f + 50.0f * (float)SQ_RANK(square) + LED_OFFSET_MM * DY[corner & 3];
}

bool ledfx_ripple(uint32_t t_ms, led_frame_t *f)
{
    memset(f, 0, sizeof *f);
    if (t_ms >= LEDFX_RIPPLE_MS) return false;
    float crest = RIPPLE_SPEED * (float)t_ms;
    for (int s = 0; s < SQUARE_COUNT; s++) {
        for (int k = 0; k < CORNERS_PER_SQUARE; k++) {
            float x, y;
            ledfx_led_mm(s, k, &x, &y);
            float d = sqrtf((x - USB_X_MM) * (x - USB_X_MM) + (y - USB_Y_MM) * (y - USB_Y_MM));
            float level = 0.0f;
            for (int i = 0; i < RIPPLE_RINGS; i++) {
                float ahead = d - (crest - RIPPLE_GAP * (float)i);   /* > 0: the ring hasn't come yet */
                float u = ahead > 0.0f ? ahead / RIPPLE_FRONT : -ahead / RIPPLE_TAIL;
                if (u < 1.0f) {
                    float v = RING_LEVEL[i] * (1.0f - u) * (1.0f - u);
                    if (v > level) level = v;
                }
            }
            level *= 1.0f - 0.35f * (d > RIPPLE_FAR ? 1.0f : d / RIPPLE_FAR);   /* a little dimmer far away */
            if (level >= 1.0f) paint(f, s, k, C_POWER, (int)level);
        }
    }
    return true;
}

static void put_byte(uint8_t **p, uint8_t v)
{
    for (int bit = 7; bit > 0; bit -= 2) {
        uint8_t hi = (v >> bit) & 1, lo = (v >> (bit - 1)) & 1;
        *(*p)++ = (uint8_t)((hi ? 0xC0 : 0x80) | (lo ? 0x0C : 0x08));    /* 1100 = 1, 1000 = 0 */
    }
}

size_t ledfx_encode(const tile_info_t *tile, const led_frame_t *frame, int budget_ma,
                    uint8_t brightness_pct, uint8_t *out, int *est_ma)
{
    int n = tile->led_count;
    if (est_ma) *est_ma = 0;
    if (!n) return 0;
    if (brightness_pct > 100) brightness_pct = 100;

    rgb_t px[LEDS_PER_TILE_MAX];
    uint32_t total = 0;                                /* sum of all channel values */
    for (int i = 0; i < n; i++) {
        rgb_t c = frame->px[tile->leds[i].square][tile->leds[i].corner];
        int r = c.r * brightness_pct / 100, g = c.g * brightness_pct / 100,
            b = c.b * brightness_pct / 100;
        int sum = r + g + b;
        if (sum > LED_SUM_MAX) {
            r = r * LED_SUM_MAX / sum;
            g = g * LED_SUM_MAX / sum;
            b = b * LED_SUM_MAX / sum;
        }
        px[i] = (rgb_t){(uint8_t)r, (uint8_t)g, (uint8_t)b};
        total += (uint32_t)(r + g + b);
    }

    uint64_t idle_ua = (uint64_t)n * LED_IDLE_UA;
    uint64_t lit_ua = (uint64_t)total * LED_CHANNEL_UA / 255;
    uint64_t room_ua = (uint64_t)(budget_ma > 0 ? budget_ma : 0) * 1000;
    room_ua = room_ua > idle_ua ? room_ua - idle_ua : 0;
    uint32_t scale = 65536;
    if (lit_ua > room_ua) scale = (uint32_t)(room_ua * 65536 / lit_ua);

    uint8_t *p = out;
    memset(p, 0, SK6812_LATCH_BYTES);
    p += SK6812_LATCH_BYTES;
    uint32_t sent = 0;
    for (int i = 0; i < n; i++) {
        uint8_t r = (uint8_t)((px[i].r * scale) >> 16), g = (uint8_t)((px[i].g * scale) >> 16),
                b = (uint8_t)((px[i].b * scale) >> 16);
        put_byte(&p, g);                               /* SK6812: G, R, B, MSB first */
        put_byte(&p, r);
        put_byte(&p, b);
        sent += (uint32_t)(r + g + b);
    }
    memset(p, 0, SK6812_LATCH_BYTES);
    p += SK6812_LATCH_BYTES;
    if (est_ma) *est_ma = (int)((idle_ua + (uint64_t)sent * LED_CHANNEL_UA / 255) / 1000);
    return (size_t)(p - out);
}
