"""Copy one reader's hand routing to the other readers. KiCad's Python.

    python copy_reader_routing.py copy  <in.kicad_pcb> <out.kicad_pcb> <new_ids.json> [source square, default A2]
    python copy_reader_routing.py prune <board.kicad_pcb> <new_ids.json> <drc.json>
    python copy_reader_routing.py clear <in.kicad_pcb> <out.kicad_pcb> [source square, default A2]

run_copy_reader_routing.ps1 runs it end to end on a copy.

copy: takes the source reader's tracks and vias that lie wholly inside its
parts area and belong to the reader (its local nets, its coil net, GND, VRD,
+3V3), shifts them onto each other reader and renames local nets
(/A2/RFO1 -> /B2/RFO1). Nets that run to the STM32 (SPI, IRQ, select, reset)
are left out, as are tracks that leave the reader area. Copies that would
duplicate an existing track are not made. The IDs of the new items are saved.

prune: deletes the new items that a DRC report flags (clearance, short,
crossing, keep-out ...). A copied end left open
because A2's track carries on outside the reader area is kept, as in A2. The runner repeats copy-check-prune until
nothing more is flagged, so whatever can't match is simply skipped.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import nfc_geom as G
import nfc_netlist as NL

ToMM, MM = pcbnew.ToMM, pcbnew.FromMM
SKIP_NETS = {"SCLK", "MOSI", "MISO", "RD_RESET"} | {f"{p}_{sq}" for p in ("IRQ", "BSS") for sq in NL.SQUARES}
POWER = {"GND", "VRD", "+3V3"}
BAD = {"clearance", "shorting_items", "tracks_crossing", "hole_clearance", "copper_edge_clearance",
       "items_not_allowed", "solder_mask_bridge", "hole_to_hole",
       "drill_out_of_range", "annular_width", "via_diameter", "track_width"}


def region(b, n, pad=1.0):
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    xs, ys = [], []
    for p in NL.READER:
        bb = fps[NL.reader_ref(n, p["ref"])].GetBoundingBox(False)
        xs += [ToMM(bb.GetLeft()), ToMM(bb.GetRight())]
        ys += [ToMM(bb.GetTop()), ToMM(bb.GetBottom())]
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad


def points(t):
    return [t.GetPosition()] if t.GetClass() == "PCB_VIA" else [t.GetStart(), t.GetEnd()]


def key(t):
    pts = tuple(sorted((p.x, p.y) for p in points(t)))
    return (t.GetClass(), t.GetLayer() if t.GetClass() != "PCB_VIA" else -1, t.GetNetname(), pts)


def copy(src, dst, ids_path, src_sq="A2"):
    b = pcbnew.LoadBoard(src)
    ns = NL.SQUARES.index(src_sq) + 1
    x0, y0, x1, y1 = region(b, ns)
    sx, sy = G.centre(ns)
    tracks = list(b.GetTracks())
    source = []
    for t in tracks:
        net = t.GetNetname()
        local = net.startswith(f"/{src_sq}/")
        if not (local or net in POWER) or net in SKIP_NETS:
            continue
        if all(x0 <= ToMM(p.x) <= x1 and y0 <= ToMM(p.y) <= y1 for p in points(t)):
            source.append(t)
    existing = {key(t) for t in tracks}
    new_ids, made, dup = [], 0, 0
    for n, sq in enumerate(NL.SQUARES, 1):
        if n == ns:
            continue
        cx, cy = G.centre(n)
        dx, dy = MM(cx - sx), MM(cy - sy)
        for t in source:
            net = t.GetNetname()
            name = net.replace(f"/{src_sq}/", f"/{sq}/", 1) if net.startswith(f"/{src_sq}/") else net
            netinfo = b.FindNet(name)
            if netinfo is None:
                continue
            if t.GetClass() == "PCB_VIA":
                c = pcbnew.PCB_VIA(b)
                c.SetViaType(t.GetViaType())
                c.SetPosition(pcbnew.VECTOR2I(t.GetPosition().x + dx, t.GetPosition().y + dy))
                c.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                c.SetWidth(pcbnew.F_Cu, t.GetWidth(pcbnew.F_Cu))
                c.SetDrill(t.GetDrill())
            else:
                c = pcbnew.PCB_TRACK(b)
                c.SetStart(pcbnew.VECTOR2I(t.GetStart().x + dx, t.GetStart().y + dy))
                c.SetEnd(pcbnew.VECTOR2I(t.GetEnd().x + dx, t.GetEnd().y + dy))
                c.SetWidth(t.GetWidth())
                c.SetLayer(t.GetLayer())
            c.SetNet(netinfo)
            if key(c) in existing:
                dup += 1
                continue
            b.Add(c)
            new_ids.append(c.m_Uuid.AsString())
            made += 1
    pcbnew.SaveBoard(dst, b)
    json.dump(new_ids, open(ids_path, "w"))
    print(f"source {src_sq}: {len(source)} tracks/vias; made {made} copies ({dup} already existed)")


def prune(path, ids_path, drc_path):
    ids = set(json.load(open(ids_path)))
    drc = json.load(open(drc_path, encoding="utf-8"))
    flagged = {i["uuid"] for v in drc["violations"] if v["type"] in BAD and v["severity"] == "error"
               for i in v["items"]} & ids
    if not flagged:
        print("prune: nothing flagged")
        return
    b = pcbnew.LoadBoard(path)
    gone = [t for t in list(b.GetTracks()) if t.m_Uuid.AsString() in flagged]
    for t in gone:
        b.Remove(t)
    pcbnew.SaveBoard(path, b)
    json.dump(sorted(ids - flagged), open(ids_path, "w"))
    print(f"prune: removed {len(gone)} copied items")


def clear(src, dst, src_sq="A2"):
    """Delete, on every reader except the source, the tracks and vias that copy
    would create: the reader's own nets and GND/VRD/+3V3, wholly inside its
    parts area. Run before copy when the source reader has changed."""
    b = pcbnew.LoadBoard(src)
    ns = NL.SQUARES.index(src_sq) + 1
    tracks = list(b.GetTracks())
    gone = []
    for n, sq in enumerate(NL.SQUARES, 1):
        if n == ns:
            continue
        x0, y0, x1, y1 = region(b, n)
        for t in tracks:
            net = t.GetNetname()
            if net.endswith("/ANT") and not t.GetClass() == "PCB_VIA" and t.GetWidth() == MM(0.4):
                continue                                   # the coil itself
            if not (net.startswith(f"/{sq}/") or net in POWER) or net in SKIP_NETS:
                continue
            if all(x0 <= ToMM(p.x) <= x1 and y0 <= ToMM(p.y) <= y1 for p in points(t)):
                gone.append(t)
    for t in gone:
        b.Remove(t)
    pcbnew.SaveBoard(dst, b)
    print(f"clear: removed {len(gone)} tracks/vias from the other readers")


if sys.argv[1] == "copy":
    copy(*sys.argv[2:5], *(sys.argv[5:6] or []))
elif sys.argv[1] == "clear":
    clear(*sys.argv[2:4], *(sys.argv[4:5] or []))
else:
    prune(*sys.argv[2:5])
