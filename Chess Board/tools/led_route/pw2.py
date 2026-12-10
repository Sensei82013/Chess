"""pw2.py board.kicad_pcb out.kicad_pcb jobs.json : +5V router jobs for the LED islands (VDD pad + cap).
Phase 1: the two LEDs on one side of a junction, across the file street. Phase 2: the junction's top and
bottom groups. Phase 3: feeds that stay inside one band (north trunk for band 0, west +5V for junction
(44,70), U7/C12 into junction (144,70)). Every job has the four slot lines as walls."""
import sys, re, json, pcbnew
TM = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
p5 = "+5V"
isl = {}
for fp in b.GetFootprints():
    r = fp.GetReference(); m = re.fullmatch(r"D(\d+)0(\d)", r)
    if not m: continue
    cref = "C%s4%s" % m.groups()
    pts = [(TM(p.GetX()), TM(p.GetY())) for f in (fp, b.FindFootprintByReference(cref)) if f for p in f.Pads() if p.GetNetname() == p5]
    xs = [q[0] for q in pts]; ys = [q[1] for q in pts]
    cx = sum(TM(p.GetX()) for p in fp.Pads()) / 4; cy = sum(TM(p.GetY()) for p in fp.Pads()) / 4
    isl[r] = {"c": (cx, cy), "box": (min(xs) - .35, min(ys) - .35, max(xs) + .35, max(ys) + .35)}
nb = lambda bx: "netbox:%.3f,%.3f,%.3f,%.3f" % bx
JX = [44, 94, 144, 194, 244]; JY = [20, 70, 120, 170, 220]
jun = {}
for r, d in isl.items():
    X = min(JX, key=lambda v: abs(v - d["c"][0])); Y = min(JY, key=lambda v: abs(v - d["c"][1]))
    jun.setdefault((X, Y), {})[("T" if d["c"][1] < Y else "B") + ("L" if d["c"][0] < X else "R")] = r
WALLS = [[20, y - 0.4, 241, y + 0.4] for y in (45, 95, 145, 195)]
jobs = []
def job(fr, to, win, w=0.4, **k):
    j = {"net": p5, "from": fr, "to": to, "width": w, "walls": WALLS, "window": [round(v, 2) for v in win], "max_expand": 900000}
    j.update(k); jobs.append(j)
def box(*refs):
    bs = [isl[r]["box"] for r in refs]
    return (min(q[0] for q in bs), min(q[1] for q in bs), max(q[2] for q in bs), max(q[3] for q in bs))
# phase 1: across the file street
for (X, Y), g in sorted(jun.items()):
    for s in "TB":
        if s + "L" in g and s + "R" in g:
            a, z = g[s + "L"], g[s + "R"]; bx = box(a, z)
            job([nb(isl[a]["box"])], [nb(isl[z]["box"])], (bx[0] - 3, bx[1] - 5, bx[2] + 3, bx[3] + 5), tag="h %s %s" % (a, z))
# phase 2: top group to bottom group
for (X, Y), g in sorted(jun.items()):
    T = [g[k] for k in ("TL", "TR") if k in g]; Bm = [g[k] for k in ("BL", "BR") if k in g]
    if T and Bm:
        job([nb(isl[r]["box"]) for r in T], [nb(isl[r]["box"]) for r in Bm], (X - 13, Y - 11, X + 13, Y + 11), tag="v %d,%d" % (X, Y))
# phase 3: feeds inside one band
for (X, Y), g in sorted(jun.items()):
    if Y == 20:
        rs = list(g.values())
        job([nb(isl[r]["box"]) for r in rs], ["netbox:%d,21.5,%d,22.8" % (X - 14, X + 14)], (X - 14, 20.5, X + 14, 34), tag="feed0 %d" % X)
g = jun.get((44, 70), {})
if g: job([nb(isl[r]["box"]) for r in g.values()], ["netbox:32.5,62,37,82.5"], (30, 52, 60, 86), tag="feedW 44,70")
job(["U7.5"], ["C12.1"], (140, 46, 152, 56), w=0.3, tag="U7-C12")
g = jun.get((144, 70), {})
if g: job(["netbox:144.5,49,149,53.5"], [nb(isl[r]["box"]) for r in g.values()], (128, 46, 160, 82), tag="gate->144,70")
J = {"board": sys.argv[1], "out": sys.argv[2], "grid": 0.1, "width": 0.4, "clr": 0.2, "margin": 0.03, "exact": True,
     "via_cost": 2.5, "turn45": 0.8, "turn90": 4.0, "edge": [20, 20, 244, 244],
     "corridor": {"B": [[20, 20, 244, 244]], "F": [[20, 20, 244, 244]]},
     "noB": [[20, 97, 26.5, 143]], "noF": [[20, 97, 26.5, 143]],
     "keepout_layers": ["B", "F"], "octagon_walls": {"B": "F"}, "jobs": jobs}
json.dump(J, open(sys.argv[3], "w"), indent=1)
print(len(jobs), "jobs;", sum(1 for j in jobs if j["tag"][0] == "h"), "across streets,", sum(1 for j in jobs if j["tag"][0] == "v"), "top-bottom")
print({k: v for k, v in sorted(jun.items())})
