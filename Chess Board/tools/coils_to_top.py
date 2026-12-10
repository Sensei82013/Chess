"""coils_to_top.py <tile> <in.kicad_pcb> <out.kicad_pcb> [--check] -- move every reader coil from B.Cu to F.Cu.

KiCad's Python. User, 2026-11-28: "move the coils to be on the top copper layer ... Just the
coils, the components should stay at the bottom".

Per square (net /<SQ>/ANT, coil centred on the square, outer turn centreline r 14.8 mm):
  spiral   the 0.4 mm B.Cu segments with both ends inside r 15.05  -> F.Cu
  bridge   the F.Cu segment that carried the inner end over the turns -> B.Cu
           (its inner via stays: it now joins the F.Cu spiral to the B.Cu bridge; its outer
           via joins only B.Cu tracks after the move, so it is removed)
  leg      the B.Cu segment from the outer turn's end to the AE pad: its first 0.7 mm becomes
           F.Cu and a via drops to the rest of the leg (no via in the pad)
The AE pads, the damping resistors and the rest of the reader stay on the bottom.

Before moving a square it checks that no other net's F.Cu copper comes within clearance of
the coil (a coil on F.Cu would short to a top-layer track that used to cross it). Such a
square is reported and left alone. --check reports without writing.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import tile_netlist as T

MM, TM = pcbnew.FromMM, pcbnew.ToMM
R_IN = 15.05            # spiral: both ends inside this radius
R_INNER_VIA = 11.8      # the bridge's inner via sits inside the inner turn
LEG_F = 0.7             # length of the leg that moves up with the coil
CLR = 0.2               # board clearance
VIA_D, VIA_DRILL = 0.6, 0.3


def seg_seg(a, b, c, d):
    """Distance between segments ab and cd (tuples of mm)."""
    def ps(p, q, r):
        vx, vy = r[0] - q[0], r[1] - q[1]
        L = vx * vx + vy * vy
        t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - q[0]) * vx + (p[1] - q[1]) * vy) / L))
        return math.hypot(p[0] - q[0] - t * vx, p[1] - q[1] - t * vy)
    def cross(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1, d2, d3, d4 = cross(c, d, a), cross(c, d, b), cross(a, b, c), cross(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
        return 0.0
    return min(ps(a, c, d), ps(b, c, d), ps(c, a, b), ps(d, a, b))


def mm(v):
    return (TM(v.x), TM(v.y))


def foreign_f(b, cx, cy, reach):
    """Other nets' F.Cu copper near the coil: [(kind, (a, b) segment in mm, half width, net)]."""
    out = []
    for t in b.GetTracks():
        if t.GetNetname().endswith("/ANT"):
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            p = mm(t.GetPosition())
            if math.hypot(p[0] - cx, p[1] - cy) < reach:
                out.append(("via", (p, p), TM(t.GetWidth(pcbnew.F_Cu)) / 2, t.GetNetname()))
        elif t.GetLayer() == pcbnew.F_Cu:
            a, e = mm(t.GetStart()), mm(t.GetEnd())
            if seg_seg((cx, cy), (cx, cy), a, e) < reach:
                out.append(("track", (a, e), TM(t.GetWidth()) / 2, t.GetNetname()))
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(pcbnew.F_Cu) and not p.GetNetname().endswith("/ANT"):
                q = mm(p.GetPosition())
                bb = p.GetBoundingBox()
                r = max(TM(bb.GetWidth()), TM(bb.GetHeight())) / 2
                if math.hypot(q[0] - cx, q[1] - cy) < reach + r:
                    out.append(("pad", (q, q), r, p.GetNetname()))
    return out


