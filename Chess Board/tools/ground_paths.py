"""ground_paths.py board.kicad_pcb [--limit 60] [--all] -- how far each capacitor's ground end is from its chip's ground.

DRC only checks that the ground is connected, not how. A trace that cuts the pour under a chip
leaves a capacitor connected the long way round, which makes it useless at 13.56 MHz (found on
Tile 1, 2026-12-25: a3, b1, d1 and d2). This measures the shortest way through ground copper, in
mm: the pours as filled, traces, pads and vias, on both layers.

Run with normal Python (numpy, scipy, Pillow); it calls KiCad's Python to read the board. The
board is only read, but the zones must be filled in the saved file.

  readers          every ST25R100, its capacitors grouped by what they do
  --all            also every other IC (U*) and LED (SK6812*) with the capacitors on its own supply
                   pins within 6 mm; LEDs are printed only when over the limit
  --limit MM       mark anything longer (default 60; exit code 1 if a reader is over it)

A long path is not proof of a fault, and a repair must not cross a pour slot line (it could close
a ring round a coil: AGENTS.md, "Power across the pour slots").
"""
import argparse, json, math, os, subprocess, sys, tempfile

KIPY = r"C:\Program Files\KiCad\9.0\bin\python.exe"
H = 0.15                                                # grid, mm


def export(board, out):                                 # KiCad's Python
    import pcbnew
    b, mm = pcbnew.LoadBoard(board), 1e6
    o = dict(poly={"F": [], "B": []}, tracks=[], vias=[], pads=[])
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetname() != "GND":
            continue
        for lay, n in ((pcbnew.F_Cu, "F"), (pcbnew.B_Cu, "B")):
            if z.IsOnLayer(lay):
                s = z.GetFilledPolysList(lay)
                for i in range(s.OutlineCount()):
                    rings = [s.Outline(i)] + [s.Hole(i, h) for h in range(s.HoleCount(i))]
                    o["poly"][n].append([[(p.x / mm, p.y / mm) for p in r.CPoints()] for r in rings])
    for t in b.GetTracks():
        if t.GetNetname() != "GND":
            continue
        a, c = t.GetStart(), t.GetEnd()
        if t.GetClass() == "PCB_VIA":
            o["vias"].append((a.x / mm, a.y / mm))
        else:
            o["tracks"].append(("F" if t.GetLayer() == pcbnew.F_Cu else "B", a.x / mm, a.y / mm, c.x / mm, c.y / mm, t.GetWidth() / mm))
    for f in b.GetFootprints():
        for p in f.Pads():
            q, bb = p.GetPosition(), p.GetBoundingBox()
            o["pads"].append((f.GetReference(), f.GetValue(), p.GetNumber(), p.GetNetname(), q.x / mm, q.y / mm,
                              bb.GetWidth() / mm, bb.GetHeight() / mm, p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu),
                              p.HasHole() and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH))
    json.dump(o, open(out, "w"))


