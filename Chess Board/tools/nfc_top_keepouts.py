"""Top-layer ground-pour A/B test for the NFC 2x2 board. KiCad's Python.

    python nfc_top_keepouts.py <in.kicad_pcb> <out.kicad_pcb>

Bottom layer (B.Cu): unchanged for every coil, the 3 mm octagon + west slot
drawn by nfc_keepouts.py ("RF Keepout" zones, set here to B.Cu only).
Top layer (F.Cu), per column (user's request, 2026-11-15):
  column A (A2, A1)  octagon 6 mm clear of the coil (42 mm across) + slot
  column B (B2, B1)  no top pour over the whole 50 mm square + slot
Compare the two columns on the VNA. The slot stays on both layers so no
ground ring closes round any coil. Zones are reshaped in place when they
exist (removing zones crashes KiCad 9's Python), and the pours refilled.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import nfc_geom as G
import nfc_netlist as NL

MM, ToMM = pcbnew.FromMM, pcbnew.ToMM
BOTTOM, TOP = "RF Keepout", "RF Keepout top"
GAP_A = 6.0
SLOT = 1.0
VARIANT = {"A2": "octagon", "A1": "octagon", "B2": "square", "B1": "square"}

b = pcbnew.LoadBoard(sys.argv[1])
edge = b.GetBoardEdgesBoundingBox()
X0 = ToMM(edge.GetLeft())


def layers(*ls):
    s = pcbnew.LSET()
    for l in ls:
        s.AddLayer(l)
    return s


def outline(z, pts):
    o = z.Outline()
    o.RemoveAllContours()
    o.NewOutline()
    for x, y in pts:
        o.Append(MM(x), MM(y))


def shape(n):
    cx, cy = G.centre(n)
    sq = NL.SQUARES[n - 1]
    h = SLOT / 2
    if VARIANT[sq] == "octagon":
        apo = G.COIL_R + G.COIL_W / 2 + GAP_A
        rv = apo / math.cos(math.radians(22.5))
        body = [(cx + rv * math.cos(math.radians(22.5 + 45 * k)), cy + rv * math.sin(math.radians(22.5 + 45 * k)))
                for k in range(8)]
        left = cx - apo
    else:
        s = G.SQ / 2
        body = [(cx - s, cy - s), (cx + s, cy - s), (cx + s, cy + s), (cx - s, cy + s)]
        left = cx - s
    ps = pcbnew.SHAPE_POLY_SET()
    ps.NewOutline()
    for x, y in body:
        ps.Append(MM(x), MM(y))
    slot = pcbnew.SHAPE_POLY_SET()
    slot.NewOutline()
    for x, y in ((X0 - 0.5, cy - h), (left + 0.5, cy - h), (left + 0.5, cy + h), (X0 - 0.5, cy + h)):
        slot.Append(MM(x), MM(y))
    ps.BooleanAdd(slot)
    c = ps.Outline(0)
    return [(ToMM(c.CPoint(i).x), ToMM(c.CPoint(i).y)) for i in range(c.PointCount())]


for z in b.Zones():
    if z.GetIsRuleArea() and z.GetZoneName() == BOTTOM:
        z.SetLayerSet(layers(pcbnew.B_Cu))
tops = [z for z in b.Zones() if z.GetIsRuleArea() and z.GetZoneName() == TOP]
for n in range(1, 5):
    cx, cy = G.centre(n)
    z = next((t for t in tops if t.Outline().Contains(pcbnew.VECTOR2I(MM(cx), MM(cy)))), None)
    if z is None:
        z = pcbnew.ZONE(b)
        b.Add(z)
    else:
        tops.remove(z)
    z.SetIsRuleArea(True)
    z.SetZoneName(TOP)
    z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowTracks(False)
    z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    z.SetLayerSet(layers(pcbnew.F_Cu))
    outline(z, shape(n))
    print(f"{NL.SQUARES[n - 1]}: top keep-out = {VARIANT[NL.SQUARES[n - 1]]}")
pcbnew.SaveBoard(sys.argv[2], b)

b = pcbnew.LoadBoard(sys.argv[2])
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(sys.argv[2], b)

b = pcbnew.LoadBoard(sys.argv[2])
for z in b.Zones():
    if z.GetIsRuleArea() or z.GetNetname() != "GND":
        continue
    for l in z.GetLayerSet().Seq():
        p = z.GetFilledPolysList(l)
        rings = [NL.SQUARES[n - 1] for i in range(p.OutlineCount()) for h in range(p.HoleCount(i)) for n in range(1, 5)
                 if p.Hole(i, h).PointInside(pcbnew.VECTOR2I(*(MM(v) for v in G.centre(n))))]
        big = sorted((round(p.Outline(i).Area() / 1e12) for i in range(p.OutlineCount())), reverse=True)
        print(f"{b.GetLayerName(l)} pour pieces (mm2): {[a for a in big if a > 50]} | coils ringed: {rings or 'none'}")
