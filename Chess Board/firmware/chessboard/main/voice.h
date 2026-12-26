/* The board's voice: the Kokoro clips packed into the "storage" partition
 * (tools/voice/), played through audio.c. Each personality has its own voice;
 * the chosen one is kept in NVS. */
#ifndef VOICE_H
#define VOICE_H
#include <stdbool.h>
#include <stddef.h>
#include "chess.h"

void voice_init(void);
bool voice_ready(void);
bool voice_shapeable(void);   /* the pack is flat, so the equaliser applies */
const char *voice_get(void);
bool voice_set(const char *id);                 /* false if the pack has no such voice */
/* Says text if every sentence is a line or words of the voice; false (and
 * silence) otherwise. `id` NULL or "" = the current voice. */
bool voice_say(const char *id, const char *text);
bool voice_event(const char *event);            /* a random line for an event */
bool voice_move(const position_t *before, move_t m, chess_status_t after);
void voice_info(char *buf, size_t len);

/* Writing a new pack (POST /api/voice): begin, write in order, end. */
bool voice_write_begin(size_t total);
bool voice_write(const void *data, size_t len);
bool voice_write_end(void);

/* The web app is talking to the board (polls /api/state): it does the talking. */
void voice_app_seen(void);
bool voice_app_active(void);

#endif
