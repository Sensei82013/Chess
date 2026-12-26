#include "voicepack.h"
#include <stdio.h>
#include <string.h>
#include "tile_map.h"

static uint16_t rd16(const uint8_t *p) { return (uint16_t)(p[0] | p[1] << 8); }
static uint32_t rd32(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }

size_t vpack_index_size(const uint8_t *h, size_t len)
{
    if (len < VP_HEADER_SIZE || memcmp(h, "CBV1", 4) || rd16(h + 4) != 1) return 0;
    uint32_t strings_off = rd32(h + 16), strings_size = rd32(h + 20), data_off = rd32(h + 24);
    uint32_t need = strings_off + strings_size;
    uint32_t tables = VP_HEADER_SIZE + (uint32_t)rd16(h + 8) * VP_VOICE_SIZE + rd32(h + 12) * VP_CLIP_SIZE;
    if (strings_off < tables || need > data_off) return 0;
    return need;
}

bool vpack_open(vpack_t *v, const uint8_t *index, size_t len)
{
    size_t need = vpack_index_size(index, len);
    if (!need || len < need) return false;
    memset(v, 0, sizeof *v);
    v->index = index;
    v->index_size = need;
    v->rate = rd16(index + 6);
    v->voices = rd16(index + 8);
    v->flags = rd16(index + 10);
    v->clips = rd32(index + 12);
    v->strings_off = rd32(index + 16);
    v->strings_size = rd32(index + 20);
    v->data_off = rd32(index + 24);
    v->data_size = rd32(index + 28);
    if (!v->rate || !v->voices || !v->clips || index[need - 1] != 0) return false;
    for (int i = 0; i < v->voices; i++) {
        const uint8_t *p = index + VP_HEADER_SIZE + i * VP_VOICE_SIZE;
        if (rd32(p + 16) + rd32(p + 20) > v->clips) return false;
    }
    return true;
}

const char *vpack_str(const vpack_t *v, uint32_t off)
{
    if (off >= v->strings_size) return NULL;
    return (const char *)v->index + v->strings_off + off;
}

static const uint8_t *voice_rec(const vpack_t *v, int voice)
{
    if (voice < 0 || voice >= v->voices) return NULL;
    return v->index + VP_HEADER_SIZE + voice * VP_VOICE_SIZE;
}

int vpack_voice(const vpack_t *v, const char *id)
{
    for (int i = 0; i < v->voices; i++) {
        const uint8_t *p = voice_rec(v, i);
        if (!strncmp((const char *)p, id, 16)) return i;
    }
    return -1;
}

const char *vpack_voice_id(const vpack_t *v, int voice)
{
    static char id[17];
    const uint8_t *p = voice_rec(v, voice);
    if (!p) return "";
    memcpy(id, p, 16);
    id[16] = 0;
    return id;
}

bool vpack_clip(const vpack_t *v, int clip, vp_clip_t *out)
{
    if (clip < 0 || (uint32_t)clip >= v->clips) return false;
    const uint8_t *p = v->index + VP_HEADER_SIZE + v->voices * VP_VOICE_SIZE + clip * VP_CLIP_SIZE;
    out->key = rd32(p);
    out->event = rd32(p + 4);
    out->data = rd32(p + 8);
    out->samples = rd32(p + 12);
    out->kind = p[16];
    return out->data + 4 + (out->samples + 1) / 2 <= v->data_size;
}

