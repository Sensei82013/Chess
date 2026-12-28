"""Symbols and footprints of the self-moving piece's boards, added to the ChessBoard library (PCBs/lib).
Only adds or refreshes the entries listed here; everything else in the library is left alone. System Python."""
import os, shutil, sys, time, uuid
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import paths                                                            # noqa: E402
import piece_geom as g                                                  # noqa: E402
STOCK = r"C:\Program Files\KiCad\9.0\share\kicad\footprints"
SEED = uuid.UUID("5a1c0c57-6b1e-4f6e-9a55-2f0f7b0c2612")


def box(name, desc, left=(), right=(), top=(), bottom=(), w=None, h=None, ds=""):
    """a rectangular symbol; pins are (number, name, type, position in grid steps from the centre)"""
    G = 2.54
    ys = [abs(p[3]) for p in list(left) + list(right)] or [1]
    xs = [abs(p[3]) for p in list(top) + list(bottom)] or [1]
    H = (h or max(ys) + 1.5) * G; W = (w or max(max(xs) + 1, 3)) * G
    eff = "(effects (font (size 1.27 1.27))%s)"
    s = ['\t(symbol "%s"' % name, '\t\t(pin_names (offset 1.016))', '\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)']
    for k, v, x, y, hide in (("Reference", "U", -W, H + 1.27, ""), ("Value", name, 0, H + 1.27, ""), ("Footprint", "", 0, 0, " (hide yes)"),
                             ("Datasheet", ds, 0, 0, " (hide yes)"), ("Description", desc, 0, 0, " (hide yes)")):
        s.append('\t\t(property "%s" "%s" (at %.4g %.4g 0) %s)' % (k, v, x, y, eff % hide))
    s.append('\t\t(symbol "%s_0_1" (rectangle (start %.4g %.4g) (end %.4g %.4g) (stroke (width 0.254) (type default)) (fill (type background))))'
             % (name, -W, H, W, -H))
    s.append('\t\t(symbol "%s_1_1"' % name)
    for side, plist in (("l", left), ("r", right), ("t", top), ("b", bottom)):
        for num, nm, typ, k in plist:
            x, y, a = {"l": (-W - G, k * G, 0), "r": (W + G, k * G, 180), "t": (k * G, H + G, 270), "b": (k * G, -H - G, 90)}[side]
            s.append('\t\t\t(pin %s line (at %.5g %.5g %d) (length 2.54) (name "%s" %s) (number "%s" %s))' % (typ, x, y, a, nm, eff % "", num, eff % ""))
    s += ["\t\t)", "\t\t(embedded_fonts no)", "\t)"]
    return "\n".join(s)


SYMBOLS = {
    "TPS61023": box("TPS61023", "Boost converter, 0.5-5.5 V in, 3.7 A switch, SOT-563", left=[("3", "VIN", "power_in", 1), ("2", "EN", "input", -1)],
                    right=[("6", "VOUT", "power_out", 1), ("1", "FB", "input", -1)], top=[("5", "SW", "passive", 0)], bottom=[("4", "GND", "power_in", 0)],
                    w=3, h=2, ds="https://www.ti.com/lit/ds/symlink/tps61023.pdf"),
    "NT3H2111": box("NT3H2111", "NTAG I2C plus 1k: NFC tag with an I2C port and a field-detect output, XQFN-8",
                    left=[("1", "LA", "passive", 1.5), ("8", "LB", "passive", -1.5)],
                    right=[("6", "VCC", "power_in", 2), ("5", "SDA", "bidirectional", 1), ("3", "SCL", "input", 0), ("4", "FD", "open_collector", -1),
                           ("7", "VOUT", "passive", -2)], bottom=[("2", "VSS", "power_in", 0)], w=3, h=3),
    "XC61CC2502": box("XC61CC2502", "2.5 V voltage detector, push-pull output, high above the threshold, 0.7 uA, SOT-23",
                      left=[("1", "VOUT", "output", 0)], top=[("3", "VIN", "power_in", 0)], bottom=[("2", "VSS", "power_in", 0)], w=3, h=2),
    "NMOS_Dual_SOT363": box("NMOS_Dual_SOT363", "Two N-channel MOSFETs, SOT-363", top=[("6", "D1", "passive", -1), ("3", "D2", "passive", 1)],
                            right=[("2", "G1", "input", 0.5), ("5", "G2", "input", -0.5)], bottom=[("1", "S1", "passive", -1), ("4", "S2", "passive", 1)], w=3, h=2.5),
    # pin names as ST's LSM6DS3TR-C, which has the same pins: either part fits the footprint
    "SC7U22": box("SC7U22", "6-axis motion sensor (gyro + accelerometer), I2C, 1.71-3.6 V, LGA-14; same pins as ST LSM6DS3TR-C",
                  left=[("12", "CS", "input", 2), ("1", "SA0", "input", 1), ("2", "SDX", "passive", 0), ("3", "SCX", "passive", -1)],
                  right=[("14", "SDA", "bidirectional", 2), ("13", "SCL", "input", 1), ("4", "INT1", "output", 0), ("9", "INT2", "output", -1),
                         ("10", "NC", "no_connect", -2), ("11", "NC", "no_connect", -3)],
                  top=[("5", "VDDIO", "power_in", -1), ("8", "VDD", "power_in", 1)], bottom=[("6", "GND", "power_in", -1), ("7", "GND", "power_in", 1)], w=4, h=4.5,
                  ds="https://www.silan.com.cn/en/index.php/product/details/3422.html"),
}


