"""Build the piece PCBAs (user, 2026-12-06): one 17 mm round board per piece type with its
power component on top and an SMT inductor (the chess board's magnet target) on the bottom.

    python make_piece_pcbas.py "<...>\\Chess Board" [--force] [--no-render]

Writes PCBs/product/Piece <Name>/ (board, project, renders).  Rook: Rubycon 16PX10000MEFC16X31.5;
knight: Wurth 7447075 (leads bent in, see PIECES); bishop: IRFP260N with the Wurth WE-HTO heatsink;
queen / king: STM32 in LQFP-32 (an LQFP-64's pads can't fit inside 12.7 mm), the king with a
finned heatsink.  Pawn: no component chosen yet.  Board-only (no schematic nets: the pieces are
aesthetic, nothing is powered).  Footprints for the narrowed pad patterns are written to the
project library.  Run with KiCad 9's python."""
import math, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from kicad_common import MM, LIB_NAME, Art, circle, save, write_project, lib_paths
import paths

ROOT = os.path.abspath(sys.argv[1])
FORCE = "--force" in sys.argv
RENDER = "--no-render" not in sys.argv
CLI = os.path.join(os.path.dirname(sys.executable), "kicad-cli.exe")
LP = lib_paths(ROOT)
KI = r"C:\Program Files\KiCad\9.0\share\kicad\footprints"
MODEL = "${KIPRJMOD}/../../lib/ChessBoard.3dshapes/"        # product/Piece <Name>/ is two below PCBs/
DIA, R, C = 17.0, 8.5, (100.0, 100.0)
CU_EDGE = 0.5


def load(libdir, name):
    fp = pcbnew.FootprintLoad(libdir, name)
    assert fp is not None, (libdir, name)
    return fp


def set_models(fp, models):
    """models: [(file, (x, y, z) offset, (rx, ry, rz) rotate)]"""
    fp.Models().clear()
    for f, off, rot in models:
        m = pcbnew.FP_3DMODEL()
        m.m_Filename = MODEL + f
        m.m_Offset = pcbnew.VECTOR3D(*off)
        m.m_Rotation = pcbnew.VECTOR3D(*rot)
        m.m_Scale = pcbnew.VECTOR3D(1, 1, 1)
        fp.Models().push_back(m)


def library_fp(src_lib, src_name, new_name, pads=None, models=None, descr="", shift=None, moves=None):
    """Copy a footprint into the project library with new pad positions/sizes/models.
    pads: {number: (x, y, size, drill)} in mm."""
    fp = load(src_lib, src_name)
    for p in fp.Pads():
        if pads and p.GetNumber() in pads:
            x, y, size, drill = pads[p.GetNumber()]
            p.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
            p.SetSize(pcbnew.VECTOR2I(MM(size), MM(size)))
            p.SetDrillSize(pcbnew.VECTOR2I(MM(drill), MM(drill)))
    if shift:
        for p in fp.Pads():
            p.SetPosition(pcbnew.VECTOR2I(p.GetPosition().x + MM(shift[0]), p.GetPosition().y + MM(shift[1])))
    for num, (dx, dy) in (moves or {}).items():
        for p in fp.Pads():
            if p.GetNumber() == num:
                p.SetPosition(pcbnew.VECTOR2I(p.GetPosition().x + MM(dx), p.GetPosition().y + MM(dy)))
    if models is not None:
        set_models(fp, models)
    fp.SetFPID(pcbnew.LIB_ID(LIB_NAME, new_name))
    if descr:
        fp.SetLibDescription(descr)
    pcbnew.FootprintSave(LP["pretty"], fp)
    return new_name


# ---- footprints (user, 2026-12-06: disc enlarged to 20 mm so every stock footprint fits as drawn) ----
# Rook: the Rubycon cap's own footprint.  Knight: Wurth 7447075's own footprint (14 mm lead pitch).
# Bishop: KiCad's TO-247-3_Vertical pads (5.45 mm pitch) shifted to centre the middle lead; body and
# heatsink as one model.  Queen / king: STM32 in KiCad's LQFP-64 10x10 (pads reach 9.1 mm), the king
# with a finned heatsink.
FP_KNIGHT = "L_Wurth_WE-FI_7447075"
FP_BISHOP = library_fp(os.path.join(KI, "Package_TO_SOT_THT.pretty"), "TO-247-3_Vertical", "TO-247-3_Vertical_Disc",
                       models=[("IRFP260N_WE-HTO_40902100191909_bent.step", (0, 0, 0), (0, 0, 0))], shift=(-5.45, 0.0), moves={"2": (0.0, -4.9)},
                       descr="IRFP260N (TO-247-3) with the stock 5.45 mm pad pitch, centred, the middle pad moved 4.9 mm to -y (user: out of the way of the magnet inductor); model = MOSFET + Wurth WE-HTO 40902100191909 heatsink")
FP_QUEEN = library_fp(os.path.join(KI, "Package_QFP.pretty"), "LQFP-64_10x10mm_P0.5mm", "LQFP-64_10x10mm_P0.5mm_Disc",
                      models=[("LQFP-64_10x10mm_P0.5mm.step", (0, 0, 0), (0, 0, 0))],
                      descr="STM32 LQFP-64 10x10 on the 17 mm piece disc")
