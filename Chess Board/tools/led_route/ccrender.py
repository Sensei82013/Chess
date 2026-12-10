"""ccrender.py cc.json dump.json out.png x0 y0 x1 y1 scale [layers] : GND fill pieces coloured by cluster (main = green)"""
import json, sys
from PIL import Image, ImageDraw
C = json.load(open(sys.argv[1])); D = json.load(open(sys.argv[2])); X0, Y0, X1, Y1, s = map(float, sys.argv[4:9]); LZ = sys.argv[9] if len(sys.argv) > 9 else "BF"
im = Image.new("RGB", (int((X1 - X0) * s), int((Y1 - Y0) * s)), (12, 12, 16)); d = ImageDraw.Draw(im, "RGBA")
T = lambda x, y: ((x - X0) * s, (y - Y0) * s)
pal = [(40, 170, 60), (220, 60, 60), (60, 120, 230), (230, 160, 30), (190, 60, 200), (40, 200, 200), (240, 240, 80), (160, 100, 60), (250, 130, 180), (120, 120, 250)]
for p in C["pieces"]:
    if p["L"] not in LZ: continue
    col = pal[p["c"] % len(pal)] + ((150,) if p["L"] == "B" else (90,))
    if len(p["o"]) > 2: d.polygon([T(*q) for q in p["o"]], fill=col)
    for h in p["h"]:
        if len(h) > 2: d.polygon([T(*q) for q in h], fill=(12, 12, 16, 255))
for t in D["tracks"]:
    if t["layer"] not in LZ: continue
    n = t["net"]; col = (255, 230, 0) if n.startswith("/LEDs/") else (200, 200, 200) if t["layer"] == "B" else (130, 160, 255)
    d.line([T(*t["a"]), T(*t["b"])], fill=col, width=max(1, int(t["w"] * s)))
for v in C.get("new_vias", []):
    c = T(v["x"], v["y"]); d.ellipse([c[0] - 5, c[1] - 5, c[0] + 5, c[1] + 5], outline=(255, 255, 255), width=2)
im.save(sys.argv[3]); print(im.size)
