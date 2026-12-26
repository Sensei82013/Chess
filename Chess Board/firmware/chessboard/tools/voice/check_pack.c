/* Checks a voice pack with the firmware's own code (components/core/voicepack.c):
 *   check_pack <voice.bin> <lines.txt> [wav_dir [say.txt]]
 * lines.txt: "voice<TAB>text" per line, each must resolve. Every legal move in a
 * few positions, in words, must resolve in every voice. With wav_dir, a few
 * utterances (or those of say.txt, same form as lines.txt) are decoded to WAV
 * files. Built and run by check_pack.py. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "chess.h"
#include "voicepack.h"

static uint8_t *pack;
static long pack_len;
static vpack_t v;

static int decode(const int32_t *items, int n, int16_t *out, int max)
{
    int len = 0;
    for (int i = 0; i < n; i++) {
        if (items[i] < 0) {
            int ms = -items[i], k = v.rate * ms / 1000;
            for (int j = 0; j < k && len < max; j++) out[len++] = 0;
            continue;
        }
        vp_clip_t c;
        vpack_clip(&v, items[i], &c);
        const uint8_t *d = pack + v.data_off + c.data;
        adpcm_t s = {.pred = (int16_t)(d[0] | d[1] << 8), .index = (int8_t)d[2]};
        int phase = 0, ns = (int)c.samples;
        if (len + ns > max) ns = max - len;
        adpcm_decode(&s, d + 4, ns, out + len, &phase);
        len += ns;
    }
    return len;
}

static void wav(const char *path, const int16_t *pcm, int n, int rate)
{
    FILE *f = fopen(path, "wb");
    if (!f) return;
    uint32_t data = (uint32_t)n * 2, riff = 36 + data, br = (uint32_t)rate * 2, fmt = 16, sr = (uint32_t)rate;
    uint16_t pcm_fmt = 1, ch = 1, align = 2, bits = 16;
    fwrite("RIFF", 1, 4, f); fwrite(&riff, 4, 1, f); fwrite("WAVEfmt ", 1, 8, f); fwrite(&fmt, 4, 1, f);
    fwrite(&pcm_fmt, 2, 1, f); fwrite(&ch, 2, 1, f); fwrite(&sr, 4, 1, f); fwrite(&br, 4, 1, f);
    fwrite(&align, 2, 1, f); fwrite(&bits, 2, 1, f); fwrite("data", 1, 4, f); fwrite(&data, 4, 1, f);
    fwrite(pcm, 2, (size_t)n, f);
    fclose(f);
}

int main(int argc, char **argv)
{
    if (argc < 3) { fprintf(stderr, "use: check_pack voice.bin lines.txt [wav_dir]\n"); return 2; }
    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror(argv[1]); return 2; }
    fseek(f, 0, SEEK_END); pack_len = ftell(f); fseek(f, 0, SEEK_SET);
    pack = malloc((size_t)pack_len);
    if (fread(pack, 1, (size_t)pack_len, f) != (size_t)pack_len) return 2;
    fclose(f);
    size_t need = vpack_index_size(pack, (size_t)pack_len);
    if (!need || !vpack_open(&v, pack, need) || v.data_off + v.data_size > (uint32_t)pack_len) {
        printf("not a valid pack\n");
        return 1;
    }
    printf("pack: %u voices, %u clips, %u Hz, index %u bytes\n", v.voices, (unsigned)v.clips, v.rate, (unsigned)need);
    int fails = 0, lines = 0;
    int32_t items[VP_MAX_ITEMS];

    FILE *lf = fopen(argv[2], "rb");
    char buf[2048];
    while (lf && fgets(buf, sizeof buf, lf)) {
        buf[strcspn(buf, "\r\n")] = 0;
        char *tab = strchr(buf, '\t');
        if (!tab) continue;
        *tab = 0;
        int voice = vpack_voice(&v, buf);
        lines++;
        if (voice < 0 || vpack_resolve(&v, voice, tab + 1, items, VP_MAX_ITEMS) <= 0) {
            if (fails++ < 20) printf("  line not found: %s: %s\n", buf, tab + 1);
        }
    }
    if (lf) fclose(lf);
    printf("lines: %d checked, %d missing\n", lines, fails);

    static const char *const FENS[] = {
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    };
    int moves = 0, mfails = 0;
    for (unsigned i = 0; i < sizeof FENS / sizeof FENS[0]; i++) {
        position_t p;
        chess_from_fen(&p, FENS[i]);
        for (int side = 0; side < 2; side++) {
            move_t ms[CHESS_MAX_MOVES];
            int n = chess_legal_moves(&p, ms);
            for (int k = 0; k < n; k++) {
                position_t q = p;
                chess_make(&q, ms[k]);
                char words[96];
                chess_move_words(&p, ms[k], chess_status(&q), words, sizeof words);
                for (int voice = 0; voice < v.voices; voice++) {
                    moves++;
                    if (vpack_resolve(&v, voice, words, items, VP_MAX_ITEMS) <= 0 && mfails++ < 10)
                        printf("  move not found: %s: %s\n", vpack_voice_id(&v, voice), words);
                }
            }
            p.side ^= 1;     /* the other side's moves too (good enough for words) */
            p.ep = -1;
        }
    }
    printf("moves: %d checked, %d missing\n", moves, mfails);

    if (argc > 3) {
        static int16_t pcm[16000 * 20];
        static const char *const SAY[][2] = {
            {"pbp", "Knight takes g4, check"}, {"pbp", "e pawn takes d8, promotes to queen, checkmate"},
            {"zen", "Castles kingside"}, {"bongcloud", "Queen to h4, checkmate. White wins."},
            {"grandma", "Pawn to e4."}, {"library", "Your move."},
        };
        FILE *sf = argc > 4 ? fopen(argv[4], "rb") : NULL;
        if (argc > 4 && !sf) { perror(argv[4]); return 2; }
        for (unsigned i = 0; sf || i < sizeof SAY / sizeof SAY[0]; i++) {
            const char *who, *what;
            if (sf) {
                if (!fgets(buf, sizeof buf, sf)) break;
                buf[strcspn(buf, "\r\n")] = 0;
                char *tab = strchr(buf, '\t');
                if (!tab) continue;
                *tab = 0;
                who = buf;
                what = tab + 1;
            } else {
                who = SAY[i][0];
                what = SAY[i][1];
            }
            int n = vpack_resolve(&v, vpack_voice(&v, who), what, items, VP_MAX_ITEMS);
            if (n <= 0) { printf("  wav: cannot say %s\n", what); fails++; continue; }
            int len = decode(items, n, pcm, (int)(sizeof pcm / sizeof pcm[0]));
            long sum = 0; int peak = 0;
            for (int k = 0; k < len; k++) { int a = abs(pcm[k]); if (a > peak) peak = a; sum += (long)pcm[k] * pcm[k] / 1000; }
            char path[600];
            snprintf(path, sizeof path, "%s/say%u-%s.wav", argv[3], i, who);
            wav(path, pcm, len, v.rate);
            printf("  %s \"%s\": %d clips, %.2f s, peak %.2f\n", who, what, (n + 1) / 2,
                   (double)len / v.rate, peak / 32768.0);
        }
        if (sf) fclose(sf);
    }
    return fails || mfails ? 1 : 0;
}
