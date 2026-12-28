"""JLCPCB order files for the self-moving piece's two boards. KiCad's Python.

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" "Chess Board/tools/piece/fab_piece.py"

Piece Drive -> PCBs/product/Piece Drive/fab/  gerbers zip, BOM-CPL/ (BOM, CPL in JLC's terms, README)
Piece Coil  -> PCBs/product/Piece Coil/fab/   gerbers zip, README (nothing is fitted on it)

Same rules as fab_tiles.py: made from a refilled temporary copy, every BOM line has an LCSC number, and every
part is placed in a model of JLC's machine and must land on our pads. JLC's own footprints for these parts are
in piece/jlc_footprints.json (read from easyeda.com); piece/jlc_rotations.json is fitted from them here.
"""
import csv, json, os, shutil, subprocess, sys, tempfile, zipfile
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, ".."), os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", "KiCad", "tools"))]
import paths, jlc_fit                                                     # noqa: E402
CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
FPS, ROT = os.path.join(HERE, "jlc_footprints.json"), os.path.join(HERE, "jlc_rotations.json")
OUTER = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
HAND = {"SC1": "5 F 2.7 V supercapacitor, KYOCERA AVX SCCS20B505SRB (square pad = +, the long leg)",
        "D4": "red 3 mm LED, from below, short leg (cathode) in the square pad", "D5": "red 3 mm LED, from below, short leg (cathode) in the square pad",
        "Q2": "Vishay TEPT4400 phototransistor, from below, short leg (collector) in the square pad",
        "Q3": "Vishay TEPT4400 phototransistor, from below, short leg (collector) in the square pad",
        "J1, J2": "4 stiff wires to the coil board", "J4, J5": "the two motors' wires"}


def natural(r):
    p = r.rstrip("0123456789"); return (p, int(r[len(p):] or 0))


def gerbers(name, layers, fab):
    src = os.path.join(paths.TILES, name, name + ".kicad_pcb"); d = os.path.dirname(src)
    if any(f.endswith(".lck") for f in os.listdir(d)):
        raise SystemExit(name + " is open in KiCad: close it first")
    if os.path.isdir(fab): shutil.rmtree(fab)
    os.makedirs(fab)
    tmp = tempfile.mkdtemp(); n = name.replace(" ", "-"); board = os.path.join(tmp, n + ".kicad_pcb")
    shutil.copy(src, board); shutil.copy(src[:-10] + ".kicad_pro", os.path.join(tmp, n + ".kicad_pro"))
    b = pcbnew.LoadBoard(board); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(board, b)
    g = os.path.join(tmp, "g"); os.makedirs(g)
    for a in (("gerbers", "--layers", layers, "--subtract-soldermask"),
              ("drill", "--format", "excellon", "--drill-origin", "absolute", "--excellon-units", "mm", "--excellon-oval-format", "alternate", "--excellon-separate-th")):
        subprocess.run([CLI, "pcb", "export", a[0], *a[1:], "-o", g + os.sep, board], check=True, capture_output=True)
    fs = sorted(f for f in os.listdir(g) if not f.endswith(".gbrjob"))
    with zipfile.ZipFile(os.path.join(fab, n + "-gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for f in fs: z.write(os.path.join(g, f), f)
    print(name, len(fs), "gerber/drill files:", ", ".join(f.replace(n, "") for f in fs))
    return tmp, board, n


def drive():
    name = "Piece Drive"; fab = os.path.join(paths.TILES, name, "fab")
    tmp, board, n = gerbers(name, OUTER.replace("B.Cu", "In1.Cu,In2.Cu,B.Cu"), fab)
    bc = os.path.join(fab, "BOM-CPL"); os.makedirs(bc)
    b = pcbnew.LoadBoard(board)
    jlc_fit.cmd_fit(board, FPS, ROT, {})
    rots = json.load(open(ROT, encoding="utf-8")); groups, cpl, bad = {}, [], []
    for f in b.GetFootprints():
        ref = f.GetReference()
        if ref in HAND or f.IsExcludedFromBOM() or f.IsExcludedFromPosFiles() or f.IsDNP(): continue
        fp = f.GetFPID().GetUniStringLibItemName(); lc = f.GetFieldText("LCSC") if f.HasFieldByName("LCSC") else ""
        groups.setdefault((f.GetValue(), fp, lc), []).append(ref); rt = rots.get(lc)
        if not lc or not rt or rt["footprint"] != fp: bad.append((ref, lc, fp)); continue
        x, y = jlc_fit.local_to_board(f, *rt["origin"])
        cpl.append([ref, "%.4fmm" % x, "%.4fmm" % -y, "Top", "%g" % round((f.GetOrientationDegrees() + rt["alpha"]) % 360, 3)])
    lines = sorted(groups.items(), key=lambda kv: natural(sorted(kv[1], key=natural)[0]))
    with open(os.path.join(bc, n + "-BOM.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (v, fp, lc), refs in lines: w.writerow([v, ",".join(sorted(refs, key=natural)), fp, lc])
    cp = os.path.join(bc, n + "-CPL.csv")
    with open(cp, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]); w.writerows(sorted(cpl, key=lambda r: natural(r[0])))
    mis = jlc_fit.cmd_check(board, FPS, cp, {}, skip=set())
    with open(os.path.join(bc, "README.txt"), "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write("Piece Drive: JLCPCB order (written by tools/piece/fab_piece.py)\n\n"
                 "Bare board: 28 x 28 mm, 4 layers, FR4, 1.0 mm, GREEN, lead-free HASL, 1 oz outer / 0.5 oz inner, single PCB.\n"
                 "Vias 0.3 mm hole / 0.5 mm, tented. Thinnest track 0.15 mm, smallest gap 0.13 mm.\n"
                 "Assembly: Economic PCBA, TOP side. (Economic takes 4 layers at 1.0 mm only in green.)\n"
                 "Look at JLC's placement preview: D3's cathode mark and pin 1 of U1-U9 and Q1 (JLC has no drawing for U9, so look at its dot twice).\n\n"
                 "Placed by JLC: %d parts on %d BOM lines.\n\nFitted by hand (not in these files):\n" % (len(cpl), len(lines)))
        for r, t in HAND.items(): fh.write("  %s: %s\n" % (r, t))
    print("  BOM %d lines, %d parts, bad %s, misplaced %s" % (len(lines), len(cpl), bad, mis)); shutil.rmtree(tmp, ignore_errors=True)
    if bad or mis: raise SystemExit("not ready to order")


def coil():
    name = "Piece Coil"; fab = os.path.join(paths.TILES, name, "fab")
    tmp, board, n = gerbers(name, "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts", fab)
    with open(os.path.join(fab, "README.txt"), "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write("Piece Coil: JLCPCB order (written by tools/piece/fab_piece.py)\n\n"
                 "Bare board only, no assembly: 29.8 x 29.8 mm, 2 layers, FR4, 0.6 mm, lead-free HASL, 1 oz copper, any colour.\n"
                 "Vias 0.3 mm hole / 0.5 mm, tented. Thinnest track 0.13 mm, smallest gap 0.12 mm.\n"
                 "The coil's turns are one net on purpose; JLC may ask about 'shorted' pads J1/J2: that is the coil.\n")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    drive(); coil()
