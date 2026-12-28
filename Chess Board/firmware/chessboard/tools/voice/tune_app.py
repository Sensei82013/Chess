"""Voice tuner: try equaliser settings on the board's own speaker.

    python tools/voice/tune_app.py [--board chessboard.local] [--port 8791] [--no-browser]

Opens a page served by this PC only. Pick a voice and some words, move the sliders,
press Play: the words are processed here, sent to the board as a tiny voice pack and
spoken. Playing therefore replaces the board's voice pack; "Put normal voices back"
sends voice/voice.bin again. Needs the rendered clips in tools/voice/out/ and a built
voice/voice.bin (the board's own code is used to find the clips for your words).
"Save as favourite" writes tools/voice/tuning.json.
"""
import argparse
import json
import os
import random
import re
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(FW, "tests"))
import make_voice_pack as mv          # noqa: E402
import preview_eq as pv               # noqa: E402
import speaker_eq                     # noqa: E402
from run import compiler              # noqa: E402

SRC = 24000                           # the rendered clips' rate
NORMAL_PACK = os.path.join(FW, "voice", "voice.bin")
FAVOURITE = os.path.join(HERE, "tuning.json")
VOICES = [("library", "Library"), ("zen", "Zen Garden"), ("grandma", "Grandma's Porch"), ("pbp", "Play-by-Play"),
          ("hustler", "Park Hustler"), ("bongcloud", "Full Bongcloud"), ("holyhell", "Holy Hell"),
          ("speedrun", "Speedrunner"), ("stable", "Stable Hand"), ("opera", "Opera Box"), ("nightowl", "Night Owl")]
PHRASES = ["Knight takes g4, check", "e pawn takes d8, promotes to queen, checkmate", "Castles kingside",
           "Bishop to c6", "Queen to h4, checkmate. White wins."]
BANDS = [("b500", 500, 1.2), ("b900", 900, 1.4), ("b2000", 2000, 1.2), ("b3900", 3900, 1.1), ("b6200", 6200, 1.5)]
LIMITS = {"hp": (150, 800), "lp": (3000, 12000), "comp": (1.0, 4.0), "volume": (10, 140),
          **{b: (-12, 12) for b, _, _ in BANDS}}
_FLAT = {"hp": 400, "b500": 0, "b900": 0, "b2000": 0, "b3900": 0, "b6200": 0, "lp": 7500, "comp": 1.0, "volume": 100}
PRESETS = [("1  Today's tuning", {**_FLAT, "b900": -2, "b3900": 10, "b6200": 3, "lp": 12000, "comp": 2.5}),
           ("2  Softer treble", {**_FLAT, "b900": -2, "b3900": 4}),
           ("3  No tone tuning", dict(_FLAT)),
           ("4  Quieter", {**_FLAT, "volume": 40})]

