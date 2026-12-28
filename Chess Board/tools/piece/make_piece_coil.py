"""Builds PCBs/product/Piece Coil/Piece Coil.kicad_pcb from its schematic's netlist and piece_geom.py. KiCad's Python."""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import pcbnew, paths, piece_geom as g                                    # noqa: E401,E402
from board_util import MM, P, new_board, add_parts, circle, seg, track, via, capsule, silk, finish   # noqa: E402

NAME = "Piece Coil"
b = new_board(NAME, thickness=g.COIL_T)
fps = add_parts(b, NAME, {"L1": (0, 0, 0), "L2": (0, 0, 0)})
for net, (top, v, bot), w in (("/CHG_1", g.charge_paths(), g.CHG_W), ("/TAG_1", g.tag_paths(), g.TAG_W)):
    track(b, top, net, pcbnew.F_Cu, w); via(b, *v, net); track(b, bot, net, pcbnew.B_Cu, w)
circle(b, 0, 0, g.COIL_R)
for s in (1, -1):                                           # wheel slots, one closed outline each
    (x0, x1, h), (x2, x3, h2) = g.WHEEL_SLOT
    pts = [(x0, h), (x1, h), (x1, h2), (x3, h2), (x3, -h2), (x1, -h2), (x1, -h), (x0, -h)]
    for a, c in zip(pts, pts[1:] + pts[:1]):
        seg(b, (s * a[0], a[1]), (s * c[0], c[1]))
for x, y in g.SCREWS:
    circle(b, x, y, g.SCREW_HOLE)
for a, c in zip(g.LINE_LED, g.LINE_PT):
    capsule(b, a, c, g.LINE_SLOT_W / 2)
silk(b, "FRONT", 0, 11.4, 1.0)
silk(b, "CHARGE", 0, -11.4, 1.0); silk(b, "TAG", 0, 7.3, 1.0)

for f in fps.values():
    f.Reference().SetVisible(False)
finish(b, NAME)
