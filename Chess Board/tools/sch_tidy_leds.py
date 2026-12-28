"""sch_tidy_leds.py -- redraw leds.kicad_sch of a tile readably: the 63 LEDs as a serpentine chain with real data wires,
one 100 nF per LED, GND and +5V as power symbols, a bead table for FB1..FBn.  Nets, parts, uuids unchanged.
usage: sch_tidy_leds.py in.kicad_sch out.kicad_sch"""
import sys, re, os, textwrap
sys.path.insert(0, r"C:\Users\15129\Desktop\Projects\KiCad\tools")
from schedit import Sch
from sexp import parse, find, get, unq


def tidy(src, dst, netlist):
    s = Sch(src, seed="leds")
    # nets of every pin (from an exported netlist of the whole project)
    root = parse(open(netlist, encoding="utf-8").read())
    pin = {}
    for n in find(get(root, "nets"), "net"):
        name = unq(get(n, "name")[1])
        for x in find(n, "node"):
            pin[(unq(get(x, "ref")[1]), unq(get(x, "pin")[1]))] = name
    leds = sorted(r for r, v in s.sym.items() if v.lib == "ChessBoard:SK6812SIDE-A")
    caps = sorted(r for r, v in s.sym.items() if v.lib == "Device:C")
    beads = sorted((r for r, v in s.sym.items() if v.lib == "Device:FerriteBead"), key=lambda r: int(r[2:]))
    flags = sorted(r for r in s.sym if r.startswith("#FLG"))
    din = {pin[(r, "1")]: r for r in leds}
    first = next(r for r in leds if not pin[(r, "1")].startswith("/LEDs/"))
    chain = [first]
    while True:
        nxt = din.get(pin[(chain[-1], "3")])
        if not nxt: break
        chain.append(nxt)
    assert len(chain) == len(leds), (len(chain), len(leds))
    cap_of = {}
    for c in caps:
        for r in leds:
            if pin[(c, "1")] == pin[(r, "2")] and r not in cap_of.values():
                pass
    # cap <-> LED pairing by reference number: C<n>4<k> belongs to D<n><k>  (C143 <-> D103 style)
    for r in leds:
        m = re.fullmatch(r"D(\d+?)0(\d)", r); n, k = m.group(1), m.group(2)
        c = "C%s4%s" % (n, k)
        assert c in s.sym, (r, c)
        cap_of[r] = c
    texts = []
    for it in s.items:
        if it[0] == "text":
            m = re.match(r'\(text "((?:[^"\\]|\\.)*)"', it[1]); texts.append(m.group(1))
    # old text items: title, 3 chain-order lines, LED_DIN note, corner note, bead note
    title = next(t for t in texts if t.startswith("LEDS"))
    chain_txt = [t for t in texts if t.startswith("Chain order") or re.match(r"^\d+ [A-D]\d[NS][EW]", t)]
    notes = [t for t in texts if t not in [title] + chain_txt]
    s.clear(); s.drop_symbols("#PWR")
    s.pwr_prefix = "L"

    X0, Y0, W, H = 38.1, 83.82, 27.94, 31.75
    NC = 9
    for k, r in enumerate(chain):
        row, col = divmod(k, NC)
        mir = bool(row % 2)
        xc = X0 + (NC - 1 - col if mir else col) * W
        yc = Y0 + row * H
        sg = -1 if mir else 1
        s.place(r, xc, yc, 0, "y" if mir else None)
        s.set_prop(r, "Reference", xc + sg * 2.54, yc - 8.89, 0, "left" if not mir else "right")
        s.set_prop(r, "Value", xc, yc + 1.27, 0, "", hide=True)
        net_vdd = pin[(r, "2")]
        pv = s.pin(r, "2"); pg = s.pin(r, "4"); pdin = s.pin(r, "1"); pdout = s.pin(r, "3")
        node = (xc, yc - 12.7)
        s.wire(pv, node)
        # cap
        c = cap_of[r]
        s.place(c, xc + sg * 7.62, yc - 12.7, 90 if not mir else 270)
        s.set_prop(c, "Reference", xc + sg * 7.62, yc - 17.3, 90, "")
        s.set_prop(c, "Value", xc + sg * 7.62, yc - 15.7, 90, "")
        s.wire(node, s.pin(c, "1"))
        s.power("GND", *s.pin(c, "2"), 0, show_value=False)
        # supply label / symbol, on the far side of the stub from the cap
        lab = (xc - sg * 3.81, yc - 12.7)
        s.wire(node, lab)
        if net_vdd == "+5V":
            s.power("+5V", lab[0], lab[1], 90 if False else 0)   # arrow up from the wire end
        else:
            s.glabel(net_vdd, lab[0], lab[1], 180 if not mir else 0, "passive")
        s.power("GND", *pg, 0, show_value=False)
        # data
        if k == 0:
            s.wire(pdin, (pdin[0] - 5.08, pdin[1])); s.glabel("LED_DIN", pdin[0] - 5.08, pdin[1], 180, "passive")
        if k == len(chain) - 1:
            s.noconnect(*pdout)
        else:
            r2 = chain[k + 1]; row2, col2 = divmod(k + 1, NC)
            net = pin[(r, "3")]; name = net.split("/")[-1]
            if row2 == row:
                x2 = X0 + (NC - 1 - col2 if mir else col2) * W
                pin2x = x2 - sg * 7.62
                s.wire(pdout, (pin2x, pdout[1]))
                s.label(name, (pdout[0] + pin2x) / 2, pdout[1], 0)
            else:
                dx = sg * 16.51 + pdout[0] - sg * 7.62 + 0   # U-turn column outside the end cell
                xu = xc + sg * 16.51
                y2 = Y0 + row2 * H
                x2 = xc                                   # next row's first cell is in the same column, mirrored the other way
                pin2 = (x2 + sg * 7.62, y2)               # its DIN is on the same side as this DOUT
                s.wire(pdout, (xu, pdout[1]), (xu, y2), pin2)
                s.label(name, xu, yc + H / 2, 0)
    # bead table
    OX, OY, PY = 299.72, 88.9, 22.86
    s.text("LED supply: ferrite bead per slot-line crossing (600 R @ 100 MHz)", OX - 5.08, OY - 12.7, 1.5)
    for i, b in enumerate(beads):
        y = OY + i * PY
        s.place(b, OX + 20.32, y, 90)
        s.set_prop(b, "Reference", OX + 20.32, y - 4.6, 90, ""); s.set_prop(b, "Value", OX + 20.32, y - 3.0, 90, "")
        p1 = s.pin(b, "1"); p2 = s.pin(b, "2")
        n_in = pin[(b, "1")]; n_out = pin[(b, "2")]
        s.wire((OX, y), p1)
        if n_in == "+5V": s.power("+5V", OX, y, 0)
        else: s.glabel(n_in, OX, y, 180, "passive")
        s.wire(p2, (p2[0] + 12.7, y)); s.glabel(n_out, p2[0] + 12.7, y, 0, "passive")
        f = "#FLG10%d" % (i + 1)
        if f in s.sym:
            s.place(f, p2[0] + 5.08, y, 0)
            s.set_prop(f, "Value", p2[0] + 5.08, y - 5.5, 0, "", hide=True)
    # text
    s.text(title, 12.7, 15.24, 2.5)
    for j, t in enumerate(chain_txt):
        s.text(t, 12.7, 21.59 + 3.81 * j, 1.27)
    ty = 40.64
    for t in notes:
        lines = textwrap.wrap(t, 200)
        for ln in lines:
            s.text(ln, 12.7, ty, 1.27); ty += 3.81
        ty += 1.27
    s.set_paper("A3")
    s.save(dst)
    return s


if __name__ == "__main__":
    tidy(sys.argv[1], sys.argv[2], sys.argv[3])
