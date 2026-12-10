"""pairnets.py in.kicad_pcb out.kicad_pcb <tile> : step 2 of pairfeed.py, in its own process.
The 5V_FB8 copper south of FB9 becomes 5V_FB9, the +5V island south of FB10 becomes 5V_FB10; bead pads set."""
import sys, pcbnew
MM, TM = pcbnew.FromMM, pcbnew.ToMM
src, dst, TILE = sys.argv[1:4]
DX = {"E5-H8": 0.0, "A5-D8": 24.0}[TILE]
G = 0.7875
b = pcbnew.LoadBoard(src); b.BuildConnectivity(); c = b.GetConnectivity()
fps = {f.GetReference(): f for f in b.GetFootprints()}
near = lambda p, x, y: abs(TM(p.x) - (x + DX)) < 2e-3 and abs(TM(p.y) - y) < 2e-3

def clusters(netname):
    code = b.FindNet(netname).GetNetCode()
    items = [p for f in b.GetFootprints() if not f.GetReference().startswith("FB") for p in f.Pads()
             if p.GetNetCode() == code] + [t for t in b.GetTracks() if t.GetNetCode() == code]
    idx = {it.m_Uuid.AsString(): i for i, it in enumerate(items)}; par = list(range(len(items)))
    def fd(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for i, it in enumerate(items):
        for q in list(c.GetConnectedPads(it)) + list(c.GetConnectedTracks(it)):
            j = idx.get(q.m_Uuid.AsString())
            if j is not None: par[fd(i)] = fd(j)
    out = {}
    for i, it in enumerate(items): out.setdefault(fd(i), []).append(it)
    return list(out.values())

def holding(cl, x, y):
    hit = [k for k in cl if any(t.GetClass() == "PCB_TRACK" and (near(t.GetStart(), x, y) or near(t.GetEnd(), x, y)) for t in k)]
    assert len(hit) == 1, (x, y, len(hit)); return hit[0]
refs = lambda k: sorted({p.GetParentFootprint().GetReference() for p in k if isinstance(p, pcbnew.PAD)})

c8 = clusters("5V_FB8")
south = holding(c8, 24.65, 119 + G); north = holding(c8, 24.65, 119 - G)
assert south is not north
c5 = clusters("+5V")
isl = holding(c5, 24.9, 169 + G)
assert "J3" not in refs(isl) and "U2" not in refs(isl), refs(isl)
n9 = pcbnew.NETINFO_ITEM(b, "5V_FB9"); b.Add(n9)
n10 = pcbnew.NETINFO_ITEM(b, "5V_FB10"); b.Add(n10)
for it in south: it.SetNet(n9)
for it in isl: it.SetNet(n10)
for ref, up, dn in (("FB9", b.FindNet("5V_FB8"), n9), ("FB10", n9, n10)):
    for p in fps[ref].Pads(): p.SetNet(up if p.GetNumber() == "1" else dn)
print("5V_FB8 north keeps", refs(north))
print("5V_FB9 :", refs(south), len(south), "items")
print("5V_FB10:", refs(isl), len(isl), "items")
print("other 5V_FB8 clusters:", [refs(k) for k in c8 if k is not south and k is not north])
b.Save(dst)
