"""Plan the border notches against the real tiles. KiCad's Python.

    python plan_notches.py            # writes board_notches.json and prints the plan

Wishes (WISH below) are an edge, a centre along the edge, a width and a depth.
For each one the planner tries nearby centres and shrinks the depth until the
notch clears every track, via, pad and part of the tile by CLEAR mm, the
mounting holes and the A-H / 01-08 labels by LABEL_CLEAR mm, and stays inside
the 24 mm border minus MAX_DEPTH (the thin frame and the ticks start 17 mm in).
A wish that can't reach MIN_DEPTH is dropped.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import paths
import board_notches as BN

T = pcbnew.ToMM
OFF, TILE, SQ, M = 20.0, 224.0, 50.0, 24.0
CLEAR, LABEL_CLEAR = 1.5, 1.0
MAX_DEPTH, MIN_DEPTH = 13.0, 4.0
TILES = {"A5-D8": (0, 0), "E5-H8": (1, 0), "A1-D4": (0, 1), "E1-H4": (1, 1)}

# edge, centre along the edge (assembled-board mm), width at the edge, wanted depth.
# Uneven on purpose, like the user's sketch. Centres sit in the label gaps
# (boundaries 124 and 324, between the holes).
WISH = [("N", 124, 40, 12), ("N", 324, 28, 9),
        ("E", 124, 30, 9), ("E", 324, 40, 12),
        ("S", 124, 28, 9), ("S", 324, 44, 12),
        ("W", 124, 44, 12), ("W", 324, 30, 9)]


def sat_overlap(poly, rect):
    """Convex polygon vs axis-aligned rect (separating axis test)."""
    rx0, ry0, rx1, ry1 = rect
    rp = [(rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1)]
    axes = [(1, 0), (0, 1)]
    for (xa, ya), (xb, yb) in zip(poly, poly[1:] + poly[:1]):
        axes.append((-(yb - ya), xb - xa))
    for ax, ay in axes:
        pa = [x * ax + y * ay for x, y in poly]
        pb = [x * ax + y * ay for x, y in rp]
        if max(pa) <= min(pb) or max(pb) <= min(pa):
            return False
    return True


def obstacles(name, c, r):
    """(rect, margin, why) in tile-local mm, origin at the tile's NW corner."""
    b = pcbnew.LoadBoard(os.path.join(paths.TILES, f"Tile {name}", f"Tile {name}.kicad_pcb"))
    obs = []

    def add(bb, why, m):
        obs.append(((T(bb.GetLeft()) - OFF, T(bb.GetTop()) - OFF, T(bb.GetRight()) - OFF, T(bb.GetBottom()) - OFF), m, why))
    for t in b.GetTracks():
        add(t.GetBoundingBox(), "track", CLEAR)
    for f in b.GetFootprints():
        ref = f.GetReference()
        if ref.startswith("H"):
            for p in f.Pads():
                add(p.GetBoundingBox(), "hole " + ref, LABEL_CLEAR)
        else:
            add(f.GetBoundingBox(False), ref, CLEAR)
    # border labels (cap height 7.8, row centre 9.5 mm from the board edge)
    for k in range(4):
        ax = (M if c == 0 else 0) + SQ / 2 + SQ * k      # tile-local centre of a file label (along x)
        ay = (M if r == 0 else 0) + SQ / 2 + SQ * k      # ... of a rank label (along y)
        if r == 0:
            obs.append(((ax - 3.5, 5.2, ax + 3.5, 13.8), LABEL_CLEAR, "file label"))
        else:
            obs.append(((ax - 3.5, TILE - 13.8, ax + 3.5, TILE - 5.2), LABEL_CLEAR, "file label"))
        if c == 0:
            obs.append(((4.5, ay - 4.3, 14.5, ay + 4.3), LABEL_CLEAR, "rank label"))
        else:
            obs.append(((TILE - 14.5, ay - 4.3, TILE - 4.5, ay + 4.3), LABEL_CLEAR, "rank label"))
    return obs


def tile_for(edge, centre):
    c = 0 if (edge in "NS" and centre < TILE) or (edge == "W") else 1
    if edge == "E":
        c = 1
    r = 0 if (edge == "N") or (edge in "EW" and centre < TILE) else 1
    if edge == "S":
        r = 1
    return c, r


def main():
    cache, out = {}, []
    for edge, centre0, w, dwant in WISH:
        c, r = tile_for(edge, centre0)
        name = next(n for n, v in TILES.items() if v == (c, r))
        if name not in cache:
            cache[name] = obstacles(name, c, r)
        obs = cache[name]
        lo = (c * TILE if edge in "NS" else r * TILE)
        best = None                                    # (depth, width, shift)
        for width in range(w, 19, -4):
            for shift in sorted(range(-16, 17, 2), key=abs):
                a = centre0 + shift - lo
                d = min(dwant, MAX_DEPTH, (width - 8) / 2)   # keep an 8 mm flat at the bottom
                while d >= MIN_DEPTH:
                    poly = BN.notch_pts(edge, a, width, d, 0, 0, TILE, TILE)
                    if not any(sat_overlap(poly, (rc[0] - m, rc[1] - m, rc[2] + m, rc[3] + m)) for rc, m, why in obs):
                        break
                    d -= 0.5
                if d >= MIN_DEPTH and (best is None or d > best[0] + 1e-9):
                    best = (d, width, shift)
            if best and best[0] >= min(dwant, (width - 8) / 2):
                break
        if best is None:
            print(f"{edge} @{centre0} ({name}): DROPPED (nothing clears {MIN_DEPTH} mm deep)")
            continue
        d, width, shift = best
        print(f"{edge} @{centre0 + shift} ({name}): width {width}, depth {d} (wanted {w}x{dwant}, shifted {shift:+d})")
        out.append({"edge": edge, "centre": centre0 + shift, "width": width, "depth": d})
    with open(BN.JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("wrote", BN.JSON)


main()
