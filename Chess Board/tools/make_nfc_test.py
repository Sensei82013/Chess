"""Generate the NFC 2x2 test board: 4 squares, one reader coil per square.

Run with KiCad 9's bundled python (see run_make_nfc_test.ps1):

    python make_nfc_test.py "<...>\\Chess\\Chess Board" [--force]

Purpose: measure read reliability and crosstalk between neighbouring squares
with real piece bodies, before committing to the four 264 mm tiles. The
squares, silkscreen and stackup match the tiles, so the look can be judged too.

REV A holds the coils only. Each coil ends in two pads (ANT<n>) inside the
area reserved for its reader circuit, so its inductance and Q can be measured
with a VNA. The reader chip circuit is added once its datasheet is in hand.

Layout rules followed (see AGENTS.md, "Piece tracking"):
  - coil centred in its square, on the bottom layer; the top stays flat
  - reader area on the bottom, in the street between coils, outside the coil
  - no copper pours, no closed copper loops around a coil

Safety: a board that contains footprints this script didn't create is NOT
overwritten unless --force is given.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from kicad_common import (MM, LIB_NAME, FONT, lib_paths, sub, inter, union,
                          Art, guide_text, outline, save, write_project)

ROOT = sys.argv[1]
FORCE = "--force" in sys.argv
NAME = "NFC Test 2x2"

# ---------------------------------------------------------------- geometry
from nfc_geom import (OFF, SQ, N, MARGIN, SIZE, CORNER_R, COIL_R, COIL_TURNS, COIL_W, COIL_GAP,
                      LEAD_HALF, VIA_D, VIA_DRILL, BLOCK_W, BLOCK_H, BLOCK_GAP, centre, reader_origin)
EDGE = 0.3               # keep silkscreen this far from the board edge
RING_IN, RING_W = 4.0, 0.8
CAP_SQ = 4.3
SQUARES = [["a2", "b2"], ["a1", "b1"]]     # row 0 = north; a1 is dark
COIL_STEP = 5            # degrees per coil segment
PAD_W, PAD_H, PAD_X = 1.6, 2.0, 2.3  # coil terminal pads, +/- PAD_X from centre

HOLE_LIB = lib_paths(ROOT)["pretty"]
HOLE_FP = "MountingHole_M4_4.5mm_Pad9mm"
HOLE_IN = 8.0            # hole centre from the board edge


def coil_inductance_uH():
    """Mohan's current-sheet formula for a circular planar spiral."""
    pitch = COIL_W + COIL_GAP
    turns = COIL_TURNS - 2 * LEAD_HALF / 360
    d_out = 2 * (COIL_R + COIL_W / 2)
    d_in = 2 * (COIL_R - pitch * turns - COIL_W / 2)
    d_avg, rho = (d_out + d_in) / 2, (d_out - d_in) / (d_out + d_in)
    mu0 = 4e-7 * math.pi
    L = mu0 * turns ** 2 * (d_avg * 1e-3) / 2 * (math.log(2.46 / rho) + 0.2 * rho ** 2)
    return L * 1e6, d_out, d_in


# ---------------------------------------------------------------- copper
def track(b, net, x1, y1, x2, y2, layer, w=COIL_W):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1)))
    t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
    t.SetWidth(MM(w))
    t.SetLayer(layer)
    t.SetNet(net)
    b.Add(t)


def via(b, net, x, y):
    v = pcbnew.PCB_VIA(b)
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    try:
        v.SetWidth(pcbnew.F_Cu, MM(VIA_D))     # KiCad 9 padstack API
    except TypeError:
        v.SetWidth(MM(VIA_D))
    v.SetDrill(MM(VIA_DRILL))
    v.SetNet(net)
    b.Add(v)