def add_symbols():
    t = open(paths.SYMLIB, encoding="utf-8").read()
    for n, blk in SYMBOLS.items():
        i = t.find('\n\t(symbol "%s"' % n)
        if i >= 0:
            j, d = i + 1, 0
            while True:
                d += {"(": 1, ")": -1}.get(t[j], 0)
                j += 1
                if d == 0 and t[j - 1] == ")":
                    break
            t = t[:i] + t[j:]
        k = t.rstrip().rindex(")")
        t = t[:k].rstrip() + "\n" + blk + "\n)\n"
    tmp = paths.SYMLIB + ".tmp"
    open(tmp, "w", encoding="utf-8", newline="\n").write(t)
    for k in range(20):                                     # a virus scan can hold the file for a moment
        try:
            os.replace(tmp, paths.SYMLIB); return
        except OSError:
            time.sleep(0.5)
    raise SystemExit("could not replace %s (is it open?); the new text is in %s" % (paths.SYMLIB, tmp))


# ---------------------------------------------------------------- footprints
def u(*a):
    return str(uuid.uuid5(SEED, "|".join(map(str, a))))


def fp(name, desc, body, attr="smd", tags="", model=None):
    t = ['(footprint "%s"' % name, '\t(version 20241229)', '\t(generator "piece_lib")', '\t(layer "F.Cu")', '\t(descr "%s")' % desc, '\t(tags "%s")' % tags]
    for k, y, lay in (("Reference", -2.2, "F.SilkS"), ("Value", 2.2, "F.Fab")):
        t.append('\t(property "%s" "%s" (at 0 %g 0) (layer "%s") (uuid "%s") (effects (font (size 0.8 0.8) (thickness 0.12))))'
                 % (k, "REF**" if k == "Reference" else name, y, lay, u(name, k)))
    t.append("\t(attr %s)" % attr)
    t += body
    if model and model.endswith("#"):
        t.append('\t(model "%s' % model[:-1])
    elif model:
        t.append('\t(model "%s" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))' % model)
    t.append("\t(embedded_fonts no)\n)\n")
    open(os.path.join(paths.PRETTY, name + ".kicad_mod"), "w", encoding="utf-8", newline="\n").write("\n".join(t))


def line(name, k, a, b, lay, w=0.1):
    return '\t(fp_line (start %.4g %.4g) (end %.4g %.4g) (stroke (width %g) (type solid)) (layer "%s") (uuid "%s"))' % (*a, *b, w, lay, u(name, k, lay))


def rect(name, k, x0, y0, x1, y1, lay, w=0.05):
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return [line(name, "%s%d" % (k, i), P[i], P[i + 1], lay, w) for i in range(4)]


