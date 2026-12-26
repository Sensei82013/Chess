/* The speaker's equaliser: a bass cut, five bands and a treble cut on the voice
 * as it plays, set from the web app. It also protects the speaker, so no setting
 * can drive it harder than the voice could before. */
#ifndef EQ_H
#define EQ_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define EQ_BANDS   5             /* 500, 900, 2000, 3900, 6200 Hz */
#define EQ_STAGES  (EQ_BANDS + 4)
#define EQ_HP_MIN  100
#define EQ_HP_MAX  800
#define EQ_DB_MAX  12
#define EQ_LP_MIN  3000
#define EQ_LP_OFF  8000          /* no treble cut */

typedef struct {
    uint16_t hp_hz;              /* bass cut */
    int8_t gain[EQ_BANDS];       /* dB */
    uint8_t unused;
    uint16_t lp_hz;              /* treble cut, EQ_LP_OFF = none */
} eq_settings_t;

typedef struct { float b0, b1, b2, a1, a2, z1, z2; } biquad_t;

typedef struct {
    biquad_t stage[EQ_STAGES];
    int stages;
    float peak, power;           /* what protects the speaker */
    float release, smooth;
} eq_t;

void eq_default(eq_settings_t *s);      /* softer treble: what the user picked by ear */
void eq_flat(eq_settings_t *s);         /* bass cut only */
void eq_clean(eq_settings_t *s);        /* brings every value into range */
/* "400 0 -2 0 4 0 7500": bass cut, the five bands, treble cut. */
bool eq_parse(eq_settings_t *s, int n, char **words);
void eq_format(const eq_settings_t *s, char *out, size_t len);

void eq_build(eq_t *e, const eq_settings_t *s, int rate);
void eq_reset(eq_t *e);                 /* between utterances */
/* Filters and scales n samples. Peaks are held at `ceiling`, and the average
 * over ~0.2 s at `loudest` (RMS): both in sample units. */
void eq_run(eq_t *e, const int16_t *in, int16_t *out, int n, float gain, float ceiling, float loudest);

#endif
