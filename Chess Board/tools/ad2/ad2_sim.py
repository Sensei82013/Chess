"""ad2_sim.py -- a pretend AD2 and bench, for rehearsing ad2_test.py with no hardware (--sim).

The coil, coupling and RFO values come from the nfc_sim predictions; the fixtures add wire
inductance, scope capacitance, channel mismatch, crosstalk and noise. Its results say nothing
about the real board: they only show that the script recovers numbers it should know.
"""
import json
import math
import os

import numpy as np

import ad2_math as m

PROBE_R, PROBE_C = 1.04e6, 43e-12


def par(*z):
    return 1 / sum(1 / x for x in z)


class SimAD2:
    simulated = True
    name = "SIMULATED AD2"

    def __init__(self, sim_dir, seed=1):
        self.pred = json.load(open(os.path.join(sim_dir, "predictions.json")))
        self.cur = dict(np.load(os.path.join(sim_dir, "curves.npz")))
        self.rng = np.random.default_rng(seed)
        self.setup, self.info = "none", {}
        self.driving = None

    def hint(self, setup, **info):
        self.setup, self.info = setup, info

    # ---- what is on the bench
    def coil(self, sq, f, obj=None):
        F, Z = self.cur["F"], self.cur[f"coil_{sq}"]
        if f < F[0]:
            z1 = Z[0]
            z = z1.real * (0.93 + 0.07 * f / F[0]) + 1j * z1.imag * f / F[0]
        else:
            z = np.interp(f, F, Z.real) + 1j * np.interp(f, F, Z.imag)
        if obj:                                           # a nearby object: less L, more loss
            dl, dr = {"far": (-0.001, 0.02)}.get(obj, (-0.02, 0.12))
            z = z.real * (1 + dr) + 1j * z.imag * (1 + dl)
        return complex(z)

    def _noise(self, a, sigma=4e-6):
        return a + sigma * (self.rng.standard_normal() + 1j * self.rng.standard_normal())

    def measure(self, f, amp, averages=8):
        w = 2 * math.pi * f
        v1 = amp / (1 + 1j * f / 12e6)                    # wave generator roll-off
        mismatch = (1 + 0.015j * f / m.F13) * np.exp(-2j * math.pi * f * 0.8e-9)
        probe = par(PROBE_R, 1 / (1j * w * PROBE_C))
        s = self.setup
        if s == "fixture":
            dut = self.info["dut"]
            if dut == "open":
                zd = 1e15
            elif dut == "short":
                zd = 1e-12 + 1j * w * self.info.get("l", 0.0)
            elif dut == "load":
                zd = self.info["r_load"] + 1j * w * self.info.get("l", 0.0)
            elif dut == "coil":
                zd = self.coil(self.info["sq"], f, self.info.get("obj"))
            else:                                         # rfo
                F, Z = self.cur["F"], self.cur[f"rfo_{self.info['sq']}"]
                zd = complex(np.interp(f, F, Z.real), np.interp(f, F, Z.imag))
            tips = par(zd, 1 / (1j * w * 1.5e-12))
            zb = par(0.01 + 1j * w * 25e-9 + tips, probe)
            v2 = v1 * zb / (49.7 + zb) * mismatch
        elif s == "tank":
            sq, obj = self.info["sq"], self.info.get("obj")
            cres, cc, qcap = 165e-12, 5.6e-12, 1000.0
            zres = 1 / (1j * w * cres) + 1 / (w * cres * qcap)
            zcc = 1 / (1j * w * cc)
            zpick = zcc + probe
            zt = par(self.coil(sq, f, obj), zres, zpick)
            vt = v1 * zt / (zcc + zt)
            v2 = (vt * probe / zpick + 2e-5 * v1 * (1 + 1j * f / m.F13)) * mismatch
        elif s == "couple":
            a, b = self.info["a"], self.info["b"]
            pair = self.pred["pairs"].get(f"{a}-{b}") or self.pred["pairs"][f"{b}-{a}"]
            M = pair["M_nH"] * 1e-9
            za, zb_ = self.coil(a, f), self.coil(b, f)
            zp = par(PROBE_R, 1 / (1j * w * 20e-12))
            i1 = v1 / (49.7 + za)
            i2 = -1j * w * M * i1 / (zb_ + zp)
            va = za * i1 + 1j * w * M * i2
            vb = -zp * i2
            sign = -1 if self.info.get("reversed") else 1
            leak = 3e-4 * 1j * f / m.F13 * va
            v1, v2 = va, sign * vb + leak
        elif s == "loop":
            v2 = v1 * mismatch
        else:
            v2 = v1 * 1e-4
        a1 = abs(v1)
        h = v2 / v1
        return complex(a1), complex(self._noise(a1 * h)), False

    def drive(self, f, amp):
        self.driving = f
        return f

    def capture(self, fs=100e6, ranges=(5.0, 5.0), offsets=(0.0, 0.0)):
        n = 8192
        t = np.arange(n) / fs
        noise = lambda s: s * self.rng.standard_normal(n)
        if self.setup == "rails":
            return 5.02 + noise(0.004), 3.301 + noise(0.003), fs
        if self.setup == "field":
            k = 0.75 if self.info.get("tag") else 1.0
            return (2.9 * k * np.cos(2 * np.pi * 13.56e6 * t) + noise(0.01),
                    2.8 * k * np.cos(2 * np.pi * 13.56e6 * t + 3.1) + noise(0.01), fs)
        return noise(0.002), noise(0.002), fs

    def awg_off(self):
        self.driving = None

    def close(self):
        pass
