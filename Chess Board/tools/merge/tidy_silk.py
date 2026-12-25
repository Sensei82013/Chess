"""tidy_silk.py CONFIG : neat silkscreen on a joined board (KiCad's Python, FONTCONFIG_FILE=tools/fonts.conf).

The tiles' silkscreen rules (KiCad/KICAD_SKILLS.md): no label over another, at least 0.8 mm between texts,
nothing over exposed copper, no text on mounting holes; a crowded part loses its label first.
Steps, on the joined board only (the tiles are never touched):
  1. The four tile IDs ("TILE A1-D4", "224 x 224 MM", ...) are taken out of the border and one correct ID
     set is drawn in their places.
  2. Front art that stopped short of each old seam is carried across it (squares, frame lines), and the
     ticks on the seam, which no tile could print, are drawn.
  3. Front art is trimmed where a plated slit's mask opening clips it (the fab clips it there anyway).
  4. Every visible reference gets a spot clear of pads, holes, silk outlines and other texts (0.8 mm);
     if there is none, or only one that would read as a neighbour's name, it is hidden.
Run after verify_geometry and before refill / fab_merged.
"""
import os, sys, math, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
import pcbnew
import sx, merge_config as M
import kicad_common as KC

MM, TO = pcbnew.FromMM, pcbnew.ToMM
config = sys.argv[1]
tiles = M.CONFIGS[config]
cols = sorted({M.TILES[t][0] for t in tiles}); rows = sorted({M.TILES[t][1] for t in tiles})
PATH = os.path.join(M.CONCEPTS, config, f"{config}.kicad_pcb")
T, EDGE, BORDER, INSET = M.TILE_MM, 20.0, 24.0, 0.3       # page offset, outer border, silk-to-edge inset
W, H = T * len(cols), T * len(rows)
SEAMS_X = [EDGE + T * k for k in range(1, len(cols))]
SEAMS_Y = [EDGE + T * k for k in range(1, len(rows))]
GLOBAL_DY = T * rows[0]                                      # global (full board) mm -> page: +EDGE - GLOBAL_DY
GAP, CLEAR = 0.8, 0.15
FULL, ID_ROW, ID_ROW_V, CAP_BACK = 448.0, 9.5, 17.5, 3.5      # as make_boards.py


def playing_areas():
    out = []
    for t in tiles:
        col, row = M.TILES[t][0], M.TILES[t][1]
        x0 = EDGE + T * cols.index(col); y0 = EDGE + T * rows.index(row)
        out.append((x0 + (BORDER if col == 0 else 0), y0 + (BORDER if row == 0 else 0),
                    x0 + T - (BORDER if col == 1 else 0), y0 + T - (BORDER if row == 1 else 0)))
    return out


# ---- 1a. take the tile IDs out of the file (text edit: removing items inside pcbnew breaks its Python) ----
doc = sx.parse(open(PATH, encoding="utf-8").read())
areas = playing_areas()
removed = 0
keep = []
for n in doc:
    if isinstance(n, list) and n and n[0] == "gr_poly" and str(sx.find1(n, "layer")[1]) == "B.SilkS":
        xy = [(float(c[1]), float(c[2])) for c in sx.find(sx.find1(n, "pts"), "xy")]
        cx = (min(p[0] for p in xy) + max(p[0] for p in xy)) / 2; cy = (min(p[1] for p in xy) + max(p[1] for p in xy)) / 2
        if not any(a <= cx <= c and b <= cy <= d for a, b, c, d in areas):
            removed += 1
            continue
    keep.append(n)
doc[:] = keep
def already_tidied():
    """the seam ticks are only there once this script has run"""
    for n in doc:
        if isinstance(n, list) and n and n[0] == "gr_line" and str(sx.find1(n, "layer")[1]) == "F.SilkS":
            x0, x1 = float(sx.find1(n, "start")[1]), float(sx.find1(n, "end")[1])
            if x0 == x1 and any(abs(x0 - seam) < 1e-4 for seam in SEAMS_X):
                return True
    return False


if already_tidied():
    sys.exit(f"{config} is already tidied: rebuild it with merge_config.py first")
