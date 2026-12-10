"""Own checks: copper of the new tracks/vias vs coil keep-outs (octagons + slots)."""
import math, json
from geom import seg_pt

def octagon_dist(px, py, cx, cy, a):
    """Signed distance-ish: >0 outside the octagon (apothem a), <0 inside (L-inf style per facet)."""
    dx, dy = abs(px - cx), abs(py - cy)
    return max(dx - a, dy - a, (dx + dy) / math.sqrt(2) - a)

def octs(layer):
    a = 21.0 if layer == "F" else 18.0
    return [(69 + 50 * c, 45 + 50 * k, a) for c in range(4) for k in range(4)]

def slot_hit(layer, x1, y1, x2, y2, w):
    """True if the segment's copper overlaps a slot (1 mm wide, west of each coil row's octagons)."""
    hits = []
    a = 21.0 if layer == "F" else 18.0
    for k in range(4):
        yc = 45 + 50 * k
        xend = 69 + 150 + a       # slots run from the west edge to column D's octagon
        # sample the segment
        n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 0.05))
        for i in range(n + 1):
            x = x1 + (x2 - x1) * i / n; y = y1 + (y2 - y1) * i / n
            if x < xend and abs(y - yc) < 0.5 + w / 2:
                hits.append((round(x, 2), yc)); break
    return hits

def check(T, V, margin=0.05):
    bad, slots = [], []
    for net, lay, x1, y1, x2, y2, w in T:
        n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 0.05))
        for cx, cy, a in octs(lay):
            dmin = min(octagon_dist(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n, cx, cy, a) for i in range(n + 1))
            if dmin < w / 2 + margin:
                bad.append((net, lay, (x1, y1, x2, y2), "octagon", (cx, cy), round(dmin, 3)))
        for h in slot_hit(lay, x1, y1, x2, y2, w):
            slots.append((net, lay, h))
    for net, x, y in V:
        for lay in "FB":
            for cx, cy, a in octs(lay):
                d = octagon_dist(x, y, cx, cy, a)
                if d < 0.3 + margin:
                    bad.append((net, "via", (x, y), "octagon", lay, (cx, cy), round(d, 3)))
            for k in range(4):
                if abs(y - (45 + 50 * k)) < 0.5 + 0.3 and x < 69 + 150 + (21 if lay == "F" else 18):
                    bad.append((net, "via", (x, y), "slot", lay))
    return bad, slots
