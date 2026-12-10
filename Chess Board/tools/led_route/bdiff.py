"""bdiff.py old new : tracks/vias/footprints/zones that differ"""
import sys, collections, pcbnew
TM = pcbnew.ToMM
def tk(t):
    if t.GetClass() == "PCB_VIA": return (t.GetNetname(), "via", round(TM(t.GetX()), 3), round(TM(t.GetY()), 3), round(TM(t.GetWidth(pcbnew.F_Cu)), 3), round(TM(t.GetDrill()), 3))
    a = (round(TM(t.GetStart().x), 3), round(TM(t.GetStart().y), 3)); z = (round(TM(t.GetEnd().x), 3), round(TM(t.GetEnd().y), 3))
    return (t.GetNetname(), "F" if t.GetLayer() == pcbnew.F_Cu else "B", round(TM(t.GetWidth()), 3)) + tuple(sorted([a, z]))
def load(p):
    b = pcbnew.LoadBoard(p)
    T = collections.Counter(tk(t) for t in b.GetTracks())
    F = {fp.GetReference(): (round(TM(fp.GetX()), 3), round(TM(fp.GetY()), 3), round(fp.GetOrientationDegrees(), 1), fp.GetLayer(), tuple((p.GetNumber(), p.GetNetname()) for p in fp.Pads())) for fp in b.GetFootprints()}
    Z = collections.Counter((z.GetNetname(), z.GetIsRuleArea(), z.GetLayerSet().Seq().__len__(), z.GetZoneName(), round(TM(z.GetBoundingBox().GetLeft()),2), round(TM(z.GetBoundingBox().GetTop()),2), round(TM(z.GetBoundingBox().GetRight()),2), round(TM(z.GetBoundingBox().GetBottom()),2), z.Outline().FullPointCount()) for z in b.Zones())
    return T, F, Z
T0, F0, Z0 = load(sys.argv[1]); T1, F1, Z1 = load(sys.argv[2])
add = T1 - T0; rem = T0 - T1
print("tracks/vias added", sum(add.values()), "removed", sum(rem.values()))
for lab, C in (("ADD", add), ("REM", rem)):
    by = collections.Counter((k[0], k[1]) for k in C.elements()); print(lab, sorted(by.items()))
for r in sorted(set(F0) | set(F1)):
    if F0.get(r) != F1.get(r):
        a, b = F0.get(r), F1.get(r)
        if a and b and a[:4] != b[:4]: print("FP moved", r, a[:4], "->", b[:4])
        elif a and b: print("FP nets", r, [x for x in zip(a[4], b[4]) if x[0] != x[1]])
        else: print("FP", "added" if b else "removed", r, (b or a)[:4])
print("zones added", list((Z1 - Z0).elements())); print("zones removed", list((Z0 - Z1).elements()))
import json; json.dump({"add": [list(k) for k in add.elements()], "rem": [list(k) for k in rem.elements()]}, open("bdiff.json", "w"))
