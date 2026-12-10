"""u3_lanes.py (2026-12-01, scratch lanes_lay2.py) in out -- U3 turned -90 (decoder pins on its south edge), C10 between U3 and the gate, R5 under U3's
east end; then the U3->U4 bundle laid as lanes: B stub down from each pin to a via (staggered 0.5 mm), F 45 deg SE to the
lane x (144.68 + 0.36k), straight down to y 103."""
import pcbnew, sys
MM, T = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); P = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
u3 = b.FindFootprintByReference("U3"); u3.SetOrientationDegrees(-90)
pp = {p.GetNumber(): (T(p.GetPosition().x), T(p.GetPosition().y)) for p in u3.Pads()}
def place(ref, x, y, rot, pad1_near):
    f = b.FindFootprintByReference(ref); f.SetPosition(P(x, y)); f.SetOrientationDegrees(rot)
    p1 = [p for p in f.Pads() if p.GetNumber() == "1"][0]
    if abs(T(p1.GetPosition().x) - pad1_near) > abs(2 * x - T(p1.GetPosition().x) - pad1_near):
        f.SetOrientationDegrees(rot + 180)
    print(ref, [(p.GetNumber(), p.GetNetname(), round(T(p.GetPosition().x), 2), round(T(p.GetPosition().y), 2)) for p in f.Pads()])
place("C10", 145.3, 57.3, 0, pp["9"][0])        # pad 1 (+3V3) over pin 9, pad 2 (GND) over pin 10
place("R5", 147.6, 69.1, 0, pp["18"][0])        # pad 1 (EXP_RST) toward pin 18
def trk(net, layer, a, c, w=0.15):
    t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(b.FindNet(net)); b.Add(t)
def via(net, x, y):
    v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(P(x, y)); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetDrill(MM(0.3)); v.SetWidth(pcbnew.F_Cu, MM(0.6)); v.SetNet(b.FindNet(net)); b.Add(v)
YB = 103.0
for k, (net, num) in enumerate([("TILE_EN_N", "25"), ("DEC_A3", "24"), ("DEC_A2", "23"), ("DEC_A1", "22"), ("DEC_A0", "21")]):
    px, py = pp[num]; vy = 70.0 - 0.5 * k; x = 144.68 + 0.36 * k
    trk(net, pcbnew.B_Cu, (px, py), (px, vy)); via(net, px, vy)
    trk(net, pcbnew.F_Cu, (px, vy), (x, vy + (x - px))); trk(net, pcbnew.F_Cu, (x, vy + (x - px)), (x, YB))
    print(net, "pin", round(px, 2), round(py, 2), "via y", vy, "lane", round(x, 2))
b.Save(sys.argv[2])
