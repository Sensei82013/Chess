"""The link post: a small PCB in the centre post whose pogo pins press on the
four tiles' link pads (J3). KiCad's Python. Run through run_make_link_post.ps1.

    python make_link_post.py build  <Chess Board> <tiles folder> <out.kicad_pcb> <out.dsn>
    python make_link_post.py finish <in.kicad_pcb> <routed.ses> <out.kicad_pcb>

build:  reads every tile's J3 pads (position + net) from <tiles folder>, puts one
        4-pin pogo connector (Xinyangze YZ85915058P-04025-02) under each pad row,
        so each pin carries the net of the pad above it; writes the schematic
        (PCBs/product/Link Post/Link Post.kicad_sch, linked to the footprints), the board
        and a Specctra DSN for Freerouting.
finish: imports Freerouting's session (a separate process: KiCad's Python can't
        touch a board again after the import).
pour / pourfill (2026-11-26): GND pour on both layers with the corner coils' keep-outs
        and stitching vias, then fill (two processes; see the GND pour section).

    python make_link_post.py pour     <in.kicad_pcb> <out.kicad_pcb>
    python make_link_post.py pourfill <board.kicad_pcb>

Board frame: origin = the chess board's centre (where the 4 tiles meet), x east,
y south, mm; placed on the KiCad page at (PAGE, PAGE). The board is 32 x 34 mm
(2026-11-22: each tile's pads are two rows of 4 with the magnet target L1, a
Bourns SRP4020TA 4.45 x 4.06 x 1.8 mm, in the middle). Under each L1 the board
has a 6.3 mm hole for a 6 x 3 mm magnet, which sits in the printed post and
rises through the hole to ~0.3 mm under L1. Pogo working height is 4.0 mm, so
the post's top face sits 4.0 mm below the tiles' underside (Z 48 in the base).
"""
import math, os, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import kicad_common as K
import kicad_symlib
import nfc_geom as G
import paths
import tile_netlist as T

MM, ToMM = pcbnew.FromMM, pcbnew.ToMM
PAGE = 100.0
W, H = 32.0, 34.0                       # outline
MAG_R = 3.15                            # magnet hole radius (6 x 3 mm disc, 6.3 mm hole)
HOLES = [(sx * 13.6, sy * 15.0) for sx in (-1, 1) for sy in (-1, 1)]
TRACK, CLEAR = 0.3, 0.2
CONN_FP = "PogoPin_Xinyangze_YZ85915058P_1x04_P2.54mm"
HOLE_FP = "MountingHole_2.2mm_M2"
NAME = "Link Post"
NS = uuid.UUID("706f7374-206c-696e-6b20-706f73742121")
uid = lambda *k: str(uuid.uuid5(NS, "/".join(k)))
P = lambda x, y: pcbnew.VECTOR2I(MM(PAGE + x), MM(PAGE + y))


def tile_pads(tiles_dir):
    """[(tile, x, y, net)] of every J3 pad, in post coordinates."""
    out = []
    for name, c, r in T.TILES:
        b = pcbnew.LoadBoard(os.path.join(tiles_dir, f"Tile {name}", f"Tile {name}.kicad_pcb"))
        j3 = next(f for f in b.GetFootprints() if f.GetReference() == "J3")
        for p in j3.Pads():
            q = p.GetPosition()
            bx = ToMM(q.x) - T.OFF + c * T.TILE           # page -> assembled board mm
            by = ToMM(q.y) - T.OFF + r * T.TILE
            out.append((name, round(bx - 2 * T.TILE / 2, 3), round(by - 2 * T.TILE / 2, 3), p.GetNetname()))
    return out


def magnets(tiles_dir):
    """[(x, y)] of every tile's L1 (magnet target), in post coordinates."""
    out = []
    for name, c, r in T.TILES:
        b = pcbnew.LoadBoard(os.path.join(tiles_dir, f"Tile {name}", f"Tile {name}.kicad_pcb"))
        q = next(f for f in b.GetFootprints() if f.GetReference() == "L1").GetPosition()
        out.append((round(ToMM(q.x) - T.OFF + c * T.TILE - T.TILE, 3), round(ToMM(q.y) - T.OFF + r * T.TILE - T.TILE, 3)))
    return out


