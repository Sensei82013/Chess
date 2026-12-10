"""Shared helpers for the Chess Board generators (KiCad 9 bundled python)."""
import json, os, sys, uuid
import pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

MM = pcbnew.FromMM
LIB_NAME = "ChessBoard"            # project library nickname (symbols + footprints)
FONT = "Roboto Mono"
FONT_BOLD = "Roboto Mono Medium"


def lib_paths(root):
    lib = paths.LIB                     # PCBs/lib (root kept for the callers' signature)
    return {
        "dir": lib,
        "pretty": os.path.join(lib, LIB_NAME + ".pretty"),
        "sym": os.path.join(lib, LIB_NAME + ".kicad_sym"),
        "3d": os.path.join(lib, LIB_NAME + ".3dshapes"),
    }


# ---------------------------------------------------------------- polygons
def _call(fn, *a):
    """SHAPE_POLY_SET methods dropped their POLYGON_MODE arg in some versions."""
    try:
        return fn(*a)
    except TypeError:
        return fn(*a, pcbnew.SHAPE_POLY_SET.PM_FAST)


def poly_rect(x0, y0, x1, y1):
    ps = pcbnew.SHAPE_POLY_SET()
    ps.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ps.Append(MM(x), MM(y))
    return ps


def sub(a, b):
    _call(a.BooleanSubtract, b)
    return a


def inter(a, b):
    _call(a.BooleanIntersection, b)
    return a


def union(a, b):
    _call(a.BooleanAdd, b)
    return a


class Art:
    """Draws in a design coordinate system (mm), translated onto one KiCad board."""

    def __init__(self, board, dx, dy):
        self.b, self.dx, self.dy = board, dx, dy

    def P(self, x, y):
        return pcbnew.VECTOR2I(MM(x + self.dx), MM(y + self.dy))

    def rect(self, x0, y0, x1, y1):
        return poly_rect(x0 + self.dx, y0 + self.dy, x1 + self.dx, y1 + self.dy)

    def fill(self, ps, layer=pcbnew.F_SilkS):
        _call(ps.Fracture)
        for i in range(ps.OutlineCount()):
            one = pcbnew.SHAPE_POLY_SET()
            one.AddOutline(ps.Outline(i))
            s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_POLY)
            s.SetPolyShape(one)
            s.SetFilled(True)
            s.SetWidth(0)
            s.SetLayer(layer)
            self.b.Add(s)

    def line(self, x1, y1, x2, y2, w, layer=pcbnew.F_SilkS):
        s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(self.P(x1, y1))
        s.SetEnd(self.P(x2, y2))
        s.SetWidth(MM(w))
        s.SetLayer(layer)
        self.b.Add(s)

    def text_poly(self, txt, x, y, cap, face=FONT, anchor="left", vmode="base",
                  layer=pcbnew.F_SilkS, mirror=False):
        """Text outline as polygons. (x, y) is the left/centre/right end of the
        baseline (vmode='base') or of the vertical centre (vmode='mid')."""
        def outline_of(s):
            t = pcbnew.PCB_TEXT(self.b)
            t.SetText(s)
            t.SetLayer(layer)
            t.SetMirrored(mirror)
            t.SetTextSize(pcbnew.VECTOR2I(MM(cap / 0.9946), MM(cap / 0.9946)))
            t.SetUnresolvedFontName(face)
            t.ResolveFont(None)
            ps = pcbnew.SHAPE_POLY_SET()
            t.TransformTextToPolySet(ps, 0, MM(0.003), pcbnew.ERROR_INSIDE)
            return ps

        ps = outline_of(txt)
        bb = ps.BBox()
        bx = {"left": bb.GetLeft(), "center": bb.Centre().x, "right": bb.GetRight()}[anchor]
        # baseline = bottom of an "H" set the same way (ignores descenders like g)
        h = outline_of("H").BBox()
        by = h.GetBottom() if vmode == "base" else h.Centre().y
        tgt = self.P(x, y)
        ps.Move(pcbnew.VECTOR2I(tgt.x - bx, tgt.y - by))
        return ps