def move_square(b, sq, cx, cy, check):
    net = f"/{sq}/ANT"
    tracks = [t for t in b.GetTracks() if t.GetNetname() == net and t.Type() != pcbnew.PCB_VIA_T]
    vias = [t for t in b.GetTracks() if t.GetNetname() == net and t.Type() == pcbnew.PCB_VIA_T]
    r = lambda p: math.hypot(p[0] - cx, p[1] - cy)
    spiral, legs, bridge = [], [], []
    for t in tracks:
        a, e = mm(t.GetStart()), mm(t.GetEnd())
        w = TM(t.GetWidth())
        if t.GetLayer() == pcbnew.F_Cu:
            bridge.append(t)
        elif abs(w - 0.4) < 0.01 and t.GetLayer() == pcbnew.B_Cu:
            ins = (r(a) <= R_IN) + (r(e) <= R_IN)
            if ins == 2:
                spiral.append(t)
            elif ins == 1:
                legs.append(t)
    inner = [v for v in vias if r(mm(v.GetPosition())) < R_INNER_VIA]
    outer = [v for v in vias if r(mm(v.GetPosition())) >= R_INNER_VIA]
    if not (len(spiral) > 200 and len(legs) == 1 and len(bridge) == 1 and len(inner) == 1 and len(outer) == 1):
        return f"{sq}: unexpected coil ({len(spiral)} spiral, {len(legs)} legs, {len(bridge)} bridge, {len(inner)}+{len(outer)} vias): left alone"
    leg = legs[0]
    a, e = mm(leg.GetStart()), mm(leg.GetEnd())
    J, Q = (a, e) if r(a) <= R_IN else (e, a)
    L = math.hypot(Q[0] - J[0], Q[1] - J[1])
    s = LEG_F if L > LEG_F + 0.5 else L / 2
    P = (J[0] + (Q[0] - J[0]) * s / L, J[1] + (Q[1] - J[1]) * s / L)
    # the new F.Cu copper: spiral + leg piece + via pad at P
    newf = [(mm(t.GetStart()), mm(t.GetEnd()), 0.2) for t in spiral] + [(J, P, 0.2), (P, P, VIA_D / 2)]
    bad = []
    for kind, (fa, fb), hw, fnet in foreign_f(b, cx, cy, 17.5):
        for na, nb, nhw in newf:
            gap = seg_seg(na, nb, fa, fb) - nhw - hw
            if gap < CLR:
                bad.append(f"{kind} {fnet} at ({fa[0]:.2f},{fa[1]:.2f}) gap {gap:.2f}")
                break
    # B.Cu at the new via and along the bridge's new layer
    bb = [(mm(bridge[0].GetStart()), mm(bridge[0].GetEnd()), 0.2), (P, P, VIA_D / 2)]
    for t in b.GetTracks():
        if t.GetNetname() == net:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            fa = fb = mm(t.GetPosition()); hw = TM(t.GetWidth(pcbnew.F_Cu)) / 2
        elif t.GetLayer() == pcbnew.B_Cu:
            fa, fb = mm(t.GetStart()), mm(t.GetEnd()); hw = TM(t.GetWidth()) / 2
        else:
            continue
        if seg_seg((cx, cy), (cx, cy), fa, fb) > 18:
            continue
        for na, nb, nhw in bb:
            gap = seg_seg(na, nb, fa, fb) - nhw - hw
            if gap < CLR:
                bad.append(f"B.Cu {t.GetNetname()} at ({fa[0]:.2f},{fa[1]:.2f}) gap {gap:.2f}")
                break
    if bad:
        return f"{sq}: blocked, left alone: " + "; ".join(bad[:4])
    if check:
        return f"{sq}: ok ({len(spiral)} spiral segments)"
    for t in spiral:
        t.SetLayer(pcbnew.F_Cu)
    bridge[0].SetLayer(pcbnew.B_Cu)
    b.Remove(outer[0])
    if r(mm(leg.GetStart())) <= R_IN:
        leg.SetStart(pcbnew.VECTOR2I(MM(P[0]), MM(P[1])))
    else:
        leg.SetEnd(pcbnew.VECTOR2I(MM(P[0]), MM(P[1])))
    nc = leg.GetNet()
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(MM(J[0]), MM(J[1])))
    t.SetEnd(pcbnew.VECTOR2I(MM(P[0]), MM(P[1])))
    t.SetWidth(MM(0.4))
    t.SetLayer(pcbnew.F_Cu)
    t.SetNet(nc)
    b.Add(t)
    v = pcbnew.PCB_VIA(b)
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetPosition(pcbnew.VECTOR2I(MM(P[0]), MM(P[1])))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetDrill(MM(VIA_DRILL))
    v.SetWidth(pcbnew.F_Cu, MM(VIA_D))
    v.SetNet(nc)
    b.Add(v)
    return f"{sq}: moved ({len(spiral)} segments to F.Cu, bridge to B.Cu, via at ({P[0]:.2f},{P[1]:.2f}))"


def main():
    tile, src, dst = sys.argv[1:4]
    check = "--check" in sys.argv
    c, r = next((c, r) for name, c, r in T.TILES if name == tile)
    b = pcbnew.LoadBoard(src)
    moved = 0
    for n, sq, cx, cy in T.tile_squares(c, r):
        msg = move_square(b, sq, cx, cy, check)
        moved += "moved" in msg
        print(msg)
    if not check:
        pcbnew.SaveBoard(dst, b)
        print(f"{tile}: {moved}/16 coils on F.Cu -> {dst} (refill the zones in a new process)")


if __name__ == "__main__":
    main()