# the board's own text-to-clips code, as a small program: prints clip numbers and pauses
ITEMS_C = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "voicepack.h"
int main(int argc, char **argv)
{
    FILE *f = fopen(argv[1], "rb");
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *p = malloc((size_t)n);
    if (fread(p, 1, (size_t)n, f) != (size_t)n) return 2;
    vpack_t v;
    if (!vpack_open(&v, p, vpack_index_size(p, (size_t)n))) return 2;
    FILE *s = fopen(argv[2], "rb");
    char buf[1024];
    while (fgets(buf, sizeof buf, s)) {
        buf[strcspn(buf, "\r\n")] = 0;
        char *tab = strchr(buf, '\t'); *tab = 0;
        int32_t it[VP_MAX_ITEMS];
        int m = vpack_resolve(&v, vpack_voice(&v, buf), tab + 1, it, VP_MAX_ITEMS);
        for (int i = 0; i < m; i++) printf("%d ", (int)it[i]);
        printf("\n");
    }
    return 0;
}
"""


class Tuner:
    def __init__(self):
        rows = [json.loads(l) for l in open(os.path.join(HERE, "out", "manifest.jsonl"), encoding="utf-8")]
        self.clips, self.lines = {}, {}
        for r in rows:
            k = (r["voice"], r["kind"], mv.norm(r["key"]))
            if k not in self.clips and r["kind"] == "line":
                self.lines.setdefault(r["voice"], []).append(r["key"])
            self.clips.setdefault(k, {})[r["part"]] = r
        self.tmp = tempfile.mkdtemp(prefix="voicetune")
        self.items = os.path.join(self.tmp, "items.exe" if os.name == "nt" else "items")
        src = os.path.join(self.tmp, "items.c")
        with open(src, "w", encoding="utf-8") as f:
            f.write(ITEMS_C)
        core = os.path.join(FW, "components", "core")
        subprocess.run(compiler() + ["-std=gnu11", "-O2", "-I", os.path.join(core, "include"), "-o", self.items, src]
                       + [os.path.join(core, c) for c in ("voicepack.c", "chess.c", "tile_map.c", "tile_map_gen.c")],
                       check=True)
        self.encoders, self.targets, self.gains = {}, {}, {}

    # ---- which clips say these words ----
    def resolve(self, voice, text):
        with open(NORMAL_PACK, "rb") as f:
            pack = f.read()
        head = struct.unpack_from("<4sHHHHIIIII", pack)
        nv, strings = head[3], head[6]
        say = os.path.join(self.tmp, "say.txt")
        with open(say, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"{voice}\t{' '.join(text.split())}\n")
        out = subprocess.run([self.items, NORMAL_PACK, say], capture_output=True, text=True, check=True).stdout
        found = []
        for i in (int(x) for x in out.split()):
            if i < 0:
                continue                                  # a pause: the board makes it itself
            key_off, _, _, _, kind = struct.unpack_from("<IIIIB", pack, 32 + nv * 24 + i * 20)
            key = pack[strings + key_off:pack.index(b"\0", strings + key_off)].decode()
            clip = (voice, "word" if kind == 0 else "line", key)
            if clip not in found:
                found.append(clip)
        return found

    # ---- the processing ----
    def chain(self, s):
        sos = [butter(4, s["hp"], "highpass", fs=SRC, output="sos")]
        sos += [speaker_eq._peaking(f, s[b], q, SRC) for b, f, q in BANDS if s[b]]
        if s["lp"] < 11900:
            sos.append(butter(4, s["lp"], "lowpass", fs=SRC, output="sos"))
        return np.vstack(sos)

    def render(self, clip, s, rate):
        """One clip processed as make_voice_pack.py does it, with these settings."""
        word = clip[1] == "word"
        sos, parts, segs = self.chain(s), self.clips[clip], []
        for i in sorted(parts):
            if parts[i]["text"] == "[bleep]":
                segs += [mv.bleep(rate), np.zeros(int(rate * 0.04))]
                continue
            x = np.fromfile(os.path.join(HERE, "out", parts[i]["file"]), dtype="<f4").astype(float)
            if not len(x):
                continue
            x = mv.trim(sosfilt(sos, x), SRC, 0.012 if word else 0.03, 0.03 if word else 0.08)
            if len(x):
                segs += [resample_poly(x, rate, SRC), np.zeros(int(rate * 0.04))]
        y = np.concatenate(segs[:-1]) if segs else np.zeros(1)
        if s["comp"] > 1.01:
            speaker_eq.COMP_RATIO = s["comp"]
            y = speaker_eq.finish(y, rate)
        return y

    @staticmethod
    def heard(y, rate):
        """Power as heard: through the speaker's curve, weighted as the ear does."""
        return float(np.mean(fftconvolve(fftconvolve(y, pv.speaker_filter(rate)), pv.a_weight_filter(rate)) ** 2))

    def sample(self, voice, s, rate):
        words = sorted(k for k in self.clips if k[0] == voice and k[1] == "word")[::6]
        return np.concatenate([self.render(k, s, rate) for k in words])

    def gain(self, voice, s, rate):
        """Brings every setting to the same loudness (that of versions 1-3 of the
        four-way test), so the sliders change the tone and Volume the loudness."""
        if rate not in self.targets:
            ref = [self.sample("hustler", p, rate) for _, p in PRESETS[:3]]
            h0 = self.heard(ref[0], rate)
            self.targets[rate] = min([h0] + [
                self.heard(speaker_eq.limit(y * np.sqrt(h0 / self.heard(y, rate)), rate), rate) for y in ref[1:]])
        key = (voice, rate) + tuple(s[k] for k in sorted(s) if k != "volume")
        if key not in self.gains:
            self.gains[key] = np.sqrt(self.targets[rate] / self.heard(self.sample(voice, s, rate), rate))
        return self.gains[key]

    def pack(self, voice, clips, s, rate):
        """A voice pack holding just these clips. Returns it and the share of
        samples whose peaks had to be held back."""
        if rate not in self.encoders:
            self.encoders[rate] = mv.shaped_encoder(rate, speaker_eq.noise_weight(rate))
        gain = self.gain(voice, s, rate) * s["volume"] / 100
        strings, records, data, held, total = bytearray(b"\0"), bytearray(), bytearray(), 0, 0
        for clip in clips:
            y = self.render(clip, s, rate) * gain
            held, total = held + int(np.sum(np.abs(y) > speaker_eq.CEILING)), total + len(y)
            pcm = np.clip(np.round(speaker_eq.limit(y, rate) * 32767), -32768, 32767).astype(np.int16)
            records += struct.pack("<IIIIB3x", len(strings), 0xFFFFFFFF, len(data), len(pcm), clip[1] != "word")
            strings += clip[2].encode() + b"\0"
            data += struct.pack("<hBx", 0, 0) + self.encoders[rate](pcm)
        tables = 32 + 24 + len(records)
        data_off = tables + len(strings) + (-(tables + len(strings))) % 4
        blob = struct.pack("<4sHHHHIIIII", b"CBV1", 1, rate, 1, 0, len(clips), tables, len(strings), data_off, len(data))
        blob += struct.pack("<16sII", voice.encode(), 0, len(clips)) + records + strings
        blob += b"\0" * (data_off - len(blob)) + data
        return bytes(blob), 100 * held / max(1, total)


