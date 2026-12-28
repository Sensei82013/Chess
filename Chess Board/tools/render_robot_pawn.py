"""Pictures of the self-moving pawn (run make_robot_pawn.py first): python render_robot_pawn.py"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
sys.argv = [sys.argv[0], paths.CAD_BOARD]
import render_base as R
from concurrent.futures import ProcessPoolExecutor
PRE, OUT = os.path.join(paths.BUILD, "robot_pawn"), os.path.join(paths.CAD_PIECES, "Pawn")
WHITE, BLACK, STEEL, BLUE = (0.95, 0.95, 0.93), (0.13, 0.13, 0.14), (0.72, 0.74, 0.77), (0.15, 0.32, 0.70)
GREEN, GREY, ORANGE, RUB = (0.10, 0.11, 0.11), (0.45, 0.62, 0.72), (0.90, 0.55, 0.15), (0.80, 0.80, 0.78)


def colour(n, shell=WHITE):
    if n == "Shell": return shell
    if n == "Chassis": return GREY
    if n in ("Bumper", "felt"): return (0.22, 0.22, 0.24) if n == "Bumper" else (0.55, 0.20, 0.22)
    if n.startswith("line-led"): return (0.80, 0.12, 0.10)
    if n.startswith("line-sensor"): return (0.55, 0.65, 0.70)
    if n == "coil-wires": return STEEL
    if n.startswith("Hub"): return ORANGE
    if n.startswith("tyre"): return RUB
    if n.startswith(("motor", "screw", "chips")): return STEEL if not n.startswith("chips") else (0.25, 0.25, 0.27)
    if n == "supercap": return BLUE
    if n == "ferrite": return (0.35, 0.30, 0.28)
    if n in ("coil-pcb", "main-pcb"): return (0.08, 0.30, 0.18)
    return (0.85, 0.80, 0.55)


def load():
    return {f[:-4]: R.read_stl(os.path.join(PRE, f)) for f in sorted(os.listdir(PRE)) if f.endswith(".stl")}


def put(items):
    P, C = [], []
    for tris, col, light in items:
        c = R.shade(tris, col, light=light)
        P += list(tris); C += list(c)
    return P, C


def cut(tris, keep):
    """clip triangles to the half space keep(p) >= 0 (keep = (normal, offset))"""
    n, o = np.array(keep[0], float), keep[1]
    out = []
    for t in tris:
        d = t @ n - o
        if (d >= 0).all(): out.append(t); continue
        if (d < 0).all(): continue
        poly = []
        for i in range(3):
            a, b, da, db = t[i], t[(i + 1) % 3], d[i], d[(i + 1) % 3]
            if da >= 0: poly.append(a)
            if (da >= 0) != (db >= 0): poly.append(a + (b - a) * da / (da - db))
        out += [np.array([poly[0], poly[k], poly[k + 1]]) for k in range(1, len(poly) - 1)]
    return np.array(out).reshape(-1, 3, 3)


L = (-0.55, -0.7, 0.9)


def touches(limit=45):
    """Parts that can reach a flat board when the piece is tipped by up to `limit` degrees, any direction."""
    from scipy.spatial import ConvexHull
    pts, own = [], []
    for n, t in load().items():
        v = np.unique(np.round(t.reshape(-1, 3), 3), axis=0)
        pts.append(v); own += [n] * len(v)
    pts = np.concatenate(pts); own = np.array(own)
    hull = ConvexHull(pts)
    down = hull.equations[:, 2] < -np.cos(np.radians(limit))
    return sorted(set(own[np.unique(hull.simplices[down])]))


def shot(which):
    M = load()
    if which == "board":
        it = []
        for (cx, cy), col in (((149, 299), WHITE), ((199, 249), BLACK), ((249, 299), WHITE)):
            for n, t in M.items():                      # black solder mask, as ordered
                c = BLACK if n == "coil-pcb" else colour(n, col)
                it.append((t + np.array([cx, cy, R.PCB_TOP]), c, L))
        P, C = put(it)
        R.render(os.path.join(OUT, "preview-on-board.png"), 27, -62, P, C, center=(199, 278, 66), span=118,
                 size=(1500, 1000), planes=R.board_planes())
    elif which == "cutaway":
        it = [(cut(t, ((0, 1, 0), 0.0)) if n in ("Shell",) else t, colour(n), L) for n, t in M.items()]
        P, C = put(it)
        R.render(os.path.join(OUT, "preview-cutaway.png"), 14, -78, P, C, size=(1100, 1300))
    elif which == "underside":
        P, C = put([(t * np.array([1, -1, -1]), colour(n), L) for n, t in M.items()])
        P = [p[::-1] for p in P]
        R.render(os.path.join(OUT, "preview-underside.png"), 62, -70, P, C, size=(1100, 1000))
    elif which == "exploded":
        dz = {"Shell": 46, "supercap": 36, "main-pcb": 24, "chips": 24, "line-led-1": 17, "line-led-2": 17, "line-sensor-1": 17, "line-sensor-2": 17,
              "motor-right": 11, "motor-left": 11, "Hub-right": 11, "Hub-left": 11, "tyre-right": 11, "tyre-left": 11, "Chassis": 0,
              "coil-wires": -3, "ferrite": -9, "coil-pcb": -15, "felt": -21, "Bumper": -27, "screw-1": -36, "screw-2": -36}
        dx = {"Hub-right": 9, "tyre-right": 16, "Hub-left": -9, "tyre-left": -16, "motor-right": 3, "motor-left": -3}
        P, C = put([(t + np.array([dx.get(n, 0), 0, dz.get(n, 0)]), colour(n), L) for n, t in M.items()])
        R.render(os.path.join(OUT, "preview-exploded.png"), 20, -65, P, C, size=(1000, 1700))
    return which


if __name__ == "__main__":
    print("can touch the board when tipped up to 45 degrees:", ", ".join(touches()))
    with ProcessPoolExecutor(4) as ex:
        print(list(ex.map(shot, ("board", "cutaway", "underside", "exploded"))))
