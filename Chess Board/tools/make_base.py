"""Generate the 3D-printed test base for the chess board (STEP + STL).

Variant "carved-wood": a classic cabinet-style plinth that frames the 4 PCB
tiles. Run with FreeCAD 0.21's bundled python (see run_make_base.ps1):

    python make_base.py "<...>\\Chess\\Chess Board"

Coordinates: board millimetres, X east, Y north, Z up. The assembled PCB
outline is 0..448 in X and Y (a1 corner at the origin), with the 10 mm corner
chamfers. Z = 0 is the table; the PCBs rest on a ledge at Z = BOARD_Z.

The base stands on a solid flat floor, FLOOR_H thick, with a concave fillet up the walls
(user, 2026-12-19). It holds the square posts and, at the board's centre, the post for the
link post PCB (link_post_fixture.py). 4 pieces in all; the centre post is split between them.

The base is cut into 4 corners (quadrants), one under each PCB tile, on the
board's two centre lines (through the middle of each frame side).
Each fits a Bambu Lab P1P (256 mm cube). They're held together by press-fit
magnets in the seam faces, frame and floor (no jigsaw tabs since 2026-12-21).
"""
import math, os, sys, json
sys.path.append(r"C:\Program Files\FreeCAD 0.21\bin")
import FreeCAD, Part, Mesh, MeshPart          # noqa: E402
V = FreeCAD.Vector

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VARIANT = "carved-wood-PLA"     # PLA print version; a CNC version will differ
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths                    # noqa: E402
OUT = paths.CAD_BOARD           # CAD/Board (was base/carved-wood-PLA until 2026-11-22)

# ----------------------------------------------------------------- board facts
FULL = 448.0          # assembled PCB, mm (matches make_boards.py)
CH = 10.0             # PCB corner chamfer
C = FULL / 2          # board centre / tile join line
PCB_T = 1.6
# M4 mounting holes, board coordinates (make_boards.py HOLE_AT + label rows)
HOLE_AT = (74.0, 174.0, 274.0, 374.0)
HOLE_IN = 9.5         # hole centre inside the board edge (make_boards.py M - ROW)
HOLES = ([(x, FULL - HOLE_IN) for x in HOLE_AT] + [(x, HOLE_IN) for x in HOLE_AT] +
         [(HOLE_IN, y) for y in HOLE_AT] + [(FULL - HOLE_IN, y) for y in HOLE_AT])

# ----------------------------------------------------------------- base design
BED = 256.0           # P1P build plate
CLEAR = 0.5           # gap between PCB edge and pocket wall
BOARD_Z = 52.0        # underside of the PCBs (electronics space below)
TOP_Z = 56.0          # top of the rim (2.4 mm proud of the PCB face)
WALL_IN = -8.0        # inner face of the frame, as offset from PCB edge (ledge = 8.5 mm)
FOOT_D = 19.0         # outermost offset (feet / plinth)
# M4 heat-set insert: ruthex M4 x 8.1 (D1 6.3 knurl, D2 5.5 smallest OD, L 8.1).
# User rule: hole = smallest OD + 0.25 mm, so the insert melts into the PLA.
INSERT_MIN_OD, INSERT_L = 5.5, 8.1
INSERT_D = INSERT_MIN_OD + 0.25               # 5.75
INSERT_DEPTH = INSERT_L + 1.4                 # room for displaced plastic below the insert
PIL_R = 8.0                       # pilaster under each mounting hole (5.1 mm wall round the insert)

ogee_t = 2 * math.atan(0.4)       # 43.6 deg: max overhang of the under-cap ogee
ogee_r = 5 / math.sin(ogee_t)


def arc_pts(cx, cz, r, a0, a1):
    am = (a0 + a1) / 2
    return [(cx + r * math.cos(a), cz + r * math.sin(a)) for a in (a0, am, a1)]


# Frame cross-section, (d, z): d = distance outward from the PCB edge.
# Printed upright with no supports: going up, the outer face only steps
# outward along the 43.6 deg ogee under the cap.
PROFILE = [
    ("L", (WALL_IN, 0)), ("L", (FOOT_D - 1, 0)), ("L", (FOOT_D, 1)),   # anti elephant-foot chamfer
    ("L", (FOOT_D, 14)),                                                # bracket-foot band
    ("A", arc_pts(16, 14, 3, 0, math.pi / 2)),                          # base ovolo
    ("L", (16, 18)),
    ("A", arc_pts(16, 21, 3, -math.pi / 2, -math.pi)),                  # cove
    ("L", (13, 39)),                                                    # frieze
    ("A", arc_pts(13 + ogee_r, 39, ogee_r, math.pi, math.pi - ogee_t)), # cyma recta under the cap
    ("A", arc_pts(17 - ogee_r, 49, ogee_r, -ogee_t, 0)),
    ("L", (17, 53.5)),                                                  # cap edge
    ("A", arc_pts(14.5, 53.5, 2.5, 0, math.pi / 2)),                    # cap roundover
    ("L", (10.2, TOP_Z)), ("L", (9.6, TOP_Z - 0.6)), ("L", (9.0, TOP_Z)),   # scribed line in the rim
    ("L", (CLEAR + 0.6, TOP_Z)), ("L", (CLEAR, TOP_Z - 0.6)),           # pocket lead-in
    ("L", (CLEAR, BOARD_Z)), ("L", (WALL_IN, BOARD_Z)),                 # pocket wall + ledge
]
FRIEZE_D = 13.0

# ----------------------------------------------------------------- helpers
POLY = [(CH, 0), (FULL - CH, 0), (FULL, CH), (FULL, FULL - CH),
        (FULL - CH, FULL), (CH, FULL), (0, FULL - CH), (0, CH)]      # CCW


def unit(x, y):
    l = math.hypot(x, y)
    return x / l, y / l


