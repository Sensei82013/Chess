"""Whole SPI bus for Tile A1-D4 -> route_all.json"""
from geom import *
import readers as R, vtrunk, ab as AB, layout as LY, east as E, u5 as U5, r2 as R2, checks

BC_BORDER = [n for n in LY.BC if n != "BSS_B2"]
EG = ["RD_CS_N", "TILE_EN_N", "BSS_D1", "BSS_C4", "BSS_C3", "BSS_C2", "BSS_C1"]
VG = ["BSS_B1", "BSS_A4", "BSS_A3", "BSS_A2", "BSS_A1", "BSS_D4", "BSS_D3", "BSS_D2"]


def bc_lower_new(P, viax, viay, evia):
    """F lines of the b/c trunk from R2/R3 down to the border room."""
    paths = {}
    # S5 (S4 + EXP_CS) from the R3 split point south: their R2/R3 parts were drawn by r2 (north of Y_SPLIT)
    s5x = {n: AB.x_at_y(P[n], R2.Y_SPLIT) for n in R2.S5}
    # draw S5 from Y_SPLIT north to where r2 stopped drawing them? r2 drew S4 from the north end only
    # down to... (r2 cut_at_y keeps the part from the R3 end up to the R1 taps), so nothing to add here.
    # east group: vias -> F neck -> R3 -> Y_SPLIT
    neckE = {n: 144.65 + 0.35 * j for j, n in enumerate(EG)}
    r3E = {n: 147.2 + 0.35 * j for j, n in enumerate(EG)}
    ystart = 126.6
    pe = vtrunk.run(EG, [(ystart, {n: evia[n][0] for n in EG}), (126.8, neckE), (154.0, r3E)], sign=1)
    for n in EG:
        paths[n] = [evia[n]] + pe[n]
        paths[n] = vtrunk.extend_to(paths[n], R2.Y_SPLIT)
    # via group: from the R3 vias south to Y_SPLIT
    for n in VG:
        paths[n] = [(viax[n], viay[n]), (viax[n], R2.Y_SPLIT)]
    for n in R2.S5:
        paths[n] = [(s5x[n], R2.Y_SPLIT)]
    pos = {n: paths[n][-1][0] for n in BC_BORDER}
    neck2 = {n: 140.675 + 0.35 * j for j, n in enumerate(BC_BORDER)}
    border = {n: 137.825 + TAP * j for j, n in enumerate(BC_BORDER)}
    p2 = vtrunk.run(BC_BORDER, [(R2.Y_SPLIT, pos), (177.6, neck2), (204.0, border)], sign=1)
    for n in BC_BORDER:
        paths[n] = paths[n] + p2[n][1:]
    return paths, border


def main():
    for c in range(1, 4):
        for k in range(4):
            R.escape(c, k)
    PADNETS["U4"] = dict(R2.REMAP)
    P, viax, viay, evia = R2.build()
    paths, border = bc_lower_new(P, viax, viay, evia)
    eastseg, EAST, EY = LY.border_junction(paths, border)
    AB.build(x_start=125.0, escapes=True)
    E.cd_branch(eastseg, EY)
    south, y1, endx = E.south_run(eastseg, EY)
    ep, after3, flat3 = E.e_strip(south, y1)
    ep = U5.u5_area(ep, after3, flat3)
    for n, pts in ep.items():
        poly(n.split("@")[0], "F", pts)
    bad, slots = checks.check(T, V)
    print("keep-out problems:", len(bad)); [print(" ", b) for b in bad[:20]]
    print("slot crossings (track segments):", len(slots), sorted(set((s[1], s[2][1]) for s in slots)))
    dump("route_all.json")


if __name__ == "__main__":
    main()
