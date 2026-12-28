"""one_piece_sch.py project_dir -- make the joined board's schematics match one_piece.py's board.

On each tile's root sheet: removes the pogo-pin fixture (J3, L1, U6, D2 and what hangs on their pins) and
rewrites the notes that described it. On each LED sheet: adds the board-centre LED and its capacitor,
with pin labels read off the board's pads, and moves the next LED's data input onto the new net.

Normal Python; it calls KiCad's Python to read the board. Run it on the project after the board stages.
"""
import json, os, re, subprocess, sys, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "KiCad", "tools"))
from schedit import Sch, fmt
from sexp import parse, get, unq

KIPY = r"C:\Program Files\KiCad\9.0\bin\python.exe"
ROOTS = {"A1D4": ("Tile A1-D4", 0), "E1H4": ("Tile E1-H4", 2000), "E5H8": ("Tile E5-H8", 4000), "A5D8": ("Tile A5-D8", 6000)}
# new LED, new cap, donor LED, donor cap, the LED that now comes after the new one
LEDS = {"A1D4": ("D402", "C442", "D302", "C342", "D401"), "E1H4": ("D2101", "C2141", "D2201", "C2241", "D2104"),
        "E5H8": ("D5304", "C5344", "D5404", "C5444", "D5303"), "A5D8": ("D7603", "C7643", "D7503", "C7543", "D7602")}
NEW_AT = (401.32, 195.58)
NS = uuid.UUID("c1d5b0a2-7a41-4c2e-9d8e-5b7f3a6e1c00")      # as in one_piece.py: footprint paths end in these


def symbol_uuid(name):
    return str(uuid.uuid5(NS, "one-piece:" + name))


def nets(board, refs):                                  # KiCad's Python
    code = ("import pcbnew,json,sys\n"
            "b=pcbnew.LoadBoard(sys.argv[1]); o={}\n"
            "for r in sys.argv[2:]:\n"
            "    f=b.FindFootprintByReference(r); o[r]={p.GetNumber():p.GetNetname() for p in f.Pads()}\n"
            "print('NETS='+json.dumps(o))\n")
    out = subprocess.run([KIPY, "-c", code, board] + refs, capture_output=True, text=True, check=True).stdout
    return json.loads(out.split("NETS=", 1)[1])


def key(p):
    return (round(p[0], 3), round(p[1], 3))


