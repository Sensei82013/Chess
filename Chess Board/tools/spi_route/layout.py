"""SPI bus on Tile A1-D4: everything except the U3/U4 room (R2) and B4's room (R1)."""
from geom import *
import readers as R
import vtrunk
import ab as AB

S4 = ["MISO", "MOSI", "RD_RESET", "SCLK"]
# b/c trunk below U4, west -> east (needs the decoder remap: see remap in notes)
BC = ["MISO", "MOSI", "RD_RESET", "SCLK", "EXP_CS", "BSS_B1", "BSS_B2", "BSS_A4", "BSS_A3", "BSS_A2",
      "BSS_A1", "BSS_D4", "BSS_D3", "BSS_D2", "RD_CS_N", "TILE_EN_N", "BSS_D1", "BSS_C4", "BSS_C3",
      "BSS_C2", "BSS_C1"]
NECK_Y = 137.0          # start of this module (inside the 145 neck)


def chamfer_L(x, y_turn, x_end, c=1.0, down=True):
    """Vertical line at x going south, 45 deg corner, horizontal at y_turn to x_end."""
    s = 1 if x_end > x else -1
    return [(x, y_turn - c), (x + s * c, y_turn), (x_end, y_turn)]


def bc_lower():
    """b/c trunk from the 145 neck down to the border room. Returns paths {net: pts}."""
    dense = {n: 140.5 + 0.35 * i for i, n in enumerate(BC)}
    # R3 (B2's room): lines 0..7 to TAP, line 7 fixed
    r3 = dict(dense)
    x7 = dense[BC[7]]
    for i in range(8):
        r3[BC[i]] = x7 - (7 - i) * TAP
    rest = [n for n in BC if n != "BSS_B2"]
    neck2 = {n: 140.675 + 0.35 * j for j, n in enumerate(rest)}
    border = {n: 137.825 + TAP * j for j, n in enumerate(rest)}
    st = [(NECK_Y, dense), (155.0, r3), (177.6, {n: r3[n] for n in rest}), (178.0, neck2), (204.0, border)]
    # stations: line B2 stops after the R3 station (its via is in the tap band)
    paths = vtrunk.run(BC, [(NECK_Y, dense), (155.0, r3)])
    # continue all but B2 from the r3 positions
    p2 = vtrunk.run(rest, [(177.6, {n: r3[n] for n in rest}), (178.0, neck2), (204.0, border)])
    for n in rest:
        paths[n] = paths[n] + p2[n]
    # B2 tap in R3
    for n, y in R.lanes(1, 2).items():
        x = (r3 if n != "BSS_B2" else r3)[n]
        poly(n, "B", [(R.PORT_X + 50, y), (x, y)])
        via(n, x, y)
    paths["BSS_B2"].append((r3["BSS_B2"], 172.95))
    return paths, border


