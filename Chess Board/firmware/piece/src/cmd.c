#include "cmd.h"

const config_t CONFIG_DEFAULT = {37699, 23400, 80, 30, 100, 0, 2150, 1900};
#define FW_VERSION 1

static uint16_t u16(const uint8_t *p) { return (uint16_t)(p[0] | p[1] << 8); }
static void put16(uint8_t *p, uint16_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }

uint16_t crc16(const uint8_t *p, int n)
{
    uint16_t c = 0xFFFF;
    while (n--) {
        c ^= (uint16_t)(*p++ << 8);
        for (int i = 0; i < 8; i++) c = (uint16_t)(c & 0x8000 ? c << 1 ^ 0x1021 : c << 1);
    }
    return c;
}

int cmd_parse(const uint8_t b[32], cmd_t *c)
{
    if (b[0] != 0xC5 || crc16(b, 30) != u16(b + 30) || b[1] == 0 || b[3] > MAX_LEGS) return 0;
    c->seq = b[1]; c->op = b[2]; c->n = b[3]; c->speed = b[4]; c->flags = b[5];
    for (int i = 0; i < MAX_LEGS; i++) {
        uint16_t w = u16(b + 6 + 2 * i);
        c->leg[i].turn = (uint8_t)(w >> 15);
        c->leg[i].value = (int16_t)((int16_t)(uint16_t)(w << 1) / 2);     /* sign-extend 15 bits */
    }
    return 1;
}

void cmd_pack(const cmd_t *c, uint8_t b[32])
{
    b[0] = 0xC5; b[1] = c->seq; b[2] = c->op; b[3] = c->n; b[4] = c->speed; b[5] = c->flags;
    for (int i = 0; i < MAX_LEGS; i++)
        put16(b + 6 + 2 * i, i < c->n ? (uint16_t)(c->leg[i].turn << 15 | (c->leg[i].value & 0x7FFF)) : 0);
    put16(b + 30, crc16(b, 30));
}

void status_pack(const status_t *s, uint8_t b[16])
{
    b[0] = 0x5C; b[1] = s->seq; b[2] = s->state; b[3] = s->error;
    put16(b + 4, s->mv); b[6] = FW_VERSION; b[7] = s->legs;
    put16(b + 8, (uint16_t)s->line_f); put16(b + 10, (uint16_t)s->line_b); put16(b + 12, s->min_mv);
    put16(b + 14, crc16(b, 14));
}

int status_parse(const uint8_t b[16], status_t *s)
{
    if (b[0] != 0x5C || crc16(b, 14) != u16(b + 14)) return 0;
    s->seq = b[1]; s->state = b[2]; s->error = b[3]; s->mv = u16(b + 4); s->legs = b[7];
    s->line_f = (int16_t)u16(b + 8); s->line_b = (int16_t)u16(b + 10); s->min_mv = u16(b + 12);
    return 1;
}

int config_parse(const uint8_t b[16], config_t *c)
{
    if (b[0] != 0xCF || b[1] != 1 || crc16(b, 14) != u16(b + 14)) return 0;
    config_t k = {u16(b + 2), u16(b + 4), b[6], b[7], b[8], b[9], u16(b + 10), u16(b + 12)};
    if (k.circ_um < 20000 || k.track_um < 10000 || !k.speed || !k.accel || k.power < 20 || k.power > 100 || k.stop_mv < 1850 ||
        k.start_mv < k.stop_mv || k.start_mv > 2600) return 0;
    *c = k;
    return 1;
}

void config_pack(const config_t *c, uint8_t b[16])
{
    b[0] = 0xCF; b[1] = 1; put16(b + 2, c->circ_um); put16(b + 4, c->track_um);
    b[6] = c->speed; b[7] = c->accel; b[8] = c->power; b[9] = c->flags;
    put16(b + 10, c->start_mv); put16(b + 12, c->stop_mv); put16(b + 14, crc16(b, 14));
}

int ndef_text(const uint8_t *m, int n, const char **t)
{
    int i = 0;
    while (i < n && m[i] == 0) i++;                                 /* NULL TLVs */
    if (i + 2 > n || m[i] != 0x03 || m[i + 1] == 0xFF) return 0;    /* no short NDEF message */
    int len = m[i + 1];
    const uint8_t *r = m + i + 2;
    if (i + 2 + len > n || len < 5) return 0;
    if ((r[0] & 0x17) != 0x11 || r[1] != 1) return 0;               /* short record, well-known type of 1 letter */
    int id = r[0] & 0x08 ? 1 : 0, pl = r[2];
    if (id && r[3] != 0) return 0;
    r += 3 + id;
    if (r[0] != 'T' || pl < 1 || r + 1 + pl > m + n) return 0;
    int lang = r[1] & 0x3F;
    if ((r[1] & 0x80) || 1 + lang > pl) return 0;                   /* UTF-16: not understood */
    *t = (const char *)r + 2 + lang;
    return pl - 1 - lang;
}

static int word(const char *t, int n, int *i, const char *w)
{
    int j = *i;
    for (; *w; w++, j++)
        if (j >= n || (t[j] | 0x20) != *w) return 0;
    *i = j;
    return 1;
}

static int number(const char *t, int n, int *i, int limit, int *out)
{
    int j = *i, neg = 0, v = 0, d = 0;
    while (j < n && t[j] == ' ') j++;
    if (j < n && t[j] == '-') { neg = 1; j++; }
    for (; j < n && t[j] >= '0' && t[j] <= '9'; j++, d++) { v = v * 10 + t[j] - '0'; if (v > limit) return 0; }
    if (!d) return 0;
    *i = j; *out = neg ? -v : v;
    return 1;
}

int text_parse(const char *t, int n, cmd_t *c)
{
    int i = 0, v;
    c->seq = 0; c->op = OP_PATH; c->n = 0; c->speed = 0; c->flags = CMD_WAIT_FIELD;
    for (;;) {
        while (i < n && (t[i] == ' ' || t[i] == ',' || t[i] == '\n' || t[i] == '\r')) i++;
        if (i >= n) return c->op != OP_PATH || c->n > 0;
        if (word(t, n, &i, "test")) c->op = OP_SELFTEST;
        else if (word(t, n, &i, "blink")) c->op = OP_BLINK;
        else if (word(t, n, &i, "speed")) { if (!number(t, n, &i, 255, &v) || v <= 0) return 0; c->speed = (uint8_t)v; }
        else {
            int turn = word(t, n, &i, "turn");
            if (!turn && !word(t, n, &i, "go")) return 0;
            if (c->n == MAX_LEGS || !number(t, n, &i, 1500, &v)) return 0;
            c->leg[c->n].turn = (uint8_t)turn; c->leg[c->n++].value = (int16_t)(v * 10);
        }
    }
}
