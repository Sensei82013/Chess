/* Settings and the UID -> piece table, kept in NVS. */
#ifndef STORE_H
#define STORE_H
#include "app.h"

void store_init(void);
void store_load(settings_t *settings, piece_table_t *pieces);   /* defaults if nothing saved */
void store_save_settings(const settings_t *settings);
/* The speaker's equaliser; the default if none is saved. */
void store_load_eq(eq_settings_t *eq);
void store_save_eq(const eq_settings_t *eq);
void store_save_pieces(const piece_table_t *pieces);
/* The readers' calibration: loads into readers[].home, TUNE_DEFAULT where there is none. */
void store_load_tuning(void);
void store_save_tuning(void);
/* The readers' drive limits: loads into readers[].limit, DRIVE_LIMIT where nothing is saved. */
void store_load_limits(void);
void store_save_limits(void);

#endif
