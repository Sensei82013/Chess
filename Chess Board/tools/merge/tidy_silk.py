"""tidy_silk.py CONFIG : neat silkscreen on a joined board (KiCad's Python, FONTCONFIG_FILE=tools/fonts.conf).

The tiles' silkscreen rules (KiCad/KICAD_SKILLS.md): no label over another, at least 0.8 mm between texts,
nothing over exposed copper, no text on mounting holes; a crowded part loses its label first.
Steps, on the joined board only (the tiles are never touched):
  1. The four tile IDs ("TILE A1-D4", "224 x 224 MM", ...) are taken out of the border and one correct ID
     set is drawn in their places.
  2. Front art that stopped short of each old seam is carried across it (squares, frame lines), and the
     ticks on the seam, which no tile could print, are drawn.
  3. The same pass as on the tiles (tools/silk_tidy.py): art trimmed off mask openings, every reference
     placed clear or hidden.
Run after verify_geometry and before refill / fab_merged.
"""
import os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
import pcbnew
import sx, merge_config as M
import kicad_common as KC
import silk_tidy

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
    pieces = [("CHESS BOARD", 35.0, FULL - ID_ROW, False), (size, FULL - ID_ROW_V, FULL - 35.0, True),   # east: the speaker fills the west corner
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
silk_polys = silk_tidy.silk_polys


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
for d in silk_polys(b):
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

trimmed, shown, failed = silk_tidy.tidy(b)
if failed:
    print("no clean spot, label left off:", failed)
pcbnew.SaveBoard(PATH, b)
print(f"{config}: {removed} tile-ID shapes replaced by {len(pieces)} texts, {len(bridges)} seam bridges, "
      f"{joined} lines joined, {ticks} ticks added, {trimmed} art shapes trimmed at mask openings, "
      f"references {shown} placed, {len(failed)} left off")
