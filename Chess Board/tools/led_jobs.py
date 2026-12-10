"""Write the router job file for a tile's LEDs (plain Python). Input for spi_route/astar_route.py.

    python led_jobs.py <tile> <board in> <board out> <jobs.json>

Topology (user, 2026-11-28: route the LEDs neatly, signals bundled, power 0.3-0.6 mm for 2 A;
AGENTS.md *LEDs*, *Power across the pour slots*), nets from tile_netlist.led_5v / LED_BEADS:
  * 5 V: band 0 (top row of LEDs) drops straight to the +5V run along the north edge. Every other
    group of LEDs hangs on its own net behind a ferrite bead. In a band the 5 V runs LED to LED
    along each row from the feed end (0.5 mm), as a tree (never a loop); the lower bands' east ends
    meet in the east strip, east of every coil. Slot lines are walls for every 5 V job except the
    bead feeds that are meant to cross them (they carry no cap on the way).
  * data: LED_DIN from R16, then LED to LED in chain order (0.2 mm), alongside the 5 V.
  * the LED gate's own nets (U7, U8, R16, R17, C12, C13).
Top layer preferred (bottom costs 3-4x), so the bottom ground plane is pierced, not cut. Every
job has a search window round its ends (the router is much faster that way).
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tile_netlist as T

tile, bin_, bout, out = sys.argv[1:5]
c, r = next((cc, rr) for n, cc, rr in T.TILES if n == tile)
assert tile == "A1-D4", "feeds are laid out for A1-D4 so far"
HERE = os.path.dirname(os.path.abspath(__file__))
LAY = json.load(open(os.path.join(HERE, "led_layout.json")))
spots = LAY["beads"][tile]
root_at = LAY["root"][tile]
sq = {n: (s, cx, cy) for n, s, cx, cy in T.tile_squares(c, r)}
d = T.LED_SD + T.LED_E + 0.8
chain = T.led_chain(c, r)
pos = {(n, k): T.led_pos(sq[n][1], sq[n][2], k, d) for n, s, k in chain}
rows = {}
for n, s, k in chain:
    rows.setdefault(round(pos[(n, k)][1], 1), []).append((n, k))
ys = sorted(rows)                                   # 8 rows of LEDs, top first
coil_rows = sorted({cy for _, _, cy in sq.values()})
SLOT_WALLS = [[19.5, y - 0.6, 237.5, y + 0.6] for y in coil_rows]
W5, WD = 0.5, 0.2
P5 = {"width": W5, "layer_cost": {"B": 4.0}, "via_cost": 2.0, "walls": SLOT_WALLS}
PD = {"width": WD, "layer_cost": {"B": 3.0}, "via_cost": 1.2}
v5 = {(n, k): T.led_5v(c, r, n, k).lstrip("=") for n, s_, k in chain}
EDGE = (20.0, 20.0, 244.0, 244.0)
jobs = []


def where(t):
    """a terminal's box (x0, y0, x1, y1)"""
    if t.startswith("netbox:"):
        return tuple(float(v) for v in t[7:].split(","))
    if t.startswith("pt:"):
        x, y = (float(v) for v in t[3:].split(",")[:2])
        return (x, y, x, y)
    ref = t.split(".")[0]
    if ref in spots:
        x, y = spots[ref][:2]
    elif ref in root_at:
        x, y = root_at[ref][:2]
    else:
        x, y = {"U3": (144.0, 104.0)}.get(ref, (144.0, 110.0))
    return (x - 1.5, y - 1.5, x + 1.5, y + 1.5)


def window(frm, to, m):
    bs = [where(t) for t in frm + [t for t in to if t != "net"]]
    if "net" in to:
        m = max(m, 20.0)
    return [max(EDGE[0], min(b[0] for b in bs) - m), max(EDGE[1], min(b[1] for b in bs) - m),
            min(EDGE[2], max(b[2] for b in bs) + m), min(EDGE[3], max(b[3] for b in bs) + m)]


