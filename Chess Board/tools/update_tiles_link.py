"""Swap the tiles' root circuit to option B (one ESP32 + an SPI expander per tile). KiCad's Python.

    python update_tiles_link.py <Chess Board folder> <in tiles folder> <out tiles folder> strip
    python update_tiles_link.py <Chess Board folder> <out tiles folder> <out tiles folder> add   [tile name]

Two runs, because removing footprints breaks KiCad's Python objects for the rest
of the process ("SwigPyObject has no attribute ..."): 'strip' removes the old
parts and saves, 'add' places the new ones on the saved board.

For each "Tile <name>" project in <in tiles folder>, writes the board to the
same name in <out tiles folder> (a staging copy: the real tiles are the user's
and are replaced only after a backup, with KiCad closed).

  * removes the STM32 group (U1, C1-C4, D1, R3), the ST-Link header J1, and the
    6-pin USB-C J2 (+ R1, R2 on the three non-master tiles)
  * adds tile_netlist.root_parts(): link pads J3 and ferrite target L1 at the
    tile's inner corner, bus buffer U5 + series/pull resistors beside them,
    expander U3 + decoder U4 at the tile's centre junction (where the STM32
    was), and on the master tile the ESP32-S3 (antenna at the west edge),
    16-pin USB-C, regulators, buttons, amp and speaker in the west border
  * every new footprint sits on the bottom, is linked to its schematic symbol
    (tile_netlist UUIDs) and gets the schematic's nets
  * nothing is routed; pours are refilled

Placement only: the user routes.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import tile_netlist as T
from tile_netlist import SQ, M, OFF, TILE, TILES

ROOT, IN, OUT, MODE = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
import paths
PRETTY = paths.PRETTY
MM, ToMM = pcbnew.FromMM, pcbnew.ToMM
REMOVE = ["U1", "C1", "C2", "C3", "C4", "D1", "R3", "J1", "J2", "SW1", "SW2",   # SW1/SW2: dropped 2026-11-22
          "J3", "L1"]                     # 2026-11-22: new pad block with L1 in the middle, new J2 part
REMOVE_NOT_MASTER = ["R1", "R2"]

# ---- inner-corner group, (u, v) mm from the board centre into the tile, angle
CORNER = {
    # pad block: two rows of 4 pads (+-4.8 mm) with L1 in the middle; pads 0.8 mm off both seams
    "J3": (5.61, 6.9, 0), "L1": (5.61, 6.9, 0),
    "U5": (4.6, 17.5, 90), "C9": (8.6, 17.5, 90),
    # ESD: along the seam beside the pad block, 8-10 mm from the corner coil's copper
    "U6": (13.5, 3.0, 0), "D2": (18.5, 3.0, 0),
    "R6": (2.6, 22.0, 0), "R7": (2.6, 23.2, 0), "R8": (2.6, 24.4, 0), "R9": (2.6, 25.6, 0), "R10": (2.6, 26.8, 0),
    "R11": (5.6, 22.0, 0), "R12": (5.6, 23.2, 0), "R13": (5.6, 24.4, 0), "R14": (5.6, 25.6, 0),
}
# ---- expander group, (dx, dy) mm from the tile's centre junction, angle
JUNCTION = {
    "U3": (0, -6.6, 0), "U4": (0, 5.6, 0),
    "C10": (6.2, -6.6, 90), "C11": (5.2, 5.6, 90), "R4": (-6.2, -3.0, 90), "R5": (-6.2, -6.0, 90),
    "R15": (-6.2, -9.0, 90),
}
# ---- master tile (A1-D4), tile-local mm (x from the west edge, y from the north edge), angle
MASTER = {
    # ESP32: antenna end at the west edge, centred on the rank 3/2 boundary (y 100)
    "U10": (12.75 + 0.3, 100.0, None),
    "R30": (27.5, 93.0, 0), "R31": (27.5, 94.2, 0), "R32": (27.5, 95.4, 0), "R33": (27.5, 96.6, 0),
    # USB-C below the ESP32's antenna keep-out (+-24 mm along the edge), mouth at the west edge
    "J2": (None, 131.0, None), "R1": (10.4, 127.5, 90), "R2": (10.4, 134.5, 90),
    "U13": (10.4, 131.0, 90),                     # USB ESD between the CC resistors
    "JP1": (15.6, 130.0, 0),
    "R20": (14.0, 136.6, 0), "C22": (17.0, 136.6, 0), "R21": (20.0, 136.6, 0),
    # regulators above the keep-out, between the y 50 pilaster and y 76
    "U2": (6.5, 66.0, 90), "C5": (2.5, 72.5, 90), "C6": (4.5, 72.5, 90), "C7": (8.5, 72.5, 90), "C8": (10.5, 72.5, 90),
    "U11": (17.5, 66.0, 90), "C23": (13.5, 72.5, 90), "C24": (19.5, 72.5, 90), "C20": (21.5, 72.5, 90), "C21": (23.5, 72.5, 90),
    # amp + speaker in the south-west border corner (clear of the 0-8 mm base ledge)
    "U12": (16.0, 196.0, 0), "R24": (16.0, 191.5, 0), "C26": (11.0, 196.0, 90), "C27": (21.0, 196.0, 90),
    "LS1": (17.0, 207.5, 0),          # 13 x 13 mm: body x 10.5-23.5, y 201-214
}


# Load every library footprint up front: FootprintLoad fails ("SwigPyObject has no
# attribute FootprintLoad") once a board has had footprints removed in this process.
_LIB = {}
for _name, _c, _r in TILES:
    for _p in T.root_parts(_c, _r):
        if _p["fp"] not in _LIB:
            _LIB[_p["fp"]] = pcbnew.FootprintLoad(PRETTY, _p["fp"])


def load_fp(name):
    f = pcbnew.FOOTPRINT(_LIB[name])
    f.SetFPID(pcbnew.LIB_ID("ChessBoard", name))
    return f


def nets_for(b, part):
    cache = {}

    def net(name):
        if name not in cache:
            n = b.FindNet(name)
            if n is None:
                n = pcbnew.NETINFO_ITEM(b, name)
                b.Add(n)
            cache[name] = n
        return cache[name]
    return lambda num: net(part["pins"][num]) if num in part["pins"] else (
        net(T.nc_net(part["sym"], part["ref"], num)) if num and T.nc_net(part["sym"], part["ref"], num) else None)


def direction(f, ref):
    """Unit vector (board coords) of a part's 'front': ESP32 antenna, USB-C mouth."""
    c = f.GetPosition()
    if ref == "U10":                              # antenna end has no pads: centre minus pad centroid
        ps = [q.GetPosition() for q in f.Pads() if q.GetNumber()]
        mx, my = sum(q.x for q in ps) / len(ps), sum(q.y for q in ps) / len(ps)
        p = pcbnew.VECTOR2I(int(2 * c.x - mx), int(2 * c.y - my))
    else:                                         # USB-C: from the middle of the signal pad row through the centre
        ps = [q.GetPosition() for q in f.Pads() if q.GetNumber()[:1] in ("A", "B")]
        mx, my = sum(q.x for q in ps) / len(ps), sum(q.y for q in ps) / len(ps)
        p = pcbnew.VECTOR2I(int(2 * c.x - mx), int(2 * c.y - my))
    dx, dy = p.x - c.x, p.y - c.y
    n = math.hypot(dx, dy)
    return dx / n, dy / n


