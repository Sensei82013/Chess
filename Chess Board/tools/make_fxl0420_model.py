"""cjiang FXL0420 (moulded power inductor) 3D model for KiCad (FreeCAD 0.21's Python, no GUI).

    & "C:\\Program Files\\FreeCAD 0.21\\bin\\python.exe" make_fxl0420_model.py <out.step>

From cjiang's FXL series specification (LCSC C167207 datasheet, "4. Dimensions"):
FXL0420 body A 4.4 +-0.35 (along the terminals) x B 4.2 +-0.25, C 2.0 mm max tall,
terminals D 0.8 +-0.3 deep at each end, E 2.0 +-0.3 wide. Drawn at the maximum
height (2.0 mm), because the post's magnets sit right under the tiles' L1.
Model frame = footprint L_cjiang_FXL0420: origin at the body centre, z = 0 on the
board, terminals along X. Colours are written into the STEP as styled items
(step_colours.py), because FreeCAD without its GUI exports none.
"""
import os, sys
import FreeCAD as App
import Part
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from step_colours import export_coloured

out = sys.argv[1]
V = App.Vector
A, B, C, D, E, T = 4.4, 4.2, 2.0, 0.8, 2.0, 0.05     # T: terminal thickness under/outside the body


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


body = box(-A / 2, A / 2, -B / 2, B / 2, T, C)
body = body.makeFillet(0.15, [e for e in body.Edges if abs(e.BoundBox.ZLength - (C - T)) < 1e-6])   # rounded vertical corners
terms = []
for s in (-1, 1):
    x_out = s * A / 2
    bottom = box(min(x_out, x_out - s * D), max(x_out, x_out - s * D), -E / 2, E / 2, 0.0, T)
    end = box(min(x_out, x_out + s * T), max(x_out, x_out + s * T), -E / 2, E / 2, 0.0, 0.9)
    terms.append(bottom.fuse(end).removeSplitter())
parts = [("body", body, (0.22, 0.22, 0.24))] + \
        [(f"pin{i + 1}", t, (0.80, 0.80, 0.82)) for i, t in enumerate(terms)]
n = export_coloured(parts, out)
print("wrote", out, n, "coloured solids")