open(PATH, "w", encoding="utf-8", newline="\n").write(sx.to_text(doc))

b = pcbnew.LoadBoard(PATH)

# ---- 1b. one ID for the joined board, where the tiles' own pieces were (measured clear of parts) ----
north = rows[0] == 0
size = f"{W:.0f} x {H:.0f} MM"
if config == "Half South":
    pieces = [("CHESS BOARD", 35.0, FULL - ID_ROW, False), (size, ID_ROW_V, FULL - 35.0, True),
              ("SQ 50 MM", FULL - ID_ROW_V, FULL - 96.5, True), ("REV A", FULL - ID_ROW_V, FULL - 201.25, True)]
else:
    pieces = [("CHESS BOARD", 35.0, ID_ROW, False), (size, ID_ROW_V, 35.0, True),
              ("SQ 50 MM", FULL - ID_ROW_V, 96.5, True), ("REV A", FULL - ID_ROW_V, 201.25, True)]
art = KC.Art(b, EDGE, EDGE - GLOBAL_DY)
for txt, x, y, vertical in pieces:
    ps = art.text_poly(txt, x, y, CAP_BACK, KC.FONT, "center", "mid", layer=pcbnew.B_SilkS, mirror=True)
    if vertical:
        ps.Rotate(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), art.P(x, y))
    art.fill(ps, pcbnew.B_SilkS)

SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)


def silk_polys():
    return [d for d in b.GetDrawings() if d.GetLayer() in SILK and d.GetClass() == "PCB_SHAPE"
            and d.GetShape() == pcbnew.SHAPE_T_POLY]


# ---- 2. carry the art across the old seams ----
def add_rect(layer, x0, y0, x1, y1):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_POLY)
    s.SetPolyShape(KC.poly_rect(x0, y0, x1, y1))
    s.SetFilled(True); s.SetWidth(0); s.SetLayer(layer); b.Add(s)


def reach(v, seams):
    """a strip end that stopped short of a crossing seam goes all the way to it"""
    for s in seams:
        if abs(abs(v - s) - INSET) < 0.005:
            return s
    return v


bridges = []
for d in silk_polys():
    ps = d.GetPolyShape()
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        pts = [(TO(o.CPoint(j).x), TO(o.CPoint(j).y)) for j in range(o.PointCount())]
        for j, (x0, y0) in enumerate(pts):
            x1, y1 = pts[(j + 1) % len(pts)]
            for s in SEAMS_X:
                for e in (s - INSET, s + INSET):
                    if abs(x0 - e) < 0.005 and abs(x1 - e) < 0.005 and abs(y1 - y0) > 0.01:
                        bridges.append((d.GetLayer(), min(e, s), reach(min(y0, y1), SEAMS_Y), max(e, s), reach(max(y0, y1), SEAMS_Y)))
            for s in SEAMS_Y:
                for e in (s - INSET, s + INSET):
                    if abs(y0 - e) < 0.005 and abs(y1 - e) < 0.005 and abs(x1 - x0) > 0.01:
                        bridges.append((d.GetLayer(), reach(min(x0, x1), SEAMS_X), min(e, s), reach(max(x0, x1), SEAMS_X), max(e, s)))
for br in bridges:
    add_rect(*br)


# the frame lines are segments, clipped short of each seam: join the two halves, and draw the ticks that
# a tile leaves out because its square boundary falls on the join
def add_line(x0, y0, x1, y1, w):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0))); s.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
    s.SetWidth(MM(w)); s.SetLayer(pcbnew.F_SilkS); b.Add(s)


runs = collections.defaultdict(list)          # (horizontal?, position, width) -> [(from, to)]
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.F_SilkS and d.GetClass() == "PCB_SHAPE" and d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
        a, c, w = d.GetStart(), d.GetEnd(), round(TO(d.GetWidth()), 3)
        if a.y == c.y:
            runs[(True, round(TO(a.y), 3), w)].append(tuple(sorted((TO(a.x), TO(c.x)))))
        elif a.x == c.x:
            runs[(False, round(TO(a.x), 3), w)].append(tuple(sorted((TO(a.y), TO(c.y)))))
