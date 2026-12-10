"""Concept sketch: tool-free hub link and level support under the four tiles. FreeCAD 0.21 Python.

    "C:\\Program Files\\FreeCAD 0.21\\bin\\python.exe" make_hub_sketch.py "<...>\\Chess Board"

Agent's first pass of the 5-board layout the user chose on 2026-11-21 (4 reader
tiles + 1 hub board), for discussion, not for printing:

  * Each tile keeps its STM32. The hub (5 V in, one STM32, one ST-Link) talks to
    each tile over 4 contacts: GND, +5V, TX, RX.
  * Tile side: 4 bare gold pads + 1 ferrous disc on the BOTTOM at its inner
    corner (the corner at the board centre). Nothing through-hole, so nothing
    shows on the playing surface.
  * Hub side: a 4-pin spring header per tile poking up through a printed centre
    post, and a magnet in the post top under each tile's disc. Magnet pull >
    spring push, so the corner is pulled DOWN onto the post: no screws, no tools.
  * Level: a floor-level lattice (the "inner support", hooked onto the base's
    inner-wall tabs at 124 / 324) with posts at the free junctions between
    coils, all topped at the board's underside (Z 52, same as the outer
    ledge). Posts on the tile seams carry a magnet each side of the seam,
    pulling a ferrous disc on each tile, so the seams can't lift.

Coordinates: base/board mm, X east, Y north, origin at the board's SW corner,
Z up (make_base.py's frame). Board centre (224, 224).

Writes Chess Board/CAD/Concepts/Hub link/: hub-concept.step and
concept-info.json (every contact position, per tile, in board and KiCad tile
coordinates, plus clearance checks).
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import FreeCAD, Part, MeshPart          # noqa: E402
V = FreeCAD.Vector

ROOT = sys.argv[1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths                                         # noqa: E402
OUT = paths.HUB_CONCEPT                              # CAD/Concepts/Hub link (was hub/concept)

# ---- board / base facts (make_boards.py, make_base.py, nfc_geom.py)
FULL, C, SQ, M, OFF, TILE = 448.0, 224.0, 50.0, 24.0, 20.0, 224.0
BOARD_Z, PCB_T = 52.0, 1.6
WALL_IN = 8.0                         # base inner wall face, inside the PCB edge
COIL_R = 14.8 + 0.2                   # outer edge of the coil track
INNER_TABS = (124.0, 324.0)

# ---- hub link (placeholders until the parts are chosen)
PIN_PITCH = 2.54
PIN_U = [3.0 + k * PIN_PITCH for k in range(4)]   # along the tile, from the board centre
PIN_V = 3.5                                         # in from the seam
PIN_NETS = ["GND", "+5V", "TX", "RX"]               # TX/RX seen from the tile
PAD_D = 2.0                                         # gold pad on the tile
HUB_MAG = (8.0, 9.5)                                # (u, v) of the corner magnet
MAG_D, MAG_T = 6.0, 3.0                             # DIYMAG 6 x 3 (already used in the base)
MAG_HOLE_D = MAG_D - 0.1                            # user's press-fit rule
STEEL_D, STEEL_T = 6.0, 0.5                         # ferrous disc on the tile (placeholder)
POST_TOP_T = 4.0                                    # centre post's top plate (Z 48..52)
POST_HALF = 14.0                                    # centre post 28 x 28
HUB_HALF, HUB_T = 13.0, 1.6                         # hub PCB 26 x 26 under the plate
HDR_W, HDR_H = 2.5, 3.0                             # spring header housing (compressed height 4 mm)

# ---- lattice
BEAM_W, BEAM_H = 8.0, 6.0
LINES = (124.0, 224.0, 324.0)
SEAM_POST_D, POST_D = 16.0, 8.0
SEAM_MAG_OFF = 4.5                                  # magnets either side of the seam

QUADS = {"NW": (-1, 1, "A5-D8", 0, 0), "NE": (1, 1, "E5-H8", 1, 0),
         "SW": (-1, -1, "A1-D4", 0, 1), "SE": (1, -1, "E1-H4", 1, 1)}


def board_xy(q, u, v):
    sx, sy = QUADS[q][:2]
    return C + sx * u, C + sy * v


def kicad_xy(q, x, y):
    """Board (Y north) -> that tile's KiCad page coordinates (Y south, 20 mm page offset)."""
    _, _, _, c, r = QUADS[q]
    return round(x - c * TILE + OFF, 3), round((FULL - y) - r * TILE + OFF, 3)


def cyl(x, y, z0, z1, d):
    return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0))


