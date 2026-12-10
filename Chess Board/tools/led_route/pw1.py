"""pw1.py in.kicad_pcb out.kicad_pcb : LED power, easy part 1 (board must carry fresh fills).
1) every LED's VDD pad -> its cap's +5V pad: one straight 0.3 mm B track, only if it clears other nets.
2) every GND pad (LED, cap or other) that is not on the main ground: the shortest 0.3 mm B track to
   either a spot inside a main B fill piece, or a via whose F side sits inside a main F fill piece.
   Short (<= 3 mm) and next to the pad, so it stays inside one band: ring-free."""
import sys, re, math, pcbnew
MM, TM = pcbnew.FromMM, pcbnew.ToMM
P = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
b = pcbnew.LoadBoard(sys.argv[1]); b.BuildConnectivity(); c = b.GetConnectivity()
gnd = b.FindNet("GND").GetNetCode(); p5 = b.FindNet("+5V").GetNetCode()
CLR = MM(0.2); LAY = {"B": pcbnew.B_Cu, "F": pcbnew.F_Cu}
# ---- obstacle index (all copper items) ----
obs = []   # (netcode, layers set, item, bbox mm)
for fp in b.GetFootprints():
    for p in fp.Pads():
        bb = p.GetBoundingBox(); obs.append((p.GetNetCode(), {k for k, v in LAY.items() if p.IsOnLayer(v)}, p,
                                             (TM(bb.GetLeft()), TM(bb.GetTop()), TM(bb.GetRight()), TM(bb.GetBottom()))))
for t in b.GetTracks():
    bb = t.GetBoundingBox(); ly = {"B", "F"} if t.GetClass() == "PCB_VIA" else {"F" if t.GetLayer() == pcbnew.F_Cu else "B"}
    obs.append((t.GetNetCode(), ly, t, (TM(bb.GetLeft()), TM(bb.GetTop()), TM(bb.GetRight()), TM(bb.GetBottom()))))
vias = [(TM(t.GetX()), TM(t.GetY())) for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
def clear(shape, bbox, layer, net, ignore=()):
    x0, y0, x1, y1 = bbox
    for n, ly, it, ib in obs:
        if n == net or layer not in ly or it in ignore: continue
        if ib[2] < x0 - .5 or ib[0] > x1 + .5 or ib[3] < y0 - .5 or ib[1] > y1 + .5: continue
        if it.GetEffectiveShape(LAY[layer]).Collide(shape, CLR): return False
    return True
def mk_track(a, z, w, layer, net):
    t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*z)); t.SetWidth(MM(w)); t.SetLayer(LAY[layer]); t.SetNetCode(net); return t
def mk_via(x, y, net):
    v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(P(x, y)); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetDrill(MM(0.3)); v.SetWidth(pcbnew.F_Cu, MM(0.6)); v.SetNetCode(net); return v
def seg_ok(a, z, w, layer, net, ignore=()):
    t = mk_track(a, z, w, layer, net)
    bb = (min(a[0], z[0]) - w, min(a[1], z[1]) - w, max(a[0], z[0]) + w, max(a[1], z[1]) + w)
    return clear(t.GetEffectiveShape(LAY[layer]), bb, layer, net, ignore)
def add(item, layers):
    b.Add(item); bb = item.GetBoundingBox()
    obs.append((item.GetNetCode(), layers, item, (TM(bb.GetLeft()), TM(bb.GetTop()), TM(bb.GetRight()), TM(bb.GetBottom()))))
pos = lambda p: (round(TM(p.GetX()), 4), round(TM(p.GetY()), 4))
fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
def pad(ref, num):
    for p in fps[ref].Pads():
        if p.GetNumber() == num: return p
# ---- 1) VDD -> cap ----
n_ok = n_bad = 0; bad = []
vp = lambda v: (round(TM(v.x), 4), round(TM(v.y), 4))
have = {frozenset([vp(t.GetStart()), vp(t.GetEnd())]) for t in b.GetTracks() if t.GetNetCode() == p5 and t.GetClass() != "PCB_VIA"}
for ref, fp in fps.items():
    m = re.fullmatch(r"D(\d+)0(\d)", ref)
    if not m: continue
    cref = "C%s4%s" % m.groups()
    if cref not in fps: continue
    vdd = pad(ref, "2"); cp = [p for p in fps[cref].Pads() if p.GetNetCode() == p5]
    if vdd is None or vdd.GetNetCode() != p5 or not cp: continue
    a, z = pos(vdd), pos(cp[0])
    if frozenset([a, z]) in have: continue          # already linked (connectivity misses pad-track-pad)
    if seg_ok(a, z, 0.3, "B", p5): add(mk_track(a, z, 0.3, "B", p5), {"B"}); n_ok += 1
    else: n_bad += 1; bad.append(ref)
