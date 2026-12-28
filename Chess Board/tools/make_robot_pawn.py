"""The self-moving pawn, v1: every printed part and every bought part as a solid, plus a fit check.

    & "C:\\Program Files\\FreeCAD 0.21\\bin\\python.exe" "Chess Board\\tools\\make_robot_pawn.py"

Writes CAD/Pieces/Pawn/*.step, pawn-info.json, and preview meshes in _build/robot_pawn/ for
render_robot_pawn.py. mm; origin on the board's surface under the piece's centre, wheels on +-x, +y is forward.
Drive layout (two 8 mm steppers back to back, wheels straight on their shafts, 50 mm squares, ~31 mm piece)
follows DDeGonge/MiniBot (MIT licence), which has it running.
"""
import json, math, os, sys
sys.path.insert(0, r"C:\Program Files\FreeCAD 0.21\bin")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import FreeCAD, Part                       # noqa: E402
import Mesh, MeshPart                      # noqa: E402,F401
from FreeCAD import Vector as V            # noqa: E402
import paths                               # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "piece"))
import piece_geom as g                     # noqa: E402  (sizes shared with the two circuit boards)

OUT = os.path.join(paths.CAD_PIECES, "Pawn")
PRE = os.path.join(paths.BUILD, "robot_pawn")

# ---------------------------------------------------------------- sizes
R_OUT = 15.5                    # piece radius (31 mm): three abreast must fit two squares, see README
WHEEL_R, WHEEL_X, WHEEL_W = 6.0, 11.7, 2.2      # tyre radius under load, wheel centre, hub width
ORING_ID, ORING_CS = 9.0, 1.5
MOT_D, MOT_L, SHAFT_D, SHAFT_L = 8.0, 9.2, 0.8, 4.0     # PM08-2, vendor listings (measure a real one)
COIL_Z, COIL_T, COIL_R = g.COIL_Z, g.COIL_T, g.COIL_R     # coil PCB: underside height, thickness, radius
FELT_T = g.FELT_T                               # self-adhesive felt under the coil PCB: what the piece slides on
FERR_T = 0.2                                    # one layer of Laird MHLL12060-200, adhesive and film included
PCB_Z, PCB_T, PCB_R = g.DRIVE_Z, g.DRIVE_T, g.DRIVE_R     # drive PCB
CAP_D, CAP_L, CAP_UP = 10.0, 22.3, 1.5          # 5 F 2.7 V supercapacitor (longest of the two makes), raised so that low parts fit under it
FIT = 0.15                                      # per side, printed to bought part
SCREWS = g.SCREWS                               # M2 x 8 from below into the shell
IN_R, RIM_R = 14.3, 15.0                        # shell: inside, and outside where the bumper ring sits
LED_TIP, LED_L = 4.4, 4.5                       # line sensors: height of the lens tip, lens tip to flange
TABS = [34, 145, 221, -37]                      # the shell holds the drive PCB down here, clear of its parts (degrees)


def cyl(r, h, x=0, y=0, z=0, d=V(0, 0, 1)):
    return Part.makeCylinder(r, h, V(x, y, z), d)


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def rev(profile):
    w = Part.makePolygon([V(r, 0, z) for r, z in profile] + [V(profile[0][0], 0, profile[0][1])])
    return Part.Face(w).revolve(V(0, 0, 0), V(0, 0, 1), 360)


def slot(a, b, r, z0, z1):
    """a slot from a to b with round ends"""
    h = z1 - z0; ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])); L = math.dist(a, b)
    s = box(0, L, -r, r, 0, h).fuse(cyl(r, h)).fuse(cyl(r, h, L, 0))
    s.rotate(V(0, 0, 0), V(0, 0, 1), ang); s.translate(V(a[0], a[1], z0)); return s


def sph(r, z):
    return Part.makeSphere(r, V(0, 0, z))


