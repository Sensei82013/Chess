"""Add the LED light slits to a tile board (copy). KiCad's Python.

    python place_slits.py <board.kicad_pcb> <tile> [--skip skip.json] [--report report.json] [--dry]

The light path the user chose on 2026-11-28 (see AGENTS.md *LEDs*): dashed 0.5 mm plated slits
along the two coil-octagon rims of every square, geometry in tile_netlist (SLIT_*, RIM_W):

  light squares   slit centred in the black rim (RIM_W wide, drawn by make_boards.py)
  dark squares    slit just inside the white rim, SLIT_HUG of black between them

Each square gets one board-only footprint SL<n> (n = 1..16 row-major from the tile's NW, as the
readers) holding its slits as unnumbered PTH oval pads with no net: hole SLIT_W x dash length,
copper ring SLIT_RING all round, solder-mask opening = the hole (local margin -SLIT_RING), so the
ring stays under the black mask. Board-only, excluded from BOM and position files.

A dash is left out where it would run into the square label's cut-out (as the silk does), or
where it would come within the clearance of other copper (tracks, vias, pads on either layer)
or under a part's courtyard. --skip adds page points (x, y): any dash whose middle is within
1 mm is left out too, as are the points in led_layout.json "slit_skip" (where a dash would cut a
ground neck: check GND connectivity after placing, a slit's ring and clearance can split the pour). Existing SL footprints are replaced. --report writes the dashes kept and
left out (with the reason). Writes the board in place.
"""
import json, math, os, sys

ARGS = sys.argv[1:]
BOARD, TILE_NAME = ARGS[0], ARGS[1]
SKIP = json.load(open(ARGS[ARGS.index("--skip") + 1])) if "--skip" in ARGS else []
SKIP += json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "led_layout.json"))).get("slit_skip", {}).get(TILE_NAME, {}).get("points", [])
REPORT = ARGS[ARGS.index("--report") + 1] if "--report" in ARGS else None
DRY = "--dry" in ARGS
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
# make_boards.py has no main guard: run only its constants and art helpers (Art, text_poly, OCT_APO ...)
sys.argv = [os.path.join(TOOLS, "make_boards.py"), os.path.dirname(os.path.dirname(TOOLS))]
_src = open(os.path.join(TOOLS, "make_boards.py"), encoding="utf-8").read()
exec(_src[:_src.index("# ---------------------------------------------------------------- tiles")])
import pcbnew
import tile_netlist as TN

TM = pcbnew.ToMM
c, r = next((cc, rr) for n, cc, rr in TN.TILES if n == TILE_NAME)
DX, DY = OFF - c * TILE, OFF - r * TILE            # global -> page
CLR = 0.2 + 0.03                                    # copper clearance + margin
RCU = TN.SLIT_W / 2 + TN.SLIT_RING                  # half-width of a slit's copper


def side_dashes(cx, cy, d, normal_deg, kmax=99):
    """dash centre lines ((x0, y0), (x1, y1)) along an octagon side whose centre line is d from (cx, cy),
    at most kmax of them (centred)"""
    n = math.radians(normal_deg)
    t = (-math.sin(n), math.cos(n))
    half = d * math.tan(math.radians(22.5))
    usable = 2 * (half - TN.SLIT_CORNER)
    k = int((usable + TN.SLIT_GAP) // (TN.SLIT_DASH + TN.SLIT_GAP))
    k = min(k, kmax) if (k - min(k, kmax)) % 2 == 0 else min(k, kmax) - 1
    total = k * TN.SLIT_DASH + (k - 1) * TN.SLIT_GAP
    mx, my = cx + d * math.cos(n), cy + d * math.sin(n)
    out = []
    for q in range(k):
        s0 = -total / 2 + q * (TN.SLIT_DASH + TN.SLIT_GAP)
        out.append(((mx + t[0] * s0, my + t[1] * s0), (mx + t[0] * (s0 + TN.SLIT_DASH), my + t[1] * (s0 + TN.SLIT_DASH))))
    return out


def seg_dist(p, a, b):
    ax, ay = a; bx, by = b; px_, py_ = p
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    u = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px_ - ax) * dx + (py_ - ay) * dy) / L2))
    return math.hypot(px_ - (ax + u * dx), py_ - (ay + u * dy))