def edge_normals():
    out = []
    for i in range(len(POLY)):
        (x0, y0), (x1, y1) = POLY[i], POLY[(i + 1) % len(POLY)]
        tx, ty = unit(x1 - x0, y1 - y0)
        out.append(((tx, ty), (ty, -tx)))
    return out


def offset_vertex(i, d):
    """Vertex i of POLY moved outward by d with a mitred join."""
    ns = edge_normals()
    (_, n1), (_, n2) = ns[i - 1], ns[i]
    k = 1 + n1[0] * n2[0] + n1[1] * n2[1]
    x, y = POLY[i]
    return x + d * (n1[0] + n2[0]) / k, y + d * (n1[1] + n2[1]) / k


def wire_from_profile(prof, to3d):
    edges, cur = [], None
    for kind, data in prof:
        if kind == "L":
            p = data
            if cur is not None and math.dist(cur, p) > 1e-6:
                edges.append(Part.LineSegment(to3d(*cur), to3d(*p)).toShape())
            cur = p
        else:
            a, m, b = data
            if cur is not None and math.dist(cur, a) > 1e-6:
                edges.append(Part.LineSegment(to3d(*cur), to3d(*a)).toShape())
            edges.append(Part.Arc(to3d(*a), to3d(*m), to3d(*b)).toShape())
            cur = b
    first = prof[0][1] if prof[0][0] == "L" else prof[0][1][0]
    edges.append(Part.LineSegment(to3d(*cur), to3d(*first)).toShape())
    return Part.Wire(Part.__sortEdges__(edges))


def prism(pts2d, z0, z1):
    w = Part.makePolygon([V(x, y, z0) for x, y in pts2d] + [V(pts2d[0][0], pts2d[0][1], z0)])
    return Part.Face(w).extrude(V(0, 0, z1 - z0))


def rot_about_centre(shape, k):
    s = shape.copy()
    s.rotate(V(C, C, 0), V(0, 0, 1), 90 * k)
    return s


def fuse_all(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out.fuse(s)
    return out.removeSplitter()


# ----------------------------------------------------------------- frame
def frame():
    parts = []
    ns = edge_normals()
    for i in range(len(POLY)):
        (tx, ty), (nx, ny) = ns[i]
        ax, ay = POLY[i]
        bx, by = POLY[(i + 1) % len(POLY)]
        L = math.hypot(bx - ax, by - ay)
        ext = 40.0
        sx, sy = ax - tx * ext, ay - ty * ext
        to3d = lambda d, z: V(sx + nx * d, sy + ny * d, z)
        sweep = Part.Face(wire_from_profile(PROFILE, to3d)).extrude(V(tx * (L + 2 * ext), ty * (L + 2 * ext), 0))
        j = (i + 1) % len(POLY)
        quad = [offset_vertex(i, WALL_IN - 4), offset_vertex(j, WALL_IN - 4),
                offset_vertex(j, FOOT_D + 4), offset_vertex(i, FOOT_D + 4)]
        parts.append(sweep.common(prism(quad, -1, TOP_Z + 1)))
    return fuse_all(parts)


def pilasters():
    out = []
    for hx, hy in HOLES:
        # direction from the nearest board edge to the hole
        if hy < 40:   ex, ey, wall = (0, 1), None, (hx, -WALL_IN)
        elif hy > FULL - 40: ex, ey, wall = (0, -1), None, (hx, FULL + WALL_IN)
        elif hx < 40: ex, ey, wall = (1, 0), None, (-WALL_IN, hy)
        else:         ex, ey, wall = (-1, 0), None, (FULL + WALL_IN, hy)
        px, py = -ex[1], ex[0]
        w0x, w0y = wall[0] - ex[0] * 1, wall[1] - ex[1] * 1
        quad = [(w0x + px * PIL_R, w0y + py * PIL_R), (hx + px * PIL_R, hy + py * PIL_R),
                (hx - px * PIL_R, hy - py * PIL_R), (w0x - px * PIL_R, w0y - py * PIL_R)]
        out.append(prism(quad, 0, BOARD_Z).fuse(Part.makeCylinder(PIL_R, BOARD_Z, V(hx, hy, 0))))
    return out


# ----------------------------------------------------------------- rim follows the notches
# The PCBs have 7 cut-outs in their border (tools/board_notches.json: 45 deg walls, 44 mm wide
# at the edge, 5.3 mm deep). The rim steps into each one, CLEAR (0.5 mm) off the PCB like the
# rest of the pocket wall, with the same 0.6 mm lead-in at the top (user, 2026-12-29: "make sure
# the board base cad rim matches the shape of the PCBs").
NOTCHES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "board_notches.json")))


def notch_fillers():
    out = []
    for n in NOTCHES:
        c, hw, d = n["centre"], n["width"] / 2, n["depth"]
        ext = 3.0                                    # run back into the rim
        uv = [(c - hw - ext, -ext), (c + hw + ext, -ext), (c + hw - d, d), (c - hw + d, d)]
        to_xy = {"S": lambda u, v: (u, v), "N": lambda u, v: (u, FULL - v),
                 "W": lambda u, v: (v, u), "E": lambda u, v: (FULL - v, u)}[n["edge"]]

        def wire(off, z):
            pts = [to_xy(u, v) for u, v in uv]
            w = Part.makePolygon([V(x, y, z) for x, y in pts] + [V(pts[0][0], pts[0][1], z)])
            return w.makeOffset2D(-off, 2)
        body = Part.Face(wire(CLEAR, BOARD_Z)).extrude(V(0, 0, TOP_Z - 0.6 - BOARD_Z))
        lead = Part.makeLoft([wire(CLEAR, TOP_Z - 0.6), wire(CLEAR + 0.6, TOP_Z)], True, True)
        out.append(body.fuse(lead))
    return out


