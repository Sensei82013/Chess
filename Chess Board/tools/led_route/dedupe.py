import sys, pcbnew
TM = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); seen = set(); kill = []
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA": k = ("v", t.GetNetCode(), round(TM(t.GetX()), 3), round(TM(t.GetY()), 3))
    else:
        a = (round(TM(t.GetStart().x), 3), round(TM(t.GetStart().y), 3)); z = (round(TM(t.GetEnd().x), 3), round(TM(t.GetEnd().y), 3))
        k = ("t", t.GetNetCode(), t.GetLayer(), round(TM(t.GetWidth()), 3)) + tuple(sorted([a, z]))
    if k in seen: kill.append(t)
    else: seen.add(k)
for t in kill: b.Remove(t)
print("duplicates removed", len(kill)); b.Save(sys.argv[2])
