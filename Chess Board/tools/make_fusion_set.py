"""Bundle the saber pieces into one STEP assembly for Fusion 360 (or any CAD).

    "C:\Program Files\FreeCAD 0.21\bin\python.exe" make_fusion_set.py "<...>\Chess Board" [height]

Reads CAD/Pieces/<Piece>/[Short|Tall/]<piece>-<colour>-<section>.step and writes
CAD/Pieces/saber-set-<height>.step: one component per piece
("King White", ...) holding its sections (Top, Middle (316L), Bottom, Crown),
assembled, with white on one row and black on the row behind, 50 mm apart
(one board square).
"""
import os, sys
sys.path.append(r"C:\Program Files\FreeCAD 0.21\bin")
import FreeCAD, Part, Import

V = FreeCAD.Vector
root = sys.argv[1]
height = sys.argv[2] if len(sys.argv) > 2 else "standard"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths                                         # noqa: E402
out = os.path.join(paths.CAD_PIECES, "saber-set-%s.step" % height)
ORDER = ["king", "queen", "bishop", "knight", "rook", "pawn"]
LETTER = {"king": "K", "queen": "Q", "bishop": "B", "knight": "N", "rook": "R", "pawn": "P"}
SECTIONS = [("top", "Top"), ("middle", "Middle (316L)"), ("bottom", "Bottom"), ("crown", "Crown")]

doc = FreeCAD.newDocument("SaberSet")
top = doc.addObject("App::Part", "Saber_Set_" + height)
top.Label = "Saber chess set (%s)" % height
n = 0
for row, colour in enumerate(("white", "black")):
    for k, piece in enumerate(ORDER):
        part = doc.addObject("App::Part", "%s_%s" % (piece, colour))
        part.Label = "%s %s" % (piece.capitalize(), colour.capitalize())
        part.Placement.Base = V(50.0 * k, 60.0 * row, 0)
        top.addObject(part)
        for key, label in SECTIONS:
            d = paths.piece_dir("saber", height, piece)
            if key == "middle":                      # one shared middle per piece: "B-Middle"
                f = os.path.join(d, LETTER[piece] + "-Middle.step")
            else:                                    # "K-Top-Black" (user, 2026-11-22)
                f = os.path.join(d, "%s-%s-%s.step" % (LETTER[piece], key.capitalize(), colour.capitalize()))
            if not os.path.exists(f):
                continue
            sh = Part.read(f)
            obj = doc.addObject("Part::Feature", "%s_%s_%s" % (piece, colour, key))
            obj.Shape = sh
            obj.Label = "%s %s %s" % (piece.capitalize(), colour.capitalize(), label)
            part.addObject(obj)
            n += 1
doc.recompute()
Import.export([top], out)
print("wrote %s (%d bodies)" % (out, n))
