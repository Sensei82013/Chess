#include "audio.h"
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "pins.h"
#include "voicepack.h"

#define BLOCK     256

/* MAX98357A with GAIN_SLOT open (9 dB) turns a full-scale sample into 5.1 V
 * peak: 1.6 W as a sine in 8 ohm, more than the speaker's 0.7 W (1.0 W max).
 * Tones are sines: at 0.62 of full scale one is 0.61 W.
 * Speech may peak at 0.9 (4.6 V, just under the 5 V rail): the pack holds it at
 * about -12 dBFS RMS behind a soft limiter, so it averages ~0.25 W at volume 100.
 * (Until 2026-12-23 both were capped at 0.46, and Tile 1 was far too quiet.) */
#define TONE_FULL_SCALE   0.62f
#define SPEECH_FULL_SCALE 0.90f
/* With the equaliser, whatever it is set to: peaks stay at SPEECH_FULL_SCALE and
 * the average over 0.2 s at this, about 0.5 W into 8 ohm. */
#define SPEECH_LOUDEST    0.39f
/* Flat packs are stored this much quieter, for headroom (make_voice_pack.py). */
#define SPEECH_FLAT_GAIN  2.0f

typedef struct { uint16_t hz, ms; } note_t;        /* hz 0 = rest */

static const note_t READY[]    = {{660, 90}, {880, 140}, {0, 0}};
static const note_t START[]    = {{523, 110}, {659, 110}, {784, 220}, {0, 0}};
static const note_t MOVE[]     = {{880, 60}, {0, 0}};
static const note_t CAPTURE[]  = {{880, 50}, {0, 30}, {587, 90}, {0, 0}};
static const note_t CHECK[]    = {{988, 120}, {0, 60}, {988, 120}, {0, 0}};
static const note_t MATE[]     = {{784, 180}, {659, 180}, {523, 180}, {392, 450}, {0, 0}};
static const note_t DRAW[]     = {{523, 200}, {0, 80}, {523, 300}, {0, 0}};
static const note_t TAKEBACK[] = {{659, 70}, {494, 110}, {0, 0}};
static const note_t ILLEGAL[]  = {{233, 160}, {0, 70}, {233, 260}, {0, 0}};

static const note_t *const SOUNDS[SND_COUNT] = {
    [SND_READY] = READY, [SND_GAME_START] = START, [SND_MOVE] = MOVE, [SND_CAPTURE] = CAPTURE,
    [SND_CHECK] = CHECK, [SND_MATE] = MATE, [SND_DRAW] = DRAW, [SND_TAKEBACK] = TAKEBACK,
    [SND_ILLEGAL] = ILLEGAL,
};

typedef struct {
    uint8_t is_speech;
    uint8_t sound;
    uint16_t n;
    audio_clip_t *clips;
} msg_t;

static i2s_chan_handle_t tx;
static QueueHandle_t queue;
static volatile int volume = 50;
static int RATE = 16000;
static bool (*reader)(uint32_t off, void *buf, size_t len);
static portMUX_TYPE eq_mux = portMUX_INITIALIZER_UNLOCKED;
static eq_settings_t eq_set;                 /* written under eq_mux */
static volatile bool shaped, eq_stale = true;
static eq_t eq;                              /* the audio task's own */
static int eq_rate;

/* Before a sentence: rebuild the filters if the settings or the rate changed. */
static void eq_ready(void)
{
    if (eq_stale || eq_rate != RATE) {
        portENTER_CRITICAL(&eq_mux);
        eq_settings_t s = eq_set;
        eq_stale = false;
        portEXIT_CRITICAL(&eq_mux);
        eq_build(&eq, &s, eq_rate = RATE);
    }
    eq_reset(&eq);
}

static void write_note(note_t n)
{
    int16_t buf[BLOCK * 2];
    int total = RATE * n.ms / 1000, fade = RATE / 200;      /* 5 ms edges: no clicks */
    float amp = 32767.0f * TONE_FULL_SCALE * volume / 100.0f;
    for (int done = 0; done < total;) {
        int count = total - done < BLOCK ? total - done : BLOCK;
        for (int i = 0; i < count; i++) {
            int k = done + i;
            float env = 1.0f;
            if (k < fade) env = (float)k / fade;
            if (total - k < fade) env = (float)(total - k) / fade;
            int16_t v = n.hz ? (int16_t)(amp * env * sinf(6.2831853f * n.hz * k / RATE)) : 0;
            buf[2 * i] = buf[2 * i + 1] = v;
        }
        size_t written;
        i2s_channel_write(tx, buf, count * 4, &written, portMAX_DELAY);
        done += count;
    }
}

