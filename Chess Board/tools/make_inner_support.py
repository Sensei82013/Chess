"""Centre piece of the 3D-printed base: drops onto the 8 floor-beam tabs of the
base's 4 corners and carries the printed centre post that holds the link post
PCB (pogo pins under the four tiles' link pads).

Run with FreeCAD 0.21's bundled python (run_make_inner_support.ps1):

    python make_inner_support.py "<...>\\Chess\\Chess Board"

Coordinates are the base's (make_base.py): board mm, X east, Y north, Z up,
a1 corner at the origin, board centre at (224, 224), table at Z 0, PCB
underside at Z 52.

The base is 5 pieces (user, 2026-11-28): its 4 corners (make_base.py), each with
a cross of floor beams on x/y = 124 / 324 ending in jigsaw tabs, and this
centre piece, which drops onto those 8 tabs:
  support_centre       4 junction pads (on the ring at x/y = 124 / 324, half
                       way along each side) joined by arms to the centre post.
                       The post holds the link post PCB:
                         - PCB underside on the post top at Z 46.4 (PCB top
                           Z 48.0, pogo working height 4.0 mm to the tiles)
                         - 2 printed cantilever hooks over the PCB's west and
                           east edges at mid-height (AGENTS.md: the 2 mm along
                           those edges is GND pour under mask only)
                         - 4 printed O2.0 locating pins in the PCB's O2.2 holes
                         - an O6.0 pocket under each of the 4 magnet holes
                           for a stack of two 6 x 3 mm magnets
                         - solder reliefs under the pogo strips, hollow column

Room is left for the tile supports (designed once the tiles are finished): the
beams and junction pads lie on the square boundaries, where posts can later
stand at the junctions between coils.
"""
import math, os, sys, json
sys.path.append(r"C:\Program Files\FreeCAD 0.21\bin")
import FreeCAD, Part, Mesh, MeshPart, Import  # noqa: E402
V = FreeCAD.Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths                                   # noqa: E402
import make_base as B                          # noqa: E402  (constants + tab_solid, prism)

OUT = os.path.join(paths.CAD_BOARD, "Inner Support")
PREVIEW = os.path.join(paths.BUILD, "inner_support")
POST_STEP = os.path.join(paths.POST, "Link Post.step")

C = B.C

# ---------------------------------------------------------------- junction pads
# The floor beams and their tabs are part of the base's 4 corners now (make_base.py
# lattice(); user, 2026-11-28: 5 base pieces, 4 corners + this centre piece).
BEAM_W, BEAM_H = B.BEAM_W, B.BEAM_H
PAD = B.PAD                              # junction pad, square
JUNC = C - 100.0                         # 124: junction pads at (C, 124), (124, C), ...
ARM_W = 12.0                             # arms pass between the square posts (15.5 mm gap)

# ---------------------------------------------------------------- centre post
PCB_T = 1.6
PCB_TOP = B.BOARD_Z - 4.0                # 48.0: pogo working height 4.0 mm under the tiles
PCB_BOT = PCB_TOP - PCB_T                # 46.4: top of the printed post
PCB_HX, PCB_HY, PCB_R = 16.0, 17.0, 2.0  # link post PCB outline (32 x 34, r 2)
PIN_D, PIN_AT = 2.0, (13.6, 15.0)        # locating pins in the O2.2 holes
PIN_TOP = PCB_TOP + 0.6
MAG_AT = (5.61, 6.9)                     # magnet holes (6.3 mm) in the PCB
MAG_STACK = 2 * B.MAG_T                  # two 6 x 3 discs
MAG_TOP = PCB_TOP + 1.8                  # 49.8: ~0.2-0.4 mm under L1 (hangs 1.8-2.0 mm under Z 52)
STRIPS = [(sx * 5.61, sy * yy) for sx in (-1, 1) for sy in (-1, 1) for yy in (2.1, 11.7)]
# Post magnet pockets 0.1 mm looser than the base's press fit (user, 2026-11-28: the
# printed O5.9 was too tight): O6.0.
POST_MAG_D = B.MAG_HOLE_D + 0.1
# Solder reliefs (user, 2026-11-28: "the more material we can remove without
# sacrificing structure support, the better"). Pads are 4 x O2.2 at 2.54 mm. Two levels:
#  - upper relief, 1.5 mm deep: clears every pad by 1.5 mm at the ends and 0.7 mm at
#    the sides (the sides are held by the magnet pockets); the two inner rows are one
#    pocket (no thin rib between them);
#  - deep channel, 4.0 mm deep, under the middle of each relief, kept 1.0 mm from the
#    magnet pockets and the pins, purely to save material.
PAD_SPAN, PAD_D = 3 * 2.54, 2.2
STRIP_L = PAD_SPAN + PAD_D + 2 * 1.5     # 12.82
STRIP_W = PAD_D + 2 * 0.7                # 3.6
RELIEF_D, CHANNEL_D = 1.5, 4.0
CHANNEL_WALL = 1.0
# Hollow column: open at the bottom, 2.4 mm walls, with a 45 deg roof so it prints
# without supports; the roof stays well below the channels and magnet pockets.
COL_WALL, COL_STRAIGHT = 2.4, 24.0
# Cantilever hooks over the PCB's west/east edges (post y -3..3)
HOOK_HALF = 3.0
HOOK_IN = PCB_HX + 0.25                  # arm inner face 0.25 mm off the PCB edge
HOOK_T_ROOT, HOOK_T_TOP = 2.4, 1.6       # tapered arm: even bending strain, stiff root
HOOK_ROOT = 28.0                         # free arm from here up (~20 mm long)
LIP_IN = PCB_HX - 0.75                   # lip reaches 0.75 mm over the PCB edge
LIP_GAP = 0.1                            # lip underside above the PCB top
SLOT_X = PCB_HX - 0.8                    # post face behind each hook, so the arm can flex


