"""One-off (2026-11-15): run the readers' VDD on 3.3 V and drop the VRD jumper.

User: "change all VRDs to be 3.3V ... keep it all 3.3V logic (remove the
jumper too)". Net VRD is merged into +3V3, keeping every trace and via.

    python vrd_to_3v3.py sch <project dir> <out dir>        (plain Python)
    python vrd_to_3v3.py pcb <in.kicad_pcb> <out.kicad_pcb>  (KiCad's Python)

sch: in every sheet, global labels "VRD" become "+3V3". In the root sheet the
     JP1 symbol goes, with the labels on its pins, and so does the PWR_FLAG
     that sat on VRD (+3V3 is driven by the regulator, a second flag would
     clash).
pcb: every pad, track and via on VRD moves to +3V3; JP1's footprint goes
     (nothing was routed to it).
"""
import math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def blocks(text, head):
    """(start, end) of every top-level-ish block that starts with `head`."""
    from kicad_symlib import _block
    out, i = [], 0
    while True:
        i = text.find(head, i)
        if i < 0:
            return out
        b = _block(text, i)
        out.append((i, i + len(b)))
        i += len(b)


def at_of(block):
    m = re.search(r'\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)', block)
    return float(m.group(1)), float(m.group(2)), float(m.group(3) or 0)


def cut(text, spans):
    for s, e in sorted(spans, reverse=True):
        # take the line's leading whitespace and trailing newline too
        ls = text.rfind("\n", 0, s) + 1
        if text[ls:s].strip() == "":
            s = ls
        if text[e:e + 1] == "\n":
            e += 1
        text = text[:s] + text[e:]
    return text


def sch(proj, out):
    os.makedirs(out, exist_ok=True)
    for name in sorted(os.listdir(proj)):
        if not name.endswith(".kicad_sch"):
            continue
        text = open(os.path.join(proj, name), encoding="utf-8").read()
        notes = []
        if name == "NFC Test 2x2.kicad_sch":
            syms = [(s, e, text[s:e]) for s, e in blocks(text, "\t(symbol\n\t\t(lib_id ")]
            labels = [(s, e, text[s:e]) for s, e in blocks(text, "\t(global_label ")]
            drop = []
            for s, e, blk in syms:
                ref = re.search(r'\(property "Reference" "([^"]+)"', blk).group(1)
                x, y, rot = at_of(blk)
                if ref == "JP1":
                    pins = [(-5.08, 0), (0, -3.81), (5.08, 0)]          # A, C, B in the symbol
                elif ref.startswith("#FLG"):
                    pins = [(0, 0)]
                else:
                    continue
                c, sn = math.cos(math.radians(rot)), math.sin(math.radians(rot))
                pts = [(round(x + px * c - py * sn, 2), round(y - (px * sn + py * c), 2)) for px, py in pins]
                here = [(ls, le, lb) for ls, le, lb in labels if (round(at_of(lb)[0], 2), round(at_of(lb)[1], 2)) in pts]
                if ref == "JP1" or any('"VRD"' in lb.split("\n")[0] for _, _, lb in here):
                    drop.append((s, e))
                    drop += [(ls, le) for ls, le, _ in here]
                    notes.append(f"removed {ref} and {len(here)} labels on its pins")
            text = cut(text, drop)
        n = text.count('(global_label "VRD"')
        text = text.replace('(global_label "VRD"', '(global_label "+3V3"')
        notes.append(f"{n} VRD labels -> +3V3")
        open(os.path.join(out, name), "w", encoding="utf-8", newline="").write(text)
        print(name + ":", "; ".join(notes))


def pcb(src, dst):
    import pcbnew
    b = pcbnew.LoadBoard(src)
    new = b.FindNet("+3V3")
    pads = tracks = 0
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() == "VRD":
                p.SetNet(new)
                pads += 1
    for t in b.GetTracks():
        if t.GetNetname() == "VRD":
            t.SetNet(new)
            tracks += 1
    jp = [f for f in b.GetFootprints() if f.GetReference() == "JP1"]
    for f in jp:
        b.Remove(f)
    pcbnew.SaveBoard(dst, b)
    print(f"VRD -> +3V3: {pads} pads, {tracks} tracks/vias; removed {len(jp)} JP1 footprint")


if sys.argv[1] == "sch":
    sch(sys.argv[2], sys.argv[3])
else:
    pcb(sys.argv[2], sys.argv[3])
