"""Vertical multi-line runs with stations (positions change via staggered 45 deg jogs)."""
from geom import *


def run(order, stations, sign=1, minc=0.35):
    """order: nets (all of them). stations: list of (y, {net: x}) in travel order; a net missing
    from a later station has stopped at the previous one. Lines go straight between stations and
    re-space with fan() starting at each station's y. Returns {net: [pts]} (x, y)."""
    y0, pos0 = stations[0]
    paths = {n: [(pos0[n], y0)] for n in order if n in pos0}
    cur = dict(pos0)
    for y, nxt in stations[1:]:
        live = [n for n in order if n in cur and n in nxt]
        for n in live:
            if paths[n][-1] != (cur[n], y):
                paths[n].append((cur[n], y))
        if any(abs(cur[n] - nxt[n]) > 1e-9 for n in live):
            live_sorted = sorted(live, key=lambda n: cur[n])
            pp, end = fan([cur[n] for n in live_sorted], [nxt[n] for n in live_sorted], y,
                          axis="y", sign=sign, minc=minc)
            for n, p in zip(live_sorted, pp):
                for pt in to_xy(p, "y")[1:]:
                    paths[n].append(pt)
        cur = {n: nxt[n] for n in live}
        for n in list(cur):
            pass
        cur.update({n: nxt[n] for n in nxt if n in cur})
        # nets not in nxt are stopped
        for n in list(paths):
            if n not in nxt and n in cur:
                del cur[n]
    return paths


def extend_to(pts, y):
    x = pts[-1][0]
    if pts[-1][1] != y:
        pts.append((x, y))
    return pts


def ypos(n, start, pitch):
    return start + n * pitch
