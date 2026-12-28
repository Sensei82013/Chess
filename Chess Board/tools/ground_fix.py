"""ground_fix.py board.kicad_pcb [--limit 35] [--led-limit 40] -- shorten long capacitor ground paths.

Fixes what ground_paths.py finds (a trace that cuts the pour under a chip leaves a capacitor's ground
connected the long way round): for every reader capacitor further than --limit, and every LED capacitor
further than --led-limit, routes a GND trace (vias where it must hop) from the capacitor's ground pad to
a well-grounded pad of its own chip, with spi_route/astar_route.py, inside a small window. The slot strips
of the pour (every "RF Keepout" zone) are walls, so no coil can be ringed; the coil octagons are walls on
both layers. Refills and measures again, up to 3 passes. Edits the board in place (back it up first).
Run with normal Python (numpy, scipy, Pillow).
"""
import argparse, json, math, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ground_paths as gp

WALLS = r'''
import pcbnew, json, sys
b = pcbnew.LoadBoard(sys.argv[1]); TM = pcbnew.ToMM; w = []
for z in b.Zones():
    if z.GetIsRuleArea() and z.GetZoneName().startswith("RF Keepout"):
        o = z.Outline().Outline(0); pts = [(TM(o.CPoint(k).x), TM(o.CPoint(k).y)) for k in range(o.PointCount())]
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; yc = (min(ys) + max(ys)) / 2
        w.append([min(xs), yc - 0.55, max(xs), yc + 0.55])
e = b.GetBoardEdgesBoundingBox()
json.dump(dict(walls=w, edge=[TM(e.GetX()), TM(e.GetY()), TM(e.GetRight()), TM(e.GetBottom())]), open(sys.argv[2], "w"))
'''


TRIM = r'''
import pcbnew, sys
b = pcbnew.LoadBoard(sys.argv[1]); gnd = [t for t in b.GetTracks() if t.GetNetname() == "GND"]
ends = []
for t in gnd:
    ends.append((t, t.GetPosition())) if t.GetClass() == "PCB_VIA" else ends.extend([(t, t.GetStart()), (t, t.GetEnd())])
for f in b.GetFootprints():
    ends.extend((p, p.GetPosition()) for p in f.Pads() if p.GetNetname() == "GND")
same = lambda p, q: abs(p.x - q.x) < 1000 and abs(p.y - q.y) < 1000
for t in gnd:
    if t.GetClass() != "PCB_VIA" and t.GetLength() < pcbnew.FromMM(0.1):
        if any(not any(o is not t and same(q, e) for o, q in ends) for e in (t.GetStart(), t.GetEnd())):
            b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
'''


def kipy(*args):
    return subprocess.run([gp.KIPY, *args], check=True, capture_output=True, text=True).stdout