def seg_seg(a, b, c_, d):
    return min(seg_dist(a, c_, d), seg_dist(b, c_, d), seg_dist(c_, a, b), seg_dist(d, a, b))


b = pcbnew.LoadBoard(BOARD)
is_slit = lambda f: f.GetReference().startswith("SL") and f.GetReference()[2:].isdigit()
old_slits = [f for f in b.GetFootprints() if is_slit(f)]        # replaced: removed after the obstacles are read
# obstacles (page mm)
tracks = []
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        tracks.append(("via", (TM(t.GetPosition().x), TM(t.GetPosition().y)), None, TM(t.GetWidth(pcbnew.F_Cu)) / 2))
    else:
        tracks.append(("trk", (TM(t.GetStart().x), TM(t.GetStart().y)), (TM(t.GetEnd().x), TM(t.GetEnd().y)), TM(t.GetWidth()) / 2))
pads, crtyds = [], []
for f in b.GetFootprints():
    if is_slit(f):
        continue
    for p in f.Pads():
        for L in (pcbnew.F_Cu, pcbnew.B_Cu):
            if p.IsOnLayer(L):
                ps = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(ps, L, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
                bb = p.GetBoundingBox()
                pads.append((f.GetReference() + "." + p.GetNumber(), ps, (TM(bb.GetLeft()), TM(bb.GetTop()), TM(bb.GetRight()), TM(bb.GetBottom()))))
    for L in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        cy_ = f.GetCourtyard(L)
        if cy_.OutlineCount():
            bb = cy_.BBox()
            crtyds.append((f.GetReference(), cy_, (TM(bb.GetLeft()), TM(bb.GetTop()), TM(bb.GetRight()), TM(bb.GetBottom()))))


def LEDREF(ref):
    """an LED (D<n><k>) or its cap (C<n>4<k>): they are placed against the slits on purpose"""
    return (ref[0] == "D" and ref[1:].isdigit() and len(ref) >= 4) or            (ref[0] == "C" and ref[1:].isdigit() and len(ref) >= 4 and ref[-2] == "4")


def near_box(box, a, b_, m):
    return not (max(a[0], b_[0]) + m < box[0] or min(a[0], b_[0]) - m > box[2] or
                max(a[1], b_[1]) + m < box[1] or min(a[1], b_[1]) - m > box[3])


def samples(a, b_, step=0.1):
    n = max(1, int(math.hypot(b_[0] - a[0], b_[1] - a[1]) / step))
    return [(a[0] + (b_[0] - a[0]) * i / n, a[1] + (b_[1] - a[1]) * i / n) for i in range(n + 1)]


def conflict(a, b_):
    """reason the slit copper (stadium RCU round the centre line a-b) can't go here, or None"""
    for kind, p0, p1, hw in tracks:
        if kind == "via":
            if seg_dist(p0, a, b_) < RCU + hw + CLR:
                return f"via at ({p0[0]:.2f}, {p0[1]:.2f})"
        elif seg_seg(a, b_, p0, p1) < RCU + hw + CLR:
            return f"track at ({p0[0]:.2f}, {p0[1]:.2f})"
    pts = None
    for name, ps, box in pads:
        if near_box(box, a, b_, RCU + CLR + 0.2):
            pts = pts or samples(a, b_)
            if any(ps.Collide(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)), pcbnew.FromMM(RCU + CLR)) for x, y in pts):
                return f"pad {name}"
    for name, ps, box in crtyds:
        if LEDREF(name):
            continue        # an LED sits right behind its slits on purpose (lens face 0.25 mm from the hole)
        if near_box(box, a, b_, RCU + 0.1):
            pts = pts or samples(a, b_)
            if any(ps.Collide(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)), pcbnew.FromMM(RCU)) for x, y in pts):
                return f"courtyard {name}"
    return None


for f in old_slits:       # (KiCad's Python can't list tracks after a Remove, so this comes after reading them)
    b.Remove(f)
