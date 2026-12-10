"""compare.py sim_dir measured.s1p|.s2p WHAT [--apply] -- put a lab VNA sweep next to the simulation.

WHAT is
  A2            probe A on coil A2 (1-port, damping resistors lifted): L, R, f_RES, R_P, Q
  A2-B2         2-port coupling between two coils: S21 at 13.56 MHz
  rfo:A2        probe B on A2 (RFO1-RFO2 with the network): Z at 13.56 MHz, resonance
Prints sim vs lab, saves plots/compare_<WHAT>.png with both curves, and for probe A writes
calibration_suggested.json (l_scale, r_scale, c_extra_pF) that would make the model match
this coil. --apply merges it into calibration.json, which run_sim.py reads next time
(use it once a few coils agree with each other, then simulate the tiles with it).
"""
import json, math, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nfcsim as ns
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def s_to_z(S, z0):
    return z0 * (1 + S) / (1 - S)


def main():
    sim_dir, meas, what = sys.argv[1], sys.argv[2], sys.argv[3]
    apply = "--apply" in sys.argv
    pred = json.load(open(os.path.join(sim_dir, "predictions.json")))
    cur = np.load(os.path.join(sim_dir, "curves.npz"))
    Fs = cur["F"]
    fm, Sm, z0 = ns.read_touchstone(meas)
    os.makedirs(os.path.join(sim_dir, "plots"), exist_ok=True)
    tag = what.replace(":", "_")

    if what.startswith("rfo:"):
        sq = what[4:]
        Zm = s_to_z(Sm[:, 0, 0], z0); Zs = cur[f"rfo_{sq}"]
        k = int(np.argmin(abs(fm - 13.56e6)))
        p = pred["rfo"][sq]
        print(f"probe B {sq} at 13.56 MHz: lab {Zm[k].real:.1f} {Zm[k].imag:+.1f}j ohm, sim {p['Z_13MHz'][0]:.1f} {p['Z_13MHz'][1]:+.1f}j ohm")
        sel = (fm > 5e6) & (fm < 40e6); kp = np.argmax(np.where(sel, Zm.real, 0))
        print(f"  peak R: lab {Zm[kp].real:.0f} ohm at {fm[kp]/1e6:.2f} MHz, sim {p['peak_R_ohm']:.0f} ohm at {p['peak_f_MHz']:.2f} MHz")
        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        for Z, F, lab, ls in ((Zm, fm, "lab", "-"), (Zs, Fs, "sim", "--")):
            m = (F > 5e6) & (F < 40e6)
            ax[0].plot(F[m] / 1e6, Z[m].real, ls, label=f"R {lab}"); ax[0].plot(F[m] / 1e6, Z[m].imag, ls, label=f"X {lab}")
        ax[0].axvline(13.56, color="0.6", lw=0.8); ax[0].set_xlabel("MHz"); ax[0].set_ylabel("ohm"); ax[0].legend(); ax[0].grid(alpha=0.3)
        _smith(ax[1], [(Sm[:, 0, 0], fm, "lab"), (np.array([(z - 50) / (z + 50) for z in Zs]), Fs, "sim")])
        fig.suptitle(f"Probe B, {sq}: RFO1-RFO2"); fig.tight_layout(); fig.savefig(os.path.join(sim_dir, "plots", f"compare_{tag}.png"), dpi=120)
        return

    if "-" in what:
        k = int(np.argmin(abs(fm - 13.56e6)))
        s21 = 20 * math.log10(abs(Sm[k, 1, 0]))
        p = pred["pairs"].get(what) or pred["pairs"].get("-".join(what.split("-")[::-1]))
        print(f"S21 {what} at 13.56 MHz: lab {s21:.1f} dB, sim {p['S21_dB_13MHz']:.1f} dB (k sim {p['k_13MHz']:+.4f})")
        key = f"s21_{what}" if f"s21_{what}" in cur.files else f"s21_{'-'.join(what.split('-')[::-1])}"
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.semilogx(fm / 1e6, 20 * np.log10(abs(Sm[:, 1, 0])), label="lab")
        ax.semilogx(Fs / 1e6, 20 * np.log10(abs(cur[key])), "--", label="sim")
        ax.axvline(13.56, color="0.6", lw=0.8); ax.set_xlabel("MHz"); ax.set_ylabel("S21 (dB)"); ax.legend(); ax.grid(alpha=0.3, which="both")
        fig.suptitle(f"Coupling {what}"); fig.tight_layout(); fig.savefig(os.path.join(sim_dir, "plots", f"compare_{tag}.png"), dpi=120)
        return

    sq = what
    Zm = s_to_z(Sm[:, 0, 0], z0)
    lab = ns.extract_coil_numbers(fm, Zm)
    sim = pred["coils"][sq]["probeA"]
    # a Q measured by resonance (tools/ad2) beats Q read off the sweep: <sweep>.q.json beside it
    side = os.path.splitext(meas)[0] + ".q.json"
    if os.path.exists(side):
        q = json.load(open(side))["Q_13MHz"]
        lab["Q_13MHz"] = q
        lab["R_13MHz_ohm"] = 2 * math.pi * 13.56e6 * lab["L_13MHz_nH"] * 1e-9 / q
        print(f"Q and R at 13.56 MHz taken from the resonance measurement in {os.path.basename(side)}")
    rows = [("L at 1 MHz (nH)", "L_1MHz_nH"), ("R at 1 MHz (mohm)", "R_1MHz_mohm"), ("L at 13.56 MHz (nH)", "L_13MHz_nH"),
            ("R at 13.56 MHz (ohm)", "R_13MHz_ohm"), ("Q at 13.56 MHz", "Q_13MHz"), ("f_RES (MHz)", "f_res_MHz"), ("R_P at f_RES (kohm)", "Rp_kohm")]
    print(f"probe A, coil {sq}{'':8s}{'lab':>10s}{'sim':>10s}{'lab/sim':>10s}")
    for name, key in rows:
        a, b = lab.get(key), sim.get(key)
        r = f"{a / b:10.3f}" if a and b else ""
        sa, sb = ("-" if v is None else round(v, 2) for v in (a, b))    # no f_RES if the sweep stops short of it
        print(f"  {name:24s}{sa:>10}{sb:>10}{r}")
    # calibration that would close the gap
    cal_path = os.path.join(sim_dir, "calibration.json")
    cal = json.load(open(cal_path)) if os.path.exists(cal_path) else {}
    st = pred["settings"]
    sug = {"l_scale": st.get("l_scale", 1.0) * lab["L_1MHz_nH"] / sim["L_1MHz_nH"],
           "r_scale": st.get("r_scale", 1.0) * lab["R_13MHz_ohm"] / sim["R_13MHz_ohm"]}
    if lab["f_res_MHz"] and sim["f_res_MHz"]:
        c_lab = 1 / ((2 * math.pi * lab["f_res_MHz"] * 1e6) ** 2 * lab["L_1MHz_nH"] * 1e-9)
        c_sim = 1 / ((2 * math.pi * sim["f_res_MHz"] * 1e6) ** 2 * sim["L_1MHz_nH"] * 1e-9)
        sug["c_extra_pF"] = st.get("c_extra_pF", 0.08) + (c_lab - c_sim) * 1e12
    sug = {k: float(v) for k, v in sug.items()}
    print("suggested calibration:", {k: round(v, 4) for k, v in sug.items()})
    json.dump(sug, open(os.path.join(sim_dir, "calibration_suggested.json"), "w"), indent=1)
    if apply:
        cal.update(sug); json.dump(cal, open(cal_path, "w"), indent=1)
        print("written to", cal_path, "- rerun run_sim.py")
    Zs = cur[f"coil_{sq}"]
    fig, ax = plt.subplots(2, 2, figsize=(11, 7.5))
    for Z, F, l, ls in ((Zm, fm, "lab", "-"), (Zs, Fs, "sim", "--")):
        ax[0, 0].loglog(F / 1e6, abs(Z), ls, label=l)
        ax[0, 1].semilogx(F / 1e6, np.degrees(np.angle(Z)), ls, label=l)
        m = F < 40e6
        ax[1, 0].plot(F[m] / 1e6, Z[m].imag / (2 * np.pi * F[m]) * 1e9, ls, label=l)
        ax[1, 1].plot(F[m] / 1e6, Z[m].real, ls, label=l)
    for a, t in zip(ax.ravel(), ("|Z| (ohm)", "phase (deg)", "L = X/w (nH)", "R (ohm)")):
        a.set_title(t); a.set_xlabel("MHz"); a.grid(alpha=0.3, which="both"); a.legend()
    fig.suptitle(f"Probe A, coil {sq}"); fig.tight_layout(); fig.savefig(os.path.join(sim_dir, "plots", f"compare_{tag}.png"), dpi=120)


def _smith(ax, curves):
    t = np.linspace(0, 2 * np.pi, 400)
    ax.plot(np.cos(t), np.sin(t), color="0.5", lw=0.8)
    for r in (0.2, 0.5, 1, 2, 5):
        c = r / (1 + r); rad = 1 / (1 + r); ax.plot(c + rad * np.cos(t), rad * np.sin(t), color="0.85", lw=0.6)
    for x in (0.2, 0.5, 1, 2, 5):
        for sgn in (1, -1):
            z = 1j * sgn * x + np.linspace(0, 50, 2000)
            g = (z - 1) / (z + 1); ax.plot(g.real, g.imag, color="0.85", lw=0.6)
    for G, F, lab in curves:
        m = (F > 5e6) & (F < 40e6)
        ax.plot(G[m].real, G[m].imag, label=lab)
        k = int(np.argmin(abs(F - 13.56e6))); ax.plot(G[k].real, G[k].imag, "o", ms=4)
    ax.set_aspect("equal"); ax.set_xlim(-1.05, 1.05); ax.set_ylim(-1.05, 1.05); ax.axis("off"); ax.legend(loc="lower left")


if __name__ == "__main__":
    main()
