"""mkjobs.py dump.json board_in board_out jobs.json [nets...]: stubs for every listed link + router jobs"""
import json, sys, ledtpl as T
D = json.load(open(sys.argv[1])); info = T.led_info(D)
LINKS = {   # net: (source LED, DOUT port, dest LED, DIN port)
 "LD05": ("D701", "exit", "D602", "entry"), "LD07": ("D203", "exit", "D304", "entry"),
 "LD11": ("D801", "exit", "D702", "entry"), "LD13": ("D703", "exit", "D804", "entry"),
 "LD15": ("D1201", "exit", "D1102", "entry"), "LD17": ("D1103", "exit", "D1204", "entry"),
 "LD19": ("D1601", "exit", "D1502", "entry"), "LD27": ("D903", "exit", "D1004", "entry"),
 "LD06": ("D602", "exit", "D203", "entry"), "LD10": ("D404", "exit", "D801", "entry"),
 "LD14": ("D804", "exit", "D1201", "entry"), "LD18": ("D1204", "exit", "D1601", "entry"),
 "LD26": ("D1302", "exit", "D903", "entry"),
 "LD04": ("D704", "rev", "D701", "lanem"), "LD12": ("D702", "rev", "D703", "lanem"),
 "LD16": ("D1102", "rev", "D1103", "lanem"), "LD28": ("D1004", "rev", "D1001", "lanem"),
 "LD38": ("D201", "rev", "D202", "lanem"), "LD40": ("D301", "rev", "D302", "lanem"),
 "LD44": ("D802", "rev", "D803", "lanem"), "LD46": ("D1202", "rev", "D1203", "lanem"),
 "LD48": ("D1602", "rev", "D1603", "lanem"), "LD42": ("D401", "rev", "D403", "lanem"),
 "LD08": ("D304", "viaout", "D303", "viain"), "LD20": ("D1502", "viaout", "D1501", "viain"),
 "LD24": ("D1402", "viaout", "D1401", "viain"), "LD49": ("D1603", "viaout", "D1604", "viain"),
 "LD51": ("D1503", "viaout", "D1504", "viain"),
 "LD01": ("D603", "exit", "D1002", "entry"), "LD03": ("D1101", "exit", "D704", "entry"),
 "LD21": ("D1501", "exit", "D1104", "entry"), "LD23": ("D1003", "exit", "D1402", "entry"),
 "LD39": ("D202", "exit", "D301", "entry"), "LD41": ("D302", "exit", "D401", "entry"),
 "LD43": ("D403", "exit", "D802", "entry"), "LD45": ("D803", "exit", "D1202", "entry"),
 "LD47": ("D1203", "exit", "D1602", "entry"), "LD50": ("D1604", "exit", "D1503", "entry"),
 "LD52": ("D1504", "exit", "D1403", "entry"),
 "LD02": ("D1002", "rev", "D1101", "lanem"), "LD22": ("D1104", "rev", "D1003", "lanem"),
 "LED_DIN": (None, None, "D603", "viaend"),
}
LINKS.update({"LD04": ("D704", "rev", "D701", "viain"), "LD44": ("D802", "rev:19.3", "D803", "lanem:19.3"),
              "LD42": ("via@208.8672,65.7394", None, "D403", "viain")})
nets = sys.argv[5:] or list(LINKS)
extra, evias, jobs = [], [], []
for n in nets:
    s_led, s_k, d_led, d_k = LINKS[n]; net = n if n == "LED_DIN" else "/LEDs/" + n
    ends = []
    for led, k in ((s_led, s_k), (d_led, d_k)):
        if led is None: ends.append(None); continue
        if led.startswith("via@"):                          # a fixed run already ends in a via here
            x, y = map(float, led[4:].split(",")); ends.append((x, y, "F", -1)); continue
        p = T.port(led, k, info)
        extra.append({"net": net, "layer": "B", "pts": [list(q) for q in p["B"]]})
        if p["via"]: evias.append({"net": net, "x": p["B"][-1][0], "y": p["B"][-1][1]})
        ends.append(p["term"])
    a, b = ends
    fr = ["netbox:148.5,52.5,150.3,54.0"] if a is None else [f"pt:{a[0]:.5f},{a[1]:.5f},{a[2]},{a[3]}"]
    to = [f"pt:{b[0]:.5f},{b[1]:.5f},{b[2]},{b[3]}"]
    pa = (149.4, 53.29) if a is None else a
    x0, x1 = sorted((pa[0], b[0])); y0, y1 = sorted((pa[1], b[1]))
    jobs.append({"net": net, "from": fr, "to": to, "origin": [pa[0], pa[1]], "window": [x0 - 12, y0 - 12, x1 + 12, y1 + 12]})
J = {"board": sys.argv[2], "out": sys.argv[3], "grid": 0.1, "width": 0.2, "clr": 0.2, "margin": 0.03, "exact": True,
     "via_cost": 2.5, "turn45": 0.8, "turn90": 4.0, "edge": [20, 20, 244, 244],
     "corridor": {"B": [[20, 20, 244, 244]], "F": [[20, 20, 244, 244]]},
     "noB": [[20, 97, 26.5, 143], [121, 237.5, 167, 244]], "noF": [[20, 97, 26.5, 143], [121, 237.5, 167, 244]],
     "keepout_layers": ["B", "F"], "octagon_walls": {"B": "F"},
     "extra": extra, "extra_vias": evias, "jobs": jobs}
json.dump(J, open(sys.argv[4], "w"), indent=1); print(len(jobs), "jobs,", len(extra), "stubs,", len(evias), "stub vias")