FP_KING = library_fp(os.path.join(KI, "Package_QFP.pretty"), "LQFP-64_10x10mm_P0.5mm", "LQFP-64_10x10mm_P0.5mm_Heatsink_Disc",
                     models=[("LQFP-64_10x10mm_P0.5mm.step", (0, 0, 0), (0, 0, 0)),
                             ("STM32-heatsink-9x9.step", (0, 0, 0), (0, 0, 0))],
                     descr="STM32 LQFP-64 10x10 with a 9x9 finned heatsink on the 17 mm piece disc")

def new_fp(name, pads, models, descr):
    """A footprint from scratch, written to the project library.  pads: [(number, x, y, size, drill or None)];
    drill None = an SMD circle on F.Cu, otherwise a plated through-hole."""
    fp = pcbnew.FOOTPRINT(pcbnew.BOARD())
    fp.SetFPID(pcbnew.LIB_ID(LIB_NAME, name))
    for num, x, y, size, drill in pads:
        p = pcbnew.PAD(fp)
        p.SetNumber(str(num))
        p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.VECTOR2I(MM(size), MM(size)))
        p.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        if drill:
            p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            p.SetDrillSize(pcbnew.VECTOR2I(MM(drill), MM(drill)))
            p.SetLayerSet(p.PTHMask())
        else:
            p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            p.SetLayerSet(p.SMDMask())
        fp.Add(p)
    set_models(fp, models)
    fp.SetLibDescription(descr)
    pcbnew.FootprintSave(LP["pretty"], fp)
    return name


# Pawn (user, 2026-12-06): two Zener examples standing upright.  ECG5278A (NTE5278A, DO-5 stud case)
# sits on its hex face on a Ø12 case pad (no stud: it would land under the magnet inductor); BZX85C56
# (DO-41 glass) stands on lead 1 with lead 2 arched over into a second hole 5.08 mm away.
FP_PAWN_ECG = new_fp("DO-5_ECG5278A_Standing", [(1, 0.0, 0.0, 12.0, None)], [("ECG5278A.step", (0, 0, 0), (0, 0, 0))],
                     "NTE/ECG5278A 50 W zener, DO-5 stud case standing on its hex face; model is approximate")
FP_PAWN_BZX = new_fp("DO-41_BZX85C_Standing", [(1, 0.0, 0.0, 1.8, 1.1), (2, 5.08, 0.0, 1.8, 1.1)],
                     [("BZX85C_vertical.step", (0, 0, 0), (0, 0, 0))],
                     "Vishay BZX85C 1.3 W zener, DO-41, standing on lead 1, lead 2 arched over into a hole 5.08 mm away")
FP_PAWN_5W = new_fp("DO-201AE_1N5349B_Standing", [(1, 0.0, 0.0, 2.6, 1.5), (2, 10.16, 0.0, 2.6, 1.5)],
                    [("1N5349B_vertical.step", (0, 0, 0), (0, 0, 0))],
                    "onsemi 1N5349B 5 W zener, case 017AA / DO-201AE, standing on lead 1, lead 2 arched over into a hole 10.16 mm away")

PIECES = [
    # name, letter, ref, lib, footprint, value, magnet rotation (deg)
    ("Rook",   "R", "C1", LP["pretty"], "CAP_PKPZ_16X31P5_RUB", "16PX10000MEFC16X31.5", 90),
    ("Knight", "N", "L1", LP["pretty"], FP_KNIGHT, "7447075", 90),
    ("Bishop", "B", "Q1", LP["pretty"], FP_BISHOP, "IRFP260N", 0),     # middle pad moved out of the way, inductor centred
    ("Queen",  "Q", "U1", LP["pretty"], FP_QUEEN, "STM32G070RBT6", 90),
    ("King",   "K", "U1", LP["pretty"], FP_KING, "STM32G070RBT6", 90),
    ("Pawn ECG5278A", "P", "D1", LP["pretty"], FP_PAWN_ECG, "ECG5278A", 90),
    ("Pawn BZX85C",   "P", "D1", LP["pretty"], FP_PAWN_BZX, "BZX85C56", 90),
    ("Pawn 1N5349B",  "P", "D1", LP["pretty"], FP_PAWN_5W, "1N5349B", 90),
]


def pad_reach(fp, center):
    far = 0.0
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        c = p.GetPosition()
        if p.GetShape() == pcbnew.PAD_SHAPE_CIRCLE:
            d = math.hypot(c.x - center.x, c.y - center.y) + bb.GetWidth() / 2
        else:
            d = max(math.hypot(x - center.x, y - center.y)
                    for x in (bb.GetLeft(), bb.GetRight()) for y in (bb.GetTop(), bb.GetBottom()))
        far = max(far, pcbnew.ToMM(d))
    return far


NOTCH_R = 1.0            # keying notch radius (user, 2026-12-06): one half-round cut-out in the rim, at +y