def border_junction(paths, border):
    """B1 taps, the S4 T-split (west copy, c/d copy, east copy), EXP_CS/RD_CS_N hops, the
    turns into the west segment (to a/b) and the east segment (to c/d and the east edge)."""
    L = R.lanes(1, 3)                         # B1 lanes: RD_RESET 222.3, BSS_B1 222.95, MOSI 223.6, SCLK 224.25, MISO 224.9
    port = R.PORT_X + 50
    LY = dict(L); LY["EXP_CS"] = 225.55; LY["RD_CS_N"] = 226.2
    VX = {"RD_CS_N": 151.0, "EXP_CS": 151.65, "MISO": 152.3, "SCLK": 152.95, "MOSI": 153.6, "RD_RESET": 154.25}
    WX = {"RD_RESET": 130.2, "MOSI": 130.85, "SCLK": 131.5, "MISO": 132.15}       # west-copy vias
    # east segment lanes, north -> south
    E0 = 228.0
    EAST = ["BSS_C1", "BSS_C2", "BSS_C3", "BSS_C4", "MISO@cd", "SCLK@cd", "MOSI@cd", "RD_RESET@cd",
            "BSS_D1", "TILE_EN_N", "BSS_D2", "BSS_D3", "BSS_D4",
            "RD_RESET@e", "EXP_CS@e", "SCLK@e", "MISO@e", "MOSI@e", "RD_CS_N@e"]
    EY = {n: E0 + i * TAP for i, n in enumerate(EAST)}
    # west segment lanes, north -> south (must match AB offsets around y 231.0)
    WEST = ["RD_RESET", "MOSI", "SCLK", "MISO", "BSS_A4", "BSS_A3", "BSS_A2", "BSS_A1"]
    WY = {n: 231.0 - 2.275 + i * TAP for i, n in enumerate(WEST)}
    XJ = 125.0                                 # where the west segment joins the a/b bundle

    # BC lines: end at vias / turn
    for n in S4:
        y = LY[n]
        paths[n] = vtrunk.extend_to(paths[n], y); via(n, border[n], y)
    for n in ("EXP_CS", "BSS_B1", "RD_CS_N"):
        y = LY[n] if n != "BSS_B1" else L["BSS_B1"]
        paths[n] = vtrunk.extend_to(paths[n], y); via(n, border[n], y)
    for n in ("BSS_A4", "BSS_A3", "BSS_A2", "BSS_A1"):
        paths[n] = paths[n] + chamfer_L(border[n], WY[n], XJ)
    for n in ("BSS_C1", "BSS_C2", "BSS_C3", "BSS_C4", "BSS_D1", "TILE_EN_N", "BSS_D2", "BSS_D3", "BSS_D4"):
        paths[n] = paths[n] + chamfer_L(border[n], EY[n], 158.0)
    for n, pts in paths.items():
        poly(n, "F", pts)

    # B1 lanes (B.Cu): port -> east, through the BC vias, to the verticals, down to the east-copy vias
    for n in S4:
        y = LY[n]
        poly(n, "B", [(port, y), (VX[n] - 1.0, y), (VX[n], y + 1.0), (VX[n], EY[n + "@e"])])
        via(n, WX[n], y)
        via(n, VX[n], EY[n + "@cd"]); via(n, VX[n], EY[n + "@e"])
    poly("BSS_B1", "B", [(port, L["BSS_B1"]), (border["BSS_B1"], L["BSS_B1"])])
    for n in ("EXP_CS", "RD_CS_N"):
        y = LY[n]
        poly(n, "B", [(border[n], y), (VX[n] - 1.0, y), (VX[n], y + 1.0), (VX[n], EY[n + "@e"])])
        via(n, VX[n], EY[n + "@e"])
    # west copy: F from the west vias down, west along the west segment
    for n in S4:
        poly(n, "F", [(WX[n], LY[n])] + chamfer_L(WX[n], WY[n], XJ))
    # east segment starts (F) from the vertical vias
    east = {}
    for n in EAST:
        if "@" in n:
            base = n.split("@")[0]
            east[n] = [(VX[base], EY[n]), (158.0, EY[n])]
    for n in ("BSS_C1", "BSS_C2", "BSS_C3", "BSS_C4", "BSS_D1", "TILE_EN_N", "BSS_D2", "BSS_D3", "BSS_D4"):
        east[n] = [(158.0, EY[n])]
    return east, EAST, EY


if __name__ == "__main__":
    for c in range(4):
        for k in range(4):
            if c == 0:
                continue
            R.escape(c, k)
    p, border = bc_lower()
    east, EAST, EY = border_junction(p, border)
    AB.build(x_start=125.0)
    for n, pts in east.items():
        poly(n.split("@")[0], "F", pts)
    import checks
    bad, slots = checks.check(T, V)
    print("keep-out problems:", len(bad)); [print(" ", b) for b in bad[:20]]
    print("slot crossings:", len(slots), sorted(set((s[1], s[2][1]) for s in slots)))
    dump("route_l1.json")
