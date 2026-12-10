"""ad2_math.py -- the maths behind ad2_test.py (numpy only, no hardware).

H is always the complex ratio CH2 / CH1 at one frequency.
"""
import math
import numpy as np

F13 = 13.56e6


def sine_fit(x, fs, f):
    """Least-squares sine at a known frequency. Returns (complex amplitude, dc, rms residual).
    x[n] ~ Re{amp * exp(j 2 pi f n / fs)} + dc."""
    t = np.arange(len(x)) / fs
    A = np.c_[np.cos(2 * np.pi * f * t), np.sin(2 * np.pi * f * t), np.ones(len(x))]
    c = np.linalg.lstsq(A, x, rcond=None)[0]
    return complex(c[0], -c[1]), float(c[2]), float(np.sqrt(np.mean((x - A @ c) ** 2)))


def osl(H, H_open, H_short, H_load, f, r_load, l_load=0.0, l_short=0.0):
    """Open/short/load calibration. H is a bilinear function of the impedance at the probe tips
    whatever the fixture is (reference resistor, wires, scope capacitance), so three known
    standards fix it exactly. The reference resistor's value drops out."""
    w = 2 * np.pi * np.asarray(f)
    zs = 1j * w * l_short
    zl = r_load + 1j * w * l_load
    cross = (H - H_short) * (H_load - H_open) / ((H - H_open) * (H_load - H_short))
    return zs + (zl - zs) * cross


def at(f, F, Z):
    return Z[int(np.argmin(np.abs(F - f)))]


def coil_numbers(F, Z):
    z1, z13 = at(1e6, F, Z), at(F13, F, Z)
    w1, w13 = 2 * math.pi * 1e6, 2 * math.pi * F13
    return {"L_1MHz_nH": z1.imag / w1 * 1e9, "R_1MHz_mohm": z1.real * 1e3,
            "L_13MHz_nH": z13.imag / w13 * 1e9, "R_13MHz_ohm_direct": z13.real,
            "Q_13MHz_direct": z13.imag / z13.real if z13.real > 0 else float("nan")}


def half_power_width(f, mag):
    """-3 dB width of the highest peak (Hz), linear interpolation."""
    k = int(np.argmax(mag))
    half = mag[k] / math.sqrt(2)
    lo = k
    while lo > 0 and mag[lo] > half:
        lo -= 1
    hi = k
    while hi < len(mag) - 1 and mag[hi] > half:
        hi += 1
    def cross(i, j):
        if mag[j] == mag[i]:
            return f[i]
        return f[i] + (half - mag[i]) / (mag[j] - mag[i]) * (f[j] - f[i])
    a = cross(lo, lo + 1) if mag[lo] <= half else f[lo]
    b = cross(hi - 1, hi) if mag[hi] <= half else f[hi]
    return float(b - a)


def fit_resonance(f, H):
    """One resonance on a sloping complex background: H = (n0 + n1 x + n2 x^2) / (1 + d1 x).
    Returns f0, Q and the fit residual (fraction of the peak)."""
    f = np.asarray(f, float)
    H = np.asarray(H)
    k = int(np.argmax(np.abs(H)))
    bw = max(half_power_width(f, np.abs(H)), 3 * float(np.median(np.diff(f))))
    sel = np.abs(f - f[k]) <= 3 * bw
    if sel.sum() < 12:
        sel = np.argsort(np.abs(f - f[k]))[:12]
    fs, Hs = f[sel], H[sel]
    x = (fs - f[k]) / bw
    weight = np.ones(len(x))
    for _ in range(12):
        A = np.c_[np.ones_like(x), x, x ** 2, -Hs * x] * weight[:, None]
        n0, n1, n2, d1 = np.linalg.lstsq(A, Hs * weight, rcond=None)[0]
        weight = 1 / np.abs(1 + d1 * x)
        weight /= weight.max()
    pole = f[k] + bw * (-1 / d1)
    f0 = abs(pole)
    q = f0 / (2 * abs(pole.imag))
    model = (n0 + n1 * x + n2 * x ** 2) / (1 + d1 * x)
    resid = float(np.sqrt(np.mean(np.abs(Hs - model) ** 2)) / np.max(np.abs(Hs)))
    return {"f0_Hz": float(f0), "Q": float(q), "residual": resid, "bw_3dB_Hz": half_power_width(f, np.abs(H))}


def q_at_13(q, f0, q_cap):
    """Take the capacitor's loss out and move Q to 13.56 MHz (skin-effect coil: Q ~ sqrt f)."""
    inv = 1 / q - (1 / q_cap if q_cap else 0.0)
    qc = 1 / inv if inv > 0 else float("nan")
    return qc * math.sqrt(F13 / f0)


def st_forward(L_H, r_sdc, f_res, rp_fres):
    """AN6065 section 4.3: antenna capacitance and total parallel resistance at 13.56 MHz."""
    w = 2 * math.pi * F13
    c = 1 / ((2 * math.pi * f_res) ** 2 * L_H)
    rp = 1 / (r_sdc / (w * L_H) ** 2 + 1 / (rp_fres * math.sqrt(f_res / F13)))
    return c, rp


def st_inputs(L_H, r_sdc, q13, f_res):
    """What to type into ST's matching tool so that its Q equals the measured Q: the R_P at
    self-resonance worked backwards from Q. None if Q is above what R_SDC alone allows."""
    w = 2 * math.pi * F13
    rpant = q13 * w * L_H
    g = 1 / rpant - r_sdc / (w * L_H) ** 2
    out = {"L_ANT_nH": L_H * 1e9, "R_SDC_mohm": r_sdc * 1e3, "f_RES_MHz": f_res / 1e6,
           "C_ANT_pF": 1e12 / ((2 * math.pi * f_res) ** 2 * L_H), "R_PANT_kohm": rpant / 1e3,
           "Q_max_from_R_SDC": w * L_H / r_sdc}
    out["R_P_at_fres_kohm"] = None if g <= 0 else (1 / g) / math.sqrt(f_res / F13) / 1e3
    return out


def two_port_s(z11, z21, z22, z0=50.0):
    """2x2 S matrices from the open-circuit impedances (arrays over frequency)."""
    S = np.zeros((len(z11), 2, 2), complex)
    for i, (a, m, b) in enumerate(zip(z11, z21, z22)):
        Z = np.array([[a, m], [m, b]])
        S[i] = (Z - z0 * np.eye(2)) @ np.linalg.inv(Z + z0 * np.eye(2))
    return S


def shift(base, load, base2, L_nH):
    """Resonance shift of a coil tank when an object is added (A-B-A)."""
    f0 = (base["f0_Hz"] + base2["f0_Hz"]) / 2
    q0 = (base["Q"] + base2["Q"]) / 2
    df = load["f0_Hz"] - f0
    dL_frac = (f0 / load["f0_Hz"]) ** 2 - 1
    r0 = 2 * math.pi * f0 * L_nH * 1e-9 / q0
    r1 = 2 * math.pi * load["f0_Hz"] * L_nH * 1e-9 * (1 + dL_frac) / load["Q"]
    return {"f0_base_MHz": f0 / 1e6, "df_kHz": df / 1e3, "dL_percent": dL_frac * 100, "dL_nH": dL_frac * L_nH,
            "Q_base": q0, "Q_with": load["Q"], "dR_mohm": (r1 - r0) * 1e3,
            "drift_kHz": (base2["f0_Hz"] - base["f0_Hz"]) / 1e3}