joined = 0
for (horizontal, pos, w), spans in runs.items():
    spans.sort()
    for (_, end), (start, _) in zip(spans, spans[1:]):
        for seam in (SEAMS_X if horizontal else SEAMS_Y):
            if end < seam < start and start - end < 3.0:
                add_line(*((end, pos, start, pos) if horizontal else (pos, end, pos, start)), w)
                joined += 1
ticks = 0
px = lambda v: v + EDGE                        # global mm -> page
py = lambda v: v + EDGE - GLOBAL_DY
for seam in SEAMS_X:
    for row, y0, y1 in ((0, 20.0, 17.0), (1, 428.0, 431.0)):
        if row in rows:
            add_line(seam, py(y0), seam, py(y1), 0.6); ticks += 1
for seam in SEAMS_Y:
    for x0, x1 in ((20.0, 17.0), (428.0, 431.0)):
        add_line(px(x0), seam, px(x1), seam, 0.6); ticks += 1

# ---- obstacles: mask openings and holes per side, silk outlines, silk art ----
FRONT, BACK = pcbnew.F_SilkS, pcbnew.B_SilkS
CU = {FRONT: pcbnew.F_Cu, BACK: pcbnew.B_Cu}
MASK = {FRONT: pcbnew.F_Mask, BACK: pcbnew.B_Mask}


class Grid:
    """items by bounding box, found again by box"""
    C = MM(5)

    def __init__(self):
        self.g = collections.defaultdict(list)

    def cells(self, box):
        for i in range(box.GetX() // self.C, box.GetRight() // self.C + 1):
            for j in range(box.GetY() // self.C, box.GetBottom() // self.C + 1):
                yield (i, j)

    def add(self, box, item):
        for c in self.cells(box):
            self.g[c].append((box, item))

    def near(self, box):
        seen = set()
        for c in self.cells(box):
            for bx, it in self.g.get(c, ()):
                if id(it) not in seen:
                    seen.add(id(it))
                    if bx.Intersects(box):
                        yield it


pads = {s: Grid() for s in SILK}; lines = {s: Grid() for s in SILK}; texts = {s: Grid() for s in SILK}
court = {s: Grid() for s in SILK}; mask_pads = {s: Grid() for s in SILK}
fps = list(b.GetFootprints())
def body_box(f):
    fab = pcbnew.B_Fab if f.IsFlipped() else pcbnew.F_Fab
    boxes = [p.GetBoundingBox() for p in f.Pads()] + \
            [g.GetBoundingBox() for g in f.GraphicalItems() if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == fab]
    if not boxes:
        return f.GetBoundingBox(False)
    x0 = min(r.GetX() for r in boxes); y0 = min(r.GetY() for r in boxes)        # not BOX2I.Merge: it crashes
    x1 = max(r.GetRight() for r in boxes); y1 = max(r.GetBottom() for r in boxes)
    return pcbnew.BOX2I(pcbnew.VECTOR2I(x0, y0), pcbnew.VECTOR2I(x1 - x0, y1 - y0))


for f in fps:
    for p in f.Pads():
        for s in SILK:
            if p.IsOnLayer(CU[s]) or p.IsOnLayer(MASK[s]) or p.HasHole():
                lay = CU[s] if p.IsOnLayer(CU[s]) else pcbnew.F_Cu
                pads[s].add(p.GetBoundingBox(), p.GetEffectiveShape(lay))
            if p.IsOnLayer(MASK[s]):
                mask_pads[s].add(p.GetBoundingBox(), p)
    for g in f.GraphicalItems():
        if g.GetLayer() in SILK and g.GetClass() == "PCB_SHAPE":
            lines[g.GetLayer()].add(g.GetBoundingBox(), g.GetEffectiveShape(g.GetLayer()))
    if not f.GetReference().startswith(("H", "SL", "AE")):     # holes, slits and coils can't be mistaken for a part
        side, box = (BACK if f.IsFlipped() else FRONT), body_box(f)
        court[side].add(box, (f.GetReference(), box))

# ---- 3. trim front/back art where a mask opening clips it ----
trimmed = 0
for d in silk_polys():
    s = d.GetLayer()
    hits = list(mask_pads[s].near(d.GetBoundingBox()))
    if not hits:
        continue
    ps = pcbnew.SHAPE_POLY_SET(d.GetPolyShape())
    before = ps.Area()
    for p in hits:
        ap = pcbnew.SHAPE_POLY_SET()
        margin = p.GetSolderMaskExpansion(MASK[s])
        p.TransformShapeToPolygon(ap, MASK[s], margin + MM(0.12), MM(0.005), pcbnew.ERROR_OUTSIDE)
        KC._call(ps.BooleanSubtract, ap)
    if ps.Area() < before - 1:
        trimmed += 1
        KC._call(ps.Fracture)
        first = True
        for i in range(ps.OutlineCount()):
            one = pcbnew.SHAPE_POLY_SET(); one.AddOutline(ps.Outline(i))
            if first:
                d.SetPolyShape(one); first = False
            else:
                q = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_POLY)
                q.SetPolyShape(one); q.SetFilled(True); q.SetWidth(0); q.SetLayer(s); b.Add(q)

for d in silk_polys():                      # all board art is an obstacle; on the back it is all text
    s = d.GetLayer()
    (texts if s == BACK else lines)[s].add(d.GetBoundingBox(), d.GetBoundingBox() if s == BACK else d.GetEffectiveShape(s))

# ---- 4. references ----
outline = pcbnew.SHAPE_POLY_SET()
b.GetBoardPolygonOutlines(outline)
inner = pcbnew.SHAPE_POLY_SET(outline); inner.Deflate(MM(0.5), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))


