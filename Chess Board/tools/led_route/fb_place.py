"""fb_place.py in.kicad_pcb out.kicad_pcb : ferrite beads at the LED +5V slot crossings on A1-D4 (bottom layer).
Each bead (ChessBoard:L_0603_1608Metric) is centred on its slot line at the run's x, pads along the run; the
crossing track is split onto the pads. A top-layer crossing (FB6) gets a via each side, 2 mm from the centre.
Step 1 (the a-file west street tweak) and the X list are A1-D4 only: find a tile's crossings with slotx.py.
Then fb_nets.py, spi_route/refill.py, fb_sch.py. Used on A1-D4 on 2026-12-05."""
import sys, os, pcbnew
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tile_netlist as T
MM, TM = pcbnew.FromMM, pcbnew.ToMM
P = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
PRETTY = r"C:\Users\15129\Desktop\Projects\Chess\Chess Board\PCBs\lib\ChessBoard.pretty"
TILE, SHEET = "A1-D4", "LEDs"
G = 0.7875                       # pad centre from the bead centre
b = pcbnew.LoadBoard(sys.argv[1])
n5 = b.FindNet("+5V")
tracks = [t for t in b.GetTracks() if t.GetNetCode() == n5.GetNetCode()]
near = lambda p, x, y: abs(TM(p.x) - x) < 1e-3 and abs(TM(p.y) - y) < 1e-3

# 1. a-file west street: both +5V runs at x 46.8 and both data lanes (LD60, LD58) at x 47.6, so FB3 and FB5 sit alike
#    (FB3 then clears the speaker's courtyard, FB5 clears LD58)
ld58 = b.FindNet("/LEDs/LD58").GetNetCode()
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA": continue
    s_, e_ = t.GetStart(), t.GetEnd()
    if t.GetNetCode() == n5.GetNetCode():
        if near(s_, 37.5, 80.8) and near(e_, 46.6, 89.9): t.SetEnd(P(46.8, 90.1))
        elif near(s_, 46.6, 89.9) and near(e_, 46.6, 104.2): t.SetStart(P(46.8, 90.1)); t.SetEnd(P(46.8, 104.4))
        elif near(s_, 46.6, 104.2) and near(e_, 52.5, 110.1): t.SetStart(P(46.8, 104.4))
# LD58: its vertical (x ~47.5, y 136-155.5) moves to x 47.6; the two 45-degree legs into it are trimmed to meet it
lv = [t for t in b.GetTracks() if t.GetNetCode() == ld58 and t.GetClass() != "PCB_VIA"]
vert = next(t for t in lv if abs(TM(t.GetStart().x) - 47.5) < 0.02 and abs(TM(t.GetEnd().x) - 47.5) < 0.02)
ends = {}
for t in lv:
    if t is vert: continue
    for get, put in ((t.GetStart, t.SetStart), (t.GetEnd, t.SetEnd)):
        p = get()
        if abs(TM(p.x) - 47.5) < 0.02 and 130 < TM(p.y) < 160:
            q = t.GetEnd() if get == t.GetStart else t.GetStart()
            qx, qy = TM(q.x), TM(q.y)
            ny = qy + (qx - 47.6) if TM(p.y) > qy else qy - (qx - 47.6)
            put(P(47.6, ny)); ends[round(TM(p.y))] = ny
ys = sorted(ends.values()); vert.SetStart(P(47.6, ys[0])); vert.SetEnd(P(47.6, ys[1]))
print("LD58 vertical", ys)

# 2. crossings, top to bottom, west to east
X = [(97.3, 45), (146.12, 45), (46.8, 95), (197.6, 95), (46.8, 145), (147.8, 145), (90.5, 195), (197.6, 195)]
VIA = next(t for t in tracks if t.GetClass() == "PCB_VIA")
beads = []
for i, (x, Y) in enumerate(X, 1):
    seg = None
    for t in tracks:
        if t.GetClass() == "PCB_VIA": continue
        s, e = t.GetStart(), t.GetEnd()
        if min(TM(s.y), TM(e.y)) < Y < max(TM(s.y), TM(e.y)) and abs(TM(s.x) - x) < 1e-3 and abs(TM(e.x) - x) < 1e-3:
            seg = t
    assert seg, (x, Y)
    top_first = TM(seg.GetStart().y) < TM(seg.GetEnd().y)
    s0, e0 = pcbnew.VECTOR2I(seg.GetStart().x, seg.GetStart().y), pcbnew.VECTOR2I(seg.GetEnd().x, seg.GetEnd().y)
    hi, lo = (s0, e0) if top_first else (e0, s0)
    cut = G if seg.GetLayer() == pcbnew.B_Cu else 2.0
    # upper piece hi -> (x, Y-cut), lower piece (x, Y+cut) -> lo
    seg.SetStart(hi); seg.SetEnd(P(x, Y - cut))
    t2 = pcbnew.PCB_TRACK(b); t2.SetLayer(seg.GetLayer()); t2.SetWidth(seg.GetWidth()); t2.SetNet(n5)
    t2.SetStart(P(x, Y + cut)); t2.SetEnd(lo); b.Add(t2)
    if seg.GetLayer() == pcbnew.F_Cu:          # top-layer run: drop to the bottom on each side of the bead
        for sgn in (-1, 1):
            v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetDrill(VIA.GetDrillValue()); v.SetWidth(pcbnew.F_Cu, VIA.GetWidth(pcbnew.F_Cu)); v.SetNet(n5)
            v.SetPosition(P(x, Y + sgn * 2.0)); b.Add(v); print('via', TM(VIA.GetDrillValue()), TM(VIA.GetWidth(pcbnew.F_Cu)))
            st = pcbnew.PCB_TRACK(b); st.SetLayer(pcbnew.B_Cu); st.SetWidth(seg.GetWidth()); st.SetNet(n5)
            st.SetStart(P(x, Y + sgn * 2.0)); st.SetEnd(P(x, Y + sgn * G)); b.Add(st)
    f = pcbnew.FootprintLoad(PRETTY, "L_0603_1608Metric")
    f.SetFPID(pcbnew.LIB_ID("ChessBoard", "L_0603_1608Metric"))
    ref = f"FB{i}"
    f.SetReference(ref); f.SetValue(T.BEAD[2])
    f.SetPath(pcbnew.KIID_PATH(T.fp_path(TILE, SHEET, ref)))
    f.SetSheetname(SHEET); f.SetSheetfile("leds.kicad_sch")
    f.SetField("LCSC", T.BEAD[3]); f.GetFieldByName("LCSC").SetVisible(False)
    f.SetPosition(P(x, Y)); b.Add(f); f.SetLayerAndFlip(pcbnew.B_Cu)
    f.SetPosition(P(x, Y)); f.SetOrientationDegrees(90)
    f.Reference().SetLayer(pcbnew.B_Fab)
    for p in f.Pads(): p.SetNet(n5)
    beads.append(f)
b.Save(sys.argv[2])
for f in beads:
    print(f.GetReference(), [(p.GetNumber(), round(TM(p.GetPosition().x), 3), round(TM(p.GetPosition().y), 3)) for p in f.Pads()])