# ----------------------------------------------------------------- carving
def tapered_cut(outline2d, d_face, depth, kind="poly"):
    """Sunken carving on the south face (outward = -Y), 45 deg bevelled walls.
    outline2d: closed list of (s, z) along X / up, or a profile list for arcs."""
    def wire_at(y, prof):
        return wire_from_profile(prof, lambda s, z: V(s, y, z))
    prof = outline2d if kind == "prof" else [("L", p) for p in outline2d]
    w_out = wire_at(-(d_face + 1.0), prof)
    w_in = w_out.makeOffset2D(-(depth + 1.0), 2)          # 45 deg: shrink = depth
    w_in.translate(V(0, depth + 1.0, 0))
    return Part.makeLoft([w_out, w_in], True, True)


# Sound slits (user, 2026-12-18: "cut holes in the side of the frame where theres already
# some ribbing ... to let sound out easier, don't make them obvious just slits like on the
# board"). Every frieze flute has a thin vertical slit along its bottom. The wall is
# 17.5 mm thick there, so behind a 3 mm skin each slit opens into a wider channel to the
# inside, with a 45 deg gable roof (no supports). Flutes in front of a pilaster can't go
# straight in: a gallery inside the wall links them to the channels either side.
SLIT_W = 1.2                                  # 3 lines of a 0.4 nozzle: thin, but won't fuse shut
SLIT_Z = (26.2, 33.8)
SLIT_SKIN = 3.0                               # wall left behind the flute bottom
DUCT_W, DUCT_Z0, DUCT_Z1 = 4.5, 25.5, 34.0    # channel width, floor, start of the gable roof
DUCT_IN = WALL_IN - 4.0                       # runs out past the wall fillet above the floor beams
GALLERY_D = (0.5, 5.0)                        # offsets of the gallery behind the pilasters


def gable(a0, a1, z0, z1, to3d, sweep):
    """Upright slot a0..a1 wide, vertical to z1, then a 45 deg pointed roof."""
    pts = [(a0, z0), (a1, z0), (a1, z1), ((a0 + a1) / 2, z1 + (a1 - a0) / 2), (a0, z1), (a0, z0)]
    return Part.Face(Part.makePolygon([to3d(a, z) for a, z in pts])).extrude(sweep)


def sound_slits(xs, flute_d):
    """South-side slits for the flutes at xs, whose bottoms are at offset flute_d."""
    out, skin_d, r = [], flute_d - SLIT_SKIN, SLIT_W / 2
    blocked = [x for x in xs if any(hy < 40 and abs(x - hx) < PIL_R for hx, hy in HOLES)]
    for x in xs:
        y0, L = -(FRIEZE_D + 1), FRIEZE_D + 1 - skin_d + 0.5
        slit = Part.makeBox(SLIT_W, L, SLIT_Z[1] - SLIT_Z[0] - 2 * r, V(x - r, y0, SLIT_Z[0] + r))
        out.append(slit.fuse([Part.makeCylinder(r, L, V(x, y0, z), V(0, 1, 0))
                              for z in (SLIT_Z[0] + r, SLIT_Z[1] - r)]))
        d_in = GALLERY_D[0] if x in blocked else DUCT_IN
        out.append(gable(x - DUCT_W / 2, x + DUCT_W / 2, DUCT_Z0, DUCT_Z1,
                         lambda a, z: V(a, -skin_d, z), V(0, skin_d - d_in, 0)))
    if blocked:
        x0 = max(x for x in xs if x < min(blocked))
        x1 = min(x for x in xs if x > max(blocked))
        out.append(gable(-GALLERY_D[1], -GALLERY_D[0], DUCT_Z0, DUCT_Z1,
                         lambda a, z: V(x0, a, z), V(x1 - x0, 0, 0)))
    return out


def south_carvings():
    cuts = []
    # Sunken panels in the frieze, two per side, mirrored about the centre
    z0, z1 = 23.5, 36.5
    pd = 2.0
    for s0, s1 in ((55.0, C - 59.0), (C + 59.0, FULL - 55.0)):
        cuts.append(tapered_cut([(s0, z0), (s1, z0), (s1, z1), (s0, z1)], FRIEZE_D, pd))
        # fluted frieze: a row of carved vertical flutes in the panel floor
        r, fdepth, pitch = 2.2, 1.5, 7.5
        y = -(FRIEZE_D - pd + r - fdepth)
        za, zb = z0 + pd + 2.3, z1 - pd - 2.3
        n = int((s1 - s0 - 2 * pd - 8) // pitch) + 1
        first = (s0 + s1) / 2 - (n - 1) * pitch / 2
        for k in range(n):
            x = first + k * pitch
            f = Part.makeCylinder(r, zb - za, V(x, y, za))
            f = f.fuse([Part.makeSphere(r, V(x, y, za)), Part.makeSphere(r, V(x, y, zb))])
            cuts.append(f)
        cuts += sound_slits([first + k * pitch for k in range(n)], FRIEZE_D - pd - fdepth)
    # Lozenge medallion on the centre piece
    zc = (z0 + z1) / 2
    cuts.append(tapered_cut([(C - 14, zc), (C, zc - 7.5), (C + 14, zc), (C, zc + 7.5)], FRIEZE_D, pd))
    # Bracket-foot aprons: feet at the corners and in the middle of each side
    for a1, a2 in ((72.0, C - 56.0), (C + 56.0, FULL - 72.0)):
        # bracket: vertical 3 mm, then a quarter round up to the apron line
        r = 9.0
        prof = [("L", (a1, -8)), ("L", (a1, 3)),
                ("A", arc_pts(a1 + r, 3, r, math.pi, math.pi / 2)),
                ("L", (a2 - r, 3 + r)),
                ("A", arc_pts(a2 - r, 3, r, math.pi / 2, 0)),
                ("L", (a2, -8))]
        cuts.append(tapered_cut(prof, FOOT_D, 6.0, "prof"))
    return cuts


# Finger opening (user, 2026-12-19: "a tab on one of the bases (not all 4) such that a human
# can stick a finger through and lift a PCBA, once one is lifted the others are easy", then
# "located considering a geometrical aesthetic"). One opening through the rim and ledge,
# open at the top, centred on the NE corner's chamfer (tile E5-H8, square h8), on the
# board's diagonal. It has 45 deg walls like the octagons, a floor as wide as the PCB's
# chamfer (14.1 mm), and the corner's carved flute runs up into it. Lifting E5-H8 by that
# corner also breaks its +5V contact before the ground contact next to it.
FINGER_W, FINGER_Z = 24.0, 34.5
FINGER_LEAD = 2.0                             # 45 deg lead-in at the rim's top edge


def finger_opening():
    hw, bev, zt, c = FINGER_W / 2, (FINGER_W - CH * math.sqrt(2)) / 2, TOP_Z - FINGER_LEAD, FINGER_LEAD + 2
    k = math.sqrt(0.5)
    at = lambda a, z: V(CH / 2 + a * k - 30 * k, CH / 2 - a * k - 30 * k, z)      # 30 mm outside the SW chamfer
    prof = [(-hw - c, zt + c), (-hw, zt), (-hw, FINGER_Z + bev), (-hw + bev, FINGER_Z),
            (hw - bev, FINGER_Z), (hw, FINGER_Z + bev), (hw, zt), (hw + c, zt + c)]
    pts = [at(a, z) for a, z in prof]
    sw = Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(55 * k, 55 * k, 0))
    return rot_about_centre(sw, 2)


