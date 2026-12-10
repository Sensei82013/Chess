"""IRFP260N + Wurth WE-HTO 40902100191909 with the MIDDLE LEAD BENT (user, 2026-12-06: "make a custom
step file for that mosfet so the middle leg goes angled and into the hole").

    "C:\Program Files\FreeCAD 0.21\bin\python.exe" make_bishop_bent_lead.py "<...>\Chess Board"

Takes the same MOSFET + heatsink as CAD/Concepts/Bishop heatsinks/IRFP260N+wurth_simple.step, cuts
away KiCad's straight middle lead below the body, and adds a lead that leaves the body straight down,
runs at an angle to BEND_Y (the piece PCB's moved middle pad) and then drops through the board.
Origin on the PCB top, centre lead on x 0.  The bend goes toward +Y of the model, which is -Y of the
KiCad footprint (the middle pad is at footprint y -4.9).  Writes PCBs/lib/ChessBoard.3dshapes/
IRFP260N_WE-HTO_40902100191909_bent.step."""
import os, sys
sys.path.append(r"C:\Program Files\FreeCAD 0.21\bin")
import FreeCAD, Part

V = FreeCAD.Vector
ROOT = sys.argv[1]
INBOX = os.path.join(ROOT, "PCBs", "lib", "inbox")
TO247 = r"C:\Program Files\KiCad\9.0\share\kicad\3dmodels\Package_TO_SOT_THT.3dshapes\TO-247-3_Vertical.step"
OUT = os.path.join(ROOT, "PCBs", "lib", "ChessBoard.3dshapes", "IRFP260N_WE-HTO_40902100191909_bent.step")

LEAD_X, HOLE_Z, BACK_Y = 5.45, 19.10, 2.70
BEND_Y = 4.9            # the middle pad's offset (footprint y -4.9)
Z_BODY = 4.3            # where KiCad's leads meet the body
Z_STRAIGHT = 0.9        # the lead is vertical again below this (a little above the board top)
W, T = 1.2, 0.6         # lead ribbon: 1.2 wide (x), 0.6 thick (y)
Z_BOT = -15.83

dev = Part.read(TO247)
dev.translate(V(-LEAD_X, 0, 0))
# remove the straight middle lead (and its shoulders) below the body
dev = dev.cut(Part.makeBox(4.6, 2.0, Z_BODY + 20.0, V(-2.3, -1.0, -20.0)))
# the bent lead: angled run in the YZ plane (extruded along x), then straight down
prof = [V(-W / 2, -T / 2, Z_BODY + 0.3), V(-W / 2, T / 2, Z_BODY + 0.3), V(-W / 2, BEND_Y + T / 2, Z_STRAIGHT),
        V(-W / 2, BEND_Y - T / 2, Z_STRAIGHT)]
ang = Part.Face(Part.makePolygon(prof + [prof[0]])).extrude(V(W, 0, 0))
# the shoulders KiCad draws just under the body (3 mm wide) stay a short stub in the cut: rebuild a 1.2 mm start
down = Part.makeBox(W, T, Z_STRAIGHT - Z_BOT + 0.3, V(-W / 2, BEND_Y - T / 2, Z_BOT))
lead = ang.fuse(down).removeSplitter()
dev = dev.fuse(lead).removeSplitter()

hs = Part.read(os.path.join(INBOX, "40902100191909.stp"))
hs.rotate(V(0, 0, 0), V(1, 0, 0), 180)
hs.translate(V(0, BACK_Y + 1.3, HOLE_Z - 3.81))
Part.makeCompound([dev, hs]).exportStep(OUT)
b = dev.BoundBox
print("wrote", OUT, "device y %.2f..%.2f z %.2f..%.2f solids %d valid %s" % (b.YMin, b.YMax, b.ZMin, b.ZMax, len(dev.Solids), dev.isValid()))
