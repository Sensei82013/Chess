"""Pawn components (user, 2026-12-06: "a big and colorful Zener diode ... ECG5278A and another example
with the BZX85C ... stand up vertically like the picture"): two hand-made STEP models, no maker model
found.  FreeCAD 0.21 Python:

    "C:\Program Files\FreeCAD 0.21\bin\python.exe" make_pawn_zeners.py "<...>\Chess Board"

Frame: origin on the piece PCB's top surface, z up.  APPROXIMATE (the NTE datasheet outline wasn't
readable): ECG5278A = NTE5278A, 50 W 56 V zener, JEDEC DO-5 / DO-203AB stud case: hex 17.5 mm across
flats x 6.4, round body 13.5 x 10.6 above it, top terminal lug and a 2.4 mm flexible lead going up.
Stands on its hex face on the board (the stud is left off: a stud through the board would sit under
the magnet inductor).  Model origin = the case's axis.
BZX85C56 = Vishay 1.3 W 56 V glass zener, DO-41: 2.6 x 4.1 mm body (RS listing), 0.8 mm leads, red
body with bands.  Stands on one lead, 1 mm off the board, the other lead arching over and down into a
second hole 5.08 mm away.  Model origin = pad 1 (the straight lead).
Writes PCBs/lib/ChessBoard.3dshapes/ECG5278A.step and BZX85C_vertical.step."""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(r"C:\Program Files\FreeCAD 0.21\bin")
import FreeCAD as App
import Part
from step_colours import export_coloured

V = App.Vector
OUT = os.path.join(os.path.abspath(sys.argv[1]), "PCBs", "lib", "ChessBoard.3dshapes")
STEEL, COPPER, RED, BLACK, WHITE, BLUE = (0.78, 0.79, 0.82), (0.78, 0.47, 0.25), (0.80, 0.08, 0.06), (0.06, 0.06, 0.07), (0.95, 0.95, 0.93), (0.10, 0.30, 0.85)


def cyl(r, z0, z1, x=0, y=0):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0))


# ---- ECG5278A (DO-5) ----------------------------------------------------------------------------
AF, HEX_H = 17.5, 6.4
rc = AF / math.sqrt(3)
hexa = Part.Face(Part.makePolygon([V(rc * math.cos(math.radians(60 * i)), rc * math.sin(math.radians(60 * i)), 0) for i in range(7)])).extrude(V(0, 0, HEX_H))
hexa = hexa.common(Part.makeCone(rc + 0.5, rc - 1.8, HEX_H, V(0, 0, 0)).fuse(cyl(rc + 0.5, 0, HEX_H * 0.6)))  # softly chamfered top corners
body = cyl(6.75, HEX_H, 17.0).fuse(cyl(7.3, HEX_H, HEX_H + 1.0)).fuse(cyl(5.2, 17.0, 17.8))
body = body.fuse(cyl(7.4, 11.5, 12.3)).cut(cyl(8.5, 11.5, 12.3).cut(cyl(7.0, 11.5, 12.3)))   # a rolled bead round the case
lug = cyl(3.2, 17.8, 19.8)
lead_a = cyl(1.2, 19.8, 31.0)
lead_b = Part.makeSphere(1.2, V(0, 0, 31.0))
ecg = [("hex", hexa, STEEL), ("case", body, STEEL), ("lug", lug, COPPER), ("lead", lead_a.fuse(lead_b), COPPER)]
n = export_coloured(ecg, os.path.join(OUT, "ECG5278A.step"))
print("ECG5278A", n, "solids; height", round(31 + 1.2, 1), "mm")

# ---- standing axial zeners -------------------------------------------------------------------------
ORANGE, GREY = (0.95, 0.45, 0.05), (0.62, 0.63, 0.66)


def standing_axial(out_name, body_d, body_l, lead_r, pitch, body_col, bands, z0=1.0):
    """Axial diode standing on lead 1 (model origin), the other lead arching over into a hole `pitch` away.
    bands: [(z from the body bottom, z to, colour)]"""
    z1 = z0 + body_l
    parts = [("body", cyl(body_d / 2, z0, z1), body_col)]
    for k, (a, b, col) in enumerate(bands):
        parts.append(("band%d" % k, cyl(body_d / 2 + 0.03, z0 + a, z0 + b), col))
    zc = z1 + 1.2
    path = Part.Wire([Part.makeLine(V(0, 0, -2.6), V(0, 0, zc)),
                      Part.Arc(V(0, 0, zc), V(pitch / 2, 0, zc + pitch / 2), V(pitch, 0, zc)).toShape(),
                      Part.makeLine(V(pitch, 0, zc), V(pitch, 0, -2.6))])
    prof = Part.Wire(Part.makeCircle(lead_r, V(0, 0, -2.6), V(0, 0, 1)))
    lead = path.makePipeShell([prof], True, True)
    lead = Part.Solid(lead) if lead.ShapeType != "Solid" else lead
    parts.insert(1, ("lead", lead, STEEL))
    n = export_coloured(parts, os.path.join(OUT, out_name))
    print(out_name, n, "solids; top", round(zc + pitch / 2 + lead_r, 1), "mm")


# BZX85C56: Vishay glass DO-41, 2.6 x 4.1 mm body, 0.8 mm leads, 5.08 mm pitch (user, 2026-12-06: orange
# glass with black bands, "if they have it": the body colour is NOT confirmed for the real part)
standing_axial("BZX85C_vertical.step", 2.6, 4.1, 0.4, 5.08, ORANGE,
               [(0.5, 1.0, BLACK), (3.0, 4.1, BLACK)])
# 1N5349B (the user's photo): 12 V 5 W, onsemi case 017AA / DO-201AE, black body, grey cathode band.  Body
# 5.2 x 8.9 and 1.2 mm leads are approximate (typical outline, the datasheet drawing wasn't readable).
standing_axial("1N5349B_vertical.step", 5.2, 8.9, 0.6, 10.16, (0.05, 0.05, 0.06), [(0.0, 1.8, GREY)])
