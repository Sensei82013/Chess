/* The board's voice: clips rendered with Kokoro-82M on a PC (tools/voice/),
 * packed into the flash partition "storage" by make_voice_pack.py. This part
 * reads the pack's index, matches text to clips, decodes the IMA ADPCM audio and
 * words moves the way the web app does. Pure C, no ESP-IDF.
 *
 * Pack layout, little endian:
 *   header  32 B   "CBV1", u16 version, u16 rate, u16 voices, u16 0, u32 clips,
 *                  u32 strings_off, u32 strings_size, u32 data_off, u32 data_size
 *   voices  24 B   char id[16], u32 first_clip, u32 clip_count
 *   clips   20 B   u32 key (string offset), u32 event (string offset or ~0),
 *                  u32 data (offset from data_off), u32 samples, u8 kind, 3 B 0
 *   strings        NUL-terminated keys (normalised text) and event names
 *   data           per clip: i16 predictor, u8 step index, u8 0, then 4-bit
 *                  codes, low nibble first
 */
#ifndef VOICEPACK_H
#define VOICEPACK_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "chess.h"

#define VP_HEADER_SIZE  32
#define VP_VOICE_SIZE   24
#define VP_CLIP_SIZE    20
#define VP_KIND_WORD    0
#define VP_KIND_LINE    1
#define VP_MAX_ITEMS    64       /* clips and pauses in one utterance */
#define VP_GAP_WORD_MS  30
#define VP_GAP_SENTENCE_MS 260
/* header flags: the speech has no tone tuning baked in, so the board's equaliser shapes it */
#define VP_FLAG_FLAT   1

typedef struct {
    const uint8_t *index;        /* the pack from its start up to data_off */
    size_t index_size;
    uint16_t rate, voices, flags;
    uint32_t clips, strings_off, strings_size, data_off, data_size;
} vpack_t;

typedef struct {
    uint32_t key, event, data, samples;
    uint8_t kind;
} vp_clip_t;

/* Reads the header (needs at least VP_HEADER_SIZE bytes). Returns the bytes the
 * index needs (header, voices, clips, strings), or 0 if this is not a pack. */
size_t vpack_index_size(const uint8_t *head, size_t len);
/* Opens the index (index_size bytes from the pack's start). */
bool vpack_open(vpack_t *v, const uint8_t *index, size_t len);

int  vpack_voice(const vpack_t *v, const char *id);          /* -1 if none */
const char *vpack_voice_id(const vpack_t *v, int voice);
bool vpack_clip(const vpack_t *v, int clip, vp_clip_t *out);
const char *vpack_str(const vpack_t *v, uint32_t off);        /* NULL if bad */

/* Lowercase a-z0-9 words separated by single spaces; apostrophes dropped;
 * "[bleep:x]" becomes "bleep". The packer (Python) does exactly the same. */
void vpack_norm(const char *in, char *out, size_t size);
/* Clip of this voice with this normalised key and kind, or -1. */
int vpack_find(const vpack_t *v, int voice, const char *key, int kind);

/* Turns text into clips: every sentence must be one of the voice's lines or a
 * run of its words (a move, "check", ...). items[] gets clip numbers (>= 0) and
 * pauses (-milliseconds). Returns the count, or -1 if any part is missing. */
int vpack_resolve(const vpack_t *v, int voice, const char *text, int32_t *items, int max);
/* A line of this voice for an event ("start", "youCheck", ...), picked with
 * rnd, or -1 if it has none. */
int vpack_event(const vpack_t *v, int voice, const char *event, uint32_t rnd);

/* "Knight takes g4, check": the web app's sanToWords. `before` is the position
 * the move was made from; `after` the status once made. */
void chess_move_words(const position_t *before, move_t m, chess_status_t after, char *buf, size_t len);

/* IMA ADPCM */
typedef struct { int16_t pred; int8_t index; } adpcm_t;
/* Decodes n samples from the nibbles in `in`, starting with the low nibble of
 * in[0] if *phase is 0 (the high one if 1); keeps the phase for the next call. */
void adpcm_decode(adpcm_t *s, const uint8_t *in, int n, int16_t *out, int *phase);
/* Encodes n samples (for the tests). */
void adpcm_encode(adpcm_t *s, const int16_t *in, int n, uint8_t *out);

#endif