def connectors(pads):
    """One connector per tile pad row: [(ref, tile, cx, cy, {pin: net})], pin 1 at the west end."""
    rows = {}
    for tile, x, y, net in pads:
        rows.setdefault((tile, round(y, 2)), []).append((x, net))
    out = []
    order = sorted(rows, key=lambda k: (k[1], min(x for x, _ in rows[k])))
    for k, key in enumerate(order, 1):
        row = sorted(rows[key])
        assert len(row) == 4 and all(abs(row[i + 1][0] - row[i][0] - 2.54) < 0.01 for i in range(3)), row
        cx = sum(x for x, _ in row) / 4
        out.append((f"J{k}", key[0], cx, key[1], {str(i + 1): net for i, (_, net) in enumerate(row)}))
    return out


# ---------------------------------------------------------------- schematic
def write_schematic(conns, path):
    FONT = "(effects (font (size 1.27 1.27))"
    sym = "Connector_Generic:Conn_01x04"
    block, pins = kicad_symlib.load(sym)
    flag_block, _ = kicad_symlib.load("power:PWR_FLAG")
    root = uid("root")
    body = ""

    def glabel(net, x, y, ang, key):
        return (f'(global_label "{net}" (shape passive) (at {x} {y} {ang}) {FONT} (justify right)) '
                f'(uuid "{uid("gl", key)}") (property "Intersheetrefs" "${{INTERSHEET_REFS}}" '
                f'(at {x} {y} 0) {FONT} (hide yes))))\n')

    for k, (ref, tile, cx, cy, nets) in enumerate(conns):
        x, y = 60.96 + 50.8 * (k % 4), 60.96 + 40.64 * (k // 4)
        su = uid("s", ref)
        body += (f'(symbol (lib_id "{sym}") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) '
                 f'(dnp no) (uuid "{su}")\n'
                 f' (property "Reference" "{ref}" (at {x} {y - 7.62} 0) {FONT}))\n'
                 f' (property "Value" "POGO {tile}" (at {x} {y + 7.62} 0) {FONT}))\n'
                 f' (property "Footprint" "ChessBoard:{CONN_FP}" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' (property "Datasheet" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' (property "Description" "Xinyangze YZ85915058P-04025-02" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' (property "LCSC" "C55111298" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 + "".join(f' (pin "{n}" (uuid "{uid("p", ref, n)}"))' for n in pins) + "\n"
                 f' (instances (project "{NAME}" (path "/{root}" (reference "{ref}") (unit 1)))))\n')
        for num, (px, py, ang, _) in pins.items():
            body += glabel(nets[num], round(x + px, 2), round(y - py, 2), 0, f"{ref}/{num}")
    for k, net in enumerate(("+5V", "GND")):
        x, y = 60.96 + 25.4 * k, 160.02
        ref = f"#FLG0{k + 1}"
        body += (f'(symbol (lib_id "power:PWR_FLAG") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) '
                 f'(on_board yes) (dnp no) (uuid "{uid("s", ref)}")\n'
                 f' (property "Reference" "{ref}" (at {x} {y - 1.9} 0) {FONT} (hide yes)))\n'
                 f' (property "Value" "PWR_FLAG" (at {x} {y - 3.8} 0) {FONT}))\n'
                 f' (property "Footprint" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' (property "Datasheet" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' (property "Description" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' (pin "1" (uuid "{uid("p", ref, "1")}"))\n'
                 f' (instances (project "{NAME}" (path "/{root}" (reference "{ref}") (unit 1)))))\n')
        body += (f'(global_label "{net}" (shape passive) (at {x} {y} 90) {FONT} (justify left)) '
                 f'(uuid "{uid("gl", ref)}") (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {x} {y} 0) {FONT} (hide yes))))\n')

    def text(s, x, y, size=1.5):
        return (f'(text "{s}" (exclude_from_sim no) (at {x} {y} 0) (effects (font (size {size} {size})) '
                f'(justify left bottom)) (uuid "{uid("t", s)}"))\n')
    body += text("LINK POST  -  pogo pins under the four tiles' link pads", 20, 20, 3)
    body += text("Generated by tools/make_link_post.py from the tiles' J3 pads: each pin carries the net of the tile pad above it. Passive: every pin of a net is joined on this board.", 20, 26)
    body += text("The ESP32 on the master tile (A1-D4) drives LINK_*; +5V comes from the master's USB-C. Xinyangze YZ85915058P-04025-02 (LCSC C55111298): 5.0 mm free above the board (5.8 mm with the tail), 4.0 mm working height, 3.65 mm limit.", 20, 30)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f'(kicad_sch (version 20250114) (generator "make_link_post") (generator_version "9.0")\n'
                f'(uuid "{root}") (paper "A4")\n(title_block (title "Link Post") (rev "A") (company "Chess Board"))\n'
                f'(lib_symbols\n\t{block}\n\t{flag_block}\n)\n{body}(sheet_instances (path "/" (page "1")))\n(embedded_fonts no))\n')
    return root


# ---------------------------------------------------------------- board
def build(root_dir, tiles_dir, out_pcb, out_dsn):
    proj_dir = paths.POST
    os.makedirs(proj_dir, exist_ok=True)
    K.write_project(root_dir, proj_dir, NAME)
    pads = tile_pads(tiles_dir)
    mags = magnets(tiles_dir)
    conns = connectors(pads)
    write_schematic(conns, os.path.join(proj_dir, NAME + ".kicad_sch"))

    pretty = paths.PRETTY
    src_conn = pcbnew.FootprintLoad(pretty, CONN_FP)
    src_hole = pcbnew.FootprintLoad(pretty, HOLE_FP)
    b = pcbnew.BOARD()
    nets = {}
    for _, _, _, net in pads:
        if net not in nets:
            nets[net] = pcbnew.NETINFO_ITEM(b, net)
            b.Add(nets[net])
    K.outline(b, PAGE - W / 2, PAGE - H / 2, PAGE + W / 2, PAGE + H / 2, pcbnew.Edge_Cuts, 0.1)
    for mx, my in mags:                                     # magnet holes under each tile's L1
        K.circle(b, PAGE + mx, PAGE + my, MAG_R, pcbnew.Edge_Cuts, 0.1)
    for ref, tile, cx, cy, pinnets in conns:
        f = pcbnew.FOOTPRINT(src_conn)
        f.SetFPID(pcbnew.LIB_ID("ChessBoard", CONN_FP))
        f.SetReference(ref)
        f.SetValue(f"POGO {tile}")
        f.SetPath(pcbnew.KIID_PATH("/" + uid("s", ref)))
        f.SetSheetname("/")
        f.SetSheetfile(NAME + ".kicad_sch")
        b.Add(f)
        f.SetPosition(P(cx, cy))
        for p in f.Pads():
            p.SetNet(nets[pinnets[p.GetNumber()]])
        f.Reference().SetLayer(pcbnew.F_Fab)
    for k, (x, y) in enumerate(HOLES, 1):
        f = pcbnew.FOOTPRINT(src_hole)
        f.SetFPID(pcbnew.LIB_ID("ChessBoard", HOLE_FP))
        f.SetReference(f"H{k}")
        f.SetBoardOnly(True)
        f.Reference().SetVisible(False)
        b.Add(f)
        f.SetPosition(P(x, y))
    art = K.Art(b, PAGE, PAGE)
    art.fill(art.text_poly("LINK POST // REV B", 0, -H / 2 + 1.1, 0.9, anchor="center", vmode="mid"), pcbnew.F_SilkS)
    for name, c, r in T.TILES:                              # which tile sits over which quarter
        art.fill(art.text_poly(name, (-13.4 if c == 0 else 13.4), (-11.0 if r == 0 else 11.0), 0.8,
                               anchor="center", vmode="mid"), pcbnew.F_SilkS)
    # keep tracks 0.6 mm off every board edge: Freerouting ignores KiCad's edge clearance
    edge = 0.6
    bands = [(-W / 2, -H / 2, W / 2, -H / 2 + edge), (-W / 2, H / 2 - edge, W / 2, H / 2),
             (-W / 2, -H / 2, -W / 2 + edge, H / 2), (W / 2 - edge, -H / 2, W / 2, H / 2)]
    k = MAG_R + 0.55                                        # square keep-out round each magnet hole
    bands += [(mx - k, my - k, mx + k, my + k) for mx, my in mags]
    for x0, y0, x1, y1 in bands:
        z = pcbnew.ZONE(b)
        b.Add(z)
        z.SetIsRuleArea(True)
        z.SetZoneName("edge keep-out")
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowCopperPour(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.F_Cu)
        ls.AddLayer(pcbnew.B_Cu)
        z.SetLayerSet(ls)
        o = z.Outline()
        o.RemoveAllContours()
        o.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            o.Append(MM(PAGE + x), MM(PAGE + y))
    K.save(b, out_pcb, "A4")
    b = pcbnew.LoadBoard(out_pcb)
    nc = b.GetDesignSettings().m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(CLEAR))
    nc.SetTrackWidth(MM(TRACK))
    nc.SetViaDiameter(MM(0.6))
    nc.SetViaDrill(MM(0.3))
    pcbnew.SaveBoard(out_pcb, b)
    print(f"{len(pads)} tile pads -> {len(conns)} connectors; nets {sorted(nets)}")
    print("DSN export:", pcbnew.ExportSpecctraDSN(b, out_dsn))


def finish(src, ses, dst):
    b = pcbnew.LoadBoard(src)
    print("SES import:", pcbnew.ImportSpecctraSES(b, ses))
    pcbnew.SaveBoard(dst, b)


# ---------------------------------------------------------------- GND pour (2026-11-26)
# The post is the only place the four tiles' grounds meet, so it gets a GND pour on both
# layers. Its corners reach under the d4/e4/d5/e5 coils (each corner is 12 mm from a coil
# centre, inside the 14.8 mm outer turn), 4.0 / 5.6 mm below them; a plane there would load
# those four squares only. So the pour keeps out of the tiles' own B.Cu octagon keep-out
# (flats 3 mm outside the coil copper, 36 mm across), projected down onto the post. The
# pour sits outside every coil, so it can't ring one and needs no slot.
POUR_NAME, COIL_KEEP = "GND pour", "coil keep-out"
COIL_APO = G.COIL_R + G.COIL_W / 2 + 3.0                # 18.0, as tools/nfc_keepouts.py
COIL_C = G.SQ / 2                                       # corner coils at (+-25, +-25) from the centre
POUR_CLEAR, POUR_MIN = 0.3, 0.25
VIA_D, VIA_DRILL, STITCH = 0.6, 0.3, 2.5                # stitching via grid pitch


def octagon(cx, cy, apo):
    rv = apo / math.cos(math.radians(22.5))
    return [(cx + rv * math.cos(math.radians(22.5 + 45 * k)), cy + rv * math.sin(math.radians(22.5 + 45 * k)))
            for k in range(8)]


def in_octagon(x, y, cx, cy, apo):
    dx, dy = abs(x - cx), abs(y - cy)
    return max(dx, dy, (dx + dy) / math.sqrt(2)) <= apo


def _zone_outline(z, pts):
    o = z.Outline()
    o.RemoveAllContours()
    o.NewOutline()
    for x, y in pts:
        o.Append(MM(PAGE + x), MM(PAGE + y))


def _seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    L = vx * vx + vy * vy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L))
    return math.hypot(px - ax - t * vx, py - ay - t * vy)


