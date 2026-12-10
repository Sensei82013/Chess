"""revert.py in out bdiff.json PREFIX [...] : undo the user's changes for nets starting with any PREFIX (experiment)."""
import sys, json, pcbnew
MM, TM = pcbnew.FromMM, pcbnew.ToMM; P = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
b = pcbnew.LoadBoard(sys.argv[1]); d = json.load(open(sys.argv[3])); pre = tuple(sys.argv[4:])
import os
BX = [float(v) for v in os.environ["BOX"].split(",")] if os.environ.get("BOX") else None
inb = lambda pts: BX is None or any(BX[0] <= x <= BX[2] and BX[1] <= y <= BX[3] for x, y in pts)
pts = lambda t: [(t[2], t[3])] if t[1] == "via" else [tuple(t[3]), tuple(t[4])]
key = lambda t: (t[0], t[1]) + ((round(t[2], 3), round(t[3], 3)) if t[1] == "via" else tuple(sorted([(round(t[3][0], 3), round(t[3][1], 3)), (round(t[4][0], 3), round(t[4][1], 3))])))
add = {key(t) for t in d["add"] if t[0].startswith(pre) and inb(pts(t))}
rm = 0
for t in list(b.GetTracks()):
    n = t.GetNetname()
    if not n.startswith(pre): continue
    if t.GetClass() == "PCB_VIA": k = (n, "via", round(TM(t.GetPosition().x), 3), round(TM(t.GetPosition().y), 3))
    else:
        L = "F" if t.GetLayer() == pcbnew.F_Cu else "B"
        k = (n, L) + tuple(sorted([(round(TM(t.GetStart().x), 3), round(TM(t.GetStart().y), 3)), (round(TM(t.GetEnd().x), 3), round(TM(t.GetEnd().y), 3))]))
    if k in add: b.Remove(t); rm += 1
ad = 0
for t in d["rem"]:
    if not t[0].startswith(pre) or not inb(pts(t)): continue
    net = b.FindNet(t[0])
    if t[1] == "via":
        v = pcbnew.PCB_VIA(b); v.SetPosition(P(t[2], t[3])); v.SetDrill(MM(t[5])); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        try: v.SetWidth(pcbnew.F_Cu, MM(t[4]))
        except TypeError: v.SetWidth(MM(t[4]))
        v.SetNet(net); b.Add(v)
    else:
        tr = pcbnew.PCB_TRACK(b); tr.SetStart(P(*t[3])); tr.SetEnd(P(*t[4])); tr.SetWidth(MM(t[2]))
        tr.SetLayer(pcbnew.F_Cu if t[1] == "F" else pcbnew.B_Cu); tr.SetNet(net); b.Add(tr)
    ad += 1
print("removed", rm, "of", len(add), "added", ad); b.Save(sys.argv[2])
