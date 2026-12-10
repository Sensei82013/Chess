"""D4 room and U5: the east-edge run ends here."""
from geom import *
import readers as R
import vtrunk


def u5_area(paths, after3, flat3):
    """after3 at flat3 x (y 87.0, going north). West group taps D4 and runs to U5's west side,
    MOSI and RD_CS_N stay east of the user's LINK_MISO top-layer track."""
    west = ["TILE_EN_N", "BSS_D4", "RD_RESET@e", "EXP_CS@e", "SCLK@e", "MISO@e"]
    tgt = {n: 229.5 + TAP * m for m, n in enumerate(west)}
    tgt["MOSI@e"] = 239.5
    tgt["RD_CS_N@e"] = 240.2
    p = vtrunk.run(after3, [(87.0, flat3), (86.2, tgt)], sign=-1)
    for n in after3:
        paths[n] = vtrunk.extend_to(paths[n], 86.2) + p[n][1:]
    L = R.lanes(3, 0)      # D4: RD_RESET 72.3, BSS_D4 72.95, MOSI 73.6, SCLK 74.25, MISO 74.9
    port = R.PORT_X + 150
    # taps on lines in the D4 room
    for ln, key in (("RD_RESET", "RD_RESET@e"), ("BSS_D4", "BSS_D4"), ("SCLK", "SCLK@e"), ("MISO", "MISO@e")):
        x = tgt[key]; y = L[ln]
        poly(ln, "B", [(port, y), (x, y)]); via(ln, x, y)
    paths["RD_RESET@e"] = vtrunk.extend_to(paths["RD_RESET@e"], L["RD_RESET"])
    paths["BSS_D4"] = vtrunk.extend_to(paths["BSS_D4"], L["BSS_D4"])
    # D4 MOSI: B lane east past the SCLK/MISO vias, south, east under the bundle to a via on MOSI
    yM = 78.8
    xt = tgt["MISO@e"] + TAP
    poly("MOSI", "B", [(port, L["MOSI"]), (xt - 0.5, L["MOSI"]), (xt, L["MOSI"] + 0.5), (xt, yM - 0.5),
                       (xt + 0.5, yM), (tgt["MOSI@e"], yM)])
    via("MOSI", tgt["MOSI@e"], yM)
    # TILE_EN_N -> via (236.5, 68.95) -> B stub to U5 pin 13
    x = tgt["TILE_EN_N"]
    paths["TILE_EN_N"] = vtrunk.extend_to(paths["TILE_EN_N"], 69.95) + [(x + 1.0, 68.95), (236.5, 68.95)]
    via("TILE_EN_N", 236.5, 68.95)
    poly("TILE_EN_N", "B", [(236.7, 73.362), (236.7, 72.3), (236.5, 72.1), (236.5, 68.95)])
    # EXP_CS -> via (x, 70.2) <- B stub from the R9-R14 track
    x = tgt["EXP_CS@e"]
    paths["EXP_CS@e"] = vtrunk.extend_to(paths["EXP_CS@e"], 70.2)
    via("EXP_CS", x, 70.2)
    poly("EXP_CS", "B", [(x, 66.25), (x, 70.2)])
    # SCLK: tap via already at (x, 74.25); on to U5 pin 3 via (237.35, 69.15)
    x = tgt["SCLK@e"]
    paths["SCLK@e"] = vtrunk.extend_to(paths["SCLK@e"], 70.25) + [(x + 0.65, 69.6), (236.9, 69.6), (237.35, 69.15)]
    via("SCLK", 237.35, 69.15)
    poly("SCLK", "B", [(237.35, 67.638), (237.35, 69.15)])
    # MISO: on to U5 pin 12 via (237.35, 71.85)
    x = tgt["MISO@e"]
    paths["MISO@e"] = vtrunk.extend_to(paths["MISO@e"], 72.5) + [(x + 0.65, 71.85), (237.35, 71.85)]
    via("MISO", 237.35, 71.85)
    poly("MISO", "B", [(237.35, 73.362), (237.35, 71.85)])
    # MOSI: north on the east side to U5 pin 6 via (239.3, 69.2)
    paths["MOSI@e"] = vtrunk.extend_to(paths["MOSI@e"], 69.4) + [(239.3, 69.2)]
    via("MOSI", 239.3, 69.2)
    poly("MOSI", "B", [(239.3, 67.638), (239.3, 69.2)])
    # RD_CS_N: via (240.2, 75.6) <- B stub from U5 pin 8
    paths["RD_CS_N@e"] = vtrunk.extend_to(paths["RD_CS_N@e"], 75.6)
    via("RD_CS_N", 240.2, 75.6)
    poly("RD_CS_N", "B", [(239.95, 73.362), (239.95, 75.2), (240.2, 75.45), (240.2, 75.6)])
    return paths


if __name__ == "__main__":
    import layout, east, ab as AB
    for c in range(1, 4):
        for k in range(4):
            R.escape(c, k)
    p, border = layout.bc_lower()
    eastseg, EAST, EY = layout.border_junction(p, border)
    AB.build(x_start=125.0, escapes=True)
    east.cd_branch(eastseg, EY)
    south, y1, endx = east.south_run(eastseg, EY)
    ep, after3, flat3 = east.e_strip(south, y1)
    ep = u5_area(ep, after3, flat3)
    for n, pts in ep.items():
        poly(n.split("@")[0], "F", pts)
    import checks
    bad, slots = checks.check(T, V)
    print("keep-out problems:", len(bad)); [print(" ", b) for b in bad[:20]]
    print("slot crossings:", len(slots), sorted(set((s[1], s[2][1]) for s in slots)))
    dump("route_l3.json")
