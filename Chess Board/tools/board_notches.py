"""Cut-outs ("notches") in the border of the assembled board. Plain geometry, no pcbnew.

The notches live in board_notches.json as {edge, centre, width, depth} in
assembled-board mm (centre = position along that outer edge, 0 .. 448).
Each is a 45-deg-walled trapezoid dent: `width` at the edge, `width - 2*depth` at
the bottom. They are planned by plan_notches.py against each tile's copper and
parts, drawn into Edge.Cuts by make_boards.py (new tiles / overview) and by
`run_make_boards.ps1 -Notches` (the user's routed tiles).
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
JSON = os.path.join(HERE, "board_notches.json")


def load():
    if not os.path.exists(JSON):
        return []
    with open(JSON, encoding="utf-8") as f:
        return json.load(f)


def notch_pts(edge, a, w, d, x0, y0, x1, y1):
    """The 4 points of a notch, in drawing order for a clockwise outline.
    a = centre along the edge measured from the box's x0 (N, S) or y0 (E, W)."""
    if edge == "N":
        return [(x0 + a - w / 2, y0), (x0 + a - w / 2 + d, y0 + d), (x0 + a + w / 2 - d, y0 + d), (x0 + a + w / 2, y0)]
    if edge == "E":
        return [(x1, y0 + a - w / 2), (x1 - d, y0 + a - w / 2 + d), (x1 - d, y0 + a + w / 2 - d), (x1, y0 + a + w / 2)]
    if edge == "S":
        return [(x0 + a + w / 2, y1), (x0 + a + w / 2 - d, y1 - d), (x0 + a - w / 2 + d, y1 - d), (x0 + a - w / 2, y1)]
    return [(x0, y0 + a + w / 2), (x0 + d, y0 + a + w / 2 - d), (x0 + d, y0 + a - w / 2 + d), (x0, y0 + a - w / 2)]   # W


def outline_points(x0, y0, x1, y1, corners, chamfer, notches, gx=0.0, gy=0.0, size=448.0):
    """Clockwise outline of the box (x0,y0)-(x1,y1) that sits at global (gx, gy):
    chamfers on `corners` ('tl','tr','br','bl'), plus every notch of `notches`
    whose centre falls on this box's part of its edge. Notches only on outer
    edges: an edge counts as outer when it lies on the assembled board's border."""
    w_, h_ = x1 - x0, y1 - y0
    on = {"N": gy == 0, "W": gx == 0, "S": abs(gy + h_ - size) < 1e-6, "E": abs(gx + w_ - size) < 1e-6}

    def mine(edge):
        out = []
        if not on[edge]:
            return out
        lo, span = (gx, w_) if edge in "NS" else (gy, h_)
        for n in notches:
            if n["edge"] == edge and lo < n["centre"] < lo + span:
                out.append((n["centre"] - lo, n["width"], n["depth"]))
        return sorted(out)

    k = chamfer
    pts = []
    # (corner name, corner xy, step in, step out) then the edge that follows it clockwise
    def edge_pts(edge, reverse=False):
        seq = mine(edge)[::-1] if reverse else mine(edge)
        res = []
        for a, w, d in seq:
            p = notch_pts(edge, a, w, d, x0, y0, x1, y1)
            res += p
        return res

    for name, (cx, cy), (ax, ay), (bx, by), edge, rev in (
            ("tl", (x0, y0), (0, 1), (1, 0), "N", False), ("tr", (x1, y0), (-1, 0), (0, 1), "E", False),
            ("br", (x1, y1), (0, -1), (-1, 0), "S", True), ("bl", (x0, y1), (1, 0), (0, -1), "W", True)):
        if name in corners:
            pts += [(cx + ax * k, cy + ay * k), (cx + bx * k, cy + by * k)]
        else:
            pts.append((cx, cy))
        pts += edge_pts(edge, rev)
    return pts