def rect_poly(box, grow):
    p = pcbnew.SHAPE_POLY_SET(); p.NewOutline()
    g = MM(grow)
    for x, y in ((box.GetX() - g, box.GetY() - g), (box.GetRight() + g, box.GetY() - g),
                 (box.GetRight() + g, box.GetBottom() + g), (box.GetX() - g, box.GetBottom() + g)):
        p.Append(int(x), int(y))
    return p


def grown(box, g):
    return pcbnew.BOX2I(pcbnew.VECTOR2I(box.GetX() - MM(g), box.GetY() - MM(g)),
                        pcbnew.VECTOR2I(box.GetWidth() + 2 * MM(g), box.GetHeight() + 2 * MM(g)))


def box_gap(a, c):
    dx = max(c.GetX() - a.GetRight(), a.GetX() - c.GetRight(), 0)
    dy = max(c.GetY() - a.GetBottom(), a.GetY() - c.GetBottom(), 0)
    return math.hypot(dx, dy)


def free(t, s):
    box = t.GetBoundingBox()
    if not all(inner.Contains(pcbnew.VECTOR2I(x, y)) for x, y in
               ((box.GetX(), box.GetY()), (box.GetRight(), box.GetY()), (box.GetX(), box.GetBottom()), (box.GetRight(), box.GetBottom()))):
        return False
    near = grown(box, CLEAR)
    poly = rect_poly(box, CLEAR)
    if any(poly.Collide(sh, 0) for sh in pads[s].near(near)):
        return False
    if any(poly.Collide(sh, 0) for sh in lines[s].near(near)):
        return False
    wide = grown(box, GAP)
    if any(box_gap(box, other) < MM(GAP) for other in texts[s].near(wide)):
        return False
    return True


def look(ref):
    """parts a label can be mistaken between: the small two-terminal ones, or the chips, crystals and connectors"""
    return "passive" if ref.startswith(("R", "C", "FB", "L", "D")) and not ref.startswith("LS") else "chip"


def rate(t, s, ref, own):
    """(misleading?, cost) of a free spot. Misleading = its own part is not clearly the nearest one (by 0.2 mm);
    such a spot is never used: no label is better than one that names the neighbour. Only look-alikes count: a
    "U" label beside a capacitor names the chip all the same"""
    box = t.GetBoundingBox()
    mine = box_gap(box, own)
    other = min([box_gap(box, bb) for r, bb in court[s].near(grown(box, 4.0))
                 if r != ref and look(r) == look(ref)] or [MM(99)])
    return (other < mine + MM(0.2), mine + 4 * max(0, mine + MM(0.6) - other))


