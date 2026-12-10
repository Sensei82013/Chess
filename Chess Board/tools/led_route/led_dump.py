"""dump.py board out.json [x0 y0 x1 y1] -- tracks, vias, pads, fills (GND) for zoom.py / zoomnet.py."""
import pcbnew, sys, json
T = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); box = list(map(float, sys.argv[3:7])) if len(sys.argv) > 6 else None
inb = lambda x, y: box is None or (box[0] - 3 <= x <= box[2] + 3 and box[1] - 3 <= y <= box[3] + 3)
L = lambda l: "F" if l == pcbnew.F_Cu else "B"
D = {"tracks": [], "vias": [], "pads": [], "fills": {"F": [], "B": []}}
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        if inb(T(p.x), T(p.y)): D["vias"].append({"x": T(p.x), "y": T(p.y), "d": T(t.GetWidth(pcbnew.F_Cu)), "net": t.GetNetname()})
    elif t.GetClass() == "PCB_TRACK":
        a, c = t.GetStart(), t.GetEnd()
        if inb(T(a.x), T(a.y)) or inb(T(c.x), T(c.y)):
            D["tracks"].append({"a": [T(a.x), T(a.y)], "b": [T(c.x), T(c.y)], "w": T(t.GetWidth()), "layer": L(t.GetLayer()), "net": t.GetNetname()})
for f in b.GetFootprints():
    for p in f.Pads():
        q = p.GetPosition()
        if not inb(T(q.x), T(q.y)): continue
        for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
            if not p.IsOnLayer(lay): continue
            ps = p.GetEffectivePolygon(lay); polys = []
            for i in range(ps.OutlineCount()):
                o = ps.Outline(i); polys.append([[T(o.CPoint(k).x), T(o.CPoint(k).y)] for k in range(o.PointCount())])
            D["pads"].append({"ref": f.GetReference(), "net": p.GetNetname(), "layer": L(lay), "poly": polys})
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
        if not z.IsOnLayer(lay): continue
        ps = z.GetFilledPolysList(lay)
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i); pts = [[T(o.CPoint(k).x), T(o.CPoint(k).y)] for k in range(o.PointCount())]
            if box is None or any(inb(*p) for p in pts[::max(1, len(pts) // 200)]) or True: D["fills"][L(lay)].append(pts)
json.dump(D, open(sys.argv[2], "w"))
print(len(D["tracks"]), len(D["vias"]), len(D["pads"]))
