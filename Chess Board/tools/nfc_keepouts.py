"""Draw the ground-pour keep-outs around the NFC coils. KiCad's Python.

    python nfc_keepouts.py <in.kicad_pcb> <out.kicad_pcb> [--plan]

For each coil: an octagon (flats north/south/east/west) whose flats sit GAP mm
outside the coil's outer edge, plus a SLOT mm wide pour-free slot from the
octagon to the board edge, so the ground pour can't close a ring round the
coil (a closed ring acts as a shorted turn). Slot directions: DIRS below. --plan only prints them.

The keep-outs block copper pour only. Tracks, vias and pads may cross them.
Existing zones named "RF Keepout" are replaced. Zones are refilled after.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import nfc_geom as G

GAP = 3.0                 # mm from the coil's outer edge to the octagon's flats
SLOT = 1.0                # mm
NAME = "RF Keepout"
# Slot direction per coil (A2, B2, A1, B1). All west, so the pattern repeats on
# every row of a tile: the ground pour becomes a comb (one finger per row, joined
# along the east side), which can't close a ring round any coil. A strip the
# dense reader area cuts off still needs a ground trace. --dirs=XXXX overrides.
DIRS = "WWWW"
MM, ToMM = pcbnew.FromMM, pcbnew.ToMM

src, dst = sys.argv[1], sys.argv[2]
PLAN = "--plan" in sys.argv
b = pcbnew.LoadBoard(src)
edge = b.GetBoardEdgesBoundingBox()
X0, Y0, X1, Y1 = (ToMM(v) for v in (edge.GetLeft(), edge.GetTop(), edge.GetRight(), edge.GetBottom()))
APO = G.COIL_R + G.COIL_W / 2 + GAP            # octagon apothem
RV = APO / math.cos(math.radians(22.5))        # octagon vertex radius

gnd_pads = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == "GND"]


def slot_rect(cx, cy, d):
    h = SLOT / 2
    return {"N": (cx - h, Y0 - 0.5, cx + h, cy - APO + 0.5), "S": (cx - h, cy + APO - 0.5, cx + h, Y1 + 0.5),
            "W": (X0 - 0.5, cy - h, cx - APO + 0.5, cy + h), "E": (cx + APO - 0.5, cy - h, X1 + 0.5, cy + h)}[d]


def blocked(r):
    x0, y0, x1, y1 = r
    hits = []
    for p in gnd_pads:
        bb = p.GetBoundingBox()
        if ToMM(bb.GetRight()) > x0 and ToMM(bb.GetLeft()) < x1 and ToMM(bb.GetBottom()) > y0 and ToMM(bb.GetTop()) < y1:
            hits.append(f"{p.GetParentFootprint().GetReference()}.{p.GetNumber()}")
    return hits


def poly(pts):
    ps = pcbnew.SHAPE_POLY_SET()
    ps.NewOutline()
    for x, y in pts:
        ps.Append(MM(x), MM(y))
    return ps


def set_keepout(z, ps):
    """Make z a pour-only keep-out with outline ps."""
    z.SetIsRuleArea(True)
    z.SetZoneName(NAME)
    z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowTracks(False)
    z.SetDoNotAllowVias(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    # Copy the points into the zone's own outline. Handing ps over with
    # SetOutline() crashes KiCad 9's Python on save (both sides free it).
    chain = ps.Outline(0)
    pts = [(chain.CPoint(i).x, chain.CPoint(i).y) for i in range(chain.PointCount())]
    o = z.Outline()
    o.RemoveAllContours()
    o.NewOutline()
    for x, y in pts:
        o.Append(x, y)


plan = {}
for n in range(1, 5):
    cx, cy = G.centre(n)
    dist = {"N": cy - Y0, "S": Y1 - cy, "W": cx - X0, "E": X1 - cx}
    options = sorted(dist, key=dist.get)
    forced = next((x.split("=")[1] for x in sys.argv if x.startswith("--dirs=")), None if "--auto" in sys.argv else DIRS)
    choice = forced[n - 1] if forced else next((d for d in options if not blocked(slot_rect(cx, cy, d))), None)
    plan[n] = choice
    print(f"coil {n}: slot {choice or 'NONE CLEAR'}  "
          + "  ".join(f"{d}:{'clear' if not blocked(slot_rect(cx, cy, d)) else ','.join(blocked(slot_rect(cx, cy, d)))}"
                      for d in options))
print(f"octagon: {2 * APO:.1f} mm across the flats, {GAP} mm from the coil; slots {SLOT} mm")
if PLAN or None in plan.values():
    sys.exit(0 if PLAN else 1)

# One keep-out per coil: the octagon merged with its slot. Existing "RF Keepout"
# zones are reshaped in place rather than removed and re-added.
old = [z for z in b.Zones() if z.GetIsRuleArea() and z.GetZoneName() == NAME]
for n in range(1, 5):
    cx, cy = G.centre(n)
    ps = poly([(cx + RV * math.cos(math.radians(22.5 + 45 * k)), cy + RV * math.sin(math.radians(22.5 + 45 * k)))
               for k in range(8)])
    x0, y0, x1, y1 = slot_rect(cx, cy, plan[n])
    ps.BooleanAdd(poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))
    mine = next((z for z in old if z.Outline().Contains(pcbnew.VECTOR2I(MM(cx), MM(cy)))), None)
    if mine is None:
        mine = pcbnew.ZONE(b)
        b.Add(mine)
    else:
        old.remove(mine)
    set_keepout(mine, ps)
for z in old:                                  # spare old keep-outs: shrink to nothing useful? keep, but report
    print("note: an extra 'RF Keepout' zone was left as it was")
pcbnew.SaveBoard(dst, b)

b = pcbnew.LoadBoard(dst)                      # fill on a fresh load
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(dst, b)

# check: no coil centre may sit inside a hole of the poured ground
b = pcbnew.LoadBoard(dst)
rings = []
for z in b.Zones():
    if z.GetIsRuleArea() or z.GetNetname() != "GND":
        continue
    for layer in z.GetLayerSet().Seq():
        polys = z.GetFilledPolysList(layer)
        for i in range(polys.OutlineCount()):
            for h in range(polys.HoleCount(i)):
                hole = polys.Hole(i, h)
                for n in range(1, 5):
                    cx, cy = G.centre(n)
                    if hole.PointInside(pcbnew.VECTOR2I(MM(cx), MM(cy))):
                        rings.append((n, b.GetLayerName(layer)))
areas = sorted((z.GetFilledPolysList(l).Outline(i).Area() / 1e12 for z in b.Zones()
                if not z.GetIsRuleArea() and z.GetNetname() == "GND" for l in z.GetLayerSet().Seq()
                for i in range(z.GetFilledPolysList(l).OutlineCount())), reverse=True)
big = [round(a) for a in areas if a > 50]
print("ground pour pieces over 50 mm2:", big, "| coils ringed by ground:", rings or "none")
