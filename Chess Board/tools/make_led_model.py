"""SK6812SIDE-A 3D model for KiCad (FreeCAD 0.21's Python, no GUI).

    & "C:\\Program Files\\FreeCAD 0.21\\bin\\python.exe" make_led_model.py <out.step>

From the OPSCO datasheet (SK6812SIDE-A-012 rev B/2, mechanical dimensions):
body 4.0 x 1.6 mm on the board, 2.0 mm tall, lens on one 4.0 x 2.0 face,
4 terminals 0.75 deep along the back edge (widths 0.75 / 0.6 / 0.35 / 0.65).
Model frame = footprint LED_SK6812SIDE-A: origin at the body centre, z = 0 on
the board, the lens toward footprint +Y, i.e. model -Y (KiCad's 3D Y points
the other way). Colours are written into the STEP as styled items, because
FreeCAD without its GUI exports none.
"""
import os, sys
import FreeCAD as App
import Part
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from step_colours import export_coloured

out = sys.argv[1]
V = App.Vector


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


body = box(-2.0, 2.0, -0.8, 0.8, 0.05, 2.0)
# lens window recessed 0.1 mm into the front face
lens_cut = box(-1.75, 1.75, -0.8, -0.7, 0.3, 1.8)
body = body.cut(lens_cut)
lens = box(-1.75, 1.75, -0.78, -0.7, 0.3, 1.8)
terms = [box(x0, x1, 0.05, 0.8, 0.0, 0.3) for x0, x1 in
         ((-2.0, -1.256), (-0.705, -0.105), (0.446, 0.796), (1.344, 1.994))]
parts = [("body", body, (0.93, 0.93, 0.91)), ("lens", lens, (1.0, 0.97, 0.80))] + \
        [(f"pin{i + 1}", t, (0.80, 0.80, 0.82)) for i, t in enumerate(terms)]
n = export_coloured(parts, out)
print("wrote", out, n, "coloured solids")
