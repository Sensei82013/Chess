"""one_piece.py all "Whole Board.kicad_pcb" -- turn the joined board into a real one-piece board (KiCad's Python).

The joined Whole Board (merge_config.py + tidy_silk.py) is the four tiles as they are: link pads, contact
protection and an empty LED corner on each tile where the pads sit. This (user, 2026-12-26) makes it one
board: the tiles keep their pads, this copy does not. "all" runs these stages, each in its own process
(KiCad's Python can't keep working on a board after footprints or tracks are removed):

    strip   remove, on every tile, the link pads J3, the centre magnet target L1 (pulled by the link post's
            magnet) and the contact protection U6 (ESD array) and D2 (+5V TVS), and the link and +5V copper
            round the centre
    parts   add the four LEDs and capacitors the pads had no room for (d4 NE, e4 NW, e5 SW, d5 SE), their
            chain links and the 20 slits
    bus     lay the five link nets straight across the centre
    route   +5V: one tree across the centre, and the new capacitors (tools/spi_route/astar_route.py)
    ground  join the four tiles' grounds, at the centre only (anywhere else would ring coils; A5-D8 keeps
            its own west bridge)
    fill    fill the pours
    prune   drop the dead ends the re-routing left
    silk    cut the printed art back from the new slits

Then run one_piece_sch.py (schematics), a DRC with schematic parity, and coil_rings.py.
"""
import sys, os, math, uuid, json, subprocess
import pcbnew

MM, TM = pcbnew.FromMM, pcbnew.ToMM
OFF = {"A1D4": 0, "E1H4": 2000, "E5H8": 4000, "A5D8": 6000}
CENTRE = (244.0, 244.0)                       # board centre on the joined page
NS = uuid.UUID("c1d5b0a2-7a41-4c2e-9d8e-5b7f3a6e1c00")


def ref(prefix, n, tag):
    return f"{prefix}{n + OFF[tag]}"


CUT = (224.0, 224.0, 264.0, 264.0)            # the link nets and +5V are re-laid inside this box
CUT_GND = (230.0, 230.0, 258.0, 258.0)
LINKS = ("LINK_SCLK", "LINK_MOSI", "LINK_MISO", "LINK_CS", "LINK_RDCS")


def xy(v):
    return TM(v.x), TM(v.y)


