"""ground_rings.py before.kicad_pcb after.kicad_pcb -- did new ground copper close a ring round a coil?

A ring needs ground copper on both sides of a coil's pour slot joined round it. So: (1) no added GND
track or via may enter a slot strip (every "RF Keepout" zone's centre line); (2) a board that already has
a GND track across a strip (A5-D8's west bridge) must keep that track the only way between its two sides
(checked with the strips cut out of the ground graph). Normal Python (numpy, scipy, Pillow).
"""
import json, os, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ground_paths as gp
from ground_fix import WALLS, kipy
from scipy.sparse.csgraph import connected_components


def load(board, td, tag):
    gj, wj = os.path.join(td, tag + ".json"), os.path.join(td, tag + "w.json")
    kipy(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ground_paths.py"), "--export", os.path.abspath(board), gj)
    kipy("-c", WALLS, os.path.abspath(board), wj)
    return json.load(open(gj)), json.load(open(wj))["walls"]


def samples(t):
    n = max(2, int(max(abs(t[3] - t[1]), abs(t[4] - t[2])) / 0.1) + 1)
    return [(t[1] + (t[3] - t[1]) * k / n, t[2] + (t[4] - t[2]) * k / n) for k in range(n + 1)]


def main(before, after):
    with tempfile.TemporaryDirectory() as td:
        (a, W), (b, _) = load(before, td, "a"), load(after, td, "b")
    inside = lambda x, y: any(r[0] <= x <= r[2] and r[1] + 0.05 < y < r[3] - 0.05 for r in W)
    key = lambda t: tuple(round(v, 3) if isinstance(v, float) else v for v in t)
    old_t, old_v = {key(t) for t in a["tracks"]}, {key(v) for v in a["vias"]}
    new_t = [t for t in b["tracks"] if key(t) not in old_t]
    new_v = [v for v in b["vias"] if key(v) not in old_v]
    entering = sum(any(inside(*q) for q in samples(t)) for t in new_t) + sum(inside(*v) for v in new_v)
    crossing = []                      # existing GND tracks that go from one side of a strip to the other
    for t in a["tracks"]:
        for r in W:
            if min(t[2], t[4]) < r[1] + 0.1 and max(t[2], t[4]) > r[3] - 0.1 and any(r[0] <= x <= r[2] for x, y in samples(t)):
                crossing.append((t, r))
    rings = 0
    if crossing:
        for data, tag in ((a, "before"), (b, "after")):
            g = gp.Ground(data)
            cut = np.zeros(g.A.shape[0], bool)
            for lay in "FB":
                for r in W:
                    (i0, j0), (i1, j1) = g.cell(r[0], r[1]), g.cell(r[2], r[3])
                    k = g.idx[lay][max(0, int(j0)):int(j1) + 1, max(0, int(i0)):int(i1) + 1]
                    cut[k[k >= 0]] = True
            keep = (~cut).astype(float)
            import scipy.sparse as sp
            D = sp.diags(keep)
            lab = connected_components(D @ g.A @ D, directed=False)[1]
            for t, r in crossing:
                x = (t[1] + t[3]) / 2
                ends = []
                for y in (r[1] - 0.3, r[3] + 0.3):
                    i, j = (int(v) for v in g.cell(x, y))
                    near = [g.idx[l][jj, ii] for l in "BF" for jj in range(j - 4, j + 5) for ii in range(i - 4, i + 5) if g.idx[l][jj, ii] >= 0 and not cut[g.idx[l][jj, ii]]]
                    ends.append({lab[k] for k in near})
                joined = bool(ends[0] & ends[1])
                print(f"  bridge at x {x:.1f} y {r[1] + 0.55:.0f}, {tag}: its two sides {'ALSO meet elsewhere' if joined else 'meet only through it'}")
                rings += joined and tag == "after"
    print(f"  added {len(new_t)} GND tracks and {len(new_v)} vias; in a slot strip: {entering}; strips bridged before: {len(crossing)}; rings: {rings}")
    return 1 if entering or rings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
