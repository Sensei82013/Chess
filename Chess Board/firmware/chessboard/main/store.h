/* Settings and the UID -> piece table, kept in NVS. */
#ifndef STORE_H
#define STORE_H
#include "app.h"

void store_init(void);
void store_load(settings_t *settings, piece_table_t *pieces);   /* defaults if nothing saved */
void store_save_settings(const settings_t *settings);
void store_save_pieces(const piece_table_t *pieces);

#endif