def points(item):
    kind, text = item
    if kind == "wire":
        return [key((float(a), float(b))) for a, b in re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", text)]
    m = re.search(r"\(at ([-\d.]+) ([-\d.]+)", text)
    return [key((float(m.group(1)), float(m.group(2))))] if m else []


def refname(item):
    m = re.search(r'\(property "Reference" "([^"]+)"', item[1])
    return m.group(1) if m else None


def remove_parts(s, refs):
    """take the symbols off the sheet with the wires, labels, power symbols and crosses on their pins"""
    seeds = {key(v[:2]) for r in refs for v in s.pins(r).values()}
    kept = {key(v[:2]): r for r in s.sym if r not in refs and not r.startswith("#") for v in s.pins(r).values()}
    wires = [it for it in s.items if it[0] == "wire"]
    reach, grew = set(seeds), True
    while grew:                                          # follow the wires away from the removed pins
        grew = False
        for w in wires:
            a, b = points(w)
            if (a in reach) != (b in reach):
                reach |= {a, b}
                grew = True
    shared = {kept[p] for p in reach if p in kept}
    assert not shared, ("a removed part's wiring also reaches", shared)

    def gone(it):
        if it[0] == "symbol":
            r = refname(it)
            return r in refs or (r.startswith("#") and points(it)[0] in reach)
        if it[0] in ("wire", "label", "global_label", "no_connect", "junction"):
            return any(p in reach for p in points(it))
        return False
    before = len(s.items)
    s.items = [it for it in s.items if not gone(it)]
    return before - len(s.items)


def edit_notes(s, tag):
    """rewrite the notes about the link pads; returns how many changed"""
    n = 0
    out = []
    for it in s.items:
        if it[0] == "text":
            body = re.match(r'\(text "((?:[^"\\]|\\.)*)"', it[1]).group(1)
            new = body
            if body.startswith("TILE "):
                new = body.replace("link pads, ", "")
            elif body.startswith("J3 = 8 bare pads"):
                new = ("One-piece board: the four areas are joined in copper at the board centre,\\n"
                       "so there are no link pads or pogo pins. LINK_* nets are the bus shared by all four.")
            elif body.startswith("ESD ("):
                new = ("ESD: U13 USBLC6-2SC6 on the USB-C's D+/D- and VBUS.\\n"
                       "The tile's TVS parts on the link pads are left out: there are no link contacts.")
            elif body.startswith("L1: "):
                new = None                               # the magnet target under the link pads
            elif body.startswith("L2-L5: "):
                new = body.replace("the same FXL0420-3R3-M as L1 with", "FXL0420-3R3-M with").replace("the same FXL0420-3R3-M with", "FXL0420-3R3-M with")
            if new != body:
                n += 1
                if new is None:
                    continue
                it = [it[0], it[1].replace('(text "%s"' % body, '(text "%s"' % new, 1)]
        out.append(it)
    s.items = out
    return n


def copy_symbol(s, donor, name, x, y):
    src = s.sym[donor]
    dx, dy = x - src.x, y - src.y
    t = src.item[1]
    t = re.sub(r"\(at ([-\d.]+) ([-\d.]+)", lambda m: "(at %s %s" % (fmt(float(m.group(1)) + dx), fmt(float(m.group(2)) + dy)), t)
    t = t.replace('(uuid "%s")' % src.uuid, '(uuid "%s")' % symbol_uuid(name), 1)
    t = re.sub(r'\(pin "([^"]+)"(\s*)\(uuid "[^"]+"\)', lambda m: '(pin "%s"%s(uuid "%s")' % (m.group(1), m.group(2), symbol_uuid(name + "." + m.group(1))), t)
    t = t.replace('"Reference" "%s"' % donor, '"Reference" "%s"' % name).replace('(reference "%s")' % donor, '(reference "%s")' % name)
    s.add(t)
    s._load_syms()


def pin_label(s, tag, ref, number, net, rot):
    x, y = s.pins(ref)[number][:2]
    local = "/%s/LEDs/" % tag
    if net.startswith(local):
        s.label(net[len(local):], x, y, rot)
    else:
        assert not net.startswith("/") and not net.startswith("unconnected"), (ref, number, net)
        s.glabel(net, x, y, rot)


def led_sheet(path, board, tag):
    led, cap, dled, dcap, after = LEDS[tag]
    pads = nets(board, [led, cap, after])
    s = Sch(path, seed="one-piece:" + os.path.basename(path))
    assert led not in s.sym, (path, "already done")
    old = pads[led]["1"].rsplit("/", 1)[1]
    new = pads[led]["3"].rsplit("/", 1)[1]
    din = key(s.pins(after)["1"][:2])
    here = [it for it in s.items if it[0] == "label" and points(it)[0] == din]
    if here:                                             # a label on the pin: just rename it
        assert re.match(r'\(label "%s"' % old, here[0][1]), (path, after, here[0][1][:30])
        here[0][1] = here[0][1].replace('(label "%s"' % old, '(label "%s"' % new, 1)
    else:                                                # wired to the LED before: cut that wire and label both ends
        wire = [it for it in s.items if it[0] == "wire" and din in points(it)]
        assert len(wire) == 1, (path, after, len(wire))
        a, b = points(wire[0])
        other = a if b == din else b
        on = lambda p: p[1] == din[1] and min(din[0], other[0]) <= p[0] <= max(din[0], other[0])
        labs = [it for it in s.items if it[0] == "label" and on(points(it)[0])]
        assert len(labs) == 1 and re.match(r'\(label "%s"' % old, labs[0][1]), (path, after, labs)
        s.items = [it for it in s.items if it is not wire[0] and it is not labs[0]]
        s.label(old, other[0], other[1], 0)
        s.label(new, din[0], din[1], 180)
    x, y = NEW_AT
    copy_symbol(s, dled, led, x, y)
    copy_symbol(s, dcap, cap, x, y + 22.86)
    pin_label(s, tag, led, "1", pads[led]["1"], 180)
    pin_label(s, tag, led, "2", pads[led]["2"], 90)
    pin_label(s, tag, led, "3", pads[led]["3"], 0)
    pin_label(s, tag, led, "4", pads[led]["4"], 270)
    top, bottom = sorted(s.pins(cap).items(), key=lambda kv: kv[1][1])
    pin_label(s, tag, cap, top[0], pads[cap][top[0]], 90)
    pin_label(s, tag, cap, bottom[0], pads[cap][bottom[0]], 270)
    s.text("%s, %s:\\nboard-centre\\ncorner, only on\\nthe one-piece\\nboard" % (led, cap), x - 7.62, y - 15.24)
    s.save()
    print(f"  {os.path.basename(path)}: {led} + {cap} added ({old} in, {new} out to {after})")


def main(project):
    board = os.path.join(project, "Whole Board.kicad_pcb")
    for tag, (name, off) in ROOTS.items():
        path = os.path.join(project, name + ".kicad_sch")
        s = Sch(path, seed="one-piece:" + name)
        refs = [r[0] + str(int(r[1:]) + off) for r in ("J3", "L1", "U6", "D2")]
        removed = remove_parts(s, refs)
        notes = edit_notes(s, tag)
        s.save()
        print(f"  {name}: {' '.join(refs)} removed ({removed} items), {notes} notes rewritten")
        led_sheet(os.path.join(project, "leds_%s.kicad_sch" % tag), board, tag)


if __name__ == "__main__":
    main(sys.argv[1])