# ---------------------------------------------------------------- bought parts
def bought():
    P = {}
    for s, n in ((1, "right"), (-1, "left")):
        ax = V(s, 0, 0)
        x0 = 0.15
        m = Part.makeCylinder(MOT_D / 2, MOT_L, V(s * x0, 0, WHEEL_R), ax)
        m = m.fuse(Part.makeCylinder(1.5, 0.8, V(s * (x0 + MOT_L), 0, WHEEL_R), ax))
        m = m.fuse(Part.makeCylinder(SHAFT_D / 2, SHAFT_L, V(s * (x0 + MOT_L), 0, WHEEL_R), ax))
        P["motor-" + n] = m
        P["tyre-" + n] = Part.makeTorus(ORING_ID / 2 + ORING_CS / 2 + 0.0, ORING_CS / 2, V(s * WHEEL_X, 0, WHEEL_R), ax)
    cut = [box(*sorted((q * x0, q * x1)), -h, h, 0, 3) for q in (1, -1) for x0, x1, h in g.WHEEL_SLOT]
    cut += [cyl(g.SCREW_HOLE, 3, x, y) for x, y in SCREWS] + [slot(p, q, g.LINE_SLOT_W / 2, 0, 3) for p, q in zip(g.LINE_LED, g.LINE_PT)]
    coil, ferr, felt = cyl(COIL_R, COIL_T, z=COIL_Z), cyl(13.4, FERR_T, z=COIL_Z + COIL_T), cyl(COIL_R, FELT_T, z=COIL_Z - FELT_T)
    for h in cut:
        coil, ferr, felt = coil.cut(h), ferr.cut(h), felt.cut(h)
    for q in (1, -1):
        for y in (g.CHG_PINS_Y, g.TAG_PINS_Y):
            coil = coil.cut(cyl(0.5, 3, q * g.PIN_PITCH / 2, y))
    for q in (1, -1):                                       # open to the rim: no slivers beside the wheels
        ferr = ferr.cut(box(*sorted((q * 10.1, q * 15)), -4.8, 4.8, 0, 3)); felt = felt.cut(box(*sorted((q * 9.9, q * 15)), -4.7, 4.7, 0, 3))
        for sy in (1, -1):                                  # room for the solder of the coil wires
            ferr = ferr.cut(cyl(1.1, 3, q * g.PIN_PITCH / 2, sy * 9.0))
    P["coil-pcb"], P["ferrite"], P["felt"] = coil, ferr, felt
    brd = os.path.join(paths.BUILD, "piece_boards", "Piece Drive.step")      # exported by piece/export_step.sh
    d = Part.Shape(); d.read(brd); d.translate(V(0, 0, PCB_Z))
    big = max(d.Solids, key=lambda k: k.BoundBox.XLength)
    P["main-pcb"] = big; P["chips"] = Part.makeCompound([k for k in d.Solids if not k.isSame(big)])
    P["supercap"] = cyl(CAP_D / 2, CAP_L, z=PCB_Z + PCB_T + CAP_UP)
    legs = []
    for x, y in ((q * g.PIN_PITCH / 2, y) for q in (1, -1) for y in (g.CHG_PINS_Y, g.TAG_PINS_Y)):
        legs.append(cyl(0.3, PCB_Z + PCB_T + 0.6 - COIL_Z, x, y, COIL_Z))
    P["coil-wires"] = Part.makeCompound(legs)
    for n, pts, r in (("line-led", g.LINE_LED, 1.5), ("line-sensor", g.LINE_PT, 1.5)):
        for k, (x, y) in enumerate(pts):
            b = Part.makeSphere(r, V(x, y, LED_TIP + r)).fuse(cyl(r, LED_L - r, x, y, LED_TIP + r)).fuse(cyl(1.9, 1.0, x, y, LED_TIP + LED_L))
            P["%s-%d" % (n, k + 1)] = b
    for k, (x, y) in enumerate(SCREWS):
        P["screw-%d" % (k + 1)] = cyl(1.0, 8.0, x, y, 2.05).fuse(cyl(1.75, 1.4, x, y, 0.65))   # McMaster 99461A916
    return P