def box(x0, y0, z0, x1, y1, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


# ---- what's on the tile bottoms (for clearances): coils, readers, MCU, J1
coils, readers, keep = [], [], []
for i in range(8):
    for j in range(8):
        cx, cy = M + i * SQ + SQ / 2, M + j * SQ + SQ / 2       # j = 0 is rank 1 (south)
        coils.append((cx, cy))
        north_tile = cy > C
        y0, y1 = (cy + 17.5, cy + 32.0) if north_tile else (cy - 32.0, cy - 17.5)
        readers.append((cx - 8.0, y0, cx + 8.0, y1))
mcu_j = [(124.0, 124.0), (324.0, 124.0), (124.0, 324.0), (324.0, 324.0)]
j1_j = [(124.0, 74.0), (324.0, 74.0), (124.0, 274.0), (324.0, 274.0)]   # 50 mm south of each MCU (KiCad)
keep += [(x - 7, y - 7, x + 7, y + 7) for x, y in mcu_j] + [(x - 6, y - 4, x + 7, y + 4) for x, y in j1_j]


def clear_of_parts(x, y, r):
    """(min mm to a coil's copper, min mm to a reader/MCU/header block)."""
    dc = min(math.hypot(x - cx, y - cy) - COIL_R for cx, cy in coils) - r
    db = min(max(x0 - x, x - x1, y0 - y, y - y1, 0) if not (x0 <= x <= x1 and y0 <= y <= y1) else -1
             for x0, y0, x1, y1 in readers + keep) - r
    return round(dc, 2), round(db, 2)


# ---------------------------------------------------------------- build
parts = {}
info = {"note": "concept only; placeholders for the spring header, ferrous disc and hub size",
        "tiles": {}, "seam_posts": [], "support_posts": [], "checks": []}

# tiles (with coil rings and reader blocks underneath, as reference only)
tiles, refs = [], []
for q, (sx, sy, name, c, r) in QUADS.items():
    x0, y0 = (C if sx > 0 else 0.0), (C if sy > 0 else 0.0)
    tiles.append(box(x0, y0, BOARD_Z, x0 + TILE, y0 + TILE, BOARD_Z + PCB_T))
for cx, cy in coils:
    refs.append(cyl(cx, cy, BOARD_Z - 0.3, BOARD_Z, 2 * COIL_R).cut(cyl(cx, cy, BOARD_Z - 0.4, BOARD_Z + 0.1, 2 * (COIL_R - 3.2))))
for x0, y0, x1, y1 in readers + keep:
    refs.append(box(x0, y0, BOARD_Z - 1.0, x1, y1, BOARD_Z))
parts["tiles"] = Part.makeCompound(tiles)
parts["tile_parts_ref"] = Part.makeCompound(refs)

# tile-side contacts: gold pads + ferrous disc
pads, steel = [], []
for q in QUADS:
    t = {"pads": [], "disc": None}
    for u, net in zip(PIN_U, PIN_NETS):
        x, y = board_xy(q, u, PIN_V)
        pads.append(cyl(x, y, BOARD_Z - 0.1, BOARD_Z, PAD_D))
        t["pads"].append({"net": net, "board_xy": [x, y], "kicad_xy": kicad_xy(q, x, y)})
        info["checks"].append({"what": f"{QUADS[q][2]} pad {net}", "coil_mm, parts_mm": clear_of_parts(x, y, PAD_D / 2)})
    x, y = board_xy(q, *HUB_MAG)
    steel.append(cyl(x, y, BOARD_Z - STEEL_T, BOARD_Z, STEEL_D))
    t["disc"] = {"board_xy": [x, y], "kicad_xy": kicad_xy(q, x, y)}
    info["checks"].append({"what": f"{QUADS[q][2]} corner disc", "coil_mm, parts_mm": clear_of_parts(x, y, STEEL_D / 2)})
    info["tiles"][QUADS[q][2]] = t

# lattice (floor level, Z 0..6) along the junction lines through the wall tabs
beams = []
for p in LINES:
    beams.append(box(p - BEAM_W / 2, WALL_IN + 0.5, 0, p + BEAM_W / 2, FULL - WALL_IN - 0.5, BEAM_H))
    beams.append(box(WALL_IN + 0.5, p - BEAM_W / 2, 0, FULL - WALL_IN - 0.5, p + BEAM_W / 2, BEAM_H))
lattice = beams[0].fuse(beams[1:])

# posts at junctions on the lattice lines
junctions = {(x, y) for x in LINES for y in [M + k * SQ for k in range(1, 8)]} | \
            {(x, y) for y in LINES for x in [M + k * SQ for k in range(1, 8)]}
skip = set(mcu_j) | set(j1_j) | {(C, C)}
posts, mag_holes = [], []
for x, y in sorted(junctions - skip):
    if x == C or y == C:                                  # on a tile seam: magnets either side
        posts.append(cyl(x, y, BEAM_H, BOARD_Z, SEAM_POST_D))
        along_x = (y == C)                                # seam runs E-W -> offset in Y
        for s in (-1, 1):
            mx, my = (x, y + s * SEAM_MAG_OFF) if along_x else (x + s * SEAM_MAG_OFF, y)
            mag_holes.append(cyl(mx, my, BOARD_Z - MAG_T - 0.6, BOARD_Z + 1, MAG_HOLE_D))
            steel.append(cyl(mx, my, BOARD_Z - STEEL_T, BOARD_Z, STEEL_D))
            info["checks"].append({"what": f"seam disc ({mx:g}, {my:g})", "coil_mm, parts_mm": clear_of_parts(mx, my, STEEL_D / 2)})
        info["seam_posts"].append([x, y])
    else:
        posts.append(cyl(x, y, BEAM_H, BOARD_Z, POST_D))
        info["support_posts"].append([x, y])
        info["checks"].append({"what": f"post ({x:g}, {y:g})", "coil_mm, parts_mm": clear_of_parts(x, y, POST_D / 2)})

# centre post: hollow column, 4 mm top plate with header slots and magnet pockets
col = box(C - POST_HALF, C - POST_HALF, BEAM_H, C + POST_HALF, C + POST_HALF, BOARD_Z)
col = col.cut(box(C - POST_HALF + 2, C - POST_HALF + 2, BEAM_H - 1, C + POST_HALF - 2, C + POST_HALF - 2, BOARD_Z - POST_TOP_T))
hub_parts, slots = [], []
for q in QUADS:
    us = [board_xy(q, u, PIN_V) for u in (PIN_U[0] - 1.3, PIN_U[-1] + 1.3)]
    xs, ys = [p[0] for p in us], [p[1] for p in us]
    slot = box(min(xs), ys[0] - HDR_W / 2 - 0.2, BOARD_Z - POST_TOP_T - 1, max(xs), ys[0] + HDR_W / 2 + 0.2, BOARD_Z + 1)
    slots.append(slot)
    hub_parts.append(box(min(xs) + 0.2, ys[0] - HDR_W / 2, BOARD_Z - POST_TOP_T, max(xs) - 0.2, ys[0] + HDR_W / 2,
                         BOARD_Z - POST_TOP_T + HDR_H))                 # header housing
    for u in PIN_U:
        x, y = board_xy(q, u, PIN_V)
        hub_parts.append(cyl(x, y, BOARD_Z - POST_TOP_T + HDR_H, BOARD_Z, 1.0))   # plunger (compressed)
    mx, my = board_xy(q, *HUB_MAG)
    mag_holes.append(cyl(mx, my, BOARD_Z - MAG_T - 0.6, BOARD_Z + 1, MAG_HOLE_D))
col = col.cut(slots)
hub_pcb = box(C - HUB_HALF, C - HUB_HALF, BOARD_Z - POST_TOP_T - HUB_T, C + HUB_HALF, C + HUB_HALF, BOARD_Z - POST_TOP_T)

support = lattice.fuse(posts + [col]).cut(mag_holes).removeSplitter()
magnets = [cyl(h.BoundBox.Center.x, h.BoundBox.Center.y, BOARD_Z - MAG_T - 0.6, BOARD_Z - 0.6, MAG_D) for h in mag_holes]

parts["inner_support"] = support
parts["hub_pcb"] = hub_pcb
parts["spring_headers"] = Part.makeCompound(hub_parts)
parts["magnets"] = Part.makeCompound(magnets)
parts["tile_pads"] = Part.makeCompound(pads)
parts["tile_discs"] = Part.makeCompound(steel)

os.makedirs(paths.HUB_PREVIEW, exist_ok=True)       # preview meshes: _build/hub
Part.makeCompound([p for k, p in parts.items()]).exportStep(os.path.join(OUT, "hub-concept.step"))
Part.makeCompound([parts["inner_support"]]).exportStep(os.path.join(OUT, "inner-support-concept.step"))
for k, p in parts.items():
    MeshPart.meshFromShape(Shape=p, LinearDeflection=0.2, AngularDeflection=0.3).write(
        os.path.join(paths.HUB_PREVIEW, f"{k}.stl"))

bad = [c for c in info["checks"] if min(c["coil_mm, parts_mm"]) < 1.0]
info["magnets"] = len(magnets)
info["support_solids"] = len(support.Solids)
info["checks_failing_1mm"] = bad
json.dump(info, open(os.path.join(OUT, "concept-info.json"), "w"), indent=1)
print(f"posts: {len(info['seam_posts'])} seam (magnetic), {len(info['support_posts'])} plain, 1 centre; "
      f"magnets {len(magnets)}; support solids {len(support.Solids)}")
print("closest to a coil / to parts (mm):",
      min(c["coil_mm, parts_mm"][0] for c in info["checks"]), min(c["coil_mm, parts_mm"][1] for c in info["checks"]))
print("checks under 1 mm:", bad or "none")
