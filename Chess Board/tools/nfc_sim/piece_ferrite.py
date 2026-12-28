"""What the ferrite sheet in a self-moving piece does to its two coils: it raises their inductance, couples them a little
better to the board and, if the sheet is lossy at 13.56 MHz, adds resistance. piece_link.py leaves it out; this adds it.

    python "Chess Board/tools/nfc_sim/piece_ferrite.py"          compares sheets, then tries capacitor values with the chosen one

Model: a round ferrite disc (its wheel and screw cut-outs ignored), magnetised in its own plane, with complex permeability;
solved with magnetic charge on rings. The tag coil is taken as circles of the same area. NOT measured, and the motors above
the sheet are still not in it (they pull the inductance back down, less so the thicker the ferrite)."""
import math, os, sys, time
import numpy as np
from scipy.special import ellipk, ellipe
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import piece_link as pl                                                # noqa: E402
import piece_geom as pg                                                # noqa: E402

MU0, W = 4e-7 * math.pi, 2 * math.pi * pl.F
R_FERR, ADH = 13.4, 0.05                                                 # mm: the disc, its adhesive
SHEETS = {"none": None,
          "Wurth 354004, 2 layers (150-90j, 0.2 mm)": (150 - 90j, 0.2),
          "Laird MHLL12060-200, 1 layer (130-5j, 0.1 mm)": (130 - 5j, 0.1),
          "Laird MHLL12060-000 (130-5j, 0.2 mm)": (130 - 5j, 0.2)}


def _hr(a, z, r):
    """radial H at (r, z) of a 1 A loop of radius a at z = 0; metres"""
    d = (a + r) ** 2 + z * z; m = 4 * a * r / d
    return z / (2 * math.pi * r * np.sqrt(d)) * (-ellipk(m) + (a * a + r * r + z * z) / ((a - r) ** 2 + z * z) * ellipe(m))


def delta(groups, mu, t, n=160):
    """groups: coils as lists of (radius, height below the ferrite's middle) in mm -> matrix of extra L (complex, H)"""
    R = R_FERR * 1e-3; dr = R / n; e = np.arange(1, n) * dr; c = (np.arange(n) + 0.5) * dr      # edges inside, ring centres
    s = 0.2235 * (dr + t * 1e-3)
    A, B = np.meshgrid(c, c); d = (A + B) ** 2 + s * s
    P = ellipk(4 * A * B / d) / (2 * math.pi ** 2 * np.sqrt(d))                                  # potential of a unit ring charge
    Q = np.zeros((n, n - 1))                                                                      # ring charge from u = M t at the edges
    for j, r in enumerate(e):
        Q[j, j] -= 2 * math.pi * r; Q[j + 1, j] += 2 * math.pi * r
    phi = P @ Q
    Hs = -(phi[1:] - phi[:-1]) / dr
    S = np.eye(n - 1) / ((mu - 1) * t * 1e-3) - Hs
    H = [sum(_hr(a * 1e-3, z * 1e-3, e) for a, z in g) for g in groups]
    U = [np.linalg.solve(S, h.astype(complex)) for h in H]
    return MU0 * np.array([[np.sum(u * h * 2 * math.pi * e * dr) for h in H] for u in U])


def geometry(sheet):
    L, M = pl.geometry()
    if sheet is None:
        return L, M
    mu, t = sheet
    top = pl.GAP + pl.PCB_T + ADH + t / 2                                 # ferrite's middle above the board's coil
    tag = [(math.sqrt(4 * (pg.TAG_A - pg.TAG_P * k) * (pg.TAG_B - pg.TAG_P * k) / math.pi), top - pl.GAP - z) for z in (0, pl.PCB_T) for k in range(pg.TAG_N)]
    D = delta([[(r, top) for r in pl.R_TILE], [(r, top - pl.GAP - z) for z in (0, pl.PCB_T) for r in pg.CHG_R], tag], mu, t)
    L2 = [(l + D[i, i].real, r - W * D[i, i].imag) for i, (l, r) in enumerate(L)]
    return L2, {"12": M["12"] + D[0, 1].real, "13": M["13"] + D[0, 2].real, "23": M["23"] + D[1, 2].real}


if __name__ == "__main__":
    # check: a huge flat sheet of very high permeability must double a loop's inductance towards it
    R_FERR = 400.0; x = delta([[(10.0, 1.0)]], 1e5, 1.0, 1600)[0, 0].real; R_FERR = 13.4
    img = MU0 * 0.01 * (math.log(8 * 10 / 2.0) - 2)
    print("check: loop 1 mm under an ideal sheet gains %.1f nH, image theory about %.1f nH" % (x * 1e9, img * 1e9))
    t0 = time.time(); G = {k: geometry(v) for k, v in SHEETS.items()}
    for k, (L, M) in G.items():
        print("%-48s charge coil %.2f uH %5.2f ohm | tag coil %.2f uH %5.2f ohm | tile coil %.3f uH %.2f ohm | M %.0f / %.0f / %.0f nH" % (
            k, L[1][0] * 1e6, L[1][1], L[2][0] * 1e6, L[2][1], L[0][0] * 1e6, L[0][1], M["12"] * 1e9, M["13"] * 1e9, M["23"] * 1e9))
    names, cases = [], []
    def add(k, cs, ct, v):
        L, M = G[k]; names.append((k, cs, ct, v))
        cases.append(dict(net=pl.NETS["POR"], r_drv=6.1, L=L, M=M, vcap=v, kind="piece", cs=cs * 1e-12, ct=ct * 1e-12))
    for k in SHEETS:
        for v in (0.0, 2.3):
            add(k, 82, 22, v)
    good = list(SHEETS)[2]
    for cs in (56, 68, 100):
        for v in (0.0, 2.3):
            add(good, cs, 22, v)
    for ct in (0, 10):
        add(good, 82, ct, 2.3)
    print("\nreader at its limit (d_res 9), board capacitors 100p/47p\nsheet                                             C1  C4  supercap  charge mA  tag Vpk  answer mV")
    for (k, cs, ct, v), r in zip(names, pl.link(cases)):
        print("%-48s %3d %3d %6.1f V %9.1f %9.1f %9.0f" % (k, cs, ct, v, r.get("i_charge", 0) * 1e3, r.get("tag_v", 0), r.get("answer", 0) * 1e3) if "error" not in r else (k, r["error"][-150:]))
    print("%.0f s" % (time.time() - t0))
