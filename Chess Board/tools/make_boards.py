"""Generate the Chess Board KiCad projects: 4 tile PCBs + an assembled overview.

Run with KiCad 9's bundled python (see run_make_boards.ps1, which also points
fontconfig at ..\\..\\fonts so Roboto Mono doesn't need to be installed):

    python make_boards.py "<...>\\Chess\\Chess Board" [--force]

All silkscreen text is converted to filled polygons, so the boards look the
same on any machine and in the Gerbers, whether or not the font is installed.

Safety: a tile board that already contains footprints, tracks or zones (i.e.
real layout work) is NOT overwritten unless --force is given. Schematics are
only created when missing.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import paths
import board_notches as BN
import tile_netlist as TN     # LED slot positions (plain Python)
from kicad_common import (MM, LIB_NAME, FONT, FONT_BOLD, lib_paths, sub, inter, union,
                          Art, guide_text, outline, save, write_project)

ROOT = sys.argv[1]
FORCE = "--force" in sys.argv
COIL_LABELS = "--coil-labels" in sys.argv   # add only the coil names to the back silk of existing tiles
NOTCHES = "--notches" in sys.argv    # rewrite only the Edge.Cuts outline of existing tiles
SILK_ONLY = "--silk-strip" in sys.argv or "--silk-add" in sys.argv   # redraw only the front silkscreen of existing tiles, in 2 processes
# (and the back tile ID). TILE_BOARD=<path> points it at a copy of the tile instead of the tile itself.

# ---------------------------------------------------------------- geometry
SQ = 50.0            # square size: FIDE C.02's minimum (5-6 cm)
M = 24.0             # label / frame margin on the outer edges (slim border)
B = 8 * SQ           # playing area, 400 mm
TILE = 4 * SQ + M    # 224 mm per PCB
FULL = 2 * TILE      # 448 mm assembled
OFF = 20.0           # where the drawing sits on the KiCad page
EDGE = 0.3           # keep silkscreen this far from the board edge
CHAMFER = 10.0       # 45 deg chamfer on the assembled board's 4 outer corners only
                     # (tile corners that meet other tiles stay square)

RING_IN, RING_W = 4.0, 0.8           # inverted outline inside each square
# Octagon rims, opposite colour to their square, mimicking the coil keep-out
# planes (tools/nfc_keepouts.py: 36 mm, tools/nfc_top_keepouts.py: 42 mm across
# the flats, flats N/S/E/W). Apothem = coil radius 14.8 + half track 0.2 + gap.
OCT_APO = (14.8 + 0.2 + 3.0, 14.8 + 0.2 + 6.0)    # 18 (B.Cu), 21 (F.Cu)
OCT_W = 0.4                                        # rim line width (tile_netlist.RIM_W on tiles with LED slits)
OCT_LABEL_GAP = 1.0                                # clear space round the "a1" label
CAP_LABEL = 7.8                     # A-H / 01-08 cap height
CAP_SQ = 4.3                         # "a1" cap height
CAP_BACK = 3.5                       # back tile ID (was 5.0: at 5 mm it runs into the LEDs' caps at the a/b junctions)
# LED light slots (2026-11-28) were removed again the same day (user: no holes), and the
# square labels went back to the above. slot_cuts() only cuts the front silk while
# tile_netlist.LED_SLOTS is True.
SLOT_SILK_GAP = 0.3                  # front silk kept this far from the LED slots (light squares' solid fill)
CAP_COIL = 2.0                       # back: small square name in the middle of each coil

# Border layout, as distance outward from the playing area: heavy frame at 0,
# thin frame at FRAME2, ticks FRAME2..TICK_END, corner brackets at BRACKET,
# then one row of A-H / 01-08 labels (and the mounting holes) centred at ROW.
FRAME2, TICK_END = 4.0, 7.0
BRACKET, BRACKET_L = 9.5, 18.0
ROW = 14.5

# Coordinate label positions (global): file letters sit on these baselines,
# rank numbers are centred on these x values.
FILE_BASE = (M - ROW + CAP_LABEL / 2, M + B + ROW + CAP_LABEL / 2)
RANK_X = (M - ROW, M + B + ROW)

# Mounting holes: M4, 4.5 mm plated drill + 9 mm pad (project library
# lib/ChessBoard.pretty), 2 per outer edge of each tile (16 total). They sit
# in line with the A-H / 01-08 labels, between them, on the square boundaries
# a/b, c/d, e/f, g/h (ranks 1/2, 3/4, 5/6, 7/8): a uniform 100 mm pitch
# around the assembled board.
HOLE_LIB = lib_paths(ROOT)["pretty"]
HOLE_FP = "MountingHole_M4_4.5mm_Pad9mm"
OLD_HOLE_FPS = {"MountingHole:MountingHole_3.2mm_M3",           # earlier revisions
                "ChessBoard:MountingHole_M4_4.5mm_Pad6mm"}
HOLE_AT = (M + SQ, M + 3 * SQ, M + 5 * SQ, M + 7 * SQ)   # 74, 174, 274, 374

# (name, col, row)  col 0 = west, row 0 = north (KiCad Y points down)
TILES = [("A5-D8", 0, 0), ("E5-H8", 1, 0), ("A1-D4", 0, 1), ("E1-H4", 1, 1)]
FILES = "abcdefgh"


# ---------------------------------------------------------------- artwork
def octagon_rim(art, cx, cy, apo, w):
    """Octagon ring (flats N/S/E/W) of apothem apo, line width w, as a polygon set."""
    def octa(a):
        rv = a / math.cos(math.radians(22.5))
        ps = pcbnew.SHAPE_POLY_SET()
        ps.NewOutline()
        for k in range(8):
            t = math.radians(22.5 + 45 * k)
            p = art.P(cx + rv * math.cos(t), cy + rv * math.sin(t))
            ps.Append(p.x, p.y)
        return ps
    return sub(octa(apo + w / 2), octa(apo - w / 2))


def slot_cuts(art, x, y, name):
    """Stadiums (slot + SLOT_SILK_GAP) of the LED light slots of the square whose
    top-left corner is (x, y) (global), on tiles that have their LEDs (tile_netlist.LED_TILES).
    The corner at the board centre has none (J3 is there), as in place_leds.py."""
    ps = pcbnew.SHAPE_POLY_SET()
    if not TN.LED_SLOTS or name not in TN.LED_TILES:
        return ps
    cx, cy = x + SQ / 2, y + SQ / 2
    s2 = 0.5 ** 0.5
    for k, (sx, sy) in TN.LED_CORNERS.items():
        if abs(cx + sx * SQ / 2 - (M + 4 * SQ)) < 0.01 and abs(cy + sy * SQ / 2 - (M + 4 * SQ)) < 0.01:
            continue
        u = (sx * s2, sy * s2)
        v = (-u[1], u[0])
        h, rr = (TN.LED_SLOT_L - 1.6) / 2, 0.8 + SLOT_SILK_GAP
        for j in (-1, 1):
            off = j * (TN.LED_SLOT_G / 2 + TN.LED_SLOT_L / 2)
            mx, my = cx + u[0] * TN.LED_SD + v[0] * off, cy + u[1] * TN.LED_SD + v[1] * off
            one = pcbnew.SHAPE_POLY_SET()
            one.NewOutline()
            for e in (1, -1):                      # semicircle round each end of the core
                ex, ey = mx + e * h * v[0], my + e * h * v[1]
                for q in range(13):
                    a = math.radians(-90 + 15 * q)
                    dxv = e * (math.cos(a) * v[0] + math.sin(a) * u[0])
                    dyv = e * (math.cos(a) * v[1] + math.sin(a) * u[1])
                    pt = art.P(ex + rr * dxv, ey + rr * dyv)
                    one.Append(pt.x, pt.y)
            union(ps, one)
    return ps


def tile_art(art, c, r):
    """Front/back silkscreen for tile (c, r), in global coordinates."""
    name = next(n for n, cc, rr in TILES if (cc, rr) == (c, r))
    X0, Y0 = c * TILE + EDGE, r * TILE + EDGE
    X1, Y1 = (c + 1) * TILE - EDGE, (r + 1) * TILE - EDGE
    clip = lambda: art.rect(X0, Y0, X1, Y1)
    inside = lambda x, y: X0 <= x <= X1 and Y0 <= y <= Y1

    def seg(x1, y1, x2, y2, w):
        """Axis-aligned silk line, clipped to this tile (keeps EDGE + w/2)."""
        m = w / 2
        if y1 == y2:
            if not (Y0 <= y1 <= Y1):
                return
            x1, x2 = max(min(x1, x2), X0 + m), min(max(x1, x2), X1 - m)
        else:
            if not (X0 <= x1 <= X1):
                return
            y1, y2 = max(min(y1, y2), Y0 + m), min(max(y1, y2), Y1 - m)
        if (x1, y1) != (x2, y2) and x1 <= x2 and y1 <= y2:
            art.line(x1, y1, x2, y2, w)

    # --- squares ------------------------------------------------------------
    a, bnd = RING_IN - RING_W / 2, RING_IN + RING_W / 2
    for j in range(4 * r, 4 * r + 4):          # row, 0 = rank 8
        for i in range(4 * c, 4 * c + 4):      # column, 0 = file a
            x, y = M + i * SQ, M + j * SQ
            light = (i + j) % 2 == 0            # a8 light, a1 dark, h1 light
            ring = sub(art.rect(x + a, y + a, x + SQ - a, y + SQ - a),
                       art.rect(x + bnd, y + bnd, x + SQ - bnd, y + SQ - bnd))
            label = art.text_poly(FILES[i] + str(8 - j), x + 8, y + 13, CAP_SQ)
            # Octagon rims echoing the coil keep-out planes (B.Cu 36 mm, F.Cu 42 mm
            # across the flats), centred in the square; kept off the label.
            bb = label.BBox()
            lab_box = art.rect(bb.GetLeft() / 1e6 - art.dx - OCT_LABEL_GAP, bb.GetTop() / 1e6 - art.dy - OCT_LABEL_GAP,
                               bb.GetRight() / 1e6 - art.dx + OCT_LABEL_GAP, bb.GetBottom() / 1e6 - art.dy + OCT_LABEL_GAP)
            octs = pcbnew.SHAPE_POLY_SET()
            rim_w = TN.RIM_W if TN.LED_SLITS and name in TN.LED_TILES else OCT_W   # slit tiles: 0.8 mm rims
            for apo in OCT_APO:
                union(octs, octagon_rim(art, x + SQ / 2, y + SQ / 2, apo, rim_w))
            octs = sub(octs, lab_box)
            if light:   # solid silk with the ring, octagons and label knocked out
                sq = inter(art.rect(x, y, x + SQ, y + SQ), clip())
                art.fill(sub(sub(sub(sub(sq, ring), octs), label), slot_cuts(art, x, y, name)))
            else:       # bare black mask with white ring, octagons and label
                art.fill(union(union(ring, octs), label))

    # --- frames, ticks, brackets ---------------------------------------------
    for d, w in ((0, 1.5), (FRAME2, 0.4)):     # heavy frame + thin outer frame
        lo, hi = M - d, M + B + d
        seg(lo, lo, hi, lo, w); seg(lo, hi, hi, hi, w)
        seg(lo, lo, lo, hi, w); seg(hi, lo, hi, hi, w)
    for k in range(9):
        p = M + k * SQ
        t0, t1 = FRAME2, TICK_END
        for x1, y1, x2, y2 in ((p, M - t0, p, M - t1), (p, M + B + t0, p, M + B + t1),
                               (M - t0, p, M - t1, p), (M + B + t0, p, M + B + t1, p)):
            if inside(x1, y1) and inside(x2, y2):
                art.line(x1, y1, x2, y2, 0.6)
    L, g = BRACKET_L, BRACKET
    for cx, cy, sx, sy in ((M - g, M - g, 1, 1), (M + B + g, M - g, -1, 1),
                           (M - g, M + B + g, 1, -1), (M + B + g, M + B + g, -1, -1)):
        if inside(cx, cy):
            art.line(cx + sx * L, cy, cx, cy, 1.5)
            art.line(cx, cy, cx, cy + sy * L, 1.5)

    # --- coordinates ---------------------------------------------------------
    labels = pcbnew.SHAPE_POLY_SET()
    for i in range(8):
        cpos = M + i * SQ + SQ / 2
        for y in FILE_BASE:
            if inside(cpos, y):
                union(labels, art.text_poly(FILES[i].upper(), cpos, y, CAP_LABEL,
                                            FONT_BOLD, "center"))
        for x in RANK_X:
            if inside(x, cpos):
                union(labels, art.text_poly(f"{8 - i:02d}", x, cpos, CAP_LABEL,
                                            FONT_BOLD, "center", "mid"))
    art.fill(labels)


def mounting_holes(art, c, r):
    """2 holes on each outer edge of tile (c, r), centred on the label rows."""
    file_row_y = FILE_BASE[r] - CAP_LABEL / 2      # vertical centre of A-H
    along_x = [p for p in HOLE_AT if c * TILE < p < (c + 1) * TILE]
    along_y = [p for p in HOLE_AT if r * TILE < p < (r + 1) * TILE]
    pts = [(x, file_row_y) for x in along_x] + [(RANK_X[c], y) for y in along_y]
    for x, y in pts:
        fp = pcbnew.FootprintLoad(HOLE_LIB, HOLE_FP)
        fp.SetFPID(pcbnew.LIB_ID(LIB_NAME, HOLE_FP))
        n = len([f for f in art.b.GetFootprints() if f.GetReference().startswith("H")]) + 1
        fp.SetReference(f"H{n}")
        fp.Reference().SetVisible(False)   # nothing printed next to the hole
        fp.SetBoardOnly(True)              # no schematic symbol needed
        fp.SetPosition(art.P(x, y))
        art.b.Add(fp)


def is_generated(fp):
    ids = OLD_HOLE_FPS | {f"{LIB_NAME}:{HOLE_FP}"}
    return fp.GetFPIDAsString() in ids and fp.GetReference()[:1] == "H"


def coil_labels(art, c, r):
    """Back silkscreen: the square's name, small, in the middle of its coil (the
    coil is centred in the square). Mirrored, upright with rank 8 at the top."""
    for j in range(4 * r, 4 * r + 4):
        for i in range(4 * c, 4 * c + 4):
            ps = art.text_poly(FILES[i] + str(8 - j), M + i * SQ + SQ / 2, M + j * SQ + SQ / 2, CAP_COIL,
                               FONT, "center", "mid", layer=pcbnew.B_SilkS, mirror=True)
            art.fill(ps, pcbnew.B_SilkS)


def back_art(art, c, r, name):
    coil_labels(art, c, r)
    tile_id(art, c, r, name)


def tile_id_street(c):
    """global x of the street the back tile ID runs along"""
    return M + SQ if c == 0 else M + 7 * SQ


ID_ROW = M - ROW      # back tile ID row: 9.5 mm in from the outer edge, in line with the front's
                      # A-H / 01-08 and the mounting holes
ID_ROW_V = 17.5       # the file-side (vertical) pieces sit further in (user, 2026-12-05: "move the text
                      # inward a bit ... only the ones too close to the edge", marked at ~17.4 mm on the
                      # file edge; "they can land on tracks a bit"): >= 3.4 mm from every bottom pad,
                      # courtyard and via, over the +5V runs on the east-edge tiles


def tile_id_pieces(c, r, name):
    """Back tile ID in the border (user, 2026-12-05: "distribute the bottom silk screen tile label on
    the edges of the board rather than inside"). Five pieces in the label row of the tile's two outer
    edges, each centred in a gap between the outer corner, a mounting hole, a part and the tile join.
    s = distance along the edge from the tile's outer corner (board mm), so the layout mirrors about the
    board's middle lines. Rank-side edge (N/S): CHESS BOARD in the corner gap, TILE <name> in the join
    gap. File-side edge (E/W): 224 x 224 MM in the corner gap, SQ 50 MM between the corner-side hole and
    the notch, REV A between the join-side hole and the join, at the same s as TILE (gaps measured on
    the routed tiles, clear of every bottom pad, courtyard and via; bottom tracks may run under the
    text). The file-side pieces sit ID_ROW_V in from the edge, the rank-side ones ID_ROW. The master
    tile's west edge holds the ESP32, USB-C and speaker, so there SQ 50 MM moves to the south edge,
    224 x 224 MM to beside the amp's old spot (the speaker box covers the corner gap) and
    REV A sits below the ESP32.
    Returns (text, x, y, vertical) in global mm."""
    hor = [("CHESS BOARD", 35.0), (f"TILE {name}", 201.25)]
    ver = [(f"{TILE:.0f} x {TILE:.0f} MM", 35.0), (f"SQ {SQ:.0f} MM", 96.5), ("REV A", 201.25)]
    if name == "A1-D4":
        hor.append((f"SQ {SQ:.0f} MM", 124.0))       # centred between the two south holes, over the notch (user)
        ver = [(f"{TILE:.0f} x {TILE:.0f} MM", 154.0), ("REV A", 89.4)]     # the speaker box sits in the corner gap
    alx = (lambda s: s) if c == 0 else (lambda s: FULL - s)       # along x, from the outer corner
    aly = (lambda s: s) if r == 0 else (lambda s: FULL - s)       # along y
    row_y = ID_ROW if r == 0 else FULL - ID_ROW
    row_x = ID_ROW_V if c == 0 else FULL - ID_ROW_V
    return ([(t, alx(s), row_y, False) for t, s in hor] +
            [(t, row_x, aly(s), True) for t, s in ver])


def tile_id(art, c, r, name):
    # Was two lines turned 90 deg into the street between the two outermost
    # files (a/b or g/h) until 2026-12-05; now in the border (tile_id_pieces).
    for txt, x, y, vertical in tile_id_pieces(c, r, name):
        ps = art.text_poly(txt, x, y, CAP_BACK, FONT, "center", "mid", layer=pcbnew.B_SilkS, mirror=True)
        if vertical:                  # same turn as the old street ID: reads top to bottom from below
            ps.Rotate(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), art.P(x, y))
        art.fill(ps, pcbnew.B_SilkS)


def tile_outline_pts(x0, y0, x1, y1, corners, gx=0.0, gy=0.0):
    """Outline points of a tile (or the whole board): chamfered corners plus the
    border notches of board_notches.json (see board_notches.py)."""
    return BN.outline_points(x0, y0, x1, y1, corners, CHAMFER, BN.load(), gx, gy, FULL)


def chamfered_outline(b, x0, y0, x1, y1, corners, w=0.1, gx=0.0, gy=0.0):
    """Edge.Cuts outline: 45 deg chamfers on the named corners ('tl', 'tr', 'br',
    'bl') and the border notches, drawn clockwise as line segments."""
    pts = tile_outline_pts(x0, y0, x1, y1, corners, gx, gy)
    art = Art(b, 0, 0)
    for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
        art.line(xa, ya, xb, yb, w, pcbnew.Edge_Cuts)


def outer_corner(c, r):
    return ("t" if r == 0 else "b") + ("l" if c == 0 else "r")


def has_layout(path):
    if not os.path.exists(path):
        return False
    old = pcbnew.LoadBoard(path)
    fps = [f for f in old.GetFootprints() if not is_generated(f)]
    return len(fps) or len(old.GetTracks()) or len(old.Zones())


# ---------------------------------------------------------------- tiles
if os.environ.get("TILE_BOARD") and not os.environ.get("TILE_ONLY"):
    sys.exit("TILE_BOARD needs TILE_ONLY (one tile per copy)")
for name, c, r in TILES:
    gx, gy = c * TILE, r * TILE
    dx, dy = OFF - gx, OFF - gy               # global -> this board
    proj = f"Tile {name}"
    pdir = os.path.join(paths.TILES, proj)
    os.makedirs(pdir, exist_ok=True)
    path = os.path.join(pdir, proj + ".kicad_pcb")
    if SILK_ONLY and os.environ.get("TILE_BOARD"):       # work on a copy of the tile
        path = os.environ["TILE_BOARD"]
        pdir = os.path.dirname(path)
    if os.environ.get("TILE_ONLY") and os.environ["TILE_ONLY"] != name:
        continue
    if NOTCHES:
        # The tile is the user's routed board: change only its outline. The old
        # Edge.Cuts segments are re-used (moved), extra ones added; nothing is removed.
        if os.path.exists(os.path.join(pdir, "~" + proj + ".kicad_pcb.lck")):
            print(f"SKIP {proj}: open in KiCad"); continue
        import shutil, time
        shutil.copy(path, os.path.join(pdir, f"{proj}.before-notches-{time.strftime('%Y%m%d-%H%M%S')}.kicad_pcb"))
        b = pcbnew.LoadBoard(path)
        pts = tile_outline_pts(OFF, OFF, OFF + TILE, OFF + TILE, {outer_corner(c, r)}, gx, gy)
        segs = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
        art = Art(b, 0, 0)
        pairs = list(zip(pts, pts[1:] + pts[:1]))
        for (pa, pb), sh in zip(pairs, segs):
            sh.SetStart(art.P(*pa)); sh.SetEnd(art.P(*pb))
        for pa, pb in pairs[len(segs):]:
            art.line(pa[0], pa[1], pb[0], pb[1], 0.1, pcbnew.Edge_Cuts)
        pcbnew.SaveBoard(path, b)
        b = pcbnew.LoadBoard(path)          # refill the pours against the new edge, on a fresh load
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        pcbnew.SaveBoard(path, b)
        print("outline notched", proj, f"({len(pairs)} segments, was {len(segs)})")
        continue
    if COIL_LABELS:
        # The tile is the user's routed board: only add the coil names to the back silk.
        if os.path.exists(os.path.join(pdir, "~" + proj + ".kicad_pcb.lck")):
            print(f"SKIP {proj}: open in KiCad"); continue
        import shutil, time
        b = pcbnew.LoadBoard(path)
        art = Art(b, dx, dy)
        centres = [art.P(M + i * SQ + SQ / 2, M + j * SQ + SQ / 2)
                   for j in range(4 * r, 4 * r + 4) for i in range(4 * c, 4 * c + 4)]
        if any(d.GetLayer() == pcbnew.B_SilkS and d.GetBoundingBox().Contains(p)
               or d.GetLayer() == pcbnew.B_SilkS and abs(d.GetBoundingBox().Centre().x - p.x) < MM(3)
               and abs(d.GetBoundingBox().Centre().y - p.y) < MM(3)
               for d in b.GetDrawings() for p in centres):
            print(f"SKIP {proj}: back silk already at a coil centre"); continue
        shutil.copy(path, os.path.join(pdir, f"{proj}.before-coillabels-{time.strftime('%Y%m%d-%H%M%S')}.kicad_pcb"))
        coil_labels(art, c, r)
        pcbnew.SaveBoard(path, b)
        print("coil labels added", proj)
        continue
    if SILK_ONLY:
        # The tile is the user's routed board: replace only its front silkscreen
        # drawings (all generated). Back up first; KiCad must not have it open.
        if os.path.exists(os.path.join(pdir, "~" + proj + ".kicad_pcb.lck")):
            print(f"SKIP {proj}: open in KiCad"); continue
        if "--silk-strip" in sys.argv:      # pass 1: back up, drop the front silk (removing breaks the process)
            import shutil, time
            shutil.copy(path, os.path.join(pdir, f"{proj}.before-octsilk-{time.strftime('%Y%m%d-%H%M%S')}.kicad_pcb"))
            b = pcbnew.LoadBoard(path)
            sx = tile_id_street(c) + dx                   # back tile ID: redrawn too
            def in_border(bb):                            # centre outside the playing area (global mm)
                gx_, gy_ = bb.Centre().x / 1e6 - dx, bb.Centre().y / 1e6 - dy
                return not (M < gx_ < M + B and M < gy_ < M + B)
            for d in list(b.GetDrawings()):
                bb = d.GetBoundingBox()
                old_street = (abs(bb.Centre().x / 1e6 - sx) < 9 and bb.GetWidth() < MM(12) and bb.GetHeight() < MM(12)
                              and all(abs(bb.Centre().x / 1e6 - (M + i * SQ + SQ / 2 + dx)) > 5 for i in range(8)))
                if d.GetLayer() == pcbnew.F_SilkS or (d.GetLayer() == pcbnew.B_SilkS and (old_street or in_border(bb))):
                    b.Remove(d)
            pcbnew.SaveBoard(path, b)
            print("silk stripped", proj)
            continue
        b = pcbnew.LoadBoard(path)         # pass 2: draw the new front silk
        tile_art(Art(b, dx, dy), c, r)
        tile_id(Art(b, dx, dy), c, r, name)
        pcbnew.SaveBoard(path, b)
        print("silk redrawn", proj)
        continue
    if has_layout(path) and not FORCE:
        print(f"SKIP {proj}: board has footprints/tracks/zones (use --force)")
        continue

    b = pcbnew.BOARD()
    chamfered_outline(b, OFF, OFF, OFF + TILE, OFF + TILE, {outer_corner(c, r)}, gx=gx, gy=gy)
    guide = Art(b, 0, 0)
    for k in range(9):                        # square grid guide (not printed)
        p = M + k * SQ
        if gx <= p <= gx + TILE:
            guide.line(p + dx, max(gy, M) + dy, p + dx, min(gy + TILE, M + B) + dy,
                       0.1, pcbnew.Dwgs_User)
        if gy <= p <= gy + TILE:
            guide.line(max(gx, M) + dx, p + dy, min(gx + TILE, M + B) + dx, p + dy,
                       0.1, pcbnew.Dwgs_User)
    guide_text(b, OFF + TILE / 2, OFF - 8,
               f"TILE {name}  -  {TILE:.0f} x {TILE:.0f} mm  -  squares {SQ:.0f} mm", 4)
    art = Art(b, dx, dy)
    tile_art(art, c, r)
    back_art(art, c, r, name)
    mounting_holes(art, c, r)

    ds = b.GetDesignSettings()
    ds.SetAuxOrigin(pcbnew.VECTOR2I(MM(OFF), MM(OFF + TILE)))
    ds.SetGridOrigin(pcbnew.VECTOR2I(MM(OFF), MM(OFF)))
    save(b, path, "A3")
    write_project(ROOT, pdir, proj)
    print("wrote", proj)

# ---------------------------------------------------------------- overview
# Whole board for previewing (3D viewer). NOT for fabrication: order the tiles.
b = pcbnew.BOARD()
chamfered_outline(b, OFF, OFF, OFF + FULL, OFF + FULL, {"tl", "tr", "br", "bl"})
art = Art(b, OFF, OFF)
for name, c, r in TILES:
    x, y = OFF + c * TILE, OFF + r * TILE
    outline(b, x, y, x + TILE, y + TILE, pcbnew.Cmts_User, 0.5)
    tile_art(art, c, r)
    mounting_holes(art, c, r)
guide_text(b, OFF + FULL / 2, OFF - 10,
           f"ASSEMBLY OVERVIEW - {FULL:.0f} x {FULL:.0f} mm - preview only, "
           f"fabricate the 4 tiles in tiles/", 6)
save(b, os.path.join(paths.OVERVIEW, "Chess Board.kicad_pcb"), "A2")
write_project(ROOT, paths.OVERVIEW, "Chess Board")
print("wrote overview")
