"""fb_nets.py in.kicad_pcb out.kicad_pcb : orient every FB<n> (pad 1 toward J3.5) and put the copper it feeds on
net 5V_FB<n>. Run after fb_place.py, in its own process. Prints which parts each net feeds."""
import sys, os, pcbnew
TM = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); b.BuildConnectivity(); c = b.GetConnectivity()
n5 = b.FindNet("+5V")
pads = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetCode() == n5.GetNetCode()]
items = pads + [t for t in b.GetTracks() if t.GetNetCode() == n5.GetNetCode()]
idx = {it.m_Uuid.AsString(): i for i, it in enumerate(items)}; par = list(range(len(items)))
def fd(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
for i, it in enumerate(items):
    for q in list(c.GetConnectedPads(it)) + list(c.GetConnectedTracks(it)):
        j = idx.get(q.m_Uuid.AsString())
        if j is not None: par[fd(i)] = fd(j)
isl = {}
for i in range(len(items)): isl.setdefault(fd(i), []).append(items[i])
key = lambda it: fd(idx[it.m_Uuid.AsString()])
beads = sorted((f for f in b.GetFootprints() if f.GetReference().startswith("FB")), key=lambda f: int(f.GetReference()[2:]))
j35 = next(p for p in b.FindFootprintByReference("J3").Pads() if p.GetNumber() == "5")
root = key(j35)
name = {root: "+5V"}; todo = [root]; flip = []; ends = {}
while todo:
    k = todo.pop()
    for f in beads:
        pp = {p.GetNumber(): p for p in f.Pads()}
        k1, k2 = key(pp["1"]), key(pp["2"])
        if k in (k1, k2):
            down = k2 if k == k1 else k1
            if down in name: continue
            if k == k2: flip.append(f)
            name[down] = "5V_" + f.GetReference(); todo.append(down); ends[f.GetReference()] = (k, down)
print("islands", len(isl), "named", len(name))
for k, its in isl.items():
    if k not in name:
        print("UNREACHED island:", sorted({p.GetParentFootprint().GetReference() for p in its if isinstance(p, pcbnew.PAD)}))
for f in flip: f.SetOrientationDegrees(f.GetOrientationDegrees() + 180)
nets = {}
for k, nm in name.items():
    if nm == "+5V": continue
    n = pcbnew.NETINFO_ITEM(b, nm); b.Add(n); nets[k] = n
for k, n in nets.items():
    for it in isl[k]: it.SetNet(n)
netof = {k: (nets[k] if k in nets else b.FindNet("+5V")) for k in name}
for f in beads:                     # after turning: pad 1 sits on the feeding side, pad 2 on the fed side
    up, down = ends[f.GetReference()]
    for p in f.Pads(): p.SetNet(netof[up] if p.GetNumber() == "1" else netof[down])
# summary
for k, nm in sorted(name.items(), key=lambda kv: kv[1]):
    refs = sorted({p.GetParentFootprint().GetReference() for p in isl[k] if isinstance(p, pcbnew.PAD)})
    print(nm, len(refs), refs)
b.Save(sys.argv[2])
for f in beads:
    print(f.GetReference(), round(f.GetOrientationDegrees()), [(p.GetNumber(), p.GetNetname(), round(TM(p.GetPosition().y), 2)) for p in f.Pads()])
