"""autostitch.py in.kicad_pcb out.kicad_pcb [min_area] : reconnect cut-off GND pour pieces with stitching vias.

Board must be freshly filled. Clusters = GND pads/vias/tracks/fill pieces joined by direct links and by
item-touches-piece. For every cluster other than the main one (U2's) that holds a fill piece of at least
min_area mm^2, put ONE via where one of its pieces (shrunk by the via radius + margin) overlaps a piece of
another cluster on the other layer (main first). One via per merge = a tree edge, so no new ground loop.
Vias keep 0.6 mm from any pad edge and 0.9 mm from other via centres; prints every via placed."""
import sys, math, re, pcbnew
MM, TM = pcbnew.FromMM, pcbnew.ToMM
P = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
b = pcbnew.LoadBoard(sys.argv[1]); b.BuildConnectivity(); c = b.GetConnectivity()
MINA = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
gnd = b.FindNet("GND").GetNetCode()
L = {"B": pcbnew.B_Cu, "F": pcbnew.F_Cu}
items = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetCode() == gnd: items.append((p, f"{fp.GetReference()}.{p.GetNumber()}", [k for k, v in L.items() if p.IsOnLayer(v)]))
for t in b.GetTracks():
    if t.GetNetCode() != gnd: continue
    items.append((t, "via" if t.GetClass() == "PCB_VIA" else "trk", ["B", "F"] if t.GetClass() == "PCB_VIA" else ["F" if t.GetLayer() == pcbnew.F_Cu else "B"]))
pieces = []
for z in b.Zones():
    if z.GetNetCode() != gnd or z.GetIsRuleArea(): continue
    for k, v in L.items():
        if not z.IsOnLayer(v): continue
        fpl = z.GetFilledPolysList(v)
        for i in range(fpl.OutlineCount()):
            s = pcbnew.SHAPE_POLY_SET(); s.AddOutline(fpl.Outline(i))
            for h in range(fpl.HoleCount(i)): s.AddHole(fpl.Hole(i, h))
            bb = s.BBox(); pieces.append({"L": k, "s": s, "bb": (TM(bb.GetLeft()), TM(bb.GetTop()), TM(bb.GetRight()), TM(bb.GetBottom())), "area": s.Area() / 1e12})