def outline(b):
    """Round board outline with one circular bite out of the rim, centred on the rim at +y (KiCad's
    'south'), so the PCB seats on the piece body in one direction only."""
    th = math.acos(1 - NOTCH_R ** 2 / (2 * R ** 2))        # angle (at the board centre) to each notch corner
    def pt(x, y):
        return pcbnew.VECTOR2I(MM(x), MM(y))
    p1 = (C[0] + R * math.sin(th), C[1] + R * math.cos(th))
    p2 = (C[0] - R * math.sin(th), C[1] + R * math.cos(th))
    for start, mid, end in ((p1, (C[0], C[1] - R), p2),                                  # the long way round
                            (p2, (C[0], C[1] + R - NOTCH_R), p1)):                       # the bite, through the board
        a = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_ARC)
        a.SetArcGeometry(pt(*start), pt(*mid), pt(*end))
        a.SetLayer(pcbnew.Edge_Cuts)
        a.SetWidth(MM(0.05))
        b.Add(a)


def build(name, letter, ref, lib, fpname, value, mag_rot):
    pdir = os.path.join(paths.PRODUCT, "Piece " + name)
    path = os.path.join(pdir, "Piece %s.kicad_pcb" % name)
    if os.path.exists(path) and not FORCE:
        print("  SKIP %s: exists (use --force)" % name)
        return None
    os.makedirs(pdir, exist_ok=True)
    b = pcbnew.BOARD()
    outline(b)
    centre = pcbnew.VECTOR2I(MM(C[0]), MM(C[1]))

    fp = load(lib, fpname)
    fp.SetFPID(pcbnew.LIB_ID(LIB_NAME, fpname))
    fp.SetReference(ref)
    fp.SetValue(value)
    xs, ys = [], []
    for p in fp.Pads():                                    # centre the pad pattern on the disc
        pb = p.GetBoundingBox()                            # (BOX2I.Merge crashed KiCad on 32 pads)
        xs += [pb.GetLeft(), pb.GetRight()]
        ys += [pb.GetTop(), pb.GetBottom()]
    c = pcbnew.VECTOR2I((min(xs) + max(xs)) // 2, 0 if name == "Bishop" else (min(ys) + max(ys)) // 2)
    fp.SetPosition(pcbnew.VECTOR2I(centre.x + (fp.GetPosition().x - c.x), centre.y + (fp.GetPosition().y - c.y)))
    b.Add(fp)
    reach = pad_reach(fp, centre)

    mg = load(LP["pretty"], "L_cjiang_FXL0420")           # the magnet target, as on the tiles (L1-L5)
    mg.SetFPID(pcbnew.LIB_ID(LIB_NAME, "L_cjiang_FXL0420"))
    mg.SetReference("L2")
    mg.SetValue("FXL0420-3R3-M (magnet target)")
    mg.SetPosition(centre)
    b.Add(mg)
    mg.Flip(centre, pcbnew.FLIP_DIRECTION_LEFT_RIGHT)      # bottom side
    mg.SetOrientationDegrees(mag_rot)
    for f_ in (fp, mg):
        f_.Reference().SetVisible(False)
        f_.Value().SetVisible(False)
        f_.SetBoardOnly(True)

    # bottom silkscreen: the piece letter, small, on the rim side away from the leads
    art = Art(b, 0, 0)
    ds = b.GetDesignSettings()
    ds.SetAuxOrigin(centre)
    ds.SetGridOrigin(centre)
    save(b, path, "A4")
    write_project(ROOT, pdir, "Piece " + name)
    status = "pads fit (%.1f mm reach)" % reach if reach <= R - CU_EDGE + 1e-6 else "PADS OVER THE EDGE (%.2f mm reach)" % reach
    print("  %-7s %s  %s" % (name, fpname, status))
    return path


def cli(*a):
    r = subprocess.run([CLI, *a], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    only = [a[7:] for a in sys.argv if a.startswith("--only=")]
    for name, letter, ref, lib, fpname, value, rot in PIECES:
        if only and name not in only:
            continue
        path = build(name, letter, ref, lib, fpname, value, rot)
        if not path:
            continue
        pdir = os.path.dirname(path)
        if RENDER:
            for side, rotv, fn in (("top", "305,0,35", "iso"), ("bottom", "0,0,0", "bottom")):
                cli("pcb", "render", "--side", side, *(["--rotate", rotv] if side == "top" else []),
                    *(["--perspective"] if side == "top" else []),
                    "--zoom", "0.45" if side == "top" else "0.9", "--quality", "high", "--width", "1000", "--height", "1000",
                    *(["--pivot", "0,0,1.2"] if side == "top" else []),
                    "-o", os.path.join(pdir, "Piece %s-%s.png" % (name, fn)), path)
        rc, out = cli("pcb", "drc", "--severity-error", "--format", "json", "-o", os.path.join(pdir, "drc.json"), path)
        import json
        d = json.load(open(os.path.join(pdir, "drc.json")))
        print("    DRC: %d violations, %d unconnected" % (len(d["violations"]), len(d["unconnected_items"])))
        for v in d["violations"][:6]:
            print("      ", v["type"], v["description"])


main()