def rrect(hx, hy, r, z0, z1, cx=C, cy=C):
    box = Part.makeBox(2 * hx, 2 * hy, z1 - z0, V(cx - hx, cy - hy, z0))
    return box.makeFillet(r, [e for e in box.Edges
                              if abs(e.Vertexes[0].Point.x - e.Vertexes[1].Point.x) < 1e-6
                              and abs(e.Vertexes[0].Point.y - e.Vertexes[1].Point.y) < 1e-6])


def rot(shape, k):
    return B.rot_about_centre(shape, k)


# ---------------------------------------------------------------- centre piece
def post():
    col = rrect(PCB_HX, PCB_HY, PCB_R, 0, PCB_BOT)
    # slots behind the hooks (above the hook root) so the arms can flex outward
    for sx in (-1, 1):
        x0 = C + sx * SLOT_X
        col = col.cut(Part.makeBox(2.0, 2 * (HOOK_HALF + 1.0), PCB_BOT - HOOK_ROOT + 1,
                                   V(x0 if sx > 0 else x0 - 2.0, C - HOOK_HALF - 1.0, HOOK_ROOT)))
    parts = [col]
    for sx in (-1, 1):
        # root block under the arm, then the arm + lip as one extruded profile
        xa, xb = PCB_HX - 1.0, HOOK_IN + HOOK_T_ROOT
        xt = HOOK_IN + HOOK_T_TOP
        root = Part.makeBox(xb - xa, 2 * HOOK_HALF, HOOK_ROOT,
                            V(C + xa if sx > 0 else C - xb, C - HOOK_HALF, 0))
        lip_top = PCB_TOP + LIP_GAP + 0.4
        prof = [(HOOK_IN, HOOK_ROOT - 0.5), (xb, HOOK_ROOT - 0.5), (xt, lip_top + 1.0),
                (HOOK_IN, lip_top + 1.0), (LIP_IN, lip_top), (LIP_IN, PCB_TOP + LIP_GAP),
                (HOOK_IN, PCB_TOP + LIP_GAP)]
        pts = [V(C + sx * x, C - HOOK_HALF, z) for x, z in prof]
        arm = Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 2 * HOOK_HALF, 0))
        parts += [root, arm]
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = C + sx * PIN_AT[0], C + sy * PIN_AT[1]
            pin = Part.makeCylinder(PIN_D / 2, PIN_TOP - PCB_BOT - 0.3, V(px, py, PCB_BOT - 0.1))
            pin = pin.fuse(Part.makeCone(PIN_D / 2, PIN_D / 2 - 0.4, 0.4, V(px, py, PIN_TOP - 0.4)))
            parts.append(pin)
    body = B.fuse_all(parts)
    cuts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            mx, my = C + sx * MAG_AT[0], C + sy * MAG_AT[1]
            z0 = MAG_TOP - MAG_STACK                     # 43.8: lower magnet's bottom
            cuts.append(Part.makeCylinder(POST_MAG_D / 2, PCB_BOT - z0 + 1, V(mx, my, z0)))
            cuts.append(Part.makeCone(POST_MAG_D / 2, POST_MAG_D / 2 + 0.3, 0.3, V(mx, my, PCB_BOT - 0.3)))
    cuts += reliefs() + [column_cavity()]
    return body.cut(cuts).removeSplitter()


