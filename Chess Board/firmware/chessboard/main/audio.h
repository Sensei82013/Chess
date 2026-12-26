/* Sounds through the MAX98357A. Volume is software only (user's decision); the
 * top setting is capped to keep the 0.7 W speaker within its rating. */
#ifndef AUDIO_H
#define AUDIO_H

typedef enum {
    SND_READY,
    SND_GAME_START,
    SND_MOVE,
    SND_CAPTURE,
    SND_CHECK,
    SND_MATE,
    SND_DRAW,
    SND_TAKEBACK,
    SND_ILLEGAL,
    SND_COUNT,
} sound_t;

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "eq.h"

/* A voice clip: IMA ADPCM in flash at `off` (4-byte state, then nibbles).
 * samples 0 means a pause of `off` milliseconds. */
typedef struct { uint32_t off, samples; } audio_clip_t;

void audio_init(void);
void audio_play(sound_t s);          /* queued, returns at once */
void audio_set_volume(int percent);  /* 0..100 of the capped maximum */
void audio_set_rate(int hz);         /* the voice pack's rate; tones follow it */
void audio_set_eq(const eq_settings_t *s);   /* the equaliser, from the next utterance */
void audio_set_shaped(bool on);      /* the pack is flat: the equaliser shapes it */
void audio_set_reader(bool (*read)(uint32_t off, void *buf, size_t len));
bool audio_say(const audio_clip_t *clips, int n);   /* queued; false if the queue is full */

#endif
