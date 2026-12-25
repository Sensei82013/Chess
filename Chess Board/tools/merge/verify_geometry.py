"""verify_geometry.py CONFIG : everything on every tile must be in the joined board, moved by that tile's offset
(KiCad's Python). Compares footprints (place, pads, their own zones, graphics), tracks, vias, board zones and
drawings. The only thing allowed to be missing is an Edge.Cuts line that lies on a seam."""
import os, sys, collections
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import merge_config as M

config = sys.argv[1]
tiles = M.CONFIGS[config]
cols = sorted({M.TILES[t][0] for t in tiles}); rows = sorted({M.TILES[t][1] for t in tiles})
mm = lambda v: round(pcbnew.ToMM(v), 3)

def nm(v):
    return int(round(v * 1e6))

def pt(p, dx, dy):
    return (p.x + nm(dx), p.y + nm(dy))          # exact, in nanometres

def outline(z, dx, dy):
    o = z.Outline()
    out = []
    for i in range(o.OutlineCount()):
        c = o.Outline(i)
        out.append(tuple(pt(c.CPoint(j), dx, dy) for j in range(c.PointCount())))
    return tuple(out)

def box(item, dx, dy):
    r = item.GetBoundingBox()
    return (r.GetLeft() + nm(dx), r.GetTop() + nm(dy), r.GetWidth(), r.GetHeight())

def footprint(f, dx, dy):
    return (pt(f.GetPosition(), dx, dy), round(f.GetOrientationDegrees(), 3), f.IsFlipped(),
            tuple(sorted((p.GetNumber(), pt(p.GetPosition(), dx, dy)) for p in f.Pads())),
            tuple(sorted(outline(z, dx, dy) for z in f.Zones())),
            tuple(sorted(box(g, dx, dy) for g in f.GraphicalItems() if g.GetClass() == "PCB_SHAPE")))

def board_items(b, dx, dy):
    tr = collections.Counter(); zn = collections.Counter(); dr = collections.Counter()
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            tr[("via", pt(t.GetPosition(), dx, dy), mm(t.GetDrillValue()))] += 1
        else:
            tr[(t.GetClass(), pt(t.GetStart(), dx, dy), pt(t.GetEnd(), dx, dy), mm(t.GetWidth()), t.GetLayer())] += 1
    for z in b.Zones():
        zn[(z.GetZoneName(), z.GetIsRuleArea(), tuple(z.GetLayerSet().Seq()), outline(z, dx, dy))] += 1
    for d in b.GetDrawings():
        dr[(d.GetClass(), d.GetLayer(), box(d, dx, dy))] += 1
    return tr, zn, dr

merged = pcbnew.LoadBoard(os.path.join(M.CONCEPTS, config, f"{config}.kicad_pcb"))
mfp = {f.GetReference(): f for f in merged.GetFootprints()}
mtr, mzn, mdr = board_items(merged, 0, 0)
bad = 0; nfp = 0; want_tr = collections.Counter(); want_zn = collections.Counter(); want_dr = collections.Counter()
seen = set()
for t in tiles:
    col, row, off, tag = M.TILES[t]
    dx = M.TILE_MM * cols.index(col); dy = M.TILE_MM * rows.index(row)
    b = pcbnew.LoadBoard(os.path.join(M.tile_dir(t), f"Tile {t}.kicad_pcb"))
    for f in b.GetFootprints():
        ref = M.rr(f.GetReference(), off); nfp += 1; seen.add(ref)
        g = mfp.get(ref)
        if g is None or footprint(f, dx, dy) != footprint(g, 0, 0):
            bad += 1
            if bad <= 8:
                what = "missing" if g is None else ["place", "angle", "side", "pads", "zones", "graphics"][
                    next(i for i, (a, c) in enumerate(zip(footprint(f, dx, dy), footprint(g, 0, 0))) if a != c)]
                print("DIFF footprint", t, ref, what)
    tr, zn, dr = board_items(b, dx, dy)
    want_tr += tr; want_zn += zn; want_dr += dr
extra_fp = len(set(mfp) - seen)
edge = pcbnew.Edge_Cuts
seams_x = [20 + M.TILE_MM * k for k in range(1, len(cols))]; seams_y = [20 + M.TILE_MM * k for k in range(1, len(rows))]
def on_seam(k):
    cls, layer, (x, y, w, h) = k
    x, y, w, h = (v / 1e6 for v in (x, y, w, h))
    return layer == edge and (any(abs(x + w / 2 - s) < 0.2 and w < 0.5 for s in seams_x)
                              or any(abs(y + h / 2 - s) < 0.2 and h < 0.5 for s in seams_y))
missing_dr = want_dr - mdr
seam_lines = sum(v for k, v in missing_dr.items() if on_seam(k))
results = [("tracks and vias", sum((want_tr - mtr).values()), sum((mtr - want_tr).values()), sum(want_tr.values())),
           ("board zones", sum((want_zn - mzn).values()), sum((mzn - want_zn).values()), sum(want_zn.values())),
           ("drawings", sum(missing_dr.values()) - seam_lines, sum((mdr - want_dr).values()), sum(want_dr.values()))]
print(f"{config}: {nfp} footprints compared, {bad} differ, {extra_fp} extra")
for name, miss, extra, n in results:
    print(f"  {name}: {n} expected, {miss} missing, {extra} extra")
print(f"  seam Edge.Cuts lines removed: {seam_lines}")
sys.exit(1 if bad or extra_fp or any(m or e for _, m, e, _ in results) else 0)
