"""GCT USB4216-03-A USB-C receptacle, 3D model for KiCad (FreeCAD 0.21's Python, no GUI).

    & "C:\Program Files\FreeCAD 0.21\bin\python.exe" make_usbc_model.py <out.step>

Simplified from GCT's drawing (rev A2): stadium shell 8.94 x 3.26 mm, 6.5 mm deep, top mount,
mouth at the footprint's +Y edge (the board edge line), 16 SMD leads at the back and 4 shell legs.
Model frame = footprint USB_C_Receptacle_GCT_USB4216-03-A, z = 0 on the board; KiCad's 3D Y
points the other way to the footprint's, so the mouth faces model -Y.
"""
import os, sys
import FreeCAD as App
import Part
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from step_colours import export_coloured

out = sys.argv[1]
V = App.Vector
W, H, Y0, Y1 = 8.94, 3.26, -3.65, 2.85           # model y: mouth at -3.65


def stadium(w, h, y0, y1, z0):
    r = h / 2
    s = Part.makeBox(w - h, y1 - y0, h, V(-(w - h) / 2, y0, z0))
    for sx in (-1, 1):
        c = Part.makeCylinder(r, y1 - y0, V(sx * (w - h) / 2, y0, z0 + r), V(0, 1, 0))
        s = s.fuse(c)
    return s.removeSplitter()


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


shell = stadium(W, H, Y0, Y1, 0.0).cut(stadium(W - 0.5, H - 0.5, Y0 - 0.1, Y1 - 0.4, 0.25))
insul = stadium(W - 0.5, H - 0.5, Y1 - 1.6, Y1 - 0.4, 0.25)
insul = insul.fuse(box(-3.3, 3.3, Y0 + 0.6, Y1 - 1.5, H / 2 - 0.35, H / 2 + 0.35))   # tongue
legs = [box(sx * 5.095 - 0.5, sx * 5.095 + 0.5, -fy - 0.5, -fy + 0.5, 0.0, 0.25).fuse(
        box(min(sx * 4.3, sx * 4.8), max(sx * 4.3, sx * 4.8), -fy - 0.5, -fy + 0.5, 0.0, 1.0))
        for sx in (-1, 1) for fy in (1.55, -2.375)]
xs = [-3.2, -2.4, -1.75, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 1.75, 2.4, 3.2]
leads = [box(x - 0.12, x + 0.12, Y1 - 0.2, 3.4, 0.0, 0.15) for x in xs]
parts = [("shell", shell, (0.80, 0.80, 0.82)), ("insulator", insul, (0.10, 0.10, 0.10))] + \
        [(f"leg{i}", l, (0.80, 0.80, 0.82)) for i, l in enumerate(legs)] + \
        [(f"lead{i}", l, (0.85, 0.75, 0.45)) for i, l in enumerate(leads)]
n = export_coloured(parts, out)
print("wrote", out, n, "coloured solids")
