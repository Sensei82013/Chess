"""Prepare a tile's placed LEDs for routing (board copy). KiCad's Python.

    python led_prep.py <in.kicad_pcb> <out.kicad_pcb> <tile>

For every LED D<n><k> already on the board (place_leds.py):
  * pad nets from tile_netlist.led_parts (chain order, per-band 5 V nets);
  * its 100 nF cap moved in line with the VDD pad, axis pointing away from the LED (+5V pad nearest);
  * the LED's routing "cell": a via in front of DIN, VDD and DOUT (VIA_U from the body centre,
    towards the junction), joined to the pads by short bottom stubs, and VDD's via to the cap.
    So everything the router adds runs on the top layer between LEDs and the bottom ground
    plane is only pierced, never cut.
Bead footprints from tile_netlist.LED_BEADS are added at led_layout.json "beads" [x, y, angle].
Nothing else on the board changes.
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import paths
import tile_netlist as T

MM, TM = pcbnew.FromMM, pcbnew.ToMM
src, dst, tile = sys.argv[1:4]
c, r = next((cc, rr) for n, cc, rr in T.TILES if n == tile)
PRETTY = os.path.join(paths.LIB, "ChessBoard.pretty")
LAYOUT = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "led_layout.json")))
VIA_U = 1.75          # via centres from the LED body centre, towards the junction (pads end at 1.17)
VIA_D, VIA_DRILL = 0.6, 0.3
CAP_U = VIA_U + VIA_D / 2 + 0.2 + 0.28 + 0.48     # cap centre: +5V pad 0.2 clear of the VDD via
W_DATA, W_VDD = 0.25, 0.4

b = pcbnew.LoadBoard(src)
_nets = {}


def net(name):
    if name not in _nets:
        n = b.FindNet(name)
        if n is None:
            n = pcbnew.NETINFO_ITEM(b, name)
            b.Add(n)
        _nets[name] = n
    return _nets[name]


def board_net(part, num):
    v = part["pins"].get(num)
    if v is None:
        return T.nc_net(part["sym"], part["ref"], num)
    return v.lstrip("=") if v.startswith("=") else f"/{T.LED_SHEET}/{v}"


def xy(p):
    return (TM(p.x), TM(p.y))


def P(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def track(netname, a, b_, w):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(P(*a)); t.SetEnd(P(*b_)); t.SetWidth(MM(w)); t.SetLayer(pcbnew.B_Cu); t.SetNet(net(netname))
    b.Add(t)


def via(netname, at, d=None):
    v = pcbnew.PCB_VIA(b)
    v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(P(*at))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetDrill(MM(VIA_DRILL)); v.SetWidth(pcbnew.F_Cu, MM(d or VIA_D))
    v.SetNet(net(netname)); b.Add(v)


parts = {p["ref"]: p for p in T.led_parts(c, r)}
CLR = 0.2 + 0.03


def seg_dist(p, a, b_):
    dx, dy = b_[0] - a[0], b_[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def seg_seg(a, b_, c_, d):
    return min(seg_dist(a, c_, d), seg_dist(b_, c_, d), seg_dist(c_, a, b_), seg_dist(d, a, b_))


# ---- the LEDs' and caps' pad nets first (the obstacle list below must see the new chain nets)
for n, s_, k in T.led_chain(c, r):
    for ref_ in (T.led_ref(n, k), T.led_cap_ref(n, k)):
        for p in b.FindFootprintByReference(ref_).Pads():
            p.SetNet(net(board_net(parts[ref_], p.GetNumber())))

# ---- obstacles: (layer set, net, kind, geometry)
obst = []          # ("seg", layers, net, a, b, halfwidth) | ("pad", layers, net, polyset{layer}, bbox, ref)
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        q = xy(t.GetPosition()); obst.append(("seg", {"F", "B"}, t.GetNetname(), q, q, TM(t.GetWidth(pcbnew.F_Cu)) / 2))
    else:
        obst.append(("seg", {"F" if t.GetLayer() == pcbnew.F_Cu else "B"}, t.GetNetname(), xy(t.GetStart()), xy(t.GetEnd()), TM(t.GetWidth()) / 2))
for f in b.GetFootprints():
    for p in f.Pads():
        polys = {}
        for L, ln in ((pcbnew.F_Cu, "F"), (pcbnew.B_Cu, "B")):
            if p.IsOnLayer(L):
                ps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps, L, 0, MM(0.005), pcbnew.ERROR_INSIDE)
                polys[ln] = ps
        bb = p.GetBoundingBox()
        obst.append(("pad", set(polys), p.GetNetname(), polys, (TM(bb.GetLeft()), TM(bb.GetTop()), TM(bb.GetRight()), TM(bb.GetBottom())), f.GetReference()))
crt = {}
for f in b.GetFootprints():
    cy_ = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    if cy_.OutlineCount():
        crt[f.GetReference()] = cy_


OBS = obst          # the obstacles hits() looks at: the whole list, or just those near the LED being placed


def near_view(cx, cy, r=9.0):
    """obstacles within ~r mm of (cx, cy): makes the many layout attempts per LED fast"""
    out = []
    for o in obst:
        if o[0] == "seg":
            (ax, ay), (bx, by) = o[3], o[4]
            if min(ax, bx) - r < cx < max(ax, bx) + r and min(ay, by) - r < cy < max(ay, by) + r:
                out.append(o)
        else:
            bx = o[4]
            if bx[0] - r < cx < bx[2] + r and bx[1] - r < cy < bx[3] + r:
                out.append(o)
    return out


def hits(layers, netname, a, b_, hw, own):
    """first obstacle within clearance of segment a-b (halfwidth hw) on any of layers, ignoring own refs and same net"""
    for o in OBS:
        if not (o[1] & layers):
            continue
        if o[0] == "seg":
            if o[2] == netname:
                continue
            if seg_seg(a, b_, o[3], o[4]) < hw + o[5] + CLR:
                return o
        else:
            if o[5] in own[1:] or o[2] == netname and o[2]:
                continue        # the cap moves (its old pads aren't obstacles); the LED's own pads are
            bx = o[4]; m = hw + CLR + 0.05
            if max(a[0], b_[0]) + m < bx[0] or min(a[0], b_[0]) - m > bx[2] or max(a[1], b_[1]) + m < bx[1] or min(a[1], b_[1]) - m > bx[3]:
                continue
            n_ = max(1, int(math.hypot(b_[0] - a[0], b_[1] - a[1]) / 0.05))
            for L in o[1] & layers:
                for i in range(n_ + 1):
                    x = a[0] + (b_[0] - a[0]) * i / n_; y = a[1] + (b_[1] - a[1]) * i / n_
                    if o[3][L].Collide(P(x, y), MM(hw + CLR)):
                        return o
    return None


def courtyard_ok(g, own):
    mine = g.GetCourtyard(pcbnew.B_CrtYd)
    for ref, cy_ in crt.items():
        if ref in own:
            continue
        x = pcbnew.SHAPE_POLY_SET(mine); x.BooleanIntersection(cy_)
        if x.OutlineCount():
            return ref
    return None


def geometry(f):
    o = xy(f.GetPosition())
    pads = {p.GetNumber(): p for p in f.Pads()}
    pc = [xy(p.GetPosition()) for p in pads.values()]
    cx, cy = sum(q[0] for q in pc) / 4, sum(q[1] for q in pc) / 4
    L_ = math.hypot(cx - o[0], cy - o[1])
    u = ((cx - o[0]) / L_, (cy - o[1]) / L_)                 # towards the junction
    pp = {num: xy(p.GetPosition()) for num, p in pads.items()}
    vv = {num: (q[0] - o[0]) * -u[1] + (q[1] - o[1]) * u[0] for num, q in pp.items()}   # across
    at = lambda num, du, dv=0.0: (o[0] + u[0] * du - u[1] * (vv[num] + dv), o[1] + u[1] * du + u[0] * (vv[num] + dv))
    return o, u, pp, at


def place_cap(g, o, gc):
    best = None
    for a in range(0, 360, 45):
        g.SetOrientationDegrees(a); g.SetPosition(P(*gc))
        p1 = xy(next(p for p in g.Pads() if p.GetNumber() == "1").GetPosition())
        dd = math.hypot(p1[0] - o[0], p1[1] - o[1])
        if best is None or dd < best[0]:
            best = (dd, a)
    g.SetOrientationDegrees(best[1]); g.SetPosition(P(*gc))
    return {p.GetNumber(): xy(p.GetPosition()) for p in g.Pads()}


def cap_free(g, cp, own):
    for num, q in cp.items():
        pq = next(p for p in g.Pads() if p.GetNumber() == num)
        bad = hits({"B"}, pq.GetNetname(), q, q, 0.35, own)
        if bad:
            return bad
    return ("crt",) if courtyard_ok(g, own) else None


def try_cell(f, g, part, own, tight=False):
    """the 3-via cell; returns the items to add, or (None, reason). tight: 0.5 mm vias, 0.3 mm VDD stub, vias
    closer to the pads (for crowded corners)"""
    global CLR
    o, u, pp, at = geometry(f)
    vd, wv, vu0 = (0.5, 0.3, 1.65) if tight else (VIA_D, W_VDD, VIA_U)
    clr0, CLR = CLR, (0.2 + 0.01 if tight else CLR)
    try:
        return _try_cell(o, u, pp, at, g, part, own, vd, wv, vu0)
    finally:
        CLR = clr0


def _try_cell(o, u, pp, at, g, part, own, vd, wv, vu0):
    cap_u = vu0 + vd / 2 + 0.2 + 0.28 + 0.48
    cands = [(vu0, cap_u, 0.0), (vu0, cap_u + 0.4, 0.0), (vu0, cap_u + 0.8, 0.0), (vu0 + 0.4, cap_u + 0.4, 0.0),
             (vu0 + 0.8, cap_u + 0.8, 0.0)]
    cands += [(vu0 + du, cap_u + du, dv) for du in (0.0, 0.4, 0.8, 1.2, 1.6) for dv in (0.5, -0.5, 1.0, -1.0, 1.5, -1.5)]
    bad = None
    for vu, cu, dv in cands:
        items = []
        for num, w in (("1", W_DATA), ("2", wv), ("3", W_DATA)):
            items.append(("B", board_net(part, num), pp[num], at(num, vu, dv), w / 2))
            items.append(("FB", board_net(part, num), at(num, vu, dv), at(num, vu, dv), vd / 2))
        cp = place_cap(g, o, at("2", cu, dv))
        items.append(("B", board_net(part, "2"), at("2", vu, dv), cp["1"], wv / 2))
        bad = None
        for lay, nn, a_, b2, hw in items:
            bad = hits({"F", "B"} if lay == "FB" else {"B"}, nn, a_, b2, hw, own)
            if bad:
                break
        bad = bad or cap_free(g, cp, own)
        if not bad:
            return items, None
    return None, bad


def try_cap(f, g, part, own):
    """no room for the vias: keep DIN, VDD and DOUT's straight ways out (towards the junction) clear and put the
    100 nF anywhere free within ~5 mm (the router joins it to the 5 V tree, led_jobs.py)"""
    o, u, pp, at = geometry(f)
    lanes = [(pp[num], at(num, 3.3)) for num in ("1", "2", "3")]
    bad = None
    spots = sorted(((cu, dv) for cu in (2.6, 3.1, 3.6, 4.1, 4.6, 5.1) for dv in (0.0, -0.6, 0.6, -1.2, 1.2, -1.8, 1.8,
                                                                                  -2.4, 2.4, -3.0, 3.0, -3.6, 3.6)),
                   key=lambda q: q[0] ** 2 + q[1] ** 2)
    for cu, dv in spots:
        gc = at("2", cu, dv)
        for ang in range(0, 180, 45):
            g.SetOrientationDegrees(ang); g.SetPosition(P(*gc))
            cp = {p.GetNumber(): xy(p.GetPosition()) for p in g.Pads()}
            if any(seg_dist(q, a_, b_) < 0.35 + W_VDD / 2 + CLR for q in cp.values() for a_, b_ in lanes):
                bad = ("lanes",)
                continue
            bad = cap_free(g, cp, own)
            if not bad:
                return [], None
    return None, bad


def pad_obst(f):
    out = []
    for p in f.Pads():
        ps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps, pcbnew.B_Cu, 0, MM(0.005), pcbnew.ERROR_INSIDE)
        bb = p.GetBoundingBox()
        out.append(("pad", {"B"}, p.GetNetname(), {"B": ps}, (TM(bb.GetLeft()), TM(bb.GetTop()), TM(bb.GetRight()), TM(bb.GetBottom())), f.GetReference()))
    return out


cells, fallback = 0, []
NUDGES = (0.0, 0.5, -0.5, 1.0, -1.0, 1.5, -1.5, 2.0, -2.0, 2.5, -2.5, 3.0, -3.0, 3.5, -3.5, 4.0, -4.0)   # LED moves along its slit line, mm (the outer slits span +-4.25)
for n, s, k in T.led_chain(c, r):
    f = b.FindFootprintByReference(T.led_ref(n, k))
    g = b.FindFootprintByReference(T.led_cap_ref(n, k))
    own = (f.GetReference(), g.GetReference())
    part, cpart = parts[T.led_ref(n, k)], parts[T.led_cap_ref(n, k)]
    o0, u0, _, _ = geometry(f)
    v0 = (-u0[1], u0[0])
    gold = (g.GetPosition(), g.GetOrientationDegrees())
    obst[:] = [q for q in obst if not (q[0] == "pad" and q[5] == f.GetReference())]   # the LED may move
    OBS = near_view(*o0)
    result = None
    small = [nd for nd in NUDGES if abs(nd) <= 1.0]
    big = [nd for nd in NUDGES if abs(nd) > 1.0]
    for mode, nd in ([("cell", x) for x in small] + [("tight", x) for x in small] + [("cell", x) for x in big]
                     + [("tight", x) for x in big] + [("cap", x) for x in NUDGES]):
        if True:
            f.SetPosition(P(o0[0] + v0[0] * nd, o0[1] + v0[1] * nd))
            if nd:
                moved_bad = None
                for p in f.Pads():
                    q = xy(p.GetPosition())
                    moved_bad = hits({"B"}, p.GetNetname(), q, q, 0.4, own)
                    if moved_bad:
                        break
                if moved_bad or courtyard_ok(f, own):
                    continue
            mine = pad_obst(f)                  # the LED's own pads (at this spot) for its stubs and vias
            OBS.extend(mine)
            items, bad = (try_cap(f, g, part, own) if mode == "cap" else try_cell(f, g, part, own, mode == "tight"))
            del OBS[-len(mine):]
            if items is not None:
                result = (mode, nd, items)
        if result:
            break
    if not result:
        OBS = obst
        f.SetPosition(P(*o0)); g.SetPosition(gold[0]); g.SetOrientationDegrees(gold[1])
        obst.extend(pad_obst(f))
        fallback.append(f"{s}{T.LED_CORNER_NAME[k]} ({f.GetReference()}): NOTHING FITS ({bad[0]} {bad[2] if len(bad) > 2 else ''})")
        continue
    OBS = obst
    mode, nd, items = result
    for lay, nn, a_, b2, hw in items:
        if lay == "B":
            track(nn, a_, b2, hw * 2); obst.append(("seg", {"B"}, nn, a_, b2, hw))
        else:
            via(nn, a_, hw * 2); obst.append(("seg", {"F", "B"}, nn, a_, a_, hw))
    for p in g.Pads():
        q = xy(p.GetPosition()); obst.append(("seg", {"B"}, p.GetNetname(), q, q, 0.33))
    obst.extend(pad_obst(f))
    crt[g.GetReference()] = g.GetCourtyard(pcbnew.B_CrtYd)
    crt[f.GetReference()] = f.GetCourtyard(pcbnew.B_CrtYd)
    cells += mode != "cap"
    if mode != "cell" or nd:
        fallback.append(f"{s}{T.LED_CORNER_NAME[k]} ({f.GetReference()}): " + {"cell": "3-via cell", "tight": "tight 3-via cell (0.5 mm vias)", "cap": "no vias fit: cap moved aside, pads left to the router"}[mode]
                        + (f", LED moved {nd:+.1f} mm along its slit line" if nd else ""))

# beads
spots = LAYOUT.get("beads", {}).get(tile, {})
for ref, (a_net, b_net) in T.LED_BEADS.get(tile, {}).items():
    if ref not in spots or b.FindFootprintByReference(ref):
        continue
    part = parts[ref]
    f = pcbnew.FootprintLoad(PRETTY, part["fp"])
    f.SetFPID(pcbnew.LIB_ID("ChessBoard", part["fp"]))
    f.SetReference(ref); f.SetValue(part["val"])
    f.SetPath(pcbnew.KIID_PATH(T.fp_path(tile, T.LED_SHEET, ref)))
    f.SetSheetname(T.LED_SHEET); f.SetSheetfile("leds.kicad_sch")
    f.SetField("LCSC", part["lcsc"]); f.GetFieldByName("LCSC").SetVisible(False)
    x, y, ang = spots[ref]
    f.SetPosition(P(x, y)); b.Add(f)
    f.SetLayerAndFlip(pcbnew.B_Cu)
    f.SetOrientationDegrees(ang); f.SetPosition(P(x, y))
    for p in f.Pads():
        p.SetNet(net(board_net(part, p.GetNumber())))
    f.Reference().SetLayer(pcbnew.B_Fab)
# the gate's 5 V pins follow tile_netlist (U7 runs from its junction's LED 5 V)
for part in T.root_parts(c, r):
    if part["ref"] in ("U7", "C12"):
        f = b.FindFootprintByReference(part["ref"])
        for p in f.Pads():
            v = part["pins"].get(p.GetNumber())
            if v:
                p.SetNet(net(v.lstrip("=")))
pcbnew.SaveBoard(dst, b)
print(f"{tile}: {cells} LED cells (3 vias), beads {list(spots)}; special cases:")
for x in fallback:
    print("  ", x)
