/* ESP32-S3-WROOM-1 pin map on the master tile (A1-D4), checked against the
 * schematic netlist. IO12/11/13 are SPI2's native pins. */
#ifndef PINS_H
#define PINS_H

#define PIN_SCLK        12    /* ESP_SCLK  -> R30 -> link bus */
#define PIN_MOSI        11    /* ESP_MOSI  -> R31 (also the LED data, gated on the tile) */
#define PIN_MISO        13    /* LINK_MISO, driven only by the enabled tile */
#define PIN_EXP_CS      10    /* expander chip select, shared by all four MCP23S17 */
#define PIN_RD_CS        9    /* reader chip select (RD_CS_N), decoder enable E2 */
#define PIN_I2S_BCLK     4
#define PIN_I2S_LRCLK    5
#define PIN_I2S_DIN      6
#define PIN_AMP_SD       7    /* high = amp on, playing the left channel (R24) */

/* The bus is up to ~0.9 m long over pogo pins: keep it slow */
#define EXPANDER_SPI_HZ  1000000     /* MCP23S17: SPI mode 0 */
#define READER_SPI_HZ    1000000     /* ST25R100: SPI mode 1 */

#endif
