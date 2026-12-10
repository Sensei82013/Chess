"""Bishop component options: IRFP260N (TO-247-3, KiCad's model) with three heatsinks.

    "C:\\Program Files\\FreeCAD 0.21\\bin\\python.exe" make_bishop_heatsinks.py "<...>\\Chess Board"

Writes CAD/Concepts/Bishop heatsinks/<option>.step (MOSFET + heatsink as placed on the
piece PCB) and coarse meshes for the preview renders in _build/bishop_heatsinks/.

Coordinates: origin on the piece PCB's top surface, on its axis; Z up; the centre lead
on the axis; the MOSFET's metal tab faces +Y and the heatsink sits behind it.

Options (user, 2026-12-01: "show me all 3"):
  wurth_simple  Wurth WE-HTO 40902100191909, 19.05 x 19.05 x 9.65, M3 screw; turned so its
                screw hole is near its top, so it stays below the MOSFET's top
  wurth_curved  Wurth WE-HTO 40901100243007, 29.8 x 24.6 x 7 formed fins, M3 screw; its hole
                is 3.6 mm from one end, so the MOSFET is lifted 2.5 mm to keep it off the PCB
  aavid_maxclip Aavid/Boyd Max Clip M47098B011000G, 24.89 x 19.4 x 31.5, clipped on.
                NO maker model exists (DigiKey and Boyd offer none): this is an approximate
                model from the datasheet's outline (plate + 6 channel-cut fins)
"""
import os, sys, json
sys.path.append(r"C:\Program Files\FreeCAD 0.21\bin")
import FreeCAD, Part, MeshPart

V = FreeCAD.Vector
ROOT = sys.argv[1]
INBOX = os.path.join(ROOT, "PCBs", "lib", "inbox")
TO247 = r"C:\Program Files\KiCad\9.0\share\kicad\3dmodels\Package_TO_SOT_THT.3dshapes\TO-247-3_Vertical.step"
OUT = os.path.join(ROOT, "CAD", "Concepts", "Bishop heatsinks")
BUILD = os.path.join(ROOT, "_build", "bishop_heatsinks")
os.makedirs(OUT, exist_ok=True); os.makedirs(BUILD, exist_ok=True)

LEAD_X = 5.45                      # KiCad model: pin 1 at x 0, centre lead at 5.45
HOLE_Z = 19.10                     # TO-247 mounting hole centre (model z)
BACK_Y = 2.70                      # TO-247 back (metal tab) face


def mosfet(lift=0.0):
    s = Part.read(TO247)
    s.translate(V(-LEAD_X, 0, lift))
    return s


def wurth_simple():
    # A U-channel: 1.3 mm plate in XZ at y 0..1.3, two slotted flanges at x +-8.3..9.5 out to
    # y 9.65, M3 hole at z -3.81. Facing inwards (user, 2026-12-01): the flanges point back
    # over the MOSFET (16.65 mm between them, the TO-247 is 15.9 wide), the plate's inner
    # face on the tab, hole near the top.
    hs = Part.read(os.path.join(INBOX, "40902100191909.stp"))
    hs.rotate(V(0, 0, 0), V(1, 0, 0), 180)                        # flanges -> -Y, hole -> z +3.81
    hs.translate(V(0, BACK_Y + 1.3, HOLE_Z - 3.81))
    return mosfet(), hs, 0.0


def wurth_curved():
    hs = Part.read(os.path.join(INBOX, "40901100243007.stp"))   # plate in XY, depth +Z, hole at y 8.70
    hs.rotate(V(0, 0, 0), V(1, 0, 0), 90)                         # y -> z, depth -> -y
    hs.rotate(V(0, 0, 0), V(0, 0, 1), 180)                        # depth -> +y (behind the tab)
    lift = 2.5
    b = hs.BoundBox
    hs.translate(V(0, BACK_Y - b.YMin, HOLE_Z + lift - 8.70))
    return mosfet(lift), hs, lift


def aavid_maxclip():
    """Approximate Max Clip (M47098B011000G): 24.89 wide, 19.4 deep, 31.5 tall."""
    W, D, Hh, t = 24.89, 19.4, 31.5, 2.0
    z0 = 0.3
    plate = Part.makeBox(W, t, Hh, V(-W / 2, BACK_Y, z0))
    fins = []
    n = 6
    for k in range(n):
        x = -W / 2 + k * (W - 1.6) / (n - 1)
        fins.append(Part.makeBox(1.6, D - t, Hh, V(x, BACK_Y + t, z0)))
    hs = plate.multiFuse(fins)
    for zc in (z0 + Hh * 0.38, z0 + Hh * 0.68):                   # the channel cuts across the fins
        hs = hs.cut(Part.makeBox(W + 2, D - t - 3.0, 2.0, V(-W / 2 - 1, BACK_Y + t + 3.0, zc)))
    hs = hs.removeSplitter()
    return mosfet(), hs, 0.0


info = {}
for name, fn in (("wurth_simple", wurth_simple), ("wurth_curved", wurth_curved), ("aavid_maxclip", aavid_maxclip)):
    dev, hs, lift = fn()
    comp = Part.makeCompound([dev, hs])
    comp.exportStep(os.path.join(OUT, "IRFP260N+%s.step" % name))
    for part, sh in (("mosfet", dev), ("heatsink", hs)):
        MeshPart.meshFromShape(Shape=sh, LinearDeflection=0.08, AngularDeflection=0.4,
                               Relative=False).write(os.path.join(BUILD, "%s-%s.stl" % (name, part)))
    b = comp.BoundBox
    above = [z for z in (dev.BoundBox.ZMax, hs.BoundBox.ZMax)]
    info[name] = {"top_above_pcb": round(max(above), 2), "lift": lift,
                  "x": [round(b.XMin, 2), round(b.XMax, 2)], "y": [round(b.YMin, 2), round(b.YMax, 2)],
                  "heatsink_bottom": round(hs.BoundBox.ZMin, 2)}
    print(name, info[name])
json.dump(info, open(os.path.join(BUILD, "info.json"), "w"), indent=1)