def jobs_for(g, limit, led_limit, skip=()):
    gr, by = gp.Ground(g), {}
    for p in g["pads"]:
        by.setdefault(p[0], []).append(p)
    caps = [(r, next(p for p in ps if p[3] == "GND"), next(p[3] for p in ps if p[3] != "GND")) for r, ps in by.items()
            if r[0] == "C" and r[1:].isdigit() and len(ps) == 2 and sorted(p[3] == "GND" for p in ps) == [False, True]]
    d2 = lambda a, c: math.hypot(a[4] - c[4], a[5] - c[5])
    jobs, worst = [], 0.0
    for r, ps in by.items():
        gnd = [p for p in ps if p[3] == "GND"]
        led, reader = "SK6812" in ps[0][1], "ST25R100" in ps[0][1]
        if not gnd or not (reader or led):
            continue
        cx, cy = sum(p[4] for p in ps) / len(ps), sum(p[5] for p in ps) / len(ps)
        if reader:
            D = gr.far([max(gnd, key=lambda p: p[6] * p[7])])
            local = next(p[3] for p in ps if p[3].count("/") > 1).rsplit("/", 1)[0] + "/"
            near = [c for c in caps if math.hypot(c[1][4] - cx, c[1][5] - cy) < 12 and (c[2].startswith(local) or c[2].startswith("+3V3"))]
            far = sorted(((D[gr.at(c[1])], c) for c in near if D[gr.at(c[1])] > limit), key=lambda t: t[0])
            good = gnd + [c[1] for c in near if D[gr.at(c[1])] <= 15]
            if far:
                worst = max(worst, far[-1][0])
        else:
            near = [c for c in caps if c[2] in {p[3] for p in ps} and any(math.hypot(c[1][4] - p[4], c[1][5] - p[5]) < 6 for p in ps)]
            if not near:
                continue
            D = gr.far(gnd, 150)
            best = min(near, key=lambda c: D[gr.at(c[1])])
            far = [(D[gr.at(best[1])], best)] if D[gr.at(best[1])] > led_limit else []
            good = gnd
        # one bridge per chip and pass, from any of its stranded capacitors to any well-grounded copper
        # near them (the pour itself included): one join brings the whole cut region with it
        far = [t for t in far if t[1][0] not in skip]
        if not far:
            continue
        xs, ys = [t[1][1][4] for t in far], [t[1][1][5] for t in far]
        win = [min(xs) - 13, min(ys) - 9, max(xs) + 13, max(ys) + 9]
        to = []
        for lay in "BF":
            (i0, j0), (i1, j1) = gr.cell(win[0], win[1]), gr.cell(win[2], win[3])
            for j in range(max(0, int(j0)), min(gr.idx[lay].shape[0], int(j1)), 5):
                for i in range(max(0, int(i0)), min(gr.idx[lay].shape[1], int(i1)), 5):
                    k = gr.idx[lay][j, i]
                    if k >= 0 and D[k] <= 12:
                        to.append(f"pt:{gr.x0 + (i + 0.5) * gp.H:.3f},{gr.y0 + (j + 0.5) * gp.H:.3f},{lay}")
        jobs.append(dict(dist=far[-1][0], chip=r, cap=far[-1][1][0], net="GND", window=win, to=to,
                         src=[f"{t[1][0]}.{t[1][1][2]}" for t in far]))
    return jobs, worst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("board"); ap.add_argument("--limit", type=float, default=35); ap.add_argument("--led-limit", type=float, default=40)
    a = ap.parse_args()
    board = os.path.abspath(a.board)
    with tempfile.TemporaryDirectory() as td:
        gj, wj, jj = (os.path.join(td, n) for n in ("g.json", "w.json", "jobs.json"))
        kipy("-c", WALLS, board, wj)
        W = json.load(open(wj))
        skip = set()
        for n in range(8):
            width = 0.3 if n < 3 else (0.2 if n < 6 else 0.15)
            kipy(os.path.join(HERE, "ground_paths.py"), "--export", board, gj)
            jobs, worst = jobs_for(json.load(open(gj)), a.limit, a.led_limit, skip)
            if not jobs:
                break
            print(f"pass at {width} mm: {len(jobs)} capacitors over the limit, worst reader path {worst:.0f} mm")
            clr = 0.2 if width < 0.3 else 0.22
            J = dict(board=board, out=board, grid=0.1, width=width, clr=clr, margin=0.04, via_d=0.6, via_drill=0.3,
                     via_cost=1.0, edge=W["edge"], corridor={"B": [W["edge"]], "F": [W["edge"]]}, keepout_layers=["B", "F"], octagon_walls={"F": "B"},
                     jobs=[{"net": "GND", "from": j["src"], "to": j["to"], "window": j["window"], "walls": W["walls"]} for j in jobs])
            json.dump(J, open(jj, "w"))
            out = kipy(os.path.join(HERE, "spi_route", "astar_route.py"), jj)
            bad = [l for l in out.splitlines() if "NO " in l]
            if os.environ.get("GF_VERBOSE"): print("".join("\n     " + re.sub(r"\[[^\]]*pt:.*?\]", "[pts]", l)[:110] for l in out.splitlines() if " mm" in l))
            if width < 0.2:
                skip |= {c.split(".")[0] for j in jobs for c in j["src"] if any(j["src"][0] in l for l in bad)}
            print(f"  routed {len(jobs) - len(bad)}, not routed {len(bad)}" + "".join("\n   " + l[:150] for l in bad[:6]))
            kipy("-c", "import pcbnew,sys; b=pcbnew.LoadBoard(sys.argv[1]); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)", board)
        kipy("-c", TRIM, board)
        kipy(os.path.join(HERE, "ground_paths.py"), "--export", board, gj)
        jobs, worst = jobs_for(json.load(open(gj)), a.limit, a.led_limit)
        print(f"left over the limit: {len(jobs)}" + "".join(f"\n   {j['chip']} {j['cap']} {j['dist']:.0f} mm" for j in jobs[:10]))


if __name__ == "__main__":
    main()