def corner_flutes():
    """Vertical flute on the frieze of each chamfered corner."""
    out = []
    n = unit(-1, -1)
    mx, my = CH / 2, CH / 2
    r, depth = 4.0, 3.0
    ax, ay = mx + n[0] * (FRIEZE_D + r - depth), my + n[1] * (FRIEZE_D + r - depth)
    za, zb = 25.5, 34.5
    flute = Part.makeCylinder(r, zb - za, V(ax, ay, za))
    flute = flute.fuse(Part.makeSphere(r, V(ax, ay, za))).fuse(Part.makeSphere(r, V(ax, ay, zb)))
    for k in range(4):
        out.append(rot_about_centre(flute, k))
    return out


# ----------------------------------------------------------------- joinery
# Seams: 2 press-fit magnet pairs in each frame seam (magnet_holes), more in the floor.
# Magnet: DIYMAG 6 x 3 mm N-grade neodymium disc (Amazon B07KZQGWNN).
# User rule: hole 0.1 mm under the stated diameter so it presses in without glue.
MAG_D, MAG_T = 6.0, 3.0
MAG_HOLE_D = MAG_D - 0.1                            # 5.9
MAG_HOLE_DEPTH = MAG_T + 0.2                        # magnet sits 0.2 mm below the seam face


def seams():
    """(x, y, into, owner, receiver, kind) of the 4 frame seams; magnet_holes() puts 2 magnet
    pairs in each. `into` is the seam's crossing direction (owner/receiver: the old tab's)."""
    s = []
    for x, y, into, owner, recv in (
            (C, -3.0, (1, 0), "quad_SW", "quad_SE"),          # south seam
            (C, FULL + 3.0, (1, 0), "quad_NW", "quad_NE"),    # north seam
            (-3.0, C, (0, 1), "quad_SW", "quad_NW"),          # west seam
            (FULL + 3.0, C, (0, 1), "quad_SE", "quad_NE")):   # east seam
        s.append((x, y, into, owner, recv, "frame"))
    return s


# Solid floor (user, 2026-12-19: "make the bases solid on the ground for now (dont optimize
# for least material use, give them a flat-filled floor)"). Replaces the floor beams and
# rails. The walls rise from it with the beams' old R 16 concave fillet, now all round.
FLOOR_H = 8.0
WALL_FILLET_R = 16.0
# The corners' floors (and the quarters of the centre post) stand this far back from each
# seam, so the frame faces with the magnets are what touches.
SEAM_BACK = 0.2
# No jigsaw tabs any more (user, 2026-12-21: "remove the puzzle piece connections, make them
# stick by using magnets instead"). Besides the 16 in the frame, the floor seams get magnet
# pairs at these distances from the board centre (each on a junction line between square
# posts, clear of them), centred in the 8 mm floor. The 0.2 mm SEAM_BACK leaves each floor
# magnet flush with its backed-off face, 0.4 mm from its partner.
FLOOR_MAGS = (50.0, 150.0)


def floor():
    inner = [offset_vertex(i, WALL_IN + 1) for i in range(len(POLY))]      # 1 mm into the walls
    out = [prism(inner, 0, FLOOR_H)]
    room = prism(inner, FLOOR_H - 1, FLOOR_H + WALL_FILLET_R)
    R = WALL_FILLET_R
    for i, ((tx, ty), (nx, ny)) in enumerate(edge_normals()):
        (ax, ay), (bx, by) = POLY[i], POLY[(i + 1) % len(POLY)]
        L, ext = math.hypot(bx - ax, by - ay), 40.0
        sx, sy = ax - tx * ext, ay - ty * ext
        to3d = lambda d, z: V(sx + nx * d, sy + ny * d, z)
        prof = [("L", (WALL_IN + 2, FLOOR_H - 0.5)), ("L", (WALL_IN + 2, FLOOR_H + R)), ("L", (WALL_IN, FLOOR_H + R)),
                ("A", arc_pts(WALL_IN - R, FLOOR_H + R, R, 0, -math.pi / 2)), ("L", (WALL_IN - R, FLOOR_H - 0.5))]
        sweep = Part.Face(wire_from_profile(prof, to3d)).extrude(V(tx * (L + 2 * ext), ty * (L + 2 * ext), 0))
        out.append(sweep.common(room))
    return out


