"""Small helpers for the piece boards (KiCad's Python). Board coordinates are the piece's: x right, y FORWARD, mm;
the page origin sits at (100, 100) and y is flipped on the way in."""
import math, os, re, subprocess, sys, tempfile
import pcbnew
import paths
from piece_pro import project
CLI = r"C:\Program Files\KiCad\9.0\bin\kicad-cli.exe"
OX = OY = 100.0
MM = pcbnew.FromMM


def P(x, y): return pcbnew.VECTOR2I(MM(OX + x), MM(OY - y))


def new_board(name, thickness):
    d = os.path.join(paths.PRODUCT, name)
    p = os.path.join(d, name + ".kicad_pcb")
    if os.path.exists(p + ".lck") or os.path.exists(os.path.join(d, "~" + name + ".kicad_pcb.lck")):
        sys.exit("the board is open in KiCad")
    b = pcbnew.NewBoard(p) if not os.path.exists(p) else pcbnew.CreateEmptyBoard()
    b.SetFileName(p)
    b.GetDesignSettings().SetBoardThickness(MM(thickness))
    return b


def netlist(name):
    """{ref: (value, footprint, fields, path, {pin: net})} from the schematic"""
    sys.path.insert(0, r"C:\Users\15129\Desktop\Projects\KiCad\tools")
    from sexp import parse, find, get, unq
    out = os.path.join(tempfile.gettempdir(), name + ".net")
    subprocess.run([CLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", out, os.path.join(paths.PRODUCT, name, name + ".kicad_sch")], check=True, stdout=subprocess.DEVNULL)
    r = parse(open(out, encoding="utf-8").read())
    parts = {}
    for c in find(get(r, "components"), "comp"):
        fl = {unq(get(f, "name")[1]): (unq(f[2]) if len(f) > 2 and not isinstance(f[2], list) else "") for f in find(get(c, "fields") or [], "field")}
        parts[unq(get(c, "ref")[1])] = [unq(get(c, "value")[1]), unq(get(c, "footprint")[1]), fl, "/" + unq(get(c, "tstamps")[1]), {}]
    for n in find(get(r, "nets"), "net"):
        for nd in find(n, "node"):
            parts[unq(get(nd, "ref")[1])][4][unq(get(nd, "pin")[1])] = unq(get(n, "name")[1])
    return parts


def add_parts(b, name, place):
    """place: {ref: (x, y, rotation)}; every schematic part must be in it"""
    parts = netlist(name)
    miss = set(parts) ^ set(place)
    if miss:
        sys.exit("placement and schematic disagree on: %s" % sorted(miss))
    nets, out = {}, {}
    for ref, (val, fpn, fl, path, pins) in parts.items():
        lib, f = fpn.split(":")
        fp = pcbnew.FootprintLoad(paths.PRETTY, f)
        if fp is None:
            sys.exit("no footprint %s" % fpn)
        fp.SetFPIDAsString(fpn); fp.SetReference(ref); fp.SetValue(val); fp.SetPath(pcbnew.KIID_PATH(path))
        for k, v in fl.items():
            if k not in ("Reference", "Value", "Footprint", "Datasheet", "Description") and v:
                fp.SetField(k, v)
        for fld in fp.GetFields():
            if fld.GetName() not in ("Reference", "Value"):
                fld.SetVisible(False)
        b.Add(fp)
        x, y, a = place[ref][:3]; opt = place[ref][3:]         # options: "B" = body below the board, "c" = place by the pads' middle
        fp.SetPosition(P(x, y))
        if "B" in opt:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(a)
        if "c" in opt:
            q = [pd.GetPosition() for pd in fp.Pads()]
            fp.Move(P(x, y) - pcbnew.VECTOR2I(sum(p.x for p in q) // len(q), sum(p.y for p in q) // len(q)))
        for pd in fp.Pads():
            nn = pins.get(pd.GetNumber())
            if nn:
                if nn not in nets:
                    nets[nn] = pcbnew.NETINFO_ITEM(b, nn); b.Add(nets[nn])
                pd.SetNet(nets[nn])
        out[ref] = fp
    return out


def _edge(b, shape):
    s = pcbnew.PCB_SHAPE(b, shape); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.05)); return s


def circle(b, x, y, r):
    s = _edge(b, pcbnew.SHAPE_T_CIRCLE); s.SetCenter(P(x, y)); s.SetEnd(P(x + r, y)); b.Add(s)


def seg(b, a, c):
    s = _edge(b, pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*c)); b.Add(s)


def arc(b, r, a0, a1):
    m = (a0 + a1) / 2; q = [P(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in (a0, m, a1)]
    k = _edge(b, pcbnew.SHAPE_T_ARC); k.SetArcGeometry(*q); b.Add(k)


def pour(b, net, layers, pts, gap=0.2, prio=0):
    z = pcbnew.ZONE(b); z.SetNet(b.FindNet(net)); ls = pcbnew.LSET()
    for l in layers:
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for x, y in pts:
        q = P(x, y); o.Append(q.x, q.y)
    z.SetLocalClearance(MM(gap)); z.SetMinThickness(MM(0.2)); z.SetThermalReliefGap(MM(0.2)); z.SetThermalReliefSpokeWidth(MM(0.3))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); z.SetAssignedPriority(prio); b.Add(z); return z


def inside(p, poly):
    c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0:
            c = not c
    return c


def fanout(b, nets, ep=(), region=None, edge=None, pre=(), d=0.5, h=0.3, keep=()):
    """a via beside every SMD pad on a plane net (never in the pad, except ground vias in the drivers' ground pads), with a
    short track, all locked, so that the router only has the signals left. region: keep a net's vias inside this polygon.
    pre: hand-laid runs (net, width, points, via at the end?, pads they serve). keep: (net, width, points) laid on an inner
    layer, which other nets' vias stay clear of."""
    TM = pcbnew.ToMM; F = pcbnew.F_Cu
    pads = [p for f in b.GetFootprints() for p in f.Pads()]
    outl = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(outl)
    vias, trk, fail = [], [], []

    def put(x, y, net):
        v = pcbnew.PCB_VIA(b); v.SetPosition(P(x, y)); v.SetWidth(MM(d)); v.SetDrill(MM(h)); v.SetNet(b.FindNet(net)); v.SetLocked(True); b.Add(v); vias.append((x, y, net))

    def wire(a, c, net, w):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(MM(w)); t.SetLayer(F); t.SetNet(b.FindNet(net)); t.SetLocked(True); b.Add(t); trk.append((a, c, net, w))

    def segd(p, a, c):
        L = math.dist(a, c) ** 2 or 1e-9; t = max(0, min(1, ((p[0] - a[0]) * (c[0] - a[0]) + (p[1] - a[1]) * (c[1] - a[1])) / L))
        return math.dist(p, (a[0] + t * (c[0] - a[0]), a[1] + t * (c[1] - a[1])))

    for r in ep:
        f = b.FindFootprintByReference(r); q = [p for p in f.Pads() if p.GetNumber() == "9"]
        big = max(q, key=lambda p: p.GetSize().x * p.GetSize().y); c = big.GetPosition(); cx, cy = TM(c.x) - OX, OY - TM(c.y)
        for s in (1, -1):
            put(cx, cy + 0.5 * s, "GND")
        g4 = [p for p in f.Pads() if p.GetNumber() == "4"][0].GetPosition(); a = (TM(g4.x) - OX, OY - TM(g4.y))
        wire(a, (cx, a[1]), "GND", 0.25)
    served = set()
    for net, w, pts, v, who in pre:
        for m, n in zip(pts, pts[1:]):
            wire(m, n, net, w)
        if v:
            put(*pts[-1], net)
        served |= set(who)
    todo = [p for p in pads if p.GetNetname() in nets and "%s.%s" % (p.GetParentFootprint().GetReference(), p.GetNumber()) not in served and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.GetNumber() and
            not (p.GetParentFootprint().GetReference() in ep and p.GetNumber() in ("4", "9"))]
    todo.sort(key=lambda p: p.GetSize().x * p.GetSize().y)                 # the small, hemmed-in pads first
    for p in todo:
        net = p.GetNetname(); q = p.GetPosition(); x, y = TM(q.x) - OX, OY - TM(q.y)
        fc = p.GetParentFootprint().GetPosition(); away = math.atan2((OY - TM(fc.y)) * -1 + y, x - (TM(fc.x) - OX))
        near = [o for o in pads if (o.GetPosition() - q).EuclideanNorm() < MM(5)]
        w = min(0.4, TM(min(p.GetSize().x, p.GetSize().y))); best = None
        for k in range(24):
            for sg in (1, -1):
                a = away + sg * k * math.pi / 24
                for L in [0.4 + 0.05 * i for i in range(33)]:
                    vx, vy = x + L * math.cos(a), y + L * math.sin(a); v = P(vx, vy)
                    if p.GetEffectiveShape(F).Collide(v, MM(d / 2 + 0.08)):
                        continue
                    if region and net in region and not (inside((vx, vy), region[net]) and min(segd((vx, vy), m, n) for m, n in zip(region[net], region[net][1:] + region[net][:1])) > 0.45):
                        continue
                    if region and any(n != net and net != "GND" and (inside((vx, vy), R) or min(segd((vx, vy), m, n_) for m, n_ in zip(R, R[1:] + R[:1])) < 0.45) for n, R in region.items()):
                        continue
                    if not outl.Collide(v) or (edge and math.hypot(vx, vy) > edge - 1.3) or outl.Outline(0).Distance(v, True) < MM(1.3):   # planes stay 1 mm off the edge (.kicad_dru)
                        continue
                    if any(kn != net and min(segd((vx, vy), m, n) for m, n in zip(kp, kp[1:])) < d / 2 + kw / 2 + 0.16 for kn, kw, kp in keep):
                        continue
                    s = pcbnew.SEG(q, v); ok = True
                    for o in near:
                        if o is p or (o.GetParentFootprint() == p.GetParentFootprint() and o.GetPosition() == q):
                            continue
                        same = o.GetNetname() == net; sh = o.GetEffectiveShape(F)
                        if sh.Collide(v, MM(d / 2 + (0.08 if same else 0.2))) or (not same and sh.Collide(s, MM(w / 2 + 0.155))):
                            ok = False; break
                    if not ok:
                        continue
                    if any(math.dist((vx, vy), z[:2]) < (0.62 if z[2] == net else 0.72) or (z[2] != net and segd(z[:2], (x, y), (vx, vy)) < d / 2 + w / 2 + 0.16) for z in vias):
                        continue
                    if any(z[2] != net and min(segd((vx, vy), z[0], z[1]), segd((x, y), z[0], z[1])) < d / 2 + z[3] / 2 + 0.16 for z in trk):
                        continue
                    c = L + 0.03 * k
                    if best is None or c < best[0]:
                        best = (c, vx, vy)
                    break
        if best is None:
            fail.append("%s.%s %s" % (p.GetParentFootprint().GetReference(), p.GetNumber(), net)); continue
        put(best[1], best[2], net); wire((x, y), best[1:], net, w)
    print(len(vias), "plane vias;", "no room for: " + ", ".join(fail) if fail else "every pad has one")


def boxslot(b, x0, x1, y0, y1):
    q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for a, c in zip(q, q[1:] + q[:1]):
        seg(b, a, c)


def capsule(b, a, c, r):
    d = math.dist(a, c); ux, uy = (c[0] - a[0]) / d, (c[1] - a[1]) / d; nx, ny = -uy, ux
    for s in (1, -1):
        seg(b, (a[0] + s * nx * r, a[1] + s * ny * r), (c[0] + s * nx * r, c[1] + s * ny * r))
    for (cx, cy), s in ((a, -1), (c, 1)):
        k = _edge(b, pcbnew.SHAPE_T_ARC)
        k.SetArcGeometry(P(cx + nx * r, cy + ny * r), P(cx + s * ux * r, cy + s * uy * r), P(cx - nx * r, cy - ny * r)); b.Add(k)


def track(b, pts, net, layer, w):
    """a polyline of tracks"""
    n = b.FindNet(net)
    for a, c in zip(pts, pts[1:]):
        if math.dist(a, c) > 1e-6:
            t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(n); b.Add(t)


def via(b, x, y, net, d=0.5, h=0.3):
    v = pcbnew.PCB_VIA(b); v.SetPosition(P(x, y)); v.SetWidth(MM(d)); v.SetDrill(MM(h)); v.SetNet(b.FindNet(net)); b.Add(v)


def silk(b, text, x, y, h=1.0, rot=0, back=False):
    t = pcbnew.PCB_TEXT(b); t.SetText(text); t.SetPosition(P(x, y)); t.SetLayer(pcbnew.B_SilkS if back else pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h))); t.SetTextThickness(MM(max(0.12, h * 0.14))); t.SetTextAngleDegrees(rot); t.SetMirrored(back)
    b.Add(t); return t


def finish(b, name):
    p = os.path.join(paths.PRODUCT, name, name + ".kicad_pcb")
    pcbnew.SaveBoard(p, b)
    t = open(p, encoding="utf-8").read()
    t = re.sub(r'\(paper "[^"]*"\)', '(paper "A4")', t, count=1)
    open(p, "w", encoding="utf-8", newline="\n").write(t)
    project(name)
    print("saved", p, len(b.GetFootprints()), "footprints")
