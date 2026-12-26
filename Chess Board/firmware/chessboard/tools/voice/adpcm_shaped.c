/* IMA ADPCM encoder for the voice pack that searches ahead: it keeps the best
 * KEEP ways of coding the clip so far and picks the one whose error, weighted by
 * a biquad, is smallest. The weighting lets the noise gather where the speaker is
 * weak. The output is ordinary IMA ADPCM (low nibble first, from predictor 0,
 * step index 0): the firmware decodes it as before.
 * Built and loaded by make_voice_pack.py. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define KEEP 8

#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif

static const int INDEX_STEP[16] = {-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8};
static const int STEP[89] = {7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60,
    66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598,
    658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026,
    4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350,
    22385, 24623, 27086, 29794, 32767};

typedef struct {
    double cost, z1, z2;
    int pred, idx;
    uint8_t code, parent;
} path_t;

/* b: b0 b1 b2 a1 a2 of the weighting. out: (n + 1) / 2 bytes. Returns 0, or -1 out of memory. */
API int encode_shaped(const int16_t *pcm, int n, const double *b, uint8_t *out)
{
    uint8_t (*codes)[KEEP] = malloc((size_t)(n ? n : 1) * sizeof *codes);
    uint8_t (*parents)[KEEP] = malloc((size_t)(n ? n : 1) * sizeof *parents);
    if (!codes || !parents) { free(codes); free(parents); return -1; }
    path_t cur[KEEP] = {{0}}, next[KEEP];
    int ncur = 1;
    for (int t = 0; t < n; t++) {
        int nnext = 0;
        for (int k = 0; k < ncur; k++) {
            const path_t *p = &cur[k];
            int step = STEP[p->idx], d = pcm[t] - p->pred, sign = d < 0 ? 8 : 0;
            int m = abs(d) * 4 / step;
            if (m > 7) m = 7;
            int list[8], nl = 0;
            for (int c = m - 2; c <= m + 2; c++)
                if (c >= 0 && c <= 7) list[nl++] = sign | c;
            if (m == 0) { list[nl++] = sign ^ 8; list[nl++] = (sign ^ 8) | 1; }
            for (int i = 0; i < nl; i++) {
                int code = list[i], diff = step >> 3;
                if (code & 4) diff += step;
                if (code & 2) diff += step >> 1;
                if (code & 1) diff += step >> 2;
                int pred = code & 8 ? p->pred - diff : p->pred + diff;
                if (pred > 32767) pred = 32767;
                if (pred < -32768) pred = -32768;
                int idx = p->idx + INDEX_STEP[code];
                if (idx < 0) idx = 0;
                if (idx > 88) idx = 88;
                double v = pcm[t] - pred, y = b[0] * v + p->z1, cost = p->cost + y * y;
                if (nnext == KEEP && cost >= next[KEEP - 1].cost) continue;
                /* two paths in the same decoder state: only the cheaper one can win */
                int at = -1;
                for (int j = 0; j < nnext; j++)
                    if (next[j].pred == pred && next[j].idx == idx) { at = j; break; }
                if (at >= 0) {
                    if (cost >= next[at].cost) continue;
                } else {
                    at = nnext < KEEP ? nnext++ : KEEP - 1;
                }
                while (at > 0 && next[at - 1].cost > cost) { next[at] = next[at - 1]; at--; }
                next[at] = (path_t){cost, b[1] * v - b[3] * y + p->z2, b[2] * v - b[4] * y, pred, idx,
                                    (uint8_t)code, (uint8_t)k};
            }
        }
        for (int j = 0; j < nnext; j++) { codes[t][j] = next[j].code; parents[t][j] = next[j].parent; }
        memcpy(cur, next, (size_t)nnext * sizeof *cur);
        ncur = nnext;
    }
    memset(out, 0, (size_t)(n + 1) / 2);
    for (int t = n - 1, k = 0; t >= 0; t--) {        /* cur[0] is the cheapest path */
        out[t / 2] |= (uint8_t)(codes[t][k] << (t & 1 ? 4 : 0));
        k = parents[t][k];
    }
    free(codes);
    free(parents);
    return 0;
}
