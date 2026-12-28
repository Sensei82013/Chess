"""Time-domain check of the whole link between a tile's reader and a self-moving piece (KiCad's ngspice):
the reader's square-wave driver and matching network, the tile coil, the piece's charging coil with its real
rectifier, and the separate tag coil with the NTAG I2C chip across it.

    python "Chess Board/tools/nfc_sim/piece_link.py"          the table for the pawn as designed
    from piece_link import link                                one case at a time

It answers: how much current reaches the supercapacitor, what the tag chip sees, and how strongly the reader
sees the tag answer, compared with the NTAG213 sticker that Tile 1 reads today. NOT measured. Ferrite, motors
and pours are not in it. charge_piece.py is the quicker, coarser model; the two should agree on the current.
"""
import math, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "piece"))
import nfcsim as ns                                                    # noqa: E402
import piece_geom as pg                                                # noqa: E402  (the boards' real sizes)

R_TILE = [14.57, 13.76, 12.97, 12.01]
L_TILE, RS_TILE = 0.80e-6, 0.85
F = 13.56e6
NETS = {"as designed": (47e-12, 160e-12), "POR": (100e-12, 197e-12)}   # C5/C6 47p -> 100p, C9/C10 10p -> 47p
GAP, PCB_T = pg.COIL_Z + 0.05, pg.COIL_T


def ring(r, x=0.0, y=0.0, z=0.0, n=91):
    t = np.linspace(0, 2 * np.pi, n)
    return np.c_[x + r * np.cos(t), y + r * np.sin(t), 0 * t + z]


def rrect(a, b, r=2.0, x=0.0, y=0.0, z=0.0):
    """rounded rectangle, half sizes a x b"""
    p = []
    for cx, cy, t0 in ((a - r, b - r, 0), (r - a, b - r, 90), (r - a, r - b, 180), (a - r, r - b, 270)):
        for t in np.radians(np.linspace(t0, t0 + 90, 7)):
            p.append((x + cx + r * math.cos(t), y + cy + r * math.sin(t), z))
    p.append(p[0])
    return np.array(p)


def coil(loops, width):
    """self inductance and resistance of loops in series (loops: polylines), track width in mm"""
    g = 0.2235 * (width + 0.035)
    L = 0.0
    for i, a in enumerate(loops):
        for j, b in enumerate(loops):
            L += ns.polyline_L(a, g) if i == j else ns.polyline_M(a, b, 0.5)
    length = sum(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() for p in loops) * 1e-3
    return L, 1.4 * length * 1.72e-8 / (width * 1e-3 * 2 * 18e-6)


def mutual(A, B):
    return sum(ns.polyline_M(a, b, 1.0) for a in A for b in B)


def charge_loops(dx=0.0, up=0.0, radii=tuple(reversed(pg.CHG_R))):
    return [ring(r, dx, 0, GAP + up + z) for z in (0, PCB_T) for r in radii]


def tag_loops(dx=0.0, up=0.0, a=pg.TAG_A, b=pg.TAG_B, turns=pg.TAG_N, pitch=pg.TAG_P, y=0.0):
    return [rrect(a - pitch * k, b - pitch * k, 1.6, dx, y, GAP + up + z) for z in (0, PCB_T) for k in range(turns)]


def sticker_loops(dx=0.0, up=0.0):
    return [ring(r, dx, 0, 2.2 + up) for r in np.linspace(10.4, 7.8, 7)]


DIODE = ".model SCH D(Is=2.2e-7 N=1.05 Rs=2.2 Cjo=9p Vj=0.4 M=0.45 Tt=1n Bv=32 Ibv=10u)"


def netlist(net, r_drv, L, M, vcap, kind, mod=False, cs=82e-12, ct=22e-12, short=False, lscale=1.0, t_end=9e-6, tuned=0.0):
    """L = [(L, R)] of tile, charge, tag; M = dict of mutuals. kind 'piece' or 'sticker'"""
    cser, cpar = net
    per = 1 / F
    n = ["piece link", DIODE, ".model ZT D(Is=1e-14 N=1 Rs=8 Bv=3.1 Ibv=1m)",
         f"V1 a0 0 PULSE(0 3.3 0 0.5n 0.5n {per/2-0.5e-9} {per})", f"V2 b0 0 PULSE(3.3 0 0 0.5n 0.5n {per/2-0.5e-9} {per})"]
    for s in "ab":
        n += [f"Rd{s} {s}0 {s}1 {r_drv+0.5}", f"Le{s} {s}1 {s}2 270n", f"Ce{s} {s}2 0 270p", f"Cs{s} {s}2 {s}3 {cser}",
              f"Cp{s} {s}3 0 {cpar}", f"Rq{s} {s}3 {s}4 2.2", f"Cd{s} {s}3 {s}5 12p", f"Cr{s} {s}5 0 130p", f"Rr{s} {s}5 0 20k"]
    n += [f"R1 a4 t1 {L[0][1]}", f"L1 t1 b4 {L[0][0]*lscale}"]
    K = lambda i, j, m: f"K{i}{j} L{i} L{j} {m/math.sqrt(L[i-1][0]*L[j-1][0]):.5f}"
    if kind == "piece":
        n += [f"L2 p1 p2 {L[1][0]}", f"R2 p1 p3 {L[1][1]}", f"Cx p3 p4 {cs}",
              "D1 p4 vr SCH", "D2 0 p4 SCH", "D3 p2 vr SCH", "D4 0 p2 SCH", "Rg p2 0 10meg", "Cf4 p4 0 8p", "Cf2 p2 0 8p",
              f"Vc vr 0 {vcap}", K(1, 2, M["12"]), K(1, 3, M["13"]), K(2, 3, M["23"])]
        if short:                                    # both FETs on: the coil's ends are held at ground, the supercap is not
            n += ["Rs4 p4 0 4", "Rs2 p2 0 4"]
    else:
        n += [K(1, 3, M["13"])]
    n += [f"L3 q1 q2 {L[2][0]}", f"R3 q1 q3 {L[2][1]}", f"Ct q3 q2 {50e-12+ct+tuned}", "Rt q3 q2 3k", "DZ1 q3 z ZT", "DZ2 q2 z ZT",
          "Rgt q2 0 1meg"]
    if mod:
        n += ["Rm q3 q2 150"]
    n += [f".tran 0.6n {t_end} {t_end-1.5e-6} 0.6n", ".options reltol=2e-3 method=gear", ".end"]
    return "\n".join(n)


