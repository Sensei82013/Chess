"""Scale drawing: where an ESP32-S3 module fits on the single 448 mm board (plain Python + matplotlib).

    python draw_esp32_fit.py "<...>\\Chess Board\\PCBs\\concepts\\ESP32 fit"

Board coordinates in mm, north edge at y = 0 (top of the drawing). Shows the
north border and ranks 8-7 around the D/E files: coils, keep-out octagons,
reader cells (as on the tiles: north half turned 180 deg), the base ledge and
pilasters, and an ESP32-S3-WROOM-1 at the board edge and at a junction.
"""
import math, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)

SQ, M = 50.0, 24.0                   # square, border (make_boards.py)
COIL_EDGE = 15.0                     # nfc_geom COIL_R 14.8 + half track
OCT_B, OCT_F = 18.0, 21.0            # keep-out octagon flats from coil centre (B.Cu 3 mm, F.Cu 6 mm)
CELL = (-7.91, 16.8, 8.25, 32.0)     # reader cell bbox from coil centre (measured on Tile A1-D4), south-facing
LEDGE = 8.0                          # base ledge under the board edge (make_base.py WALL_IN)
HOLE_IN, PIL_R, PAD_R = 9.5, 8.0, 4.5
HOLES_X = (74.0, 174.0, 274.0, 374.0)
WROOM = (18.0, 25.5)                 # ESP32-S3-WROOM-1 footprint
ANT = 6.5                            # approximate antenna end of the module (check the datasheet drawing)

X0, X1, Y0, Y1 = 132.0, 316.0, -6.0, 136.0
coils = [(M + SQ / 2 + f * SQ, M + SQ / 2 + r * SQ) for f in range(8) for r in range(2)]
coils = [(x, y) for x, y in coils if X0 - 30 < x < X1 + 30]

fig, ax = plt.subplots(figsize=(13, 9.6), dpi=130)
ax.set_xlim(X0, X1); ax.set_ylim(Y1, Y0); ax.set_aspect("equal"); ax.axis("off")
GREY, COIL, READ, OK, BAD = "#9a9a9a", "#b8860b", "#6a5acd", "#1a9e5a", "#d0592c"


