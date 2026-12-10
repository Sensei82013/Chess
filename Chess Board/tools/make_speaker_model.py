"""KELIKING KLJ-01304T-08R07W SMD speaker, 3D model for KiCad (FreeCAD 0.21's Python, no GUI).

    & "C:\\Program Files\\FreeCAD 0.21\\bin\\python.exe" make_speaker_model.py <out.step>

From the KELIKING datasheet (spec 3.1, "C. Appearance drawing", tolerance ±0.5 mm):
body 13 x 13 mm, 4 mm tall, a cross-divided round sound port in the middle of the
top face, LEAD(+) / LEAD(-) at the two corners of one edge and the two dummy leads at
the other edge's corners, a (+) mark next to LEAD(+). Made by hand from the drawing,
not the maker's or EasyEDA's model.

Model frame = footprint Speaker_KELIKING_KLJ-01304T_13x13mm: origin at the body centre,
z = 0 on the board. KiCad's 3D Y points the other way to the footprint's, so the
footprint's pad 1 (LEAD+, at -5.7, +4.35) is at model (-5.7, -4.35).
"""
import os, sys
import FreeCAD as App
import Part
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from step_colours import export_coloured

out = sys.argv[1]
V = App.Vector
H = 4.0                                     # body height


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def disc(cx, cy, r, z0, z1):
    return Part.makeCylinder(r, z1 - z0, V(cx, cy, z0))


body = box(-6.5, 6.5, -6.5, 6.5, 0.0, H)
# corner recesses for the four leads (1.0 x 1.5 mm, 0.8 mm up the side), the leads sit in them
leads = []
for sx in (-1, 1):
    for sy in (-1, 1):
        x0, x1 = (5.5, 6.5) if sx > 0 else (-6.5, -5.5)
        y0, y1 = sy * 4.35 - 0.75, sy * 4.35 + 0.75
        body = body.cut(box(x0, x1, y0, y1, 0.0, 0.8))
        leads.append(box(x0, x1, y0, y1, 0.0, 0.8).cut(box(x0 + (0.0 if sx > 0 else 0.15), x1 - (0.15 if sx > 0 else 0.0),
                                                            y0, y1, 0.15, 0.8)))   # an L: foot + side wrap
# sound port: a Ø3 hole 0.8 deep, split into quarters by a 0.5 mm cross
port = disc(0, 0, 1.5, H - 0.8, H + 0.1).cut(box(-0.25, 0.25, -1.6, 1.6, H - 0.9, H + 0.2)).cut(
    box(-1.6, 1.6, -0.25, 0.25, H - 0.9, H + 0.2))
body = body.cut(port)
# back: the diaphragm/magnet disc shows as a shallow round recess
body = body.cut(disc(0, 0, 4.4, -0.1, 0.2))
# (+) mark beside LEAD(+), white, 0.02 mm proud of the top
mx, my = -4.3, -4.0
mark = disc(mx, my, 0.6, H, H + 0.02).cut(disc(mx, my, 0.45, H - 0.1, H + 0.1))
mark = mark.fuse(box(mx - 0.45, mx + 0.45, my - 0.07, my + 0.07, H, H + 0.02)).fuse(
    box(mx - 0.07, mx + 0.07, my - 0.45, my + 0.45, H, H + 0.02))

parts = [("body", body, (0.12, 0.12, 0.13)), ("mark", mark, (0.95, 0.95, 0.95))] + \
        [(f"lead{i + 1}", l, (0.82, 0.82, 0.84)) for i, l in enumerate(leads)]
n = export_coloured(parts, out)
print("wrote", out, n, "coloured solids")
