"""Pass 1 of the notch re-route (KiCad's Python). On a COPY of a tile:

    python strip.py <in.kicad_pcb> <out.kicad_pcb> <jobs.json> <edge> <centre> <width> <depth>

 - redraws Edge.Cuts with the notch (edge N/E/S/W, centre along the board edge in
   assembled-board mm, width at the edge, depth) in place of the tile's existing
   notch on that edge;
 - removes every track/via of the bus nets that falls inside the notch (+RIP mm);
 - drops what that leaves without a pad, and writes jobs.json for astar_route.py
   to re-join the pieces that carry pads (per net, nearest pieces first).
Removing items breaks the process afterwards, so this only saves and exits.
"""
import json, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pcbnew
import board_notches as BN

src, dst, jobs_out, edge, centre, width, depth = sys.argv[1:8]
centre, width, depth = float(centre), float(width), float(depth)
MM, TM = pcbnew.FromMM, pcbnew.ToMM
OFF, TILE, RIP = 20.0, 224.0, 1.0
BUS = {"MISO", "MOSI", "SCLK", "RD_RESET", "RD_CS_N", "EXP_CS", "TILE_EN_N"}
b = pcbnew.LoadBoard(src)
name = os.path.basename(src).split("Tile ")[1][:5]
c, r = {"A5-D8": (0, 0), "E5-H8": (1, 0), "A1-D4": (0, 1), "E1-H4": (1, 1)}[name]
gx, gy = c * TILE, r * TILE

# ---- outline
notches = [n for n in BN.load() if n["edge"] != edge or not (
    (gx < n["centre"] < gx + TILE) if edge in "NS" else (gy < n["centre"] < gy + TILE))]
notches.append({"edge": edge, "centre": centre, "width": width, "depth": depth})
corner = ("t" if r == 0 else "b") + ("l" if c == 0 else "r")
pts = BN.outline_points(OFF, OFF, OFF + TILE, OFF + TILE, {corner}, 10.0, notches, gx, gy, 448.0)
segs = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
P = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
pairs = list(zip(pts, pts[1:] + pts[:1]))
assert len(pairs) >= len(segs), (len(pairs), len(segs))
for (pa, pb), sh in zip(pairs, segs):
    sh.SetStart(P(*pa)); sh.SetEnd(P(*pb))
for pa, pb in pairs[len(segs):]:
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*pa)); s.SetEnd(P(*pb))
    s.SetWidth(MM(0.1)); s.SetLayer(pcbnew.Edge_Cuts); b.Add(s)

# ---- notch polygon in board coordinates
lo = gx if edge in "NS" else gy
npoly = BN.notch_pts(edge, centre - lo, width, depth, OFF, OFF, OFF + TILE, OFF + TILE)


def sat(poly, rect):
    rx0, ry0, rx1, ry1 = rect
    rp = [(rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1)]
    axes = [(1, 0), (0, 1)] + [(-(yb - ya), xb - xa) for (xa, ya), (xb, yb) in zip(poly, poly[1:] + poly[:1])]
    for ax, ay in axes:
        pa = [x * ax + y * ay for x, y in poly]
        pb = [x * ax + y * ay for x, y in rp]
        if max(pa) <= min(pb) or max(pb) <= min(pa):
            return False
    return True


# ---- items of the bus nets
items = []
for t in b.GetTracks():
    n = t.GetNetname()
    if n not in BUS and not n.startswith("BSS_"):
        continue
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        x, y = TM(p.x), TM(p.y)
        rr = TM(t.GetWidth(pcbnew.F_Cu)) / 2
        items.append(dict(kind="via", net=n, pts=[(x, y)], layers={"F", "B"}, obj=t,
                          bbox=(x - rr, y - rr, x + rr, y + rr), w=rr * 2))
    else:
        a, e = t.GetStart(), t.GetEnd()
        w = TM(t.GetWidth())
        xs = sorted((TM(a.x), TM(e.x)))
        ys = sorted((TM(a.y), TM(e.y)))
        items.append(dict(kind="seg", net=n, pts=[(TM(a.x), TM(a.y)), (TM(e.x), TM(e.y))],
                          layers={"F" if t.GetLayer() == pcbnew.F_Cu else "B"}, obj=t,
                          bbox=(xs[0] - w / 2, ys[0] - w / 2, xs[1] + w / 2, ys[1] + w / 2), w=w))
