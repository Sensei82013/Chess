"""coil_rings.py board.kicad_pcb -- does any loop of ground copper go round any of the 64 coils?

For each coil, draws a ray from its centre to the board's west edge and looks for a loop of ground
copper (pours as filled, traces, pads, vias, both layers) that crosses the ray an odd number of times:
that loop goes round the coil. Works on the whole board, where a loop can leave one tile and come back
through another, which ground_rings.py (one tile's bridges) doesn't test.

Normal Python (numpy, scipy, Pillow); it calls KiCad's Python to read the board. Zones must be filled.
Exit code 1 if any coil is ringed.
"""
import json, os, subprocess, sys, tempfile

import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, TOOLS)
import ground_paths as gp

COILS = [(69 + 50 * i, 69 + 50 * j) for j in range(8) for i in range(8)]       # page mm, a8 first


def main(board):
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "g.json")
        subprocess.run([gp.KIPY, os.path.join(TOOLS, "ground_paths.py"), "--export", os.path.abspath(board), out],
                       check=True, capture_output=True)
        g = gp.Ground(json.load(open(out)))
    n = g.A.shape[0]
    X, Y = np.zeros(n), np.zeros(n)
    for lay in "FB":
        js, iz = np.nonzero(g.idx[lay] >= 0)
        k = g.idx[lay][js, iz]
        X[k], Y[k] = g.x0 + (iz + 0.5) * gp.H, g.y0 + (js + 0.5) * gp.H
    A = g.A.tocoo()
    r, c = A.row, A.col
    rows = sorted({cy + 0.013 for _, cy in COILS})
    band = np.searchsorted(rows, Y)                     # edges between bands cross a coil row
    cross = band[r] != band[c]
    keep = sp.csr_matrix((np.ones((~cross).sum()), (r[~cross], c[~cross])), shape=(n, n))
    count, lab = connected_components(keep, directed=False)
    r, c = r[cross], c[cross]
    a, b = lab[r], lab[c]
    lo, hi = np.minimum(band[r], band[c]), np.maximum(band[r], band[c])
    x = (X[r] + X[c]) / 2
    ringed = []
    for cx, cy in COILS:
        k = rows.index(cy + 0.013)
        odd = (lo <= k) & (k < hi) & (x < cx)
        u = np.concatenate([a, a + count])
        v = np.concatenate([np.where(odd, b + count, b), np.where(odd, b, b + count)])
        lab2 = connected_components(sp.csr_matrix((np.ones(len(u)), (u, v)), shape=(2 * count, 2 * count)), directed=False)[1]
        if (lab2[:count] == lab2[count:]).any():
            ringed.append("%s%d" % ("abcdefgh"[(cx - 69) // 50], 8 - (cy - 69) // 50))
    print(f"{os.path.basename(board)}: {n} copper cells, {count} pieces between coil rows, {len(cross[cross])} crossings")
    print("  coils with a ground loop round them:", " ".join(ringed) if ringed else "none")
    return 1 if ringed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
