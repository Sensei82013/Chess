/* What the board (or a phone) and the piece say to each other through the NFC tag's memory. No hardware in here:
 * tests/ runs it on a PC. tools/piece_cmd.py builds the same bytes.
 *
 * The tag is an NT3H2111. One I2C block = 16 bytes = 4 NFC pages; NFC page = block * 4.
 *   block 01h..   NFC text message (what phone apps write): "go 50 turn 90 go -50", "test"
 *   block 10h,11h command from the board   (pages 40h-47h)
 *   block 12h     status from the piece    (pages 48h-4Bh)
 *   block 13h     settings                 (pages 4Ch-4Fh)
 */
#ifndef CMD_H
#define CMD_H
#include <stdint.h>

#define BLK_TEXT    0x01
#define BLK_CMD     0x10
#define BLK_STATUS  0x12
#define BLK_CONFIG  0x13
#define TEXT_BLOCKS 4              /* the text command must fit in 64 bytes, headers included */

enum { OP_PATH = 1, OP_SELFTEST = 2, OP_BLINK = 3 };
enum { ST_IDLE = 0, ST_MOVING = 1, ST_DONE = 2, ST_ERROR = 3 };
enum { ERR_NONE = 0, ERR_LOW = 1, ERR_DRAINED = 2, ERR_BAD_CMD = 3, ERR_WATCHDOG = 4 };
#define CMD_WAIT_FIELD 0x01        /* flag: start only once the reader's field has been off for a moment */
#define MAX_LEGS 12

typedef struct { uint8_t turn; int16_t value; } leg_t;             /* drive: 0.1 mm, + forward; turn: 0.1 degree, + left */
typedef struct { uint8_t seq, op, n, speed, flags; leg_t leg[MAX_LEGS]; } cmd_t;

/* command, 32 bytes: C5 seq op n speed(mm/s, 0 = default) flags, 12 legs of 2 bytes (bit 15 = turn, 15-bit signed
 * value), CRC-16. The CRC makes a half-written command invisible. Same seq as last time = already done. */
int cmd_parse(const uint8_t b[32], cmd_t *c);                      /* 1 = valid */
void cmd_pack(const cmd_t *c, uint8_t b[32]);

typedef struct { uint8_t seq, state, error, legs; uint16_t mv, min_mv; int16_t line_f, line_b; } status_t;
void status_pack(const status_t *s, uint8_t b[16]);                /* 5C seq state error mv(2) version legs line_f(2) line_b(2) min_mv(2) CRC(2) */
int status_parse(const uint8_t b[16], status_t *s);

typedef struct {
    uint16_t circ_um;              /* tyre circumference */
    uint16_t track_um;             /* distance between the two tyres' contact lines */
    uint8_t speed, accel;          /* mm/s; 10 mm/s2 */
    uint8_t power, flags;          /* % of full motor voltage; bit 0 left motor runs backwards, bit 1 right */
    uint16_t start_mv, stop_mv;    /* don't start below, stop below */
} config_t;
extern const config_t CONFIG_DEFAULT;
int config_parse(const uint8_t b[16], config_t *c);                /* CF 01 circ(2) track(2) speed accel power flags start(2) stop(2) CRC(2) */
void config_pack(const config_t *c, uint8_t b[16]);

uint16_t crc16(const uint8_t *p, int n);                           /* CCITT: 1021h, start FFFFh */
int ndef_text(const uint8_t *m, int n, const char **t);            /* finds the text record; returns its length, 0 = none */
int text_parse(const char *t, int n, cmd_t *c);                    /* "go 50 turn -90", "speed 60", "test"; 1 = understood */
#endif