hidden = 0
todo = []
for f in fps:
    ref = f.GetReference()
    for fld in f.GetFields():
        if not fld.IsReference() and fld.IsVisible() and fld.GetLayer() in SILK:
            fld.SetVisible(False)
    t = f.Reference()
    if not (t.IsVisible() and t.GetLayer() in SILK):
        continue
    if ref.startswith("H") or ref.startswith("SL"):      # mounting holes and slits are never labelled
        t.SetVisible(False); hidden += 1
        continue
    s = t.GetLayer()
    own = body_box(f)
    todo.append((own.GetWidth() * own.GetHeight(), ref, f, s, own))
todo.sort(key=lambda r: (r[0], r[1]))                       # small parts have the fewest spots: first
base_texts = {s: {k: list(v) for k, v in texts[s].g.items()} for s in SILK}
rank = lambda ref: 0 if ref[0] in "UJQYD" else 1             # ICs and connectors matter more than passives


def place(order):
    """one pass over the references; returns those that found no spot (hidden)"""
    for s in SILK:
        texts[s].g = collections.defaultdict(list, {k: list(v) for k, v in base_texts[s].items()})
    failed = []
    for _, ref, f, s, own in order:
        t = f.Reference()
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        best = None
        cx, cy = own.GetCenter().x, own.GetCenter().y
        for h in (1.0, 0.8):
            t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextThickness(MM(0.15))
            for ang in (0, 90):
                t.SetTextAngleDegrees(ang)
                t.SetPosition(pcbnew.VECTOR2I(cx, cy))
                tb = t.GetBoundingBox(); w2, h2 = tb.GetWidth() // 2, tb.GetHeight() // 2
                for ring in (0, 0.6, 1.2, 1.8, 2.4):
                    g = MM(0.35 + ring)
                    x0, y0, x1, y1 = own.GetX() - g, own.GetY() - g, own.GetRight() + g, own.GetBottom() + g
                    for k, (x, y) in enumerate(((cx, y0 - h2), (cx, y1 + h2), (x0 - w2, cy), (x1 + w2, cy),
                                                (x0 - w2, y0 - h2), (x1 + w2, y0 - h2), (x0 - w2, y1 + h2), (x1 + w2, y1 + h2))):
                        t.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
                        if not free(t, s):
                            continue
                        bad, cost = rate(t, s, ref, own)
                        # upright unless clearly better turned; square on above a corner
                        cost += (MM(0.4) if ang else 0) + (MM(0.5) if k >= 4 else 0) + k * MM(0.02)
                        if not bad and (best is None or cost < best[0]):
                            best = (cost, ang, int(x), int(y), h)
            if best:
                break                                       # a clear spot at full size: no need for small text
        if best:
            _, ang, x, y, h = best
            t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextAngleDegrees(ang); t.SetPosition(pcbnew.VECTOR2I(x, y))
            t.SetVisible(True)
            texts[s].add(t.GetBoundingBox(), t.GetBoundingBox())
        else:
            t.SetVisible(False); failed.append(ref)
    return failed


order = list(todo)
best = (None, None)
for _ in range(5):                    # a part that found no spot goes to the front and the pass is redone
    failed = place(order)
    score = (sum(1 for r in failed if rank(r) == 0), len(failed))
    if best[0] is None or score < best[0]:
        best = (score, list(order))
    if not failed:
        break
    order = [r for r in order if r[1] in failed] + [r for r in order if r[1] not in failed]
failed = place(best[1])
shown = len(todo) - len(failed)
if failed:
    print("no clean spot, label left off:", failed)
hidden += len(failed)

pcbnew.SaveBoard(PATH, b)
print(f"{config}: {removed} tile-ID shapes replaced by {len(pieces)} texts, {len(bridges)} seam bridges, "
      f"{joined} lines joined, {ticks} ticks added, {trimmed} art shapes trimmed at mask openings, references {shown} placed, {hidden} hidden")
