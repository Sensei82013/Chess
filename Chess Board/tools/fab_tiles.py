"""JLCPCB order files for the four tiles (user, 2026-12-06: "for each tile board, a zip folder for the
gerbers and keep a separate folder for BOM and CPL files"). KiCad's Python.

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" fab_tiles.py [tile ...]      (default: all four)

For each tile, into PCBs/product/Tile <name>/fab/ (rewritten each run):
  Tile-<name>-gerbers.zip      Gerbers (F/B Cu, Paste, Silkscreen, Mask, Edge.Cuts) + Excellon drills
                               (PTH and NPTH apart; the plated slits as G85 slots, "alternate" mode,
                               which JLC asks for), absolute origin, mm
  BOM-CPL/Tile-<name>-BOM.csv  Comment, Designator, Footprint, LCSC Part #  (JLC's BOM columns)
  BOM-CPL/Tile-<name>-CPL.csv  Designator, Mid X, Mid Y, Layer, Rotation    (JLC's CPL columns)
  BOM-CPL/README.txt           order settings, parts JLC doesn't fit, where the LCSC numbers came from

Made from a temporary copy with every pour refilled, as fab_nfc_test.py does; the real board isn't
touched. The BOM and CPL hold the same parts: everything not excluded from the BOM or the position
files and not DNP, less HAND_FIT (so the slits, coil pads, holes, link pads, JP1 and the hand-soldered
ESP32 U10 are left out). J2, the USB-C, is in the BOM and CPL since 2026-12-15 (Hroparts TYPE-C-31-M-12,
C165948: shell legs in plated slots, so JLC can place it).

CPL in JLC's own terms (user, 2026-12-06: JLC's preview had ICs 90/180 degrees off, the side LEDs
turned and shifted, the 45-degree caps across their pads). JLC places its own footprint for each LCSC
number and reads a bottom-side angle counter-clockwise as seen from below, so per part:
    R = (180 - theta + alpha) mod 360 on the bottom (theta + alpha on top), at JLC's footprint origin,
with alpha and the origin from tools/jlc_rotations.json (made by KiCad/tools/jlc_fit.py from JLC's
footprints in tools/jlc_footprints.json). A placed part with no entry stops the run. After writing,
every CPL is checked with jlc_fit.py's model of JLC's placement: each part's pads must land on ours.

LCSC numbers: a footprint's own LCSC field, else tools/jlc_parts.json (value + footprint), which holds
the parts the boards carry no field for (user, 2026-12-06: every BOM line gets a number). A line still
blank is listed in the README and makes the run exit with an error: add it to jlc_parts.json.
"""
import csv, json, os, shutil, subprocess, sys, tempfile, zipfile
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "KiCad", "tools")))
import paths
import jlc_parts
import jlc_fit

CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
TILES = ("A1-D4", "E1-H4", "E5-H8", "A5-D8")
ToMM = pcbnew.ToMM
ROTATIONS = json.load(open(os.path.join(HERE, "jlc_rotations.json"), encoding="utf-8"))
JLC_FOOTPRINTS = os.path.join(HERE, "jlc_footprints.json")
PARTS_TABLE = os.path.join(HERE, "jlc_parts.json")
HAND_FIT = {"U10": "ESP32-S3-WROOM-1-N16R8 (JLC places it only with Standard PCBA: bought separately "
                   "(Mouser 356-ESP32S3WRM1N16R8, LCSC C2913202) and hand-soldered; JLC still pastes its pads)"}


def natural(r):
    p = r.rstrip("0123456789")
    return (p, int(r[len(p):] or 0))