def _phasor(t, v):
    w = np.exp(-2j * math.pi * F * t)
    n = int((t[-1] - t[0]) * F)
    m = t >= t[-1] - n / F
    return 2 * np.trapezoid(v[m] * w[m], t[m]) / (n / F)


def solve(args):
    import ngs
    txt, piece = args
    r = ngs.run(txt)
    if "time" not in r:
        return {"error": ngs.log()[-600:]}
    t = r["time"]
    rx = _phasor(t, r["a5"] - r["b5"])
    out = {"rx": rx, "tag_v": float(np.max(np.abs(r["q3"] - r["q2"]))),
           "p_in": float(-3.3 * np.trapezoid(np.where(r["a0"] > 1.65, r["v1#branch"], 0) + np.where(r["b0"] > 1.65, r["v2#branch"], 0), t) / (t[-1] - t[0])),
           "i_tile": float(np.max(np.abs(r["l1#branch"])))}
    out["tag_i"] = float(np.max(np.abs(r["l3#branch"])))
    if piece:
        out["i_charge"] = float(np.trapezoid(r["vc#branch"], t) / (t[-1] - t[0]))
        out["p_ac"] = float(np.max(np.abs(r["p2"] - r["p4"])))
    return out


def geometry(dx=0.0, up=0.0, tag=None, radii=tuple(reversed(pg.CHG_R))):
    T = [ring(r) for r in R_TILE]
    C, G = charge_loops(dx, up, radii), tag_loops(dx, up, **(tag or {}))
    return ([(L_TILE, RS_TILE), coil(C, 0.13), coil(G, 0.15)], {"12": mutual(T, C), "13": mutual(T, G), "23": mutual(C, G)})


def sticker(dx=0.0, up=0.0):
    S = sticker_loops(dx, up)
    return [(L_TILE, RS_TILE), None, coil(S, 0.4)], {"13": mutual([ring(r) for r in R_TILE], S)}


def link(cases, workers=6):
    """cases: list of dicts for netlist(); returns results, each with 'answer' = change at the reader when the tag modulates"""
    jobs = []
    for c in cases:
        for mod in (False, True):
            jobs.append((netlist(mod=mod, **c), c["kind"] == "piece"))
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(solve, jobs))
    out = []
    for i in range(0, len(res), 2):
        a, b = res[i], res[i + 1]
        if "error" in a or "error" in b:
            out.append(a if "error" in a else b)
            continue
        a["answer"] = abs(a["rx"] - b["rx"]); a["rxv"] = abs(a["rx"])
        out.append(a)
    return out


if __name__ == "__main__":
    Ls, Ms = sticker(); Lp, Mp = geometry()
    print("sticker %.2f uH, k %.2f | charge coil %.2f uH %.1f ohm, k %.2f | tag coil %.2f uH %.1f ohm, k to tile %.2f, to charge coil %.2f" % (
        Ls[2][0] * 1e6, Ms["13"] / math.sqrt(L_TILE * Ls[2][0]), Lp[1][0] * 1e6, Lp[1][1], Mp["12"] / math.sqrt(L_TILE * Lp[1][0]),
        Lp[2][0] * 1e6, Lp[2][1], Mp["13"] / math.sqrt(L_TILE * Lp[2][0]), Mp["23"] / math.sqrt(Lp[1][0] * Lp[2][0])))
    names, cases = [], []
    for nn, net in NETS.items():
        for d, dn in ((1.5, "full"), (6.1, "d9"), (12.4, "d11")):    # reader drive: with the POR capacitors d9 is the strongest allowed
            names.append(f"{nn:12s} {dn:4s} sticker         "); cases.append(dict(net=net, r_drv=d, L=Ls, M=Ms, vcap=0, kind="sticker"))
            for v, sh in ((0.0, False), (1.0, False), (2.3, False), (2.3, True)):
                names.append(f"{nn:12s} {dn:4s} piece {v:.1f} V {'paused' if sh else 'charge'}")
                cases.append(dict(net=net, r_drv=d, L=Lp, M=Mp, vcap=v, kind="piece", short=sh))
    print("case                             charge mA  tag Vpk  tag coil mA  reader sees mV  carrier V  tile coil A  in W")
    for n, r in zip(names, link(cases)):
        if "error" in r:
            print(n, "ERROR", r["error"][-200:]); continue
        print(f"{n} {r.get('i_charge', 0)*1e3:8.1f} {r['tag_v']:9.1f} {r['tag_i']*1e3:11.0f} {r['answer']*1e3:13.0f} {r['rxv']:12.2f} {r['i_tile']:10.2f} {r['p_in']:8.2f}")