class Ground:
    def __init__(self, g):
        import numpy as np, scipy.sparse as sp
        from PIL import Image, ImageDraw
        self.np = np
        gp = [p for p in g["pads"] if p[3] == "GND"]
        xs = [p[4] for p in gp] + [v[0] for v in g["vias"]]
        ys = [p[5] for p in gp] + [v[1] for v in g["vias"]]
        self.x0, self.y0 = min(xs) - 15, min(ys) - 15
        w, h = int((max(xs) + 15 - self.x0) / H), int((max(ys) + 15 - self.y0) / H)
        T, n, self.idx, I, J, V = self.cell, 0, {}, [], [], []

        def link(a, b, c):
            a, b = a.ravel(), b.ravel()
            ok = (a >= 0) & (b >= 0)
            I.append(a[ok]); J.append(b[ok]); V.append(np.full(int(ok.sum()), c))
        for lay in "FB":
            im = Image.new("1", (w, h)); d = ImageDraw.Draw(im)
            for rings in g["poly"][lay]:                # each piece in its own small mask, so holes stay holes
                px = [T(*p) for p in rings[0]]
                ox, oy = int(min(p[0] for p in px)) - 1, int(min(p[1] for p in px)) - 1
                t = Image.new("1", (int(max(p[0] for p in px)) - ox + 3, int(max(p[1] for p in px)) - oy + 3))
                q = ImageDraw.Draw(t)
                for k, r in enumerate(rings):
                    q.polygon([(a - ox, b - oy) for a, b in (T(*p) for p in r)], fill=0 if k else 1)
                im.paste(1, (ox, oy), t)
            for l, a, b, c, e, tw in g["tracks"]:
                if l == lay:
                    d.line([T(a, b), T(c, e)], fill=1, width=max(2, round(tw / H)))
            for p in gp:
                if p[8 if lay == "F" else 9]:
                    d.rectangle([T(p[4] - p[6] / 2, p[5] - p[7] / 2), T(p[4] + p[6] / 2, p[5] + p[7] / 2)], fill=1)
            m = np.array(im); i = -np.ones(m.shape, np.int32); k = int(m.sum())
            i[m] = np.arange(n, n + k); n += k; self.idx[lay] = i
            link(i[:, :-1], i[:, 1:], H); link(i[:-1], i[1:], H)
            link(i[:-1, :-1], i[1:, 1:], H * 1.414); link(i[:-1, 1:], i[1:, :-1], H * 1.414)
        for x, y in g["vias"] + [(p[4], p[5]) for p in gp if p[10]]:
            a, b = (int(v) for v in T(x, y)); s = (slice(b - 1, b + 2), slice(a - 1, a + 2))
            link(self.idx["F"][s], self.idx["B"][s], 1.6)
        self.A = sp.csr_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), shape=(n, n))

    def cell(self, x, y):
        return (x - self.x0) / H, (y - self.y0) / H

    def at(self, p):
        a, b = (int(v) for v in self.cell(p[4], p[5]))
        return int(self.idx["B" if p[9] else "F"][b, a])

    def far(self, pads, limit=math.inf):
        from scipy.sparse.csgraph import dijkstra
        return dijkstra(self.A, directed=False, indices=[self.at(p) for p in pads], min_only=True, limit=limit)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board"); ap.add_argument("--limit", type=float, default=60); ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as td:
        j = os.path.join(td, "g.json")
        subprocess.run([KIPY, os.path.abspath(__file__), "--export", os.path.abspath(a.board), j], check=True, capture_output=True)
        g = json.load(open(j))
    gr, by = Ground(g), {}
    for p in g["pads"]:
        by.setdefault(p[0], []).append(p)
    caps = [(r, next(p for p in ps if p[3] == "GND"), next(p[3] for p in ps if p[3] != "GND")) for r, ps in by.items()
            if r[0] == "C" and r[1:].isdigit() and len(ps) == 2 and sorted(p[3] == "GND" for p in ps) == [False, True]]
    kinds = (("antenna", ("EMC1", "EMC2", "MAT1", "MAT2", "RFI1", "RFI2")), ("VDD_DR", ("VDD_DR",)), ("VDD_A/AGD", ("VDD_A", "AGD")),
             ("3V3/VDD_D/VDD_AM", ("+3V3", "VDD_D", "VDD_AM")))
    bad, leds, rows, others = 0, 0, [], []
    for r, ps in by.items():
        gnd = [p for p in ps if p[3] == "GND"]
        led = "SK6812" in ps[0][1]
        if not (r[0] == "U" or led) or not gnd:
            continue
        reader = "ST25R100" in ps[0][1]
        if not reader and not a.all:
            continue
        ep = [max(gnd, key=lambda p: p[6] * p[7])] if reader else gnd
        cx, cy = sum(p[4] for p in ps) / len(ps), sum(p[5] for p in ps) / len(ps)
        if not reader:
            mine = {p[3] for p in ps}
            near = [c for c in caps if c[2] in mine and any(math.hypot(c[1][4] - p[4], c[1][5] - p[5]) < 6 for p in ps)]
            if not near:
                continue
            leds += led
        D = gr.far(ep, math.inf if reader or not led else 150)
        dist = lambda c: D[gr.at(c[1])]
        if reader:
            local = next(p[3] for p in ps if p[3].count("/") > 1).rsplit("/", 1)[0] + "/"
            sq = local.strip("/").split("/")[-1]
            near = [c for c in caps if math.hypot(c[1][4] - cx, c[1][5] - cy) < 12 and (c[2].startswith(local) or c[2].startswith("+3V3"))]
            v = {k: [c for c in near if c[2].split("/")[-1].split("_t")[0] in s or (k[0] == "3" and c[2].startswith("+3V3"))] for k, s in kinds}
            m = [max((dist(c) for c in v[k]), default=float("nan")) for k, _ in kinds]
            rows.append((sq, r, m))
        else:
            near = [(c[0], c[2], dist(c)) for c in near]
            if led and min(t[2] for t in near) <= a.limit:
                continue
            if near:
                others.append((r, ps[0][1], sorted(near, key=lambda t: -t[2])))
    print(os.path.basename(a.board), "- longest ground path from a capacitor to its chip, mm")
    print(f"  {'square':8}{'chip':8}" + "".join(f"{k:>18}" for k, _ in kinds))
    for sq, r, m in sorted(rows, key=lambda t: (t[0][-1], t[0]), reverse=False):
        over = max(m) > a.limit; bad += over
        print(f"  {sq:8}{r:8}" + "".join(f"{x:18.0f}" for x in m) + ("  <<<" if over else ""))
    for r, val, near in sorted(others):
        w = near[-1][2]                                # its nearest capacitor counts
        print(f"  {r} {val}: " + ", ".join(f"{c} ({n}) {x:.0f}" for c, n, x in near[:4]) + ("  <<<" if w > a.limit else ""))
    if a.all:
        print(f"  {leds} LEDs checked, {sum('SK6812' in o[1] for o in others)} over {a.limit:.0f} mm (inf = over 150)")
    print(f"  {bad} of {len(rows)} readers over {a.limit:.0f} mm")
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--export":
        export(sys.argv[2], sys.argv[3])
    else:
        sys.exit(main())