# ---------------------------------------------------------------- printed parts
def hub(s, bore=None):
    """bore: the 0.8 mm shaft, or 2.1 mm to press over the small copper gear most of these motors are sold with"""
    x0 = WHEEL_X - WHEEL_W / 2
    h = Part.makeCylinder(5.0, WHEEL_W, V(s * x0, 0, WHEEL_R), V(s, 0, 0))
    h = h.cut(Part.makeTorus(ORING_ID / 2 + ORING_CS / 2, ORING_CS / 2 + 0.02, V(s * WHEEL_X, 0, WHEEL_R), V(1, 0, 0)))
    return h.cut(Part.makeCylinder((bore or SHAFT_D) / 2, 10, V(s * 9, 0, WHEEL_R), V(s, 0, 0)))   # ream to a press fit


def chassis():
    z0, z1, zm = COIL_Z + COIL_T + FERR_T + 0.1, PCB_Z - 0.05, 10.2
    zl = LED_TIP + LED_L                                         # the sensors' flanges rest here
    c = cyl(13.4, 2.1, z=z0)                                     # floor plate
    c = c.fuse(box(-9.9, 9.9, -5.6, 5.6, z0, zm))                # motor cradle
    for q in (1, -1):                                           # towers: carry the drive PCB, and guide the coil wires
        c = c.fuse(box(-3.0, 3.0, *sorted((q * 5.0, q * 11.6)), z0, z1))
    t = MOT_D / 2 + FIT
    c = c.cut(Part.makeCylinder(t, 30, V(-15, 0, WHEEL_R), V(1, 0, 0)))
    c = c.cut(box(-15, 15, -t + 0.25, t - 0.25, WHEEL_R, 20))    # motors drop in from above, 0.25 lip each side
    c = c.fuse(box(-0.12, 0.12, -4.5, 4.5, z0, 5.0))             # stop between the motors
    for a, b in zip(g.LINE_LED, g.LINE_PT):                      # a block for each LED and its sensor
        c = c.fuse(slot(a, b, 2.4, z0, zl).common(cyl(13.4, 30)))
    for s in (1, -1):                                           # wheel wells
        c = c.cut(box(*sorted((s * 10.1, s * 16)), -6.9, 6.9, 0, 20))
    for x, y in SCREWS:
        c = c.cut(cyl(1.15, 30, x, y, 0))
        a = math.atan2(y, x)
        n = box(-2.75, 6, -2.75, 2.75, z0 + 2.1, 20)
        n.rotate(V(0, 0, 0), V(0, 0, 1), math.degrees(a)); n.translate(V(x, y, 0))
        c = c.cut(n)
    for a, b in zip(g.LINE_LED, g.LINE_PT):                      # light path below, separate bores above it
        c = c.cut(slot(a, b, 1.35, 0, 3.0)).cut(cyl(1.35, LED_TIP + 0.1, *a, 0)).cut(cyl(1.1, LED_TIP + 0.1, *b, 0))   # wall between them from 3 mm up
        for x, y in (a, b):
            c = c.cut(cyl(1.5 + 0.12, 20, x, y, LED_TIP - 0.4)).cut(cyl(2.05, 20, x, y, zl))
    for q in (1, -1):
        for y in (g.CHG_PINS_Y, g.TAG_PINS_Y):
            c = c.cut(cyl(0.65, 30, q * g.PIN_PITCH / 2, y, 0)).cut(Part.makeCone(1.5, 0.65, 0.9, V(q * g.PIN_PITCH / 2, y, z0 - 0.01)))
    return c.removeSplitter()


def bumper():
    """soft ring (TPU) round the foot: the only thing a tipped piece can knock the board with"""
    b = rev([(15.0, 0.55), (15.2, 0.55), (R_OUT, 0.95), (R_OUT, 3.6), (RIM_R + 0.1, 3.6), (RIM_R + 0.1, COIL_Z + COIL_T + 0.05), (15.0, COIL_Z + COIL_T + 0.05)])
    return b