def floor_magnet_spots():
    """(x, y, z, axis) of each magnet pair in the floor seams: a hole on each side of the seam."""
    out = []
    for d in FLOOR_MAGS:
        for t in (C - d, C + d):
            out += [(C, t, FLOOR_H / 2, (1, 0)), (t, C, FLOOR_H / 2, (0, 1))]
    return out


# ----------------------------------------------------------------- square posts
# Tile supports (user, 2026-11-29: "octagonal beams that will support the tiles right
# inside the coils", with "transparent silicone O-rings around these supports ... close
# to the LEDs allowing their light to seem diffused around the octagon shape").
# One octagonal post per square, standing on the floor and printed with its corner:
#   - an open octagonal tube (flats N/S/E/W like the silkscreen octagons), apothem
#     11.5-14 mm, inside the coil (copper 11.8-15 mm);
#   - near the top a 45 deg flare out to a shelf for a clear silicone O-ring (2 mm
#     section), wrapped round a seat wall: the ring spans apothem 16.25-18.25. The seat
#     wall runs up to the tile (Z 52), as tall as the ring, so the stretched ring hugs
#     it and can't roll off; the post's top face (apothem 11.5-16.25) carries the tile,
#     and the ring stands RING_SQUEEZE proud of it, so it always presses on the board
#     (user, 2026-12-01: "ok if the board touches plastic ... just want those o-rings as
#     close as possible to the board") right under the inner rim's slits (36 mm
#     octagon, 17.75-18.25); its side faces the LEDs' lenses (21.5 mm, at Z 50-52);
#   - every part under the tile near a post gets the usual 2x pocket (the reader cells'
#     0402s start at 18.4 mm on the N/S sides and notch the shelf's outer edge there).
# They stand on the solid floor (floor()).
SQ, SQ_C0 = 50.0, 24.0 + 25.0                 # square size, first square centre (49)
POST_IN, POST_OUT = 11.5, 14.0                # tube apothems (2.5 mm wall), open at the top
ORING_CS = 2.0                                # O-ring cross-section
SEAT_A, SHELF_A = 16.25, 17.25                # seat wall (ring's inner side), shelf edge
RING_SQUEEZE = 0.1                            # ring stands this far above the tile's underside (5 %)
SHELF_Z = BOARD_Z - ORING_CS + RING_SQUEEZE   # 50.1: ring top 0.1 mm into the tile -> always in contact
SEAT_TOP = BOARD_Z                            # 52: seat wall as tall as the ring, so the stretched ring
                                              # can't roll off; its top face carries the tile with the ring
FLARE_Z0 = SHELF_Z - (SHELF_A - POST_OUT)     # 45 deg flare under the shelf
KEEP_GAP = 1.0                                # posts to the link post PCB and its hooks, in plan
SQ_CENTRES = [SQ_C0 + SQ * i for i in range(8)]


def oct_pts(a, cx, cy):
    r = a / math.cos(math.pi / 8)
    return [(cx + r * math.cos(math.pi / 8 + k * math.pi / 4), cy + r * math.sin(math.pi / 8 + k * math.pi / 4))
            for k in range(8)]


def octagon(a, z0, z1, cx, cy):
    return prism(oct_pts(a, cx, cy), z0, z1)


def oct_wire(a, z, cx, cy):
    pts = [V(x, y, z) for x, y in oct_pts(a, cx, cy)]
    return Part.makePolygon(pts + [pts[0]])


def square_post(cx, cy):
    flare = Part.makeLoft([oct_wire(POST_OUT, FLARE_Z0, cx, cy), oct_wire(SHELF_A, SHELF_Z, cx, cy)], True, True)
    body = fuse_all([octagon(POST_OUT, 0, SEAT_TOP, cx, cy), flare,
                     octagon(SEAT_A, SHELF_Z - 0.01, SEAT_TOP, cx, cy)])
    return body.cut(octagon(POST_IN, FLOOR_H, BOARD_Z + 1, cx, cy))


# The 4 centre posts (d4, e4, d5, e5) are trimmed for the link post PCB, so a ring on their
# seat would cross over the PCB's corner and trap it (user, 2026-12-21: "cut slits so the
# Orings cut through the 3D prints away from the pogo pin PCB"). There the ring takes a
# straight short cut through a slit in the post instead, across its hollow, along the line
# u + v = RING_CUT (u, v: distances from the post's centre towards the board centre). The
# ring's outer edge then stays 1.6 mm from the PCB's rounded corner. Its path is 108.5 mm
# (114.3 on the other posts), so these 4 posts take a 31 x 2 mm ring (4.7 % stretch).
RING_CUT = 14.5
RING_SLIT_W = ORING_CS + 0.4


def ring_slit(cx, cy):
    su, sv = (1 if C > cx else -1), (1 if C > cy else -1)
    n = V(su, sv, 0) * (1 / math.sqrt(2))            # chord normal, towards the board centre
    t = V(-sv, su, 0) * (1 / math.sqrt(2))
    mid = V(cx, cy, 0) + n * (RING_CUT / math.sqrt(2))
    L = 2 * (SHELF_A + 3)
    z0 = SHELF_Z - 0.2
    corner = mid - t * (L / 2) - n * (RING_SLIT_W / 2) + V(0, 0, z0)
    pts = [corner, corner + t * L, corner + t * L + n * RING_SLIT_W, corner + n * RING_SLIT_W, corner]
    return Part.Face(Part.makePolygon(pts)).extrude(V(0, 0, BOARD_Z + 1 - z0))


def square_posts():
    import link_post_fixture as F                   # lazy: F imports this module
    keep = []
    for x0, x1, y0, y1 in F.keepout_boxes():        # the link post PCB drops in past the 4 centre posts
        g = KEEP_GAP
        keep.append(Part.makeBox(x1 - x0 + 2 * g, y1 - y0 + 2 * g, BOARD_Z, V(x0 - g, y0 - g, F.HOOK_ROOT)))
    out = []
    for x in SQ_CENTRES:
        for y in SQ_CENTRES:
            p = square_post(x, y)
            out.append(p.cut(keep + [ring_slit(x, y)]) if max(abs(x - C), abs(y - C)) < SQ else p)
    return out


