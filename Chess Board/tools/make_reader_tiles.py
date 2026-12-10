"""Put the NFC readers on the four tile boards: 64 squares, one reader each. KiCad's Python.

    python make_reader_tiles.py <Chess Board folder> [--out <folder>] [--force]

Source: the user's hand layout of square A2 on the NFC 2x2 test board
(nfc/NFC Test 2x2). Every tile square gets an exact copy of it:

  * A2's coil (AE101 pads + the spiral tracks and its bridge) and all 32 reader
    parts, at the same offset from the coil centre, same angle and side.
  * A2's routing: the tracks and vias of A2's own nets (/A2/RFO1 -> /E4/RFO1)
    plus GND and +3V3, where they lie wholly inside A2's coil or parts area.
    Nets that run to the STM32 (SCLK, MOSI, MISO, RD_RESET, BSS_*, IRQ_*) are
    NOT routed, and nothing joins one square, or one tile, to another.
  * Ground pours on both layers with the test board's keep-outs: B.Cu octagon
    3 mm clear of each coil, F.Cu octagon 6 mm clear (column A of the A/B test,
    i.e. A2's), each with a 1 mm west slot to the tile edge so no ring closes.

Orientation: on A2 the reader sits 17.5-32 mm south of its coil, past the
square's edge. On the south tiles (A1-D4, E1-H4) every cell is copied as is,
so rank 1's readers reach into the south border. On the north tiles (A5-D8,
E5-H8) rank 5's readers would cross the tile join, so the whole cell (coil,
parts, routing) is turned 180 deg: readers sit north of their coils and rank
8's reach into the north border.

Per tile, the test board's root circuit is placed, not routed:
  * STM32G070 U1 with C1-C4, D1, R3 around the tile's centre junction, and the
    ST-Link header J1 at the junction 50 mm south of it (same offsets as on the
    test board).
  * USB-C J2 + regulator U2 + C5-C8, R1, R2 on the tile's outer east/west
    border, USB mouth at the board edge.
  The MCU's pin map (IRQ -> PB0..15, BSS -> PC0..12, PD0..2) is in
  tile_netlist.py.

Every footprint is linked to its symbol in the tile schematic written by
make_tile_sch.py (same UUIDs, from tile_netlist.py), so "Update PCB from
Schematic" matches them instead of replacing them.

Safety: refuses a tile that already has anything beyond make_boards.py's
mounting holes unless --force. --force does NOT clean a tile; regenerate the
tiles first (run_make_boards.ps1 -Force) and then run this again.
Writes into the tile boards unless --out is given (then writes copies there).
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import nfc_geom as G
import nfc_netlist as NL
import tile_netlist as T
from tile_netlist import SQ, M, OFF, TILE, TILES, tile_squares

ROOT = sys.argv[1]
OUT = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
FORCE = "--force" in sys.argv
MM, ToMM = pcbnew.FromMM, pcbnew.ToMM

EDGE_IN = 0.3                     # pour outline inset from the board edge

# ---- keep-outs (as nfc_keepouts.py / nfc_top_keepouts.py, column A)
GAP_B, GAP_F, SLOT = 3.0, 6.0, 1.0

SRC_SQ = "A2"
SKIP_NETS = {"SCLK", "MOSI", "MISO", "RD_RESET"}
POWER = {"GND", "+3V3"}
MCU_GROUP = ["U1", "C1", "C2", "C3", "C4", "D1", "R3"]
HDR_GROUP = ["J1"]
PWR_GROUP = ["U2", "C5", "C6", "C7", "C8", "R1", "R2", "J2"]
TEST_JUNCTION = (G.OFF + G.MARGIN + G.SQ, G.OFF + G.MARGIN + G.SQ)    # (85, 85)
TEST_EDGE_X = G.OFF + G.SIZE                                         # 150, east edge
TEST_PWR_Y = 96.0                                                    # middle of the power group


def rot(dx, dy, ang):
    return (dx, dy) if ang == 0 else (-dx, -dy)          # only 0 / 180 used


# ---------------------------------------------------------------- read the source
import paths
src = pcbnew.LoadBoard(os.path.join(paths.NFC_TEST, "NFC Test 2x2.kicad_pcb"))
src_fps = {f.GetReference(): f for f in src.GetFootprints()}
ns = NL.SQUARES.index(SRC_SQ) + 1
SX, SY = G.centre(ns)

reader = [(p["ref"], src_fps[NL.reader_ref(ns, p["ref"])]) for p in NL.READER]
xs, ys = [], []
for _, f in reader:
    bb = f.GetBoundingBox(False)
    xs += [ToMM(bb.GetLeft()), ToMM(bb.GetRight())]
    ys += [ToMM(bb.GetTop()), ToMM(bb.GetBottom())]
PARTS_BOX = (min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1)
COIL_BOX = (SX - G.COIL_R - 1.5, SY - G.COIL_R - 1.5, SX + G.COIL_R + 1.5, SY + G.COIL_R + 1.5)


def inside(box, p):
    return box[0] <= ToMM(p.x) <= box[2] and box[1] <= ToMM(p.y) <= box[3]


def pts(t):
    return [t.GetPosition()] if t.GetClass() == "PCB_VIA" else [t.GetStart(), t.GetEnd()]


routing = []
for t in src.GetTracks():
    net = t.GetNetname()
    if net in SKIP_NETS or not (net.startswith(f"/{SRC_SQ}/") or net in POWER):
        continue
    if all(inside(PARTS_BOX, p) or inside(COIL_BOX, p) for p in pts(t)):
        routing.append(t)
print(f"source {SRC_SQ}: {len(reader)} parts, {len(routing)} tracks/vias "
      f"({sum(1 for t in routing if t.GetNetname().endswith('/ANT'))} of them the coil)")

gnd_src = {pcbnew.LayerName(z.GetLayer()): z for z in src.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "GND"}


# ---------------------------------------------------------------- build one tile
class Tile:
    def __init__(self, b):
        self.b = b
        self.nets = {}

    def net(self, name):
        if name not in self.nets:
            n = self.b.FindNet(name)
            if n is None:
                n = pcbnew.NETINFO_ITEM(self.b, name)
                self.b.Add(n)
            self.nets[name] = n
        return self.nets[name]

    def place(self, f_src, ref, x, y, dang, pinnets, link=None):
        f = pcbnew.FOOTPRINT(f_src)
        f.SetReference(ref)
        if link:                                   # (tile, square or None): tie to the schematic symbol
            tile, sq = link
            f.SetPath(pcbnew.KIID_PATH(T.fp_path(tile, sq, ref)))
            f.SetSheetname(f"/{sq}/" if sq else "/")
            f.SetSheetfile(f"reader_{sq}.kicad_sch" if sq else f"Tile {tile}.kicad_sch")
        self.b.Add(f)
        f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        f.SetOrientationDegrees((f_src.GetOrientationDegrees() + dang) % 360)
        for p in f.Pads():
            name = pinnets(p)
            if name:
                p.SetNet(self.net(name))
            else:
                p.SetNetCode(0)
        return f


def reader_net_for(sq, n, src_name):
    """Map a source-board net to this square's net name."""
    if not src_name:
        return None
    if src_name.startswith(f"/{SRC_SQ}/"):
        return f"/{sq}/" + src_name[len(SRC_SQ) + 2:]
    if src_name.startswith("unconnected-("):
        return src_name.replace(f"U{ns}01", NL.reader_ref(n, "U1"))
    for p in ("IRQ_", "BSS_"):
        if src_name == p + SRC_SQ:
            return p + sq
    return src_name


