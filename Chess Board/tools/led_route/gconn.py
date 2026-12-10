"""gconn.py board.kicad_pcb [out.json] : GND connectivity clusters of a filled board.
Nodes: GND pads, vias, tracks and every GND fill piece (per zone, per layer).
Edges: pcbnew's direct item links (GetConnectedTracks/Pads) + item-touches-fill-piece.
Prints every cluster that is not the main one (the one holding U2's GND pad)."""
import sys, json, re, pcbnew
MM = 1e6
b = pcbnew.LoadBoard(sys.argv[1]); b.BuildConnectivity(); c = b.GetConnectivity()
gnd = b.FindNet("GND").GetNetCode()
L = {"B": pcbnew.B_Cu, "F": pcbnew.F_Cu}
items = []                                   # (kind, obj, label, layers)
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetCode() == gnd:
            lay = [k for k, v in L.items() if p.IsOnLayer(v)]
            items.append(("pad", p, f"{fp.GetReference()}.{p.GetNumber()}", lay))
for t in b.GetTracks():
    if t.GetNetCode() != gnd: continue
    if t.GetClass() == "PCB_VIA": items.append(("via", t, "via(%.2f,%.2f)" % (t.GetX() / MM, t.GetY() / MM), ["B", "F"]))
    else: items.append(("trk", t, "trk%s(%.2f,%.2f)" % ("BF"[t.GetLayer() == pcbnew.F_Cu], t.GetStart().x / MM, t.GetStart().y / MM), ["F" if t.GetLayer() == pcbnew.F_Cu else "B"]))
pieces = []                                  # (layer, SHAPE_POLY_SET, bbox, area)
for z in b.Zones():
    if z.GetNetCode() != gnd or z.GetIsRuleArea(): continue
    for k, v in L.items():
        if not z.IsOnLayer(v): continue
        fp = z.GetFilledPolysList(v)
        for i in range(fp.OutlineCount()):
            s = pcbnew.SHAPE_POLY_SET(); s.AddOutline(fp.Outline(i))
            for h in range(fp.HoleCount(i)): s.AddHole(fp.Hole(i, h))
            bb = s.BBox(); pieces.append((k, s, (bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM), s.Area() / MM / MM))
N = len(items) + len(pieces); par = list(range(N))
def f(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
def u(a, b_): par[f(a)] = f(b_)
idx = {}
for i, it in enumerate(items): idx[it[1].m_Uuid.AsString()] = i
for i, it in enumerate(items):
    for o in list(c.GetConnectedTracks(it[1])) + list(c.GetConnectedPads(it[1])):
        j = idx.get(o.m_Uuid.AsString())
        if j is not None: u(i, j)
for pi, (k, s, bb, ar) in enumerate(pieces):
    for i, it in enumerate(items):
        if k not in it[3]: continue
        ib = it[1].GetBoundingBox()
        if ib.GetRight() / MM < bb[0] - .1 or ib.GetLeft() / MM > bb[2] + .1 or ib.GetBottom() / MM < bb[1] - .1 or ib.GetTop() / MM > bb[3] + .1: continue
        sh = it[1].GetEffectiveShape(L[k])
        if s.Collide(sh, 1000): u(len(items) + pi, i)
main = None
for i, it in enumerate(items):
    if it[2].startswith("U2."): main = f(i); break
cl = {}
for i in range(N): cl.setdefault(f(i), []).append(i)
out = []
for r, mem in cl.items():
    if r == main: continue
    labs = [items[i][2] for i in mem if i < len(items)]
    pcs = [pieces[i - len(items)] for i in mem if i >= len(items)]
    pads = [l for l in labs if not l.startswith(("via", "trk"))]
    led = all(re.match(r"(D\d{3,4}|C\d+4\d)\.", l) for l in pads)
    out.append({"pads": pads, "n_items": len(labs), "led_only": led, "vias": [l for l in labs if l.startswith("via")],
                "pieces": [{"layer": p[0], "bbox": [round(x, 2) for x in p[2]], "area": round(p[3], 1)} for p in pcs]})
mainp = [pieces[i - len(items)] for i in cl[main] if i >= len(items)]
mainp.sort(key=lambda p: -p[3]); print("MAIN pieces:", [(p[0], [round(x, 1) for x in p[2]], round(p[3])) for p in mainp[:12]])
out.sort(key=lambda o: (o["led_only"], -sum(p["area"] for p in o["pieces"])))
for o in out:
    if o["led_only"] and not o["pieces"]: continue
    print(("LED " if o["led_only"] else "    ") + " ".join(o["pads"][:10]), "| items", o["n_items"], "| pieces",
          [(p["layer"], p["bbox"], p["area"]) for p in o["pieces"]][:6])
print("clusters:", len(cl), "non-main:", len(out), "non-LED:", sum(not o["led_only"] for o in out))
if len(sys.argv) > 2: json.dump(out, open(sys.argv[2], "w"), indent=1)
