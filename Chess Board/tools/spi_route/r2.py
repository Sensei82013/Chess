"""Centre of the tile: U3/U4 room (R2), B3 and B4 taps, U4's chip selects down to B2's room (R3)."""
from geom import *
import readers as R
import vtrunk
import ab as AB

# decoder remap on this tile: U4 pin -> net (outputs Y0..Y15 on pins 1..11, 13..17)
REMAP = {"1": "BSS_D2", "2": "BSS_B4", "3": "BSS_D3", "4": "BSS_D4", "5": "BSS_A1", "6": "BSS_B3",
         "7": "BSS_A2", "8": "BSS_A3", "9": "BSS_A4", "10": "BSS_B1", "11": "BSS_B2",
         "13": "BSS_C1", "14": "BSS_C2", "15": "BSS_C3", "16": "BSS_C4", "17": "BSS_D1"}
U4W = lambda n: 129.175 - 0.65 * (n - 1)          # U4 west row pin y (pins 1..12), pad tip x 140.4, inner 141.875
U4E = lambda n: 122.025 + 0.65 * (n - 13)         # U4 east row pin y (pins 13..24), tip 147.6, inner 146.125
U3W = lambda n: 117.625 - 0.65 * (n - 1)          # U3 west row (pins 1..14), tip 139.55, inner 141.45
U3E = lambda n: 109.175 + 0.65 * (n - 15)         # U3 east row (pins 15..28), tip 148.45, inner 146.55

S5 = ["MISO", "MOSI", "RD_RESET", "SCLK", "EXP_CS"]   # west -> east, offsets -1.3..+1.3
B_GROUP_OLD = ["BSS_B2", "BSS_B1", "BSS_A4", "BSS_A3", "BSS_A2", "BSS_A1", "BSS_D4", "BSS_D3", "BSS_D2",
           "RD_CS_N", "TILE_EN_N", "BSS_D1", "BSS_C4", "BSS_C3", "BSS_C2", "BSS_C1"]
VIA_X0 = 142.0                                        # R3 via row (15 lines after B2)
Y_SPLIT = 176.0                                       # S5 continue south of here in layout.bc_lower


def s5_paths():
    cen = [(139.1, Y_SPLIT), (139.1, 157.4), (142.7, 153.8), (142.7, 136.562), (132.3, 126.162),
           (132.3, 120.0), (136.6, 115.7), (136.6, 109.2), (141.9, 103.9), (141.9, 71.0)]
    out = {}
    for i, n in enumerate(S5):
        out[n] = offset_path(cen, (i - 2) * TAP)        # travelling north: right = east
    return out