def terminal_pads(b, net, ref, cx, y):
    """Two bottom-side SMD pads where the coil meets the reader circuit."""
    fp = pcbnew.FOOTPRINT(b)
    fp.SetReference(ref)
    fp.Reference().SetVisible(False)
    fp.SetValue("COIL")
    fp.Value().SetVisible(False)
    fp.SetBoardOnly(True)
    fp.SetPosition(pcbnew.VECTOR2I(MM(cx), MM(y)))
    fp.SetLayer(pcbnew.B_Cu)
    layers = pcbnew.LSET()
    layers.AddLayer(pcbnew.B_Cu)
    layers.AddLayer(pcbnew.B_Mask)
    for num, dx in (("1", -PAD_X), ("2", PAD_X)):
        p = pcbnew.PAD(fp)
        p.SetNumber(num)
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        size = pcbnew.VECTOR2I(MM(PAD_W), MM(PAD_H))
        try:
            p.SetShape(pcbnew.B_Cu, pcbnew.PAD_SHAPE_RECT)
            p.SetSize(pcbnew.B_Cu, size)
        except TypeError:
            p.SetShape(pcbnew.PAD_SHAPE_RECT)
            p.SetSize(size)
        p.SetLayerSet(layers)
        p.SetPosition(pcbnew.VECTOR2I(MM(cx + dx), MM(y)))
        p.SetNet(net)
        fp.Add(p)
    b.Add(fp)


