"""loops.py board [net] : closed loops in a net's copper (tracks between pads/vias); reports each loop's
bounding box and any coil centre it encloses (a shorted turn round that coil)."""
import sys, pcbnew, collections
TM = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); net = sys.argv[2] if len(sys.argv) > 2 else "+5V"
objs = []   # (kind, shape item, layers)
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetname() == net: objs.append(p)
for t in b.GetTracks():
    if t.GetNetname() == net and t.GetClass() == "PCB_VIA": objs.append(t)
par = {}
def f(a):
    par.setdefault(a, a)
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
def node(pt, layer):
    for i, o in enumerate(objs):
        if o.IsOnLayer(layer) and o.HitTest(pt, 0): return ("o", i)
    return ("p", layer, round(TM(pt.x), 3), round(TM(pt.y), 3))
G = collections.defaultdict(list); cyc = []
for t in b.GetTracks():
    if t.GetNetname() != net or t.GetClass() == "PCB_VIA": continue
    L = t.GetLayer(); a, z = node(t.GetStart(), L), node(t.GetEnd(), L)
    if a == z: continue
    if f(a) == f(z): cyc.append((a, z, t))
    else: par[f(a)] = f(z)
    G[a].append(z); G[z].append(a)
def pos(n):
    if n[0] == "o": o = objs[n[1]]; return (TM(o.GetX()), TM(o.GetY()))
    return (n[2], n[3])
coils = [(cx, cy) for cx in (69, 119, 169, 219) for cy in (45, 95, 145, 195)]
def inside(poly, q):
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[i - 1]
        if (y1 > q[1]) != (y2 > q[1]) and q[0] < (x2 - x1) * (q[1] - y1) / (y2 - y1) + x1: c = not c
    return c
print(len(cyc), "loop-closing segments")
for a, z, t in cyc:
    # path a -> z in G without this edge (BFS)
    prev = {a: None}; dq = collections.deque([a])
    while dq:
        u = dq.popleft()
        if u == z: break
        for v in G[u]:
            if (u, v) in ((a, z), (z, a)): continue
            if v not in prev: prev[v] = u; dq.append(v)
    path = []; u = z
    while u is not None: path.append(pos(u)); u = prev.get(u)
    xs = [p[0] for p in path]; ys = [p[1] for p in path]
    enc = [c for c in coils if inside(path, c)]
    print("loop bbox %.1f,%.1f..%.1f,%.1f  %d nodes  encloses coils: %s" % (min(xs), min(ys), max(xs), max(ys), len(path), enc or "none"))