def reliefs():
    """Upper solder reliefs and the deep channels under them (see RELIEF_D, CHANNEL_D)."""
    out = []
    mag_r = POST_MAG_D / 2
    x0, x1 = 5.61 - STRIP_L / 2, 5.61 + STRIP_L / 2          # one strip, east side
    # rows of pads, in post y: inner pair as one pocket, outer rows on their own
    rows = [(-2.1 - STRIP_W / 2, 2.1 + STRIP_W / 2)] +            [(s * 11.7 - STRIP_W / 2, s * 11.7 + STRIP_W / 2) for s in (-1, 1)]
    for ya, yb in rows:
        out.append(Part.makeBox(2 * x1, yb - ya, RELIEF_D + 1, V(C - x1, C + ya, PCB_BOT - RELIEF_D)))
    # deep channels: same length, kept CHANNEL_WALL from the magnet pockets (y 6.9) and pins
    lim_in = MAG_AT[1] - mag_r - CHANNEL_WALL                 # inner channel |y| <=
    lim_out = MAG_AT[1] + mag_r + CHANNEL_WALL                # outer channel |y| >=
    cx1 = min(x1, PIN_AT[0] - PIN_D / 2 - CHANNEL_WALL)
    chans = [(-lim_in, lim_in)] + [(lim_out, 11.7 + STRIP_W / 2), (-11.7 - STRIP_W / 2, -lim_out)]
    for ya, yb in chans:
        if yb - ya > 1.0:
            out.append(Part.makeBox(2 * cx1, yb - ya, CHANNEL_D + 1, V(C - cx1, C + ya, PCB_BOT - CHANNEL_D)))
    return out


def column_cavity():
    """Open-bottom cavity in the post column with a 45 deg hipped roof (no supports)."""
    hx, hy = PCB_HX - COL_WALL, PCB_HY - COL_WALL
    box = Part.makeBox(2 * hx, 2 * hy, COL_STRAIGHT + 1, V(C - hx, C - hy, -1))
    rise = min(hx, hy) - 1.0                                   # 45 deg: rise = run; 2 mm flat top
    top = [V(C - (hx - rise), C - (hy - rise), COL_STRAIGHT + rise),
           V(C + (hx - rise), C - (hy - rise), COL_STRAIGHT + rise),
           V(C + (hx - rise), C + (hy - rise), COL_STRAIGHT + rise),
           V(C - (hx - rise), C + (hy - rise), COL_STRAIGHT + rise)]
    bot = [V(C - hx, C - hy, COL_STRAIGHT), V(C + hx, C - hy, COL_STRAIGHT),
           V(C + hx, C + hy, COL_STRAIGHT), V(C - hx, C + hy, COL_STRAIGHT)]
    roof = Part.makeLoft([Part.makePolygon(bot + [bot[0]]), Part.makePolygon(top + [top[0]])], True)
    return box.fuse(roof).removeSplitter()


def centre_piece(tabs):
    shapes = [post()]
    jx, jy = C, JUNC                                   # south junction pad, then rotations
    pad = Part.makeBox(PAD, PAD, BEAM_H, V(jx - PAD / 2, jy - PAD / 2, 0))
    arm = Part.makeBox(ARM_W, (C - PCB_HY + 1) - (jy + PAD / 2), BEAM_H,
                       V(C - ARM_W / 2, jy + PAD / 2, 0))
    for k in range(4):
        shapes += [rot(pad, k), rot(arm, k)]
    body = B.fuse_all(shapes)
    body = body.cut([B.tab_solid(x, y, into, B.TAB_GAP, B.TAB_GAP_Z) for x, y, into in tabs])
    return body.removeSplitter()