pads = {}
for f in b.GetFootprints():
    for p in f.Pads():
        n = p.GetNetname()
        if n in BUS or n.startswith("BSS_"):
            bb = p.GetBoundingBox()
            ls = {"F"} if p.IsOnLayer(pcbnew.F_Cu) else set()
            if p.IsOnLayer(pcbnew.B_Cu):
                ls.add("B")
            pads.setdefault(n, []).append((f"{f.GetReference()}.{p.GetNumber()}", ls,
                                           (TM(bb.GetLeft()), TM(bb.GetTop()), TM(bb.GetRight()), TM(bb.GetBottom()))))

TOL = 0.03


def pt_on_seg(p, a, bq, tol):
    ax, ay = a
    bx, by = bq
    px, py = p
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + u * dx), py - (ay + u * dy)) <= tol


def touches(it, jt):
    """do two copper items (same net) conduct to each other?"""
    if not (it["layers"] & jt["layers"]):
        return False
    for p in it["pts"]:
        if jt["kind"] == "via" and math.hypot(p[0] - jt["pts"][0][0], p[1] - jt["pts"][0][1]) <= jt["w"] / 2 + 0.01:
            return True
        if jt["kind"] == "seg" and pt_on_seg(p, jt["pts"][0], jt["pts"][1], TOL):
            return True
    for p in jt["pts"]:
        if it["kind"] == "via" and math.hypot(p[0] - it["pts"][0][0], p[1] - it["pts"][0][1]) <= it["w"] / 2 + 0.01:
            return True
        if it["kind"] == "seg" and pt_on_seg(p, it["pts"][0], it["pts"][1], TOL):
            return True
    return False


def components(net, its):
    """union-find over the items of one net; returns [(item indexes, pad refs)]"""
    n = len(its)
    par = list(range(n))

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for i in range(n):
        for j in range(i + 1, n):
            if touches(its[i], its[j]):
                par[f(i)] = f(j)
    comp = {}
    for i in range(n):
        comp.setdefault(f(i), set()).add(i)
    out = []
    for idx in comp.values():
        pr = set()
        for ref, ls, bb in pads.get(net, []):
            for i in idx:
                it = its[i]
                if it["layers"] & ls and any(bb[0] - 0.02 <= p[0] <= bb[2] + 0.02 and bb[1] - 0.02 <= p[1] <= bb[3] + 0.02
                                             for p in it["pts"]):
                    pr.add(ref)
                    break
        out.append((idx, pr))
    return out


# ---- clip the lanes against the notch (expanded by RIP + half the track width)
cx = sum(p[0] for p in npoly) / 4
cy = sum(p[1] for p in npoly) / 4
planes = []                         # (nx, ny, c): inside is nx*x + ny*y <= c
for (xa, ya), (xb, yb) in zip(npoly, npoly[1:] + npoly[:1]):
    nx_, ny_ = (yb - ya), -(xb - xa)
    L = math.hypot(nx_, ny_)
    nx_, ny_ = nx_ / L, ny_ / L
    if nx_ * (cx - xa) + ny_ * (cy - ya) > 0:      # make it point away from the centre
        nx_, ny_ = -nx_, -ny_
    planes.append((nx_, ny_, nx_ * xa + ny_ * ya))


def clip_interval(a, bq, m):
    """t-interval of segment a-bq inside the notch grown by m, or None"""
    t0, t1 = 0.0, 1.0
    for nx_, ny_, c in planes:
        da = nx_ * a[0] + ny_ * a[1] - (c + m)
        db = nx_ * bq[0] + ny_ * bq[1] - (c + m)
        if da > 0 and db > 0:
            return None
        if da > 0:
            t0 = max(t0, da / (da - db))
        elif db > 0:
            t1 = min(t1, da / (da - db))
    return (t0, t1) if t0 < t1 else None


def lerp(a, bq, t):
    return (a[0] + (bq[0] - a[0]) * t, a[1] + (bq[1] - a[1]) * t)


by_net = {}
for it in items:
    by_net.setdefault(it["net"], []).append(it)
