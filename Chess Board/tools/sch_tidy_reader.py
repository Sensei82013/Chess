"""sch_tidy_reader.py -- redraw a reader_<SQ>.kicad_sch of a tile readably (wires, power symbols, compact)
without changing a single net, part, uuid or field.   usage: sch_tidy_reader.py in.kicad_sch out.kicad_sch
Layout described in KICAD_SKILLS.md (schematic readability).  Uses KiCad/tools/schedit.py."""
import sys, re, os
sys.path.insert(0, r"C:\Users\15129\Desktop\Projects\KiCad\tools")
from schedit import Sch


def tidy(src, dst):
    s = Sch(src, seed=os.path.basename(src))
    # --- what is on the sheet -------------------------------------------------
    u = next(r for r in s.sym if re.fullmatch(r"U\d+01", r))
    base = int(u[1:]) - 1
    ref = lambda p, k: "%s%d" % (p, base + k)
    texts = {}
    for it in s.items:
        if it[0] == "text":
            m = re.match(r'\(text "((?:[^"\\]|\\.)*)"', it[1]); texts[m.group(1)] = 1
    gl = [m.group(1) for it in s.items if it[0] == "global_label" for m in [re.match(r'\(global_label "([^"]+)"', it[1])]]
    bss = next(n for n in gl if n.startswith("BSS_")); irq = next(n for n in gl if n.startswith("IRQ_"))
    title = next(t for t in texts if t.startswith("NFC READER"))
    sheet_pwr = {"GND", "+3V3"}
    s.clear(); s.drop_symbols("#PWR")
    s.pwr_prefix = "%02d" % (base // 100)

    CX, CY = 106.68, 63.5
    X = lambda x: round(CX + x, 3); Y = lambda y: round(CY + y, 3)
    P = lambda x, y: (X(x), Y(y))

    def vcap(r, x, y, side="r", rot=0):
        s.place(r, X(x), Y(y), rot)
        tx = x + 2.54 if side == "r" else x - 2.54
        j = "left" if side == "r" else "right"
        s.set_prop(r, "Reference", X(tx), Y(y) - 1.27, 0, j)
        s.set_prop(r, "Value", X(tx), Y(y) + 1.27, 0, j)

    def hpart(r, x, y, above=True):
        s.place(r, X(x), Y(y), 90)
        dy = -1 if above else 1
        s.set_prop(r, "Reference", X(x), Y(y) + dy * 4.6, 90, "")
        s.set_prop(r, "Value", X(x), Y(y) + dy * 3.0, 90, "")

    def pin(r, k): return s.pin(r, k)

    # --- chip -----------------------------------------------------------------
    s.place(u, X(0), Y(0), 0)
    s.set_prop(u, "Reference", X(-12.7), Y(-21.59), 0, "left")
    s.set_prop(u, "Value", X(-12.7), Y(-19.69), 0, "left")
    left = [("24", "SCLK"), ("23", "MOSI"), ("2", "MISO"), ("22", bss), ("1", irq), ("21", "RD_RESET")]
    for num, name in left:
        x, y = pin(u, num)
        s.wire((x, y), (x - 5.08, y)); s.glabel(name, x - 5.08, y, 180, "passive")
    # +3V3 pins
    x7, y7 = pin(u, "7"); x3, y3 = pin(u, "3")
    s.wire((x7, y7), (x7 - 5.08, y7)); s.wire((x3, y3), (x3 - 5.08, y3)); s.wire((x3 - 5.08, y3), (x7 - 5.08, y7 - 2.54))
    s.power("+3V3", x7 - 5.08, y7 - 2.54, 0)
    # TAD pins
    for num in ("13", "12"):
        x, y = pin(u, num); s.noconnect(x, y)
    # GND pins
    gx = [pin(u, n) for n in ("4", "11", "18", "25")]
    for (x, y) in gx: s.wire((x, y), (x, y + 2.54))
    s.wire((gx[0][0], gx[0][1] + 2.54), (gx[-1][0], gx[0][1] + 2.54))
    s.power("GND", X(0), gx[0][1] + 2.54, 180 - 180)
    # right pins: supply labels + RFI labels
    for num, name in (("8", "VDD_DR"), ("6", "VDD_AM"), ("5", "VDD_D"), ("14", "VDD_A"), ("15", "AGD"), ("16", "RFI1"), ("17", "RFI2")):
        x, y = pin(u, num); s.wire((x, y), (x + 5.08, y)); s.label(name, x + 5.08, y, 0)

    # --- crystal --------------------------------------------------------------
    yy = Y(CY and 17.78) if False else Y(17.78)
    xc = X(-26.67)
    y1 = Y(17.78)
    Yr = ref("Y", 1)
    s.place(Yr, xc, y1, 0)
    s.set_prop(Yr, "Reference", X(-33.02), Y(16.5), 0, "right")
    s.set_prop(Yr, "Value", X(-33.02), Y(19.05), 0, "right")
    xi, yi = pin(u, "19"); xo, yo = pin(u, "20")
    p1 = pin(Yr, "1"); p3 = pin(Yr, "3"); pg = pin(Yr, "2")
    s.wire((xi, yi), (p1[0], yi), p1)
    s.wire((xo, yo), (p3[0], yo), p3)
    s.label("XTI", X(-19.05), yi, 0); s.label("XTO", X(-19.05), yo, 0)
    c1, c2 = ref("C", 1), ref("C", 2)
    vcap(c1, -30.48, 24.13, "l"); vcap(c2, -22.86, 24.13, "r")
    s.wire(p1, pin(c1, "1")); s.wire(p3, pin(c2, "1"))
    gy = Y(27.94)
    s.wire(pin(c1, "2"), (pin(c2, "2")[0], gy)) if False else None
    s.wire(pin(c1, "2"), pin(c2, "2"))
    s.wire(pg, (pg[0], gy))
    s.power("GND", pg[0], gy, 0)
    s.text("27.12 MHz crystal", X(-52.07), Y(11.43), 1.5)

    # --- antenna network ------------------------------------------------------
    def leg(k, yr):
        """k = 0 for leg 1, 1 for leg 2; yr = row y (relative)"""
        Lr = ref("L", 1 + k); Cemc = ref("C", 3 + k); Cser = ref("C", 5 + k)
        Cm1 = ref("C", 7 + k); Cm2 = ref("C", 9 + k); Crx = ref("C", 11 + k); Crxg = ref("C", 13 + k); Rr = ref("R", 1 + k)
        hpart(Lr, 36.83, yr); hpart(Cser, 49.53, yr); hpart(Rr, 95.25, yr)
        vcap(Cemc, 43.18, yr + 3.81); vcap(Cm1, 58.42, yr + 3.81); vcap(Cm2, 71.12, yr + 3.81)
        vcap(Crx, 83.82, yr + 3.81); vcap(Crxg, 83.82, yr + 11.43)
        # series wires
        s.wire(pin(Lr, "2"), pin(Cser, "1"))
        s.wire(pin(Cser, "2"), pin(Rr, "1"))
        for c in (Cemc, Cm1, Cm2, Crx):
            pass
        # taps: shunt/series caps' top pins sit on the row wire
        s.wire(pin(Cemc, "1"), (pin(Cemc, "1")[0], Y(yr)))
        s.wire(pin(Cm1, "1"), (pin(Cm1, "1")[0], Y(yr)))
        s.wire(pin(Cm2, "1"), (pin(Cm2, "1")[0], Y(yr)))
        s.wire(pin(Crx, "1"), (pin(Crx, "1")[0], Y(yr)))
        s.wire(pin(Crx, "2"), pin(Crxg, "1"))
        for c in (Cemc, Cm1, Cm2, Crxg): s.power("GND", *pin(c, "2"), 0)
        return Lr, Cser, Rr, Cemc, Cm1, Crx

    L1, S1, R1, E1, M1, X1 = leg(0, -1.27)
    L2, S2, R2, E2, M2, X2 = leg(1, 36.83)
    # RFO wires
    xa, ya = pin(u, "9"); s.wire((xa, ya), pin(L1, "1"))
    xb, yb = pin(u, "10"); s.wire((xb, yb), (X(27.94), yb), (X(27.94), pin(L2, "1")[1]), pin(L2, "1"))
    s.label("RFO1", X(21.59), ya, 0)
    s.label("RFO2", X(27.94), Y(18.0), 0)
    # net names on the legs
    for (Lr, Cser, Rr, k) in ((L1, S1, R1, 0), (L2, S2, R2, 1)):
        yl = pin(Lr, "2")[1]
        s.label("EMC%d" % (k + 1), pin(Lr, "2")[0] + 1.27, yl, 0)
        s.label("MAT%d" % (k + 1), pin(Cser, "2")[0] + 1.27, yl, 0)
    for c, k in ((ref("C", 11), 1), (ref("C", 12), 2)):
        x, y = pin(c, "2"); s.label("RFI%d" % k, x, y, 180)
    # coil
    ae = ref("AE", 1)
    s.place(ae, X(104.14), Y(17.78), 270)
    s.set_prop(ae, "Reference", X(109.22), Y(16.51), 90, "left"); s.set_prop(ae, "Value", X(109.22), Y(19.05), 90, "left")
    a1 = pin(ae, "1"); a2 = pin(ae, "2")
    r1 = pin(R1, "2"); r2 = pin(R2, "2")
    s.wire(r1, (a1[0], r1[1]), a1); s.wire(r2, (a2[0], r2[1]), a2)
    s.label("ANT", a1[0], Y(5.08), 0); s.label("ANT", a2[0], Y(30.48), 0)

    # --- decoupling banks -----------------------------------------------------
    def bank(net, x0, yrail, caps, power=None):
        xs = [x0 + 12.7 * i for i in range(len(caps))]
        for x, c in zip(xs, caps): vcap(c, x, yrail + 3.81)
        s.wire((X(xs[0]), Y(yrail)), (X(xs[-1]), Y(yrail)))
        s.wire((X(xs[0]), Y(yrail + 7.62)), (X(xs[-1]), Y(yrail + 7.62)))
        s.power("GND", X(xs[0]), Y(yrail + 7.62), 0)
        if power: s.power(power, X(xs[0]), Y(yrail), 0)
        else: s.label(net, X(xs[0]), Y(yrail), 0)
    r1y, r2y = 34.29, 54.61
    bank("VDD_DR", -45.72, r1y, [ref("C", 17), ref("C", 18)])
    bank("VDD_AM", -20.32, r1y, [ref("C", 21), ref("C", 22)])
    bank("VDD_D", 5.08, r1y, [ref("C", 19), ref("C", 20)])
    bank("VDD_A", -45.72, r2y, [ref("C", 23), ref("C", 24)])
    bank("AGD", -20.32, r2y, [ref("C", 25), ref("C", 26)])
    bank("+3V3", 5.08, r2y, [ref("C", 15), ref("C", 16), ref("C", 27), ref("C", 28)], power="+3V3")

    # --- texts ----------------------------------------------------------------
    s.text(title, 12.7, 15.24, 2.5)
    s.text("Antenna path. Values are ST demo-board starting points: measure the coil, then recompute (AN6065).", X(33.02), Y(-14.0), 1.5)
    s.text("EMC filter | series | parallel | trim | Q damping | receive divider", X(33.02), Y(-11.5), 1.27)
    s.text("AE: printed coil. One conductor, so both pads are net ANT.", X(109.22), Y(26.67), 1.27)
    s.text("Supply decoupling, one bulk + 10n pair per pin", X(-52.07), Y(72.39), 1.5)
    s.set_paper('A4')
    s.save(dst)
    return s


if __name__ == "__main__":
    tidy(sys.argv[1], sys.argv[2])