art = Art(b, DX, DY)
kept, dropped = {}, []
NO_LED = TN.led_skip(c, r)                          # the board-centre corner has no LED: no slits there either
K_OF = {315: 2, 45: 3, 135: 4, 225: 1}              # diagonal side normal -> LED corner k (NE, SE, SW, NW)
for n, sq, cx_p, cy_p in TN.tile_squares(c, r):
    i, j = "abcdefgh".index(sq[0].lower()), 8 - int(sq[1])        # global file, row (0 = rank 8)
    x, y = M + i * SQ, M + j * SQ                           # square top-left, global
    cx, cy = x + SQ / 2, y + SQ / 2
    light = (i + j) % 2 == 0
    label = art.text_poly(FILES[i] + str(8 - j), x + 8, y + 13, CAP_SQ)
    bb = label.BBox()
    lb = (TM(bb.GetLeft()) - DX - OCT_LABEL_GAP, TM(bb.GetTop()) - DY - OCT_LABEL_GAP,
          TM(bb.GetRight()) - DX + OCT_LABEL_GAP, TM(bb.GetBottom()) - DY + OCT_LABEL_GAP)
    shift = 0.0 if light else TN.RIM_W / 2 + TN.SLIT_HUG + TN.SLIT_W / 2
    dashes = []
    for apo, sides, kmax in ((OCT_APO[0], TN.SLIT_SIDES_IN, 99), (OCT_APO[1], TN.SLIT_SIDES_OUT, TN.SLIT_OUTER_N)):
        for nd in sides:
            if (n, K_OF.get(nd)) in NO_LED:
                continue
            for p0, p1 in side_dashes(cx, cy, apo - shift, nd, kmax):
                mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
                a, b_ = (p0[0] + DX, p0[1] + DY), (p1[0] + DX, p1[1] + DY)
                mp = ((a[0] + b_[0]) / 2, (a[1] + b_[1]) / 2)
                why = None
                if lb[0] - 0.6 <= mid[0] <= lb[2] + 0.6 and lb[1] - 0.6 <= mid[1] <= lb[3] + 0.6:
                    why = "label"
                elif any(math.hypot(mp[0] - sx, mp[1] - sy) < 1.0 for sx, sy in SKIP):
                    why = "skip list"
                else:
                    why = conflict(a, b_)
                if why:
                    if why != "label":
                        dropped.append({"square": sq, "mid": [round(mp[0], 2), round(mp[1], 2)], "why": why})
                    continue
                dashes.append((a, b_))
    kept[sq] = [[[round(v, 3) for v in a], [round(v, 3) for v in b_]] for a, b_ in dashes]
    if DRY:
        continue
    fp = pcbnew.FOOTPRINT(b)
    fp.SetReference(f"SL{n}")
    fp.SetValue("LED light slits")
    fp.SetBoardOnly(True)
    fp.SetExcludedFromBOM(True)
    fp.SetExcludedFromPosFiles(True)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(cx_p), pcbnew.FromMM(cy_p)))
    b.Add(fp)
    for a, b_ in dashes:
        L = math.hypot(b_[0] - a[0], b_[1] - a[1])
        p = pcbnew.PAD(fp)
        p.SetNumber("")
        p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_OVAL)
        p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(pcbnew.FromMM(L + TN.SLIT_W + 2 * TN.SLIT_RING), pcbnew.FromMM(TN.SLIT_W + 2 * TN.SLIT_RING)))
        p.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_OBLONG)
        p.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(L + TN.SLIT_W), pcbnew.FromMM(TN.SLIT_W)))
        ls = pcbnew.LSET()
        for lay in (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.F_Mask, pcbnew.B_Mask):
            ls.AddLayer(lay)
        p.SetLayerSet(ls)
        p.SetLocalSolderMaskMargin(pcbnew.FromMM(-TN.SLIT_RING))   # mask opening = the hole: the ring stays under the mask
        fp.Add(p)
        p.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM((a[0] + b_[0]) / 2), pcbnew.FromMM((a[1] + b_[1]) / 2)))
        p.SetOrientationDegrees(-math.degrees(math.atan2(b_[1] - a[1], b_[0] - a[0])))
if not DRY:
    pcbnew.SaveBoard(BOARD, b)
total = sum(len(v) for v in kept.values())
print(f"{TILE_NAME}: {total} slits in {len(kept)} squares, {len(dropped)} left out for copper/courtyards")
for d_ in dropped:
    print("  left out", d_["square"], d_["mid"], d_["why"])
if REPORT:
    json.dump({"kept": kept, "dropped": dropped}, open(REPORT, "w"), indent=1)
