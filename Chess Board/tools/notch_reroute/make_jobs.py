"""make_jobs.py strip_jobs.json router_jobs.json <in.kicad_pcb> <out.kicad_pcb> [grid]
Turns strip.py's re-join jobs into an astar_route.py job file for a tile whose notch is
`notch` (board coords, from strip_jobs.json). The notch is closed to both layers as a
staircase of rectangles (edge clearance 0.5 + half track + margin)."""
import json, sys
sj = json.load(open(sys.argv[1]))
poly = sj["notch"]                                    # 4 points: left top, left bottom, right bottom, right top
(xl0, y0), (xl1, y1), (xr1, _), (xr0, _) = poly
depth = y1 - y0
M = 0.9
rects = []
step = 0.25
d = -1.0
while d < depth + M:
    dd = max(0.0, min(d + step, depth))               # widest part of the strip (deeper = narrower interior)
    top = max(0.0, d)
    xl = xl0 + top; xr = xr0 - top
    if top <= depth:
        rects.append([xl - M * 1.42, y0 + d - 0.001, xr + M * 1.42, y0 + d + step + 0.001])
    d += step
rects.append([xl0 + depth - M * 1.42, y0 + depth - 0.001, xr0 - depth + M * 1.42, y0 + depth + M])
J = {"board": sys.argv[3], "out": sys.argv[4], "grid": 0.1, "width": 0.15, "clr": 0.2, "margin": 0.03,
     "via_cost": 4.0, "turn45": 0.3, "turn90": 2.0,
     "edge": [20, 20, 244, 244],
     "corridor": {"F": [[92, 20.5, 190, 62]], "B": [[92, 20.5, 190, 62]]},
     "noF": rects, "noB": rects,
     "jobs": [{"net": j["net"], "from": j["from"], "to": j["to"]} for j in sj["jobs"]]}
json.dump(J, open(sys.argv[2], "w"), indent=1)
print(len(rects), "wall rects,", len(J["jobs"]), "jobs")