def pour(src, dst):
    """Add the GND pours, the coil keep-outs and stitching vias (fill them with pourfill, in a new process)."""
    b = pcbnew.LoadBoard(src)
    if any(z.GetZoneName() in (POUR_NAME, COIL_KEEP) for z in b.Zones()):
        sys.exit(f"{src} already has the GND pour; start from a board without it")
    gnd = b.FindNet("GND")
    corners = [(sx * COIL_C, sy * COIL_C) for sx in (-1, 1) for sy in (-1, 1)]
    for cx, cy in corners:                                  # pour keep-out under each corner coil
        z = pcbnew.ZONE(b)
        b.Add(z)
        z.SetIsRuleArea(True)
        z.SetZoneName(COIL_KEEP)
        z.SetDoNotAllowCopperPour(True)
        z.SetDoNotAllowTracks(False)
        z.SetDoNotAllowVias(False)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET()
        ls.AddLayer(pcbnew.F_Cu)
        ls.AddLayer(pcbnew.B_Cu)
        z.SetLayerSet(ls)
        _zone_outline(z, octagon(cx, cy, COIL_APO))
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(b)
        b.Add(z)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetZoneName(POUR_NAME)
        z.SetLocalClearance(MM(POUR_CLEAR))
        z.SetMinThickness(MM(POUR_MIN))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(MM(0.4))
        z.SetThermalReliefSpokeWidth(MM(0.4))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetAssignedPriority(0)
        _zone_outline(z, [(-W / 2, -H / 2), (W / 2, -H / 2), (W / 2, H / 2), (-W / 2, H / 2)])
    # stitching vias on a grid, wherever a via clears every other net, the keep-outs and the edges
    other = []                                              # (kind, geometry) of foreign copper and holes
    for t in b.GetTracks():
        a, e = t.GetStart(), t.GetEnd()
        w = t.GetWidth(pcbnew.F_Cu) if t.Type() == pcbnew.PCB_VIA_T else t.GetWidth()   # KiCad 9 vias: per layer
        geo = (ToMM(a.x) - PAGE, ToMM(a.y) - PAGE, ToMM(e.x) - PAGE, ToMM(e.y) - PAGE, ToMM(w) / 2)
        other.append((t.GetNetname() == "GND", geo))
    for p in [p for f in b.GetFootprints() for p in f.Pads()]:
        q = p.GetPosition()
        s = p.GetBoundingBox()
        r = max(ToMM(s.GetWidth()), ToMM(s.GetHeight())) / 2
        x, y = ToMM(q.x) - PAGE, ToMM(q.y) - PAGE
        other.append((p.GetNetname() == "GND" and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH, (x, y, x, y, r)))
    mags = []
    for d in b.GetDrawings():                               # the magnet holes are Edge.Cuts circles
        if d.GetLayer() == pcbnew.Edge_Cuts and d.GetShape() == pcbnew.SHAPE_T_CIRCLE:
            c = d.GetCenter()
            mags.append((ToMM(c.x) - PAGE, ToMM(c.y) - PAGE))
    k_mag = MAG_R + 0.55 + VIA_D / 2 + 0.1
    added = 0
    nx, ny = int(W // STITCH), int(H // STITCH)
    for i in range(nx + 1):
        for j in range(ny + 1):
            x, y = (i - nx / 2) * STITCH, (j - ny / 2) * STITCH
            if abs(x) > W / 2 - 1.3 or abs(y) > H / 2 - 1.3:
                continue
            if any(in_octagon(x, y, cx, cy, COIL_APO + VIA_D / 2 + 0.4) for cx, cy in corners):
                continue
            if any(abs(x - mx) < k_mag and abs(y - my) < k_mag for mx, my in mags):
                continue
            need = VIA_D / 2 + POUR_CLEAR + 0.15             # foreign copper: room for the pour round the via too
            if any(not same and _seg_dist(x, y, *g[:4]) - g[4] < need for same, g in other):
                continue
            v = pcbnew.PCB_VIA(b)
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetPosition(P(x, y))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetDrill(MM(VIA_DRILL))
            try:
                v.SetWidth(pcbnew.F_Cu, MM(VIA_D))
            except TypeError:
                v.SetWidth(MM(VIA_D))
            v.SetNet(gnd)
            b.Add(v)
            added += 1
    pcbnew.SaveBoard(dst, b)
    print(f"GND pour on F.Cu and B.Cu, {len(corners)} coil keep-outs, {added} stitching vias -> {dst}")


def _stitch_vias(b):
    """GND vias with no GND track ending on them: the stitching vias."""
    ends = set()
    for t in b.GetTracks():
        if t.GetNetname() == "GND" and t.Type() == pcbnew.PCB_TRACE_T:
            for q in (t.GetStart(), t.GetEnd()):
                ends.add((q.x, q.y))
    return [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"
            and (t.GetPosition().x, t.GetPosition().y) not in ends]


def pourfill(path):
    """Fill the pours, drop stitching vias that don't land in the pour on both layers, refill, save."""
    b = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pours = [z for z in b.Zones() if z.GetZoneName() == POUR_NAME]
    dead = []
    for v in _stitch_vias(b):
        q = v.GetPosition()
        if not all(z.GetFilledPolysList(z.GetLayer()).Contains(q) for z in pours):
            dead.append(v)
    for v in dead:
        b.Remove(v)
    if dead:
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(path, b)
    for z in pours:
        f = z.GetFilledPolysList(z.GetLayer())
        print(f"{b.GetLayerName(z.GetLayer())}: {f.OutlineCount()} fill pieces")
    print(f"stitching vias kept {len(_stitch_vias(b))}, dropped {len(dead)}")


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build(*sys.argv[2:6])
    elif sys.argv[1] == "pour":
        pour(*sys.argv[2:4])
    elif sys.argv[1] == "pourfill":
        pourfill(sys.argv[2])
    else:
        finish(*sys.argv[2:5])
