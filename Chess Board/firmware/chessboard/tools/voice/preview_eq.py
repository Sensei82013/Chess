"""Before/after listening page for a voice pack change.

    python tools/voice/preview_eq.py before.bin [after.bin] [--out voice/samples/eq]

Renders the same sentences from both packs with the board's own stitching code
(check_pack.py), writes them as sent to the amp and as the speaker would play them
(the datasheet curve in speaker_eq.py: a guess at the real thing, which the
board's mounting will change), plots the response and builds index.html to
compare them. Needs matplotlib.
"""
import argparse
import base64
import json
import os
import random
import subprocess
import sys
import tempfile
import wave

import numpy as np
from scipy.signal import firwin2, fftconvolve, resample_poly, sosfreqz, welch

import speaker_eq

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.abspath(os.path.join(HERE, "..", ".."))
SAY = [("pbp", "Knight takes g4, check"),
       ("pbp", "e pawn takes d8, promotes to queen, checkmate"),
       ("zen", "Castles kingside"),
       ("grandma", "I'm putting that move on the fridge!"),
       ("hustler", "Five bucks a game. Let's go."),
       ("bongcloud", "Queen to h4, checkmate. White wins.")]
BLUE, ORANGE, GREY, INK, MUTED = "#257de0", "#f47230", "#9a9a9a", "#191919", "#666666"


def read_wav(path):
    with wave.open(path, "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(float) / 32768, w.getframerate()


def write_wav(path, x, rate):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.clip(np.round(x * 32767), -32768, 32767).astype("<i2").tobytes())


def render(pack, tmp):
    say = os.path.join(tmp, "say.txt")
    with open(say, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(f"{v}\t{t}\n" for v, t in SAY)
    subprocess.run([sys.executable, os.path.join(HERE, "check_pack.py"), pack, "--wav", tmp, "--say", say],
                   check=True)
    return [read_wav(os.path.join(tmp, f"say{i}-{v}.wav")) for i, (v, _) in enumerate(SAY)]


def speaker_filter(rate):
    f = np.linspace(0, rate / 2, 512)
    return firwin2(1023, f, 10 ** (np.clip(speaker_eq.speaker_db(f), -60, 20) / 20), fs=rate)


def a_weight_filter(rate):
    f = np.linspace(0, rate / 2, 512)
    ra = 12194 ** 2 * f ** 4 / ((f ** 2 + 20.6 ** 2) * np.sqrt((f ** 2 + 107.7 ** 2) * (f ** 2 + 737.9 ** 2))
                                * (f ** 2 + 12194 ** 2))
    return firwin2(1023, f, ra * 10 ** (2.0 / 20), fs=rate)


def bands(x, rate, centres):
    """Third-octave band levels in dB."""
    f, p = welch(x, rate, nperseg=2048)
    return np.array([10 * np.log10(p[(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))].sum() + 1e-20)
                     for c in centres])


def recorded(rate):
    """A sample of the voices as Kokoro rendered them, for the shape of natural speech."""
    path = os.path.join(HERE, "out", "manifest.jsonl")
    if not os.path.exists(path):
        return None
    rows = [json.loads(l) for l in open(path, encoding="utf-8")]
    rows = [r for r in rows if r["kind"] == "line" and r["text"] != "[bleep]"]
    random.seed(1)
    out = [np.fromfile(os.path.join(HERE, "out", r["file"]), dtype="<f4").astype(float)
           for r in random.sample(rows, min(150, len(rows)))]
    return resample_poly(np.concatenate(out), rate, 24000)