def pt(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def inside(p, box):
    return box[0] - 1e-6 <= p[0] <= box[2] + 1e-6 and box[1] - 1e-6 <= p[1] <= box[3] + 1e-6


def clip(a, c, box):
    """the part of segment a-c outside the box when exactly one end is inside: (outer end, crossing)"""
    i, o = (a, c) if inside(a, box) else (c, a)
    dx, dy = o[0] - i[0], o[1] - i[1]
    k = 1.0
    for q, d, lo, hi in ((i[0], dx, box[0], box[2]), (i[1], dy, box[1], box[3])):
        if d > 1e-9:
            k = min(k, (hi - q) / d)
        if d < -1e-9:
            k = min(k, (lo - q) / d)
    return o, (i[0] + dx * k, i[1] + dy * k)


def strip(path):
    b = pcbnew.LoadBoard(path)
    tracks = list(b.GetTracks())                # read before removing anything (KiCad's Python)
    gone = [b.FindFootprintByReference(ref(p, n, t)) for t in OFF for p, n in (("J", 3), ("L", 1), ("U", 6), ("D", 2))]
    assert all(gone), "link parts missing: is this a freshly merged Whole Board?"
    drop, cut = [], 0
    for t in tracks:
        net = t.GetNetname()
        box = CUT if net in LINKS or net == "+5V" else CUT_GND if net == "GND" else None
        if box is None:
            continue
        if t.GetClass() == "PCB_VIA":
            if inside(xy(t.GetPosition()), box):
                drop.append(t)
            continue
        a, c = xy(t.GetStart()), xy(t.GetEnd())
        ia, ic = inside(a, box), inside(c, box)
        if ia and ic:
            drop.append(t)
        elif ia or ic:
            o, q = clip(a, c, box)
            t.SetStart(pt(*o)); t.SetEnd(pt(*q)); cut += 1
    for t in drop:
        b.Remove(t)
    for f in gone:
        b.Remove(f)
    pcbnew.SaveBoard(path, b)
    print(f"removed {len(gone)} footprints, {len(drop)} track pieces in the centre (cut {cut} at its edge)")


# The four corners the link pads left without an LED, all facing the board centre. Each is filled
# from a square on the same tile that has the same corner, 50 mm along.
#   tag: (new LED, new cap, donor LED, donor cap, shift x, LED before it in the chain, LED after it)
LEDS = {"A1D4": ("D402", "C442", "D302", "C342", 50, "D302", "D401"),           # d4 NE
        "E1H4": ("D2101", "C2141", "D2201", "C2241", -50, "D2501", "D2104"),    # e4 NW
        "E5H8": ("D5304", "C5344", "D5404", "C5444", -50, "D5404", "D5303"),    # e5 SW
        "A5D8": ("D7603", "C7643", "D7503", "C7543", 50, None, "D7602")}        # d5 SE
#   missing slits: footprint to add to, footprint to copy from, shift x, corner (signs of dx, dy)
SLITS = (("SL4", "SL2", 100, (1, -1)), ("SL2001", "SL2003", -100, (-1, -1)),
         ("SL4013", "SL4015", -100, (-1, 1)), ("SL6016", "SL6014", 100, (1, 1)))
SQUARE_CENTRE = {"SL4": (219, 269), "SL2001": (269, 269), "SL4013": (269, 219), "SL6016": (219, 219)}
# the two new chain links beside each south LED (B.Cu, page mm), in the lanes their neighbours use;
# the north LEDs are these turned 180 deg about the board centre, as the north tiles are
ROUTES = {
    "A1D4": {"in": [(185.246, 251.94), (184.99, 252.2), (184.22, 252.2), (183.53, 251.51), (183.53, 250.56),
                    (184.93, 249.16), (197.5, 249.16), (199.96, 246.7), (237.6, 246.7), (238.8, 247.9),
                    (238.8, 253.45), (237.78, 254.47), (236.767, 253.461)],
             "out": [(235.246, 251.94), (234.99, 252.2), (234.22, 252.2), (233.53, 251.51), (233.53, 250.56),
                     (232.13, 249.16), (204.58, 249.16), (204.47, 249.27), (204.47, 250.22), (203.461, 251.233)]},
    "E1H4": {"in": [(249.95, 285.76), (247.6, 283.41), (247.6, 252.1), (249.85, 249.85), (252.96, 249.85),
                    (253.46, 250.35), (253.461, 251.233)],
             "out": [(251.94, 252.754), (252.5, 253.314), (252.5, 253.75), (251.35, 254.9), (248.9, 257.35), (248.9, 283.6),
                     (249.84, 284.54), (251.23, 284.54)]},
}
TURNED = {"E5H8": "A1D4", "A5D8": "E1H4"}


def turn(q):
    return 2 * CENTRE[0] - q[0], 2 * CENTRE[1] - q[1]


def nets_of(f):
    return {p.GetNumber(): p.GetNetname() for p in f.Pads()}


def add_track(b, net, a, c, width=0.2, layer=None):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pt(*a)); t.SetEnd(pt(*c)); t.SetWidth(MM(width))
    t.SetLayer(pcbnew.B_Cu if layer is None else layer)
    t.SetNet(b.FindNet(net)); b.Add(t)


def add_via(b, net, q):
    v = pcbnew.PCB_VIA(b)
    v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetPosition(pt(*q))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetDrill(MM(0.3)); v.SetWidth(pcbnew.F_Cu, MM(0.6))
    v.SetNet(b.FindNet(net)); b.Add(v)


def symbol_uuid(name):
    return str(uuid.uuid5(NS, "one-piece:" + name))