jobs, report, dead_orig = [], [], set()
plan = {}                           # id(original seg obj) -> list of alive pieces (pts) ; filled below
total_gone = 0
for net, its in sorted(by_net.items()):
    keep, gone = [], []
    for it in its:
        if it["kind"] == "via":
            x, y = it["pts"][0]
            r_ = it["w"] / 2
            if all(nx_ * x + ny_ * y <= c + RIP + r_ for nx_, ny_, c in planes):
                gone.append(it)
            else:
                keep.append(it)
            continue
        a, bq = it["pts"]
        iv = clip_interval(a, bq, RIP + it["w"] / 2)
        if iv is None:
            keep.append(it)
            continue
        t0, t1 = iv
        mk = lambda p0, p1, orig=it: dict(kind="seg", net=net, pts=[p0, p1], layers=orig["layers"], obj=orig["obj"],
                                          bbox=None, w=orig["w"], orig=orig)
        gone.append(mk(lerp(a, bq, t0), lerp(a, bq, t1)))
        if t0 > 1e-6 and math.hypot(*(lerp(a, bq, t0)[k] - a[k] for k in (0, 1))) > 0.02:
            keep.append(mk(a, lerp(a, bq, t0)))
        if t1 < 1 - 1e-6 and math.hypot(*(lerp(a, bq, t1)[k] - bq[k] for k in (0, 1))) > 0.02:
            keep.append(mk(lerp(a, bq, t1), bq))
    if not gone:
        continue
    total_gone += len(gone)
    comps = components(net, keep)

    def cut_ends(idxs):
        res = []
        for i in idxs:
            it = keep[i]
            for g in gone:
                if not (it["layers"] & g["layers"]) or not touches(it, g):
                    continue
                for p in (it["pts"] if it["kind"] == "seg" else [it["pts"][0]]):
                    hit = (g["kind"] == "seg" and pt_on_seg(p, g["pts"][0], g["pts"][1], TOL)) or                           (g["kind"] == "via" and math.hypot(p[0] - g["pts"][0][0], p[1] - g["pts"][0][1]) <= g["w"] / 2 + 0.01)
                    if hit:
                        res.append((p, sorted(it["layers"])[0] if it["kind"] == "seg" else "F"))
        return res
    padc = [(idx, pr) for idx, pr in comps if pr]
    alive = {i for idx, pr in padc for i in idx}
    for i, it in enumerate(keep):
        pass
    for g in gone:
        if g["kind"] == "via":
            dead_orig.add(id(g["obj"]))
    alive_items = [keep[i] for i in sorted(alive)]
    # every original segment: its alive pieces
    for it in its:
        if it["kind"] == "seg":
            plan.setdefault(id(it["obj"]), [])
    for it in alive_items:
        if it["kind"] == "seg":
            plan[id(it["obj"])].append(it["pts"])
        else:
            pass
    for it in keep:                 # kept vias that reach no pad are dropped too
        if it["kind"] == "via" and it not in alive_items:
            dead_orig.add(id(it["obj"]))
    if len(padc) <= 1:
        report.append(f"{net}: {len(gone)} pieces cut away, {len(padc)} piece with pads (nothing to join)")
        continue
    ends = [cut_ends(idx) for idx, pr in padc]
    main = max(range(len(padc)), key=lambda k: len(padc[k][0]))
    joined, todo = {main}, set(range(len(padc))) - {main}
    while todo:
        best = None
        for k in todo:
            for p, L in ends[k]:
                for m in joined:
                    for q, L2 in ends[m]:
                        dd = math.hypot(p[0] - q[0], p[1] - q[1])
                        if best is None or dd < best[0]:
                            best = (dd, k, p, L, q, L2)
        if best is None:
            report.append(f"{net}: piece {sorted(padc[min(todo)][1])} has no cut end")
            break
        dd, k, p, L, q, L2 = best
        box = [q[0] - 1.2, q[1] - 1.2, q[0] + 1.2, q[1] + 1.2]
        jobs.append({"net": net, "from": [f"pt:{p[0]:.4f},{p[1]:.4f},{L}"],
                     "to": ["netbox:" + ",".join(f"{v:.3f}" for v in box)], "gap": round(dd, 1)})
        joined.add(k)
        todo.discard(k)
    report.append(f"{net}: {len(gone)} pieces cut away, {len(padc)} pieces with pads -> {len(padc) - 1} jobs")

# ---- apply to the board
n_rm = n_new = 0
for it in items:
    o = it["obj"]
    if it["kind"] == "via":
        if id(o) in dead_orig:
            b.Remove(o); n_rm += 1
        continue
    if id(o) not in plan:
        continue                     # untouched net
    pcs = plan[id(o)]
    if not pcs:
        b.Remove(o); n_rm += 1
        continue
    first = pcs[0]
    o.SetStart(P(*first[0])); o.SetEnd(P(*first[1]))
    for pts_ in pcs[1:]:
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(P(*pts_[0])); t.SetEnd(P(*pts_[1])); t.SetWidth(o.GetWidth()); t.SetLayer(o.GetLayer())
        t.SetNet(o.GetNet()); b.Add(t); n_new += 1
pcbnew.SaveBoard(dst, b)
jobs.sort(key=lambda j: j["gap"])
json.dump({"jobs": jobs, "notch": npoly}, open(jobs_out, "w"), indent=1)
print(chr(10).join(report))
print(f"removed {n_rm} items, split off {n_new} pieces, {len(jobs)} re-join jobs ->", jobs_out)