def keepout_boxes():
    """Plan outline of the centre piece and the link post PCB, as (x0, x1, y0, y1)
    boxes; the base's square posts keep clear of them (make_base.square_posts)."""
    out = [(C - PCB_HX, C + PCB_HX, C - PCB_HY, C + PCB_HY),                       # column / PCB
           (C - HOOK_IN - HOOK_T_ROOT - 1, C + HOOK_IN + HOOK_T_ROOT + 1, C - HOOK_HALF, C + HOOK_HALF)]
    for k in range(4):
        a = math.radians(90 * k)
        ca, sa = round(math.cos(a)), round(math.sin(a))
        for x0, x1, y0, y1 in ((C - PAD / 2, C + PAD / 2, JUNC - PAD / 2, JUNC + PAD / 2),
                               (C - ARM_W / 2, C + ARM_W / 2, JUNC + PAD / 2, C - PCB_HY + 1)):
            xs, ys = [], []
            for x, y in ((x0, y0), (x1, y1)):
                rx, ry = x - C, y - C
                xs.append(C + rx * ca - ry * sa)
                ys.append(C + rx * sa + ry * ca)
            out.append((min(xs), max(xs), min(ys), max(ys)))
    return out


def link_post_pcb():
    """The user's Link Post STEP (KiCad export), moved into base coordinates."""
    if not os.path.exists(POST_STEP):
        return None
    doc = FreeCAD.newDocument("post")
    Import.insert(POST_STEP, doc.Name)
    shapes = [o.Shape for o in doc.Objects if hasattr(o, "Shape") and o.Shape.Solids
              and not o.InList]                       # top-level objects only
    s = Part.makeCompound(shapes).copy()
    # KiCad export: board top-left at (84, -83), page offset 100, y up; PCB from Z 0
    s.translate(V(C - 100.0, C + 100.0, PCB_BOT))
    return s


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(PREVIEW, exist_ok=True)
    print("centre piece + post ...", flush=True)
    pieces = {"support_centre": centre_piece(B.lattice_tabs())}

    info = {"pieces": {}, "post": {"pcb_bottom_z": PCB_BOT, "pcb_top_z": PCB_TOP,
                                   "magnet_top_z": MAG_TOP, "magnets_per_hole": 2, "magnet_pocket_d": POST_MAG_D,
                                   "relief_depth": RELIEF_D, "channel_depth": CHANNEL_D,
                                   "hook_lip_over_pcb_mm": PCB_HX - LIP_IN, "hook_gap_above_pcb_mm": LIP_GAP}}
    for name, p in pieces.items():
        bb = p.optimalBoundingBox()
        fits = bb.XLength <= B.BED and bb.YLength <= B.BED and bb.ZLength <= B.BED
        info["pieces"][name] = {"size_mm": [round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)],
                                "volume_cm3": round(p.Volume / 1000, 1), "fits_P1P": fits,
                                "solids": len(p.Solids), "valid": p.isValid()}
        print(f"  {name:15s} {bb.XLength:6.1f} x {bb.YLength:6.1f} x {bb.ZLength:5.1f}  "
              f"{p.Volume / 1000:6.1f} cm3  solids={len(p.Solids)}  fits={fits}", flush=True)

    # clash checks against the base and the link post PCB
    base_asm = Part.read(os.path.join(paths.CAD_BOARD, "base-carved-wood-PLA-assembly.step"))
    clash = {}
    for name, p in pieces.items():
        clash[name + " x base"] = round(p.common(base_asm).Volume, 2)
    names = list(pieces)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            v = pieces[names[i]].common(pieces[names[j]]).Volume
            if v > 1e-3:
                clash[names[i] + " x " + names[j]] = round(v, 2)
    pcb = link_post_pcb()
    if pcb is not None:
        clash["support_centre x link post (PCB + pogo)"] = round(pieces["support_centre"].common(pcb).Volume, 2)
    info["clash_mm3"] = clash
    for k, v in clash.items():
        print(f"  clash {k}: {v} mm3")

    print("exporting ...", flush=True)
    asm = Part.makeCompound(list(pieces.values()))
    asm.exportStep(os.path.join(OUT, "inner-support-assembly.step"))
    extra = [asm, base_asm] + ([pcb] if pcb is not None else [])
    Part.makeCompound(extra).exportStep(os.path.join(OUT, "inner-support-in-base.step"))
    for name, p in pieces.items():
        q = p.copy()
        bb = q.optimalBoundingBox()
        q.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
        q.exportStep(os.path.join(OUT, f"{name}.step"))
        MeshPart.meshFromShape(Shape=p, LinearDeflection=0.1, AngularDeflection=0.2).write(
            os.path.join(PREVIEW, f"{name}.stl"))
    if pcb is not None:
        MeshPart.meshFromShape(Shape=pcb, LinearDeflection=0.05, AngularDeflection=0.2).write(
            os.path.join(PREVIEW, "linkpost.stl"))
    with open(os.path.join(OUT, "inner-support-info.json"), "w") as f:
        json.dump(info, f, indent=2)


if __name__ == "__main__":
    main()
