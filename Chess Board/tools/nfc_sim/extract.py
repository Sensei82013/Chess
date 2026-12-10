"""extract.py board.kicad_pcb out_dir [px_mm] -- geometry for the NFC coil simulator (KiCad's Python).

Writes, for any board with reader coils (nets "/<square>/ANT", e.g. "/A2/ANT" on the test
board, "/E4/ANT" on the tiles):
  geometry.json   coils: copper segments (layer, ends, width), vias, the two coil pads,
                  centre; board stackup (copper and core thickness, epsilon_r, loss tangent)
  pour_B.png, pour_F.png   the GND pour as filled (white = copper), px_mm per pixel, origin
                  at the board's bounding-box corner (written in geometry.json)
The zones must be filled in the saved board (KiCad saves fills; refill first if unsure).
"""
import json, math, os, re, sys
import pcbnew
from PIL import Image, ImageDraw

BOARD, OUT = sys.argv[1], sys.argv[2]
PX = float(sys.argv[3]) if len(sys.argv) > 3 else 0.05
TM = pcbnew.ToMM
os.makedirs(OUT, exist_ok=True)
b = pcbnew.LoadBoard(BOARD)

coils = {}
for t in b.GetTracks():
    m = re.match(r"^/([A-Ha-h][1-8])/ANT$", t.GetNetname())
    if not m:
        continue
    c = coils.setdefault(m.group(1).upper(), {"segs": [], "vias": [], "pads": []})
    if t.GetClass() == "PCB_VIA":
        c["vias"].append([TM(t.GetPosition().x), TM(t.GetPosition().y), TM(t.GetWidth(pcbnew.F_Cu)), TM(t.GetDrillValue())])
    elif t.GetClass() == "PCB_ARC":
        # split arcs into short chords
        s, mid, e = t.GetStart(), t.GetMid(), t.GetEnd()
        pts = [(TM(s.x), TM(s.y)), (TM(mid.x), TM(mid.y)), (TM(e.x), TM(e.y))]
        (x1, y1), (x2, y2), (x3, y3) = pts
        d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
        ux = ((x1**2 + y1**2) * (y2 - y3) + (x2**2 + y2**2) * (y3 - y1) + (x3**2 + y3**2) * (y1 - y2)) / d
        uy = ((x1**2 + y1**2) * (x3 - x2) + (x2**2 + y2**2) * (x1 - x3) + (x3**2 + y3**2) * (x2 - x1)) / d
        r = math.hypot(x1 - ux, y1 - uy)
        a1, a2, a3 = [math.atan2(y - uy, x - ux) for x, y in pts]
        sweep = (a3 - a1) % (2 * math.pi)
        if not ((a2 - a1) % (2 * math.pi) < sweep):
            sweep -= 2 * math.pi
        n = max(2, int(abs(sweep) * r / 0.5))
        L = "F" if t.GetLayer() == pcbnew.F_Cu else "B"
        for k in range(n):
            p = a1 + sweep * k / n; q = a1 + sweep * (k + 1) / n
            c["segs"].append([L, ux + r * math.cos(p), uy + r * math.sin(p), ux + r * math.cos(q), uy + r * math.sin(q), TM(t.GetWidth())])
    else:
        L = "F" if t.GetLayer() == pcbnew.F_Cu else ("B" if t.GetLayer() == pcbnew.B_Cu else None)
        if L:
            c["segs"].append([L, TM(t.GetStart().x), TM(t.GetStart().y), TM(t.GetEnd().x), TM(t.GetEnd().y), TM(t.GetWidth())])

for f in b.GetFootprints():
    for p in f.Pads():
        m = re.match(r"^/([A-Ha-h][1-8])/ANT$", p.GetNetname())
        if m and f.GetReference().startswith("AE"):
            coils[m.group(1).upper()]["pads"].append([f.GetReference() + "." + p.GetNumber(), TM(p.GetPosition().x), TM(p.GetPosition().y)])
for sq, c in coils.items():
    pts = [(s[1], s[2]) for s in c["segs"] if s[0] == "B"]
    # the spiral's centre: middle of the B.Cu copper's bounding box
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    c["centre"] = [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2]

# stackup from the saved file text (KiCad's Python doesn't expose it)
txt = open(BOARD, encoding="utf-8").read()
def grab(pat, default):
    m = re.search(pat, txt, re.S)
    return float(m.group(1)) if m else default
stack = {"cu_t": grab(r'\(type "copper"\)\s*\(thickness ([0-9.]+)\)', 0.035),
         "core_t": grab(r'\(type "core"\)\s*\(thickness ([0-9.]+)\)', 1.51),
         "eps_r": grab(r"\(epsilon_r ([0-9.]+)\)", 4.5),
         "tan_d": grab(r"\(loss_tangent ([0-9.]+)\)", 0.02),
         "mask_t": grab(r'Solder Mask"\)\s*\(color "[^"]*"\)\s*\(thickness ([0-9.]+)\)', 0.01)}

# GND pour masks per layer
bb = b.GetBoardEdgesBoundingBox()
x0, y0, x1, y1 = TM(bb.GetX()), TM(bb.GetY()), TM(bb.GetRight()), TM(bb.GetBottom())
W, H = int((x1 - x0) / PX) + 1, int((y1 - y0) / PX) + 1
pours = {}
for z in b.Zones():
    if z.GetIsRuleArea() or z.GetNetname() != "GND":
        continue
    for L, lid in (("F", pcbnew.F_Cu), ("B", pcbnew.B_Cu)):
        if not z.IsOnLayer(lid):
            continue
        im = pours.setdefault(L, Image.new("1", (W, H), 0))
        d = ImageDraw.Draw(im)
        fp = z.GetFilledPolysList(lid)
        for i in range(fp.OutlineCount()):
            o = fp.Outline(i)
            d.polygon([((TM(o.CPoint(k).x) - x0) / PX, (TM(o.CPoint(k).y) - y0) / PX) for k in range(o.PointCount())], fill=1)
            for h in range(fp.HoleCount(i)):
                hh = fp.Hole(i, h)
                d.polygon([((TM(hh.CPoint(k).x) - x0) / PX, (TM(hh.CPoint(k).y) - y0) / PX) for k in range(hh.PointCount())], fill=0)
for L, im in pours.items():
    im.save(os.path.join(OUT, f"pour_{L}.png"))
json.dump({"board": os.path.basename(BOARD), "stackup": stack, "coils": coils,
           "pour": {"layers": sorted(pours), "x0": x0, "y0": y0, "px": PX, "w": W, "h": H}},
          open(os.path.join(OUT, "geometry.json"), "w"), indent=1)
print("coils", {k: (len(v["segs"]), len(v["vias"]), [p[0] for p in v["pads"]]) for k, v in coils.items()})
print("stackup", stack, "pours", sorted(pours), f"{W}x{H} px")
