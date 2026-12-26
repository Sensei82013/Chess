"""Checks a voice pack with the firmware's own matching code.

    python tools/voice/check_pack.py [voice/voice.bin] [--wav DIR [--say FILE]]

Every line the renderer sent (from tools/voice/out/manifest.jsonl) must resolve
in its voice, and every legal move in a few positions, in words, in every voice.
--wav decodes a few utterances to WAV files to listen to (--say: those of FILE,
"voice<TAB>text" per line).
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(FW, "tests"))
from run import compiler  # noqa: E402

CORE = os.path.join(FW, "components", "core")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pack", nargs="?", default=os.path.join(FW, "voice", "voice.bin"))
    ap.add_argument("--wav")
    ap.add_argument("--say")
    ap.add_argument("--clips", default=os.path.join(HERE, "out"))
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        lines = os.path.join(tmp, "lines.txt")
        seen = set()
        with open(lines, "w", encoding="utf-8", newline="\n") as f:
            for l in open(os.path.join(a.clips, "manifest.jsonl"), encoding="utf-8"):
                r = json.loads(l)
                if r["kind"] == "line" and (r["voice"], r["key"]) not in seen:
                    seen.add((r["voice"], r["key"]))
                    f.write(f"{r['voice']}\t{r['key']}\n")
        exe = os.path.join(tmp, "check_pack.exe" if os.name == "nt" else "check_pack")
        srcs = [os.path.join(CORE, s) for s in ("voicepack.c", "chess.c", "tile_map.c", "tile_map_gen.c")]
        subprocess.run(compiler() + ["-std=gnu11", "-O2", "-I", os.path.join(CORE, "include"), "-o", exe,
                                     os.path.join(HERE, "check_pack.c")] + srcs, check=True)
        args = [exe, a.pack, lines] + ([a.wav] + ([a.say] if a.say else []) if a.wav else [])
        if a.wav:
            os.makedirs(a.wav, exist_ok=True)
        sys.exit(subprocess.run(args).returncode)


if __name__ == "__main__":
    main()
