"""INGHAi GSPK351607BOX-8R1W-L100 boxed speaker on two wire pads, 3D model for KiCad.

    & "C:\\Program Files\\FreeCAD 0.21\\bin\\python.exe" make_speaker_box_model.py <out.step>

Drawn by hand from the appearance drawing in the datasheet (LCSC C46961947): a 35 x 16 x 7 mm sealed
box with the sound face on top and a small tab at the far end. The two wires are drawn cut and soldered
to the footprint's pads (the part ships with 100 mm bare wires). Approximate, not the maker's model.

Model frame = footprint Speaker_GSPK351607BOX_WirePads: origin at the box centre, z = 0 on the board.
KiCad's 3D Y points the other way to the footprint's, so the footprint's pads (y +24) are at model y -24.
"""
import os, sys
import FreeCAD as App
import Part
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from step_colours import export_coloured

V = App.Vector
W, L, H = 16.0, 35.0, 7.0
PAD_X, PAD_Y = 1.75, -24.0


def rbox(x0, x1, y0, y1, z0, z1, r=1.0):
    s = Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))
    return s.makeFillet(r, [e for e in s.Edges if abs(e.Vertexes[0].Z - e.Vertexes[1].Z) > 1e-6])


def wire(pts, r=0.45):
    s = Part.makeSphere(r, V(*pts[0]))
    for a, b in zip(pts, pts[1:]):
        a, b = V(*a), V(*b)
        s = s.fuse(Part.makeCylinder(r, (b - a).Length, a, b - a)).fuse(Part.makeSphere(r, b))
    return s.removeSplitter()


body = rbox(-W / 2, W / 2, -L / 2, L / 2, 0, H)
body = body.fuse(rbox(-2, 2, L / 2 - 0.5, L / 2 + 2.0, 0, 1.5, 0.8)).removeSplitter()
body = body.cut(rbox(-3.8, 3.8, -15.5, 15.5, H - 1.0, H + 0.1, 2.0))
grille = rbox(-3.7, 3.7, -15.4, 15.4, H - 1.0, H - 0.4, 1.9)
wires = [wire([(sx * 2.2, -L / 2 + 0.3, 3.0), (sx * 2.0, -19.5, 2.2), (sx * PAD_X, PAD_Y + 1.6, 0.5),
               (sx * PAD_X, PAD_Y - 0.6, 0.5)]) for sx in (1, -1)]           # +x is pad 1, the red wire
body = max(body.cut(wires[0]).cut(wires[1]).Solids, key=lambda s: s.Volume)
parts = [("body", body, (0.11, 0.11, 0.12)), ("grille", grille, (0.45, 0.45, 0.47)),
         ("red", wires[0], (0.80, 0.10, 0.08)), ("black", wires[1], (0.03, 0.03, 0.03))]
out = sys.argv[1]
print("wrote", out, export_coloured([(n, s.Solids[0], c) for n, s, c in parts], out), "coloured solids")