def shell():
    zb = COIL_Z + COIL_T + 0.05
    zt = PCB_Z + PCB_T; zc = zt + CAP_UP + CAP_L                 # top of the drive PCB, top of the supercapacitor
    e = zc - 31.4                                               # v0 numbers, moved up with the capacitor
    # outside: drum, 45 degree shoulder, waist, collar, head
    outer = rev([(0, zb), (RIM_R, zb), (RIM_R, 3.65), (R_OUT, 3.65 + 0.5), (R_OUT, zt + 2.2), (7.9, zt + 9.8), (6.8, zt + 13.2), (6.8, 28.0 + e), (9.4, 30.6 + e), (9.4, 32.0 + e),
                 (6.8, 33.4 + e), (0, 33.4 + e)])
    outer = outer.fuse(sph(8.4, 39.2 + e))
    inner = rev([(0, zb - 1), (IN_R, zb - 1), (IN_R, zt + 1.75), (5.45, zt + 10.6), (5.45, 32.2 + e), (0, 37.65 + e)])
    s = outer.cut(inner)
    for a in TABS:                                              # four tabs hold the drive PCB down
        t = box(12.7, IN_R + 0.4, -1.3, 1.3, zt + 0.05, zt + 3.4)
        t.rotate(V(0, 0, 0), V(0, 0, 1), a); s = s.fuse(t.common(outer))
    for x, y in SCREWS:                                         # screw bosses, corbelled off the wall
        a = math.degrees(math.atan2(y, x)); r = math.hypot(x, y)
        b = box(r - 2.3, IN_R + 0.3, -2.3, 2.3, 2.15, zt + 5.0)
        w = Part.Face(Part.makePolygon([V(r - 3, -4, 1), V(IN_R + 1.2, -4, 1), V(IN_R + 1.2, -4, 2.15), V(r - 3, -4, 2.15 + IN_R + 1.2 - r + 3),
                                       V(r - 3, -4, 1)])).extrude(V(0, 8, 0))
        b = b.cut(w)
        b.rotate(V(0, 0, 0), V(0, 0, 1), a)
        b = b.common(outer)
        s = s.fuse(b).cut(cyl(0.85, 9.5, x, y, 0.5 + 1.55))      # M2 self-tapping
    for q in (1, -1):                                           # tyre clearance
        s = s.cut(Part.makeCylinder(WHEEL_R + 0.5, 14.35 - 9.9, V(q * 9.9, 0, WHEEL_R), V(q, 0, 0)).common(
            cyl(14.35, 30, z=0)))
    return s.removeSplitter()


# ---------------------------------------------------------------- build, check, write
DENS = {"motor": None, "tyre": 1.15, "coil-pcb": 1.9, "ferrite": 3.5, "main-pcb": 1.9, "chips": 3.0, "coil-wires": 7.9,
        "screw": 7.9, "felt": 0.25, "line": 1.2}
FIXED = {"motor": 2.4, "supercap": 2.3}            # g each, ESTIMATES: weigh the real parts
PRINT = 1.24                                       # PLA, solid