def build():
    PADNETS['U4'] = dict(REMAP)
    P = s5_paths()
    # sanity: positions in the lobe and at U3
    # ---- R3: B2 taps (S4 vias), B2 itself on B.Cu
    r3x = {n: AB.x_at_y(P[n], 174.0) for n in S5}
    for n, y in R.lanes(1, 2).items():
        if n == "BSS_B2":
            continue
        poly(n, "B", [(R.PORT_X + 50, y), (r3x[n], y)]); via(n, r3x[n], y)
    # ---- R2 lobe: B3 taps
    for n, y in R.lanes(1, 1).items():
        if n == "BSS_B3":
            continue
        x = AB.x_at_y(P[n], y)
        poly(n, "B", [(R.PORT_X + 50, y), (x, y)]); via(n, x, y)
    # B3's chip select: lobe via (134.25, 122.95) -> F -> via under U4 -> B -> U4 pin 6
    poly("BSS_B3", "B", [(R.PORT_X + 50, 122.95), (134.25, 122.95)]); via("BSS_B3", 134.25, 122.95)
    poly("BSS_B3", "F", [(134.25, 122.95), (139.4, 122.95), (142.4, 125.95), (142.4, 125.925)])
    via("BSS_B3", 142.4, 125.925)
    poly("BSS_B3", "B", [(141.137, U4W(6)), (142.4, U4W(6))])
    # ---- U3 taps
    yS, yE = U3W(12), U3W(11)                       # SCLK 110.475, EXP_CS 111.125
    for n, pin in (("MISO", 14), ("MOSI", 13)):
        y = U3W(pin); x = AB.x_at_y(P[n], y)
        poly(n, "B", [(140.5, y), (x, y)]); via(n, x, y)
    via("SCLK", 143.05, yS); poly("SCLK", "B", [(140.5, yS), (143.05, yS)])
    poly("SCLK", "F", [(143.05, yS), (AB.x_at_y(P["SCLK"], yS), yS)])
    via("EXP_CS", 142.4, yE); poly("EXP_CS", "B", [(140.5, yE), (142.4, yE)])
    xe = AB.x_at_y(P["EXP_CS"], yE)
    P["EXP_CS"] = AB.cut_at_y(P["EXP_CS"], yE) + [(142.4, yE)]
    # RD_RESET: U3 pin 1 <-> R15 pad 1 (B, west of U3), R15 -> via on the RD_RESET line
    poly("RD_RESET", "B", [(140.5, U3W(1)), (138.8, U3W(1)), (138.8, 111.51), (137.8, 111.51)])
    xr = AB.x_at_y(P["RD_RESET"], 112.45)
    poly("RD_RESET", "B", [(137.8, 111.51), (xr + 0.26, 112.45), (xr, 112.45)]); via("RD_RESET", xr, 112.45)
    # TILE_EN_N under the bodies: U4 pin 18 inner -> north -> U3 pin 25; branch to R4 pad 1
    yT = U4E(18)
    poly("TILE_EN_N", "B", [(146.863, yT), (144.6, yT), (144.6, 116.2), (145.125, U3E(25)), (147.5, U3E(25))])
    poly("TILE_EN_N", "B", [(144.6, 118.4), (137.8, 118.4), (137.8, 117.51)])
    # ---- B4: via under U4 -> F north -> north neck -> R1 taps
    poly("BSS_B4", "B", [(141.137, U4W(2)), (143.0, U4W(2))]); via("BSS_B4", 143.0, U4W(2))
    b4 = [(143.0, U4W(2)), (143.0, 120.9), (143.7, 120.2), (143.7, 104.5), (143.2, 104.0), (143.2, 71.0)]
    P["BSS_B4"] = b4
    # R1 taps (B4): all five lines end here
    stops = {}
    for n, y in R.lanes(1, 0).items():
        x = AB.x_at_y(P[n], y)
        poly(n, "B", [(R.PORT_X + 50, y), (x, y)]); via(n, x, y)
        stops[n] = y
    for n in ("MISO", "MOSI", "RD_RESET", "SCLK", "BSS_B4"):
        pts = P[n]
        if n == "BSS_B4":
            pts = [p for p in pts if p[1] >= stops[n]] + [(143.2, stops[n])]
        else:
            pts = AB.cut_at_y(pts, stops[n])
        poly(n, "F", pts)
    poly("EXP_CS", "F", P["EXP_CS"])
    # ---- U4 west-row chip selects: B.Cu west then south, through the B neck into R3
    west_pins = [11, 10, 9, 8, 7, 5, 4, 3, 1]
    WG = [REMAP[str(p)] for p in west_pins]            # B2 B1 A4 A3 A2 A1 D4 D3 D2
    start = {}
    for j, pin in enumerate(west_pins):
        y = U4W(pin); xv = 137.3 + 0.35 * j
        start[WG[j]] = [(141.137, y), (xv + 0.5, y), (xv, y + 0.5)]
    pos0 = {n: start[n][-1][0] for n in WG}
    neck = {n: 141.375 + 0.35 * j for j, n in enumerate(WG)}
    rest = WG[1:]
    viax = {n: VIA_X0 + TAP * j for j, n in enumerate(rest)}
    viay = {n: (157.6 if j % 2 == 0 else 158.4) for j, n in enumerate(rest)}
    tapx = dict(viax); tapx["BSS_B2"] = neck["BSS_B2"]
    paths = vtrunk.run(WG, [(130.0, pos0), (130.0, neck), (153.0, tapx)], sign=1)
    for n in WG:
        pts = start[n] + paths[n]
        if n == "BSS_B2":
            poly(n, "B", vtrunk.extend_to(pts, 172.95))
            poly(n, "B", [(R.PORT_X + 50, 172.95), (neck[n], 172.95)])
        else:
            poly(n, "B", vtrunk.extend_to(pts, viay[n])); via(n, viax[n], viay[n])
    # ---- east row: vias just east of U4 (C11 sits at x 148.9-149.5, y 124.8-126.4), F.Cu south
    EG = ["RD_CS_N", "TILE_EN_N", "BSS_D1", "BSS_C4", "BSS_C3", "BSS_C2", "BSS_C1"]
    evia = {}
    # pins 17-19 (D1, TILE_EN_N, RD_CS_N): vias under U4's body (TILE's B stub is drawn above)
    poly("RD_CS_N", "B", [(146.863, U4E(19)), (143.9, U4E(19))]); evia["RD_CS_N"] = (143.9, U4E(19))
    evia["TILE_EN_N"] = (144.6, U4E(18))
    poly("BSS_D1", "B", [(146.863, U4E(17)), (145.3, U4E(17))]); evia["BSS_D1"] = (145.3, U4E(17))
    for j, (pin, n) in enumerate(((16, "BSS_C4"), (15, "BSS_C3"), (14, "BSS_C2"), (13, "BSS_C1"))):
        x = 150.85 + TAP * j
        poly(n, "B", [(146.863, U4E(pin)), (x, U4E(pin))]); evia[n] = (x, U4E(pin))
    for n in EG:
        via(n, *evia[n])
    return P, viax, viay, evia


if __name__ == "__main__":
    for k in range(4):
        R.escape(1, k)
    build()
    import checks
    bad, slots = checks.check(T, V)
    print("keep-out problems:", len(bad)); [print(" ", b) for b in bad[:20]]
    print("slot crossings:", len(slots), sorted(set((s[1], s[2][1]) for s in slots)))
    dump("route_r2.json")