def make(tile):
    tdir = os.path.join(paths.TILES, f"Tile {tile}")
    src = os.path.join(tdir, f"Tile {tile}.kicad_pcb")
    for f in os.listdir(tdir):
        if f.startswith("~") and f.endswith(".lck"):
            raise SystemExit(f"{tile} is open in KiCad ({f}): close it first")
    fab = os.path.join(tdir, "fab")
    if os.path.isdir(fab):
        shutil.rmtree(fab)
    bc = os.path.join(fab, "BOM-CPL")
    os.makedirs(bc)
    name = f"Tile-{tile}"

    tmp = tempfile.mkdtemp()
    board = os.path.join(tmp, name + ".kicad_pcb")
    shutil.copy(src, board)
    shutil.copy(os.path.splitext(src)[0] + ".kicad_pro", os.path.join(tmp, name + ".kicad_pro"))
    b = pcbnew.LoadBoard(board)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(board, b)

    gdir = os.path.join(tmp, "gerbers")
    os.makedirs(gdir)
    run = lambda *a: subprocess.run([CLI, *a], check=True, capture_output=True, text=True)
    run("pcb", "export", "gerbers", "--layers", LAYERS, "--subtract-soldermask", "-o", gdir + os.sep, board)
    run("pcb", "export", "drill", "--format", "excellon", "--drill-origin", "absolute", "--excellon-units", "mm",
        "--excellon-oval-format", "alternate", "--excellon-separate-th", "-o", gdir + os.sep, board)
    files = sorted(f for f in os.listdir(gdir) if not f.endswith(".gbrjob"))
    zpath = os.path.join(fab, name + "-gerbers.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(os.path.join(gdir, f), f)

    b = pcbnew.LoadBoard(board)
    groups, cpl, left_out, from_table, no_rot = {}, [], [], set(), []
    for f in b.GetFootprints():
        ref = f.GetReference()
        if ref in HAND_FIT:
            left_out.append(ref)
            continue
        if f.IsExcludedFromBOM() or f.IsExcludedFromPosFiles() or f.IsDNP():
            continue
        fp = f.GetFPID().GetUniStringLibItemName()
        lcsc = f.GetFieldText("LCSC") if f.HasFieldByName("LCSC") else ""
        if not lcsc:                                   # no field on the board: the parts table
            lcsc, _ = jlc_parts.lookup(f.GetValue(), fp)
            if lcsc:
                from_table.add((f.GetValue(), fp))
        groups.setdefault((f.GetValue(), fp, lcsc), []).append(ref)
        rt = ROTATIONS.get(lcsc)                       # JLC's footprint for this part: angle and origin
        if not rt or rt["footprint"] != fp:
            no_rot.append(f"{ref} {lcsc} {fp}")
            continue
        th = f.GetOrientationDegrees()
        rj = (180 - th + rt["alpha"]) % 360 if f.IsFlipped() else (th + rt["alpha"]) % 360
        x, y = jlc_fit.local_to_board(f, *rt["origin"])
        cpl.append([ref, f"{x:.4f}mm", f"{-y:.4f}mm", "Bottom" if f.IsFlipped() else "Top", f"{round(rj, 3):g}"])
    lines = sorted(groups.items(), key=lambda kv: natural(sorted(kv[1], key=natural)[0]))
    with open(os.path.join(bc, name + "-BOM.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (val, fp, lcsc), refs in lines:
            w.writerow([val, ",".join(sorted(refs, key=natural)), fp, lcsc])
    cpl_path = os.path.join(bc, name + "-CPL.csv")
    with open(cpl_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(sorted(cpl, key=lambda r: natural(r[0])))
    parts = {(p["value"], p["footprint"]): p["lcsc"] for p in json.load(open(PARTS_TABLE, encoding="utf-8"))["parts"]}
    misplaced = jlc_fit.cmd_check(board, JLC_FOOTPRINTS, cpl_path, parts, skip=set(HAND_FIT))

    no_lcsc = [(val, fp, len(refs)) for (val, fp, lcsc), refs in lines if not lcsc]
    edge = b.GetBoardEdgesBoundingBox()
    vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
    holes = "/".join(f"{ToMM(d):g}" for d in sorted({v.GetDrillValue() for v in vias}))
    pads = "/".join(f"{ToMM(w):g}" for w in sorted({v.GetWidth(pcbnew.F_Cu) for v in vias}))
    with open(os.path.join(bc, "README.txt"), "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(f"Tile {tile}: JLCPCB order files (written by tools/fab_tiles.py)\n\n"
                 f"Gerbers: ../{name}-gerbers.zip\n"
                 f"Board: {round(ToMM(edge.GetWidth()))} x {round(ToMM(edge.GetHeight()))} mm, 2 layers, FR4 1.6 mm, "
                 "black solder mask, white silkscreen, lead-free HASL, 1 oz copper.\n"
                 "Plated slots: 0.5 mm wide (the LED slits), in the PTH drill file.\n"
                 f"Vias: {holes} mm hole / {pads} mm pad, so \"Min via hole size\" 0.3 mm (the standard option). "
                 "Via covering: Tented (not Plugged or filled: the 0.5 mm slits must stay open for the LED light).\n"
                 "Order number: choose \"Remove Mark\" (or specify a location), so JLC prints nothing on the art.\n"
                 "Assembly: bottom side only. The CPL is in JLC's own terms: each part's angle and centre are for\n"
                 "JLC's footprint of that LCSC part (bottom side: counter-clockwise as seen from below), checked\n"
                 "so that every part's pads land on ours. Glance at JLC's placement preview all the same.\n\n"
                 f"Parts placed by JLC: {sum(len(r) for _, r in lines)} on {len(lines)} BOM lines.\n")
        if left_out:
            fh.write("\nNot in the BOM/CPL (fitted by hand):\n")
            for r in left_out:
                fh.write(f"  {r}: {HAND_FIT[r]}\n")
        if from_table:
            fh.write(f"\nLCSC numbers: {len(from_table)} lines from tools/jlc_parts.json (looked up on JLC "
                     f"{jlc_parts.checked()}: part, rating, stock), the rest from the boards' LCSC fields.\n")
        if no_lcsc:
            fh.write(f"\nBOM lines with no LCSC number ({len(no_lcsc)}): add them to tools/jlc_parts.json.\n")
            for val, fp, n in no_lcsc:
                fh.write(f"  {val:<24} {fp:<42} x{n}\n")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"{tile}: {len(files)} Gerber/drill files -> {zpath}")
    print(f"  BOM {len(lines)} lines / {sum(len(v) for v in groups.values())} parts, "
          f"{len(no_lcsc)} lines without LCSC; CPL {len(cpl)} placements, sides {sorted({r[3] for r in cpl})}; "
          f"left out {left_out}; no JLC rotation {no_rot}; misplaced in JLC's model {misplaced}")
    return no_lcsc + [("no JLC rotation:", r, 1) for r in no_rot] + ([("misplaced:", str(misplaced), 1)] if misplaced else [])


blank = {}
for t in (sys.argv[1:] or TILES):
    assert t in TILES, t
    nb = make(t)
    if nb:
        blank[t] = nb
if blank:
    for t, nb in blank.items():
        print(f"ERROR {t}:", [f"{v} {fp}" for v, fp, _ in nb])
    raise SystemExit("missing LCSC numbers go in tools/jlc_parts.json; a part with no JLC rotation needs its JLC "
                     "footprint in tools/jlc_footprints.json, then KiCad/tools/jlc_fit.py fit; then rerun")
