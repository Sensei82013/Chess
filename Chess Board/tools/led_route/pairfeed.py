"""pairfeed.py in.kicad_pcb out.kicad_pcb <tile> : feed the unfed LED pair at the west edge of a turned tile
(E5-H8 e6 SW / e5 NW, A5-D8 a6 SW / a5 NW) and bead the 5V_FB8 slot crossing at y 119. Step 1 of 2 (geometry);
pairnets.py names the nets in its own process. A5-D8 = E5-H8 + 24 mm in x for all of this copper.
  - FB9 at (24.65, 119): the 5V_FB8 B run down x 24.65 is split onto its pads.
  - D904's DIN (LD43 / LD44) now drops to the bottom right behind its pad (via at u 24.70), freeing x 24.9.
  - New 0.4 mm B run: via (27.8, 150.4) -> west -> down x 24.9 (0.8 mm outside the LD lane at x 25.7) ->
    45 deg onto the pair's island via (26.065, 186.285), with FB10 on the y 169 slot line."""
import sys, os, math, pcbnew
sys.path.insert(0, r"C:\Users\15129\Desktop\Projects\Chess\Chess Board\tools")
import tile_netlist as T
MM, TM = pcbnew.FromMM, pcbnew.ToMM
P = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
PRETTY = r"C:\Users\15129\Desktop\Projects\Chess\Chess Board\PCBs\lib\ChessBoard.pretty"
src, dst, TILE = sys.argv[1:4]
DX = {"E5-H8": 0.0, "A5-D8": 24.0}[TILE]
G = 0.7875
b = pcbnew.LoadBoard(src)
fps = {f.GetReference(): f for f in b.GetFootprints()}
assert "FB9" not in fps and "FB10" not in fps
pad = lambda ref, n: next(p for p in fps[ref].Pads() if p.GetNumber() == str(n))
near = lambda p, x, y, tol=2e-3: abs(TM(p.x) - (x + DX)) < tol and abs(TM(p.y) - y) < tol
segs = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"]
vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]

def seg(net, layer, a, c):
    hit = [t for t in segs if t.GetNetname() == net and t.GetLayer() == layer and
           ((near(t.GetStart(), *a) and near(t.GetEnd(), *c)) or (near(t.GetStart(), *c) and near(t.GetEnd(), *a)))]
    assert len(hit) == 1, (net, layer, a, c, len(hit))
    return hit[0]
def via(net, x, y):
    hit = [v for v in vias if v.GetNetname() == net and near(v.GetPosition(), x, y)]
    assert len(hit) == 1, (net, x, y, len(hit))
    return hit[0]
def track(net, layer, a, c, w):
    t = pcbnew.PCB_TRACK(b); t.SetLayer(layer); t.SetWidth(MM(w)); t.SetNet(b.FindNet(net))
    t.SetStart(P(a[0] + DX, a[1])); t.SetEnd(P(c[0] + DX, c[1])); b.Add(t); return t
def newvia(net, x, y, like):
    v = pcbnew.PCB_VIA(b); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetDrill(like.GetDrillValue()); v.SetWidth(pcbnew.F_Cu, like.GetWidth(pcbnew.F_Cu)); v.SetNet(b.FindNet(net))
    v.SetPosition(P(x + DX, y)); b.Add(v); return v

F, B = pcbnew.F_Cu, pcbnew.B_Cu
FB8 = "5V_FB8"
DIN = pad("D904", 1).GetNetname()                  # E5-H8 /LEDs/LD43, A5-D8 /LEDs/LD44
assert pad("D904", 2).GetNetname() == "+5V" and pad("D1301", 2).GetNetname() == "+5V"
assert pad("D901", 2).GetNetname() == FB8 and pad("D504", 2).GetNetname() == FB8
print("tile", TILE, "dx", DX, "DIN net", DIN)

# --- checks: everything this edit touches is where E5-H8 (+dx) has it
crossing = seg(FB8, B, (24.65, 110.2), (24.65, 129.4))
src_via = via(FB8, 27.8, 150.4)
isl_via = via("+5V", 26.065, 186.285)
old = [seg(DIN, F, (27.163, 186.463), (26.384, 185.684)), seg(DIN, F, (26.384, 185.684), (25.816, 185.684)),
       seg(DIN, F, (25.816, 185.684), (25.464, 186.036)), seg(DIN, F, (25.464, 186.036), (25.464, 186.1)),
       seg(DIN, F, (25.464, 186.1), (25.275, 186.1)), via(DIN, 25.275, 186.1),
       seg(DIN, B, (25.275, 186.1), (26.836, 184.539)), seg(DIN, B, (26.836, 184.539), (27.233, 184.539))]
