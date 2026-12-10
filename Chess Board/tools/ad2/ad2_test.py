"""ad2_test.py -- the NFC 2x2 test plan run on an Analog Discovery 2, with everything logged.

    python ad2_test.py                      menu
    python ad2_test.py <command> [...]      one step (see --help)
    python ad2_test.py --sim                rehearse on a simulated bench (kept in lab/_sim)
    python ad2_test.py selftest             check the whole chain against known numbers

Wiring: README.md next to this file, and wiring/*.png.
Results: PCBs/test boards/NFC Test 2x2/lab/<session>/ (log.csv, results.json, report.md,
Touchstone files that tools/nfc_sim/compare.py reads, raw sweeps in raw/).
"""
import argparse
import csv
import json
import math
import os
import shutil
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path[:0] = [HERE, TOOLS, os.path.join(TOOLS, "nfc_sim")]
import ad2_math as m          # noqa: E402
import nfcsim as ns           # noqa: E402  (Touchstone read/write)
import paths                  # noqa: E402

SIM_DIR = os.path.join(paths.NFC_TEST, "sim")
LAB = os.path.join(paths.NFC_TEST, "lab")

SQUARES = ["A2", "A1", "B2", "B1"]
READER = {"A2": 1, "B2": 2, "A1": 3, "B1": 4}
TOP_POUR = {"A2": "6 mm away", "A1": "6 mm away", "B2": "none", "B1": "none"}
PAIRS = [("A2", "B2"), ("A2", "A1"), ("A2", "B1")]

COIL_F = np.unique(np.r_[np.geomspace(100e3, 20e6, 50), 1e6, m.F13])
RFO_F = np.unique(np.r_[np.linspace(5e6, 25e6, 161), m.F13])
CAL_F = np.unique(np.r_[COIL_F, RFO_F])
COUPLE_F = np.array([0.5e6, 1e6, 2e6, 3e6, 5e6, 8e6, 10e6, m.F13, 15e6])
FIX_AMP, RFO_AMP, TANK_AMP, COUPLE_AMP, CHECK_AMP = 0.5, 0.2, 1.0, 0.5, 0.5

SHIFTS = {
    "piece": "A finished piece (tag in its foot, metal middle) centred on the square",
    "base": "The board set down on the printed PLA base (compare with the board on plain spacers)",
    "plain-tag-brass": "PLAIN NFC sticker + brass slug, centred (expected to fail; the baseline)",
    "onmetal-brass-0": "On-metal tag + brass slug, 0 mm gap, centred",
    "onmetal-brass-3": "On-metal tag + 3 mm plastic + brass slug, centred",
    "onmetal-alone": "On-metal tag alone, centred",
    "cup-316l": "On-metal tag + 3 mm plastic + 316L cup, centred",
    "cup-brass": "On-metal tag + 3 mm plastic + brass cup (same shape), centred",
    "pawn-slug": "Pawn: tag + 3 mm + short slug, centred",
    "king-slug": "King: tag + 3 mm + tall slug of the SAME diameter, centred",
    "pawn-taper": "Tapered pawn middle at its real height (metal starts about 6 mm up), centred",
    "magnet": "SRP4020TA with its 6 x 3 mm magnet, 3.9 mm outside the coil copper (18.9 mm from coil centre)",
    "esp32-13": "ESP32-S3 module, 13 mm outside the coil copper (28 mm from coil centre)",
    "esp32-5": "ESP32-S3 module, 5 mm outside the coil copper (20 mm from coil centre)",
    "pads": "Bare copper pads (stand-in for J3), 4 mm outside the coil copper (19 mm from centre)",
    "speaker": "KLJ-01304T speaker, 21 mm outside the coil copper (36 mm from coil centre)",
    "custom": "Your own object (note what and where when asked)",
}


def refs(sq):
    n = READER[sq]
    r = lambda stem, i: f"{stem}{n}{i:02d}"
    return {"pads": r("AE", 1), "R": (r("R", 1), r("R", 2)), "L": (r("L", 1), r("L", 2)),
            "RFI": (r("C", 13), r("C", 14))}


def other(sq):
    return [s for s in SQUARES if s != sq]


class UI:
    def __init__(self, auto=False):
        self.auto = auto

    def say(self, text=""):
        print(text, flush=True)

    def pause(self, text):
        self.say("\n>> " + text)
        if not self.auto:
            input("   press Enter when ready (Ctrl+C to stop) ")

    def ask(self, text, default="", cast=str):
        if self.auto:
            return default
        while True:
            s = input(f"?  {text}" + (f" [{default}]" if default not in ("", None) else "") + ": ").strip()
            if not s:
                return default
            try:
                return cast(s)
            except ValueError:
                self.say("   not a number, try again")

    def yes(self, text, default=True):
        if self.auto:
            return default
        s = input(f"?  {text} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
        return default if not s else s.startswith("y")

    def safe(self, text):
        """a safety confirmation: never assumed (--auto only exists with the simulated bench)"""
        if self.auto:
            return True
        return input(f"!! {text}  Type yes to continue: ").strip().lower() == "yes"


class Session:
    def __init__(self, name, sim):
        self.sim = sim
        self.dir = os.path.join(LAB, "_sim", name) if sim else os.path.join(LAB, name)
        os.makedirs(os.path.join(self.dir, "raw"), exist_ok=True)
        self.path = os.path.join(self.dir, "results.json")
        self.res = json.load(open(self.path, encoding="utf-8")) if os.path.exists(self.path) else {}

    def save(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(self.res, fh, indent=1)

    def put(self, section, key, value):
        value = dict(value, time=time.strftime("%Y-%m-%d %H:%M:%S"))
        self.res.setdefault(section, {})[key] = value
        self.save()

    def get(self, section, key=None):
        s = self.res.get(section, {})
        return s if key is None else s.get(key)

    def log(self, command, square, label, quantity, value, unit="", note=""):
        p = os.path.join(self.dir, "log.csv")
        new = not os.path.exists(p)
        with open(p, "a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["time", "simulated", "command", "square", "label", "quantity", "value", "unit", "note"])
            if isinstance(value, float):
                value = f"{value:.6g}"
            w.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), int(self.sim), command, square, label, quantity, value, unit, note])

    def log_dict(self, command, square, label, d, note=""):
        for k, v in d.items():
            if isinstance(v, (int, float, str, bool)) and k != "time":
                self.log(command, square, label, k, v, "", note)

    def raw(self, name, freqs, **cols):
        p = os.path.join(self.dir, "raw", f"{time.strftime('%Y%m%d-%H%M%S')}_{name}.csv")
        with open(p, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["freq_Hz"] + [f"{k}_{part}" for k in cols for part in ("re", "im")])
            for i, f in enumerate(freqs):
                w.writerow([f"{f:.3f}"] + [f"{x:.9e}" for k in cols for x in (cols[k][i].real, cols[k][i].imag)])

    def touchstone(self, name, freqs, S, comment):
        if self.sim:
            comment = "SIMULATED - not a measurement\n" + comment
        ns.write_touchstone(os.path.join(self.dir, name), freqs, S, comment)


