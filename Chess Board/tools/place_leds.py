"""Place a tile's LEDs, their caps, the light slots and the LED gate on a board copy. KiCad's Python.

    python place_leds.py <in.kicad_pcb> <out.kicad_pcb> <tile>

Per corner in tile_netlist.led_chain (user, 2026-11-28; see AGENTS.md *LEDs*):
  SL<n><k>  slot pair (LED_Slot_Pair_4.5x1.6_G2, board-only): on the square's diagonal, its
            line LED_SD from the coil centre (between the 36 and 42 mm octagon rims), long
            axis parallel to the octagon's diagonal edge. Identical on every square: the
            slots show on the playing surface.
  D<n><k>   SK6812SIDE-A on the bottom, outward of the slots, lens facing their bridge,
            lens face LED_E from the slot line.
  C<n>4<k>  100 nF behind the LED's VDD and GND pads.
tools/led_layout.json "nudge" moves one LED (and its cap) by (du, dv) mm along the
diagonal (u, outward) and the slot line (v) where existing copper is in the way; the
slots never move. "root" gives the gate parts' positions (x, y, angle).
Writes nothing to the input. Nets and schematic links come from tile_netlist.
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import paths
import tile_netlist as T

MM, TM = pcbnew.FromMM, pcbnew.ToMM
PRETTY = os.path.join(paths.LIB, "ChessBoard.pretty")
src, dst, tile = sys.argv[1:4]
c, r = next((cc, rr) for n, cc, rr in T.TILES if n == tile)
LAYOUT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "led_layout.json")))
nudge = LAYOUT.get("nudge", {}).get(tile, {})
root_at = LAYOUT.get("root", {}).get(tile, {})



def lib_fp(name):
    """A fresh library load per part: copying one loaded footprint repeats its UUIDs."""
    f = pcbnew.FootprintLoad(PRETTY, name)
    f.SetFPID(pcbnew.LIB_ID("ChessBoard", name))
    return f

b = pcbnew.LoadBoard(src)
have = {f.GetReference() for f in b.GetFootprints()}
_nets = {}


def net(name):
    if name not in _nets:
        n = b.FindNet(name)
        if n is None:
            n = pcbnew.NETINFO_ITEM(b, name)
            b.Add(n)
        _nets[name] = n
    return _nets[name]


def board_net(part, num, sheet):
    v = part["pins"].get(num)
    if v is None:
        return T.nc_net(part["sym"], part["ref"], num)
    if sheet and not v.startswith("="):
        return f"/{sheet}/{v}"
    return v.lstrip("=")


def new_fp(part, sheet):
    f = lib_fp(part["fp"])
    f.SetReference(part["ref"])
    f.SetValue(part["val"])
    f.SetPath(pcbnew.KIID_PATH(T.fp_path(tile, sheet, part["ref"])))
    f.SetSheetname(sheet or "/")
    f.SetSheetfile("leds.kicad_sch" if sheet else f"Tile {tile}.kicad_sch")
    if part.get("lcsc"):
        f.SetField("LCSC", part["lcsc"])
        f.GetFieldByName("LCSC").SetVisible(False)
    return f


def ref_to_fab(f):
    f.Reference().SetLayer(pcbnew.B_Fab if f.IsFlipped() else pcbnew.F_Fab)


def set_nets(f, part, sheet):
    for p in f.Pads():
        if not p.GetNumber():
            continue
        name = board_net(part, p.GetNumber(), sheet)
        if name:
            p.SetNet(net(name))
        else:
            p.SetNetCode(0)


def pad(f, num):
    return next(p for p in f.Pads() if p.GetNumber() == num)


def xy(v):
    return (TM(v.x), TM(v.y))


def orient(f, score):
    """set the orientation (45 deg steps) that maximises score(f)"""
    best = max(range(0, 360, 45), key=lambda a: (f.SetOrientationDegrees(a), score(f))[1])
    f.SetOrientationDegrees(best)


def place_at(f, x, y):
    f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))


added = []
sq = {n: (s, cx, cy) for n, s, cx, cy in T.tile_squares(c, r)}
parts = {p["ref"]: p for p in T.led_parts(c, r)}
s2 = 0.5 ** 0.5
for n, s, k in T.led_chain(c, r):
    _, cx, cy = sq[n]
    sx, sy = T.LED_CORNERS[k]
    u = (sx * s2, sy * s2)                                   # outward along the diagonal
    v = (-u[1], u[0])                                        # along the slot line
    # slots (only while tile_netlist.LED_SLOTS: removed 2026-11-28)
    ref = T.led_slot_ref(n, k)
    if T.LED_SLOTS and ref not in have:
        f = lib_fp("LED_Slot_Pair_4.5x1.6_G2")
        f.SetReference(ref)
        f.SetBoardOnly(True)
        mx, my = cx + u[0] * T.LED_SD, cy + u[1] * T.LED_SD
        place_at(f, mx, my)
        b.Add(f)

        def slot_axis(f):
            a, bb = [xy(p.GetPosition()) for p in f.Pads()][:2]
            d = (bb[0] - a[0], bb[1] - a[1])
            return abs(d[0] * v[0] + d[1] * v[1])
        orient(f, slot_axis)
        place_at(f, mx, my)
        added.append(ref)
    # LED
    du, dv = nudge.get(f"{s}{T.LED_CORNER_NAME[k]}", (0.0, 0.0))
    d = T.LED_SD + T.LED_E + 0.8 + du
    lx, ly = cx + u[0] * d + v[0] * dv, cy + u[1] * d + v[1] * dv
    ref = T.led_ref(n, k)
    if ref in have:
        continue
    part = parts[ref]
    f = new_fp(part, T.LED_SHEET)
    place_at(f, lx, ly)
    b.Add(f)
    f.SetLayerAndFlip(pcbnew.B_Cu)

    def lens_in(f):                                          # body centre minus pad centroid = lens direction
        ps = [xy(p.GetPosition()) for p in f.Pads()]
        px, py = sum(q[0] for q in ps) / len(ps), sum(q[1] for q in ps) / len(ps)
        o = xy(f.GetPosition())
        return -((o[0] - px) * u[0] + (o[1] - py) * u[1])
    orient(f, lens_in)
    place_at(f, lx, ly)
    set_nets(f, part, T.LED_SHEET)
    ref_to_fab(f)
    added.append(ref)
    # cap behind VDD (pad 2) and GND (pad 4)
    p2, p4 = xy(pad(f, "2").GetPosition()), xy(pad(f, "4").GetPosition())
    ccx = (p2[0] + p4[0]) / 2 + u[0] * 1.38
    ccy = (p2[1] + p4[1]) / 2 + u[1] * 1.38
    part = parts[T.led_cap_ref(n, k)]
    g = new_fp(part, T.LED_SHEET)
    place_at(g, ccx, ccy)
    b.Add(g)
    g.SetLayerAndFlip(pcbnew.B_Cu)

    def cap_fit(g):                                        # pads along the slot line, pad 1 at the LED's VDD
        a1, a2 = xy(pad(g, "1").GetPosition()), xy(pad(g, "2").GetPosition())
        along = abs((a2[0] - a1[0]) * v[0] + (a2[1] - a1[1]) * v[1]) / max(1e-9, math.hypot(a2[0] - a1[0], a2[1] - a1[1]))
        return (along > 0.99) * 100 - math.hypot(a1[0] - p2[0], a1[1] - p2[1])
    orient(g, cap_fit)
    place_at(g, ccx, ccy)
    set_nets(g, part, T.LED_SHEET)
    ref_to_fab(g)
    added.append(part["ref"])

# gate parts near U3
for part in T.led_root_parts():
    ref = part["ref"]
    if ref in have or ref not in root_at:
        continue
    x, y, a = root_at[ref]
    f = new_fp(part, None)
    place_at(f, x, y)
    b.Add(f)
    f.SetLayerAndFlip(pcbnew.B_Cu)
    f.SetOrientationDegrees(a)
    place_at(f, x, y)
    set_nets(f, part, None)
    ref_to_fab(f)
    added.append(ref)
# U3 GPB1 -> LED_EN
u3 = b.FindFootprintByReference("U3")
for p in u3.Pads():
    if p.GetNumber() == "2":
        p.SetNet(net("LED_EN"))

pcbnew.SaveBoard(dst, b)
b = pcbnew.LoadBoard(dst)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(dst, b)
print(f"{tile}: added {len(added)} footprints")