# Magnet fixtures (user, 2026-12-21: "they have more inductors. Please make magnet fixtures
# for those as well"): every tile has 4 more magnet targets L2-L5 (FXL0420, 4.4 x 4.2 x 2.0
# max, pads +-1.85 mm in x) at the junctions one square in from its corners. Each gets a
# solid column from the floor, top face at Z 49.8 (the magnet top under L1), with a pocket
# for ONE 6 x 3 mm magnet (user, 2026-12-21: "make sure the depth of the magnet podiums are
# enough for only one to fit"): 3.1 mm deep, so the disc sits 0.1 mm under the top face.
MAG_TARGETS = [(x, y) for x in (74.0, 174.0, 274.0, 374.0) for y in (74.75, 174.75, 273.25, 373.25)]
FIX_R, FIX_TOP_R = 6.0, 4.4                  # column radius; 45 deg taper to the top face
FIX_MAG_TOP = BOARD_Z - 2.2                  # 49.8
FIX_POCKET_D = MAG_D                         # 6.0, as the post's vertical pockets (5.9 was too tight)
FIX_POCKET_DEPTH = MAG_T + 0.1               # 3.1: one magnet, never two


def mag_fixtures():
    out = []
    for x, y in MAG_TARGETS:
        z1 = FIX_MAG_TOP - (FIX_R - FIX_TOP_R)
        col = Part.makeCylinder(FIX_R, z1 - 1, V(x, y, 1)).fuse(
            Part.makeCone(FIX_R, FIX_TOP_R, FIX_R - FIX_TOP_R, V(x, y, z1)))
        z0 = FIX_MAG_TOP - FIX_POCKET_DEPTH
        pocket = Part.makeCylinder(FIX_POCKET_D / 2, FIX_MAG_TOP - z0 + 1, V(x, y, z0)).fuse(
            Part.makeCone(FIX_POCKET_D / 2, FIX_POCKET_D / 2 + 0.3, 0.3, V(x, y, FIX_MAG_TOP - 0.3)))
        out.append(col.cut(pocket))
    return out


def near_post(x0, x1, y0, y1, m):
    """True if the box (grown by m) comes within the O-ring shelf of a square post."""
    for cx in SQ_CENTRES:
        if x1 + m < cx - SHELF_A - 1 or x0 - m > cx + SHELF_A + 1:
            continue
        for cy in SQ_CENTRES:
            if y1 + m < cy - SHELF_A - 1 or y0 - m > cy + SHELF_A + 1:
                continue
            if x0 - m <= cx <= x1 + m and y0 - m <= cy <= y1 + m:
                return True
            best = 1e9
            for i in range(9):
                for j in range(9):
                    x = x0 - m + (x1 - x0 + 2 * m) * i / 8
                    y = y0 - m + (y1 - y0 + 2 * m) * j / 8
                    dx, dy = abs(x - cx), abs(y - cy)
                    best = min(best, max(dx, dy, (dx + dy) / math.sqrt(2)))
            if best <= SHELF_A:
                return True
    return False


def magnet_holes():
    cuts, spot_list = [], []
    for x, y, into, owner, recv, kind in seams():
        ux, uy = into
        dd = 2.5                           # 2.5 mm outside the PCB edge, low and high in the wall
        if ux:
            py = -dd if y < C else FULL + dd
            spots = [(x, py, 14.0), (x, py, 36.0)]
        else:
            px = -dd if x < C else FULL + dd
            spots = [(px, y, 14.0), (px, y, 36.0)]
        spot_list.append((V(abs(ux), abs(uy), 0), spots))
    for x, y, z, (ux, uy) in floor_magnet_spots():
        spot_list.append((V(ux, uy, 0), [(x, y, z)]))
    for dirv, spots in spot_list:
        for sx, sy, sz in spots:
            c = V(sx, sy, sz)
            cuts.append(Part.makeCylinder(MAG_HOLE_D / 2, 2 * MAG_HOLE_DEPTH, c - dirv * MAG_HOLE_DEPTH, dirv))
            for sgn in (1, -1):        # 0.3 mm lead-in chamfer on each face
                d = dirv * sgn
                cuts.append(Part.makeCone(MAG_HOLE_D / 2 + 0.3, MAG_HOLE_D / 2, 0.3, c, d))
    return cuts


def insert_holes():
    out = []
    for hx, hy in HOLES:
        h = Part.makeCylinder(INSERT_D / 2, INSERT_DEPTH + 1, V(hx, hy, BOARD_Z - INSERT_DEPTH))
        h = h.fuse(Part.makeCone(INSERT_D / 2 + 0.4, INSERT_D / 2, 0.4, V(hx, hy, BOARD_Z - 0.4)))
        h = h.fuse(Part.makeCylinder(2.2, 8, V(hx, hy, BOARD_Z - INSERT_DEPTH - 8)))   # screw run-out
        out.append(h)
    return out


# ----------------------------------------------------------------- pieces
BIG = 200.0


def regions():
    lo, hi = -BIG, FULL + BIG
    return {"quad_SW": (lo, C, lo, C), "quad_SE": (C, hi, lo, C),
            "quad_NW": (lo, C, C, hi), "quad_NE": (C, hi, C, hi)}