def main():
    os.makedirs(OUT, exist_ok=True); os.makedirs(PRE, exist_ok=True)
    B = bought()
    A = {"Shell": shell(), "Chassis": chassis(), "Hub-right": hub(1), "Hub-left": hub(-1),
         "Bumper": bumper()}
    allp = dict(B); allp.update(A)
    bad = []
    for n, s in A.items():
        if not s.isValid() or len(s.Solids) != 1:
            bad.append("%s: valid %s, %d solids" % (n, s.isValid(), len(s.Solids)))
    names = sorted(allp)
    OKAY = {("Hub", "motor"), ("Shell", "screw"), ("Hub", "tyre")}     # press fits / threads
    clash = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if not allp[a].BoundBox.intersect(allp[b].BoundBox):
                continue
            v = allp[a].common(allp[b]).Volume
            if v > 0.02:
                k = tuple(sorted((a.split("-")[0], b.split("-")[0]), key=lambda t: (t[0].islower(), t)))
                clash.append((a, b, round(v, 2), "intended" if k in OKAY else "CLASH"))
    m = cz = 0.0; masses = {}
    for n, s in allp.items():
        stem = n.split("-")[0]
        g = PRINT * s.Volume / 1000 if n in A else FIXED.get(stem) or FIXED.get(n) or \
            next(d for k, d in DENS.items() if n.startswith(k) and d) * s.Volume / 1000
        c = s.CenterOfMass if hasattr(s, "CenterOfMass") else s.Solids[0].CenterOfMass
        masses[n] = round(g, 2); m += g; cz += g * c.z
    cz /= m
    info = {"height": round(allp["Shell"].BoundBox.ZMax, 1), "diameter": round(allp["Shell"].BoundBox.XLength, 1),
            "mass_g": round(m, 1), "centre_of_mass_z": round(cz, 1),
            "topples_past_deg": round(math.degrees(math.atan2(R_OUT - 0.2, cz - 0.55)), 1), "masses": masses,
            "clashes": clash, "problems": bad}
    # running clearance round the wheels, and of everything above the board
    turn = Part.makeCompound([A["Hub-right"], B["tyre-right"]])          # both are round, so this covers every angle
    info["wheel_clearance_mm"] = {n: round(turn.distToShape(allp[n])[0], 2) for n in
                                  ("Shell", "Chassis", "coil-pcb", "ferrite", "felt", "main-pcb", "Bumper")}
    info["lowest_point_mm"] = {n: round(allp[n].BoundBox.ZMin, 2) for n in
                               ("felt", "Bumper", "screw-1", "coil-pcb", "Shell")}
    info["can_be_lifted_off"] = "two M2 screws from below; the shell then comes off and another top fits"
    json.dump(info, open(os.path.join(OUT, "pawn-info.json"), "w"), indent=1)
    A["Shell"].exportStep(os.path.join(OUT, "Pawn-Shell.step"))
    A["Chassis"].exportStep(os.path.join(OUT, "Pawn-Chassis.step"))
    h = A["Hub-right"].copy(); h.rotate(V(0, 0, 0), V(0, 1, 0), -90)
    h.translate(V(0, 0, 0) - V(h.BoundBox.Center.x, h.BoundBox.Center.y, h.BoundBox.ZMin))
    h.exportStep(os.path.join(OUT, "Pawn-Wheel.step"))
    for bore, n in ((2.1, "Pawn-Wheel-for-gear"), (1.9, "Pawn-Wheel-for-1.8mm-gear")):     # gears of 2.0 and 1.8 mm
        h = hub(1, bore); h.rotate(V(0, 0, 0), V(0, 1, 0), -90)
        h.translate(V(0, 0, 0) - V(h.BoundBox.Center.x, h.BoundBox.Center.y, h.BoundBox.ZMin))
        h.exportStep(os.path.join(OUT, n + ".step"))
    A["Bumper"].exportStep(os.path.join(OUT, "Pawn-Bumper-TPU.step"))
    B["felt"].exportStep(os.path.join(OUT, "Pawn-Felt-pattern.step"))
    for f in os.listdir(PRE):
        os.remove(os.path.join(PRE, f))
    for n, s in allp.items():
        MeshPart.meshFromShape(Shape=s, LinearDeflection=0.05, AngularDeflection=0.2).write(os.path.join(PRE, n + ".stl"))
    print(json.dumps(info, indent=1))
    return allp


if __name__ == "__main__":
    parts = main()
    import step_colours
    if hasattr(step_colours, "export_coloured"):
        WHITE, BLACK, STEEL, GREY = (0.93, 0.93, 0.91), (0.06, 0.06, 0.07), (0.75, 0.76, 0.78), (0.35, 0.36, 0.38)
        col = lambda n: (WHITE if n == "Shell" else GREY if n in ("Chassis", "Bumper") or n.startswith("Hub") else
                         STEEL if n.startswith(("motor", "screw", "coil-wires")) else (0.12, 0.25, 0.55) if n == "supercap" else BLACK)
        try:
            step_colours.export_coloured([(n, b.copy(), col(n)) for n, s in parts.items() for b in s.Solids], os.path.join(OUT, "Pawn-Assembly.step"))
        except Exception as e:
            print("coloured export failed (%s), plain STEP written" % e)
            Part.makeCompound(list(parts.values())).exportStep(os.path.join(OUT, "Pawn-Assembly.step"))