def coil(b, net, ref, cx, cy):
    """Spiral on B.Cu. Both ends come out at the south side: the outer end
    directly, the inner end over a short F.Cu bridge between two vias."""
    pitch = COIL_W + COIL_GAP
    a0, a1 = 90 + LEAD_HALF, 90 - LEAD_HALF + 360 * COIL_TURNS
    pt = lambda r, a: (cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
    radius = lambda a: COIL_R - pitch * (a - a0) / 360
    prev = pt(COIL_R, a0)
    a = a0
    while a < a1:
        a = min(a + COIL_STEP, a1)
        cur = pt(radius(a), a)
        track(b, net, *prev, *cur, pcbnew.B_Cu)
        prev = cur
    pad_y = cy + COIL_R + BLOCK_GAP + 0.5 + PAD_H / 2
    # outer end -> pad 1
    track(b, net, *pt(COIL_R, a0), cx - PAD_X, pad_y, pcbnew.B_Cu)
    # inner end -> via -> F.Cu bridge across the turns -> via -> pad 2
    v_in = pt(radius(a1) - 1.0, a1)
    v_out = pt(COIL_R + 1.2, a1)
    track(b, net, *prev, *v_in, pcbnew.B_Cu)
    via(b, net, *v_in)
    track(b, net, *v_in, *v_out, pcbnew.F_Cu)
    via(b, net, *v_out)
    track(b, net, *v_out, cx + PAD_X, pad_y, pcbnew.B_Cu)


# ---------------------------------------------------------------- reader
# Parts, values and nets come from nfc_netlist.py, which the schematic is also
# written from, so references and nets match and "Update PCB from Schematic"
# links these footprints. FIRST-PASS PLACEMENT: proves the parts fit. Not routed.
import nfc_netlist as NL
NETS = {}


def get_net(b, name):
    if name not in NETS:
        NETS[name] = b.FindNet(name)
        if NETS[name] is None:
            NETS[name] = pcbnew.NETINFO_ITEM(b, name)
            b.Add(NETS[name])
    return NETS[name]


def rounded_outline(b):
    """Board edge: square with CORNER_R corners, drawn as short segments."""
    x0, y0, x1, y1, r = OFF, OFF, OFF + SIZE, OFF + SIZE, CORNER_R
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        pts += [(cx + r * math.cos(math.radians(a0 + 90 * k / 12)), cy + r * math.sin(math.radians(a0 + 90 * k / 12)))
                for k in range(13)]
    art0 = Art(b, 0, 0)
    for (xa, ya), (xb, yb) in zip(pts, pts[1:] + pts[:1]):
        art0.line(xa, ya, xb, yb, 0.1, pcbnew.Edge_Cuts)


def reader(b, n, cx, y0):
    """Place reader n's parts on the bottom side. (cx, y0) = top-centre of its area."""
    for p in NL.READER:
        u, v, ang = p["uv"]
        fp = pcbnew.FootprintLoad(HOLE_LIB, p["fp"])
        fp.SetFPID(pcbnew.LIB_ID(LIB_NAME, p["fp"]))
        fp.SetReference(NL.reader_ref(n, p["ref"]))
        fp.SetValue(p["val"])
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        pos = pcbnew.VECTOR2I(MM(cx + u), MM(y0 + v))
        fp.SetPosition(pos)
        b.Add(fp)                          # must be on the board before flipping (else KiCad crashes)
        fp.SetLayerAndFlip(pcbnew.B_Cu)
        fp.SetPosition(pos)
        fp.SetOrientationDegrees(ang)
        for pad in fp.Pads():
            net = p["pins"].get(pad.GetNumber())
            if net:
                pad.SetNet(get_net(b, NL.reader_net(n, net)))
            nc = NL.READER_NC.get(p["ref"], {}).get(pad.GetNumber())
            if nc:
                pad.SetNet(get_net(b, f"unconnected-({fp.GetReference()}-{nc}-Pad{pad.GetNumber()})"))


# ---------------------------------------------------------------- artwork
def front_art(art):
    lo, hi = MARGIN, MARGIN + N * SQ
    a, bnd = RING_IN - RING_W / 2, RING_IN + RING_W / 2
    for j in range(N):
        for i in range(N):
            x, y = MARGIN + i * SQ, MARGIN + j * SQ
            light = SQUARES[j][i] in ("a2", "b1")
            ring = sub(art.rect(x + a, y + a, x + SQ - a, y + SQ - a),
                       art.rect(x + bnd, y + bnd, x + SQ - bnd, y + SQ - bnd))
            label = art.text_poly(SQUARES[j][i], x + 8, y + 13, CAP_SQ)
            if light:
                art.fill(sub(sub(art.rect(x, y, x + SQ, y + SQ), ring), label))
            else:
                art.fill(union(ring, label))
    for x1, y1, x2, y2 in ((lo, lo, hi, lo), (lo, hi, hi, hi), (lo, lo, lo, hi), (hi, lo, hi, hi)):
        art.line(x1, y1, x2, y2, 1.5)
    art.fill(art.text_poly("NFC TEST // 2x2 // REV A", SIZE / 2, SIZE - 4.5, 3.0, FONT, "center"))


def back_art(art, L):
    art.fill(art.text_poly("CHESS BOARD // NFC TEST 2x2 // REV A", SIZE / 2, 6.0, 3.0, FONT,
                           "center", layer=pcbnew.B_SilkS, mirror=True), pcbnew.B_SilkS)
    art.fill(art.text_poly(f"COIL {2 * COIL_R:.0f} MM // {COIL_TURNS} T // ~{L:.2f} UH",
                           SIZE / 2, 11.5, 3.0, FONT, "center",     # under the title, clear of the readers
                           layer=pcbnew.B_SilkS, mirror=True), pcbnew.B_SilkS)


def is_generated(fp):
    ref = fp.GetReference()
    return ref.startswith("AE") or (ref[:1] in "HUYCLR" and ref[1:].isdigit())


# ---------------------------------------------------------------- board
# Two ways to run:
#   fresh    make_nfc_test.py <root> [--force]
#            a new, unlinked board. Refused once the real board is linked to the
#            schematic or routed.
#   rebase   make_nfc_test.py <root> --rebase <in.kicad_pcb> <out.kicad_pcb>
#            keeps the footprints of an existing (schematic-linked) board and
#            redraws everything this script owns around them: outline,
#            silkscreen, coils, holes. ALL tracks are removed, so place and
#            route again afterwards (place_nfc_test.py, route_nfc_test.py).
REBASE = "--rebase" in sys.argv
import paths
pdir = paths.NFC_TEST
os.makedirs(pdir, exist_ok=True)
path = os.path.join(pdir, NAME + ".kicad_pcb")
L, d_out, d_in = coil_inductance_uH()

if REBASE:
    src, dst = sys.argv[sys.argv.index("--rebase") + 1:][:2]
    b = pcbnew.LoadBoard(src)
    old_size = round(pcbnew.ToMM(b.GetBoardEdgesBoundingBox().GetWidth()) - 0.1)
    drawings, tracks, fps = list(b.GetDrawings()), list(b.GetTracks()), list(b.GetFootprints())
    for item in drawings + tracks + [f for f in fps if f.GetReference()[:1] == "H" and not f.GetPath().AsString()]:
        b.Remove(item)
    d = SIZE - old_size
    if d:      # the board changed size: keep the big parts where they were relative to the edges
        byref = {f.GetReference(): f for f in fps}
        for ref, (kx, ky) in {"J2": (1, 0.5), "U2": (1, 0.5), "U1": (0.5, 0.5), "J1": (0.5, 1)}.items():
            p = byref[ref].GetPosition()
            byref[ref].SetPosition(pcbnew.VECTOR2I(p.x + MM(d * kx), p.y + MM(d * ky)))
        print(f"board resized {old_size} -> {SIZE:.0f} mm; J2, U2, U1 and J1 moved with it")
else:
    if os.path.exists(path) and not FORCE:
        old = pcbnew.LoadBoard(path)
        routed = [t for t in old.GetTracks() if not t.GetNetname().endswith("/ANT")]
        linked = [f for f in old.GetFootprints() if f.GetPath().AsString()]     # "Update PCB from Schematic" has run
        if routed or linked or [f for f in old.GetFootprints() if not is_generated(f)]:
            print(f"SKIP {NAME}: board is linked to the schematic, routed, or has footprints "
                  f"this script didn't create (use --force, or --rebase to keep the footprints)")
            sys.exit(0)
    b = pcbnew.BOARD()

rounded_outline(b)
art = Art(b, OFF, OFF)
front_art(art)
back_art(art, L)

for n in range(1, N * N + 1):
    i, j = (n - 1) % N, (n - 1) // N
    cx, cy = centre(n)
    coil(b, get_net(b, NL.reader_net(n, "ANT")), "", cx, cy)
    # reader circuit area + square guides (not printed)
    _, y0 = reader_origin(n)
    if not REBASE:
        reader(b, n, cx, y0)
    outline(b, cx - BLOCK_W / 2, y0, cx + BLOCK_W / 2, y0 + BLOCK_H, pcbnew.Dwgs_User, 0.1)
    guide_text(b, cx, y0 + BLOCK_H + 1.2, f"READER {SQUARES[j][i].upper()}", 1.2, pcbnew.Dwgs_User)
    outline(b, cx - SQ / 2, cy - SQ / 2, cx + SQ / 2, cy + SQ / 2, pcbnew.Dwgs_User, 0.1)

for k, (hx, hy) in enumerate(((HOLE_IN, HOLE_IN), (SIZE - HOLE_IN, HOLE_IN),
                              (HOLE_IN, SIZE - HOLE_IN), (SIZE - HOLE_IN, SIZE - HOLE_IN))):
    fp = pcbnew.FootprintLoad(HOLE_LIB, HOLE_FP)
    fp.SetFPID(pcbnew.LIB_ID(LIB_NAME, HOLE_FP))
    fp.SetReference(f"H{k + 1}")
    fp.Reference().SetVisible(False)
    fp.SetBoardOnly(True)
    fp.SetPosition(art.P(hx, hy))
    b.Add(fp)

guide_text(b, OFF + SIZE / 2, OFF - 8,
           f"NFC TEST 2x2  -  {SIZE:.0f} x {SIZE:.0f} mm  -  squares {SQ:.0f} mm", 3)
if REBASE:
    pcbnew.SaveBoard(dst, b)
else:
    save(b, path, "A4")
    write_project(ROOT, pdir, NAME)
print(f"wrote {NAME}: {SIZE:.0f} x {SIZE:.0f} mm, squares {SQ:.0f} mm")
print(f"coil: {COIL_TURNS} turns, outer {d_out:.1f} mm, inner {d_in:.1f} mm, "
      f"track {COIL_W} / gap {COIL_GAP} mm, estimated {L:.2f} uH")