# ---------------------------------------------------------------- board items
def guide_text(b, x, y, txt, size, layer=pcbnew.Cmts_User):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(txt)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(size * 0.15))
    b.Add(t)


def outline(b, x0, y0, x1, y1, layer, w):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
    s.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0)))
    s.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
    s.SetLayer(layer)
    s.SetWidth(MM(w))
    b.Add(s)


def circle(b, cx, cy, r, layer, w):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_CIRCLE)
    s.SetCenter(pcbnew.VECTOR2I(MM(cx), MM(cy)))
    s.SetEnd(pcbnew.VECTOR2I(MM(cx + r), MM(cy)))
    s.SetLayer(layer)
    s.SetWidth(MM(w))
    b.Add(s)


# ---------------------------------------------------------------- files
# 2-layer 1.6 mm FR4, black solder mask, white silkscreen.
# BOARD_STACKUP isn't exposed to python, so it's injected as text.
STACKUP = """(stackup
 (layer "F.SilkS" (type "Top Silk Screen") (color "White"))
 (layer "F.Paste" (type "Top Solder Paste"))
 (layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))
 (layer "F.Cu" (type "copper") (thickness 0.035))
 (layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
 (layer "B.Cu" (type "copper") (thickness 0.035))
 (layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01))
 (layer "B.Paste" (type "Bottom Solder Paste"))
 (layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
 (copper_finish "HAL lead-free")
 (dielectric_constraints no)
)
"""


def save(board, path, paper):
    pcbnew.SaveBoard(path, board)
    with open(path, encoding="utf-8") as f:
        s = f.read()
    s = s.replace('(paper "A4")', f'(paper "{paper}")', 1)   # PAGE_INFO not in python
    assert "(stackup" not in s and "(setup" in s
    s = s.replace("(setup", "(setup\n" + STACKUP, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    pcbnew.SaveBoard(path, pcbnew.LoadBoard(path))   # canonical v9 formatting


def write_project(root, proj_dir, name):
    """Project file, empty schematic, and lib tables pointing at the project
    library. Existing files are kept (schematics are never overwritten unless
    they're an empty placeholder)."""
    lp = lib_paths(root)
    rel = lambda p: "${KIPRJMOD}/" + os.path.relpath(p, proj_dir).replace(os.sep, "/")
    pro = os.path.join(proj_dir, name + ".kicad_pro")
    if not os.path.exists(pro):
        with open(pro, "w") as f:
            json.dump({"meta": {"filename": name + ".kicad_pro", "version": 3}}, f, indent=2)
    fp_table = os.path.join(proj_dir, "fp-lib-table")
    if not os.path.exists(fp_table):
        with open(fp_table, "w") as f:
            f.write('(fp_lib_table\n  (version 7)\n'
                    f'  (lib (name "{LIB_NAME}")(type "KiCad")(uri "{rel(lp["pretty"])}")'
                    '(options "")(descr "Chess board project footprints"))\n)\n')
    sym_table = os.path.join(proj_dir, "sym-lib-table")
    if not os.path.exists(sym_table):
        with open(sym_table, "w") as f:
            f.write('(sym_lib_table\n  (version 7)\n'
                    f'  (lib (name "{LIB_NAME}")(type "KiCad")(uri "{rel(lp["sym"])}")'
                    '(options "")(descr "Chess board project symbols"))\n)\n')
    sch = os.path.join(proj_dir, name + ".kicad_sch")
    if not os.path.exists(sch) or os.path.getsize(sch) < 300:   # empty placeholder only
        with open(sch, "w") as f:
            f.write(
                '(kicad_sch\n\t(version 20250114)\n\t(generator "eeschema")\n'
                '\t(generator_version "9.0")\n'
                f'\t(uuid "{uuid.uuid4()}")\n\t(paper "A4")\n\t(lib_symbols)\n'
                '\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n'
                '\t(embedded_fonts no)\n)\n'
            )