class Bench:
    def __init__(self, args):
        self.args, self.ui = args, UI(args.auto)
        self.s = Session(args.session, args.sim or args.demo)      # fake data never lands among real results
        self._dev = None
        p = os.path.join(SIM_DIR, "predictions.json")
        self.pred = json.load(open(p)) if os.path.exists(p) else {}

    @property
    def dev(self):
        if self._dev is None:
            if self.args.sim:
                from ad2_sim import SimAD2
                self._dev = SimAD2(SIM_DIR)
            else:
                from ad2_device import AD2
                self.ui.say("Opening the AD2 ...")
                self._dev = AD2(demo=self.args.demo)
            self.ui.say(f"Device: {self._dev.name}")
        return self._dev

    def close(self):
        if self._dev is not None:
            self._dev.close()
            self._dev = None

    # ------------------------------------------------------------------ shared steps
    def unpowered(self):
        """before the wave generator touches the board"""
        if not self.ui.safe("Is the test board's USB-C unplugged AND the ST-Link disconnected?"):
            raise Stop("Not confirmed, nothing was driven.")
        self.dev.awg_off()
        self.dev.hint("idle")
        v1, v2, _ = self.dev.capture()
        for name, v in (("CH1", v1), ("CH2", v2)):
            if abs(v.mean()) > 0.15 or np.ptp(v) > 0.2:
                if not self.ui.safe(f"{name} already sees {v.mean():+.2f} V dc, {np.ptp(v):.2f} Vpp with W1 off. "
                                    "Check nothing is powered."):
                    raise Stop("Stopped on the idle-signal check.")

    def sweep(self, freqs, amp, label):
        H = np.zeros(len(freqs), complex)
        clipped, weak = False, 0
        try:
            for i, f in enumerate(freqs):
                a1, a2, c = self.dev.measure(float(f), amp, self.args.avg)
                H[i] = a2 / a1 if a1 else 0
                clipped |= c
                weak += abs(a1) < 0.15 * amp
                if not self.ui.auto:
                    print(f"\r   {label}: {i + 1}/{len(freqs)}  {f / 1e6:7.3f} MHz ", end="", flush=True)
        finally:
            self.dev.awg_off()
        if not self.ui.auto:
            print()
        if clipped:
            self.ui.say("   WARNING: a scope channel clipped; check the wiring (and --avg is not the problem).")
        if weak > len(freqs) // 4:
            self.ui.say("   WARNING: CH1 hardly sees W1. Check the yellow (W1), orange (1+) and ground wires.")
        return H

    def cal(self):
        p = os.path.join(self.s.dir, "cal.npz")
        if not os.path.exists(p):
            raise Stop("No calibration in this session yet: run 'cal' first (fixture A).")
        if not self.s.res.get("cal_valid"):
            if not self.ui.yes("The wires may have moved since fixture A was calibrated. Use the old calibration anyway?", False):
                raise Stop("Run 'cal' again with fixture A wired up.")
        return dict(np.load(p))

    def fixture_z(self, cal, freqs, amp, label):
        H = self.sweep(freqs, amp, label)
        idx = np.array([int(np.argmin(abs(cal["F"] - f))) for f in freqs])
        Z = m.osl(H, cal["open"][idx], cal["short"][idx], cal["load"][idx], freqs,
                  float(cal["r_load"]), float(cal["l_load"]), float(cal["l_short"]))
        self.s.raw(label.replace(" ", "_"), freqs, H=H, Z=Z)
        return Z

    def moved(self):
        self.s.res["cal_valid"] = False
        self.s.save()

    def sim_coil(self, sq):
        return self.pred.get("coils", {}).get(sq, {}).get("probeA", {})

    def coil_z(self, sq, freqs):
        """coil impedance for corrections: this session's measurement, else the simulation"""
        p = os.path.join(self.s.dir, f"coil_{sq}.s1p")
        if os.path.exists(p):
            F, S, z0 = ns.read_touchstone(p)
            Z = z0 * (1 + S[:, 0, 0]) / (1 - S[:, 0, 0])
            src = "measured"
        else:
            cur = np.load(os.path.join(SIM_DIR, "curves.npz"))
            F, Z, src = cur["F"], cur[f"coil_{sq}"], "SIMULATED"
        w = 2 * np.pi * freqs
        L = np.interp(freqs, F, Z.imag / (2 * np.pi * F))
        L = np.where(freqs < F[0], Z[0].imag / (2 * np.pi * F[0]), L)
        return np.interp(freqs, F, Z.real) + 1j * w * L, src

    # ------------------------------------------------------------------ commands
    def check(self):
        ui, _ = self.ui, self.dev                         # open the AD2 first: a missing one shows at once
        ui.pause("Wiring check, NO test board. Join W1 (yellow), 1+ (orange) and 2+ (blue) together;\n"
                 "   join 1- (orange/white), 2- (blue/white) and a ground (black) together.")
        self.dev.hint("loop")
        ok = True
        for f in (100e3, 1e6, m.F13):
            a1, a2, _ = self.dev.measure(f, CHECK_AMP, self.args.avg)
            h = a2 / a1
            good = abs(abs(h) - 1) < 0.08 and abs(a1) > 0.15 * CHECK_AMP
            ok &= good
            ui.say(f"   {f / 1e6:6.2f} MHz: CH1 {abs(a1):.3f} V, CH2/CH1 {abs(h):.3f} at {math.degrees(np.angle(h)):+.1f} deg  "
                   f"{'ok' if good else 'CHECK WIRING'}")
            self.s.log("check", "", f"{f:.0f}", "ch2_over_ch1", float(abs(h)))
        self.dev.awg_off()
        ui.say("Wiring check passed." if ok else "Wiring check FAILED.")
        self.moved()
        return ok

    def calibrate(self):
        ui, a = self.ui, self.args
        self.unpowered()
        r_load = ui.ask("Resistance of your load tail, measured with a multimeter (ohm)", 49.9, float)
        data = {}
        want = {"open": (0.85, 1.15), "short": (0.0, 0.2), "load": (0.35, 0.65)}
        text = {"open": "OPEN: plug the open tail into fixture A's DUT socket (ends apart, touching nothing).",
                "short": "SHORT: plug in the short tail.",
                "load": "LOAD: plug in the load tail."}
        for name in ("open", "short", "load"):
            while True:
                ui.pause(text[name])
                self.dev.hint("fixture", dut=name, r_load=r_load,
                              l=(a.l_short_nh if name == "short" else a.l_load_nh) * 1e-9)
                H = self.sweep(CAL_F, FIX_AMP, f"cal {name}")
                h0 = abs(H[0])
                lo, hi = want[name]
                if lo <= h0 <= hi:
                    break
                ui.say(f"   At 100 kHz |CH2/CH1| is {h0:.3f}; the {name} standard should give {lo} to {hi}.")
                if ui.auto or not ui.yes("Redo this standard?", True):
                    break
            data[name] = H
        np.savez(os.path.join(self.s.dir, "cal.npz"), F=CAL_F, r_load=r_load, l_load=a.l_load_nh * 1e-9,
                 l_short=a.l_short_nh * 1e-9, **data)
        self.s.res["cal_valid"] = True
        self.s.save()
        ui.pause("Check: unplug and plug the SHORT tail in again.")
        self.dev.hint("fixture", dut="short", l=a.l_short_nh * 1e-9)
        f = np.array([1e6, m.F13])
        Z = self.fixture_z(self.cal(), f, FIX_AMP, "cal check")
        err = Z - 2j * np.pi * f * a.l_short_nh * 1e-9
        ui.say(f"   re-seated short reads {abs(err[0]) * 1e3:.0f} mohm off at 1 MHz, {abs(err[1]) * 1e3:.0f} mohm at 13.56 MHz "
               "(under about 30 mohm is good; the coil's resistance is about 450 mohm)")
        self.s.put("cal", "fixtureA", {"r_load": r_load, "l_short_nH": a.l_short_nh, "l_load_nH": a.l_load_nh,
                                       "reseat_1MHz_mohm": abs(err[0]) * 1e3, "reseat_13MHz_mohm": abs(err[1]) * 1e3})
        self.s.log_dict("cal", "", "fixtureA", self.s.get("cal", "fixtureA"))

    def coil(self, sq, state="bare", reps=3):
        ui, r = self.ui, refs(sq)
        cal = self.cal()
        self.unpowered()
        extra = {"bare": "Nothing on the square.", "piece": "Piece centred on the square (top face).",
                 "base": "Board on the PLA base."}.get(state, state)
        ui.pause(f"Coil {sq}, fixture A. Damping resistors {r['R'][0]} and {r['R'][1]} LIFTED.\n"
                 f"   Coil tail on the two pads of {r['pads']}, plugged into the DUT socket. {extra}")
        Zs = []
        for k in range(reps):
            if k:
                ui.pause(f"Repeat {k + 1} of {reps}: unplug the tail and plug it in again.")
            self.dev.hint("fixture", dut="coil", sq=sq, obj=None if state == "bare" else ("far" if state == "base" else state))
            Zs.append(self.fixture_z(cal, COIL_F, FIX_AMP, f"coil {sq} {state} {k + 1}"))
        Z = np.mean(Zs, axis=0)
        num = m.coil_numbers(COIL_F, Z)
        each = [m.coil_numbers(COIL_F, z) for z in Zs]
        num["L_spread_nH"] = float(np.ptp([e["L_1MHz_nH"] for e in each]))
        num["R_spread_mohm"] = float(np.ptp([e["R_1MHz_mohm"] for e in each]))
        num = {k: float(v) for k, v in num.items()}
        name = f"coil_{sq}.s1p" if state == "bare" else f"coil_{sq}_{state}.s1p"
        S = ((Z - 50) / (Z + 50)).reshape(-1, 1, 1)
        self.s.touchstone(name, COIL_F, S, f"AD2 probe A, coil {sq}, {state}, mean of {reps}")
        self.s.put("coil", f"{sq}:{state}", num)
        self.s.log_dict("coil", sq, state, num)
        sim = self.sim_coil(sq)
        ui.say(f"\n   {sq} ({state})            AD2        sim (bare)")
        for key, label in (("L_1MHz_nH", "L at 1 MHz, nH"), ("R_1MHz_mohm", "R at 1 MHz, mohm"), ("L_13MHz_nH", "L at 13.56 MHz, nH")):
            ui.say(f"   {label:22s}{num[key]:9.1f}   {sim.get(key, float('nan')):9.1f}")
        ui.say(f"   spread over {reps}: L {num['L_spread_nH']:.1f} nH, R {num['R_spread_mohm']:.0f} mohm")
        ui.say(f"   (Q read straight from this sweep, {num['Q_13MHz_direct']:.0f}, is unreliable: use the 'q' step.)")
        if state != "bare" and self.s.get("coil", f"{sq}:bare"):
            d = num["L_13MHz_nH"] - self.s.get("coil", f"{sq}:bare")["L_13MHz_nH"]
            ui.say(f"   L change against bare: {d:+.1f} nH")

    def tank(self, label):
        avg = max(2, self.args.avg // 2)
        keep, self.args.avg = self.args.avg, avg
        try:
            f = np.linspace(11e6, 17e6, 121)
            H = self.sweep(f, TANK_AMP, f"{label} find")
            k = int(np.argmax(np.abs(H)))
            if k in (0, len(f) - 1):
                raise Stop(f"No resonance between 11 and 17 MHz (largest at {f[k] / 1e6:.2f}). Check fixture B and Cres.")
            bw = max(m.half_power_width(f, np.abs(H)), 60e3)
            span = min(max(4 * bw, 0.3e6), 2.5e6)
            f = np.linspace(f[k] - span, f[k] + span, 121)
            H = self.sweep(f, TANK_AMP, f"{label} fine")
        finally:
            self.args.avg = keep
        fit = m.fit_resonance(f, H)
        self.s.raw(label.replace(" ", "_"), f, H=H)
        if fit["residual"] > 0.03 or not 5 < fit["Q"] < 400:
            self.ui.say(f"   WARNING: poor resonance fit (residual {fit['residual'] * 100:.1f} %, Q {fit['Q']:.0f}).")
        return fit

    def q(self, sq):
        ui, r = self.ui, refs(sq)
        self.unpowered()
        self.moved()
        ui.pause(f"Q of coil {sq}, FIXTURE B (tank). {r['R'][0]} and {r['R'][1]} still LIFTED.\n"
                 f"   Plug {sq}'s coil tail into fixture B. Nothing on the square.")
        self.dev.hint("tank", sq=sq)
        fit = self.tank(f"q {sq}")
        q13 = m.q_at_13(fit["Q"], fit["f0_Hz"], self.args.cap_q)
        out = {"f0_MHz": fit["f0_Hz"] / 1e6, "Q_measured": fit["Q"], "Q_13MHz": q13, "assumed_cap_Q": self.args.cap_q,
               "fit_residual_percent": fit["residual"] * 100, "Q_from_3dB_width": fit["f0_Hz"] / fit["bw_3dB_Hz"]}
        self.s.put("q", sq, out)
        self.s.log_dict("q", sq, "bare", out)
        with open(os.path.join(self.s.dir, f"coil_{sq}.q.json"), "w") as fh:
            json.dump({"Q_13MHz": q13, "f0_MHz": out["f0_MHz"]}, fh)
        ui.say(f"\n   {sq}: resonance {out['f0_MHz']:.3f} MHz, Q {fit['Q']:.1f} as measured, "
               f"{q13:.1f} for the coil at 13.56 MHz (sim {self.sim_coil(sq).get('Q_13MHz', float('nan')):.0f})")

    def shift(self, sq, preset):
        ui, r = self.ui, refs(sq)
        text = SHIFTS[preset]
        note = ui.ask("Note (which tag, which part, distance...)", "")
        self.unpowered()
        self.moved()
        ui.pause(f"Shift test '{preset}' on {sq}, FIXTURE B. {r['R'][0]}/{r['R'][1]} lifted, tail plugged in.\n"
                 "   Board components-DOWN on plastic spacers, so objects sit on the playing face.\n"
                 "   First WITHOUT the object (keep it 30 cm away).")
        self.dev.hint("tank", sq=sq)
        a = self.tank(f"shift {sq} {preset} before")
        ui.pause(f"Now add it: {text}")
        self.dev.hint("tank", sq=sq, obj="far" if preset in ("base", "speaker", "esp32-13", "pads", "magnet") else preset)
        b = self.tank(f"shift {sq} {preset} with")
        ui.pause("Take it away again (30 cm).")
        self.dev.hint("tank", sq=sq)
        c = self.tank(f"shift {sq} {preset} after")
        coil = self.s.get("coil", f"{sq}:bare")
        L = coil["L_13MHz_nH"] if coil else self.sim_coil(sq).get("L_13MHz_nH", 805.0)
        out = m.shift(a, b, c, L)
        out = {k: float(v) for k, v in out.items()}
        out["note"] = note
        out["L_used"] = "measured" if coil else "simulated"
        self.s.put("shift", f"{sq}:{preset}", out)
        self.s.log_dict("shift", sq, preset, out, note)
        ui.say(f"\n   {preset} on {sq}: {out['df_kHz']:+.0f} kHz (L {out['dL_percent']:+.2f} %, {out['dL_nH']:+.1f} nH), "
               f"Q {out['Q_base']:.0f} -> {out['Q_with']:.0f}, R {out['dR_mohm']:+.0f} mohm; drift {out['drift_kHz']:+.1f} kHz")
        if abs(out["drift_kHz"]) > max(5.0, 0.2 * abs(out["df_kHz"])):
            ui.say("   The baseline moved by a lot between before and after: tape the wires down and repeat.")

    def couple(self, a, b):
        ui = self.ui
        if a == b:
            raise Stop("Pick two different squares.")
        self.unpowered()
        self.moved()
        ui.pause(f"Coupling {a} - {b}. Damping resistors lifted on BOTH ({', '.join(refs(a)['R'] + refs(b)['R'])}).\n"
                 f"   {a}'s tail in fixture A's DUT socket; MOVE 1+ (orange) to the DUT+ pin, 1- stays on DUT-.\n"
                 f"   Take 2+ and 2- off the fixture and plug them onto {b}'s tail plug: 2+ (blue) to pad 1, "
                 "2- (blue/white) to pad 2.\n   Keep the blue pair apart from the orange and yellow wires.")
        self.dev.hint("couple", a=a, b=b, reversed=False)
        Hn = self.sweep(COUPLE_F, COUPLE_AMP, f"couple {a}-{b} normal")
        ui.pause(f"SWAP the two blue wires on {b}'s plug (2+ to pad 2, 2- to pad 1). Move nothing else.")
        self.dev.hint("couple", a=a, b=b, reversed=True)
        Hr = self.sweep(COUPLE_F, COUPLE_AMP, f"couple {a}-{b} reversed")
        H, floor = (Hn - Hr) / 2, (Hn + Hr) / 2           # only the real coupling flips with the wires
        w = 2 * np.pi * COUPLE_F
        Z11, src1 = self.coil_z(a, COUPLE_F)
        Z22, src2 = self.coil_z(b, COUPLE_F)
        y = 1 / 1.04e6 + 1j * w * self.args.c_probe_pf * 1e-12
        Z21 = H * (1 + Z22 * y) * Z11                     # undo the scope's load on the second coil
        L1, L2 = Z11.imag / w, Z22.imag / w
        k = (Z21 / (1j * w)).real / np.sqrt(L1 * L2)
        S = m.two_port_s(Z11, Z21, Z22)
        self.s.raw(f"couple_{a}_{b}", COUPLE_F, H_normal=Hn, H_reversed=Hr, Z21=Z21)
        self.s.touchstone(f"pair_{a}_{b}.s2p", COUPLE_F, S, f"AD2 coupling {a} (port 1) - {b} (port 2), resistors lifted; "
                          f"Z11 {src1}, Z22 {src2}, probe {self.args.c_probe_pf} pF")
        i2, i13 = int(np.argmin(abs(COUPLE_F - 2e6))), int(np.argmin(abs(COUPLE_F - m.F13)))
        out = {"k_2MHz": float(k[i2]), "k_13MHz": float(k[i13]), "S21_dB_13MHz": float(20 * np.log10(abs(S[i13, 1, 0]))),
               "crosstalk_vs_signal_13MHz_percent": float(100 * abs(floor[i13]) / max(abs(H[i13]), 1e-12)),
               "coil_Z_source": f"{src1}/{src2}", "c_probe_pF": self.args.c_probe_pf}
        self.s.put("couple", f"{a}-{b}", out)
        self.s.log_dict("couple", f"{a}-{b}", "", out)
        sim = self.pred.get("pairs", {}).get(f"{a}-{b}") or self.pred.get("pairs", {}).get(f"{b}-{a}") or {}
        ui.say(f"\n   {a}-{b}: k {out['k_2MHz']:+.4f} at 2 MHz, {out['k_13MHz']:+.4f} at 13.56 MHz (sim {sim.get('k_13MHz', float('nan')):+.4f})")
        ui.say(f"   S21 at 13.56 MHz {out['S21_dB_13MHz']:.1f} dB (sim {sim.get('S21_dB_13MHz', float('nan')):.1f}); "
               f"cancelled crosstalk was {out['crosstalk_vs_signal_13MHz_percent']:.0f} % of the signal")
        if out["k_13MHz"] > 0:
            ui.say("   k came out positive; these coils should give a negative k. A coil's two wires are probably swapped.")

    def match(self, sq):
        coil, q = self.s.get("coil", f"{sq}:bare"), self.s.get("q", sq)
        if not coil or not q:
            raise Stop(f"Need both 'coil {sq}' and 'q {sq}' first.")
        fres = (self.sim_coil(sq).get("f_res_MHz") or 183.0) * 1e6
        out = m.st_inputs(coil["L_1MHz_nH"] * 1e-9, coil["R_1MHz_mohm"] / 1e3, q["Q_13MHz"], fres)
        if out["R_P_at_fres_kohm"] is None:
            raise Stop(f"Measured Q {q['Q_13MHz']:.0f} is above what R at 1 MHz allows ({out['Q_max_from_R_SDC']:.0f}). "
                       "Re-check R (contact resistance) and Q.")
        self.s.put("match", sq, out)
        self.s.log_dict("match", sq, "ST tool inputs", out)
        u = self.ui
        u.say(f"\n   Type into ST's matching tool for {sq}:")
        u.say(f"   L_ANT      {out['L_ANT_nH']:.0f} nH\n   R_SDC      {out['R_SDC_mohm']:.0f} mohm")
        u.say(f"   f_RES      {out['f_RES_MHz']:.0f} MHz   (SIMULATED: the AD2 cannot reach it)")
        u.say(f"   R_P@fres   {out['R_P_at_fres_kohm']:.2f} kohm  (worked back so the tool's Q equals your Q of {q['Q_13MHz']:.0f})")
        u.say("   Target Q about 20, EMC inductor 270 nH (see test plan, Step 3).")

    def rfo(self, sq, label="as fitted"):
        ui, r = self.ui, refs(sq)
        cal = self.cal()
        self.unpowered()
        ui.pause(f"Probe B, {sq}, fixture A. Damping resistors FITTED again.\n"
                 f"   RFO tail on the chip-side pads of {r['L'][0]} (DUT+) and {r['L'][1]} (DUT-). Plug into the DUT socket.")
        self.dev.hint("fixture", dut="rfo", sq=sq)
        Z = self.fixture_z(cal, RFO_F, RFO_AMP, f"rfo {sq}")
        z13 = m.at(m.F13, RFO_F, Z)
        k = int(np.argmax(Z.real))
        out = {"R_13MHz": float(z13.real), "X_13MHz": float(z13.imag), "peak_R_ohm": float(Z.real[k]),
               "peak_f_MHz": float(RFO_F[k] / 1e6), "label": label}
        tr = ui.ask("Target resistance from Step 3, ohm (Enter to skip)", "", float)
        if tr != "":
            out["target_R"] = tr
            out["target_X"] = ui.ask("Target reactance, ohm", 0.0, float)
        self.s.touchstone(f"rfo_{sq}.s1p", RFO_F, ((Z - 50) / (Z + 50)).reshape(-1, 1, 1), f"AD2 probe B {sq}, {label}")
        self.s.put("rfo", f"{sq}:{label}", out)
        self.s.log_dict("rfo", sq, label, out)
        sim = self.pred.get("rfo", {}).get(sq, {})
        ui.say(f"\n   {sq} RFO1-RFO2 at 13.56 MHz: {z13.real:.1f} {z13.imag:+.1f}j ohm; peak R {out['peak_R_ohm']:.0f} ohm "
               f"at {out['peak_f_MHz']:.2f} MHz")
        if sim:
            ui.say(f"   sim with the demo-board values: {sim['Z_13MHz'][0]:.1f} {sim['Z_13MHz'][1]:+.1f}j ohm, "
                   f"peak {sim['peak_R_ohm']:.0f} ohm at {sim['peak_f_MHz']:.2f} MHz")

    def manual(self, cmd, sq, label, text, ok=None, unit="", default=""):
        """one typed-in reading; ok(value) -> pass/fail"""
        v = self.ui.ask(text + " (Enter to skip)", default, float)
        if v == "":
            return None
        verdict = "" if ok is None else ("PASS" if ok(v) else "FAIL")
        if verdict:
            self.ui.say("   " + verdict)
        self.s.put(cmd, f"{sq}:{label}", {"value": v, "unit": unit, "verdict": verdict})
        self.s.log(cmd, sq, label, "value", v, unit, verdict)
        return v

    def yesno(self, cmd, sq, label, text):
        if self.ui.auto:
            return
        s = input(f"?  {text} [y/n, Enter to skip]: ").strip().lower()
        if s:
            verdict = "PASS" if s.startswith("y") else "FAIL"
            self.s.put(cmd, f"{sq}:{label}", {"value": s, "unit": "", "verdict": verdict})
            self.s.log(cmd, sq, label, "answer", s, "", verdict)

    def power(self):
        ui = self.ui
        self.dev.awg_off()
        ui.say("\nPower-up (test plan Step 5). The wave generator stays OFF.")
        if not ui.safe("Is W1 (yellow) disconnected from everything, and fixtures A and B unplugged from the board?"):
            raise Stop("Not confirmed.")
        self.moved()
        ui.say("Board still unpowered, multimeter:")
        self.manual("power", "board", "R 5V-GND", "Resistance +5V (U2 pin 1) to GND (U2 tab), ohm", lambda v: v > 100, "ohm")
        self.manual("power", "board", "R 3V3-GND", "Resistance +3V3 (U2 pin 3) to GND, ohm", lambda v: v > 100, "ohm")
        ui.pause("Scope: 1+ (orange) to U2 pin 1 (+5V), 2+ (blue) to U2 pin 3 (+3V3), 1- and 2- to the U2 tab (GND).\n"
                 "   Clip the wires on without bridging pins, THEN plug USB-C in (current limit about 300 mA).")
        self.dev.hint("rails")
        # coarse on the 50 V range, then the fine 5 V range shifted onto each rail (either offset sign, checked)
        c1, c2, _ = self.dev.capture(fs=1e6, ranges=(50.0, 50.0))
        coarse = (float(c1.mean()), float(c2.mean()))
        fine = False
        for sign in (1, -1):
            offs = (sign * coarse[0], sign * coarse[1])
            v1, v2, _ = self.dev.capture(fs=1e6, offsets=offs)
            fine = abs(v1.mean() - coarse[0]) < 0.4 and abs(v2.mean() - coarse[1]) < 0.4
            if fine:
                break
        if fine:
            n1, n2, _ = self.dev.capture(fs=100e6, offsets=offs)
        else:
            v1, v2 = c1, c2
            n1, n2, _ = self.dev.capture(fs=100e6, ranges=(50.0, 50.0))
        out = {"V5_dc": float(v1.mean()), "V3V3_dc": float(v2.mean()), "V5_ripple_mVpp": float(np.ptp(n1) * 1e3),
               "V3V3_ripple_mVpp": float(np.ptp(n2) * 1e3), "range": "5 V" if fine else "50 V (coarse)"}
        out["V3V3_verdict"] = "PASS" if 3.25 <= out["V3V3_dc"] <= 3.35 else "CHECK (confirm with a multimeter)"
        self.s.put("rails", "board", out)
        self.s.log_dict("power", "board", "rails", out)
        ui.say(f"   +5V {out['V5_dc']:.3f} V (ripple {out['V5_ripple_mVpp']:.0f} mVpp), +3V3 {out['V3V3_dc']:.3f} V "
               f"(ripple {out['V3V3_ripple_mVpp']:.0f} mVpp): {out['V3V3_verdict']}")
        self.manual("power", "board", "idle current", "Idle supply current, mA", None, "mA")
        self.yesno("power", "board", "MCU read", "Did STM32CubeProgrammer read the STM32?")
        self.yesno("power", "board", "serial", "Test program flashed and serial text seen?")
        for sq in SQUARES:
            self.yesno("power", sq, "reader ID", f"Reader {sq} answers its identity register?")

    def field(self, sq):
        ui, r = self.ui, refs(sq)
        self.dev.awg_off()
        if not ui.safe("Board powered, field control from firmware. Is W1 (yellow) disconnected from the board?"):
            raise Stop("Not confirmed.")
        self.moved()
        ui.say("\nNOTE: with flywires the AD2 reads LOW at 13.56 MHz and its input loads the node. These AD2 numbers show\n"
               "trends only. The pass limits (RFO 6.0 V peak, RFI 3 Vpp) need a real oscilloscope with a 10x probe.")
        for tag in ("no tag", "with tag"):
            ui.pause(f"Field ON for {sq} only, {tag}. 1+ to {r['L'][0]} chip-side pad (RFO1), 2+ to {r['L'][1]} chip-side pad\n"
                     "   (RFO2), 1- and 2- to GND. Do not slip between pads.")
            self.dev.hint("field", tag=tag == "with tag")
            v1, v2, fs = self.dev.capture(fs=100e6, ranges=(50.0, 50.0))
            out = {"RFO1_peak_V_reads_low": float(np.abs(v1 - v1.mean()).max()), "RFO2_peak_V_reads_low": float(np.abs(v2 - v2.mean()).max()),
                   "RFO1_13MHz_V": float(abs(m.sine_fit(v1, fs, m.F13)[0])), "RFO2_13MHz_V": float(abs(m.sine_fit(v2, fs, m.F13)[0]))}
            self.s.put("field", f"{sq}:RFO {tag}", out)
            self.s.log_dict("field", sq, f"RFO {tag}", out)
            ui.say("   AD2 (reads low): " + ", ".join(f"{k.replace('_reads_low', '')} {v:.2f}" for k, v in out.items()))
            if max(out["RFO1_peak_V_reads_low"], out["RFO2_peak_V_reads_low"]) > 3.5:
                ui.say("   !! Already high even reading low. Turn the field off and check with a real scope.")
            self.manual("field_scope", sq, f"RFO peak {tag}", f"Real scope RFO peak, {tag}, V", lambda v: v < 6.0, "V")
        ui.pause(f"RFI: 1+ to {r['RFI'][0]} pad on RFI1, 2+ to {r['RFI'][1]} pad on RFI2, 1- and 2- to GND.")
        self.dev.hint("field")
        v1, v2, _ = self.dev.capture(fs=100e6)
        out = {"RFI1_Vpp_reads_low": float(np.ptp(v1)), "RFI2_Vpp_reads_low": float(np.ptp(v2))}
        self.s.put("field", f"{sq}:RFI", out)
        self.s.log_dict("field", sq, "RFI", out)
        ui.say(f"   AD2 (reads low): RFI1 {out['RFI1_Vpp_reads_low']:.2f} Vpp, RFI2 {out['RFI2_Vpp_reads_low']:.2f} Vpp")
        self.manual("field_scope", sq, "RFI Vpp", "Real scope RFI level, Vpp", lambda v: v < 3.0, "Vpp")
        self.manual("field_scope", sq, "supply current", "Supply current with the field on, mA (driver limit 180)", lambda v: v < 180, "mA")

    def read_tests(self, sq):
        side = ["north", "east", "south", "west"]
        t = {"centre": [("centre", "Piece centred", 1.0)],
             "off-centre": [(f"off {d} mm {s}", f"{d} mm off centre, {s}", 1.0 if d == 10 else None) for d in (5, 10) for s in side],
             "edge": [(f"edge {s}", f"Foot touching the {s} edge (reads on its own square)", None) for s in side],
             "height": [(f"height {h} mm", f"{h} mm plastic spacer under the piece", None) for h in (2, 5, 10)],
             "crosstalk": [(f"field on {o}", f"Piece on {sq}, field on {o} only (reads there should be 0)", 0.0) for o in other(sq)],
             "two-fields": [(f"with field on {o}", f"Piece on {sq}, fields on {sq} and {o}", None) for o in other(sq)],
             "tags": [(k, SHIFTS[k], None) for k in ("plain-tag-brass", "onmetal-brass-0", "onmetal-brass-3", "onmetal-alone",
                                                     "cup-316l", "cup-brass", "pawn-slug", "king-slug", "pawn-taper")],
             "interference": [(k, SHIFTS[k], None) for k in ("magnet", "esp32-13", "pads", "speaker")]}
        extras = ["two-tags", "scan-speed", "real-use"]
        ui = self.ui
        ui.say("\nStep 6 read tests (typed in from your firmware). Groups: " + ", ".join(list(t) + extras))
        only = self.args.only or ui.ask("Which group (Enter for all)", "")
        for group, items in t.items():
            if only and group != only:
                continue
            ui.say(f"\n-- {group} ({sq})")
            for key, text, need in items:
                s = ui.ask(f"{text}: reads/attempts, e.g. 100/100 (Enter to skip)", "")
                if not s:
                    continue
                try:
                    n, d = (int(x) for x in (s.split("/") + ["100"])[:2])
                    rate = n / d
                except (ValueError, ZeroDivisionError):
                    ui.say("   not understood, skipped")
                    continue
                verdict = "" if need is None else ("PASS" if rate == need else "FAIL")
                note = ui.ask("Note (neighbour reads, tag type...)", "")
                self.s.put("reads", f"{sq}:{group}:{key}", {"reads": n, "attempts": d, "verdict": verdict, "note": note})
                self.s.log("reads", sq, f"{group}: {key}", "reads/attempts", f"{n}/{d}", "", f"{verdict} {note}".strip())
                if verdict:
                    ui.say("   " + verdict)
        if only in ("", "two-tags"):
            self.yesno("reads", sq, "two-tags", "Two pieces on one square: both IDs found?")
        if only in ("", "scan-speed"):
            self.manual("reads", sq, "scan one read ms", "Time for one read, ms", None, "ms")
            self.manual("reads", sq, "scan four ms", "Full pass of all four squares, ms (64 squares must be under about 1000)",
                        lambda v: v * 16 < 1000, "ms")
        if only in ("", "real-use"):
            for key, text in (("hand", "A hand over the board: nothing changes?"), ("ring", "A ring or watch near: nothing changes?"),
                              ("on-base", "Board on its base: nothing changes?")):
                self.yesno("reads", sq, f"real-use {key}", text)

    def report(self):
        r, L = self.s.res, []
        L.append("# NFC 2x2 test results (Analog Discovery 2)")
        if self.s.sim:
            L.append("\n**SIMULATED BENCH - NOT MEASUREMENTS.**")
        L.append(f"\nSession `{os.path.basename(self.s.dir)}`, written {time.strftime('%Y-%m-%d %H:%M')}.\n")

        def table(head, rows):
            if not rows:
                L.append("Nothing recorded yet.\n")
                return
            L.append("| " + " | ".join(head) + " |")
            L.append("|" + "---|" * len(head))
            L.extend("| " + " | ".join(str(c) for c in row) + " |" for row in rows)
            L.append("")

        def f(d, k, fmt="{:.1f}"):
            return fmt.format(d[k]) if d and d.get(k) is not None else "-"

        L.append("## Bare coils (Step 2)\n")
        rows = []
        for sq in SQUARES:
            c, q, mt, p = self.s.get("coil", f"{sq}:bare"), self.s.get("q", sq), self.s.get("match", sq), self.s.get("coil", f"{sq}:piece")
            if not (c or q):
                continue
            sim = self.sim_coil(sq)
            rows.append([sq, TOP_POUR[sq], f"{f(c, 'L_1MHz_nH', '{:.0f}')} ({f(sim, 'L_1MHz_nH', '{:.0f}')})",
                         f"{f(c, 'R_1MHz_mohm', '{:.0f}')} ({f(sim, 'R_1MHz_mohm', '{:.0f}')})",
                         f"{f(q, 'Q_13MHz', '{:.0f}')} ({f(sim, 'Q_13MHz', '{:.0f}')})",
                         f(mt, "R_P_at_fres_kohm", "{:.2f}"), f(p, "L_13MHz_nH", "{:.0f}")])
        table(["Square", "Top pour", "L 1 MHz nH (sim)", "R 1 MHz mohm (sim)", "Q 13.56 (sim)", "R_P@fres kohm for ST tool", "L with piece nH"], rows)
        L.append("Self-resonance is not measured (beyond the AD2); R_P@fres is worked back from the measured Q.\n")
        L.append("## Coupling (resistors lifted)\n")
        table(["Pair", "k at 2 MHz", "k at 13.56 MHz", "S21 13.56 dB", "sim S21 dB", "crosstalk cancelled %"],
              [[p, f(v, "k_2MHz", "{:+.4f}"), f(v, "k_13MHz", "{:+.4f}"), f(v, "S21_dB_13MHz"),
                f(self.pred.get("pairs", {}).get(p), "S21_dB_13MHz"), f(v, "crosstalk_vs_signal_13MHz_percent", "{:.0f}")]
               for p, v in r.get("couple", {}).items()])
        L.append("## Antenna network at RFO1-RFO2 (Step 4)\n")
        table(["Square : label", "Z at 13.56 MHz ohm", "target ohm", "peak R ohm", "at MHz"],
              [[k, f"{v['R_13MHz']:.1f} {v['X_13MHz']:+.1f}j",
                f"{v['target_R']:.1f} {v['target_X']:+.1f}j" if "target_R" in v else "-", f(v, "peak_R_ohm"), f(v, "peak_f_MHz", "{:.2f}")]
               for k, v in r.get("rfo", {}).items()])
        L.append("## Resonance shifts\n")
        table(["Square : object", "df kHz", "dL %", "Q before", "Q with", "dR mohm", "drift kHz", "note"],
              [[k, f(v, "df_kHz", "{:+.0f}"), f(v, "dL_percent", "{:+.2f}"), f(v, "Q_base", "{:.0f}"), f(v, "Q_with", "{:.0f}"),
                f(v, "dR_mohm", "{:+.0f}"), f(v, "drift_kHz", "{:+.1f}"), v.get("note", "")] for k, v in r.get("shift", {}).items()])
        L.append("## Power-up and field (Step 5)\n")
        rows = [[k, ", ".join(f"{a} {b:.3f}" if isinstance(b, float) else f"{a} {b}" for a, b in v.items() if a != "time")]
                for sec in ("rails", "field") for k, v in r.get(sec, {}).items()]
        rows += [[k, f"{v['value']} {v['unit']} {v['verdict']}"] for sec in ("power", "field_scope") for k, v in r.get(sec, {}).items()]
        table(["Item", "Result"], rows)
        L.append("## Reads (Step 6)\n")
        table(["Square : test", "Result", "Verdict", "Note"],
              [[k, f"{v['reads']}/{v['attempts']}" if "reads" in v else f"{v['value']} {v.get('unit', '')}", v.get("verdict", ""), v.get("note", "")]
               for k, v in r.get("reads", {}).items()])
        p = os.path.join(self.s.dir, "report.md")
        open(p, "w", encoding="utf-8").write("\n".join(L) + "\n")
        self.ui.say(f"Report: {p}")

    def menu(self):
        done = lambda sec, key: "x" if self.s.get(sec, key) else " "
        while True:
            u = self.ui
            u.say(f"\n=== NFC 2x2 tests on the AD2 {'(SIMULATED) ' if self.s.sim else ''}- session {os.path.basename(self.s.dir)} ===")
            u.say("Resistors LIFTED:   check | cal | coil A2 | q A2 | match A2 | couple A2 B2 | shift A2 piece")
            u.say("Resistors FITTED:   rfo A2 | power | field A2 | reads A2")
            u.say("Other:              report | shifts (list objects) | quit")
            u.say("Done:   cal [{}]{}".format("x" if self.s.res.get("cal_valid") else " ", ""))
            for sq in SQUARES:
                u.say(f"        {sq}: coil [{done('coil', sq + ':bare')}] q [{done('q', sq)}] match [{done('match', sq)}]")
            u.say("        pairs: " + "  ".join(f"{a}-{b} [{done('couple', a + '-' + b)}]" for a, b in PAIRS))
            try:
                words = input("> ").split()
            except EOFError:
                return
            if not words:
                continue
            if words[0] in ("quit", "q!", "exit"):
                return
            if words[0] == "shifts":
                for k, v in SHIFTS.items():
                    u.say(f"  {k:18s}{v}")
                continue
            try:
                self.run(words[0], words[1:])
            except Stop as e:
                u.say(f"-- {e}")
            except KeyboardInterrupt:
                u.say("\n-- stopped")
            except (RuntimeError, ValueError, OSError) as e:
                u.say(f"-- error: {e}")
            finally:
                if self._dev is not None:
                    self._dev.awg_off()

    def run(self, cmd, words):
        w = [x.upper() if x.upper() in SQUARES else x for x in words]

        def sq(i):
            if len(w) <= i or w[i] not in SQUARES:
                raise Stop("Give a square: A2, A1, B2 or B1.")
            return w[i]

        if cmd == "check":
            self.check()
        elif cmd == "cal":
            self.calibrate()
        elif cmd == "coil":
            self.coil(sq(0), w[1] if len(w) > 1 else self.args.state, self.args.reps)
        elif cmd == "q":
            self.q(sq(0))
        elif cmd == "shift":
            if len(w) < 2 or w[1] not in SHIFTS:
                raise Stop("Usage: shift <square> <object>; objects: " + ", ".join(SHIFTS))
            self.shift(sq(0), w[1])
        elif cmd == "couple":
            self.couple(sq(0), sq(1))
        elif cmd == "match":
            self.match(sq(0))
        elif cmd == "rfo":
            self.rfo(sq(0), " ".join(w[1:]) or self.args.label)
        elif cmd == "power":
            self.power()
        elif cmd == "field":
            self.field(sq(0))
        elif cmd == "reads":
            self.read_tests(sq(0))
        elif cmd == "report":
            self.report()
        else:
            raise Stop(f"Unknown command '{cmd}'.")


class Stop(Exception):
    pass


def selftest(args):
    """run the chain on the simulated bench and compare with what was put in"""
    args.sim = args.auto = True
    args.session = "selftest"
    shutil.rmtree(os.path.join(LAB, "_sim", "selftest"), ignore_errors=True)
    b = Bench(args)
    b.check()
    b.calibrate()
    b.coil("A2")
    b.coil("B2")
    b.q("A2")
    b.match("A2")
    b.couple("A2", "B2")
    b.calibrate()
    b.rfo("A2")
    b.shift("A2", "piece")
    b.power()
    b.field("A2")
    b.report()
    sim, c, q = b.sim_coil("A2"), b.s.get("coil", "A2:bare"), b.s.get("q", "A2")
    pair, pr = b.s.get("couple", "A2-B2"), b.pred["pairs"]["A2-B2"]
    z, zr = b.s.get("rfo", "A2:as fitted"), b.pred["rfo"]["A2"]["Z_13MHz"]
    c_ant, rp = m.st_forward(926e-9, 0.394, 62.67e6, 1550)
    mt = b.s.get("match", "A2")
    back = m.st_forward(mt["L_ANT_nH"] * 1e-9, mt["R_SDC_mohm"] / 1e3, mt["f_RES_MHz"] * 1e6, mt["R_P_at_fres_kohm"] * 1e3)[1]
    checks = [("L at 1 MHz", c["L_1MHz_nH"], sim["L_1MHz_nH"], 0.005),
              ("R at 1 MHz", c["R_1MHz_mohm"], sim["R_1MHz_mohm"], 0.05),
              ("Q at 13.56 MHz", q["Q_13MHz"], sim["Q_13MHz"], 0.07),
              ("coupling k", pair["k_13MHz"], pr["k_13MHz"], 0.03),
              ("S21 dB", pair["S21_dB_13MHz"], pr["S21_dB_13MHz"], 0.01),
              ("RFO resistance", z["R_13MHz"], zr[0], 0.03),
              ("RFO reactance", z["X_13MHz"], zr[1], 0.01),
              ("AN6065 example C_ant pF", c_ant * 1e12, 6.96, 0.005),
              ("AN6065 example R_PANT ohm", rp, 2760.0, 0.01),
              ("ST inputs give back Q", back / (2 * math.pi * m.F13 * mt["L_ANT_nH"] * 1e-9), q["Q_13MHz"], 0.001)]
    print("\nSELF-TEST (simulated bench)")
    bad = 0
    for name, got, want, tol in checks:
        err = abs(got - want) / abs(want)
        bad += err > tol
        print(f"  {'PASS' if err <= tol else 'FAIL'}  {name:28s} got {got:10.4g}  expected {want:10.4g}  ({err * 100:.2f} %, limit {tol * 100:g} %)")
    print("All passed." if not bad else f"{bad} FAILED.")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", default="menu",
                    help="menu, check, cal, coil, q, shift, couple, match, rfo, power, field, reads, report, selftest")
    ap.add_argument("args", nargs="*", help="square(s), then the shift object or label")
    ap.add_argument("--sim", action="store_true", help="simulated bench instead of the AD2")
    ap.add_argument("--demo", action="store_true", help="WaveForms demo device (checks the SDK calls only)")
    ap.add_argument("--auto", action="store_true", help="take every default (simulated bench only)")
    ap.add_argument("--session", default=time.strftime("%Y-%m-%d"), help="results folder name (default: today)")
    ap.add_argument("--state", default="bare", help="coil: bare, piece or base")
    ap.add_argument("--label", default="as fitted", help="rfo: which values are fitted")
    ap.add_argument("--only", default="", help="reads: one group only")
    ap.add_argument("--reps", type=int, default=3, help="coil: repeats")
    ap.add_argument("--avg", type=int, default=8, help="captures averaged per frequency")
    ap.add_argument("--l-short-nh", type=float, default=3.0, help="inductance of the short standard's bridge")
    ap.add_argument("--l-load-nh", type=float, default=3.0, help="series inductance of the load standard")
    ap.add_argument("--cap-q", type=float, default=1000.0, help="assumed Q of the tank capacitor (0: no correction)")
    ap.add_argument("--c-probe-pf", type=float, default=20.0, help="coupling: capacitance the blue wires put across coil 2")
    args = ap.parse_args()
    if args.command == "selftest":
        sys.exit(1 if selftest(args) else 0)
    if args.auto and not args.sim:
        ap.error("--auto is only allowed with --sim: on real hardware every step needs you")
    b = Bench(args)
    try:
        if args.command == "menu":
            b.menu()
        else:
            b.run(args.command, args.args)
    except Stop as e:
        print(f"-- {e}")
        sys.exit(2)
    except KeyboardInterrupt:
        print("\n-- stopped")
        sys.exit(130)
    except (RuntimeError, OSError) as e:
        print(f"-- error: {e}")
        sys.exit(1)
    finally:
        b.close()


if __name__ == "__main__":
    main()