keep = seg(DIN, F, (27.163, 186.463), (27.163, 187.968))
lane = seg(pad("D904", 3).GetNetname(), B, (25.7, 181.719), (25.7, 179.909))   # the LD lane at x 25.7 (D904 DOUT)
# nothing else of any net within the new run's corridor on B (x 24.4..25.4, y 151..185.5), bar what we know
for t in segs + vias:
    if t.GetLayer() != B and t.GetClass() == "PCB_TRACK": continue
    pts = [t.GetPosition()] if t.GetClass() == "PCB_VIA" else [t.GetStart(), t.GetEnd()]
    for p in pts:
        if 24.2 + DX < TM(p.x) < 25.5 + DX and 150.0 < TM(p.y) < 185.8 and t.GetNetname() not in (DIN,):
            print("  corridor item:", t.GetClass(), t.GetNetname(), round(TM(p.x), 3), round(TM(p.y), 3))

# --- D904's DIN: via straight behind pad 1 (u 24.70 on the LED's diagonal), F 45 deg into the kept vertical
c = 1 / math.sqrt(2); cx, cy = 45.0, 169.0                 # e6 / a6 coil centre (E5-H8 page), corner SW
g = lambda u, v: (cx - c * (u + v), cy + c * (u - v))
p1 = g(23.551, 1.575); vv = g(24.70, 1.575)
assert near(pad("D904", 1).GetPosition(), *p1, tol=0.01), (TM(pad("D904", 1).GetPosition().x), p1)
for it in old: b.Remove(it)
yk = vv[1] + (27.163 - vv[0])                             # F: via -> 45 deg -> (27.163, yk) -> kept vertical
keep_s = keep.GetStart(); keep_e = keep.GetEnd()
if near(keep_s, 27.163, 186.463): keep.SetStart(P(27.163 + DX, yk))
else: keep.SetEnd(P(27.163 + DX, yk))
nv = newvia(DIN, vv[0], vv[1], isl_via)
track(DIN, F, vv, (27.163, yk), 0.2)
track(DIN, B, vv, p1, 0.2)
print("DIN via", [round(v, 3) for v in (vv[0] + DX, vv[1])], "F knee y", round(yk, 3))

# --- FB9: split the crossing at y 119 +- G
s0, e0 = crossing.GetStart(), crossing.GetEnd()
top, bot = (s0, e0) if s0.y < e0.y else (e0, s0)
top = pcbnew.VECTOR2I(top.x, top.y); bot = pcbnew.VECTOR2I(bot.x, bot.y)
crossing.SetStart(top); crossing.SetEnd(P(24.65 + DX, 119 - G))
track(FB8, B, (24.65, 119 + G), (24.65, TM(bot.y)), TM(crossing.GetWidth()))

# --- the new run (B, 0.4), FB10 on y 169
W = 0.4
track(FB8, B, (27.8, 150.4), (25.6, 150.4), W)
track(FB8, B, (25.6, 150.4), (24.9, 151.1), W)
track(FB8, B, (24.9, 151.1), (24.9, 169 - G), W)
track("+5V", B, (24.9, 169 + G), (24.9, 185.12), W)
track("+5V", B, (24.9, 185.12), (26.065, 186.285), W)

def bead(ref, x, y):
    f = pcbnew.FootprintLoad(PRETTY, "L_0603_1608Metric")
    f.SetFPID(pcbnew.LIB_ID("ChessBoard", "L_0603_1608Metric"))
    f.SetReference(ref); f.SetValue(T.BEAD[2])
    f.SetPath(pcbnew.KIID_PATH(T.fp_path(TILE, "LEDs", ref)))
    f.SetSheetname("LEDs"); f.SetSheetfile("leds.kicad_sch")
    f.SetField("LCSC", T.BEAD[3]); f.GetFieldByName("LCSC").SetVisible(False)
    f.SetPosition(P(x + DX, y)); b.Add(f); f.SetLayerAndFlip(B)
    f.SetPosition(P(x + DX, y)); f.SetOrientationDegrees(90)
    f.Reference().SetLayer(pcbnew.B_Fab)
    pp = {p.GetNumber(): p for p in f.Pads()}
    if pp["1"].GetPosition().y > pp["2"].GetPosition().y:     # pad 1 to the north (feeding side)
        f.SetOrientationDegrees(270)
    pp["1"].SetNet(b.FindNet(FB8)); pp["2"].SetNet(b.FindNet("+5V"))   # pairnets.py sets the real nets
    print(ref, [(p.GetNumber(), round(TM(p.GetPosition().x), 3), round(TM(p.GetPosition().y), 3)) for p in f.Pads()])
bead("FB9", 24.65, 119)
bead("FB10", 24.9, 169)
b.Save(dst)
print("saved", dst)
