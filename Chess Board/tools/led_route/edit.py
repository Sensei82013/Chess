"""Plain-data board editing for KiCad's Python: read every track and via once, plan edits, apply once."""
import pcbnew, math
MM, TM = pcbnew.FromMM, pcbnew.ToMM
P = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
xy = lambda v: (round(TM(v.x), 6), round(TM(v.y), 6))
LY = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
def close(a, b, e=0.003): return abs(a[0] - b[0]) < e and abs(a[1] - b[1]) < e
def unit(a, b):
    d = (b[0] - a[0], b[1] - a[1]); n = math.hypot(*d); return (d[0] / n, d[1] / n), n
class Ed:
    def __init__(self, path):
        self.B = pcbnew.LoadBoard(path)
        self.TR = [[xy(t.GetStart()), xy(t.GetEnd()), TM(t.GetWidth()), "F" if t.GetLayer() == pcbnew.F_Cu else "B", t.GetNetname(), t, "keep"]
                   for t in self.B.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu)]
        self.VI = [[xy(v.GetPosition()), v.GetNetname(), v, "keep"] for v in self.B.GetTracks() if v.GetClass() == "PCB_VIA"]
        self.NV = []; self.log = []
    def at(self, pt, net, layer):
        return [(i, 0 if close(t[0], pt) else 1) for i, t in enumerate(self.TR)
                if t[6] != "del" and t[4] == net and t[3] == layer and (close(t[0], pt) or close(t[1], pt))]
    def via_at(self, pt, net):
        return [v for v in self.VI if v[3] != "del" and v[1] == net and close(v[0], pt)]
    def chain(self, p0, net, layer, n=12):
        pts, segs, cur, prev = [p0], [], p0, None
        for _ in range(n):
            hits = [(i, e) for (i, e) in self.at(cur, net, layer) if i != prev]
            if len(hits) != 1: break
            i, e = hits[0]; nxt = self.TR[i][1 - e]; pts.append(nxt); segs.append(i); prev = i; cur = nxt
            if self.via_at(cur, net): break
            if len([1 for (j, ee) in self.at(cur, net, layer) if j != i]) != 1: break
        return pts, segs
    def delete_chain(self, p0, net, layer, upto):
        """delete tracks from p0 along the chain up to (and including the segment ending at) point `upto`"""
        pts, segs = self.chain(p0, net, layer)
        for k, q in enumerate(pts[1:]):
            if close(q, upto, 0.01):
                for i in segs[:k + 1]: self.TR[i][6] = "del"
                return
        raise ValueError(f"{net}: {upto} not on the chain from {p0}: {pts}")
    def delete_net(self, net):
        for t in self.TR:
            if t[4] == net: t[6] = "del"
        for v in self.VI:
            if v[1] == net: v[3] = "del"
    def path(self, net, layer, pts, w=0.2):
        clean = [pts[0]]
        for q in pts[1:]:
            if math.hypot(q[0] - clean[-1][0], q[1] - clean[-1][1]) > 0.004: clean.append(q)
        for a, b in zip(clean, clean[1:]):
            self.TR.append([tuple(a), tuple(b), w, layer, net, None, "new"])
    def via(self, net, pt):
        self.VI.append([tuple(pt), net, None, "new"])
    def move_via(self, net, old, new):
        v = self.via_at(old, net)
        if not v: raise ValueError(f"no via of {net} at {old}")
        v[0][0] = tuple(new); v[0][3] = "mod" if v[0][2] is not None else "new"
    def apply(self, out):
        B = self.B
        for t in self.TR:
            if t[6] == "mod": t[5].SetStart(P(*t[0])); t[5].SetEnd(P(*t[1]))
        for v in self.VI:
            if v[3] == "mod": v[2].SetPosition(P(*v[0]))
        for t in self.TR:
            if t[6] == "new":
                tt = pcbnew.PCB_TRACK(B); tt.SetStart(P(*t[0])); tt.SetEnd(P(*t[1])); tt.SetWidth(MM(t[2]))
                tt.SetLayer(LY[t[3]]); tt.SetNet(B.FindNet(t[4])); B.Add(tt)
        for v in self.VI:
            if v[3] == "new":
                vv = pcbnew.PCB_VIA(B); vv.SetViaType(pcbnew.VIATYPE_THROUGH); vv.SetPosition(P(*v[0]))
                vv.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); vv.SetDrill(MM(0.3)); vv.SetWidth(pcbnew.F_Cu, MM(0.6))
                vv.SetNet(B.FindNet(v[1])); B.Add(vv)
        for t in self.TR:
            if t[6] == "del" and t[5] is not None: B.Remove(t[5])
        for v in self.VI:
            if v[3] == "del" and v[2] is not None: B.Remove(v[2])
        B.Save(out)
def _del_via(self, pt, net):
    v = self.via_at(pt, net)
    if not v: raise ValueError(f"no via of {net} at {pt}")
    v[0][3] = "del"
Ed.del_via = _del_via
