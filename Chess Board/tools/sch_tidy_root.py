"""sch_tidy_root.py -- redraw the root sheet of Tile A1-D4 readably (wires, power symbols, compact blocks)
without changing a net, part, uuid or field.     usage: sch_tidy_root.py in.kicad_sch out.kicad_sch

What it keeps: every symbol (position changes only), the 17 sheet boxes (moved), the 3 grouping rectangles (resized),
the user's notes (same words, re-wrapped and moved next to what they describe).
What it redraws: every wire, label, no-connect and power symbol.
Uses KiCad/tools/schedit.py.  Verify with sch_verify.py (netlist identical, ERC not worse)."""
import sys, re, os, math, textwrap
sys.path.insert(0, r"C:\Users\15129\Desktop\Projects\KiCad\tools")
from schedit import Sch, fmt

PLUS = ("+3V3", "+5V")
DIRS = {(-1, 0): "L", (1, 0): "R", (0, -1): "U", (0, 1): "D"}


def tidy(src, dst):
    s = Sch(src, seed="root-tidy")
    # ------------------------------------------------------------------ what is there now
    lab, shape, ncs = {}, {}, set()
    for it in s.items:
        if it[0] == "global_label":
            m = re.match(r'\(global_label "([^"]+)"\s*\(shape (\w+)\)\s*\(at ([-\d.]+) ([-\d.]+)', it[1])
            lab[(round(float(m.group(3)), 2), round(float(m.group(4)), 2))] = m.group(1)
            shape[m.group(1)] = m.group(2)
        elif it[0] == "no_connect":
            m = re.search(r"\(at ([-\d.]+) ([-\d.]+)", it[1])
            ncs.add((round(float(m.group(1)), 2), round(float(m.group(2)), 2)))
    net = {}                       # (ref, pin) -> net name or None (no-connect)
    for ref in s.sym:
        for num, (x, y, nm) in s.pins(ref).items():
            k = (round(x, 2), round(y, 2))
            if k in lab: net[(ref, num)] = lab[k]
            elif k in ncs: net[(ref, num)] = None
            else: raise SystemExit("pin without label or no-connect: %s %s" % (ref, num))
    texts = []
    for it in s.items:
        if it[0] == "text":
            m = re.match(r'\(text "((?:[^"\\]|\\.)*)"', it[1], re.S)
            sz = float(re.search(r"\(size ([\d.]+)", it[1]).group(1))
            texts.append((m.group(1).replace('\\"', '"'), sz, it))
    sheets = [it for it in s.items if it[0] == "sheet"]
    rects = [it for it in s.items if it[0] == "rectangle"]
    s.items = [it for it in s.items if it[0] not in ("wire", "label", "global_label", "junction", "no_connect", "text")]
    s.drop_symbols("#PWR")
    s.pwr_prefix = "R"
    s.set_paper("A2")

    # ------------------------------------------------------------------ helpers
    _place = s.place
    snap = lambda v: round(round(v / 1.27) * 1.27, 3)       # symbol origins on the 1.27 mm grid keep every pin on it

    def place_snapped(ref, x, y, rot=None, **kw):
        return _place(ref, snap(x), snap(y), rot, **kw)
    s.place = place_snapped

    def outdir(ref, num):
        sy = s.sym[ref]
        p = next(q for q in sy.pins if q[0] == num)
        ox, oy = -math.cos(math.radians(p[4])), math.sin(math.radians(p[4]))     # outward, schematic y-down
        if sy.mirror == "x": oy = -oy
        if sy.mirror == "y": ox = -ox
        a = math.radians(-sy.rot)
        rx = ox * math.cos(a) - oy * math.sin(a); ry = ox * math.sin(a) + oy * math.cos(a)
        return (round(rx), round(ry))

    def pt(ref, num):
        x, y, _ = s.pins(ref)[num]
        return (x, y)

    def groups(ref):
        g = {}
        for num, (x, y, nm) in s.pins(ref).items():
            g.setdefault((round(x, 2), round(y, 2)), []).append(num)
        return [(k[0], k[1], sorted(v), net[(ref, v[0])]) for k, v in sorted(g.items())]

    def gl(name, x, y, d):
        rot = {"L": 180, "R": 0, "U": 90, "D": 270}[d]
        s.glabel(name, x, y, rot, shape.get(name, "passive"))

    def attach(x, y, d, name, stub=5.08, style="side"):
        """connect the point (x, y) leaving in direction d to a power symbol or a global label"""
        dx, dy = {"L": (-1, 0), "R": (1, 0), "U": (0, -1), "D": (0, 1)}[d]
        if name == "GND" or name in PLUS:
            up = name in PLUS
            h = 2.54
            if d == ("U" if up else "D"):
                s.wire((x, y), (x + dx * h, y + dy * h)); s.power(name, x + dx * h, y + dy * h, 0, show_value=up)
            elif d in "LR":
                ex = x + dx * h; s.wire((x, y), (ex, y))
                if style == "side":
                    rot = (270 if d == "L" else 90) if not up else (90 if d == "L" else 270)
                    s.power(name, ex, y, rot, show_value=up)
                else:
                    ey = y - h if up else y + h; s.wire((ex, y), (ex, ey)); s.power(name, ex, ey, 0, show_value=up)
            else:
                raise SystemExit("power pin leaving the wrong way %s %s" % (name, d))
            return
        if d in "LR":
            ex = x + dx * stub; s.wire((x, y), (ex, y)); gl(name, ex, y, d)
        else:                       # up/down: step sideways so the text stays horizontal
            ey = y + dy * 2.54; s.wire((x, y), (x, ey), (x + 2.54, ey)); gl(name, x + 2.54, ey, "R")

    def fan(ref, skip=(), stub=5.08, style="side"):
        for (x, y, pins, nm) in groups(ref):
            if any(p in skip for p in pins): continue
            if nm is None: s.noconnect(x, y); continue
            attach(x, y, DIRS[outdir(ref, pins[0])], nm, stub, style)

    def bus(ref, pins, stub=5.08, tail=None):
        """adjacent pins of one net on the same side: stubs, a joining wire, one label / one symbol"""
        d = outdir(ref, pins[0]); nm = net[(ref, pins[0])]
        dx, dy = {"L": (-1, 0), "R": (1, 0)}[DIRS[d]]
        P = [pt(ref, p) for p in pins]; P.sort(key=lambda a: a[1])
        E = [(x + dx * stub, y) for x, y in P]
        for (x, y), e in zip(P, E): s.wire((x, y), e)
        s.wire(E[0], E[-1])
        if nm == "GND": s.wire(E[-1], (E[-1][0], E[-1][1] + 2.54)); s.power("GND", E[-1][0], E[-1][1] + 2.54, 0, show_value=False)
        elif nm in PLUS: s.wire(E[0], (E[0][0], E[0][1] - 2.54)); s.power(nm, E[0][0], E[0][1] - 2.54, 0)
        else: gl(nm, E[0][0], E[0][1], DIRS[d])

    def itext(ref, dy_ref=None, dy_val=None, cx=None):
        """reference and value centred above (or at the given offsets from) the symbol's pin box"""
        P = [(x, y) for (x, y, nm) in s.pins(ref).values()]
        xs = [p[0] for p in P]; ys = [p[1] for p in P]
        c = cx if cx is not None else (min(xs) + max(xs)) / 2
        top = min(ys)
        has_top = any(abs(y - top) < 0.1 and abs(x - c) < 7 for x, y in P) and any(
            outdir(ref, n) == (0, -1) for n in s.pins(ref))
        r = dy_ref if dy_ref is not None else (top - (12.7 if has_top else 7.62))
        v = dy_val if dy_val is not None else r + 2.54
        s.set_prop(ref, "Reference", c, r, 0, ""); s.set_prop(ref, "Value", c, v, 0, "")

    def vtext(ref, x, y, side="r", rot=0, ang=0):
        """reference and value beside a vertical part (the symbol's own rotation flips the justification)"""
        j = "left" if side == "r" else "right"
        if rot == 180: j = "right" if j == "left" else "left"
        dx = 2.54 if side == "r" else -2.54
        s.set_prop(ref, "Reference", x + dx, y - 1.27, ang, j); s.set_prop(ref, "Value", x + dx, y + 1.27, ang, j)

    def rank(n):
        return 0 if n in PLUS or n.startswith("+") else (2 if n == "GND" else 1)

    def hang(ref, x, y, top=None, bot=None, side="r"):
        """two-pin part standing at (x, y): the supply (or the signal) on top, ground below, each on a 2.54 stub"""
        a, b = net[(ref, "1")], net[(ref, "2")]
        rot = 0 if rank(a) <= rank(b) else 180
        s.place(ref, x, y, rot)
        n_top, n_bot = (a, b) if rot == 0 else (b, a)
        t = pt(ref, "1" if rot == 0 else "2"); u = pt(ref, "2" if rot == 0 else "1")
        for (px, py), nm, d in ((t, n_top, "U"), (u, n_bot, "D")):
            if nm == "GND" or nm in PLUS or nm.startswith("+"):
                if nm.startswith("+") and nm not in PLUS: attach(px, py, d, nm)
                else: attach(px, py, d, nm)
            else:
                dy = -2.54 if d == "U" else 2.54
                s.wire((px, py), (px, py + dy)); s.glabel(nm, px, py + dy, 0, shape.get(nm, "passive"))
        vtext(ref, x, y, side, rot)

    def hrow(ref, x, y, stub=5.08):
        """a series resistor lying between two labels"""
        s.place(ref, x, y, 90)
        a = pt(ref, "1"); b = pt(ref, "2")
        s.wire(a, (a[0] - stub, a[1])); s.glabel(net[(ref, "1")], a[0] - stub, a[1], 180, shape.get(net[(ref, "1")], "passive"))
        s.wire(b, (b[0] + stub, b[1])); s.glabel(net[(ref, "2")], b[0] + stub, b[1], 0, shape.get(net[(ref, "2")], "passive"))
        s.set_prop(ref, "Reference", x, y - 2.6, 90, ""); s.set_prop(ref, "Value", x, y + 2.6, 90, "")

    def note(prefix, x, y, width_mm, justify="left top"):
        for (content, sz, it) in texts:
            if content.startswith(prefix):
                cw = sz * 1.0
                n = max(20, int(width_mm / cw))
                paras = [p.strip() for p in content.replace("\\n", "\n").split("\n") if p.strip()]
                out = []
                for p in paras: out += textwrap.wrap(p, n) or [""]
                s.text("\n".join(out), x, y, sz, justify=justify)
                texts.remove((content, sz, it))
                return y + len(out) * sz * 1.45
        raise SystemExit("note not found: " + prefix)

    # ------------------------------------------------------------------ the blocks
    # ============ title
    for (content, sz, it) in list(texts):
        if content.startswith("TILE A1-D4"):
            s.text(content, 15, 22, sz, justify="left bottom"); texts.remove((content, sz, it))
        elif content.startswith("Generated by tools/make_tile_sch.py"):
            c = content.replace("Every pin is labelled; there are no wires.",
                                "Redrawn with wires, power symbols and short label stubs (tools/sch_tidy_root.py); the nets are unchanged.")
            s.text(c, 15, 28, sz, justify="left bottom"); texts.remove((content, sz, it))

    # ============ link pads, ESD, magnet targets (top left)
    s.place("J3", 60, 58, 0)
    for (x, y, pins, nm) in groups("J3"):
        attach(x, y, DIRS[outdir("J3", pins[0])], nm, 5.08, "side")
    s.set_prop("J3", "Reference", 62, 49, 0, ""); s.set_prop("J3", "Value", 62, 67, 0, "")

    s.place("U6", 112, 58, 90)
    fan("U6")
    s.set_prop("U6", "Reference", 112, 48, 90, ""); s.set_prop("U6", "Value", 112, 70, 90, "")
    s.place("D2", 150, 58, 0)
    fan("D2")
    s.set_prop("D2", "Reference", 150, 50, 0, ""); s.set_prop("D2", "Value", 150, 52.5, 0, "")

    note("J3 = 8 bare pads", 28, 74, 80)
    note("ESD (2026-11-22)", 100, 74, 100)
    # magnet targets: a small grid, texts to the right (the value text is long)
    s.place("L1", 30, 94, 180)                  # pin 1 (GND) at the bottom, the open pin on top
    attach(*pt("L1", "1"), "D", "GND"); s.noconnect(*pt("L1", "2"))
    vtext("L1", 30, 94, "r", 180)
    for r, (x, y) in zip(("L2", "L3", "L4", "L5"), ((90, 94), (134, 94), (90, 108), (134, 108))):
        s.place(r, x, y, 0)
        s.noconnect(*pt(r, "1")); s.noconnect(*pt(r, "2"))
        vtext(r, x, y)
    note("L1: cjiang", 14, 119, 100)
    note("L2-L5:", 120, 119, 100)

    # ============ series resistors of the link lines (R6-R10) between the pads and the buffer
    for i, r in enumerate(("R6", "R7", "R8", "R9", "R10")):
        hrow(r, 240, 34 + 10.16 * i)

    # ============ bus ICs: U3 expander, U4 decoder, U5 buffer
    s.place("U3", 62, 178, 0)
    bus("U3", ["15", "16", "17"])
    fan("U3", skip=("15", "16", "17"))
    itext("U3")
    s.place("U4", 142, 178, 0)
    fan("U4"); itext("U4")
    s.place("U5", 222, 178, 0)
    fan("U5"); itext("U5")

    # pull-up / pull-down banks
    for i, r in enumerate(("R5", "R4", "R15")):
        hang(r, 20 + 18 * i, 228)
    for i, r in enumerate(("R11", "R12", "R13", "R14")):
        hang(r, 150 + 18 * i, 228)
    for i, r in enumerate(("C9", "C10", "C11")):
        hang(r, 236 + 14 * i, 228)

    note("This is the tile selector", 14, 242, 120)
    note("U4 74HC154", 150, 242, 80)
    note("U4 pin 19", 14, 262, 120)
    note("U5, 74LVC125APW", 240, 242, 60)

    # ============ LED gate (right of the bus ICs)
    s.place("U8", 332, 150, 0); fan("U8", skip=("4",)); itext("U8")
    s.place("U7", 392, 147.46, 0); fan("U7", skip=("2", "4")); itext("U7")
    p4 = pt("U8", "4"); p2 = pt("U7", "2")
    s.wire(p4, p2); s.glabel("LED_GATE", (p4[0] + p2[0]) / 2 - 6.35, p4[1], 0, "passive")
    s.place("R16", 440, 147.46, 90)
    q = pt("U7", "4"); r1 = pt("R16", "1"); r2 = pt("R16", "2")
    s.wire(q, r1); s.glabel("LED_DO", (q[0] + r1[0]) / 2 - 5, q[1], 0, "passive")
    s.wire(r2, (r2[0] + 5.08, r2[1])); s.glabel("LED_DIN", r2[0] + 5.08, r2[1], 0, "passive")
    s.set_prop("R16", "Reference", 440, 144.5, 90, ""); s.set_prop("R16", "Value", 440, 150.4, 90, "")
    hang("R17", 312, 175); hang("C13", 340, 175); hang("C12", 396, 175)
    note("LEDs (2026-11-28)", 300, 188, 130)

    # ============ power: U2 and U11 with their input and output rails, J2 and its protection
    def hang_on_rail(c, x, y):
        s.place(c, x, y + 7.62, 0)
        top = pt(c, "1"); bot = pt(c, "2")
        s.wire((x, y), top); s.wire(bot, (bot[0], bot[1] + 2.54)); s.power("GND", bot[0], bot[1] + 2.54, 0, show_value=False)
        vtext(c, x, y + 7.62)

    def regulator(ref, cx, cy, ins, outs, out_net):
        s.place(ref, cx, cy, 0)
        vi = pt(ref, "1"); vo = pt(ref, "3"); gd = pt(ref, "2")
        s.wire(gd, (gd[0], gd[1] + 2.54)); s.power("GND", gd[0], gd[1] + 2.54, 0, show_value=False)
        xl = vi[0] - 10.16 * len(ins) - 2.54
        s.wire(vi, (xl, vi[1])); s.power("+5V", xl, vi[1], 0)
        for i, c in enumerate(ins):
            hang_on_rail(c, vi[0] - 7.62 - 10.16 * i, vi[1])
        xr = vo[0] + 10.16 * len(outs) + 2.54
        s.wire(vo, (xr, vo[1]))
        if out_net in PLUS: s.power(out_net, xr, vo[1], 0)
        else: s.glabel(out_net, xr, vo[1], 0, "passive")
        for i, c in enumerate(outs):
            hang_on_rail(c, vo[0] + 7.62 + 10.16 * i, vo[1])
        s.set_prop(ref, "Reference", cx, cy - 8.5, 0, ""); s.set_prop(ref, "Value", cx, cy - 6, 0, "")

    regulator("U2", 340, 222, ("C5", "C6"), ("C7", "C8"), "+3V3")
    regulator("U11", 340, 262, ("C23",), ("C24", "C20", "C21"), "+3V3_ESP")

    # J2 USB-C
    s.place("J2", 450, 268, 0)
    jp = lambda n: pt("J2", n)
    for n in s.pins("J2"):
        if net[("J2", n)] is None: s.noconnect(*jp(n))
    x, y = jp("A4"); s.wire((x, y), (x + 2.54, y)); s.power("+5V", x + 2.54, y, 270)
    for n in ("A5", "B5"):
        attach(*jp(n), "R", net[("J2", n)])
    bus("J2", ["A7", "B7"]); bus("J2", ["A6", "B6"])
    gx, gy = jp("A1"); sx, sy = jp("S1")
    s.wire((gx, gy), (gx, gy + 2.54)); s.wire((sx, sy), (sx, sy + 2.54)); s.wire((sx, sy + 2.54), (gx, gy + 2.54))
    s.power("GND", gx, gy + 2.54, 0, show_value=False)
    s.set_prop("J2", "Reference", 450, 238, 0, ""); s.set_prop("J2", "Value", 450, 240.5, 0, "")
    s.place("U13", 530, 268, 0); fan("U13"); itext("U13")
    hang("R1", 490, 305); hang("R2", 506, 305)
    # power flags on the supply symbols (GND under J2, +5V at its VBUS)
    gx2, gy2 = gx + 7.62, gy + 2.54
    s.wire((gx, gy + 2.54), (gx2, gy2)); s.place("#FLG01", gx2, gy2, 0)
    vx, vy = jp("A4"); fx, fy = vx + 2.54, vy - 5.08
    s.wire((vx + 2.54, vy), (fx, fy)); s.place("#FLG02", fx, fy, 0)

    # ============ ESP32-S3 and its neighbours
    s.place("U10", 112, 343, 0); fan("U10", skip=("1", "40", "41"))
    gp = pt("U10", "1"); s.wire(gp, (gp[0], gp[1] + 2.54)); s.power("GND", gp[0], gp[1] + 2.54, 0, show_value=False)
    itext("U10")
    for i, r in enumerate(("R30", "R31", "R32", "R33")):
        hrow(r, 40, 338 + 8.5 * i)
    # EN reset RC and BOOT pull-up with the recovery jumper: two columns above the module, wired top to bottom
    def rc_col(rtop, rbot, x, y, label):
        sup = "2" if net[(rtop, "2")].startswith("+") else "1"
        sig = "1" if sup == "2" else "2"
        s.place(rtop, x, y, 0 if sup == "1" else 180)
        a = pt(rtop, sup); b = pt(rtop, sig)
        attach(*a, "U", net[(rtop, sup)])
        if rbot == "JP1": s.place("JP1", x, y + 15.24, 270)
        else: s.place(rbot, x, y + 15.24, 0)
        c1 = pt(rbot, "1"); c2 = pt(rbot, "2")
        s.wire(b, c1); s.glabel(label, b[0], (b[1] + c1[1]) / 2, 0, "passive")
        attach(*c2, "D", "GND")
        vtext(rtop, x, y, "r", 0 if sup == "1" else 180)
        if rbot == "JP1": vtext("JP1", x, y + 15.24, "r", 270, 90)
        else: vtext(rbot, x, y + 15.24)
    rc_col("R20", "C22", 40, 291, "ESP_EN")
    rc_col("R21", "JP1", 68, 291, "ESP_BOOT")
    note("ESP32-S3 pins", 30, 392, 190)

    # ============ audio
    s.place("U12", 395, 337, 0); fan("U12", skip=("9", "10", "7", "8", "11", "15", "3", "17")); itext("U12")
    p9 = pt("U12", "9"); p10 = pt("U12", "10")
    s.place("LS1", 440, 337, 0)
    l1 = pt("LS1", "1")
    s.place("LS1", 440 + (p9[0] + 22 - l1[0]), 337 + (p9[1] - l1[1]), 0)
    l1 = pt("LS1", "1"); l2 = pt("LS1", "2")
    s.wire(p9, l1); s.glabel("SPK_P", p9[0] + 3, p9[1], 0, "passive")
    s.wire(p10, l2); s.glabel("SPK_N", p10[0] + 3, p10[1], 0, "passive")
    vp = pt("U12", "7")
    s.wire(vp, (vp[0], vp[1] - 2.54)); s.power("+5V", vp[0], vp[1] - 2.54, 0)
    gnd = pt("U12", "11"); s.wire(gnd, (gnd[0], gnd[1] + 2.54)); s.power("GND", gnd[0], gnd[1] + 2.54, 0, show_value=False)
    gp2 = pt("U12", "17"); s.wire(gp2, (gp2[0], gp2[1] + 2.54)); s.power("GND", gp2[0], gp2[1] + 2.54, 0, show_value=False)
    hrow("R24", 330, 354)
    hang("C26", 430, 312); hang("C27", 446, 312)
    note("MAX98357A SD_MODE", 362, 362, 100)

    # ============ sheet boxes
    cols = {"A": 0, "B": 1, "C": 2, "D": 3}
    for it in sheets:
        nm = re.search(r'\(property "Sheetname" "([^"]+)"', it[1]).group(1)
        if nm in ("LEDs",): x, y = 452, 130
        else:
            c = cols[nm[0]]; rrow = 4 - int(nm[1])
            x, y = 410 + 44 * c, 34 + 17 * rrow
        W, H = 32, 9
        t = it[1]
        t = re.sub(r"\(at [-\d.]+ [-\d.]+\)", "(at %s %s)" % (fmt(x), fmt(y)), t, 1)
        t = re.sub(r"\(size [-\d.]+ [-\d.]+\)", "(size %s %s)" % (W, H), t, 1)
        t = re.sub(r'(\(property "Sheetname" "[^"]+"\s*\(at )[-\d.]+ [-\d.]+', lambda m: m.group(1) + "%s %s" % (fmt(x), fmt(y - 0.7)), t)
        t = re.sub(r'(\(property "Sheetfile" "[^"]+"\s*\(at )[-\d.]+ [-\d.]+', lambda m: m.group(1) + "%s %s" % (fmt(x), fmt(y + H + 0.6)), t)
        it[1] = t
    note("Reader sheets", 410, 28, 160)

    for (content, sz, it) in texts:
        print("UNPLACED NOTE:", content[:50])

    # ------------------------------------------------------------------ group rectangles (the user's outlines)
    boxes = {"19.05": (10, 132, 296, 276), "25.4": (10, 280, 296, 404), "344.17": (300, 200, 582, 376)}
    for it in rects:
        m = re.search(r"\(start ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)", it[1])
        a, b, c, d = boxes[m.group(1)]
        it[1] = it[1][:m.start()] + "(start %s %s)\n\t\t(end %s %s)" % (a, b, c, d) + it[1][m.end():]

    bad = s.check_dangling()
    if bad: print("dangling wire ends:", bad[:10])
    s.save(dst)
    print("saved", dst)


if __name__ == "__main__":
    tidy(sys.argv[1], sys.argv[2])