def pad(name, num, x, y, w, h, shape="roundrect", kind="smd", drill=None, layers='"F.Cu" "F.Mask" "F.Paste"'):
    rr = " (roundrect_rratio 0.2)" if shape == "roundrect" else ""
    d = " (drill %s)" % drill if drill else ""
    return '\t(pad "%s" %s %s (at %.4g %.4g) (size %.4g %.4g)%s (layers %s)%s (uuid "%s"))' % (num, kind, shape, x, y, w, h, d, layers, rr, u(name, "p", num, x, y))


def footprints():
    for lib, f in (("Package_DFN_QFN", "QFN-28_4x4mm_P0.5mm"), ("Package_SON", "Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm"),
                   ("Package_TO_SOT_SMD", "SOT-23"), ("Package_TO_SOT_SMD", "SOT-363_SC-70-6"), ("Package_TO_SOT_SMD", "SOT-563"),
                   ("Inductor_SMD", "L_1008_2520Metric"), ("Package_LGA", "LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y")):
        dst = os.path.join(paths.PRETTY, f + ".kicad_mod")
        if not os.path.exists(dst):
            shutil.copy(os.path.join(STOCK, lib + ".pretty", f + ".kicad_mod"), dst)
    n = "XQFN-8_1.6x1.6mm_P0.5mm_SOT902"
    b = [pad(n, "1", -0.6, -0.5, 0.4, 0.28, "rect")] + [pad(n, *p, "rect") for p in
         (("2", -0.6, 0, 0.4, 0.22), ("3", -0.6, 0.5, 0.4, 0.22), ("4", 0, 0.6, 0.22, 0.4), ("5", 0.6, 0.5, 0.4, 0.22), ("6", 0.6, 0, 0.4, 0.22),
          ("7", 0.6, -0.5, 0.4, 0.22), ("8", 0, -0.6, 0.22, 0.4))]
    b += rect(n, "f", -0.8, -0.8, 0.8, 0.8, "F.Fab", 0.1) + rect(n, "c", -1.05, -1.05, 1.05, 1.05, "F.CrtYd")
    b += [line(n, "s1", (-0.95, -0.95), (-0.5, -0.95), "F.SilkS", 0.12), line(n, "s2", (-0.95, -0.95), (-0.95, -0.75), "F.SilkS", 0.12)]
    fp(n, "NXP SOT902-3 (XQFN8, 1.6 x 1.6 x 0.5 mm), pads as JLC/EasyEDA's footprint for C710403", b, tags="NTAG NT3H2111")
    TH = '"*.Cu" "*.Mask"'
    n = "MotorWires_1x04_P1.8mm"
    b = [pad(n, str(k + 1), 0, (k - 1.5) * 1.8, 1.4, 1.4, "rect" if k == 0 else "oval", "thru_hole", 0.8, TH) for k in range(4)]
    b += rect(n, "c", -0.75, -3.45, 0.75, 3.45, "F.CrtYd")
    fp(n, "Four plated holes for one PM08-2 micro stepper's wires (A+ A- B+ B-), which come up from the motor below", b, attr="through_hole exclude_from_pos_files exclude_from_bom", tags="stepper")
    n = "HeaderPins_1x02_P2.54mm"
    b = [pad(n, str(k + 1), 0, (k - 0.5) * 2.54, 1.7, 1.7, "rect" if k == 0 else "circle", "thru_hole", 1.0, TH) for k in range(2)]
    b += rect(n, "c", -1.1, -2.4, 1.1, 2.4, "F.CrtYd")
    fp(n, "Two stiff wires (cut-off LED legs do) that carry a coil of the coil board up to the drive board", b, attr="through_hole exclude_from_pos_files exclude_from_bom", tags="header")
    n = "SuperCap_D10.0mm_P5.0mm_Raised"
    b = [pad(n, str(k + 1), (k - 0.5) * 5, 0, 1.8, 1.8, "rect" if k == 0 else "circle", "thru_hole", 0.9, TH) for k in range(2)]
    b += rect(n, "c1", -3.65, -1.15, -1.35, 1.15, "F.CrtYd") + rect(n, "c2", 1.35, -1.15, 3.65, 1.15, "F.CrtYd")
    b += [line(n, "p1", (-4.6, 0), (-3.9, 0), "F.SilkS", 0.15), line(n, "p2", (-4.25, -0.35), (-4.25, 0.35), "F.SilkS", 0.15)]
    b.append('\t(fp_circle (center 0 0) (end 5 0) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab") (uuid "%s"))' % u(n, "o"))
    fp(n, "Supercapacitor 10 mm across, legs 5 mm apart, standing 1.5 mm above the board so that low parts fit under it", b, attr="through_hole exclude_from_pos_files", tags="supercapacitor",
       model="${KICAD9_3DMODEL_DIR}/Capacitor_THT.3dshapes/CP_Radial_D10.0mm_P5.00mm.step\" (offset (xyz -2.5 0 1.5)) (scale (xyz 1 1 2)) (rotate (xyz 0 0 0)))#")
    for n, let, what in (("LED_D3.0mm_Below", "K", "3 mm LED: pad 1 = cathode (flat side, short leg)"), ("PhotoTr_D3.0mm_Below", "C", "TEPT4400 3 mm phototransistor: pad 1 = collector")):
        b = [pad(n, str(k + 1), (k - 0.5) * 2.54, 0, 1.5, 1.5, "rect" if k == 0 else "circle", "thru_hole", 0.9, TH) for k in range(2)]
        b += rect(n, "c", -2.05, -1.9, 2.05, 1.9, "F.CrtYd") + [line(n, "f", (-1.3, -0.95), (-1.3, 0.95), "F.Fab")]
        b.append('\t(fp_circle (center 0 0) (end 1.6 0) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab") (uuid "%s"))' % u(n, "o"))
        b.append('\t(fp_text user "%s" (at -1.27 -1.35 0) (layer "F.SilkS") (uuid "%s") (effects (font (size 0.8 0.8) (thickness 0.13))))' % (let, u(n, "t")))
        fp(n, what + ". It hangs under the board, looking down", b, attr="through_hole exclude_from_pos_files", tags="line sensor")
    n = "SWD_1x05_P1.27mm"
    b = [pad(n, str(k + 1), 0, (k - 2) * 1.27, 1.6, 0.95, "rect" if k == 0 else "oval", "thru_hole", 0.65, TH) for k in range(5)]
    b += rect(n, "c", -1.0, -3.2, 1.0, 3.2, "F.CrtYd")
    fp(n, "Programming holes: VCAP SWDIO GND SWCLK NRST, 1.27 mm pitch (header or wires)", b, attr="through_hole exclude_from_pos_files exclude_from_bom", tags="SWD")


