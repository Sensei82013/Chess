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

void audio_init(void);
void audio_play(sound_t s);          /* queued, returns at once */
void audio_set_volume(int percent);  /* 0..100 of the capped maximum */

#endif
