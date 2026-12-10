"""run_sim.py sim_dir [--fast] -- predict what a VNA will show on the board's reader coils.

sim_dir holds geometry.json + pour_*.png from extract.py; results are written there too.
Settings come from DEFAULTS below, overridden by sim_dir/calibration.json if present
(compare.py writes one after a lab measurement).

Predicts, per the NFC 2x2 test plan:
  Step 2 (probe A, damping resistors lifted on the coil under test, every other coil still
  on its antenna network): coil_<SQ>.s1p, 1-300 MHz, and L at 1 MHz, R, self-resonance,
  R_P at resonance, Q at 13.56 MHz
  Step 2 coupling (2-port, resistors lifted on both coils): pair_<SQ1>_<SQ2>.s2p, S21
  Step 4 (probe B, RFO1-RFO2, network as fitted, chip unpowered): rfo_<SQ>.s1p
Plus predictions.json / predictions.md and plots/*.png.
"""
import json, math, os, sys, time
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nfcsim as ns

DEFAULTS = {
    "f_min": 1e6, "f_max": 300e6, "n_log": 500, "dense": [10e6, 20e6, 201],
    "h_self_mm": 1.25, "half_self_mm": 40.0,     # pour grid round each coil (self term); see README
    "h_pair_mm": 2.0, "pair_margin_mm": 40.0,    # pour grid for coil pairs (coupling)
    "pair_max_mm": 75.0,                         # pairs closer than this get a pour solve
    "rq_um": 0.8,                                # copper roughness (Hammerstad)
    "r_scale": 1.0, "l_scale": 1.0,              # calibration knobs (compare.py)
    "c_extra_pF": 0.08,                          # pads, leads, bridge, lifted-resistor pads
    "c_scale": 1.0,
    "eps_mask": 3.5, "h_cap_mm": 0.025,          # cross-section field-solve grid (0.05 reads ~9 % low)
    # antenna network as fitted (per side), ST demo-board values
    "L_emc_nH": 270, "L_emc_dcr": 0.5, "C_emc_pF": 270, "C_ser_pF": 47, "C_par_pF": 160,
    "R_damp": 2.2, "C_div1_pF": 12, "C_div2_pF": 130, "cap_Q": 500,
    "neighbours_loaded": True,                   # others keep their networks during probe A
}


def settings(sim_dir):
    s = dict(DEFAULTS)
    p = os.path.join(sim_dir, "calibration.json")
    if os.path.exists(p):
        s.update(json.load(open(p)))
    return s


def freqs(s):
    f = np.geomspace(s["f_min"], s["f_max"], s["n_log"])
    a, b, n = s["dense"]
    return np.unique(np.r_[f, np.linspace(a, b, int(n)), 13.56e6, 1e6])


def cap(c_pF, Q):
    return lambda f, c=c_pF * 1e-12: 1 / (2j * math.pi * f * c) + 1 / (2 * math.pi * f * c * Q)


def network_elements(s):
    """antenna path of one reader: list of (node1, node2, Z(f)); nodes RFO1/2, EMC1/2, MAT1/2, ANT1/2, RFI1/2, GND"""
    Q = s["cap_Q"]
    el = []
    for k in ("1", "2"):
        el += [("RFO" + k, "EMC" + k, lambda f: s["L_emc_dcr"] + 2j * math.pi * f * s["L_emc_nH"] * 1e-9),
               ("EMC" + k, "GND", cap(s["C_emc_pF"], Q)),
               ("EMC" + k, "MAT" + k, cap(s["C_ser_pF"], Q)),
               ("MAT" + k, "GND", cap(s["C_par_pF"], Q)),
               ("MAT" + k, "ANT" + k, lambda f: s["R_damp"] + 0j),
               ("MAT" + k, "RFI" + k, cap(s["C_div1_pF"], Q)),
               ("RFI" + k, "GND", cap(s["C_div2_pF"], Q))]
    return el


