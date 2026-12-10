"""inspect.py board.kicad_pcb -- print SPI pads, zones, rules and root-part positions (KiCad Python)."""
import pcbnew, sys, collections
B = pcbnew.LoadBoard(sys.argv[1])
TM = pcbnew.ToMM
bb = B.GetBoardEdgesBoundingBox()
print("edges", TM(bb.GetX()), TM(bb.GetY()), TM(bb.GetRight()), TM(bb.GetBottom()))
ds = B.GetDesignSettings()
print("min clr", TM(ds.m_MinClearance), "min track", TM(ds.m_TrackMinWidth), "via min", TM(ds.m_ViasMinSize), "hole2hole", TM(ds.m_HoleToHoleMin), "edge clr", TM(ds.m_CopperEdgeClearance))
nc = ds.m_NetSettings
try:
    dflt = nc.GetDefaultNetclass()
    print("default nc: clr", TM(dflt.GetClearance()), "track", TM(dflt.GetTrackWidth()), "via", TM(dflt.GetViaDiameter()), TM(dflt.GetViaDrill()))
except Exception as e:
    print("nc err", e)
nets = ["SCLK", "MOSI", "MISO", "RD_RESET"] + [n for n in B.GetNetsByName().keys() if str(n).startswith("BSS_")]
tracks = list(B.GetTracks())
cnt = collections.Counter((t.GetNetname(), t.GetClass()) for t in tracks)
for n in nets:
    n = str(n)
    print("NET", n, "tracks/vias:", cnt.get((n, "PCB_TRACK"), 0), cnt.get((n, "PCB_VIA"), 0), cnt.get((n, "PCB_ARC"), 0))
    for fp in B.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == n:
                pos = p.GetPosition(); sz = p.GetSize(pcbnew.B_Cu) if fp.IsFlipped() else p.GetSize(pcbnew.F_Cu)
                print("   ", fp.GetReference(), p.GetNumber(), round(TM(pos.x),3), round(TM(pos.y),3), "B" if fp.IsFlipped() else "F", round(TM(sz.x),2), round(TM(sz.y),2), p.GetOrientationDegrees())
print("ZONES")
for z in B.Zones():
    b = z.GetBoundingBox()
    print("  ", repr(z.GetZoneName()), z.GetLayerName(), [B.GetLayerName(l) for l in z.GetLayerSet().Seq()], "net", z.GetNetname(), "rule" if z.GetIsRuleArea() else "pour",
          "kt", z.GetDoNotAllowTracks(), "kv", z.GetDoNotAllowVias(), "kz", z.GetDoNotAllowCopperPour(), "kp", z.GetDoNotAllowPads(), "kf", z.GetDoNotAllowFootprints(),
          round(TM(b.GetX()),1), round(TM(b.GetY()),1), round(TM(b.GetRight()),1), round(TM(b.GetBottom()),1), "corners", z.Outline().TotalVertices())
print("track classes total", collections.Counter(t.GetClass() for t in tracks))
print("widths", collections.Counter(round(TM(t.GetWidth()),3) for t in tracks if t.GetClass()=="PCB_TRACK"))
vs = [t for t in tracks if t.GetClass()=="PCB_VIA"]
print("vias", collections.Counter((round(TM(v.GetWidth(pcbnew.F_Cu)),3), round(TM(v.GetDrill()),3)) for v in vs))
for ref in ["U3","U4","U5","R15","J3","L1","U10","U2","U6","R6","R7","R8","R9","R10","R11","R12","R13","R14","C10","C11","R4","R5"]:
    fp = B.FindFootprintByReference(ref)
    if fp:
        p = fp.GetPosition(); b = fp.GetBoundingBox(False, False)
        print("FP", ref, fp.GetValue(), round(TM(p.x),2), round(TM(p.y),2), fp.GetOrientationDegrees(), "B" if fp.IsFlipped() else "F", "bbox", round(TM(b.GetX()),1), round(TM(b.GetY()),1), round(TM(b.GetRight()),1), round(TM(b.GetBottom()),1))
