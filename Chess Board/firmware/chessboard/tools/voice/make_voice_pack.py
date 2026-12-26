"""Packs the clips voice_server.py saved into the board's voice pack.

    python tools/voice/make_voice_pack.py [clips_dir] [--rate 16000] [--out voice/voice.bin]

The pack is flat: each clip is only rumble-filtered, trimmed, resampled, set to
its voice's level and stored as IMA ADPCM (encoded by adpcm_shaped.c, built with
the tests' compiler). The tone is shaped on the board, by the equaliser the web app
sets (components/core/eq.c). Bleeps in a line become a 1 kHz tone. Keys are
normalised exactly like vpack_norm() in components/core/voicepack.c. The layout
is described in components/core/include/voicepack.h.

The pack goes into the flash partition "storage" (offset 0x420000, 0xBE0000 bytes):
over Wi-Fi with voice.ps1, or over USB with
    python -m esptool --chip esp32s3 write_flash 0x420000 voice/voice.bin
The rate is the highest of RATES that fits; --size 0x7E0000 packs for the old
partition table (8 MB at 0x820000).
"""
import argparse
import ctypes
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from collections import OrderedDict

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt

import speaker_eq

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.abspath(os.path.join(HERE, "..", ".."))
PARTITION_SIZE = 0xBE0000      # partitions.csv "storage"; 0x7E0000 before 2026-12-23
RATES = (16000, 12000, 11025, 10000, 8000)
FLAG_FLAT = 1                  # VP_FLAG_FLAT: the board's equaliser applies
BOARD_GAIN = 2.0 * 0.90 / 0.97   # SPEECH_FLAT_GAIN and the volume-100 gain in audio.c

INDEX_STEP = [-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8]
STEP = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88,
        97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658,
        724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660,
        4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818,
        18500, 20350, 22385, 24623, 27086, 29794, 32767]


def norm(s):
    """vpack_norm(): lowercase a-z0-9 words, apostrophes dropped, [bleep:x] -> bleep"""
    s = re.sub(r"\[bleep:[^\]]*\]", " bleep ", s)
    s = s.replace("'", "").replace("\u2019", "")
    out, space = [], False
    for ch in s:
        c = ch.lower() if "A" <= ch <= "Z" else ch
        if "a" <= c <= "z" or "0" <= c <= "9":
            out.append(c)
            space = False
        elif out and not space:
            out.append(" ")
            space = True
    return "".join(out).strip()


def _step(state, code):
    pred, idx = state
    step = STEP[idx]
    diff = step >> 3
    if code & 4:
        diff += step
    if code & 2:
        diff += step >> 1
    if code & 1:
        diff += step >> 2
    pred = pred - diff if code & 8 else pred + diff
    pred = max(-32768, min(32767, pred))
    idx = max(0, min(88, idx + INDEX_STEP[code & 15]))
    return pred, idx


