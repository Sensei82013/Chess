"""Copy A1-D4's SPI bus (and the U5 group as the user arranged it) to another tile. KiCad's Python.

    copy_route.py <source A1-D4 .kicad_pcb> <target .kicad_pcb> <target tile> <out .kicad_pcb>

The other tiles are images of A1-D4 (2026-11-22):
  E1-H4 = A1-D4 shifted 24 mm west (coils, cells, holes, U3/U4 junction all match)
  E5-H8 = A1-D4 turned 180 deg about the board centre (cells there are turned 180 deg too)
  A5-D8 = E1-H4 turned 180 deg
so the bus is copied with that transform. Parts the route connects to are moved to
match: the U5 group (U5, C9, R6-R14, as the user placed them on A1-D4) and, on the
turned tiles, the U3/U4 group (turned 180 deg about the junction). J3, L1, U6 and D2
stay where they are (the link post is built from J3's pads). Chip-select nets are
renamed square by square and U4's pads get the tile's DEC_REMAP (tile_netlist.py).
Run refill.py on the result in a new process, then DRC.
"""
import os, sys
import pcbnew

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tile_netlist as TN

SRC, DST, TILE, OUT = sys.argv[1:5]
MM, TM = pcbnew.FromMM, pcbnew.ToMM

# (x, y) -> (sx*x + dx, sy*y + dy), extra rotation, file map, rank map
XF = {
    "E1-H4": (1, -24.0, 1, 0.0, 0, "abcd", "efgh", {1: 1, 2: 2, 3: 3, 4: 4}),
    "E5-H8": (-1, 264.0, -1, 264.0, 180, "abcd", "hgfe", {1: 8, 2: 7, 3: 6, 4: 5}),
    "A5-D8": (-1, 288.0, -1, 264.0, 180, "abcd", "dcba", {1: 8, 2: 7, 3: 6, 4: 5}),
}
sx, dx, sy, dy, ROT, F_FROM, F_TO, RANK = XF[TILE]


def tp(x, y):
    return sx * x + dx, sy * y + dy


def sq_map(sq):
    f, r = sq[0].lower(), int(sq[1])
    return F_TO[F_FROM.index(f)].upper() + str(RANK[r])


def net_map(n):
    return "BSS_" + sq_map(n[4:]) if n.startswith("BSS_") else n


BUS = {"SCLK", "MOSI", "MISO", "RD_RESET", "EXP_CS", "RD_CS_N", "TILE_EN_N"}
GROUP_NETS = {"SCLK_IN", "MOSI_IN", "MISO_OUT", "RDCS_IN"}          # inside the U5 group (user's routing)
U5_GROUP = ["U5", "C9", "R6", "R7", "R8", "R9", "R10", "R11", "R12", "R13", "R14"]
JUNCTION = ["U3", "U4", "C10", "C11", "R4", "R5", "R15"]
S = pcbnew.LoadBoard(SRC)
D = pcbnew.LoadBoard(DST)

# U5 group region on A1-D4 (for the +3V3 tracks inside it)
xs, ys = [], []
for ref in U5_GROUP:
    bb = S.FindFootprintByReference(ref).GetBoundingBox(False, False)
    xs += [TM(bb.GetX()), TM(bb.GetRight())]; ys += [TM(bb.GetY()), TM(bb.GetBottom())]
GBOX = (min(xs) - 0.5, min(ys) - 0.5, max(xs) + 0.5, max(ys) + 0.5)


def in_gbox(x, y):
    return GBOX[0] <= x <= GBOX[2] and GBOX[1] <= y <= GBOX[3]


# ---- move parts
moved = []
for ref in U5_GROUP + (JUNCTION if ROT else []):
    fs, fd = S.FindFootprintByReference(ref), D.FindFootprintByReference(ref)
    p = fs.GetPosition()
    x, y = tp(TM(p.x), TM(p.y))
    fd.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    fd.SetOrientationDegrees((fs.GetOrientationDegrees() + ROT) % 360)
    moved.append(ref)

# ---- decoder pin swap on U4
c, r = next((cc, rr) for n, cc, rr in TN.TILES if n == TILE)
u4 = next(p for p in TN.root_parts(c, r) if p["ref"] == "U4")
fu4 = D.FindFootprintByReference("U4")
for pad in fu4.Pads():
    n = u4["pins"].get(pad.GetNumber())
    if n and n.startswith("BSS_"):
        pad.SetNet(D.FindNet(n))


def dnet(name):
    n = D.FindNet(name)
    if n is None:
        raise SystemExit(f"{TILE}: no net {name}")
    return n


# ---- copy tracks and vias
nt = nv = 0
for t in S.GetTracks():
    n = t.GetNetname()
    keep = n in BUS or n.startswith("BSS_") or n in GROUP_NETS
    if not keep and n == "+3V3":
        a, b = t.GetStart(), t.GetEnd()
        keep = in_gbox(TM(a.x), TM(a.y)) and in_gbox(TM(b.x), TM(b.y))
    if not keep:
        continue
    if t.GetClass() == "PCB_VIA":
        v = pcbnew.PCB_VIA(D)
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        x, y = tp(TM(t.GetPosition().x), TM(t.GetPosition().y))
        v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetDrill(t.GetDrill())
        v.SetWidth(pcbnew.F_Cu, t.GetWidth(pcbnew.F_Cu))
        v.SetNet(dnet(net_map(n))); D.Add(v); nv += 1
    elif t.GetClass() == "PCB_TRACK":
        k = pcbnew.PCB_TRACK(D)
        x1, y1 = tp(TM(t.GetStart().x), TM(t.GetStart().y))
        x2, y2 = tp(TM(t.GetEnd().x), TM(t.GetEnd().y))
        k.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); k.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
        k.SetWidth(t.GetWidth()); k.SetLayer(t.GetLayer())
        k.SetNet(dnet(net_map(n))); D.Add(k); nt += 1
    else:
        raise SystemExit("arc tracks are not handled")

# ---- check: every copied endpoint that lands on a pad lands on a pad of its own net
pads = [(p, p.GetEffectiveShape(pcbnew.B_Cu), p.GetEffectiveShape(pcbnew.F_Cu)) for f in D.GetFootprints() for p in f.Pads()]
bad = 0
for t in D.GetTracks():
    if t.GetClass() != "PCB_TRACK":
        continue
    n = t.GetNetname()
    if not (n in BUS or n.startswith("BSS_") or n in GROUP_NETS):
        continue
    for pt in (t.GetStart(), t.GetEnd()):
        for p, sb, sf in pads:
            if p.IsOnLayer(t.GetLayer()) and p.HitTest(pt) and p.GetNetname() != n:
                bad += 1
                print(f"  endpoint of {n} at ({TM(pt.x):.2f},{TM(pt.y):.2f}) on {p.GetParentFootprint().GetReference()}.{p.GetNumber()} [{p.GetNetname()}]")
D.Save(OUT)
print(f"{TILE}: moved {moved}; copied {nt} tracks, {nv} vias; pad-net mismatches {bad}")
