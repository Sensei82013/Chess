"""apply_route.py in.kicad_pcb route.json out.kicad_pcb  -- add tracks/vias (KiCad Python)."""
import pcbnew, sys, json
B = pcbnew.LoadBoard(sys.argv[1])
R = json.load(open(sys.argv[2]))
MM = pcbnew.FromMM
P = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
nets = B.GetNetsByName()
def net(n):
    ni = B.FindNet(n)
    if ni is None:
        raise SystemExit("no net " + n)
    return ni
L = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
for ref, m in R.get("padnets", {}).items():
    fp = B.FindFootprintByReference(ref)
    for p in fp.Pads():
        if p.GetNumber() in m:
            p.SetNet(net(m[p.GetNumber()]))
    print("pad nets set on", ref, len(m))
for n, lay, x1, y1, x2, y2, w in R["tracks"]:
    t = pcbnew.PCB_TRACK(B)
    t.SetStart(P(x1, y1)); t.SetEnd(P(x2, y2)); t.SetWidth(MM(w)); t.SetLayer(L[lay]); t.SetNet(net(n))
    B.Add(t)
for n, x, y in R["vias"]:
    v = pcbnew.PCB_VIA(B)
    v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(P(x, y)); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetDrill(MM(0.3))
    try: v.SetWidth(pcbnew.F_Cu, MM(0.6))
    except TypeError: v.SetWidth(MM(0.6))
    v.SetNet(net(n)); B.Add(v)
B.Save(sys.argv[3])
print("added", len(R["tracks"]), "tracks", len(R["vias"]), "vias")