def adpcm_decode(data, n):
    state, out = (0, 0), []
    for i in range(n):
        code = (data[i // 2] >> 4) if i & 1 else (data[i // 2] & 15)
        state = _step(state, code)
        out.append(state[0])
    return out


def shaped_encoder(rate, weighting):
    """adpcm_shaped.c as a function of int16 samples; weighting: b0 b1 b2 a1 a2."""
    sys.path.insert(0, os.path.join(FW, "tests"))
    from run import compiler
    tmp = tempfile.mkdtemp(prefix="adpcm")
    lib = os.path.join(tmp, "adpcm_shaped.dll" if os.name == "nt" else "adpcm_shaped.so")
    subprocess.run(compiler() + ["-shared", "-O2", "-o", lib, os.path.join(HERE, "adpcm_shaped.c")]
                   + ([] if os.name == "nt" else ["-fPIC"]), check=True)
    fn = ctypes.CDLL(lib).encode_shaped
    w = (ctypes.c_double * 5)(*weighting)

    def encode(pcm):
        out = ctypes.create_string_buffer((len(pcm) + 1) // 2)
        if fn(pcm.ctypes.data_as(ctypes.c_void_p), len(pcm), w, out):
            raise MemoryError("adpcm_shaped")
        return out.raw

    return encode


def trim(x, rate, pad_start, pad_end, floor_db=-42, listen=None):
    """Cuts the silence off x; `listen` (as long as x) is what decides where it starts and ends."""
    if not len(x):
        return x
    y, x = x, x if listen is None else listen
    peak = float(np.max(np.abs(x))) or 1.0
    thresh = peak * 10 ** (floor_db / 20)
    win = max(1, int(rate * 0.01))
    env = np.convolve(np.abs(x), np.ones(win) / win, mode="same")
    loud = np.nonzero(env > thresh)[0]
    if not len(loud):
        return x[:0]
    a = max(0, loud[0] - int(rate * pad_start))
    b = min(len(x), loud[-1] + int(rate * pad_end))
    y = y[a:b].copy()
    f = min(len(y) // 2, int(rate * 0.006))       # 6 ms fades: no clicks
    if f:
        ramp = np.linspace(0, 1, f)
        y[:f] *= ramp
        y[-f:] *= ramp[::-1]
    return y


def bleep(rate, seconds=0.32):
    t = np.arange(int(rate * seconds)) / rate
    y = 0.5 * np.sin(2 * np.pi * 1000 * t)
    f = int(rate * 0.01)
    y[:f] *= np.linspace(0, 1, f)
    y[-f:] *= np.linspace(1, 0, f)
    return y


def voice_gain(clips, src_rate, rate):
    """The gain that brings one voice to speaker_eq.TARGET_HEARD with the board's
    default sound, and its speech level before that gain (for the bleeps)."""
    words = sorted(k for k in clips if k[1] == "word")[::6] or sorted(clips)[::6]
    parts = [x for k in words for kind, x in clips[k] if kind == "speech"]
    if not parts:
        return 1.0, 0.1
    y = np.concatenate([np.concatenate([resample_poly(x, rate, src_rate), np.zeros(int(rate * 0.04))])
                        for x in parts])
    rms = float(np.sqrt(np.mean(y[np.abs(y) > 1e-4] ** 2)))
    gain = np.sqrt(speaker_eq.TARGET_HEARD / speaker_eq.heard(speaker_eq.default_eq(y, rate), rate)) / BOARD_GAIN
    return float(gain), rms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clips", nargs="?", default=os.path.join(HERE, "out"))
    ap.add_argument("--rate", type=int, default=0, help="default: the highest of RATES that fits")
    ap.add_argument("--size", type=lambda s: int(s, 0), default=PARTITION_SIZE, help="partition size")
    ap.add_argument("--out", default=os.path.join(FW, "voice", "voice.bin"))
    ap.add_argument("--vector", action="store_true", help="print the ADPCM test vector for test_core.c")
    ap.add_argument("--partial", action="store_true", help="leave out clips still being rendered (a trial run)")
    a = ap.parse_args()

    if a.vector:
        v = bytes([0x17, 0x3C, 0x80, 0xF2, 0x45, 0x9E, 0x07, 0x7A])
        print(", ".join(str(s) for s in adpcm_decode(v, 16)))
        return

    rows = []
    for l in open(os.path.join(a.clips, "manifest.jsonl"), encoding="utf-8"):
        try:
            rows.append(json.loads(l))
        except ValueError:
            if not a.partial:
                raise
    # group parts into clips, keeping the order the page sent them in
    clips = OrderedDict()
    for r in rows:
        k = (r["voice"], r["kind"], r["key"])
        clips.setdefault(k, {"voice": r["voice"], "kind": r["kind"], "key": r["key"], "event": r["event"],
                             "parts": {}, "n": r["parts"]})["parts"][r["part"]] = r
    src_rate = rows[0]["rate"] if rows else 24000
    rumble = butter(2, 100, "highpass", fs=src_rate, output="sos")   # the board cuts the rest of the bass
    bass = butter(4, speaker_eq.DEFAULT_HP_HZ, "highpass", fs=src_rate, output="sos")

    audio = {}
    for k, c in clips.items():
        word = c["kind"] == "word"
        pieces = []
        for i in range(c["n"]):
            r = c["parts"].get(i)
            if r is None:
                if a.partial:
                    pieces = None
                    break
                sys.exit(f"missing part {i} of {k}")
            if r["text"] == "[bleep]":
                pieces.append(("bleep", None))
                continue
            x = np.fromfile(os.path.join(a.clips, r["file"]), dtype="<f4").astype(np.float64)
            if not len(x):
                continue
            # silence is judged with the bass off, as the speaker hears it (and the pack stays short)
            x = trim(sosfilt(rumble, x), src_rate, 0.012 if word else 0.03, 0.03 if word else 0.08,
                     listen=sosfilt(bass, x))
            if len(x):
                pieces.append(("speech", x))
        if pieces is not None:
            audio[k] = pieces

    total = sum(sum(len(x) for kind, x in p if kind == "speech") for p in audio.values()) / src_rate
    # 100 kB for the tables, strings and gaps (~52 kB with 1,800 clips); checked again below
    rate = a.rate or next((r for r in RATES if total * r / 2 + 100_000 <= a.size), RATES[-1])
    print(f"{len(clips)} clips, {total:.0f} s of speech, packing at {rate} Hz")
    if not a.rate and rate < RATES[0]:
        print(f"  note: too much speech for {RATES[0]} Hz, so it will sound worse")

    voices, encoded = OrderedDict(), []
    encode = shaped_encoder(rate, speaker_eq.noise_weight(rate))
    clips = OrderedDict((k, c) for k, c in clips.items() if k in audio)
    levels = {v: voice_gain({k: p for k, p in audio.items() if k[0] == v}, src_rate, rate)
              for v in OrderedDict.fromkeys(k[0] for k in audio)}
    for k, pieces in audio.items():
        gain, rms = levels[k[0]]
        segs = []
        for kind, x in pieces:
            if kind == "bleep":
                segs.append(bleep(rate) * (rms * np.sqrt(2) * 0.7 / 0.5))   # a little under the speech
            else:
                y = resample_poly(x, rate, src_rate) if rate != src_rate else x
                segs.append(y)
            segs.append(np.zeros(int(rate * 0.04)))
        y = np.concatenate(segs[:-1]) if segs else np.zeros(1)
        y = speaker_eq.limit(y * gain, rate)
        pcm = np.clip(np.round(y * 32767), -32768, 32767).astype(np.int16)
        c = clips[k]
        voices.setdefault(c["voice"], []).append(len(encoded))
        encoded.append((c, pcm, encode(pcm)))

    # strings: normalised keys and event names
    strings, offs = bytearray(b"\0"), {}

    def s_off(s):
        if s not in offs:
            offs[s] = len(strings)
            strings.extend(s.encode() + b"\0")
        return offs[s]

    order = [i for v in voices.values() for i in v]
    nv, nc = len(voices), len(order)
    tables = 32 + nv * 24 + nc * 20
    clip_recs, data = bytearray(), bytearray()
    keys_seen = set()
    for i in order:
        c, pcm, enc = encoded[i]
        key = norm(c["key"])
        if (c["voice"], c["kind"], key) in keys_seen:
            print(f"  note: {c['voice']} has '{key}' twice")
        keys_seen.add((c["voice"], c["kind"], key))
        ev = s_off(c["event"]) if c["event"] else 0xFFFFFFFF
        clip_recs += struct.pack("<IIIIB3x", s_off(key), ev, len(data), len(pcm), 0 if c["kind"] == "word" else 1)
        data += struct.pack("<hBx", 0, 0) + enc
    voice_recs, first = bytearray(), 0
    for vid, idx in voices.items():
        voice_recs += struct.pack("<16sII", vid.encode()[:16], first, len(idx))
        first += len(idx)
    data_off = tables + len(strings)
    data_off += (-data_off) % 4
    header = struct.pack("<4sHHHHIIIII", b"CBV1", 1, rate, nv, FLAG_FLAT, nc, tables, len(strings), data_off, len(data))
    blob = header + voice_recs + clip_recs + strings
    blob += b"\0" * (data_off - len(blob)) + data
    if len(blob) > a.size:
        sys.exit(f"pack is {len(blob)} bytes, more than the {a.size} byte partition: use a lower --rate")
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "wb") as f:
        f.write(blob)

    # check: the first clip decodes back close to what went in
    c, pcm, enc = encoded[order[0]]
    back = np.array(adpcm_decode(enc, len(pcm)))
    err = float(np.sqrt(np.mean((back - pcm) ** 2)) / max(1.0, float(np.sqrt(np.mean(pcm.astype(float) ** 2)))))
    summary = {"rate": rate, "bytes": len(blob), "voices": {v: len(i) for v, i in voices.items()},
               "seconds": round(sum(len(p) for _, p, _ in encoded) / rate, 1), "adpcm_rel_error": round(err, 3)}
    with open(os.path.splitext(a.out)[0] + ".json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1)
    print(f"wrote {a.out}: {len(blob) / 1e6:.2f} MB of {a.size / 1e6:.2f}, "
          f"{summary['seconds']} s, {nv} voices, {nc} clips, ADPCM error {err:.3f}")


if __name__ == "__main__":
    main()