def octagon(cx, cy, d, **kw):
    r = d / math.cos(math.radians(22.5))
    pts = [(cx + r * math.cos(math.radians(22.5 + 45 * k)), cy + r * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
    ax.add_patch(Polygon(pts, closed=True, fill=False, **kw))


def dim(x0, y0, x1, y1, text, off=(0, 0), color="k", ha="center"):
    ax.annotate("", (x0, y0), (x1, y1), arrowprops=dict(arrowstyle="<->", lw=0.8, color=color, shrinkA=0, shrinkB=0))
    ax.text((x0 + x1) / 2 + off[0], (y0 + y1) / 2 + off[1], text, fontsize=8.5, color=color, ha=ha, va="center",
            bbox=dict(fc="white", ec="none", pad=0.6))


# board edge, base ledge, border line, square grid
ax.add_patch(Rectangle((X0, Y0), X1 - X0, -Y0, fc="#e8e8e8", ec="none"))
ax.text(X0 + 2, -3, "base wall (pocket, 0.5 mm clearance)", fontsize=8, color="#555", va="center")
ax.add_patch(Rectangle((X0, 0), X1 - X0, LEDGE, fc="#f3e1c8", ec="none", hatch="///", lw=0))
ax.text(X0 + 2, LEDGE / 2, "base ledge under the board (0-8 mm): no bottom parts unless notched", fontsize=8, color="#8a5a1a", va="center")
ax.plot([X0, X1], [0, 0], color="k", lw=1.6)
ax.plot([X0, X1], [M, M], color="k", lw=1.0)
for k in range(9):
    x = M + k * SQ
    if X0 <= x <= X1:
        ax.plot([x, x], [M, Y1], color=GREY, lw=0.6, ls=":")
for r in range(1, 3):
    ax.plot([X0, X1], [M + r * SQ, M + r * SQ], color=GREY, lw=0.6, ls=":")
for k, f in enumerate("ABCDEFGH"):
    x = M + SQ / 2 + k * SQ
    if X0 < x < X1:
        ax.text(x, M + SQ / 2 - 6, f"{f.lower()}8", fontsize=10, color="#8a6d1a", ha="center", va="center")
        ax.text(x, M + 1.5 * SQ - 6, f"{f.lower()}7", fontsize=10, color="#8a6d1a", ha="center", va="center")

# mounting holes + pilasters
for hx in HOLES_X:
    if X0 < hx < X1:
        ax.add_patch(Circle((hx, HOLE_IN), PIL_R, fc="#f3e1c8", ec="#8a5a1a", lw=0.8))
        ax.add_patch(Circle((hx, HOLE_IN), PAD_R, fc="white", ec="k", lw=0.8))
        ax.text(hx, HOLE_IN + PIL_R + 2.5, "M4 + pilaster Ø16", fontsize=7.5, ha="center", color="#8a5a1a")

# coils, keep-outs, readers (north half turned 180 deg: readers north of their coils)
for cx, cy in coils:
    ax.add_patch(Circle((cx, cy), COIL_EDGE, fc="#fbf0d0", ec=COIL, lw=1.2))
    ax.add_patch(Circle((cx, cy), COIL_EDGE - 3.0, fc="none", ec=COIL, lw=0.4))
    octagon(cx, cy, OCT_B, ec=COIL, lw=0.6, ls="--")
    octagon(cx, cy, OCT_F, ec=COIL, lw=0.6, ls=":")
    x0, y0, x1, y1 = CELL
    ax.add_patch(Rectangle((cx - x1, cy - y1), x1 - x0, y1 - y0, fc="#e4e0fa", ec=READ, lw=0.8))
    ax.text(cx, cy - (y0 + y1) / 2, "reader", fontsize=8, color=READ, ha="center", va="center")


def module(cx, top, color, label, ant_at_top=True, ls="-"):
    w, h = WROOM
    ax.add_patch(Rectangle((cx - w / 2, top), w, h, fc=color, alpha=0.18, ec=color, lw=1.6, ls=ls))
    ay = top if ant_at_top else top + h - ANT
    ax.add_patch(Rectangle((cx - w / 2, ay), w, ANT, fc="none", ec=color, lw=0.8, hatch="xx"))
    ax.text(cx, top + h / 2 + 2, label, fontsize=8, color=color, ha="center", va="center", weight="bold")


def nearest_coil_gap(x0, y0, x1, y1):
    best = 1e9
    for cx, cy in coils:
        dx = max(x0 - cx, 0, cx - x1); dy = max(y0 - cy, 0, cy - y1)
        best = min(best, math.hypot(dx, dy) - COIL_EDGE)
    return best


# Option A: board edge, mid-edge between the D/E pilasters (ledge notched under it)
cxA = M + 4 * SQ                      # 224, the d/e boundary
w, h = WROOM
module(cxA, 0.0, OK, "WROOM-1\n18 × 25.5")
ax.add_patch(Rectangle((cxA - w / 2 - 2, 0), w + 4, LEDGE, fc="none", ec=OK, lw=1.0, ls="--"))
ax.text(cxA + w / 2 + 3, 2.2, "notch in ledge", fontsize=7.5, color=OK, va="center")
ax.text(cxA - w / 2 - 1, -3.3, "antenna end at the board edge", fontsize=7.5, color=OK, ha="right", va="center")
gA = nearest_coil_gap(cxA - w / 2, 0, cxA + w / 2, h)
rd_r = cxA + SQ / 2 - CELL[2]          # left edge of e8's reader
rd_l = cxA - SQ / 2 - CELL[0]          # right edge of d8's reader
dim(rd_l, 20.5, cxA - w / 2, 20.5, f"{cxA - w / 2 - rd_l:.1f}", off=(0, -2.2), color=OK)
dim(cxA + w / 2, 20.5, rd_r, 20.5, f"{rd_r - cxA - w / 2:.1f}", off=(0, -2.2), color=OK)
dim(174 + PIL_R, 13.5, cxA - w / 2, 13.5, f"{cxA - w / 2 - 174 - PIL_R:.0f}", off=(0, 0), color="#8a5a1a")
dim(cxA + w / 2, 13.5, 274 - PIL_R, 13.5, f"{274 - PIL_R - cxA - w / 2:.0f}", off=(0, 0), color="#8a5a1a")

# Option B: the junction between d8/e8/d7/e7, in the middle of the board
cyB = M + SQ
module(cxA, cyB - h / 2, BAD, "WROOM-1\nat a junction", ant_at_top=False, ls="--")
corner = (cxA + w / 2, cyB + h / 2)
cc = (cxA + SQ / 2, cyB + SQ / 2)
dd = math.hypot(corner[0] - cc[0], corner[1] - cc[1]) - COIL_EDGE
ux, uy = (cc[0] - corner[0]), (cc[1] - corner[1]); n = math.hypot(ux, uy); ux, uy = ux / n, uy / n
dim(corner[0], corner[1], corner[0] + ux * dd, corner[1] + uy * dd, f"{dd:.1f}", off=(4.5, 0), color=BAD)
gB = nearest_coil_gap(cxA - w / 2, cyB - h / 2, cxA + w / 2, cyB + h / 2)

# general dimensions
cx8 = M + SQ / 2 + 3 * SQ             # d8 coil
cy8 = M + SQ / 2
dim(cx8 - COIL_EDGE, cy8 + 3, cx8 + COIL_EDGE, cy8 + 3, "coil Ø30", color=COIL)
dim(X1 - 16, 0, X1 - 16, M, "border 24", off=(-1, 0), color="k", ha="right")
dim(X1 - 3, 0, X1 - 3, M + SQ / 2 - COIL_EDGE, "edge → coil 34", off=(-1, 12), color="k", ha="right")
dim(M + 3 * SQ, M + 2 * SQ - 2, M + 4 * SQ, M + 2 * SQ - 2, "square 50", off=(0, 0), color="#666")

ax.text(X0 + 1, Y1 - 2,
        "Solid ring = coil copper (Ø30). Dashed octagon = bottom pour keep-out (3 mm), dotted = top (6 mm). "
        "Purple = reader cell (measured). Hatched = antenna end (approx.).\n"
        f"Edge spot: {gA:.1f} mm from the nearest coil, antenna at the edge, clear of pours. "
        f"Junction spot: {gB:.1f} mm from four coils, antenna buried in ground pour and coil copper.",
        fontsize=8.2, va="bottom")
plt.tight_layout()
p = os.path.join(OUT, "esp32-fit.png")
plt.savefig(p)
print(p, f"edge gap {gA:.1f} mm, junction gap {gB:.1f} mm, readers {cxA - w/2 - rd_l:.1f}/{rd_r - cxA - w/2:.1f} mm")
