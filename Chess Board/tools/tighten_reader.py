"""One-off (2026-11-15): pull A2's crystal group and VDD_IO caps up so the reader
fits between its own coil keep-out and the next coil's (16-32 mm south of the
coil centre on 50 mm squares). Moves the parts and the one track between
C127 and C128 by the same amount. KiCad's Python.

    python tighten_reader.py <in.kicad_pcb> <out.kicad_pcb>
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import nfc_geom as G

MM, ToMM = pcbnew.FromMM, pcbnew.ToMM
# ref: (new x, new y) from A2's coil centre, mm. Rotation is kept.
NEW = {"Y101": (7.6, 29.6), "C101": (9.65, 29.65), "C102": (5.55, 29.6),     # crystal + load caps, 2.1 mm up
       "C127": (-6.6, 29.6), "C128": (-7.6, 29.6)}                            # VDD_IO 1u + 10n, beside C119-C122

b = pcbnew.LoadBoard(sys.argv[1])
cx, cy = G.centre(1)
fps = {f.GetReference(): f for f in b.GetFootprints()}
tracks = list(b.GetTracks())
for ref, (x, y) in NEW.items():
    f = fps[ref]
    old = f.GetPosition()
    new = pcbnew.VECTOR2I(MM(cx + x), MM(cy + y))
    d = new - old
    pads = list(f.Pads())
    # tracks lying wholly on this part's pads, or joining it to another moving part, move with it
    for t in tracks:
        if t.GetClass() == "PCB_VIA":
            continue
        ends = [t.GetStart(), t.GetEnd()]
        on_me = [any(p.HitTest(e) and p.GetNetCode() == t.GetNetCode() for p in pads) for e in ends]
        if all(on_me) or (ref in ("C127", "C128") and any(on_me) and t.GetNetname() == "+3V3"
                          and all(any(q.HitTest(e) for g in ("C127", "C128") for q in fps[g].Pads()) for e in ends)):
            if not getattr(t, "_moved", False):
                t.Move(d)
                t._moved = True
    f.SetPosition(new)
    print(f"{ref}: ({ToMM(old.x) - cx:.2f}, {ToMM(old.y) - cy:.2f}) -> ({x}, {y})")
pcbnew.SaveBoard(sys.argv[2], b)
