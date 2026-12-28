"""ep_vias.py board.kicad_pcb [--per 3] -- ground vias at every reader chip (KiCad's Python).

Run with C:\\Program Files\\KiCad\\9.0\\bin\\python.exe. The ST25R100's centre pad often has only one way out on
its own layer; a via drops it into the pour on the other side of the board. Up to --per 0.6/0.3 vias per
chip (tented) on the chip's ground traces, else one in free space on a short stub. A via in the chip's own
ground (centre) pad is fine (user, 2026-12-26); **never in or on any other pad**: those keep the via's ring
0.1 mm off. Every other net is at least 0.2 mm away on both layers, vias at least 1.1 mm apart. Refills the
zones. Edits the board in place.
"""
import math, sys
import pcbnew

MM, TM = pcbnew.FromMM, pcbnew.ToMM
board = sys.argv[1]
PER = int(sys.argv[sys.argv.index("--per") + 1]) if "--per" in sys.argv else 3
R, CLR = 0.3, 0.205
b = pcbnew.LoadBoard(board)
net = b.FindNet("GND")
segs, rects, vias, bsegs = [], [], [], []
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        vias.append((TM(t.GetPosition().x), TM(t.GetPosition().y), TM(t.GetWidth(pcbnew.F_Cu)) / 2, t.GetNetname()))
    elif t.GetNetname() != "GND":
        segs.append((TM(t.GetStart().x), TM(t.GetStart().y), TM(t.GetEnd().x), TM(t.GetEnd().y), TM(t.GetWidth()) / 2))
        if t.IsOnLayer(pcbnew.B_Cu):
            bsegs.append(segs[-1])
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname() != "GND" and p.IsOnCopperLayer():
            q = p.GetBoundingBox()
            rects.append((TM(q.GetX()), TM(q.GetY()), TM(q.GetRight()), TM(q.GetBottom())))


allpads = []                      # every SMD pad's copper but the chips' ground pads: no via on any of them
for f in b.GetFootprints():
    for p in f.Pads():
        q = p.GetBoundingBox()
        if "ST25R100" in f.GetValue() and p.GetNetname() == "GND" and TM(q.GetWidth()) * TM(q.GetHeight()) >= 1.5:
            continue
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and (p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.B_Cu)):
            lay = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
            ps = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(ps, lay, MM(R + 0.1), MM(0.002), pcbnew.ERROR_OUTSIDE)
            bb = p.GetBoundingBox(); bb.Inflate(MM(R + 0.1))
            allpads.append((ps, bb))


def on_pad(x, y):
    q = pcbnew.VECTOR2I(MM(x), MM(y))
    return any(bb.Contains(q) and ps.Collide(q) for ps, bb in allpads)


def seg_dist(x, y, s):
    ax, ay, bx, by = s[:4]
    dx, dy = bx - ax, by - ay
    k = 0 if not (dx or dy) else max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - ax - k * dx, y - ay - k * dy)


def hasf(x, y):
    """is there top-layer ground pour for a via here to drop into?"""
    return any(f.Collide(pcbnew.VECTOR2I(MM(x + i), MM(y + j))) for f in fills
               for i, j in ((0, 0), (0.35, 0), (-0.35, 0), (0, 0.35), (0, -0.35)))


def stub(cx, cy, pads):
    """no room on the ground traces: a via in free space near the chip, over top pour and clear of every pad,
    with a short bottom stub to the chip's own ground trace"""
    goals = []
    for t in b.GetTracks():
        if t.GetClass() != "PCB_VIA" and t.GetNetname() == "GND" and t.IsOnLayer(pcbnew.B_Cu):
            a, z = t.GetStart(), t.GetEnd()
            goals += [(TM(a.x + (z.x - a.x) * k / 40), TM(a.y + (z.y - a.y) * k / 40)) for k in range(41)]
    goals = [g for g in goals if math.hypot(g[0] - cx, g[1] - cy) < 4]
    boxes = [(TM(q.GetX()), TM(q.GetY()), TM(q.GetRight()), TM(q.GetBottom())) for q in (p.GetBoundingBox() for p in pads)]
    best = None
    for i in range(-50, 51):
        for j in range(-50, 51):
            x, y = cx + i * 0.1, cy + j * 0.1
            if slack(x, y) < 0 or not hasf(x, y):
                continue
            if any(math.hypot(max(q[0] - x, 0, x - q[2]), max(q[1] - y, 0, y - q[3])) < R + 0.05 for q in boxes):
                continue
            for g in sorted(goals, key=lambda g: math.hypot(g[0] - x, g[1] - y))[:25]:
                d = math.hypot(g[0] - x, g[1] - y)
                if d > 1.8:
                    break
                if all(slack_b(x + (g[0] - x) * k / 30, y + (g[1] - y) * k / 30, 0.075) >= 0 for k in range(31)):
                    score = math.hypot(g[0] - cx, g[1] - cy) + d
                    if best is None or score < best[0]:
                        best = (score, x, y, g)
                    break
    return best