def parts(path):
    b = pcbnew.LoadBoard(path)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    tracks = list(b.GetTracks())
    drop = []
    plan = {}
    for tag, (led, cap, dled, dcap, dx, before, after) in LEDS.items():
        if before is None:                      # A5-D8: the LED whose DOUT feeds d5 NE
            din = nets_of(fps[after])["1"]
            before = next(r for r, f in fps.items() if r[0] == "D" and nets_of(f).get("3") == din)
        link = nets_of(fps[before])["3"]
        assert nets_of(fps[after])["1"] == link, (tag, before, after)
        new = f"/{tag}/LEDs/LD63"
        plan[tag] = (led, cap, dled, dcap, dx, before, after, link, new)
        print(f"{tag}: {before} -> {led} on {link}, {led} -> {after} on {new}")
    for tag, v in plan.items():
        led, cap, dled, dcap, dx, before, after, link, new = v
        b.Add(pcbnew.NETINFO_ITEM(b, new))
        # copper of the old link that the new links replace
        turned = tag in TURNED
        for t in tracks:
            if t.GetNetname() != link:
                continue
            if tag in ("A1D4", "E5H8"):
                drop.append(t)                  # the whole short hop between the two neighbours
            elif t.GetClass() != "PCB_VIA" and t.GetLayer() == pcbnew.B_Cu:
                ends = [turn(q) if turned else q for q in (xy(t.GetStart()), xy(t.GetEnd()))]
                if all(249 < x < 252 and 284 < y < 286 for x, y in ends):
                    drop.append(t)              # the last hop into e4 SW / d5 NE
        # the LED and its cap, copied from the donor square with its own copper
        src, srccap = fps[dled], fps[dcap]
        reach = [(TM(f.GetPosition().x), TM(f.GetPosition().y)) for f in (src, srccap)]
        pads = [(f.GetReference(), p.GetNumber(), p.GetBoundingBox(), p.GetNetname()) for f in (src, srccap) for p in f.Pads()]
        for f_old, name, old_name in ((src, led, dled), (srccap, cap, dcap)):
            f = f_old.Duplicate()
            b.Add(f)
            f.SetReference(name)
            f.Move(pt(dx, 0))
            old_path = f_old.GetPath().AsString()
            f.SetPath(pcbnew.KIID_PATH(old_path.rsplit("/", 1)[0] + "/" + symbol_uuid(name)))
            for p in f.Pads():
                if name == led:
                    p.SetNet(b.FindNet({"1": link, "3": new}.get(p.GetNumber(), p.GetNetname())))
            fps[name] = f
        for p in fps[after].Pads():
            if p.GetNumber() == "1":
                p.SetNet(b.FindNet(new))
        for t in tracks:
            net = t.GetNetname()
            if net not in ("GND", "+5V"):
                continue
            ends = [xy(t.GetPosition())] if t.GetClass() == "PCB_VIA" else [xy(t.GetStart()), xy(t.GetEnd())]
            if not all(any(math.hypot(x - cx, y - cy) < 4.0 for cx, cy in reach) for x, y in ends):
                continue
            hit = [(r, n) for r, n, bb, pn in pads for x, y in ends
                   if pn == net and bb.Contains(pt(x, y))]
            if not hit:
                continue
            if tag in ("E1H4", "A5D8") and net == "GND":
                continue                        # that tie would cross the new link: a via instead, below
            a, c = ends[0], ends[-1]
            if t.GetClass() == "PCB_VIA":
                add_via(b, net, (a[0] + dx, a[1]))
            else:
                add_track(b, net, (a[0] + dx, a[1]), (c[0] + dx, c[1]), TM(t.GetWidth()), t.GetLayer())
        r = ROUTES[TURNED.get(tag, tag)]
        for net, key in ((link, "in"), (new, "out")):
            pts = [turn(q) if turned else q for q in r[key]]
            for a, c in zip(pts, pts[1:]):
                add_track(b, net, a, c)
    for tag in ("E1H4", "A5D8"):
        gnd_pad = next(p for p in fps[LEDS[tag][1]].Pads() if p.GetNetname() == "GND")
        q = turn((249.2, 252.2)) if tag in TURNED else (249.2, 252.2)
        add_track(b, "GND", xy(gnd_pad.GetPosition()), q, 0.3)
        add_via(b, "GND", q)
    # slits
    n = 0
    for target, donor, dx, (sx_, sy_) in SLITS:
        f, d = fps[target], fps[donor]
        cx, cy = SQUARE_CENTRE[target]
        for p in list(d.Pads()):
            x, y = xy(p.GetPosition())
            ox, oy = x - (cx - dx), y - cy
            if not (ox * sx_ > 7.5 and oy * sy_ > 7.5):
                continue
            q = pcbnew.PAD(f)
            q.SetNumber("")
            q.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            q.SetShape(pcbnew.F_Cu, p.GetShape(pcbnew.F_Cu))
            q.SetSize(pcbnew.F_Cu, p.GetSize(pcbnew.F_Cu))
            q.SetDrillShape(p.GetDrillShape())
            q.SetDrillSize(p.GetDrillSize())
            q.SetLayerSet(p.GetLayerSet())
            q.SetLocalSolderMaskMargin(p.GetLocalSolderMaskMargin())
            f.Add(q)
            q.SetPosition(pt(x + dx, y))
            q.SetOrientationDegrees(p.GetOrientationDegrees())
            n += 1
    for t in drop:
        b.Remove(t)
    pcbnew.SaveBoard(path, b)
    print(f"added 4 LEDs, 4 caps, {n} slits; {len(drop)} old link segments removed")