NI = len(items); par = list(range(NI + len(pieces)))
def f(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
def u(a, b_): par[f(a)] = f(b_)
idx = {it[0].m_Uuid.AsString(): i for i, it in enumerate(items)}
for i, it in enumerate(items):
    for o in list(c.GetConnectedTracks(it[0])) + list(c.GetConnectedPads(it[0])):
        j = idx.get(o.m_Uuid.AsString())
        if j is not None: u(i, j)
for pi, pc in enumerate(pieces):
    x0, y0, x1, y1 = pc["bb"]
    for i, it in enumerate(items):
        if pc["L"] not in it[2]: continue
        ib = it[0].GetBoundingBox()
        if TM(ib.GetRight()) < x0 - .1 or TM(ib.GetLeft()) > x1 + .1 or TM(ib.GetBottom()) < y0 - .1 or TM(ib.GetTop()) > y1 + .1: continue
        if pc["s"].Collide(it[0].GetEffectiveShape(L[pc["L"]]), 1000): u(NI + pi, i)
main = next(f(i) for i, it in enumerate(items) if it[1].startswith("U2."))
pads = [(TM(p.GetPosition().x), TM(p.GetPosition().y), TM(max(p.GetBoundingBox().GetWidth(), p.GetBoundingBox().GetHeight())) / 2)
        for fp in b.GetFootprints() for p in fp.Pads()]
vias = [(TM(t.GetPosition().x), TM(t.GetPosition().y)) for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
def shrunk(pc, d):
    key = "sh%.2f" % d
    if key not in pc:
        s = pcbnew.SHAPE_POLY_SET(pc["s"]); s.Inflate(-MM(d), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.01)); pc[key] = s
    return pc[key]
def ok_spot(x, y):
    for px, py, r in pads:
        if abs(px - x) < r + 1 and abs(py - y) < r + 1 and math.hypot(px - x, py - y) < r + 0.6: return False
    return all(math.hypot(vx - x, vy - y) >= 0.9 for vx, vy in vias)
def find(pa, pb, d):
    """a spot inside both pieces shrunk by d; scan the bbox overlap at 0.2 mm, most central first"""
    x0 = max(pa["bb"][0], pb["bb"][0]); y0 = max(pa["bb"][1], pb["bb"][1]); x1 = min(pa["bb"][2], pb["bb"][2]); y1 = min(pa["bb"][3], pb["bb"][3])
    if x1 - x0 < 2 * d or y1 - y0 < 2 * d: return None
    sa, sb = shrunk(pa, d), shrunk(pb, d)
    if sa.OutlineCount() == 0 or sb.OutlineCount() == 0: return None
    best = None; n = 0; y = y0
    while y <= y1:
        x = x0
        while x <= x1:
            q = P(x, y)
            if sa.Contains(q) and sb.Contains(q) and ok_spot(x, y):
                # prefer spots deep in both: test a bigger shrink
                deep = shrunk(pa, d + 0.25).Contains(q) and shrunk(pb, d + 0.25).Contains(q)
                if deep: return (round(x, 3), round(y, 3))
                if best is None: best = (round(x, 3), round(y, 3))
            x += 0.2
        y += 0.2
    return best
placed = []
for rnd in range(6):
    progress = False
    cl = {}
    for i in range(NI, NI + len(pieces)): cl.setdefault(f(i), []).append(i - NI)
    order = sorted((r for r in cl if r != f(main)), key=lambda r: -sum(pieces[k]["area"] for k in cl[r]))
    for r in order:
        if f(r) == f(main): continue
        mine = [k for k in cl[r] if pieces[k]["area"] >= 0.3]
        if sum(pieces[k]["area"] for k in mine) < MINA: continue
        mine.sort(key=lambda k: -pieces[k]["area"])
        targets = sorted((k for k in range(len(pieces)) if f(NI + k) != f(r)), key=lambda k: (f(NI + k) != f(main), -pieces[k]["area"]))
        hit = None
        for k in mine:
            for t in targets:
                if pieces[t]["L"] == pieces[k]["L"]: continue
                a, bb2 = pieces[k]["bb"], pieces[t]["bb"]
                if a[2] < bb2[0] or bb2[2] < a[0] or a[3] < bb2[1] or bb2[3] < a[1]: continue
                s = find(pieces[k], pieces[t], 0.36)
                if s: hit = (k, t, s); break
            if hit: break
        if not hit: continue
        k, t, (x, y) = hit
        v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(P(x, y)); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetDrill(MM(0.3)); v.SetWidth(pcbnew.F_Cu, MM(0.6)); v.SetNetCode(gnd); b.Add(v)
        vias.append((x, y)); u(NI + k, NI + t); progress = True
        placed.append((x, y, pieces[k]["L"], pieces[k]["bb"], pieces[t]["bb"], f(NI + t) == f(main)))
        print("via %.3f %.3f  joins %s%s -> %s%s%s" % (x, y, pieces[k]["L"], [round(q, 1) for q in pieces[k]["bb"]], pieces[t]["L"],
              [round(q, 1) for q in pieces[t]["bb"]], " (main)" if f(NI + t) == f(main) else ""))
    if not progress: break
left = {}
for i in range(NI, NI + len(pieces)):
    if f(i) != f(main): left.setdefault(f(i), []).append(i - NI)
print("placed", len(placed), "| clusters still off main:", len(left))
for r, ks in left.items():
    ar = sum(pieces[k]["area"] for k in ks)
    if ar >= MINA:
        labs = [it[1] for i, it in enumerate(items) if f(i) == r and not it[1].startswith(("via", "trk"))]
        print("  left: area %.1f" % ar, [(pieces[k]["L"], [round(q, 1) for q in pieces[k]["bb"]]) for k in ks][:4], labs[:8])
b.Save(sys.argv[2])
if len(sys.argv) > 4:                      # dump pieces with their final cluster (0 = main) for ccrender.py
    import json
    ids = {f(main): 0}; outp = []
    def pts(ch): return [(round(TM(ch.CPoint(j).x), 3), round(TM(ch.CPoint(j).y), 3)) for j in range(ch.PointCount())]
    for k, pc in enumerate(pieces):
        r = f(NI + k); cid = ids.setdefault(r, len(ids))
        s = pc["s"]; outp.append({"L": pc["L"], "c": cid, "o": pts(s.Outline(0)), "h": [pts(s.Hole(0, h)) for h in range(s.HoleCount(0))]})
    pv = [{"x": x, "y": y} for (x, y, *_ ) in placed]
    json.dump({"pieces": outp, "new_vias": pv}, open(sys.argv[4], "w"))