# ----------------------------------------------------------------- PCBA clearances
# Clearance for the parts on the tiles' bottoms (user, 2026-11-28: "make tweaks to the
# board base CAD according to the layout of the PCBA"). Each tile's exported STEP
# (PCBs/product/Tile <name>/Tile <name>.step, tile-local: PCB from (0, 0) to
# (224, 224), Y up, its bottom at Z 0) is read if present. Every part solid below the
# board that reaches the base's ledge (within LEDGE_REACH of the outline) or a
# pilaster gets a pocket: its bounding box + PCBA_MARGIN sideways and PCBA_DEPTH_MARGIN
# below. Tiles without a STEP are skipped (only A1-D4 has one so far).
TILE_ORIGIN = {"A1-D4": (0.0, 0.0), "E1-H4": (C, 0.0), "A5-D8": (0.0, C), "E5-H8": (C, C)}
# Clearances are kept generous on purpose (user, 2026-11-28: "2 times over
# tolerance ... super duper clear, no need to keep it tight"): 1.5 mm sideways, 2 mm below.
PCBA_MARGIN, PCBA_DEPTH_MARGIN = 1.5, 2.0
LEDGE_REACH = -WALL_IN + PCBA_MARGIN + 0.5
# Parts with no 3D model in the STEP: tile, (x0, x1, y0, y1) in board mm from the
# footprint courtyard, height under the board.
PCBA_EXTRA = []   # J2 and LS1 have 3D models in the 2026-11-29 exports
# USB-C opening through the west wall in front of J2 (A1-D4). The user moved J2 so its
# mouth is at the board edge (x 0) at y 207.8; its axis is ~1.6 mm under the board.
# A Type-C plug overmold is up to 12.35 x 6.5 mm (USB-C spec envelope). The opening is
# a snug fit round it (user, 2026-11-28: "fit snug", the one exception to the 2x PCBA
# clearances): 0.25 mm per side, small corner radius so a square-cornered overmold fits.
USB_C = {"y": 207.8, "mouth_x": 0.0, "axis_z": BOARD_Z - 1.6, "w": 12.85, "h": 7.0, "r": 1.0}


def pcba_boxes():
    """[(tile, x0, x1, y0, y1, z0)] for every part below every tile that has a STEP."""
    import Import
    out = []
    for name, (ox, oy) in TILE_ORIGIN.items():
        path = os.path.join(paths.tile_dir(name), f"Tile {name}.step")
        if not os.path.exists(path):
            continue
        doc = FreeCAD.newDocument("tile")
        Import.insert(path, doc.Name)
        top = [o for o in doc.Objects if hasattr(o, "Shape") and o.Shape.Solids and not o.InList]
        for o in top:
            for sol in o.Shape.Solids:
                bb = sol.BoundBox
                if bb.ZMax < -0.05:                 # under the board
                    out.append((name, bb.XMin + ox, bb.XMax + ox, bb.YMin + oy, bb.YMax + oy,
                                BOARD_Z + bb.ZMin))
        FreeCAD.closeDocument(doc.Name)
        print(f"  {name}: read {path}", flush=True)
    for name, (x0, x1, y0, y1), h in PCBA_EXTRA:
        if os.path.exists(os.path.join(paths.tile_dir(name), f"Tile {name}.step")):
            ox, oy = TILE_ORIGIN[name]
            out.append((name, x0 + ox, x1 + ox, y0 + oy, y1 + oy, BOARD_Z - h))
    return out


def reaches_base(x0, x1, y0, y1):
    m = LEDGE_REACH
    if x0 < m or y0 < m or x1 > FULL - m or y1 > FULL - m:
        return True
    for hx, hy in HOLES:
        dx = max(x0 - hx, 0, hx - x1)
        dy = max(y0 - hy, 0, hy - y1)
        if math.hypot(dx, dy) < PIL_R + PCBA_MARGIN:
            return True
    return False


def pcba_cuts(info):
    boxes = [b for b in pcba_boxes() if reaches_base(*b[1:5]) or near_post(*b[1:5], PCBA_MARGIN)]
    cuts = []
    for name, x0, x1, y0, y1, z0 in boxes:
        m = PCBA_MARGIN
        cuts.append(Part.makeBox(x1 - x0 + 2 * m, y1 - y0 + 2 * m, BOARD_Z + 0.5 - (z0 - PCBA_DEPTH_MARGIN),
                                 V(x0 - m, y0 - m, z0 - PCBA_DEPTH_MARGIN)))
    info["pcba_pockets"] = [{"tile": b[0], "x": [round(b[1], 1), round(b[2], 1)],
                             "y": [round(b[3], 1), round(b[4], 1)], "depth": round(BOARD_Z - b[5], 2)}
                            for b in boxes]
    if os.path.exists(os.path.join(paths.tile_dir("A1-D4"), "Tile A1-D4.step")):
        u = USB_C
        o = Part.makeBox(40 + u["mouth_x"], u["w"], u["h"],
                         V(-40, u["y"] - u["w"] / 2, u["axis_z"] - u["h"] / 2))
        o = o.makeFillet(u["r"], [e for e in o.Edges
                                  if abs(e.Vertexes[0].Point.y - e.Vertexes[1].Point.y) < 1e-6
                                  and abs(e.Vertexes[0].Point.z - e.Vertexes[1].Point.z) < 1e-6])
        cuts.append(o)
        info["usb_c_opening"] = {"y": u["y"], "z_centre": u["axis_z"], "w": u["w"], "h": u["h"]}
    print(f"  {len(boxes)} PCBA part pockets" + (" + USB-C opening" if "usb_c_opening" in info else ""),
          flush=True)
    return cuts


