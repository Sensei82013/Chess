"""slotx.py board.kicad_pcb [net ...] : list tracks of the given nets (default +5V) that cross a slot line
(y = 45, 95, 145, 195) west of x 241, and summarise the +5V islands (connected groups of LED pads)."""
import sys, re, pcbnew
TM = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); b.BuildConnectivity(); c = b.GetConnectivity()
nets = sys.argv[2:] or ["+5V"]
for t in b.GetTracks():
    if t.GetNetname() not in nets or t.GetClass() == "PCB_VIA": continue
    (ax, ay), (bx, by) = [(TM(p.x), TM(p.y)) for p in (t.GetStart(), t.GetEnd())]
    for Y in (45, 95, 145, 195):
        if min(ay, by) < Y < max(ay, by):
            x = ax + (bx - ax) * (Y - ay) / (by - ay)
            if x < 241: print("CROSS", t.GetNetname(), "y", Y, "x %.2f" % x, "F" if t.GetLayer() == pcbnew.F_Cu else "B")
# islands: union LED VDD pads through connectivity
pads = [p for fp in b.GetFootprints() for p in fp.Pads() if p.GetNetname() == "+5V"]
allit = pads + [t for t in b.GetTracks() if t.GetNetname() == "+5V"]
idx = {p.m_Uuid.AsString(): i for i, p in enumerate(allit)}; par = list(range(len(allit)))
def f(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
for i, p in enumerate(allit):
    for q in list(c.GetConnectedPads(p)) + list(c.GetConnectedTracks(p)):
        j = idx.get(q.m_Uuid.AsString())
        if j is not None: par[f(i)] = f(j)
g = {}
for i, p in enumerate(pads):
    r = p.GetParentFootprint().GetReference()
    if re.fullmatch(r"C\d+4\d", r): continue
    g.setdefault(f(i), set()).add(r)
for k, s in sorted(g.items(), key=lambda kv: -len(kv[1])): print(len(s), sorted(s))
