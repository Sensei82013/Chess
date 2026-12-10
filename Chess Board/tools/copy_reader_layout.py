"""Copy one reader's hand placement to the other three readers. Moves footprints only.

    python copy_reader_layout.py <in.kicad_pcb> <out.kicad_pcb> [source square, default A2]

Run with KiCad's Python. Every part of the source reader (U101, C101 ...)
keeps its offset from its own coil centre, its rotation and its side; the
matching part of each other reader (U201, U301, U401 ...) is put at the same
offset from that reader's coil centre. All four coils are identical, so the
copy lines up with each coil's pads.

Tracks are not copied or moved. A track on another reader that touches a
part this script moves is reported, because it will no longer meet the pad.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import nfc_geom as G
import nfc_netlist as NL

src, dst = sys.argv[1], sys.argv[2]
SRC_SQ = sys.argv[3].upper() if len(sys.argv) > 3 else "A2"
MM, ToMM = pcbnew.FromMM, pcbnew.ToMM

b = pcbnew.LoadBoard(src)
fps = {f.GetReference(): f for f in b.GetFootprints()}
n_src = NL.SQUARES.index(SRC_SQ) + 1
sx, sy = G.centre(n_src)

layout = {}
for p in NL.READER:
    f = fps[NL.reader_ref(n_src, p["ref"])]
    pos = f.GetPosition()
    layout[p["ref"]] = (ToMM(pos.x) - sx, ToMM(pos.y) - sy, f.GetOrientationDegrees(), f.IsFlipped(),
                        f.Reference().IsVisible(), f.Value().IsVisible())

moved, touched = 0, []
for n in range(1, len(NL.SQUARES) + 1):
    if n == n_src:
        continue
    cx, cy = G.centre(n)
    pads = []
    for ref, (du, dv, ang, flipped, ref_vis, val_vis) in layout.items():
        f = fps[NL.reader_ref(n, ref)]
        pads += [(p.GetPosition(), p.GetNetCode()) for p in f.Pads()]
        if f.IsFlipped() != flipped:
            f.SetLayerAndFlip(pcbnew.B_Cu if flipped else pcbnew.F_Cu)
        f.SetOrientationDegrees(ang)
        f.SetPosition(pcbnew.VECTOR2I(MM(cx + du), MM(cy + dv)))
        f.Reference().SetVisible(ref_vis)
        f.Value().SetVisible(val_vis)
        moved += 1
    # tracks (other than the coil itself) that ended on one of these pads before the move
    for t in b.GetTracks():
        if t.GetNetname().endswith("/ANT"):
            continue
        ends = [t.GetPosition()] if t.GetClass() == "PCB_VIA" else [t.GetStart(), t.GetEnd()]
        if any(e == p and t.GetNetCode() == nc for e in ends for p, nc in pads):
            touched.append(f"{NL.SQUARES[n - 1]}: {t.GetNetname()}")

pcbnew.SaveBoard(dst, b)
print(f"copied {SRC_SQ}'s layout ({len(layout)} parts) to {moved} footprints on the other readers -> {dst}")
if touched:
    print(f"{len(touched)} track ends were attached to moved pads and now need re-routing:",
          sorted(set(touched)))
