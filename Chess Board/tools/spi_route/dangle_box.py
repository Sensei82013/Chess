"""dangle_box.py in out x0 y0 x1 y1 NET,NET -- remove tracks/vias of the given nets that dangle inside the box, repeatedly"""
import pcbnew, sys, math
MM, T = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
BOX = tuple(map(float, sys.argv[3:7])); AFF = set(sys.argv[7].split(","))
KILL_NETS = set()
tracks = list(b.GetTracks())
kill = {id(t) for t in tracks if t.GetNetname() in KILL_NETS}
pads = {}
for f in b.GetFootprints():
    for p in f.Pads(): pads.setdefault(p.GetNetname(), []).append(p)
zones = {}
for z in b.Zones():
    if not z.GetIsRuleArea(): zones.setdefault(z.GetNetname(), []).append(z)
geo = {}
for t in tracks:
    n = t.GetNetname()
    if n not in AFF: continue
    if t.GetClass() == "PCB_VIA":
        geo[id(t)] = ("V", n, T(t.GetPosition().x), T(t.GetPosition().y), T(t.GetWidth(pcbnew.F_Cu)) / 2)
    else:
        geo[id(t)] = ("T", n, T(t.GetStart().x), T(t.GetStart().y), T(t.GetEnd().x), T(t.GetEnd().y), T(t.GetWidth()) / 2, t.GetLayer())
bynet = {}
for t in tracks:
    if id(t) in geo: bynet.setdefault(t.GetNetname(), []).append(t)
inbox = lambda x, y: BOX[0] <= x <= BOX[2] and BOX[1] <= y <= BOX[3]
def dseg(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay; L2 = vx * vx + vy * vy
    u = 0 if L2 == 0 else max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / L2))
    return math.hypot(ax + u * vx - px, ay + u * vy - py)
def touches(px, py, layer, net, me, rad=0.0):
    P = pcbnew.VECTOR2I(MM(px), MM(py))
    for p in pads.get(net, []):
        if p.IsOnLayer(layer) and p.HitTest(P): return True
    for t in bynet.get(net, []):
        if t is me or id(t) in kill: continue
        g = geo[id(t)]
        if g[0] == "V":
            if math.hypot(g[2] - px, g[3] - py) <= g[4] + rad + 0.01: return True
        elif g[7] == layer and dseg(px, py, g[2], g[3], g[4], g[5]) <= g[6] + rad + 0.005: return True
    for z in zones.get(net, []):
        if z.IsOnLayer(layer) and z.GetFilledPolysList(layer).Contains(pcbnew.VECTOR2I(P)): return True
    return False
passes = 0
while True:
    drop = []
    for t in tracks:
        if id(t) in kill or id(t) not in geo: continue
        g = geo[id(t)]
        if g[0] == "V":
            if not inbox(g[2], g[3]): continue
            c = sum(touches(g[2], g[3], L, g[1], t, g[4]) for L in (pcbnew.F_Cu, pcbnew.B_Cu))
            if c < 2: drop.append(t)
        else:
            if not (inbox(g[2], g[3]) or inbox(g[4], g[5])): continue
            if not (touches(g[2], g[3], g[7], g[1], t) and touches(g[4], g[5], g[7], g[1], t)): drop.append(t)
    if not drop: break
    passes += 1
    for t in drop: kill.add(id(t))
    print("pass", passes, "removed", len(drop), sorted({t.GetNetname() for t in drop}))
for t in tracks:
    if id(t) in kill: b.Remove(t)
print("removed in all:", len(kill))
b.Save(sys.argv[2])