def octagon(cx, cy, apo):
    rv = apo / math.cos(math.radians(22.5))
    return [(cx + rv * math.cos(math.radians(22.5 + 45 * k)), cy + rv * math.sin(math.radians(22.5 + 45 * k)))
            for k in range(8)]


def poly(pts_mm):
    ps = pcbnew.SHAPE_POLY_SET()
    ps.NewOutline()
    for x, y in pts_mm:
        ps.Append(MM(x), MM(y))
    return ps


def set_outline(z, ps):
    chain = ps.Outline(0)
    pp = [(chain.CPoint(i).x, chain.CPoint(i).y) for i in range(chain.PointCount())]
    o = z.Outline()
    o.RemoveAllContours()
    o.NewOutline()
    for x, y in pp:
        o.Append(x, y)


def keepout(b, name, layer, cx, cy, apo, x_edge):
    ps = poly(octagon(cx, cy, apo))
    h = SLOT / 2
    ps.BooleanAdd(poly([(x_edge - 0.5, cy - h), (cx - apo + 0.5, cy - h), (cx - apo + 0.5, cy + h), (x_edge - 0.5, cy + h)]))
    z = pcbnew.ZONE(b)
    b.Add(z)
    z.SetIsRuleArea(True)
    z.SetZoneName(name)
    z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowTracks(False)
    z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    ls.AddLayer(layer)
    z.SetLayerSet(ls)
    set_outline(z, ps)