print("VDD-cap links:", n_ok, "| blocked:", n_bad, bad)
# ---- 2) GND clusters ----
items = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetCode() == gnd: items.append((p, "%s.%s" % (fp.GetReference(), p.GetNumber()), {k for k, v in LAY.items() if p.IsOnLayer(v)}))
for t in b.GetTracks():
    if t.GetNetCode() == gnd: items.append((t, "via" if t.GetClass() == "PCB_VIA" else "trk", {"B", "F"} if t.GetClass() == "PCB_VIA" else {"F" if t.GetLayer() == pcbnew.F_Cu else "B"}))
pieces = []
for z in b.Zones():
    if z.GetNetCode() != gnd or z.GetIsRuleArea(): continue
    for k, v in LAY.items():
        if not z.IsOnLayer(v): continue
        fpl = z.GetFilledPolysList(v)
        for i in range(fpl.OutlineCount()):
            s = pcbnew.SHAPE_POLY_SET(); s.AddOutline(fpl.Outline(i))
            for h in range(fpl.HoleCount(i)): s.AddHole(fpl.Hole(i, h))
            bb = s.BBox(); pieces.append({"L": k, "s": s, "bb": (TM(bb.GetLeft()), TM(bb.GetTop()), TM(bb.GetRight()), TM(bb.GetBottom()))})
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
        if pc["s"].Collide(it[0].GetEffectiveShape(LAY[pc["L"]]), 1000): u(NI + pi, i)
main = next(f(i) for i, it in enumerate(items) if it[1].startswith("U2."))
def shrunk(pc, d):
    k = "sh%.2f" % d
    if k not in pc:
        s = pcbnew.SHAPE_POLY_SET(pc["s"]); s.Inflate(-MM(d), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.01)); pc[k] = s
    return pc[k]
def main_piece_at(x, y, layer, d):
    for k, pc in enumerate(pieces):
        if pc["L"] != layer or f(NI + k) != f(main): continue
        bb = pc["bb"]
        if not (bb[0] + d <= x <= bb[2] - d and bb[1] + d <= y <= bb[3] - d): continue
        if shrunk(pc, d).Contains(P(x, y)): return k
    return None
fixed = []; left = []
todo = [i for i, it in enumerate(items) if it[1][0] in "CDRUL" and "." in it[1] and f(i) != f(main)]
for i in todo:
    if f(i) == f(main): continue
    p = items[i][0]; a = pos(p); lay = "B" if "B" in items[i][2] else "F"
    best = None
    R, st = 3.0, 0.15
    cands = []
    n = int(R / st)
    for ix in range(-n, n + 1):
        for iy in range(-n, n + 1):
            x, y = a[0] + ix * st, a[1] + iy * st; d = math.hypot(ix * st, iy * st)
            if 0.25 < d <= R: cands.append((d, round(x, 3), round(y, 3)))
    cands.sort()
    for d, x, y in cands:
        if best and d >= best[0]: break
        # (b) plain track into a main fill piece on the pad's layer
        k = main_piece_at(x, y, lay, 0.25)
        if k is not None and seg_ok(a, (x, y), 0.3, lay, gnd, (p,)):
            best = (d, "trk", x, y, k); break
        # (a) via into a main F/B piece on the other layer
        other = "F" if lay == "B" else "B"
        k = main_piece_at(x, y, other, 0.36)
        if k is None: continue
        if any(math.hypot(vx - x, vy - y) < 0.8 for vx, vy in vias): continue
        v = mk_via(x, y, gnd)
        vb = (x - .3, y - .3, x + .3, y + .3)
        if not clear(v.GetEffectiveShape(LAY[lay]), vb, lay, gnd): continue
        if not clear(v.GetEffectiveShape(LAY[other]), vb, other, gnd): continue
        if not seg_ok(a, (x, y), 0.3, lay, gnd, (p,)): continue
        best = (d + 0.6, "via", x, y, k)
    if not best: left.append(items[i][1]); continue
    d, kind, x, y, k = best
    add(mk_track(a, (x, y), 0.3, lay, gnd), {lay})
    if kind == "via": v = mk_via(x, y, gnd); add(v, {"B", "F"}); vias.append((x, y))
    u(i, NI + k); fixed.append((items[i][1], kind, x, y, round(d, 2)))
print("GND fixed:", len(fixed)); [print("  ", q) for q in fixed]
print("GND left:", left)
b.Save(sys.argv[2])
