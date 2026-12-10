"""Geometry helpers for the SPI bus router (plain Python, KiCad mm, y down)."""
import math, json

W = 0.15          # bus track width
TAP = 0.65        # pitch where vias sit on lines
DENSE = 0.35      # tight pitch through narrow passages
VIA_D = 0.6
TAN225 = math.tan(math.radians(22.5))

T = []            # tracks: (net, layer, x1, y1, x2, y2, w)
V = []            # vias:   (net, x, y)


def r6(v):
    return round(v, 4)


def poly(net, layer, pts, w=W):
    pts = [(r6(x), r6(y)) for x, y in pts]
    out = [pts[0]]
    for p in pts[1:]:
        if p != out[-1]:
            out.append(p)
    for a, b in zip(out, out[1:]):
        T.append((net, layer, a[0], a[1], b[0], b[1], w))


def via(net, x, y):
    V.append((net, r6(x), r6(y)))


def _unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l = math.hypot(dx, dy)
    return dx / l, dy / l


def offset_path(pts, d):
    """Offset a polyline by d to the RIGHT of travel (screen coords, y down), miter joins."""
    out = []
    n = len(pts)
    for i in range(n):
        if i == 0:
            ux, uy = _unit(pts[0], pts[1]); nx, ny = -uy, ux
            out.append((pts[0][0] + nx * d, pts[0][1] + ny * d))
        elif i == n - 1:
            ux, uy = _unit(pts[-2], pts[-1]); nx, ny = -uy, ux
            out.append((pts[-1][0] + nx * d, pts[-1][1] + ny * d))
        else:
            u1 = _unit(pts[i - 1], pts[i]); u2 = _unit(pts[i], pts[i + 1])
            n1 = (-u1[1], u1[0]); n2 = (-u2[1], u2[0])
            mx, my = n1[0] + n2[0], n1[1] + n2[1]
            k = 1 + n1[0] * n2[0] + n1[1] * n2[1]
            out.append((pts[i][0] + mx * d / k, pts[i][1] + my * d / k))
    return out


def bundle(layer, centre, lanes):
    """lanes: [(net, offset)], offset positive = right of travel. Returns {net: pts}."""
    res = {}
    for net, d in lanes:
        p = offset_path(centre, d)
        poly(net, layer, p)
        res[net] = p
    return res


# ------------------------------------------------------------------ distances
def seg_pt(ax, ay, bx, by, px, py):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0 if l2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(ax + t * dx - px, ay + t * dy - py)


def seg_seg(a, b, c, d):
    # 2D segment distance (0 if they intersect)
    def ccw(p, q, r):
        return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = ccw(c, d, a), ccw(c, d, b), ccw(a, b, c), ccw(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 * d2 != 0 and d3 * d4 != 0:
        return 0.0
    return min(seg_pt(*c, *d, *a), seg_pt(*c, *d, *b), seg_pt(*a, *b, *c), seg_pt(*a, *b, *d))


def fan(xs_from, xs_to, start, axis="y", sign=1, minc=0.35, step=0.05, lead=0.0):
    """Move parallel lines from positions xs_from to xs_to (same order) with 45 deg jogs.
    The lines run along `axis` ('y' = vertical lines whose x changes; 'x' = horizontal lines
    whose y changes), travelling in direction `sign` from coordinate `start`.
    Returns (paths, end) where paths[i] = list of (along, across) points and end = the
    along-coordinate where every line has finished. Schedules jog starts greedily so that
    any two lines keep >= minc centre distance."""
    n = len(xs_from)
    still = [i for i in range(n) if abs(xs_to[i] - xs_from[i]) < 1e-9]
    up = sorted([i for i in range(n) if xs_to[i] - xs_from[i] >= 1e-9], key=lambda i: -xs_from[i])
    dn = sorted([i for i in range(n) if xs_to[i] - xs_from[i] <= -1e-9], key=lambda i: xs_from[i])
    order = still + up + dn
    starts = {}
    paths = {}

    def path(i, s):
        a0 = start
        d = xs_to[i] - xs_from[i]
        if abs(d) < 1e-9:
            return [(a0, xs_from[i]), (a0 + sign * 1e3, xs_from[i])]
        return [(a0, xs_from[i]), (s, xs_from[i]), (s + sign * abs(d), xs_to[i]), (s + sign * 1e3, xs_to[i])]

    def segs(p):
        return list(zip(p, p[1:]))

    for i in order:
        s = start + sign * lead
        while True:
            p = path(i, s)
            ok = True
            for j, q in paths.items():
                for a, b in segs(p):
                    for c, d in segs(q):
                        if seg_seg(a, b, c, d) < minc - 1e-6:
                            ok = False; break
                    if not ok: break
                if not ok: break
            if ok:
                break
            s += sign * step
            if abs(s - start) > 60:
                raise SystemExit("fan failed")
        starts[i] = s
        paths[i] = p
    end = max((starts[i] + sign * abs(xs_to[i] - xs_from[i])) * sign for i in range(n)) * sign
    out = []
    for i in range(n):
        p = paths[i]
        q = [pt for pt in p if (pt[0] - end) * sign <= 1e-9] + [(end, xs_to[i])]
        out.append(q)
    return out, end


def to_xy(path, axis):
    return [(b, a) for a, b in path] if axis == "y" else [(a, b) for a, b in path]


PADNETS = {}


def dump(fn):
    json.dump({"tracks": T, "vias": V, "padnets": PADNETS}, open(fn, "w"))
    print("tracks", len(T), "vias", len(V))
