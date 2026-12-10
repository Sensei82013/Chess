"""rmx.py in out NET:L:x0,y0,x1,y1 ... : remove tracks (L = B/F) of NET with both ends in the box (experiment helper)."""
import sys, pcbnew
TM = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); rm = []
for spec in sys.argv[3:]:
    net, L, box = spec.split(":"); x0, y0, x1, y1 = map(float, box.split(","))
    lay = pcbnew.F_Cu if L == "F" else pcbnew.B_Cu
    for t in b.GetTracks():
        if t.GetNetname() != net or t.GetClass() == "PCB_VIA" or t.GetLayer() != lay: continue
        if all(x0 <= TM(p.x) <= x1 and y0 <= TM(p.y) <= y1 for p in (t.GetStart(), t.GetEnd())): rm.append(t)
for t in rm: b.Remove(t)
print("removed", len(rm)); b.Save(sys.argv[2])
