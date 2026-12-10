"""a/b-file trunk: F.Cu, from the backbone corner up to A4, with the A-reader taps."""
from geom import *
import readers as R

AB_ORDER = ["BSS_A1", "BSS_A2", "BSS_A3", "BSS_A4", "MISO", "SCLK", "MOSI", "RD_RESET"]   # west -> east


def offsets(order, pitch=TAP):
    n = len(order)
    return [(net, (i - (n - 1) / 2) * pitch) for i, net in enumerate(order)]


def ab_trunk(x_start, y_w, xc_low=101.9, xc_st=94.0, y_jog=214.0):
    """Centreline from (x_start, y_w) west, north at xc_low, 45 deg jog to xc_st, north to the top."""
    cen = [(x_start, y_w), (xc_low, y_w), (xc_low, y_jog), (xc_st, y_jog - (xc_low - xc_st)), (xc_st, 71.0)]
    lanes = offsets(AB_ORDER)
    paths = {net: offset_path(cen, d) for net, d in lanes}
    return paths


def cut_at_y(pts, y_stop):
    """Follow pts (ending northward) and stop where the vertical part reaches y_stop."""
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        if a[0] == b[0] and min(a[1], b[1]) <= y_stop <= max(a[1], b[1]) and abs(a[1] - y_stop) > 1e-9:
            out.append((a[0], y_stop)); return out
        out.append(b)
    raise SystemExit(f"cut_at_y: {y_stop} not on path")


def x_at_y(pts, y):
    for a, b in zip(pts, pts[1:]):
        if min(a[1], b[1]) - 1e-9 <= y <= max(a[1], b[1]) + 1e-9 and a[1] != b[1]:
            t = (y - a[1]) / (b[1] - a[1]); return a[0] + t * (b[0] - a[0])
    raise SystemExit(f"x_at_y {y}")


def tap(c, k, paths, last=False):
    """Lanes of reader (c, k) east to vias on the trunk lines. Returns {net: via y}."""
    L = R.lanes(c, k)
    stops = {}
    for net, y in L.items():
        x = x_at_y(paths[net], y)
        poly(net, "B", [(R.PORT_X + 50 * c, y), (x, y)])
        via(net, x, y)
        stops[net] = y
    return stops


def build(x_start=112.0, y_w=231.0, escapes=True):
    paths = ab_trunk(x_start, y_w)
    stop = {}
    for k in (3, 2, 1, 0):                        # A1 .. A4
        if escapes: R.escape(0, k)
        s = tap(0, k, paths)
        stop[f"BSS_A{4 - k}"] = s[f"BSS_A{4 - k}"]
        if k == 0:
            for n in ("MISO", "SCLK", "MOSI", "RD_RESET"):
                stop[n] = s[n]
    for net, pts in paths.items():
        poly(net, "F", cut_at_y(pts, stop[net]))
    return paths


if __name__ == "__main__":
    build()
    import checks
    bad, slots = checks.check(T, V)
    print("keep-out problems:", len(bad)); [print(" ", b) for b in bad[:20]]
    print("slot crossings:", len(slots), sorted(set((s[1], s[2][1]) for s in slots)))
    dump("route_ab.json")
