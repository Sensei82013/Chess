/* The shared bus to all four tiles: the SPI expander on each tile, reader
 * selection through it, and the LED data gate.
 *
 * Rules this module keeps:
 *   - at most one tile is enabled (they share MISO);
 *   - the expanders are only written while RD_CS_N is high (no reader selected);
 *   - each reader transfer is framed by RD_CS_N;
 *   - LED frames go out with every chip select high and no tile enabled.
 * Not thread safe: callers hold the application lock. */
#ifndef BUS_H
#define BUS_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
#include "tile_map.h"

esp_err_t bus_init(void);

/* Finds and configures the expanders. Returns a mask of the tiles that answer
 * (bit n = TILE_MAP[n]). Leaves every tile disabled. */
uint8_t bus_probe_tiles(void);
uint8_t bus_present(void);
/* True if a present tile's expander still holds our configuration. A tile that
 * fails is dropped from the present mask. */
bool bus_check_tile(int tile);
void bus_reset_readers(int tile);          /* pulses RD_RESET */

/* Points the tile's decoder at output `code` and enables that tile only.
 * False if the tile is absent or its expander does not read back. */
bool bus_select(int tile, int code);
void bus_deselect(void);
/* One transfer with the selected reader, framed by RD_CS_N. len <= 32. */
bool bus_reader_xfer(const uint8_t *tx, uint8_t *rx, size_t len);

/* Sends an encoded frame to one tile's LED chain. buf must be DMA capable. */
bool bus_send_leds(int tile, const uint8_t *buf, size_t len);

uint32_t bus_error_count(void);
/* Wiring checks without a meter: chip-select rise times, expander pins, one
 * reader read every way (console: diag) */
void bus_diag(int tile, int code);
void bus_diag_timing(int tile, int code);   /* reader reads with other timings */
void bus_hold(int tile, int code);     /* one reader selected, held for a meter */
void bus_release(void);
bool bus_is_held(void);            /* expander read-backs that failed */

#endif
