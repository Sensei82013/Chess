"""p5pic.py board out.png [tile] : LED +5V overview (tile default A1-D4). +5V tracks (B red, F pink), coils grey, slot lines dashed,
each LED marked green if its VDD reaches J3.5 (fed), orange if it's in an unfed island; island ids labelled.
The LED 5 V nets behind the ferrite beads (5V_FB<n>) count as +5V, a bead joins its two pads; beads drawn yellow."""
import sys, re, pcbnew
IS5 = lambda n: n == "+5V" or re.fullmatch(r"5V_FB\d+", n) is not None
from PIL import Image, ImageDraw, ImageFont
TM = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); b.BuildConnectivity(); c = b.GetConnectivity()
S, X0, Y0 = 5, 20, 20
im = Image.new("RGB", (224 * S, 224 * S), (14, 14, 18)); d = ImageDraw.Draw(im)
P = lambda x, y: ((x - X0) * S, (y - Y0) * S)
try: fnt = ImageFont.truetype("arial.ttf", 22); fs = ImageFont.truetype("arial.ttf", 16)
except Exception: fnt = fs = ImageFont.load_default()
import math, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tile_netlist as TN
TILE = sys.argv[3] if len(sys.argv) > 3 else "A1-D4"
_c, _r = next((cc, rr) for n, cc, rr in TN.TILES if n == TILE)
SQ = [(cx, cy) for _, _, cx, cy in TN.tile_squares(_c, _r)]
for cx, cy in SQ:
    if True:
        a = 18 / math.cos(math.pi / 8)
        pts = [P(cx + a * math.cos(math.pi / 8 + k * math.pi / 4), cy + a * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)]
        d.polygon(pts, outline=(70, 70, 85), width=2)
for Y in sorted({cy for _, cy in SQ}):
    for x in range(20, 241, 4): d.line([P(x, Y), P(min(x + 2, 241), Y)], fill=(90, 160, 255), width=2)
for t in b.GetTracks():
    if not IS5(t.GetNetname()): continue
    if t.GetClass() == "PCB_VIA":
        x, y = TM(t.GetX()), TM(t.GetY()); d.ellipse([P(x - .5, y - .5), P(x + .5, y + .5)], fill=(255, 255, 255)); continue
    col = (240, 60, 60) if t.GetLayer() == pcbnew.B_Cu else (255, 130, 220)
    d.line([P(TM(t.GetStart().x), TM(t.GetStart().y)), P(TM(t.GetEnd().x), TM(t.GetEnd().y))], fill=col, width=max(2, int(TM(t.GetWidth()) * S)))
pads = [p for fp in b.GetFootprints() for p in fp.Pads() if IS5(p.GetNetname())]
allit = pads + [t for t in b.GetTracks() if IS5(t.GetNetname())]
idx = {p.m_Uuid.AsString(): i for i, p in enumerate(allit)}; par = list(range(len(allit)))
def f(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
for i, p in enumerate(allit):
    for q in list(c.GetConnectedPads(p)) + list(c.GetConnectedTracks(p)):
        j = idx.get(q.m_Uuid.AsString())
        if j is not None: par[f(i)] = f(j)
for fp in b.GetFootprints():          # a bead passes the 5 V on
    if fp.GetReference().startswith("FB"):
        k = [idx[p.m_Uuid.AsString()] for p in fp.Pads() if p.m_Uuid.AsString() in idx]
        if len(k) == 2: par[f(k[0])] = f(k[1])
        x, y = TM(fp.GetX()), TM(fp.GetY())
        d.rectangle([P(x - 1.2, y - 1.8), P(x + 1.2, y + 1.8)], fill=(255, 230, 40))
        d.text(P(x + 2, y + 1), fp.GetReference(), fill=(255, 230, 40), font=fs)
src = next(f(i) for i, p in enumerate(pads) if p.GetParentFootprint().GetReference() == "J3" and p.GetNumber() == "5")
groups = {}
for i, p in enumerate(pads):
    r = p.GetParentFootprint().GetReference()
    if re.fullmatch(r"D\d+0\d", r): groups.setdefault(f(i), []).append(p)
nid = 0; nfed = nun = 0
for g, ps in sorted(groups.items(), key=lambda kv: (min(TM(p.GetY()) for p in kv[1]), min(TM(p.GetX()) for p in kv[1]))):
    fed = g == src
    if not fed: nid += 1
    for p in ps:
        x, y = TM(p.GetX()), TM(p.GetY()); col = (60, 220, 90) if fed else (255, 160, 30)
        d.ellipse([P(x - 1.6, y - 1.6), P(x + 1.6, y + 1.6)], fill=col)
        if fed: nfed += 1
        else: nun += 1
    if not fed:
        x = sum(TM(p.GetX()) for p in ps) / len(ps); y = sum(TM(p.GetY()) for p in ps) / len(ps)
        d.text(P(x + 2, y - 5), str(nid), fill=(255, 200, 80), font=fnt)
d.rectangle([0, 224 * S - 40, 224 * S - 1, 224 * S - 1], fill=(14, 14, 18))
d.text((8, 224 * S - 30), TILE + " seen from the top.  LED +5V: green = fed from J3.5 (%d LEDs), orange = not yet fed (%d LEDs, %d islands).  +5V tracks: red B, pink F.  Yellow: ferrite beads.  Blue dashes: slot lines" % (nfed, nun, nid), fill=(230, 230, 230), font=fs)
im.save(sys.argv[2]); print(nfed, "fed", nun, "unfed", nid, "islands")