# The link bus across the centre. Each net reaches the centre box from four sides (W = A5-D8, E =
# E1-H4 on F.Cu lanes; N = E5-H8, S = A1-D4). The W and E lanes run straight across on F.Cu, the N and
# S ends meet them on one B.Cu column per net, with a via where each lane meets its column. ("F"/"B",
# points...); a change of layer between two pieces is a via.
BUS = {
    "LINK_RDCS": [
        [("F", (224, 243.2), (241.0, 243.2))], [("F", (264, 245.65), (241.0, 245.65))],
        [("F", (244.75, 224), (244.75, 224.25), (241.0, 228.0), (241.0, 228.6)), ("B", (241.0, 228.6), (241.0, 253.2)),
         ("F", (241.0, 253.2), (243.55, 253.2), (243.75, 253.4), (243.75, 261.5), (243.25, 262.0), (243.25, 264))]],
    "LINK_CS": [
        [("F", (224, 242.55), (242.85, 242.55))], [("F", (264, 246.25), (242.85, 246.25))],
        [("F", (245.15, 224), (245.15, 226.0), (242.85, 228.3), (242.85, 228.9)), ("B", (242.85, 228.9), (242.85, 257.0)),
         ("F", (242.85, 257.0), (242.85, 264))]],
    "LINK_MOSI": [
        [("F", (224, 241.9), (243.9, 241.9))], [("F", (264, 247.6), (243.9, 247.6))],
        [("B", (245.75, 224), (245.75, 224.2), (243.9, 226.05), (243.9, 252.0)), ("F", (243.9, 252.0), (242.25, 252.0)),
         ("B", (242.25, 252.0), (242.25, 264))]],
    "LINK_SCLK": [
        [("F", (224, 241.25), (244.9, 241.25))], [("F", (264, 245.0), (244.9, 245.0))],
        [("F", (246.5, 224), (246.5, 227.0), (244.9, 228.6), (244.9, 229.2)), ("B", (244.9, 229.2), (244.9, 251.0)),
         ("F", (244.9, 251.0), (241.75, 251.0)),
         ("B", (241.75, 251.0), (241.6, 251.15), (241.6, 258.0), (241.5, 258.1), (241.5, 258.5)),
         ("F", (241.5, 258.5), (241.5, 264))]],
    "LINK_MISO": [
        [("B", (224, 239.55), (224.45, 240.0), (225.2, 240.0)), ("F", (225.2, 240.0), (225.7, 240.5), (245.9, 240.5))],
        [("F", (264, 246.95), (245.9, 246.95))],
        [("B", (249.5, 224), (249.5, 224.2), (245.9, 227.8), (245.9, 250.0)), ("F", (245.9, 250.0), (240.0, 250.0)),
         ("B", (240.0, 250.0), (240.0, 255.5), (238.5, 257.0), (238.5, 264))]],
}
# vias where a W or E lane meets its column
TAPS = {"LINK_RDCS": [(241.0, 243.2), (241.0, 245.65)], "LINK_CS": [(242.85, 242.55), (242.85, 246.25)],
        "LINK_MOSI": [(243.9, 241.9), (243.9, 247.6)], "LINK_SCLK": [(244.9, 241.25), (244.9, 245.0)],
        "LINK_MISO": [(245.9, 240.5), (245.9, 246.95)]}
