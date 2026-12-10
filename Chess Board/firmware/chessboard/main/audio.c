#include "audio.h"
#include <math.h>
#include <stdint.h>
#include <string.h>
#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "pins.h"

#define RATE      22050
#define BLOCK     256

/* MAX98357A with GAIN_SLOT open (9 dB) turns a full-scale sample into 5.1 V
 * peak: 1.6 W as a sine in 8 ohm, more than the speaker's 0.7 W. At 0.46 of
 * full scale even a square wave stays under 0.7 W. Raise only after checking
 * by ear and with the amp's supply current on the first board. */
#define FULL_SCALE_MAX 0.46f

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

static i2s_chan_handle_t tx;
static QueueHandle_t queue;
static volatile int volume = 50;

static void write_note(note_t n)
{
    int16_t buf[BLOCK * 2];
    int total = RATE * n.ms / 1000, fade = RATE / 200;      /* 5 ms edges: no clicks */
    float amp = 32767.0f * FULL_SCALE_MAX * volume / 100.0f;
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

static void audio_task(void *arg)
{
    sound_t s;
    bool on = false;
    for (;;) {
        if (xQueueReceive(queue, &s, on ? pdMS_TO_TICKS(300) : portMAX_DELAY) != pdTRUE) {
            gpio_set_level(PIN_AMP_SD, 0);
            on = false;
            continue;
        }
        if (!volume) continue;
        if (!on) {
            gpio_set_level(PIN_AMP_SD, 1);
            write_note((note_t){0, 20});                    /* let the amp wake */
            on = true;
        }
        for (const note_t *n = SOUNDS[s]; n->ms; n++) write_note(*n);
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

    queue = xQueueCreate(6, sizeof(sound_t));
    xTaskCreate(audio_task, "audio", 4096, NULL, 6, NULL);
}

void audio_play(sound_t s)
{
    if (queue && s < SND_COUNT) xQueueSend(queue, &s, 0);
}

void audio_set_volume(int percent)
{
    volume = percent < 0 ? 0 : percent > 100 ? 100 : percent;
}
