"""Hroparts TYPE-C-31-M-12 (LCSC C165948) USB-C receptacle, 3D model for KiCad (FreeCAD 0.21's Python, no GUI).

    & "C:\\Program Files\\FreeCAD 0.21\\bin\\python.exe" make_usbc_hro_model.py <out.step>

Simplified from the maker's drawing: stadium shell 8.94 x 3.26 mm, 7.35 mm deep, top mount, mouth at
the footprint's +3.65 y edge, 12 SMD tails at the back (pad row 6.29-7.43 behind the drawing's PCB
edge), 4 shell legs (0.2 thick, 0.8 front / 1.1 rear wide, 1.01 below the body) and 2 locating pegs
(dia 0.5, 1.0 long) at the footprint's holes. Model frame = footprint
USB_C_Receptacle_HRO_TYPE-C-31-M-12, z = 0 on the board; KiCad's 3D Y points the other way to the
footprint's, so the mouth faces model -Y.
"""
import os, sys
import FreeCAD as App
import Part
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from step_colours import export_coloured

out = sys.argv[1]
V = App.Vector
W, H, Y0, Y1 = 8.94, 3.26, -3.65, 3.70           # model y: mouth at -3.65, rear at +3.70 (7.35 deep)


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


def leg(sx, fy, wl):
    # plate in the YZ plane, 0.2 thick, x = sx * 4.325, centred at footprint y = fy (model y = -fy)
    return box(sx * 4.325 - 0.1, sx * 4.325 + 0.1, -fy - wl / 2, -fy + wl / 2, -1.01, 0.8)


legs = [leg(sx, fy, wl) for sx in (-1, 1) for fy, wl in ((1.05, 0.8), (-3.11, 1.1))]
xs = [-3.2, -2.4, -1.75, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 1.75, 2.4, 3.2]
leads = [box(x - 0.12, x + 0.12, Y1 - 0.2, 4.2, 0.0, 0.15) for x in xs]
pegs = [Part.makeCylinder(0.25, 1.0, V(sx * 2.89, 2.61, -1.0), V(0, 0, 1)) for sx in (-1, 1)]
parts = [("shell", shell, (0.80, 0.80, 0.82)), ("insulator", insul, (0.10, 0.10, 0.10))] + \
        [(f"leg{i}", l, (0.80, 0.80, 0.82)) for i, l in enumerate(legs)] + \
        [(f"peg{i}", p, (0.10, 0.10, 0.10)) for i, p in enumerate(pegs)] + \
        [(f"lead{i}", l, (0.85, 0.75, 0.45)) for i, l in enumerate(leads)]
n = export_coloured(parts, out)
print("wrote", out, n, "coloured solids")
