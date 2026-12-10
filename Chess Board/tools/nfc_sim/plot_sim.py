"""plot_sim.py sim_dir -- plots of a run_sim.py result into sim_dir/plots/."""
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare import _smith

sim_dir = sys.argv[1]
cur = np.load(os.path.join(sim_dir, "curves.npz"))
pred = json.load(open(os.path.join(sim_dir, "predictions.json")))
F = cur["F"]; out = os.path.join(sim_dir, "plots"); os.makedirs(out, exist_ok=True)
coils = sorted(k[5:] for k in cur.files if k.startswith("coil_"))

fig, ax = plt.subplots(2, 2, figsize=(11, 7.5))
for sq in coils:
    Z = cur[f"coil_{sq}"]; m = F < 40e6
    ax[0, 0].loglog(F / 1e6, abs(Z), label=sq)
    ax[0, 1].semilogx(F / 1e6, np.degrees(np.angle(Z)), label=sq)
    ax[1, 0].plot(F[m] / 1e6, Z[m].imag / (2 * np.pi * F[m]) * 1e9, label=sq)
    ax[1, 1].plot(F[m] / 1e6, Z[m].real, label=sq)
for a, t in zip(ax.ravel(), ("|Z| (ohm), probe A", "phase (deg)", "L = X/w (nH)", "R (ohm)")):
    a.set_title(t); a.set_xlabel("MHz"); a.grid(alpha=0.3, which="both"); a.legend()
    if "L =" in t or "R (" in t:
        a.axvline(13.56, color="0.6", lw=0.8)
fig.suptitle("Bare coils (probe A), simulated"); fig.tight_layout(); fig.savefig(os.path.join(out, "coils.png"), dpi=120)

fig, ax = plt.subplots(figsize=(7, 4))
for k in cur.files:
    if k.startswith("s21_"):
        ax.semilogx(F / 1e6, 20 * np.log10(abs(cur[k])), label=k[4:])
ax.axvline(13.56, color="0.6", lw=0.8); ax.set_xlabel("MHz"); ax.set_ylabel("S21 (dB)"); ax.grid(alpha=0.3, which="both"); ax.legend()
fig.suptitle("Coupling between coils (both resistors lifted), simulated"); fig.tight_layout(); fig.savefig(os.path.join(out, "coupling.png"), dpi=120)

fig, ax = plt.subplots(1, 2, figsize=(11, 4.5))
m = (F > 5e6) & (F < 40e6)
for sq in coils:
    Z = cur[f"rfo_{sq}"]
    ax[0].plot(F[m] / 1e6, Z[m].real, label=f"R {sq}"); ax[0].plot(F[m] / 1e6, Z[m].imag, "--", label=f"X {sq}")
ax[0].axvline(13.56, color="0.6", lw=0.8); ax[0].set_xlabel("MHz"); ax[0].set_ylabel("ohm"); ax[0].grid(alpha=0.3); ax[0].legend(fontsize=7)
_smith(ax[1], [(np.array([(z - 50) / (z + 50) for z in cur[f"rfo_{sq}"]]), F, sq) for sq in coils])
fig.suptitle("Probe B (RFO1-RFO2), network as fitted, simulated"); fig.tight_layout(); fig.savefig(os.path.join(out, "rfo.png"), dpi=120)
print("plots in", out)