void vpack_norm(const char *in, char *out, size_t size)
{
    size_t n = 0;
    bool space = false;
    if (!size) return;
    for (const unsigned char *p = (const unsigned char *)in; *p && n + 1 < size;) {
        if (*p == '[' && !strncmp((const char *)p + 1, "bleep:", 6)) {
            const char *end = strchr((const char *)p, ']');
            p = end ? (const unsigned char *)end + 1 : p + strlen((const char *)p);
            if (n && !space && n + 1 < size) out[n++] = ' ';
            for (const char *w = "bleep"; *w && n + 1 < size; w++) out[n++] = *w;
            space = false;
            if (n + 1 < size) { out[n++] = ' '; space = true; }
            continue;
        }
        if (*p == '\'') { p++; continue; }
        if (p[0] == 0xE2 && p[1] == 0x80 && p[2] == 0x99) { p += 3; continue; }   /* ’ */
        unsigned char c = *p++;
        if (c >= 'A' && c <= 'Z') c = (unsigned char)(c + 32);
        if ((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')) {
            out[n++] = (char)c;
            space = false;
        } else if (n && !space) {
            out[n++] = ' ';
            space = true;
        }
    }
    while (n && out[n - 1] == ' ') n--;
    out[n] = 0;
}

int vpack_find(const vpack_t *v, int voice, const char *key, int kind)
{
    const uint8_t *p = voice_rec(v, voice);
    if (!p || !*key) return -1;
    uint32_t first = rd32(p + 16), count = rd32(p + 20);
    for (uint32_t i = first; i < first + count; i++) {
        vp_clip_t c;
        if (!vpack_clip(v, (int)i, &c) || c.kind != kind) continue;
        const char *k = vpack_str(v, c.key);
        if (k && !strcmp(k, key)) return (int)i;
    }
    return -1;
}

/* A normalised sentence as a run of word clips, longest first (up to 3 words) */
static int words(const vpack_t *v, int voice, const char *s, int32_t *items, int max)
{
    const char *tok[24];
    int lens[24], nt = 0;
    for (const char *p = s; *p;) {
        while (*p == ' ') p++;
        if (!*p) break;
        if (nt == 24) return -1;
        tok[nt] = p;
        while (*p && *p != ' ') p++;
        lens[nt] = (int)(p - tok[nt]);
        nt++;
    }
    int n = 0;
    for (int i = 0; i < nt;) {
        int found = -1, used = 0;
        for (int w = 3; w >= 1 && found < 0; w--) {
            if (i + w > nt) continue;
            char key[48];
            int len = (int)(tok[i + w - 1] + lens[i + w - 1] - tok[i]);
            if (len >= (int)sizeof key) continue;
            memcpy(key, tok[i], (size_t)len);
            key[len] = 0;
            found = vpack_find(v, voice, key, VP_KIND_WORD);
            used = w;
        }
        if (found < 0 || n + 2 > max) return -1;
        if (n) items[n++] = -VP_GAP_WORD_MS;
        items[n++] = found;
        i += used;
    }
    return n;
}

int vpack_resolve(const vpack_t *v, int voice, const char *text, int32_t *items, int max)
{
    enum { MAXS = 16, SLEN = 200 };
    static char norm[MAXS][SLEN];
    char joined[MAXS * SLEN / 4];
    int ns = 0;
    if (voice < 0 || voice >= v->voices || !text) return -1;

    /* sentences end at . ! ? or an ellipsis, followed by a space or the end */
    const char *start = text;
    for (const char *p = text;; p++) {
        bool end = !*p;
        if (!end && (*p == '.' || *p == '!' || *p == '?' || ((unsigned char)p[0] == 0xE2 && (unsigned char)p[1] == 0x80 && (unsigned char)p[2] == 0xA6))) {
            const char *q = p;
            while (*q == '.' || *q == '!' || *q == '?' || ((unsigned char)q[0] == 0xE2 && (unsigned char)q[1] == 0x80 && (unsigned char)q[2] == 0xA6))
                q += (*q == '.' || *q == '!' || *q == '?') ? 1 : 3;
            if (*q == ' ' || *q == '\n' || !*q) { p = q; end = true; }
        }
        if (!end) continue;
        size_t len = (size_t)(p - start);
        if (len) {
            char raw[SLEN * 2];
            if (len >= sizeof raw || ns == MAXS) return -1;
            memcpy(raw, start, len);
            raw[len] = 0;
            vpack_norm(raw, norm[ns], SLEN);
            if (norm[ns][0]) ns++;
        }
        if (!*p) break;
        start = p;
    }
    if (!ns) return -1;

    int n = 0;
    for (int i = 0; i < ns;) {
        int got = -1, next = i + 1;
        /* the longest run of sentences that is one of the voice's lines */
        for (int j = ns; j > i && got < 0; j--) {
            size_t len = 0;
            joined[0] = 0;
            for (int k = i; k < j; k++) {
                size_t l = strlen(norm[k]);
                if (len + l + 2 > sizeof joined) { len = sizeof joined; break; }
                if (len) joined[len++] = ' ';
                memcpy(joined + len, norm[k], l + 1);
                len += l;
            }
            if (len >= sizeof joined) continue;
            got = vpack_find(v, voice, joined, VP_KIND_LINE);
            if (got >= 0) next = j;
        }
        if (n && n < max) items[n++] = -VP_GAP_SENTENCE_MS;
        if (got >= 0) {
            if (n >= max) return -1;
            items[n++] = got;
        } else {
            int w = words(v, voice, norm[i], items + n, max - n);
            if (w < 0) return -1;
            n += w;
        }
        i = next;
    }
    return n;
}

int vpack_event(const vpack_t *v, int voice, const char *event, uint32_t rnd)
{
    const uint8_t *p = voice_rec(v, voice);
    if (!p) return -1;
    uint32_t first = rd32(p + 16), count = rd32(p + 20), hits = 0;
    for (int pass = 0; pass < 2; pass++) {
        uint32_t pick = hits ? rnd % hits : 0, seen = 0;
        for (uint32_t i = first; i < first + count; i++) {
            vp_clip_t c;
            if (!vpack_clip(v, (int)i, &c) || c.kind != VP_KIND_LINE) continue;
            const char *e = vpack_str(v, c.event);
            if (!e || strcmp(e, event)) continue;
            if (pass == 0) hits++;
            else if (seen++ == pick) return (int)i;
        }
        if (!hits) return -1;
    }
    return -1;
}

/* ---- moves in words ---- */

static const char *const PIECE_NAME[] = {"", "Pawn", "Knight", "Bishop", "Rook", "Queen", "King"};

void chess_move_words(const position_t *p, move_t m, chess_status_t after, char *buf, size_t len)
{
    const char *tail = after == CHESS_CHECKMATE ? ", checkmate" : after == CHESS_CHECK ? ", check" : "";
    int type = PIECE_TYPE(p->sq[m.from]);
    char to[3], from[3] = "";
    square_name(m.to, to);
    if (m.flags & MF_CASTLE) {
        snprintf(buf, len, "Castles %s%s", (m.to & 7) == 6 ? "kingside" : "queenside", tail);
        return;
    }
    char promo[32] = "";
    if (m.promo) {
        char low[8];
        snprintf(low, sizeof low, "%s", PIECE_NAME[m.promo]);
        low[0] = (char)(low[0] | 0x20);
        snprintf(promo, sizeof promo, ", promotes to %s", low);
    }
    bool takes = (m.flags & MF_CAPTURE) != 0;
    if (type == PT_PAWN) {
        if (takes) snprintf(buf, len, "%c pawn takes %s%s%s", 'a' + (m.from & 7), to, promo, tail);
        else snprintf(buf, len, "Pawn to %s%s%s", to, promo, tail);
        return;
    }
    /* another piece of the same kind that could go there too: say where from */
    move_t moves[CHESS_MAX_MOVES];
    int n = chess_legal_moves(p, moves);
    bool other = false, same_file = false, same_rank = false;
    for (int i = 0; i < n; i++) {
        move_t o = moves[i];
        if (o.to != m.to || o.from == m.from || PIECE_TYPE(p->sq[o.from]) != type) continue;
        other = true;
        if ((o.from & 7) == (m.from & 7)) same_file = true;
        if ((o.from >> 3) == (m.from >> 3)) same_rank = true;
    }
    if (other) {
        char sq[3];
        square_name(m.from, sq);
        if (!same_file) { from[0] = sq[0]; from[1] = 0; }
        else if (!same_rank) { from[0] = sq[1]; from[1] = 0; }
        else { from[0] = sq[0]; from[1] = sq[1]; from[2] = 0; }
    }
    snprintf(buf, len, "%s%s%s%s %s%s%s", PIECE_NAME[type], from[0] ? " from " : "", from,
             takes ? " takes" : " to", to, promo, tail);
}

/* ---- IMA ADPCM ---- */

static const int8_t INDEX_STEP[16] = {-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8};
static const int16_t STEP[89] = {
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97,
    107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796,
    876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871,
    5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623,
    27086, 29794, 32767};

static int16_t step_once(adpcm_t *s, int code)
{
    int step = STEP[s->index], diff = step >> 3;
    if (code & 4) diff += step;
    if (code & 2) diff += step >> 1;
    if (code & 1) diff += step >> 2;
    int pred = s->pred + ((code & 8) ? -diff : diff);
    if (pred > 32767) pred = 32767;
    if (pred < -32768) pred = -32768;
    s->pred = (int16_t)pred;
    int idx = s->index + INDEX_STEP[code & 15];
    s->index = (int8_t)(idx < 0 ? 0 : idx > 88 ? 88 : idx);
    return s->pred;
}

void adpcm_decode(adpcm_t *s, const uint8_t *in, int n, int16_t *out, int *phase)
{
    int ph = *phase;
    for (int i = 0; i < n; i++) {
        int code = ph ? (*in++ >> 4) : (*in & 15);
        ph ^= 1;
        out[i] = step_once(s, code);
    }
    *phase = ph;
}

void adpcm_encode(adpcm_t *s, const int16_t *in, int n, uint8_t *out)
{
    for (int i = 0; i < n; i++) {
        int diff = in[i] - s->pred, code = 0, step = STEP[s->index];
        if (diff < 0) { code = 8; diff = -diff; }
        if (diff >= step) { code |= 4; diff -= step; }
        step >>= 1;
        if (diff >= step) { code |= 2; diff -= step; }
        step >>= 1;
        if (diff >= step) code |= 1;
        step_once(s, code);
        if (i & 1) out[i / 2] |= (uint8_t)(code << 4);
        else out[i / 2] = (uint8_t)code;
    }
}