LAYER = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}


def bus(path):
    b = pcbnew.LoadBoard(path)
    # the end of E1-H4's +5V run from the pads to FB9 would sit on d4/e4's new data lane: cut it back
    stub = [t for t in b.GetTracks() if t.GetNetname() == "+5V" and t.GetClass() != "PCB_VIA"
            and t.GetLayer() == pcbnew.B_Cu and max(TM(t.GetStart().x), TM(t.GetEnd().x)) > 247.2
            and 246.5 < min(TM(t.GetStart().x), TM(t.GetEnd().x)) and 263.9 < min(TM(t.GetStart().y), TM(t.GetEnd().y)) < 265]
    for net, runs in BUS.items():
        width = 0.15
        for run in runs:
            for k, piece in enumerate(run):
                pts = piece[1:]
                for a, c in zip(pts, pts[1:]):
                    add_track(b, net, a, c, width, LAYER[piece[0]])
                if k:
                    add_via(b, net, pts[0])
        for q in TAPS[net]:
            add_via(b, net, q)
    assert len(stub) == 1
    b.Remove(stub[0])
    pcbnew.SaveBoard(path, b)
    print("bus laid")


# +5V: one tree across the centre (each tile's two ends joined, then tile to tile), and the new caps
P5_ENDS = {"A1w": (224, 246.1, "F"), "A1s": (240, 264, "F"), "A5w": (224, 238.1, "B"), "A5n": (239.5, 224, "F"),
           "E1s": (246.8, 264.6, "B"), "E1e": (264, 248.36, "F"), "E5e": (264, 241.9, "F")}
# the source (USB, the ESP32's regulator) is at A1w. Going round through the other tiles, not straight
# down to A1s, leaves A1-D4's ground spine whole at the centre corner.
P5_LINKS = (("A1w", "A5w"), ("A5w", "A5n"), ("A5n", "E5e"), ("E5e", "E1e"), ("E1e", "E1s"), ("E1s", "A1s"))
# new cap -> the box holding the +5V it takes its feed from
CAP_FEEDS = {"C442": (238.0, 244.0, 256.0, 266.0), "C2141": (253.5, 245.0, 262.0, 250.5),
             "C7643": (238.6, 221.0, 241.0, 234.0), "C5344": (252.5, 236.0, 262.0, 244.0)}
ROUTER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "spi_route", "astar_route.py")