def build(name, c, r):
    proj = f"Tile {name}"
    b = pcbnew.LoadBoard(os.path.join(IN, proj, proj + ".kicad_pcb"))
    master = name == T.MASTER
    removed, have = [], {}
    for f in list(b.GetFootprints()):               # read everything first: the list goes stale after Remove
        ref = f.GetReference()
        if ref in REMOVE or (not master and ref in REMOVE_NOT_MASTER):
            removed.append((ref, f))
        else:
            have[ref] = f
    if MODE == "strip":
        for _, f in removed:
            b.Remove(f)
        pcbnew.SaveBoard(os.path.join(OUT, proj, proj + ".kicad_pcb"), b)
        print(f"{proj}: removed {sorted(r for r, _ in removed)}")
        return
    if removed:
        raise SystemExit(f"{proj}: run 'strip' first")

    parts = {p["ref"]: p for p in T.root_parts(c, r)}
    icx, icy = (OFF + TILE if c == 0 else OFF), (OFF + TILE if r == 0 else OFF)      # inner corner
    sx, sy = (-1 if c == 0 else 1), (-1 if r == 0 else 1)
    jx, jy = OFF + 2 * SQ + (M if c == 0 else 0), OFF + 2 * SQ + (M if r == 0 else 0)
    added, moved = [], []
    for ref, part in parts.items():
        if ref in CORNER:
            u, v, a = CORNER[ref]
            x, y = icx + sx * u, icy + sy * v
        elif ref in JUNCTION:
            dx, dy, a = JUNCTION[ref]
            x, y = jx + dx, jy + dy
        elif master and ref in MASTER:
            lx, ly, a = MASTER[ref]
            x, y = (OFF + lx if lx is not None else None), OFF + ly
        else:
            if ref not in have:
                raise SystemExit(f"{proj}: no placement for {ref}")
            f = have[ref]                              # kept as placed (U2, C5-C8, U3, U4 ...): refresh nets
            net_of = nets_for(b, part)
            for p in f.Pads():
                n = net_of(p.GetNumber())
                if n is None:
                    p.SetNetCode(0)
                else:
                    p.SetNet(n)
            continue
        if ref in have:                                # existing part: move it and refresh its nets
            f = have[ref]
            if x is not None:
                f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            if a is not None:
                f.SetOrientationDegrees(a)
            net_of = nets_for(b, part)
            for p in f.Pads():
                n = net_of(p.GetNumber())
                if n is None:
                    p.SetNetCode(0)
                else:
                    p.SetNet(n)
            moved.append(ref)
            continue
        f = load_fp(part["fp"])
        f.SetReference(ref)
        f.SetValue(part["val"])
        f.SetPath(pcbnew.KIID_PATH(T.fp_path(name, None, ref)))
        f.SetSheetname("/")
        f.SetSheetfile(f"{proj}.kicad_sch")
        if part.get("lcsc"):
            try:
                f.SetField("LCSC", part["lcsc"])
                f.GetFieldByName("LCSC").SetVisible(False)
            except Exception:
                pass
        f.SetPosition(pcbnew.VECTOR2I(MM(x if x is not None else OFF), MM(y)))
        b.Add(f)
        f.SetLayerAndFlip(pcbnew.B_Cu)
        if a is None:                                  # point the antenna / USB mouth west
            best = max((0, 90, 180, 270), key=lambda ang: (f.SetOrientationDegrees(ang), -direction(f, ref)[0])[1])
            f.SetOrientationDegrees(best)
            if x is None:                              # USB-C: courtyard's west edge on the board edge
                cy = f.GetCourtyard(pcbnew.B_CrtYd).BBox()
                f.Move(pcbnew.VECTOR2I(MM(OFF) - cy.GetLeft(), 0))
            else:
                f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        else:
            f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            f.SetOrientationDegrees(a)
        net_of = nets_for(b, part)
        for p in f.Pads():
            n = net_of(p.GetNumber())
            if n is None:
                p.SetNetCode(0)
            else:
                p.SetNet(n)
        if ref in ("J3", "L1"):                        # references would sit on the pads: keep them on Fab
            f.Reference().SetLayer(pcbnew.B_Fab)
        added.append(ref)

    out = os.path.join(OUT, proj, proj + ".kicad_pcb")
    pcbnew.SaveBoard(out, b)
    b = pcbnew.LoadBoard(out)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(out, b)
    print(f"{proj}: added {len(added)} {added}; moved {moved}")


ONLY = sys.argv[5] if len(sys.argv) > 5 else None    # one tile per process is safest
for name, c, r in TILES:
    if ONLY in (None, name):
        build(name, c, r)
