"""c/d branch, south-border run under the c/d hole, east-edge run with the D taps, U5 hookup."""
from geom import *
import readers as R
import vtrunk
import ab as AB

CD_ORDER = ["BSS_C1", "BSS_C2", "BSS_C3", "BSS_C4", "MISO", "SCLK", "MOSI", "RD_RESET"]   # west -> east
E_ORDER = ["BSS_D1", "TILE_EN_N", "BSS_D2", "BSS_D3", "BSS_D4", "RD_RESET", "EXP_CS", "SCLK", "MISO", "MOSI", "RD_CS_N"]


def cd_branch(east, EY):
    """Lanes 0..7 of the east segment turn north into the c/d trunk; taps C1..C4."""
    lanes = {"BSS_C1": "BSS_C1", "BSS_C2": "BSS_C2", "BSS_C3": "BSS_C3", "BSS_C4": "BSS_C4",
             "MISO": "MISO@cd", "SCLK": "SCLK@cd", "MOSI": "MOSI@cd", "RD_RESET": "RD_RESET@cd"}
    yc = sum(EY[lanes[n]] for n in CD_ORDER) / 8
    xc = 180.3 + 3.5 * TAP          # centre of the vertical part
    cen = [(158.0, yc), (xc, yc), (xc, 214.0), (194.0, 214.0 - (194.0 - xc)), (194.0, 71.0)]
    paths = {}
    for i, n in enumerate(CD_ORDER):
        d = (i - 3.5) * TAP
        # going east, right = south; C1 is the northmost lane -> most negative offset
        paths[n] = offset_path(cen, d)
    stop = {}
    for k in (3, 2, 1, 0):
        s = AB.tap(2, k, paths)
        stop[f"BSS_C{4 - k}"] = s[f"BSS_C{4 - k}"]
        if k == 0:
            for n in ("MISO", "SCLK", "MOSI", "RD_RESET"):
                stop[n] = s[n]
    for n in CD_ORDER:
        pts = AB.cut_at_y(paths[n], stop[n])
        poly(n, "F", east[lanes[n]] + pts[1:])


def south_run(east, EY):
    """Lanes 8..18 contract to DENSE and pass under the c/d hole to the SE corner."""
    names = ["BSS_D1", "TILE_EN_N", "BSS_D2", "BSS_D3", "BSS_D4",
             "RD_RESET@e", "EXP_CS@e", "SCLK@e", "MISO@e", "MOSI@e", "RD_CS_N@e"]
    y0 = [EY[n] for n in names]
    y1 = [239.35 + 0.35 * m for m in range(len(names))]
    pp, endx = fan(y0, y1, 159.0, axis="x", sign=1, minc=0.35)
    out = {}
    for n, p in zip(names, pp):
        out[n] = east[n] + to_xy(p, "x")[1:]
    return out, y1, endx


