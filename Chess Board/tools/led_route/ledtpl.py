"""LED port templates (A1-D4 page mm). A port is the fixed stub from an LED pad to where the router takes over."""
import math, json, ledgeo as G
C = 20.55            # outward exit / entry line: u+v (exit) or u-v (entry) for a standard LED
CH = 0.54
UL2 = 21.83          # inner lane (through-runs), 0.23 from the outer slits
A2 = 21.45 * math.sqrt(2)   # straight-side lane apothem 21.45, as a frame offset: vertex at v = +-(A2 - lane)
T_OUT = 0.6          # how far the fixed exit / entry line runs before the router takes over
T_SIDE = 0.6
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
def led_info(dump):
    out = {}
    for p in dump["pads"]:
        r = p["ref"]
        if not (r[0] == "D" and r[1:].isdigit() and len(r) >= 4): continue
        f, g = G.frame(r); pts = [q for o in p["poly"] for q in o]
        c = (sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)); out.setdefault(r, []).append(f(*c))
    res = {}
    for r, L in out.items():
        uP = sum(a[0] for a in L) / len(L) - 0.018            # the L-shaped pads pull the centroid out 0.018
        o = sum(a[1] for a in L) / len(L) - sum(G.PV.values()) / 4
        res[r] = (round(uP, 4), round(o, 4))
    return res
def pdir(ref, du, dv):
    k = int(ref[-2:]); sx, sy = G.K[k]; c = 1 / math.sqrt(2); e = (sx * c, sy * c); nv = (-e[1], e[0])
    x, y = du * e[0] + dv * nv[0], du * e[1] + dv * nv[1]; n = math.hypot(x, y); x, y = x / n, y / n
    return min(range(8), key=lambda i: (DIRS[i][0] / math.hypot(*DIRS[i]) - x) ** 2 + (DIRS[i][1] / math.hypot(*DIRS[i]) - y) ** 2)
def port(ref, kind, info):
    """-> {"B": [frame pts from the pad], "via": bool, "term": (x, y, layer, dir), "dout": bool}"""
    uP, o = info[ref]; dU = uP - G.UP; ULl = uP - 0.91; UVl = uP - 1.111
    g = G.frame(ref)[1]
    kind, _, ap = kind.partition(":")
    AA = float(ap) * math.sqrt(2) if ap else A2            # side-lane apothem (niche sides run closer to the coil)
    if kind == "exit":
        cc = C + o + dU
        pts = [(uP, -0.575 + o), (ULl + CH, -0.575 + o), (ULl, -0.575 - CH + o), (ULl, cc - ULl), (ULl + T_OUT, cc - ULl - T_OUT)]
    elif kind == "rev":
        pts = [(uP, -0.575 + o), (ULl + CH, -0.575 + o), (ULl, -0.575 + CH + o), (ULl, AA - ULl), (ULl - T_SIDE, AA - ULl + T_SIDE)]
    elif kind == "entry":
        cc = C + dU - o
        pts = [(uP, 1.575 + o), (uP, uP - cc), (uP + T_OUT, uP - cc + T_OUT)]
    elif kind == "lanem":
        pts = [(uP, 1.575 + o), (UL2 + 0.3, 1.575 + o), (UL2, 1.275 + o), (UL2, -(AA - UL2)), (UL2 - T_SIDE, -(AA - UL2) - T_SIDE)]
    elif kind == "lanep":
        pts = [(uP, 1.575 + o), (ULl, 1.575 + o + (uP - ULl)), (ULl, AA - ULl), (ULl - T_SIDE, AA - ULl + T_SIDE)]
    elif kind == "viaout":
        pts = [(uP, -0.575 + o), (UVl, -0.575 + o)]
    elif kind == "viain":
        pts = [(uP, 1.575 + o), (UVl, 1.575 + o)]
    elif kind == "viaend":                 # via just past the DIN pad's outer end (niche LEDs)
        pts = [(uP, 1.575 + o), (uP, 1.575 + o + 1.275)]
    else:
        raise ValueError(kind)
    page = [g(u, v) for u, v in pts]
    via = kind.startswith("via")
    a, b = pts[-2], pts[-1]
    d = pdir(ref, b[0] - a[0], b[1] - a[1])
    dout = kind in ("exit", "rev", "viaout")
    if not dout: d = (d + 4) % 8            # the router arrives travelling towards the pad
    return {"B": page, "via": via, "term": (page[-1][0], page[-1][1], "F" if via else "B", -1 if via else d)}