def route(path):
    end = lambda k: "pt:%s,%s,%s" % P5_ENDS[k]
    jobs = [{"net": "+5V", "from": [end(a)], "to": [end(b)], "width": 0.6} for a, b in P5_LINKS]
    for cap, box in CAP_FEEDS.items():
        jobs.append({"net": "+5V", "from": [cap + ".1"], "to": ["netbox:%s,%s,%s,%s" % box], "width": 0.4})
    coil = [[cx - 17, cy - 17, cx + 17, cy + 17] for cx in (219, 269) for cy in (219, 269)]
    out = path + ".routed.kicad_pcb"
    job = {"board": path, "out": out, "grid": 0.1, "width": 0.6, "clr": 0.2, "margin": 0.02, "via_d": 0.8,
           "via_drill": 0.4, "via_cost": 2.0, "turn45": 0.4, "turn90": 2.0, "edge": [20, 20, 468, 468],
           "corridor": {"B": [[212, 212, 276, 276]], "F": [[212, 212, 276, 276]]},
           "keepout_layers": [], "noB": coil, "noF": coil, "jobs": jobs}
    spec = path + ".p5.json"
    json.dump(job, open(spec, "w"))
    r = subprocess.run([sys.executable, ROUTER, spec], capture_output=True, text=True)
    done = [l for l in r.stdout.splitlines() if l.startswith("+5V")]
    print("\n".join(done))
    assert len(done) == len(jobs) and not any("NO ROUTE" in l for l in done), r.stderr[-800:]
    os.replace(out, path)
    os.remove(spec)
    for leftover in (out[:-4] + "pro", out[:-4] + "prl"):
        if os.path.exists(leftover):
            os.remove(leftover)


# The four tiles' grounds meet here and only here, as they do on the link post (a second meeting place
# would ring coils). (net GND, layer, width, points); vias listed apart.
GROUND = (
    ("B", 0.8, (232.0, 242.6), (232.0, 245.4)),            # A5-D8 to A1-D4, across the seam
    ("B", 0.8, (256.0, 242.6), (256.0, 245.4)),            # E5-H8 to E1-H4, across the seam
    ("F", 0.8, (234.5, 245.0), (235.4, 244.1), (249.0, 244.1), (250.0, 243.1)),   # west to east, along the seam
    ("B", 0.5, (241.9, 222.0), (241.9, 244.1)),            # A5-D8's spine, between two bus columns
)
GROUND_VIAS = ((234.5, 245.0), (250.0, 243.1), (241.9, 222.0), (241.9, 244.1),
               # A1-D4's ground spine (B) to the centre pour (F): 8 vias, it carries three tiles' return
               (231.7, 250.1), (232.6, 250.9), (233.6, 252.8), (234.7, 253.3), (235.6, 254.2), (236.7, 254.9),
               (236.8, 256.1), (237.6, 257.0),
               (249.1, 248.6), (250.3, 248.5),                 # the pocket round E1-H4's new LED
               (240.1, 239.6), (238.9, 239.5))                 # the pocket round A5-D8's new LED


def ground(path):
    b = pcbnew.LoadBoard(path)
    for layer, width, *pts in GROUND:
        for a, c in zip(pts, pts[1:]):
            add_track(b, "GND", a, c, width, LAYER[layer])
    for q in GROUND_VIAS:
        add_via(b, "GND", q)
    pcbnew.SaveBoard(path, b)
    print("ground links added")


# the old +5V feed stubs that came along with each copied LED and cap (they lead nowhere here)
STUBS = (((236.57, 251.31), (236.62, 251.16)), ((251.31, 251.43), (251.22, 251.16)), ((251.31, 251.43), (251.20, 251.10)),
         ((236.69, 236.57), (236.78, 236.84)), ((236.78, 236.84), (237.58, 236.84)), ((236.69, 236.57), (236.80, 236.90)),
         ((251.43, 236.69), (251.38, 236.84)))