def e_strip(south, y1):
    """SE corner -> north along the east edge, fanning out in the D rooms, dense at the flats."""
    names = ["BSS_D1", "TILE_EN_N", "BSS_D2", "BSS_D3", "BSS_D4",
             "RD_RESET@e", "EXP_CS@e", "SCLK@e", "MISO@e", "MOSI@e", "RD_CS_N@e"]
    net = lambda n: n.split("@")[0]
    # corner: east at y1[m] -> north at xs[m]; lane 0 (north) is the inner lane -> westmost
    xs = [239.75 - 0.35 * 0 + 0.35 * m for m in range(len(names))]
    # bundle corner via offsets: centreline east then north
    ycen = sum(y1) / len(y1)
    xcen = sum(xs) / len(xs)
    cen = [(200.0, ycen), (xcen, ycen), (xcen, 230.0)]
    paths = {}
    for m, n in enumerate(names):
        d = y1[m] - ycen          # going east: right = south = +y
        p = offset_path(cen, d)
        paths[n] = south[n] + p[1:]
    # x after the corner (going north, right = east): x = xcen - d ? check
    xa = {n: paths[n][-1][0] for n in names}
    # D1 room: TAP
    tap1 = {n: 236.45 + TAP * m for m, n in enumerate(names)}
    tap1["RD_CS_N@e"] = 236.45 + TAP * 9 + TAP
    after1 = names[1:]
    flat1 = {n: 240.2 + 0.35 * m for m, n in enumerate(after1)}
    tap2 = {n: 237.0 + TAP * m for m, n in enumerate(after1)}
    after2 = [n for n in after1 if n != "BSS_D2"]
    flat2 = {n: 240.2 + 0.35 * m for m, n in enumerate(after2)}
    tap3 = {n: 237.65 + TAP * m for m, n in enumerate(after2)}
    after3 = [n for n in after2 if n != "BSS_D3"]
    flat3 = {n: 240.2 + 0.35 * m for m, n in enumerate(after3)}
    st = [(230.0, xa), (229.5, tap1)]
    p1 = vtrunk.run(names, st, sign=-1)
    for n in names:
        paths[n] = paths[n] + p1[n][1:]
    # D1 taps
    L = R.lanes(3, 3)
    for ln, y in L.items():
        key = ln if ln.startswith("BSS") else ln + "@e"
        x = tap1[key]
        poly(ln, "B", [(R.PORT_X + 150, y), (x, y)]); via(ln, x, y)
    paths["BSS_D1"] = vtrunk.extend_to(paths["BSS_D1"], L["BSS_D1"])
    p2 = vtrunk.run(after1, [(221.5, tap1), (212.0, flat1), (186.0, tap2)], sign=-1)
    for n in after1:
        paths[n] = vtrunk.extend_to(paths[n], 221.5) + p2[n][1:]
    L = R.lanes(3, 2)
    for ln, y in L.items():
        key = ln if ln.startswith("BSS") else ln + "@e"
        x = tap2[key]
        poly(ln, "B", [(R.PORT_X + 150, y), (x, y)]); via(ln, x, y)
    paths["BSS_D2"] = vtrunk.extend_to(paths["BSS_D2"], L["BSS_D2"])
    p3 = vtrunk.run(after2, [(171.5, tap2), (162.0, flat2), (136.0, tap3)], sign=-1)
    for n in after2:
        paths[n] = vtrunk.extend_to(paths[n], 171.5) + p3[n][1:]
    L = R.lanes(3, 1)
    for ln, y in L.items():
        key = ln if ln.startswith("BSS") else ln + "@e"
        x = tap3[key]
        poly(ln, "B", [(R.PORT_X + 150, y), (x, y)]); via(ln, x, y)
    paths["BSS_D3"] = vtrunk.extend_to(paths["BSS_D3"], L["BSS_D3"])
    p4 = vtrunk.run(after3, [(121.5, tap3), (112.0, flat3)], sign=-1)
    for n in after3:
        paths[n] = vtrunk.extend_to(paths[n], 121.5) + p4[n][1:]
        paths[n] = vtrunk.extend_to(paths[n], 87.0)
    return paths, after3, flat3


if __name__ == "__main__":
    import layout
    for c in range(1, 4):
        for k in range(4):
            R.escape(c, k)
    p, border = layout.bc_lower()
    east, EAST, EY = layout.border_junction(p, border)
    AB.build(x_start=125.0, escapes=True)
    cd_branch(east, EY)
    south, y1, endx = south_run(east, EY)
    print("south run contraction ends at x", round(endx, 2))
    ep, after3, flat3 = e_strip(south, y1)
    for n, pts in ep.items():
        poly(n.split("@")[0], "F", pts)
    import checks
    bad, slots = checks.check(T, V)
    print("keep-out problems:", len(bad)); [print(" ", b) for b in bad[:20]]
    print("slot crossings:", len(slots), sorted(set((s[1], s[2][1]) for s in slots)))
    dump("route_l2.json")