def job(base, net, frm, to, margin=12.0, **kw):
    j = dict(base, net=net, **{"from": frm, "to": to})
    j.update(kw)
    j.setdefault("window", window(frm, to, margin))
    jobs.append(j)


box = lambda nk, m=3.7: "netbox:%.2f,%.2f,%.2f,%.2f" % (pos[nk][0] - m, pos[nk][1] - m, pos[nk][0] + m, pos[nk][1] + m)
west = lambda ri: min(rows[ys[ri]], key=lambda nk: pos[nk][0])
east = lambda ri: max(rows[ys[ri]], key=lambda nk: pos[nk][0])

# ---------------------------------------------------------------- the gate's own signals first (short, in
# the crowded centre junction, before anything else takes the room)
for net, frm, to in (("EXP_CS", "U8.2", "net"), ("MOSI", "U7.1", "net"), ("+3V3", "U8.5", "net"),
                     ("+3V3", "C13.1", "U8.5"), ("LED_EN", "U8.1", "U3.2"), ("LED_EN", "R17.1", "net"),
                     ("LED_GATE", "U8.4", "U7.2"), ("LED_DO", "U7.4", "R16.1")):
    job(PD, net, [frm], [to], window=[115, 85, 175, 135])
job(PD, "LED_DIN", ["R16.2"], ["netbox:%.2f,%.2f,%.2f,%.2f" % (pos[chain[0][::2]][0] - 3.7, pos[chain[0][::2]][1] - 3.7,
                                                             pos[chain[0][::2]][0] + 3.7, pos[chain[0][::2]][1] + 3.7)], margin=15.0)

# data links at the LEDs without a 3-via cell, before the 5 V can box their pads in
CROWDED = set(json.loads(os.environ.get("LED_CROWDED", "[]")))
first_links = set()
for i in range(len(chain) - 1):
    a, b = chain[i][::2], chain[i + 1][::2]
    if T.led_ref(*a) in CROWDED or T.led_ref(*b) in CROWDED:
        first_links.add(i)
        job(PD, f"/{T.LED_SHEET}/LD{i + 1:02d}", [box(a)], [box(b)], margin=18.0)

# ---------------------------------------------------------------- 5 V
# beads' source sides first: FB1 and FB6 to J2's +5V at the west border (band 0)
for ref_b in ("FB1", "FB6"):
    job(P5, "+5V", [f"{ref_b}.1"], ["netbox:24,40,36,44.3"], walls=[])
band = {nk: T.led_band(c, r, pos[nk][1]) for nk in v5}
dist = lambda a_, b_: ((pos[a_][0] - pos[b_][0]) ** 2 + (pos[a_][1] - pos[b_][1]) ** 2) ** 0.5
# links that can't be routed (both layers full): the centre-bottom junction's upper pair across the bus
NO_LINK = {frozenset(((10, 3), (11, 4)))}
# links between bands allowed only through the east strip (east of every coil): east junctions' LEDs
SPINE = {frozenset((east(5), east(4))), frozenset((east(6), east(7)))}


def tree(net, feed_from, root, spine_ok=False):
    """one 5 V tree per net: feed -> root LED, then Prim over the net's LEDs, links only inside a band
    (plus the east-strip links), shortest first"""
    job(P5, net, feed_from, [box(root)], **({"walls": [], "margin": 8.0} if net == "5V_B3" and feed_from == ["FB6.2"] else {}))
    members = [nk for nk in v5 if v5[nk] == net]
    done, rest = [root], [m for m in members if m != root]
    while rest:
        cand = [(dist(a_, b_), a_, b_) for a_ in done for b_ in rest
                if frozenset((a_, b_)) not in NO_LINK
                and (band[a_] == band[b_] or (spine_ok and frozenset((a_, b_)) in SPINE))]
        dd, a_, b_ = min(cand)
        sp = frozenset((a_, b_)) in SPINE
        job(P5, net, [box(a_)], [box(b_)], **({"walls": [], "window": [226, min(pos[a_][1], pos[b_][1]) - 6, 244,
                                                                         max(pos[a_][1], pos[b_][1]) + 6]} if sp else {}))
        done.append(b_); rest.remove(b_)


