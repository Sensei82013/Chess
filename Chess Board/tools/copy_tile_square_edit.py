"""Repeat a hand edit made on one tile square on every other square of all four tiles. KiCad's Python.

    python copy_tile_square_edit.py <Chess Board folder> <out folder> [--master A1-D4:D4] [--ref C4] [--nets RFI1,XTI]

The user edits one reader by hand (the master square). This compares the
master's tracks and vias on the given local nets with an untouched square on
the same tile (--ref), both measured from their coil centres, giving
  old = items only on the reference square  (to delete)
  new = items only on the master square     (to add)
Then on every other square of every tile: if all the "old" items are there
(exactly, relative to the coil, turned 180 deg on the north tiles like the
cells themselves), they are deleted and the "new" ones added on that square's
nets. A square that doesn't match is reported and left alone.

Writes the edited boards to <out folder> with pours refilled; the caller
backs up and replaces the tile boards (KiCad closed).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import tile_netlist as T

ROOT, OUT = sys.argv[1], sys.argv[2]
arg = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
MASTER_TILE, MASTER_SQ = arg("--master", "A1-D4:D4").split(":")
REF_SQ = arg("--ref", "C4")
NETS = arg("--nets", "RFI1,XTI,XTO").split(",")
# --keep NET:LAYER  keep the reference square's tracks of that net on that layer
# (used when the master edit dropped a stub by accident; it is put back there too)
KEEP_SPEC = [tuple(k.split(":")) for k in arg("--keep", "").split(",") if k]
MM, ToMM = pcbnew.FromMM, pcbnew.ToMM
import paths
board_path = lambda name: os.path.join(paths.tile_dir(name), f"Tile {name}.kicad_pcb")
tile_of = {name: (c, r) for name, c, r in T.TILES}


def centres(name):
    c, r = tile_of[name]
    return {q: (cx, cy) for _, q, cx, cy in T.tile_squares(c, r)}, (-1 if r == 0 else 1)


def key(t, cx, cy, s):
    """Item described relative to its coil, in the master's (unturned) frame."""
    rel = lambda p: (round(s * (ToMM(p.x) - cx), 3), round(s * (ToMM(p.y) - cy), 3))
    short = t.GetNetname().rsplit("/", 1)[-1]
    if t.GetClass() == "PCB_VIA":
        return ("via", short, rel(t.GetPosition()))
    return ("trk", short, t.GetLayer(), t.GetWidth(), *sorted([rel(t.GetStart()), rel(t.GetEnd())]))


def square_items(tracks, q, cx, cy, s):
    want = {f"/{q}/{n}" for n in NETS}
    return {key(t, cx, cy, s): t for t in tracks if t.GetNetname() in want}


mb = pcbnew.LoadBoard(board_path(MASTER_TILE))
mc, ms = centres(MASTER_TILE)
mtracks = list(mb.GetTracks())
m_items = square_items(mtracks, MASTER_SQ, *mc[MASTER_SQ], ms)
r_items = square_items(mtracks, REF_SQ, *mc[REF_SQ], ms)
OLD = set(r_items) - set(m_items)
NEW = {k: m_items[k] for k in set(m_items) - set(r_items)}
KEEP = {k for k in OLD if k[0] == "trk" and (k[1], pcbnew.LayerName(k[2])) in KEEP_SPEC}
OLD -= KEEP
NEW.update({k: r_items[k] for k in KEEP})
print(f"edit from {MASTER_TILE} {MASTER_SQ} (vs {REF_SQ}): remove {len(OLD)}, add {len(NEW)} items on {NETS}")
via_proto = next(t for t in NEW.values() if t.GetClass() == "PCB_VIA")
VIA_W, VIA_D, VIA_T = via_proto.GetWidth(pcbnew.F_Cu), via_proto.GetDrill(), via_proto.GetViaType()
del mb

os.makedirs(OUT, exist_ok=True)
for name, c, r in T.TILES:
    b = pcbnew.LoadBoard(board_path(name))
    cen, s = centres(name)
    tracks = list(b.GetTracks())
    done, skipped, already = [], [], []
    for q, (cx, cy) in cen.items():
        items = square_items(tracks, q, cx, cy, s)
        have = set(items)
        if set(NEW) <= have and not (OLD & have):
            already.append(q)
            continue
        core = set(NEW) - KEEP
        if OLD <= have:                       # untouched square: swap old for new
            for k in OLD:
                b.Remove(items[k])
        elif not (core <= have and not (OLD & have)):   # the master, missing only KEEP: just add it
            skipped.append(q)
            continue
        for k in NEW:
            if k in have and k not in OLD:
                continue
            net = b.FindNet(f"/{q}/{k[1]}")
            if k[0] == "via":
                (x, y) = k[2]
                v = pcbnew.PCB_VIA(b)
                v.SetViaType(VIA_T)
                v.SetPosition(pcbnew.VECTOR2I(MM(cx + s * x), MM(cy + s * y)))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetWidth(pcbnew.F_Cu, VIA_W)
                v.SetDrill(VIA_D)
                item = v
            else:
                _, _, layer, width, (ax, ay), (bx, by) = k
                item = pcbnew.PCB_TRACK(b)
                item.SetStart(pcbnew.VECTOR2I(MM(cx + s * ax), MM(cy + s * ay)))
                item.SetEnd(pcbnew.VECTOR2I(MM(cx + s * bx), MM(cy + s * by)))
                item.SetLayer(layer)
                item.SetWidth(width)
            item.SetNet(net)
            b.Add(item)
        done.append(q)
    out = os.path.join(OUT, f"Tile {name}.kicad_pcb")
    pcbnew.SaveBoard(out, b)
    b = pcbnew.LoadBoard(out)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(out, b)
    print(f"Tile {name}: edited {len(done)}, already had it {already or 'none'}, did not match {skipped or 'none'}")