def plot(path, before, after, rate):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

    plt.rcParams.update({"font.size": 11, "axes.edgecolor": "#cccccc", "axes.labelcolor": MUTED,
                         "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK})
    fig, (a, b) = plt.subplots(2, 1, figsize=(10, 8.6), sharex=True, constrained_layout=True)
    f = np.geomspace(200, 7900, 600)
    _, h = sosfreqz(speaker_eq.eq_sos(24000), worN=f, fs=24000)
    eq_db = 20 * np.log10(np.abs(h) + 1e-12)
    spk = speaker_eq.speaker_db(f)
    for ax in (a, b):
        ax.axvspan(2000, 5500, color="#f1f1f1", zorder=0, lw=0)
        ax.set_xscale("log")
        ax.grid(axis="y", color="#e6e6e6", lw=0.8)
        ax.spines[["top", "right"]].set_visible(False)
    a.plot(f, eq_db, color=GREY, lw=1.5, ls=(0, (4, 3)), label="the EQ itself")
    a.plot(f, spk, color=BLUE, lw=2, label="speaker alone (old voice)")
    a.plot(f, spk + eq_db, color=ORANGE, lw=2, label="speaker + EQ (new voice)")
    a.axhline(0, color="#999999", lw=0.8)
    a.set_ylim(-32, 14)
    a.set_ylabel("dB against 1-2 kHz")
    a.set_title("How evenly each pitch comes out (flat is best)", loc="left", fontsize=12)
    a.text(3300, 12, "consonants", ha="center", va="top", color=MUTED, fontsize=10)
    a.annotate("old: -13 dB hole", (3500, -14.2), (1500, -20), color=INK, fontsize=10,
               arrowprops={"arrowstyle": "-", "color": GREY})
    a.legend(loc="lower right", frameon=False, fontsize=10)

    centres = [250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300]
    lb, la = bands(before, rate, centres), bands(after, rate, centres)
    ref = max(la)
    lb, la = lb - ref, la - ref
    rec = recorded(rate)
    if rec is not None:
        lr = bands(rec, rate, centres)
        mid = [i for i, c in enumerate(centres) if 800 <= c <= 2000]
        lr += np.mean(la[mid]) - np.mean(lr[mid])
        b.plot(centres, lr, color=GREY, lw=1.5, ls=(0, (4, 3)), label="shape of the voice as recorded")
    b.plot(centres, lb, color=BLUE, lw=2, marker="o", ms=5, mec="white", label="old voice")
    b.plot(centres, la, color=ORANGE, lw=2, marker="o", ms=5, mec="white", label="new voice")
    b.set_ylim(-42, 6)
    b.set_ylabel("dB (third-octave bands)")
    b.set_title("What comes out of the speaker, over the six test sentences", loc="left", fontsize=12)
    b.legend(loc="lower center", frameon=False, fontsize=10)
    b.xaxis.set_major_locator(FixedLocator([200, 300, 500, 1000, 2000, 3000, 4000, 6000, 8000]))
    b.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1000:g}k" if v >= 1000 else f"{v:g}"))
    b.xaxis.set_minor_locator(NullLocator())
    b.set_xlim(200, 8000)
    b.set_xlabel("Hz")
    fig.savefig(path, dpi=130)
    plt.close(fig)


def uri(path, mime):
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


PAGE = """<!doctype html><meta charset="utf-8"><title>Voice tuning: before and after</title>
<style>
body{font:16px/1.45 "Roboto Mono",ui-monospace,Consolas,monospace;margin:24px auto;max-width:820px;padding:0 16px;
color:#191919;background:#fff}
h1{font-size:20px;margin:0 0 6px}p{margin:6px 0 14px;color:#555}
.row{display:flex;gap:12px;align-items:center;border-top:1px solid #ddd;padding:10px 0;flex-wrap:wrap}
.txt{flex:1;min-width:240px}.who{color:#777;font-size:13px}
button{font:inherit;padding:6px 14px;border:1px solid #191919;background:#fff;color:#191919;cursor:pointer}
button.on{background:#191919;color:#fff}
.mode{display:flex;gap:8px;margin:14px 0}img{width:100%;margin-top:18px}
table{border-collapse:collapse;margin:8px 0}td,th{padding:3px 14px 3px 0;text-align:left;font-weight:normal}
th{color:#777}
</style>
<h1>Voice tuning: before and after</h1>
<p>Press Before or After on a line. Pressing the other one while it plays switches at the same spot.
Headphones or laptop speakers, moderate volume. "Through the speaker" is a simulation from the speaker's
datasheet curve; the board will sound somewhat different.</p>
<div class="mode"><button id="m-spk" class="on">Through the speaker</button><button id="m-raw">File sent to the amp</button></div>
<div id="rows"></div>
__STATS__
<img alt="Response of the speaker before and after the EQ, and the sound that comes out" src="__PLOT__">
<script>
const DATA = __DATA__;
let mode = "spk", cur = null;
const player = new Audio();
const rows = document.getElementById("rows");
function show() {
  document.querySelectorAll(".row button").forEach(b =>
    b.classList.toggle("on", cur !== null && !player.paused && b.dataset.i == cur.i && b.dataset.w == cur.w));
}
function play(i, w) {
  const same = cur && cur.i === i;
  if (same && cur.w === w && !player.paused) { player.pause(); return; }
  const t = same && !player.ended && !player.paused ? player.currentTime : 0;
  cur = {i, w};
  player.src = DATA[i][w + "_" + mode];
  player.onloadedmetadata = () => { player.currentTime = Math.min(t, player.duration || t); };
  player.play();
}
DATA.forEach((d, i) => {
  const row = document.createElement("div"); row.className = "row";
  row.innerHTML = `<div class="txt">${d.text}<div class="who">${d.voice}</div></div>`;
  for (const [w, label] of [["before", "Before"], ["after", "After"]]) {
    const b = document.createElement("button"); b.textContent = label; b.dataset.i = i; b.dataset.w = w;
    b.onclick = () => play(i, w); row.appendChild(b);
  }
  rows.appendChild(row);
});
["play", "pause", "ended"].forEach(e => player.addEventListener(e, show));
for (const m of ["spk", "raw"]) document.getElementById("m-" + m).onclick = () => {
  mode = m;
  document.getElementById("m-spk").classList.toggle("on", m === "spk");
  document.getElementById("m-raw").classList.toggle("on", m === "raw");
  if (cur) { const c = cur; player.pause(); cur = null; play(c.i, c.w); }
};
</script>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("before")
    ap.add_argument("after", nargs="?", default=os.path.join(FW, "voice", "voice.bin"))
    ap.add_argument("--out", default=os.path.join(FW, "voice", "samples", "eq"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    packs = {}
    for name, pack in (("before", a.before), ("after", a.after)):
        with tempfile.TemporaryDirectory() as tmp:
            packs[name] = render(pack, tmp)
    rate = packs["after"][0][1]
    spk, weigh = speaker_filter(rate), a_weight_filter(rate)
    heard = {n: [fftconvolve(x, spk) for x, _ in clips] for n, clips in packs.items()}
    scale = 0.95 / max(np.max(np.abs(x)) for clips in heard.values() for x in clips)   # one gain for both

    data = [{"voice": v, "text": t} for v, t in SAY]
    for name in packs:
        for i, (x, _) in enumerate(packs[name]):
            for kind, y in (("raw", x), ("spk", heard[name][i] * scale)):
                path = os.path.join(a.out, f"{i + 1}-{SAY[i][0]}-{name}{'-speaker' if kind == 'spk' else ''}.wav")
                write_wav(path, y, rate)
                data[i][f"{name}_{kind}"] = uri(path, "audio/wav")

    db = lambda p: 10 * np.log10(p)
    stats = {}
    for name, clips in packs.items():
        x = np.concatenate([c for c, _ in clips])
        out = np.concatenate(heard[name])
        speech = x[np.abs(x) > 1e-3]
        f, p = welch(out, rate, nperseg=2048)
        stats[name] = {"loud": db(np.mean(fftconvolve(out, weigh) ** 2)),
                       "cons": db(p[(f >= 2000) & (f < 5500)].sum()),
                       "watt": float(np.mean(speech ** 2)) * (0.9 / 0.97 * 5.1) ** 2 / 8}
    before, after = stats["before"], stats["after"]
    table = ("<table><tr><th></th><th>Old</th><th>New</th></tr>"
             f"<tr><td>Consonant range (2-5.5 kHz), from the speaker</td><td>0 dB</td>"
             f"<td>{after['cons'] - before['cons']:+.1f} dB</td></tr>"
             f"<tr><td>Overall loudness as heard</td><td>0 dB</td><td>{after['loud'] - before['loud']:+.1f} dB</td></tr>"
             f"<tr><td>Average power into the speaker at volume 100 (rated 0.7 W)</td>"
             f"<td>{before['watt']:.2f} W</td><td>{after['watt']:.2f} W</td></tr></table>")
    print(json.dumps(stats, indent=1))

    png = os.path.join(a.out, "response.png")
    plot(png, np.concatenate(heard["before"]), np.concatenate(heard["after"]), rate)
    with open(os.path.join(a.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__STATS__", table).replace("__PLOT__", uri(png, "image/png"))
                .replace("__DATA__", json.dumps(data)))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
