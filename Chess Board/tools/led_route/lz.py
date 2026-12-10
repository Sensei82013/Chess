import json, sys, os
LZL = os.environ.get('LZL', 'BF')
from PIL import Image, ImageDraw, ImageFont
D = json.load(open(sys.argv[1])); X0, Y0, X1, Y1, s = map(float, sys.argv[3:8])
im = Image.new("RGB", (int((X1 - X0) * s), int((Y1 - Y0) * s)), (10, 10, 14)); d = ImageDraw.Draw(im, "RGBA")
T = lambda x, y: ((x - X0) * s, (y - Y0) * s)
f = ImageFont.truetype("arial.ttf", 12)
for L, col in [x for x in (("B", (90, 60, 30, 90)), ("F", (30, 50, 90, 70))) if x[0] in LZL]:
    for o in D["fills"].get(L, []):
        if len(o) > 2: d.polygon([T(*p) for p in o], fill=col)
step = 1 if s >= 18 else 5
for g in range(int(X0), int(X1) + 1):
    if g % step == 0: d.line([T(g, Y0), T(g, Y1)], fill=(45, 45, 55) if g % 5 else (75, 75, 85)); d.text(T(g + 0.05, Y0 + 0.05), str(g), fill=(120, 120, 120), font=f)
for g in range(int(Y0), int(Y1) + 1):
    if g % step == 0: d.line([T(X0, g), T(X1, g)], fill=(45, 45, 55) if g % 5 else (75, 75, 85)); d.text(T(X0 + 0.05, g), str(g), fill=(120, 120, 120), font=f)
for p in D["pads"]:
    if p["layer"] not in LZL + "*" and not p["ref"].startswith("SL"): continue
    ref = p["ref"]; col = (95, 95, 105) if p["layer"] == "B" else (60, 80, 120)
    if ref.startswith("SL"): col = (110, 60, 110)
    if ref[:1] == "D" and ref[1:].isdigit() and len(ref) >= 4:
        col = {"GND": (60, 200, 80), "+5V": (230, 60, 60)}.get(p["net"], (255, 220, 0))
    for o in p["poly"]:
        if len(o) > 2: d.polygon([T(*q) for q in o], fill=col)
    if s >= 30 and p["poly"] and p["poly"][0] and not ref.startswith("SL"):
        xs=[q[0] for q in p["poly"][0]]; ys=[q[1] for q in p["poly"][0]]
        d.text(T(sum(xs)/len(xs)-0.3, sum(ys)/len(ys)-0.2), ref+(":G" if p["net"]=="GND" else ""), fill=(255,255,255), font=f)
for t in D["tracks"]:
    n = t["net"]
    if t["layer"] not in LZL: continue
    if n.startswith("/LEDs/") or n == "LED_DIN": col = (255, 230, 0) if t["layer"] == "B" else (0, 230, 255)
    elif n == "+5V": col = (255, 60, 60) if t["layer"] == "B" else (255, 120, 220)
    elif n == "": col = (255, 255, 255)
    elif n == "GND": col = (60, 220, 90) if t["layer"] == "B" else (120, 255, 160)
    else: col = (70, 100, 160) if t["layer"] == "F" else (150, 100, 50)
    d.line([T(*t["a"]), T(*t["b"])], fill=col, width=max(1, int(t["w"] * s)))
for v in D["vias"]:
    c = T(v["x"], v["y"]); r = v["d"] / 2 * s
    n = v["net"]; col = (0, 255, 255) if n.startswith("/LEDs/") else (255, 60, 60) if n == "+5V" else (60, 200, 80) if n == "GND" else (150, 150, 160)
    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=col)
im.save(sys.argv[2]); print(im.size)