NODES = ["RFO1", "RFO2", "EMC1", "EMC2", "MAT1", "MAT2", "ANT1", "ANT2", "RFI1", "RFI2", "GND"]


def main():
    sim_dir = sys.argv[1]
    fast = "--fast" in sys.argv
    s = settings(sim_dir)
    if fast:
        s.update({"h_self_mm": 1.5, "h_pair_mm": 2.0, "n_log": 150, "dense": [10e6, 20e6, 41]})
    t0 = time.time()
    G = json.load(open(os.path.join(sim_dir, "geometry.json")))
    st = G["stackup"]
    masks = {L: np.array(Image.open(os.path.join(sim_dir, f"pour_{L}.png")).convert("1")) for L in G["pour"]["layers"]}
    zl = {"B": 0.0, "F": st["core_t"] + st["cu_t"]}
    sqs = sorted(G["coils"])
    F = freqs(s); nf = len(F); w = 2 * np.pi * F
    log = []
    def say(m):
        print(m, flush=True); log.append(m)

    # ---- coils: ring model + real-geometry correction
    coil = {}
    gmd = 0.2235 * (0.4 + st["cu_t"])
    for sq in sqs:
        c = G["coils"][sq]
        pts, widths = ns.coil_path(c, st)
        radii, nturn = ns.spiral_turns(pts, c["centre"])
        wd = float(np.median(widths))
        zf = ns.coil_rings(radii, wd, st["cu_t"], rq=s["rq_um"] * 1e-6)
        Lpoly = ns.polyline_L(pts, gmd)
        Lring = 0.0
        for i in range(len(radii)):
            for j in range(len(radii)):
                if i == j:
                    th = np.linspace(0, 2 * math.pi, 400)
                    Lring += ns.polyline_L(np.c_[radii[i] * np.cos(th), radii[i] * np.sin(th), 0 * th], gmd)
                else:
                    Lring += ns.ring_mutual(radii[i] * 1e-3, radii[j] * 1e-3, 0.0)
        length = float(np.sum(np.linalg.norm(np.diff(pts, axis=0), axis=1))) * 1e-3
        RL = np.array([zf(f) for f in F])
        Zs = (RL[:, 0] * length / zf.length_m * s["r_scale"]
              + 1j * w * (RL[:, 1] + (Lpoly - Lring)) * s["l_scale"])
        coil[sq] = {"pts": pts, "radii": radii, "turns": nturn, "Z": Zs, "length_mm": length * 1e3,
                    "Rdc": zf.rdc * length / zf.length_m, "dL_geom_nH": (Lpoly - Lring) * 1e9}
        say(f"{sq}: {nturn:.2f} turns, radii {np.round(radii, 2).tolist()} mm, copper {length*1e3:.0f} mm, "
            f"Rdc {coil[sq]['Rdc']*1e3:.0f} mohm, geometry correction {coil[sq]['dL_geom_nH']:+.1f} nH")

    # ---- free-space mutual inductances
    n = len(sqs)
    Mfree = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            Mfree[i, j] = Mfree[j, i] = ns.polyline_M(coil[sqs[i]]["pts"], coil[sqs[j]]["pts"])
    say("free-space k: " + ", ".join(f"{sqs[i]}-{sqs[j]} {Mfree[i,j]/math.sqrt(abs(coil[sqs[i]]['Z'][0].imag/w[0])*abs(coil[sqs[j]]['Z'][0].imag/w[0])):+.4f}"
                                      for i in range(n) for j in range(i + 1, n)))

    # ---- pours: self windows (fine) and pair windows (coupling)
    Rs = np.array([ns.sheet_resistance(f, st["cu_t"], s["rq_um"] * 1e-6) for f in F])
    dZ = np.zeros((nf, n, n), complex)
    for i, sq in enumerate(sqs):
        cx, cy = G["coils"][sq]["centre"]; hw = s["half_self_mm"]
        S = ns.Sheet(G, masks, (cx - hw, cy - hw, cx + hw, cy + hw), s["h_self_mm"], G["pour"]["layers"],
                     [coil[sq]["pts"]], st["cu_t"], zl)
        d = np.array([S.dZ(f, r)[0, 0] for f, r in zip(F, Rs)])
        dZ[:, i, i] = d
        k13 = int(np.argmin(abs(F - 13.56e6)))
        say(f"{sq}: pour cells {S.n}, at 13.56 MHz dL {d[k13].imag/w[k13]*1e9:+.2f} nH, dR {d[k13].real*1e3:+.1f} mohm ({time.time()-t0:.0f}s)")
        del S
    for i in range(n):
        for j in range(i + 1, n):
            a, b = G["coils"][sqs[i]]["centre"], G["coils"][sqs[j]]["centre"]
            if math.hypot(a[0] - b[0], a[1] - b[1]) > s["pair_max_mm"]:
                continue
            m = s["pair_margin_mm"]
            win = (min(a[0], b[0]) - m, min(a[1], b[1]) - m, max(a[0], b[0]) + m, max(a[1], b[1]) + m)
            S = ns.Sheet(G, masks, win, s["h_pair_mm"], G["pour"]["layers"], [coil[sqs[i]]["pts"], coil[sqs[j]]["pts"]], st["cu_t"], zl)
            d = np.array([S.dZ(f, r)[0, 1] for f, r in zip(F, Rs)])
            dZ[:, i, j] = dZ[:, j, i] = d
            say(f"{sqs[i]}-{sqs[j]}: pour cells {S.n}, pour adds {d[0].imag/w[0]*1e9:+.2f} nH to M "
                f"(free space {Mfree[i,j]*1e9:+.2f} nH) ({time.time()-t0:.0f}s)")
            del S

    # ---- parallel capacitance per coil (2D field solve of its cross-section, cached)
    cache = os.path.join(sim_dir, "cache_C.json")
    cc = json.load(open(cache)) if os.path.exists(cache) else {}
    Cp, Gd = {}, {}
    for sq in sqs:
        cx, cy = G["coils"][sq]["centre"]; radii = coil[sq]["radii"]
        pours = []
        for L in G["pour"]["layers"]:
            # nearest pour copper from the coil centre, averaged over directions (cell = 0.25 mm)
            m = masks[L]; px = G["pour"]["px"]
            dists = []
            for ang in np.linspace(0, 2 * math.pi, 72, endpoint=False):
                for r in np.arange(radii[0] + 0.5, 40, 0.25):
                    x = (cx + r * math.cos(ang) - G["pour"]["x0"]) / px; y = (cy + r * math.sin(ang) - G["pour"]["y0"]) / px
                    if 0 <= int(y) < m.shape[0] and 0 <= int(x) < m.shape[1] and m[int(y), int(x)]:
                        dists.append(r); break
            if len(dists) > 36:
                pours.append((L, float(np.median(dists))))
        key = json.dumps([np.round(radii, 2).tolist(), [(L, round(x, 1)) for L, x in pours], st, s["eps_mask"]])
        if key not in cc:
            inner = [r - 0.2 for r in radii]
            C, Ca, names = ns.cross_section_C(inner, 0.4, st, pours, h_mm=s["h_cap_mm"], extent=(6.0, 26.0), zext=(-3.0, 4.5),
                                              eps_mask=s["eps_mask"])
            cc[key] = [ns.spiral_C_eff(C, names, radii), ns.spiral_C_eff(Ca, names, radii)]
            json.dump(cc, open(cache, "w"))
        ce, ca = cc[key]
        Cp[sq] = (ce * s["c_scale"] + s["c_extra_pF"] * 1e-12)
        Gd[sq] = (ce - ca) * st["tan_d"]                   # times omega: FR4 loss conductance
        say(f"{sq}: pours at {[(L, round(x, 1)) for L, x in pours]} mm, C_eff {ce*1e12:.3f} pF (+{s['c_extra_pF']} pF pads)")

    # ---- impedance matrices
    Zser = np.zeros((nf, n, n), complex)
    for i, sq in enumerate(sqs):
        Zser[:, i, i] = coil[sq]["Z"]
    Zser += 1j * w[:, None, None] * Mfree[None, :, :] + dZ
    Ysh = np.array([[1j * wk * Cp[sq] + wk * Gd[sq] for sq in sqs] for wk in w])    # shunt across each coil
    net = network_elements(s)
    Zload = np.array([ns.nodal_Z(f, net, "ANT1", "ANT2", NODES) for f in F])      # coil's network, RFO open

    def port_Z(ports, loaded):
        """Z matrix at `ports` (coil indices); coils in `loaded` carry their network"""
        out = np.zeros((nf, len(ports), len(ports)), complex)
        for k in range(nf):
            Y = np.linalg.inv(Zser[k]) + np.diag(Ysh[k])
            for j in loaded:
                Y[j, j] += 1 / Zload[k]
            Z = np.linalg.inv(Y)
            out[k] = Z[np.ix_(ports, ports)]
        return out

    pred = {"settings": s, "coils": {}, "pairs": {}, "rfo": {}}
    os.makedirs(os.path.join(sim_dir, "plots"), exist_ok=True)
    hdr = f"nfc_sim prediction, {G['board']}, {time.strftime('%Y-%m-%d')}"
    for i, sq in enumerate(sqs):
        others = [j for j in range(n) if j != i] if s["neighbours_loaded"] else []
        Zin = port_Z([i], others)[:, 0, 0]
        Ziso = 1 / (1 / Zser[:, i, i] + Ysh[:, i])
        num = ns.extract_coil_numbers(F, Zin)
        num_iso = ns.extract_coil_numbers(F, Ziso)
        pred["coils"][sq] = {"probeA": num, "isolated": num_iso, "C_par_pF": Cp[sq] * 1e12}
        ns.write_touchstone(os.path.join(sim_dir, f"coil_{sq}.s1p"), F, np.array([ns.z_to_s(z) for z in Zin]).reshape(nf, 1, 1),
                            hdr + f"\nprobe A on coil {sq}: damping resistors lifted, other coils on their networks")
        pred["coils"][sq]["Z"] = Zin
    for i in range(n):
        for j in range(i + 1, n):
            others = [k for k in range(n) if k not in (i, j)] if s["neighbours_loaded"] else []
            Z2 = port_Z([i, j], others)
            S2 = np.array([ns.z_to_s(z) for z in Z2])
            k13 = int(np.argmin(abs(F - 13.56e6)))
            name = f"{sqs[i]}-{sqs[j]}"
            pred["pairs"][name] = {"S21_dB_13MHz": 20 * math.log10(abs(S2[k13, 1, 0])),
                                   "k_13MHz": float(Zser[k13, i, j].imag / math.sqrt(Zser[k13, i, i].imag * Zser[k13, j, j].imag)),
                                   "M_nH": float(Zser[k13, i, j].imag / w[k13] * 1e9),
                                   "M_free_nH": float(Mfree[i, j] * 1e9)}
            ns.write_touchstone(os.path.join(sim_dir, f"pair_{sqs[i]}_{sqs[j]}.s2p"), F, S2,
                                hdr + f"\nprobe A on {sqs[i]} (port 1) and {sqs[j]} (port 2), both resistors lifted")
            pred["pairs"][name]["S21"] = S2[:, 1, 0]
    # probe B: RFO1-RFO2 with the network as fitted; the coil as seen with neighbours loaded
    for i, sq in enumerate(sqs):
        others = [j for j in range(n) if j != i] if s["neighbours_loaded"] else []
        Zc = port_Z([i], others)[:, 0, 0]
        Zr = np.array([ns.nodal_Z(f, net + [("ANT1", "ANT2", lambda f, z=z: z)], "RFO1", "RFO2", NODES) for f, z in zip(F, Zc)])
        k13 = int(np.argmin(abs(F - 13.56e6)))
        sel = (F > 5e6) & (F < 40e6)
        kpk = np.argmax(np.where(sel, Zr.real, 0))
        pred["rfo"][sq] = {"Z_13MHz": [float(Zr[k13].real), float(Zr[k13].imag)],
                           "peak_R_ohm": float(Zr[kpk].real), "peak_f_MHz": float(F[kpk] / 1e6)}
        ns.write_touchstone(os.path.join(sim_dir, f"rfo_{sq}.s1p"), F, np.array([ns.z_to_s(z) for z in Zr]).reshape(nf, 1, 1),
                            hdr + f"\nprobe B on {sq}: RFO1-RFO2, network as fitted, chip unpowered (taken as open)")
        pred["rfo"][sq]["Z"] = Zr

    # ---- tables
    lines = [f"# NFC coil simulation: {G['board']}", "", f"Generated by `tools/nfc_sim/run_sim.py` on {time.strftime('%Y-%m-%d')}. "
             "Probe A = damping resistors of the coil under test lifted, all other coils on their networks.", "",
             "| Square | L at 1 MHz (nH) | R at 1 MHz (mΩ) | f_RES (MHz) | R_P at f_RES (kΩ) | Q at 13.56 MHz | R at 13.56 MHz (Ω) | C_par (pF) |",
             "|---|---|---|---|---|---|---|---|"]
    for sq in sqs:
        p = pred["coils"][sq]["probeA"]
        fr = f"{p['f_res_MHz']:.0f}" if p['f_res_MHz'] else "above sweep"
        rp = f"{p['Rp_kohm']:.1f}" if p['Rp_kohm'] else "-"
        lines.append(f"| {sq} | {p['L_1MHz_nH']:.0f} | {p['R_1MHz_mohm']:.0f} | {fr} | {rp} | "
                     f"{p['Q_13MHz']:.0f} | {p['R_13MHz_ohm']:.2f} | {pred['coils'][sq]['C_par_pF']:.2f} |")
    lines += ["", "| Pair | S21 at 13.56 MHz (dB) | k | M (nH) | M in free space (nH) |", "|---|---|---|---|---|"]
    for name, p in pred["pairs"].items():
        lines.append(f"| {name} | {p['S21_dB_13MHz']:.1f} | {p['k_13MHz']:+.4f} | {p['M_nH']:+.2f} | {p['M_free_nH']:+.2f} |")
    lines += ["", "| Square | Z(RFO1-RFO2) at 13.56 MHz (Ω) | Peak R (Ω) at (MHz) |", "|---|---|---|"]
    for sq in sqs:
        p = pred["rfo"][sq]
        lines.append(f"| {sq} | {p['Z_13MHz'][0]:.1f} {p['Z_13MHz'][1]:+.1f}j | {p['peak_R_ohm']:.0f} at {p['peak_f_MHz']:.2f} |")
    lines += ["", "Log:", ""] + ["    " + l for l in log]
    open(os.path.join(sim_dir, "predictions.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    clean = {k: (v if k == "settings" else {a: {b: c for b, c in d.items() if not isinstance(c, np.ndarray)} for a, d in v.items()})
             for k, v in pred.items()}
    json.dump(clean, open(os.path.join(sim_dir, "predictions.json"), "w"), indent=1)
    np.savez(os.path.join(sim_dir, "curves.npz"), F=F, **{f"coil_{k}": v["Z"] for k, v in pred["coils"].items()},
             **{f"rfo_{k}": v["Z"] for k, v in pred["rfo"].items()},
             **{f"s21_{k}": v["S21"] for k, v in pred["pairs"].items()})
    say(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
