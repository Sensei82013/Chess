"""u3_straps_turned.py (2026-12-01, scratch addrfix2.py) in out tile -- explicit strap copper for the new addresses, plus the links the sync lost"""
import pcbnew, sys
MM, T = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); tile = sys.argv[3]; dx = 0 if tile == "E5-H8" else 24
N = lambda n: b.FindNet(n); P = lambda x, y: pcbnew.VECTOR2I(MM(x + dx), MM(y))
for p in b.FindFootprintByReference("U3").Pads():
    if p.GetNumber() == "17": p.SetNet(N("+3V3"))
near = lambda q, x, y: abs(T(q.x) - x) < 0.03 and abs(T(q.y) - y) < 0.03
kill = []
if tile == "E5-H8":
    for t in b.GetTracks():
        if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "+3V3" and t.GetLayer() == pcbnew.B_Cu:
            for p0, p1 in (((37.0, 88.5), (34.5, 88.5)), ((34.5, 88.5), (25.7, 79.7)), ((25.7, 79.7), (25.7, 77.2))):
                if (near(t.GetStart(), *p0) and near(t.GetEnd(), *p1)) or (near(t.GetStart(), *p1) and near(t.GetEnd(), *p0)): kill.append(t)
for t in kill: b.Remove(t)
def trk(net, a, c, w=0.15, L=pcbnew.B_Cu, abs_=False):
    t = pcbnew.PCB_TRACK(b)
    if abs_: t.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1]))); t.SetEnd(pcbnew.VECTOR2I(MM(c[0]), MM(c[1])))
    else: t.SetStart(P(*a)); t.SetEnd(P(*c))
    t.SetWidth(MM(w)); t.SetLayer(L); t.SetNet(N(net)); b.Add(t)
def via(net, x, y, d=0.6, dr=0.3):
    v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetDrill(MM(dr)); v.SetWidth(pcbnew.F_Cu, MM(d)); v.SetNet(N(net)); b.Add(v)
# pins 16-17 joined just inside the pad ends (A1-D4's strap geometry), +3V3
trk("+3V3", (116.43, 197.5), (116.55, 198.35)); trk("+3V3", (116.55, 198.35), (116.95, 198.35))
if tile == "E5-H8":
    trk("+3V3", (115.85, 198.35), (116.55, 198.35))                 # pin 15 joins them (its old stub ends at 115.85, 198.35)
    trk("+3V3", (115.78, 196.75), (115.85, 195.15))                 # pin 15 up into R5.2
    trk("+3V3", (37.0, 88.5), (25.7, 77.2), 0.2, abs_=True)
    trk("+3V3", (214.4, 150.2), (202.75, 138.55), 0.6, abs_=True)
else:
    trk("+3V3", (116.43, 196.6), (116.05, 196.22)); trk("+3V3", (116.05, 196.22), (115.95, 195.2))   # pin 16 up into R5.2
    via("GND", 90.38, 85.0)
    trk("+3V3", (66.2, 137.6), (66.8, 138.2), 0.6, abs_=True); via("+3V3", 66.8, 138.2)
print(tile, "removed", len(kill)); b.Save(sys.argv[2])
