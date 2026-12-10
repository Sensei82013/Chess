"""Make JLCPCB order files for the NFC 2x2 test board. KiCad's Python.

    python fab_nfc_test.py <board.kicad_pcb> <out dir>

Writes, into <out dir>:
  gerbers/                  Gerbers + Excellon drill files
  NFC-Test-2x2-gerbers.zip  the zip to upload to JLCPCB
  NFC-Test-2x2-BOM.csv      JLCPCB BOM: Comment, Designator, Footprint, LCSC Part #
  NFC-Test-2x2-CPL.csv      JLCPCB placement: Designator, Mid X, Mid Y, Layer, Rotation

The board is loaded from a temporary copy and every pour is refilled first,
so the Gerbers never carry a stale fill. The real board isn't touched.
LCSC part numbers come from a footprint field named "LCSC" if one is set;
otherwise from tools/jlc_parts.json (value + footprint; added 2026-12-06), else the column is empty
and has to be matched on JLCPCB's site.
All parts are on the bottom, so check the rotations in JLCPCB's preview.
"""
import csv, os, shutil, subprocess, sys, tempfile, zipfile
import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jlc_parts

CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
src, out = sys.argv[1], sys.argv[2]
ToMM = pcbnew.ToMM
gdir = os.path.join(out, "gerbers")
if os.path.isdir(gdir):
    shutil.rmtree(gdir)
os.makedirs(gdir)

tmp = tempfile.mkdtemp()
board = os.path.join(tmp, "NFC-Test-2x2.kicad_pcb")
shutil.copy(src, board)
pro = os.path.splitext(src)[0] + ".kicad_pro"
if os.path.exists(pro):
    shutil.copy(pro, os.path.join(tmp, "NFC-Test-2x2.kicad_pro"))
b = pcbnew.LoadBoard(board)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(board, b)

run = lambda *a: subprocess.run([CLI, *a], check=True, capture_output=True, text=True)
run("pcb", "export", "gerbers", "--layers", LAYERS, "--subtract-soldermask", "-o", gdir + os.sep, board)
run("pcb", "export", "drill", "--format", "excellon", "--drill-origin", "absolute", "--excellon-units", "mm",
    "--excellon-separate-th", "-o", gdir + os.sep, board)
files = sorted(os.listdir(gdir))
zpath = os.path.join(out, "NFC-Test-2x2-gerbers.zip")
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
    for f in files:
        z.write(os.path.join(gdir, f), f)

b = pcbnew.LoadBoard(board)
groups, cpl = {}, []
for f in b.GetFootprints():
    ref = f.GetReference()
    if f.IsExcludedFromBOM() or f.IsDNP() or ref.startswith(("H", "#")):
        continue
    fp = f.GetFPID().GetUniStringLibItemName()
    lcsc = f.GetFieldText("LCSC") if f.HasFieldByName("LCSC") else ""
    lcsc = lcsc or jlc_parts.lookup(f.GetValue(), fp)[0]
    groups.setdefault((f.GetValue(), fp, lcsc), []).append(ref)
    p = f.GetPosition()
    cpl.append([ref, f"{ToMM(p.x):.4f}mm", f"{-ToMM(p.y):.4f}mm", "Bottom" if f.IsFlipped() else "Top",
                f"{f.GetOrientationDegrees() % 360:.1f}"])
key = lambda r: (r.rstrip("0123456789"), int(r[len(r.rstrip("0123456789")):] or 0))
with open(os.path.join(out, "NFC-Test-2x2-BOM.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for (val, fp, lcsc), refs in sorted(groups.items(), key=lambda kv: key(sorted(kv[1], key=key)[0])):
        w.writerow([val, ",".join(sorted(refs, key=key)), fp, lcsc])
with open(os.path.join(out, "NFC-Test-2x2-CPL.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    w.writerows(sorted(cpl, key=lambda r: key(r[0])))
shutil.rmtree(tmp, ignore_errors=True)
print(f"{len(files)} Gerber/drill files -> {zpath}")
print(f"BOM: {len(groups)} lines, {sum(len(v) for v in groups.values())} parts; "
      f"{sum(1 for k in groups if k[2])} lines have an LCSC number")
print(f"CPL: {len(cpl)} placements, sides {sorted({r[3] for r in cpl})}")
