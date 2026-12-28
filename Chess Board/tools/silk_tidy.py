"""Neat silkscreen on a board already loaded in pcbnew, shared by tidy_tiles_silk.py (the product tiles) and
merge/tidy_silk.py (the joined boards). KiCad's Python.

tidy(board), by the rules in KiCad/KICAD_SKILLS.md (no label over another, at least 0.8 mm between texts, nothing
over exposed copper, a crowded part loses its label first):
  1. Board art is trimmed where a mask opening clips it, such as at a plated slit (the fab clips it there anyway).
  2. Every visible reference gets a spot clear of pads, holes, silk outlines and other texts. If there is none,
     or only one that would read as a neighbour's name, it is hidden. Mounting holes and slits are never labelled.
Only silkscreen art and reference texts change.
"""
import math, collections
import pcbnew
import kicad_common as KC

MM = pcbnew.FromMM
GAP, CLEAR = 0.8, 0.15                 # mm: between two texts; from a text to a pad or a silk line
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)
FRONT, BACK = SILK
CU = {FRONT: pcbnew.F_Cu, BACK: pcbnew.B_Cu}
MASK = {FRONT: pcbnew.F_Mask, BACK: pcbnew.B_Mask}


def silk_polys(b):
    return [d for d in b.GetDrawings() if d.GetLayer() in SILK and d.GetClass() == "PCB_SHAPE"
            and d.GetShape() == pcbnew.SHAPE_T_POLY]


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


def body_box(f):
    fab = pcbnew.B_Fab if f.IsFlipped() else pcbnew.F_Fab
    boxes = [p.GetBoundingBox() for p in f.Pads()] + \
            [g.GetBoundingBox() for g in f.GraphicalItems() if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == fab]
    if not boxes:
        return f.GetBoundingBox(False)
    x0 = min(r.GetX() for r in boxes); y0 = min(r.GetY() for r in boxes)        # not BOX2I.Merge: it crashes
    x1 = max(r.GetRight() for r in boxes); y1 = max(r.GetBottom() for r in boxes)
    return pcbnew.BOX2I(pcbnew.VECTOR2I(x0, y0), pcbnew.VECTOR2I(x1 - x0, y1 - y0))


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


def look(ref):
    """parts a label can be mistaken between: the small two-terminal ones, or the chips, crystals and connectors"""
    return "passive" if ref.startswith(("R", "C", "FB", "L", "D")) and not ref.startswith("LS") else "chip"


def trim_art(b):
    """step 3 on its own: cut silk art back where a mask opening clips it; returns how many shapes changed"""
    mask_pads = {s: Grid() for s in SILK}
    for f in b.GetFootprints():
        for p in f.Pads():
            for s in SILK:
                if p.IsOnLayer(MASK[s]):
                    mask_pads[s].add(p.GetBoundingBox(), p)
    trimmed = 0
    for d in silk_polys(b):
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
    return trimmed


def tidy(b):
    """returns (art shapes trimmed, references shown, references left off)"""
    # ---- obstacles: mask openings and holes per side, silk outlines, silk art ----
    pads = {s: Grid() for s in SILK}; lines = {s: Grid() for s in SILK}; texts = {s: Grid() for s in SILK}
    court = {s: Grid() for s in SILK}; mask_pads = {s: Grid() for s in SILK}
    fps = list(b.GetFootprints())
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
    trimmed = trim_art(b)

    for d in silk_polys(b):                      # all board art is an obstacle; on the back it is all text
        s = d.GetLayer()
        (texts if s == BACK else lines)[s].add(d.GetBoundingBox(), d.GetBoundingBox() if s == BACK else d.GetEffectiveShape(s))

    # ---- 4. references ----
    outline = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(outline)
    inner = pcbnew.SHAPE_POLY_SET(outline); inner.Deflate(MM(0.5), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, MM(0.05))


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


    def rate(t, s, ref, own):
        """(misleading?, cost) of a free spot. Misleading = its own part is not clearly the nearest one (by 0.2 mm);
        such a spot is never used: no label is better than one that names the neighbour. Only look-alikes count: a
        "U" label beside a capacitor names the chip all the same"""
        box = t.GetBoundingBox()
        mine = box_gap(box, own)
        other = min([box_gap(box, bb) for r, bb in court[s].near(grown(box, 4.0))
                     if r != ref and look(r) == look(ref)] or [MM(99)])
        return (other < mine + MM(0.2), mine + 4 * max(0, mine + MM(0.6) - other))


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
            t.SetVisible(False)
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
    return trimmed, shown, failed
