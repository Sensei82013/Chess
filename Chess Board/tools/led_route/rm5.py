"""rm5.py ref.kicad_pcb in.kicad_pcb out.kicad_pcb x0 y0 x1 y1 : delete +5V tracks/vias that are new against ref
(not in ref) and lie inside the box; also delete +5V track stubs shorter than 0.06 mm anywhere."""
import sys, pcbnew
TM = pcbnew.ToMM
def key(t):
    if t.GetClass() == "PCB_VIA": return ("v", round(TM(t.GetX()), 3), round(TM(t.GetY()), 3))
    a = (round(TM(t.GetStart().x), 3), round(TM(t.GetStart().y), 3)); z = (round(TM(t.GetEnd().x), 3), round(TM(t.GetEnd().y), 3))
    return ("t", t.GetLayer()) + tuple(sorted([a, z]))
ref = {key(t) for t in pcbnew.LoadBoard(sys.argv[1]).GetTracks() if t.GetNetname() == "+5V"}
b = pcbnew.LoadBoard(sys.argv[2]); x0, y0, x1, y1 = map(float, sys.argv[4:8])
kill = []
for t in b.GetTracks():
    if t.GetNetname() != "+5V": continue
    if t.GetClass() != "PCB_VIA" and TM(t.GetLength()) < 0.06: kill.append(t); continue
    if key(t) in ref: continue
    bb = t.GetBoundingBox()
    if TM(bb.GetLeft()) >= x0 and TM(bb.GetRight()) <= x1 and TM(bb.GetTop()) >= y0 and TM(bb.GetBottom()) <= y1: kill.append(t)
for t in kill: b.Remove(t)
print("removed", len(kill)); b.Save(sys.argv[3])