class Board:
    def __init__(self, host):
        self.host, self.ip = host, None

    def post(self, path, body, timeout=20):
        if not self.ip:
            self.ip = socket.getaddrinfo(self.host, 80, socket.AF_INET)[0][4][0]
        req = urllib.request.Request(f"http://{self.ip}{path}", data=body, method="POST",
                                     headers={"Content-Type": "application/octet-stream"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode(errors="replace")
        except OSError:
            self.ip = None                                # it may have a new address next time
            raise


def clean(settings):
    return {k: type(_FLAT[k])(min(hi, max(lo, float(settings.get(k, _FLAT[k]))))) for k, (lo, hi) in LIMITS.items()}


def make_handler(tuner, board, port):
    busy = threading.Lock()
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    def play(a):
        voice, text, rate = a["voice"], a["text"].strip(), 16000 if a.get("rate") == 16000 else 48000
        if voice not in dict(VOICES):
            return {"ok": False, "message": "no such voice"}
        t0, s = time.time(), clean(a["settings"])
        clips = tuner.resolve(voice, text)
        if not clips:
            return {"ok": False, "message": "This voice has no clips for those words. Try a phrase from the list."}
        blob, held = tuner.pack(voice, clips, s, rate)
        board.post("/api/voice", blob, timeout=120)
        said = json.loads(board.post("/api/say", f"{voice}\n{text}".encode()))["said"]
        note = f", {held:.1f} % of samples held back at the peaks" if held >= 0.05 else ""
        return {"ok": said, "message": (f"Played ({time.time() - t0:.1f} s to send{note})" if said
                                        else "The board could not say it.")}

    def answer(path, a):
        if path == "/api/play":
            return play(a)
        if path == "/api/line":
            return {"ok": True, "text": random.choice(tuner.lines.get(a["voice"], PHRASES))}
        if path == "/api/save":
            fav = {"voice": a["voice"], "rate": a.get("rate"), "settings": clean(a["settings"])}
            with open(FAVOURITE, "w", encoding="utf-8") as f:
                json.dump(fav, f, indent=1)
            return {"ok": True, "message": "Saved as your favourite (tools/voice/tuning.json)."}
        if path == "/api/restore":
            with open(NORMAL_PACK, "rb") as f:
                board.post("/api/voice", f.read(), timeout=600)
            return {"ok": True, "message": "All the normal voices are back on the board."}
        if path == "/api/board":
            status = board.post("/api/cmd", b"status")
            vol = re.search(r"volume (\d+)", status)
            voice = board.post("/api/cmd", b"voice").strip().split(";")
            return {"ok": True, "message": f"Board connected, its volume {vol.group(1) if vol else '?'}; "
                                           f"{voice[0]}; {voice[1].strip() if len(voice) > 1 else ''}"}
        return None

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, kind, body):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.headers.get("Host") not in hosts:
                return self.send(403, "text/plain", b"this page is for this computer only")
            if self.path != "/":
                return self.send(404, "text/plain", b"not found")
            fav = None
            if os.path.exists(FAVOURITE):
                with open(FAVOURITE, encoding="utf-8") as f:
                    fav = json.load(f)
            start = {"voices": VOICES, "phrases": PHRASES, "presets": PRESETS, "favourite": fav}
            self.send(200, "text/html; charset=utf-8", PAGE.replace("__START__", json.dumps(start)).encode())

        def do_POST(self):
            # only this page may drive the board: same host, and a JSON body (no cross-site form can send one)
            if self.headers.get("Host") not in hosts or self.headers.get("Content-Type") != "application/json":
                return self.send(403, "text/plain", b"refused")
            try:
                a = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                with busy:
                    out = answer(self.path, a)
                if out is None:
                    return self.send(404, "text/plain", b"not found")
            except OSError as e:
                out = {"ok": False, "message": f"Can't reach the board at {board.host}: {e}"}
            except Exception as e:                        # shown on the page rather than lost
                out = {"ok": False, "message": f"{type(e).__name__}: {e}"}
            self.send(200, "application/json", json.dumps(out).encode())

    return Handler


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Voice tuner</title>
<style>
:root { color-scheme: dark; }
body { margin: 0; background: #0c0c0c; color: #f2f2f2; font: 14px "Roboto Mono", Consolas, monospace; }
main { max-width: 640px; margin: 0 auto; padding: 20px 16px 40px; }
h1 { font-size: 18px; letter-spacing: .18em; margin: 0 0 4px; }
h2 { font-size: 11px; letter-spacing: .18em; color: #9a9a9a; margin: 22px 0 8px; border-bottom: 1px solid #333; padding-bottom: 4px; }
#board { color: #9a9a9a; font-size: 12px; min-height: 1.4em; }
select, input[type=text], button { font: inherit; color: inherit; background: #161616; border: 1px solid #555; padding: 8px 10px; }
button { cursor: pointer; } button:hover { border-color: #fff; } button:disabled { opacity: .45; cursor: wait; }
button.on { background: #f2f2f2; color: #000; }
.row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin: 6px 0; }
.row > input[type=text] { flex: 1; min-width: 220px; }
#eq { display: flex; justify-content: space-between; gap: 4px; }
.band { display: flex; flex-direction: column; align-items: center; gap: 6px; flex: 1; font-size: 11px; }
.band input { writing-mode: vertical-lr; direction: rtl; height: 170px; accent-color: #fff; }
.band output { color: #fff; min-height: 1.3em; } .band span { color: #9a9a9a; text-align: center; }
.wide { display: grid; grid-template-columns: 110px 1fr 70px; gap: 8px; align-items: center; margin: 8px 0; }
.wide input { accent-color: #fff; width: 100%; }
#play { width: 100%; padding: 16px; font-size: 16px; letter-spacing: .14em; background: #f2f2f2; color: #000; margin-top: 16px; }
#msg { min-height: 2.6em; margin: 8px 0; }
.note { color: #9a9a9a; font-size: 12px; }
</style></head>
<body><main>
<h1>VOICE TUNER</h1>
<div id="board">looking for the board...</div>

<h2>VOICE AND WORDS</h2>
<div class="row"><select id="voice" aria-label="Voice"></select><select id="phrase" aria-label="Test phrase"></select><button id="line">Random line</button></div>
<div class="row"><input type="text" id="text" aria-label="Words to say"></div>

<h2>START FROM</h2>
<div class="row" id="presets"></div>

<h2>EQUALIZER</h2>
<div id="eq"></div>
<div class="wide"><label for="comp">Compression</label><input type="range" id="comp" min="1" max="4" step="0.25"><output id="comp-out"></output></div>
<div class="wide"><label for="volume">Volume</label><input type="range" id="volume" min="10" max="140" step="5"><output id="volume-out"></output></div>
<div class="note">Volume 100 is as loud as versions 1-3 of the four-way test, 40 is version 4. Tone changes keep the loudness the same.</div>
<div class="row"><label><input type="radio" name="rate" value="48000" checked> Best sound (48 kHz)</label>
<label><input type="radio" name="rate" value="16000"> As all 11 voices fit today (16 kHz)</label></div>

<button id="play">PLAY ON BOARD</button>
<div id="msg" role="status"></div>
<div class="row"><button id="back">Switch to the one before and play</button><label><input type="checkbox" id="auto"> Play when I let go of a slider</label></div>
<div class="row"><button id="save">Save as favourite</button><button id="restore">Put normal voices back</button></div>
<p class="note">Playing swaps the board's voices for just the words you play. Press "Put normal voices back" when you are done (about a minute).</p>
</main>
<script>
const START = __START__;
const $ = id => document.getElementById(id);
const SLIDERS = [["hp", "Bass cut", 150, 800, 10], ["b500", "500", -12, 12, 1], ["b900", "900", -12, 12, 1],
  ["b2000", "2k", -12, 12, 1], ["b3900", "3.9k", -12, 12, 1], ["b6200", "6.2k", -12, 12, 1], ["lp", "Treble cut", 3000, 12000, 250]];
let played = [];                        // the last two settings played, newest last

for (const [id, name, lo, hi, step] of SLIDERS) {
  const d = document.createElement("div");
  d.className = "band";
  d.innerHTML = `<output id="${id}-out"></output><input type="range" id="${id}" min="${lo}" max="${hi}" step="${step}" aria-label="${name}"><span>${name}</span>`;
  $("eq").append(d);
}
for (const [id, name] of START.voices) $("voice").add(new Option(name, id));
for (const p of START.phrases) $("phrase").add(new Option(p, p));
const show = {
  hp: v => v + " Hz", lp: v => +v >= 11900 ? "off" : (v / 1000) + " kHz", comp: v => +v <= 1 ? "off" : v + " : 1", volume: v => v,
};
const fmt = (k, v) => (show[k] || (x => (+x > 0 ? "+" : "") + x + " dB"))(v);
const KEYS = SLIDERS.map(s => s[0]).concat("comp", "volume");
const settings = () => Object.fromEntries(KEYS.map(k => [k, +$(k).value]));
const same = (a, b) => KEYS.every(k => +a[k] === +b[k]);

function refresh() {
  for (const k of KEYS) $(k + "-out").textContent = fmt(k, $(k).value);
  [...$("presets").children].forEach((b, i) => b.classList.toggle("on", same(settings(), START.presets[i][1])));
}
function apply(s) { for (const k of KEYS) $(k).value = s[k]; refresh(); }

async function call(path, body) {
  const r = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body || {})});
  return r.json();
}
let working = false;
async function run(label, job) {
  if (working) return;
  working = true;
  for (const id of ["play", "back", "restore", "save"]) $(id).disabled = true;
  $("msg").textContent = label;
  try { const r = await job(); if (r.message) $("msg").textContent = r.message; return r; }
  catch (e) { $("msg").textContent = "The tuner is not answering: " + e.message; }
  finally { working = false; for (const id of ["play", "back", "restore", "save"]) $(id).disabled = false; }
}
const body = () => ({voice: $("voice").value, text: $("text").value, settings: settings(), rate: +document.querySelector("[name=rate]:checked").value});
async function play() {
  const sent = body();
  const r = await run("sending to the board...", () => call("/api/play", sent));
  if (r && r.ok && !(played.length && same(played[played.length - 1], sent.settings))) played = [...played, sent.settings].slice(-2);
}

START.presets.forEach(([name, s]) => {
  const b = document.createElement("button");
  b.textContent = name;
  b.onclick = () => { apply(s); if ($("auto").checked) play(); };
  $("presets").append(b);
});
for (const k of KEYS) {
  $(k).oninput = refresh;
  $(k).onchange = () => { if ($("auto").checked) play(); };
}
$("phrase").onchange = () => $("text").value = $("phrase").value;
$("line").onclick = async () => { const r = await call("/api/line", {voice: $("voice").value}); if (r.text) $("text").value = r.text; };
$("play").onclick = play;
$("text").onkeydown = e => { if (e.key === "Enter") play(); };
$("back").onclick = () => {
  if (played.length < 2) { $("msg").textContent = "Play two different settings first."; return; }
  played.reverse();
  apply(played[1]);
  run("sending to the board...", () => call("/api/play", body()));
};
$("save").onclick = () => run("saving...", () => call("/api/save", body()));
$("restore").onclick = () => run("sending all the voices back, about a minute...", () => call("/api/restore"));

const fav = START.favourite;
$("voice").value = fav ? fav.voice : "hustler";
$("text").value = START.phrases[0];
apply(fav ? fav.settings : START.presets[1][1]);
call("/api/board").then(r => $("board").textContent = r.message);
</script>
</body></html>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--board", default="chessboard.local", help="the board's address")
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(NORMAL_PACK):
        sys.exit("no voice/voice.bin: run tools/voice/make_voice_pack.py first")
    tuner = Tuner()
    server = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(tuner, Board(a.board), a.port))
    url = f"http://localhost:{a.port}/"
    print(f"voice tuner on {url} (board {a.board}); Ctrl+C to stop", flush=True)
    if not a.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
