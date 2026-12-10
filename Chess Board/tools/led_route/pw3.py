"""pw3.py board.kicad_pcb out.kicad_pcb jobs.json : +5V feeds for the LED islands, following the user's
pattern (2026-12-02): junction to junction inside a band (F hop along the junction row), one feed per island
(a tree, never a loop round a coil), and a slot line crossed only where a band has no +5V of its own, in a
street, as one straight run (bead-ready)."""
import sys, re, json, pcbnew
TM = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); p5 = "+5V"
isl = {}
for fp in b.GetFootprints():
    r = fp.GetReference(); m = re.fullmatch(r"D(\d+)0(\d)", r)
    if not m: continue
    cref = "C%s4%s" % m.groups()
    pts = [(TM(p.GetX()), TM(p.GetY())) for f in (fp, b.FindFootprintByReference(cref)) if f for p in f.Pads() if p.GetNetname() == p5]
    xs = [q[0] for q in pts]; ys = [q[1] for q in pts]
    isl[r] = (min(xs) - .35, min(ys) - .35, max(xs) + .35, max(ys) + .35)
nb = lambda *rs: ["netbox:%.3f,%.3f,%.3f,%.3f" % isl[r] for r in rs]
SL = (45, 95, 145, 195)
def walls(gap=None):   # slot lines as walls; gap = (y, x0, x1) leaves one opening
    w = []
    for y in SL:
        if gap and gap[0] == y: w += [[20, y - .4, gap[1], y + .4], [gap[2], y - .4, 241, y + .4]]
        else: w.append([20, y - .4, 241, y + .4])
    return w
jobs = []
def job(tag, fr, to, win, gap=None, **k):
    j = {"net": p5, "from": fr, "to": to, "width": 0.4, "walls": walls(gap), "window": list(win), "max_expand": 1500000, "tag": tag}
    j.update(k); jobs.append(j)
# band 1 (junction row y 70): west -> a/b junction; gate -> c/d junction -> east edge
job("b1 44->94", nb("D501", "D104"), nb("D502", "D601", "D103", "D204"), (44, 55, 108, 86))
job("b1 144->194", nb("D602", "D701", "D203", "D304"), nb("D702", "D801", "D303", "D404"), (130, 55, 208, 86))
job("b1 194->D802", nb("D702", "D801"), nb("D802"), (196, 55, 244, 86))
job("b1 D802->D403", nb("D802"), nb("D403"), (222, 55, 244, 86))
# band 2: c/d junction from band 1's c/d junction, crossing y 95 in the c/d street; then east edge, then c-file west side
job("b2 194,70->194,120", nb("D702", "D801"), nb("D703", "D804", "D1102", "D1201"), (180, 75, 208, 125), gap=(95, 187, 201))
job("b2 194->D1202", nb("D1102", "D1201"), nb("D1202"), (196, 105, 244, 136))
job("b2 D1202->D803", nb("D1202"), nb("D803"), (222, 105, 244, 136))
job("b2 194->D1101", nb("D1102", "D1201"), nb("D1101"), (146, 105, 208, 136))
job("b2 D1101->D704", nb("D1101"), nb("D704"), (140, 105, 162, 136))
# band 3: from band 2's west junction, crossing y 145 beside the data lane (as x 46.6 crosses y 95)
job("b3 44,120->44,170", nb("D504", "D901"), nb("D904"), (40, 110, 62, 166), gap=(145, 43, 51))
job("b3 94->144", nb("D1302", "D1401", "D903", "D1004"), nb("D1402", "D1501", "D1003", "D1104"), (96, 152, 142, 188))
job("b3 144->D1003", nb("D1104", "D1402", "D1501"), nb("D1003"), (126, 152, 162, 188))
job("b3 144->194", nb("D1501", "D1104"), nb("D1502", "D1601", "D1103", "D1204"), (146, 152, 192, 188))
job("b3 194->D1602", nb("D1502", "D1601"), nb("D1602"), (196, 152, 244, 188))
job("b3 D1602->D1203", nb("D1602"), nb("D1203"), (222, 152, 244, 188))
# band 4: along the rank-1 bottoms, west to east
job("b4 94->144", nb("D1303", "D1404"), nb("D1403", "D1504"), (96, 202, 142, 236))
job("b4 144->194", nb("D1403", "D1504"), nb("D1503", "D1604"), (146, 202, 192, 236))
job("b4 194->D1603", nb("D1503", "D1604"), nb("D1603"), (196, 202, 244, 236))
# F only in the bottom ~1 mm of each junction-row corridor (like the user's y 124.1 / 173.4 hops): the
# passage under the upper coil's lead V (x = coil centre, y = row - 1) carries the band's F ground
NOF = [[cx - 22, row - 5, cx + 22, row + 2.8] for cx in (69, 119, 169, 219) for row in (70, 120, 170)]
J = {"board": sys.argv[1], "out": sys.argv[2], "grid": 0.1, "width": 0.4, "clr": 0.2, "margin": 0.03, "exact": True,
     "via_cost": 2.5, "turn45": 0.8, "turn90": 4.0, "edge": [20, 20, 244, 244],
     "corridor": {"B": [[20, 20, 244, 244]], "F": [[20, 20, 244, 244]]},
     "noB": [[20, 97, 26.5, 143]], "noF": [[20, 97, 26.5, 143]] + NOF,
     "keepout_layers": ["B", "F"], "octagon_walls": {"B": "F"}, "jobs": jobs}
json.dump(J, open(sys.argv[3], "w"), indent=1); print(len(jobs), "jobs")