def prune(path, box=(196.0, 196.0, 292.0, 306.0)):
    """drop the dead ends the re-routing left near the centre (tracks and vias that lead nowhere).
    Works out every dead end first and removes them in one go (KiCad's Python can't go on after a Remove)."""
    b = pcbnew.LoadBoard(path)
    nets = set(LINKS) | {"+5V", "GND"} | {f"/{tag}/LEDs/{n}" for tag in LEDS for n in ("LD41", "LD62", "LD63")}
    zones = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "GND"]
    pads = [(p.GetNetname(), p) for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() in nets]
    items = []                                  # (uuid, net, kind, object, ends, layer)
    for t in b.GetTracks():
        if t.GetNetname() in nets:
            via = t.GetClass() == "PCB_VIA"
            ends = [xy(t.GetPosition())] if via else [xy(t.GetStart()), xy(t.GetEnd())]
            items.append((t.m_Uuid.AsString(), t.GetNetname(), "via" if via else "trk", t, ends, None if via else t.GetLayer()))
    gone = set()

    def meets(me, q, layer):
        uid, net = me[0], me[1]
        for o in items:
            if o[1] != net or o[0] == uid or o[0] in gone:
                continue
            if o[2] == "via":
                if math.dist(q, o[4][0]) <= TM(o[3].GetWidth(pcbnew.F_Cu)) / 2 + 1e-3:
                    return True
            elif o[5] == layer and o[3].HitTest(pt(*q), MM(0.001)):
                return True
        if any(n == net and p.IsOnLayer(layer) and p.HitTest(pt(*q)) for n, p in pads):
            return True
        return net == "GND" and any(z.IsOnLayer(layer) and z.GetFilledPolysList(layer).Collide(pt(*q), MM(0.001)) for z in zones)

    # hair-length tails the grid router leaves past a junction (both ends "touch", one only by width)
    ends_of = lambda net, layer, uid: [q for o in items if o[1] == net and o[0] != uid and (o[2] == "via" or o[5] == layer) for q in o[4]]
    for it in items:
        if it[2] == "trk" and it[1] == "+5V" and math.dist(*it[4]) < 0.06 and any(inside(q, box) for q in it[4]):
            others = ends_of(it[1], it[5], it[0])
            if not all(any(math.dist(q, o) < 1e-3 for o in others) for q in it[4]):
                gone.add(it[0])
    near = lambda p, q: math.dist(p, q) < 0.012
    for a, c in STUBS:
        hit = [i for i in items if i[2] == "trk" and i[1] == "+5V" and (near(i[4][0], a) and near(i[4][1], c) or near(i[4][0], c) and near(i[4][1], a))]
        assert hit, ("stub not found", a, c)
        gone.update(i[0] for i in hit)
    changed = True
    while changed:
        changed = False
        for it in items:
            if it[0] in gone or not any(inside(q, box) for q in it[4]):
                continue
            if it[2] == "trk":
                dead = not all(meets(it, q, it[5]) for q in it[4])
            else:                                # a via needs copper on both layers, or it goes
                dead = it[1] != "GND" and not (meets(it, it[4][0], pcbnew.F_Cu) and meets(it, it[4][0], pcbnew.B_Cu))
            if dead:
                gone.add(it[0]); changed = True
    for it in items:
        if it[0] in gone:
            b.Remove(it[3])
    pcbnew.SaveBoard(path, b)
    print("pruned", len(gone), "dead-end tracks and vias")


def silk(path):
    """cut the printed art back from the new slits' openings (the same trim the tiles had)"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    import silk_tidy
    b = pcbnew.LoadBoard(path)
    n = silk_tidy.trim_art(b)
    pcbnew.SaveBoard(path, b)
    print("silk art trimmed round the new slits:", n, "shapes")


def fill(path):
    b = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(path, b)
    print("filled", len(list(b.Zones())), "zones")


# every stage in its own process (KiCad's Python can't go on after removing items or listing them)
ORDER = ("strip", "parts", "bus", "route", "ground", "fill", "prune", "fill", "silk")


def run_all(path):
    for stage in ORDER:
        r = subprocess.run([sys.executable, os.path.abspath(__file__), stage, path], capture_output=True, text=True)
        print("\n".join(l for l in r.stdout.splitlines() if "duplicate" not in l and "memory leak" not in l))
        assert "Traceback" not in r.stderr, (stage, r.stderr[-1500:])


if __name__ == "__main__":
    {"all": run_all, "strip": strip, "parts": parts, "bus": bus, "route": route, "ground": ground,
     "prune": prune, "silk": silk, "fill": fill}[sys.argv[1]](sys.argv[2])