def gnd_pour(t, layer_name, layer):
    s = gnd_src[layer_name]
    z = pcbnew.ZONE(t.b)
    t.b.Add(z)
    z.SetLayer(layer)
    z.SetNet(t.net("GND"))
    z.SetLocalClearance(s.GetLocalClearance())
    z.SetMinThickness(s.GetMinThickness())
    z.SetPadConnection(s.GetPadConnection())
    z.SetThermalReliefGap(s.GetThermalReliefGap())
    z.SetThermalReliefSpokeWidth(s.GetThermalReliefSpokeWidth())
    z.SetIslandRemovalMode(s.GetIslandRemovalMode())
    z.SetAssignedPriority(0)
    e = t.b.GetBoardEdgesBoundingBox()
    x0, y0, x1, y1 = (ToMM(v) for v in (e.GetLeft(), e.GetTop(), e.GetRight(), e.GetBottom()))
    set_outline(z, poly([(x0 + EDGE_IN, y0 + EDGE_IN), (x1 - EDGE_IN, y0 + EDGE_IN),
                         (x1 - EDGE_IN, y1 - EDGE_IN), (x0 + EDGE_IN, y1 - EDGE_IN)]))
    return z


def foreign(b):
    return [f.GetReference() for f in b.GetFootprints()
            if str(f.GetFPID().GetLibItemName()) != "MountingHole_M4_4.5mm_Pad9mm"] + \
           [1 for _ in b.GetTracks()] + [1 for _ in b.Zones()]