tree("5V_B1", ["FB1.2"], west(1))
tree("5V_B3", ["FB6.2"], west(5), spine_ok=True)
# band 0: each LED straight up to the north-edge run
for nk in rows[ys[0]]:
    x = pos[nk][0]
    job(P5, "+5V", [box(nk)], ["netbox:%.1f,20.5,%.1f,23.0" % (x - 8, x + 8)])
# band 2's closed-in junctions: bead pad 1 to its source band's nearest LED, then its own tree
for ref_b, (src_net, dst_net) in sorted(T.LED_BEADS[tile].items()):
    if ref_b in ("FB1", "FB6"):
        continue
    bx, by = spots[ref_b][:2]
    sn, dn = src_net.lstrip("="), dst_net.lstrip("=")
    members = [nk for nk in v5 if v5[nk] == dn]
    srcs = [nk for nk in v5 if v5[nk] == sn and band[nk] != band[members[0]]]
    near = min(srcs, key=lambda nk: (pos[nk][0] - bx) ** 2 + (pos[nk][1] - by) ** 2)
    job(P5, sn, [f"{ref_b}.1"], [box(near)])
    tree(dn, [f"{ref_b}.2"], min(members, key=lambda nk: (pos[nk][0] - bx) ** 2 + (pos[nk][1] - by) ** 2))
# the gate's 5 V (U7, C12) to the centre junction's LED 5 V
g5 = T.LED_GATE_5V.get(tile, "+5V")
job(P5, g5, ["U7.5"], ["netbox:125,98,165,140"])
job(P5, g5, ["C12.1"], ["U7.5"], walls=[])

# ---------------------------------------------------------------- data
for i in range(len(chain) - 1):
    if i in first_links:
        continue
    a, b = chain[i][::2], chain[i + 1][::2]
    far = ((pos[a][0] - pos[b][0]) ** 2 + (pos[a][1] - pos[b][1]) ** 2) ** 0.5 > 45
    job(PD, f"/{T.LED_SHEET}/LD{i + 1:02d}", [box(a)], [box(b)], margin=18.0,
        **({"max_expand": 5000000, "layer_cost": {"B": 2.0}} if far else {}))

PASS = os.environ.get("LED_PASS", "")
CENTRE_LEDS = {T.led_ref(*nk) for nk in v5 if T.led_5v(c, r, *nk) == "=" + T.LED_GATE_5V.get(tile, "")}
CENTRE_NETS = {"EXP_CS", "MOSI", "+3V3", "LED_EN", "LED_GATE", "LED_DO", "LED_DIN"} | {
    f"/{T.LED_SHEET}/LD{i + 1:02d}" for i in range(len(chain) - 1)
    if T.led_ref(*chain[i][::2]) in CENTRE_LEDS or T.led_ref(*chain[i + 1][::2]) in CENTRE_LEDS}
if PASS == "A":
    jobs = [j for j in jobs if j["net"] in CENTRE_NETS]
    for j in jobs:
        j["layer_cost"] = {"B": 1.5}
        j["window"] = [118, 20, 170, 140] if j.get("max_expand") else [118, 70, 170, 140]
elif PASS == "B":
    jobs = [j for j in jobs if j["net"] not in CENTRE_NETS]
J = {"board": bin_, "out": bout, "grid": 0.05 if PASS == "A" else 0.1, "width": WD, "clr": 0.2,
     "margin": 0.01 if PASS == "A" else 0.03,
     "via_d": 0.6, "via_drill": 0.3, "via_cost": 1.2, "turn45": 0.3, "turn90": 1.5, "dilate_targets": PASS == "A",
     "edge": list(EDGE), "corridor": {"F": [list(EDGE)], "B": [list(EDGE)]},
     "noF": [[121.5, 238.2, 166.5, 244]], "noB": [[121.5, 238.2, 166.5, 244]],     # the S notch
     "keepout_layers": ["B", "F"], "extra": [], "jobs": jobs, "max_expand": 1200000}
json.dump(J, open(out, "w"), indent=1)
print(f"{len(jobs)} jobs -> {out}")
