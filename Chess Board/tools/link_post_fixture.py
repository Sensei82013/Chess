"""Centre post of the 3D-printed base: the fixture that holds the link post PCB (pogo
pins under the four tiles' link pads). Built by make_base.py, not run on its own.

The base is 4 pieces (user, 2026-12-19: "combine the center (5th) piece into the other
parts so theres only 4 prints"). A whole post on one corner would make that corner
259 mm long (P1P bed: 256), so the post is split on the board's centre lines and each
corner carries a quarter of it. Every quarter has its own hook, locating pin and magnet
pocket, so the link post PCB, once snapped in, also ties the 4 corners together.

Coordinates are the base's (make_base.py): board centre at (224, 224), table at Z 0,
PCB underside (tiles) at Z 52.
  - link post PCB underside on the post top at Z 46.4 (PCB top Z 48.0, pogo working
    height 4.0 mm to the tiles)
  - 4 printed cantilever hooks, two over the PCB's west edge and two over its east edge,
    one each side of the seam (no copper but the GND pour within 2 mm of those edges for
    |y| < 8, checked on the board 2026-12-19)
  - 4 printed O2.0 locating pins in the PCB's O2.2 holes
  - an O6.0 pocket under each of the 4 magnet holes for a stack of two 6 x 3 mm magnets
  - solder reliefs under the pogo strips
  - a finger slit under the PCB's north and south edges, to lift it out
The column is solid (user, 2026-12-19: "dont optimize for least material use").
"""
import math, os, sys
sys.path.append(r"C:\Program Files\FreeCAD 0.21\bin")
import FreeCAD, Part, Import  # noqa: E402
V = FreeCAD.Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths                                   # noqa: E402
import make_base as B                          # noqa: E402  (constants, fuse_all)

POST_STEP = os.path.join(paths.POST, "Link Post.step")

C = B.C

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
# Cantilever hooks over the PCB's west/east edges, one per corner, each side of the seam
HOOK_Y0, HOOK_Y1 = 1.0, 6.0               # along the edge, from the centre line
HOOK_IN = PCB_HX + 0.25                  # arm inner face 0.25 mm off the PCB edge
HOOK_T_ROOT, HOOK_T_TOP = 2.4, 1.6       # tapered arm: even bending strain, stiff root
HOOK_ROOT = 28.0                         # free arm from here up (~20 mm long)
LIP_IN = PCB_HX - 0.55                   # lip reaches 0.55 mm over the PCB edge
LIP_GAP = 0.1                            # lip underside above the PCB top, at the PCB's edge
# The lip's underside slopes 40 deg, so pulling the PCB straight up pushes the 4 hooks aside
# (user, 2026-12-19: finger slits to lift this PCB; two hands can't spread 4 hooks and lift).
LIP_SLOPE, LIP_T = math.tan(math.radians(40)), 0.2
# Finger slits (user, 2026-12-19: "finger slits on this one too, one on each side"): under the
# PCB's north and south edges, centred, between the hooks' sides. 45 deg floor, open outward.
SLIT_HX, SLIT_IN, SLIT_H = 7.0, 5.0, 14.0   # half width, reach under the PCB, height at the PCB's edge
SLOT_X = PCB_HX - 0.8                    # post face behind each hook, so the arm can flex


def rrect(hx, hy, r, z0, z1, cx=C, cy=C):
    box = Part.makeBox(2 * hx, 2 * hy, z1 - z0, V(cx - hx, cy - hy, z0))
    return box.makeFillet(r, [e for e in box.Edges
                              if abs(e.Vertexes[0].Point.x - e.Vertexes[1].Point.x) < 1e-6
                              and abs(e.Vertexes[0].Point.y - e.Vertexes[1].Point.y) < 1e-6])


def post():
    col = rrect(PCB_HX, PCB_HY, PCB_R, 0, PCB_BOT)
    # slots behind the hooks (above the hook root) so the arms can flex outward
    for sx in (-1, 1):
        x0 = C + sx * SLOT_X
        col = col.cut(Part.makeBox(2.0, 2 * (HOOK_Y1 + 1.0), PCB_BOT - HOOK_ROOT + 1,
                                   V(x0 if sx > 0 else x0 - 2.0, C - HOOK_Y1 - 1.0, HOOK_ROOT)))
    parts = [col]
    w = HOOK_Y1 - HOOK_Y0
    for sx in (-1, 1):
        for y0 in (C + HOOK_Y0, C - HOOK_Y1):
            # root block under the arm, then the arm + lip as one extruded profile
            xa, xb = PCB_HX - 1.0, HOOK_IN + HOOK_T_ROOT
            xt = HOOK_IN + HOOK_T_TOP
            root = Part.makeBox(xb - xa, w, HOOK_ROOT, V(C + xa if sx > 0 else C - xb, y0, 0))
            under = lambda x: PCB_TOP + LIP_GAP + (PCB_HX - x) * LIP_SLOPE
            lip_top = under(LIP_IN) + LIP_T
            prof = [(HOOK_IN, HOOK_ROOT - 0.5), (xb, HOOK_ROOT - 0.5), (xt, lip_top + HOOK_IN - LIP_IN),
                    (HOOK_IN, lip_top + HOOK_IN - LIP_IN), (LIP_IN, lip_top), (LIP_IN, under(LIP_IN)),
                    (HOOK_IN, under(HOOK_IN))]
            pts = [V(C + sx * x, y0, z) for x, z in prof]
            arm = Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, w, 0))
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
    for sy in (-1, 1):
        ya, yb, z = PCB_HY - SLIT_IN, PCB_HY + 1, PCB_BOT - SLIT_H
        pts = [V(C - SLIT_HX, C + sy * y, zz) for y, zz in
               ((ya, PCB_BOT + 1), (ya, z + SLIT_IN), (PCB_HY, z), (yb, z - 1), (yb, PCB_BOT + 1))]
        cuts.append(Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(2 * SLIT_HX, 0, 0)))
    cuts += reliefs()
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


def keepout_boxes():
    """Room for the link post PCB and the hooks' outward flex, as (x0, x1, y0, y1) plan
    boxes: above HOOK_ROOT the square posts keep clear of it (make_base.square_posts)."""
    hx = HOOK_IN + HOOK_T_ROOT + 1
    return [(C - PCB_HX, C + PCB_HX, C - PCB_HY, C + PCB_HY), (C - hx, C + hx, C - HOOK_Y1, C + HOOK_Y1)]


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
