"""Can a tile's reader coil charge a self-moving piece? DC current into its supercapacitor, and what the
bench test on Tile 1 should read.      python "Chess Board/tools/nfc_sim/charge_piece.py"

First-harmonic circuit model: ST25R100 half bridge -> EMC filter -> matching capacitors -> tile coil, coupled to
the piece's coil -> series capacitor -> Schottky bridge -> supercap. Mutual inductance from nfcsim's filaments.
NOT in the model: the ferrite and motor metal above the piece's coil, diode capacitance, the NTAG across the coil,
the pour. NOT measured. Coil L and R are the simulated values (0.80 uH, 0.85 ohm with leads).
"""
import math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nfcsim as ns                                                    # noqa: E402

W = 2 * math.pi * 13.56e6
L1, R1 = 0.80e-6, 0.85
R_TILE = [14.57, 13.76, 12.97, 12.01]                                  # tile coil, mean radius of each turn
R_PIECE, TRACK, PCB_T = [14.6, 14.35, 14.1], 0.13, 0.6                 # pawn coil: 3 turns on each side of 0.6 mm FR4
GAP = 1.05                                                             # tile copper to the coil's lower copper, mm
VF = 0.35                                                              # one Schottky diode
FULL, WEAK = 1.5, 12.4                                                 # driver resistance at d_res 0 and 11, ohm


def ring(r, x=0.0, z=0.0, n=181):
    t = np.linspace(0, 2 * np.pi, n)
    return np.c_[x + r * np.cos(t), r * np.sin(t), 0 * t + z]


def mutual(dx=0.0, up=0.0):
    return sum(ns.polyline_M(ring(a), ring(b, dx, GAP + up + z)) for a in R_TILE for b in R_PIECE for z in (0, PCB_T))


def piece_coil():
    g = 0.2235 * (TRACK + 0.035)
    t = [(r, z) for z in (0, PCB_T) for r in R_PIECE]
    L = sum(ns.polyline_L(ring(a), g) if i == j else ns.ring_mutual(a * 1e-3, b * 1e-3, (za - zb) * 1e-3)
            for i, (a, za) in enumerate(t) for j, (b, zb) in enumerate(t))
    return L, 1.4 * 2 * sum(2 * math.pi * r for r in R_PIECE) * 1e-3 * 1.72e-8 / (TRACK * 1e-3 * 2 * 18e-6)


def par(*z): return 1 / sum(1 / a for a in z)


def cap(c, q=500): return 1 / (W * c) / q - 1j / (W * c)


def tile(z_ref, c_ser, c_par, r_drv, l1=1.0):
    """tile coil current (peak A) and power taken from 3.3 V, with the impedance a piece reflects into it"""
    zc = (R1 + 1j * W * L1 * l1 + z_ref) / 2                           # half circuit
    zm = par(2.2 + zc, cap(c_par), cap(12e-12) + cap(130e-12))
    ze = par(cap(270e-12), cap(c_ser) + zm)
    v = 2 / math.pi * 3.3
    i = v / (r_drv + 0.5 + 1j * W * 270e-9 + ze)
    return abs(i * ze * zm / (cap(c_ser) + zm) / (2.2 + zc)), 2 * 0.5 * (v * np.conj(i)).real


def charge(m, L2, R2, cs, vdc, c_ser, c_par, r_drv, l1=1.0, l2=1.0):
    """DC amps into a supply held at vdc"""
    v1, x = 4 / math.pi * (vdc + 2 * VF), W * L2 * l2 - 1 / (W * cs)

    def excess(i2):
        z2 = R2 + 0.3 + v1 / i2 + 1j * x
        return W * m * tile((W * m) ** 2 / z2, c_ser, c_par, r_drv, l1)[0] / abs(z2) - i2
    g = np.geomspace(1e-4, 1.0, 160)
    e = [excess(i) for i in g]
    out = 0.0
    for a, b, ea, eb in zip(g, g[1:], e, e[1:]):
        if ea > 0 >= eb:
            for _ in range(30):
                c = math.sqrt(a * b)
                a, b = (c, b) if excess(c) > 0 else (a, c)
            out = a
    return 2 / math.pi * out


def into_resistor(ohms, *a, **k):
    lo, hi = 0.0, 40.0
    for _ in range(14):
        v = (lo + hi) / 2
        lo, hi = (v, hi) if charge(a[0], a[1], a[2], a[3], v, *a[4:], **k) * ohms > v else (lo, v)
    return lo


NETS = {"as designed: C5/C6 47p, C7-C10 150p+10p": (47e-12, 160e-12),
        "one value:   C9/C10 -> 120p": (47e-12, 270e-12),
        "two values:  C5/C6 -> 100p, C9/C10 -> 47p": (100e-12, 197e-12)}

if __name__ == "__main__":
    L2, R2 = piece_coil()
    m = {(up, dx): mutual(dx, up) for up in (0, 0.7) for dx in (0, 3)}
    print("piece coil %.2f uH, %.1f ohm, coupling k %.2f centred" % (L2 * 1e6, R2, m[0, 0] / math.sqrt(L1 * L2)))
    for name, (a, b) in NETS.items():
        best = None
        for cs in (33e-12, 47e-12, 68e-12, 100e-12):
            r = [charge(mm, L2, R2, cs, v, a, b, d, l1, l2) * 1e3 for v in (0.5, 2.6) for mm in m.values()
                 for d in (FULL, WEAK) for l1 in (.95, 1, 1.08) for l2 in (1, 1.25)]
            k = (min(r), float(np.median(r)), max(r), cs)
            best = k if best is None or k[:2] > best[:2] else best
        i0, p0 = tile(0, a, b, FULL)
        print("\n%s\n  into the supercap: worst %.0f, typical %.0f, best %.0f mA (series cap %.0f pF); empty square takes %.2f W"
              % (name, *best[:3], best[3] * 1e12, p0))
        print("  bench coil, 47 pF, bridge, 100 ohm: " + ", ".join(
            "%s %.1f V" % (n, into_resistor(100, m[0, 0], L2, R2, 47e-12, a, b, d)) for n, d in (("full drive", FULL), ("d_res 11", WEAK))))