/* One clip from flash: read, decode, scale to the volume, write */
static void write_clip(audio_clip_t c)
{
    if (!c.samples) {
        write_note((note_t){0, (uint16_t)(c.off > 2000 ? 2000 : c.off)});
        return;
    }
    static uint8_t in[BLOCK];
    static int16_t pcm[BLOCK * 2], out[BLOCK * 4];
    uint8_t head[4];
    if (!reader || !reader(c.off, head, 4)) return;
    adpcm_t st = {.pred = (int16_t)(head[0] | head[1] << 8), .index = (int8_t)(head[2] > 88 ? 88 : head[2])};
    uint32_t pos = c.off + 4, left = c.samples;
    float gain = SPEECH_FULL_SCALE * volume / 100.0f / 0.97f;   /* decoded, the pack peaks at ~0.97 */
    int phase = 0;
    while (left) {
        int ns = left > BLOCK * 2 ? BLOCK * 2 : (int)left;  /* even, so each chunk starts on a byte */
        size_t bytes = ((size_t)ns + 1) / 2;
        if (!reader(pos, in, bytes)) return;
        adpcm_decode(&st, in, ns, pcm, &phase);
        if (shaped) {
            eq_run(&eq, pcm, pcm, ns, gain * SPEECH_FLAT_GAIN, 32767.0f * SPEECH_FULL_SCALE, 32767.0f * SPEECH_LOUDEST);
            for (int i = 0; i < ns; i++) out[2 * i] = out[2 * i + 1] = pcm[i];
        } else {
            for (int i = 0; i < ns; i++) {
                float v = pcm[i] * gain;                   /* ADPCM can overshoot: clamp */
                int16_t s = (int16_t)(v > 32767.0f ? 32767.0f : v < -32767.0f ? -32767.0f : v);
                out[2 * i] = out[2 * i + 1] = s;
            }
        }
        size_t written;
        i2s_channel_write(tx, out, (size_t)ns * 4, &written, portMAX_DELAY);
        pos += bytes;
        left -= (uint32_t)ns;
    }
}

static void audio_task(void *arg)
{
    msg_t m;
    bool on = false;
    for (;;) {
        if (xQueueReceive(queue, &m, on ? pdMS_TO_TICKS(300) : portMAX_DELAY) != pdTRUE) {
            gpio_set_level(PIN_AMP_SD, 0);
            on = false;
            continue;
        }
        if (!volume) { free(m.clips); continue; }
        if (!on) {
            gpio_set_level(PIN_AMP_SD, 1);
            write_note((note_t){0, 20});                    /* let the amp wake */
            on = true;
        }
        if (m.is_speech) {
            eq_ready();
            for (int i = 0; i < m.n; i++) write_clip(m.clips[i]);
            free(m.clips);
        } else {
            for (const note_t *n = SOUNDS[m.sound]; n->ms; n++) write_note(*n);
        }
        write_note((note_t){0, 40});
    }
}

void audio_init(void)
{
    gpio_set_level(PIN_AMP_SD, 0);
    gpio_set_direction(PIN_AMP_SD, GPIO_MODE_OUTPUT);

    i2s_chan_config_t chan = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    chan.auto_clear = true;                                 /* silence when idle */
    ESP_ERROR_CHECK(i2s_new_channel(&chan, &tx, NULL));
    i2s_std_config_t cfg = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {.mclk = I2S_GPIO_UNUSED, .bclk = PIN_I2S_BCLK, .ws = PIN_I2S_LRCLK,
                     .dout = PIN_I2S_DIN, .din = I2S_GPIO_UNUSED},
    };
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(tx, &cfg));
    ESP_ERROR_CHECK(i2s_channel_enable(tx));

    queue = xQueueCreate(8, sizeof(msg_t));
    xTaskCreate(audio_task, "audio", 6144, NULL, 6, NULL);   /* the equaliser does float maths */
}

void audio_play(sound_t s)
{
    msg_t m = {.is_speech = 0, .sound = (uint8_t)s};
    if (queue && s < SND_COUNT) xQueueSend(queue, &m, 0);
}

void audio_set_reader(bool (*read)(uint32_t off, void *buf, size_t len)) { reader = read; }

void audio_set_shaped(bool on) { shaped = on; }

void audio_set_eq(const eq_settings_t *s)
{
    portENTER_CRITICAL(&eq_mux);
    eq_set = *s;
    eq_stale = true;
    portEXIT_CRITICAL(&eq_mux);
}

bool audio_say(const audio_clip_t *clips, int n)
{
    if (!queue || n <= 0) return false;
    msg_t m = {.is_speech = 1, .n = (uint16_t)n, .clips = malloc(sizeof *clips * (size_t)n)};
    if (!m.clips) return false;
    memcpy(m.clips, clips, sizeof *clips * (size_t)n);
    if (xQueueSend(queue, &m, 0) != pdTRUE) { free(m.clips); return false; }
    return true;
}

/* Call before anything plays (voice_init does, at start-up) */
void audio_set_rate(int hz)
{
    if (hz < 8000 || hz > 48000 || hz == RATE || !tx) return;
    i2s_std_clk_config_t clk = I2S_STD_CLK_DEFAULT_CONFIG((uint32_t)hz);
    i2s_channel_disable(tx);
    if (i2s_channel_reconfig_std_clock(tx, &clk) == ESP_OK) RATE = hz;
    i2s_channel_enable(tx);
}

void audio_set_volume(int percent)
{
    volume = percent < 0 ? 0 : percent > 100 ? 100 : percent;
}