def slack_b(x, y, half=0.1):
    """clearance left for a 0.2 mm bottom track at (x, y)"""
    m = 9.0
    for s in bsegs:
        if abs(s[0] - x) < 30 and abs(s[1] - y) < 30:
            m = min(m, seg_dist(x, y, s) - s[4] - half - CLR)
    for r in rects:
        if abs(r[0] - x) < 6 and abs(r[1] - y) < 6:
            m = min(m, math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3])) - half - CLR)
    for vx, vy, vr, vn in vias:
        if vn != "GND" and math.hypot(vx - x, vy - y) < 3:
            m = min(m, math.hypot(vx - x, vy - y) - vr - half - CLR)
    return m


def slack(x, y):
    if on_pad(x, y):
        return -1.0
    m = 9.0
    for s in segs:
        if abs(s[0] - x) < 30 and abs(s[1] - y) < 30:
            m = min(m, seg_dist(x, y, s) - s[4] - R - CLR)
    for r in rects:
        if abs(r[0] - x) < 6 and abs(r[1] - y) < 6:
            m = min(m, math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3])) - R - CLR)
    for vx, vy, vr, vn in vias:
        d = math.hypot(vx - x, vy - y)
        if d < 3:
            m = min(m, d - vr - R - (CLR if vn != "GND" else 0.05))
    return m


fills = [z.GetFilledPolysList(pcbnew.F_Cu) for z in b.Zones()
         if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.IsOnLayer(pcbnew.F_Cu)]
added, none = 0, []
for f in b.GetFootprints():
    if "ST25R100" not in f.GetValue():
        continue
    pads = [p for p in f.Pads() if p.GetNetname() == "GND" and p.IsOnCopperLayer()]
    ep = max(pads, key=lambda p: p.GetBoundingBox().GetWidth() * p.GetBoundingBox().GetHeight())
    cx, cy = TM(ep.GetPosition().x), TM(ep.GetPosition().y)
    half = TM(ep.GetBoundingBox().GetWidth()) / 2 - 0.2
    n = int(half / 0.05)
    cands = [(slack(cx + i * 0.05, cy + j * 0.05), cx + i * 0.05, cy + j * 0.05) for i in range(-n, n + 1) for j in range(-n, n + 1)]
    for t in b.GetTracks():          # the chip's own ground stubs beside it
        if t.GetClass() == "PCB_VIA" or t.GetNetname() != "GND" or not t.IsOnLayer(pcbnew.B_Cu):
            continue
        a, z = t.GetStart(), t.GetEnd()
        if min(math.hypot(TM(q.x) - cx, TM(q.y) - cy) for q in (a, z)) < 3.0:
            for k in range(41):
                x, y = TM(a.x + (z.x - a.x) * k / 40), TM(a.y + (z.y - a.y) * k / 40)
                if math.hypot(x - cx, y - cy) < 5.0:
                    cands.append((slack(x, y), x, y))
    cands = [c for c in cands if c[0] >= 0 and hasf(c[1], c[2])]
    picked = []
    while cands and len(picked) < PER:
        # spread them: the free spot furthest from those already chosen, then the roomiest
        c = max(cands, key=lambda c: (min([math.hypot(c[1] - q[1], c[2] - q[2]) for q in picked] or [9]), c[0]))
        picked.append(c)
        cands = [d for d in cands if math.hypot(d[1] - c[1], d[2] - c[2]) >= 1.1]
    if not picked:
        s_ = stub(cx, cy, list(f.Pads()))
        if s_:
            _, x, y, e = s_
            picked.append((0, x, y))
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(pcbnew.VECTOR2I(MM(x), MM(y)))
            t.SetEnd(pcbnew.VECTOR2I(MM(e[0]), MM(e[1])))
            t.SetWidth(MM(0.15))
            t.SetLayer(pcbnew.B_Cu)
            t.SetNet(net)
            b.Add(t)
        else:
            none.append(f.GetReference())
    for _, x, y in picked:
        v = pcbnew.PCB_VIA(b)
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetDrill(MM(0.3))
        v.SetWidth(pcbnew.F_Cu, MM(0.6))
        v.SetNet(net)
        b.Add(v)
        added += 1
print(f"{added} vias added; chips with no room: {none}")
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(board, b)
