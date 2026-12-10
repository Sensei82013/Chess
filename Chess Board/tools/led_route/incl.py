"""incl.py cc.json dump.json x0 y0 x1 y1 : GND vias/track ends in the box and the cluster (0 = main) of the fill piece they sit in"""
import json, sys
C = json.load(open(sys.argv[1])); D = json.load(open(sys.argv[2])); x0, y0, x1, y1 = map(float, sys.argv[3:7])
def inside(pt, poly):
    x, y = pt; c = False; n = len(poly)
    for i in range(n):
        xa, ya = poly[i]; xb, yb = poly[(i + 1) % n]
        if (ya > y) != (yb > y) and x < xa + (y - ya) * (xb - xa) / (yb - ya): c = not c
    return c
def cl(pt, L):
    r = [p["c"] for p in C["pieces"] if p["L"] == L and len(p["o"]) > 2 and inside(pt, p["o"]) and not any(inside(pt, h) for h in p["h"] if len(h) > 2)]
    return r
for v in D["vias"]:
    if v["net"] == "GND" and x0 < v["x"] < x1 and y0 < v["y"] < y1: print("via", v["x"], v["y"], "B", cl((v["x"], v["y"]), "B"), "F", cl((v["x"], v["y"]), "F"))
for t in D["tracks"]:
    if t["net"] == "GND":
        for q in (t["a"], t["b"]):
            if x0 < q[0] < x1 and y0 < q[1] < y1: print("trk", t["layer"], [round(z, 2) for z in q], cl(tuple(q), t["layer"]))