def main():
    os.makedirs(OUT, exist_ok=True)
    print("frame ...", flush=True)
    body = frame()
    body = fuse_all([body] + floor() + pilasters())
    print("square posts ...", flush=True)
    body = body.fuse(square_posts()).removeSplitter()
    print("magnet fixtures ...", flush=True)
    body = fuse_all([body] + mag_fixtures())
    print("carving ...", flush=True)
    cuts = []
    for c in south_carvings():
        cuts += [rot_about_centre(c, k) for k in range(4)]
    cuts += corner_flutes() + magnet_holes() + insert_holes() + [finger_opening()]
    info = {"variant": VARIANT, "pieces": {}}
    print("PCBA clearances ...", flush=True)
    cuts += pcba_cuts(info)
    body = body.cut(cuts).removeSplitter()
    import link_post_fixture as F
    print("centre post ...", flush=True)
    body = fuse_all([body, F.post()] + notch_fillers())   # after the cuts: pockets must not touch them

    pieces = {}
    for name, (x0, x1, y0, y1) in regions().items():
        box = Part.makeBox(x1 - x0, y1 - y0, TOP_Z + 10, V(x0, y0, -5))
        pieces[name] = body.common(box).cut(
            [Part.makeBox(2 * SEAM_BACK, FULL + 2 * WALL_IN, BOARD_Z + 1, V(C - SEAM_BACK, -WALL_IN, -1)),
             Part.makeBox(FULL + 2 * WALL_IN, 2 * SEAM_BACK, BOARD_Z + 1, V(-WALL_IN, C - SEAM_BACK, -1))])
    for name in pieces:
        p = pieces[name] = pieces[name].removeSplitter()
        bb = p.optimalBoundingBox()
        fits = bb.XLength <= BED and bb.YLength <= BED and bb.ZLength <= BED
        info["pieces"][name] = {"size_mm": [round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)],
                                "volume_cm3": round(p.Volume / 1000, 1), "fits_P1P": fits,
                                "solids": len(p.Solids), "valid": p.isValid()}
        print(f"  {name:13s} {bb.XLength:6.1f} x {bb.YLength:6.1f} x {bb.ZLength:5.1f}  "
              f"{p.Volume / 1000:7.1f} cm3  solids={len(p.Solids)}  valid={p.isValid()}  fits={fits}", flush=True)

    # clash checks: corner x corner, and every corner x the link post PCB with its pogo pins
    pcb_post, clash, names = F.link_post_pcb(), {}, list(pieces)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            clash[f"{a} x {b}"] = round(pieces[a].common(pieces[b]).Volume, 2)
        if pcb_post is not None:
            clash[f"{a} x link post PCB"] = round(pieces[a].common(pcb_post).Volume, 2)
    info["clash_mm3"] = clash
    print("  clash mm3:", clash, flush=True)
    info["finger_opening"] = {"piece": "quad_NE", "at": "h8 corner chamfer", "w": FINGER_W,
                              "z": FINGER_Z, "height_under_tile": BOARD_Z - FINGER_Z}
    info["floor_mm"] = FLOOR_H
    info["rim_notch_fillers"] = len(NOTCHES)
    info["magnet_fixtures"] = {"targets": len(MAG_TARGETS), "magnets": len(MAG_TARGETS), "pocket_depth": FIX_POCKET_DEPTH,
                               "magnet_top_z": FIX_MAG_TOP, "pocket_d": FIX_POCKET_D}
    info["centre_post_rings"] = {"posts": ["d4", "e4", "d5", "e5"], "ring": "31 x 2 mm", "cut": RING_CUT}
    info["link_post"] = {"pcb_bottom_z": F.PCB_BOT, "pcb_top_z": F.PCB_TOP, "magnet_top_z": F.MAG_TOP,
                         "magnets_per_hole": 2, "magnet_pocket_d": F.POST_MAG_D, "hooks": 4}

    # PCB stand-in for the preview / assembly
    pcb = Part.Face(Part.makePolygon([V(px, py, BOARD_Z) for px, py in POLY] +
                                     [V(POLY[0][0], POLY[0][1], BOARD_Z)])).extrude(V(0, 0, PCB_T))

    print("exporting ...", flush=True)
    asm = Part.makeCompound(list(pieces.values()))
    asm.exportStep(os.path.join(OUT, f"base-{VARIANT}-assembly.step"))
    Part.makeCompound([asm, pcb]).exportStep(os.path.join(OUT, f"base-{VARIANT}-assembly-with-pcb.step"))
    for name, p in pieces.items():
        q = p.copy()
        bb = q.optimalBoundingBox()
        q.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))       # print-ready: on the plate at the origin
        q.exportStep(os.path.join(OUT, f"{name}.step"))   # STEP only: Bambu Studio meshes it

    # coarse meshes for the preview renderer (assembled positions)
    prev = paths.BOARD_PREVIEW                       # _build/board, outside CAD/
    os.makedirs(prev, exist_ok=True)
    for name, p in pieces.items():
        MeshPart.meshFromShape(Shape=p, LinearDeflection=0.15, AngularDeflection=0.25).write(
            os.path.join(prev, f"{name}.stl"))
    MeshPart.meshFromShape(Shape=pcb, LinearDeflection=0.5, AngularDeflection=0.5).write(
        os.path.join(prev, "pcb.stl"))
    if pcb_post is not None:
        MeshPart.meshFromShape(Shape=pcb_post, LinearDeflection=0.05, AngularDeflection=0.2).write(
            os.path.join(paths.BUILD, "linkpost.stl"))

    info["joinery"] = {"magnet": f"{MAG_D:g} x {MAG_T:g} mm disc",
                       "magnet_hole_d_mm": MAG_HOLE_D, "magnet_holes": 4 * len(seams()) + 2 * len(floor_magnet_spots()), "puzzle_tabs": 0,
                       "insert": f"M4 x {INSERT_L} (min OD {INSERT_MIN_OD})", "insert_hole_d_mm": INSERT_D,
                       "insert_hole_depth_mm": INSERT_DEPTH}
    info["total_volume_cm3"] = round(sum(v["volume_cm3"] for v in info["pieces"].values()), 1)
    with open(os.path.join(OUT, "base-info.json"), "w") as f:
        json.dump(info, f, indent=2)
    print("total", info["total_volume_cm3"], "cm3")


if __name__ == "__main__":
    main()