def build(name, c, r, path_in, path_out):
    b = pcbnew.LoadBoard(path_in)
    if foreign(b) and not FORCE:
        print(f"Tile {name}: already has layout, skipped (regenerate with run_make_boards.ps1 -Force first)")
        return False
    if any(f.GetPath().AsString() for f in b.GetFootprints()):
        print(f"Tile {name}: has schematic-linked footprints, refusing")
        return False
    t = Tile(b)
    ang = 180 if r == 0 else 0
    squares = tile_squares(c, r)
    x_west = OFF                                           # tile west edge (local)

    # readers: parts, routing
    n_parts = n_tracks = 0
    for n, sq, cx, cy in squares:
        for ref, f_src in reader:
            p = f_src.GetPosition()
            dx, dy = rot(ToMM(p.x) - SX, ToMM(p.y) - SY, ang)
            t.place(f_src, NL.reader_ref(n, ref), cx + dx, cy + dy, ang,
                    lambda pad, sq=sq, n=n: reader_net_for(sq, n, pad.GetNetname()), (name, sq))
            n_parts += 1
        for s in routing:
            netname = reader_net_for(sq, n, s.GetNetname())
            if s.GetClass() == "PCB_VIA":
                v = pcbnew.PCB_VIA(b)
                v.SetViaType(s.GetViaType())
                dx, dy = rot(ToMM(s.GetPosition().x) - SX, ToMM(s.GetPosition().y) - SY, ang)
                v.SetPosition(pcbnew.VECTOR2I(MM(cx + dx), MM(cy + dy)))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetWidth(pcbnew.F_Cu, s.GetWidth(pcbnew.F_Cu))
                v.SetDrill(s.GetDrill())
                item = v
            else:
                item = pcbnew.PCB_TRACK(b)
                (ax, ay), (bx, by) = (rot(ToMM(q.x) - SX, ToMM(q.y) - SY, ang) for q in (s.GetStart(), s.GetEnd()))
                item.SetStart(pcbnew.VECTOR2I(MM(cx + ax), MM(cy + ay)))
                item.SetEnd(pcbnew.VECTOR2I(MM(cx + bx), MM(cy + by)))
                item.SetWidth(s.GetWidth())
                item.SetLayer(s.GetLayer())
            item.SetNet(t.net(netname))
            b.Add(item)
            n_tracks += 1

    # root circuit: MCU group at the centre junction, J1 50 mm south, power on the outer border
    jx, jy = OFF + 2 * SQ + (M if c == 0 else 0), OFF + 2 * SQ + (M if r == 0 else 0)
    jx0, jy0 = TEST_JUNCTION

    root_parts = {p["ref"]: p for p in T.root_parts_v1(c, r)}

    def root_nets(ref):
        part = root_parts[ref]
        return lambda pad: part["pins"].get(pad.GetNumber()) or T.nc_net(part["sym"], ref, pad.GetNumber())

    for ref in MCU_GROUP + HDR_GROUP:
        p = src_fps[ref].GetPosition()
        t.place(src_fps[ref], ref, jx + ToMM(p.x) - jx0, jy + ToMM(p.y) - jy0, 0, root_nets(ref), (name, None))
    edge_x = OFF + TILE if c == 1 else OFF
    pwr_ang = 0 if c == 1 else 180
    for ref in PWR_GROUP:
        p = src_fps[ref].GetPosition()
        dx, dy = rot(ToMM(p.x) - TEST_EDGE_X, ToMM(p.y) - TEST_PWR_Y, pwr_ang)
        t.place(src_fps[ref], ref, edge_x + dx, jy + dy, pwr_ang, root_nets(ref), (name, None))

    # pours and keep-outs
    gnd_pour(t, "F.Cu", pcbnew.F_Cu)
    gnd_pour(t, "B.Cu", pcbnew.B_Cu)
    apo_b = G.COIL_R + G.COIL_W / 2 + GAP_B
    apo_f = G.COIL_R + G.COIL_W / 2 + GAP_F
    for n, sq, cx, cy in squares:
        keepout(b, "RF Keepout", pcbnew.B_Cu, cx, cy, apo_b, x_west)
        keepout(b, "RF Keepout top", pcbnew.F_Cu, cx, cy, apo_f, x_west)

    pcbnew.SaveBoard(path_out, b)
    b = pcbnew.LoadBoard(path_out)                         # fill on a fresh load
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(path_out, b)

    # check: no coil ringed by poured ground
    b = pcbnew.LoadBoard(path_out)
    rings = []
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetname() != "GND":
            continue
        for layer in z.GetLayerSet().Seq():
            fp = z.GetFilledPolysList(layer)
            for i in range(fp.OutlineCount()):
                for h in range(fp.HoleCount(i)):
                    for n, sq, cx, cy in squares:
                        if fp.Hole(i, h).PointInside(pcbnew.VECTOR2I(MM(cx), MM(cy))):
                            rings.append(f"{sq}@{b.GetLayerName(layer)}")
    print(f"Tile {name}: {len(squares)} readers ({'turned 180' if ang else 'as A2'}), {n_parts} reader parts, "
          f"{n_tracks} tracks/vias, {len(MCU_GROUP + HDR_GROUP + PWR_GROUP)} root parts -> {path_out}"
          f" | coils ringed by ground: {rings or 'none'}")
    return True


for name, c, r in TILES:
    proj = f"Tile {name}"
    path_in = os.path.join(paths.TILES, proj, f"{proj}.kicad_pcb")
    path_out = os.path.join(OUT, f"{proj}.kicad_pcb") if OUT else path_in
    build(name, c, r, path_in, path_out)