def coil_fp(name, desc, pins_y):
    """the two header-pin holes of a printed coil. The coil itself is real tracks and a via on net 1, drawn by
    make_piece_coil.py; it ends on the small pad beside hole 2, which this footprint ties to hole 2 (a net tie)."""
    TH = '"*.Cu" "*.Mask"'
    x, y = g.PIN_PITCH / 2, -pins_y
    b = ['\t(net_tie_pad_groups "1, 2")']
    b += [pad(name, str(k + 1), sx * x, y, 1.7, 1.7, "rect" if k == 0 else "circle", "thru_hole", 1.0, TH) for k, sx in enumerate((-1, 1))]
    b.append(pad(name, "1", x, y + g.TIE, 0.4, 0.4, "circle", "smd", None, '"B.Cu"'))
    b.append(line(name, "tie", (x, y + g.TIE), (x, y + 0.6), "B.Cu", 0.3))
    fp(name, desc, b, attr="through_hole exclude_from_pos_files exclude_from_bom", tags="coil NFC")


if __name__ == "__main__":
    add_symbols(); footprints()
    coil_fp("PieceCoil_Charge", "Charging coil of the self-moving piece: 3 + 3 turns at the rim", g.CHG_PINS_Y)
    coil_fp("PieceCoil_Tag", "Tag coil of the self-moving piece: 4 + 4 turns between the wheels", g.TAG_PINS_Y)
    print("ChessBoard library: %d symbols refreshed, footprints written" % len(SYMBOLS))
