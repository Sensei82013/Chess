"""Bring a tile's root sheet that the user has edited in KiCad up to date with
tile_netlist.root_parts(), keeping the user's layout and notes. Plain Python.

    python sync_root_sheet.py <in .kicad_sch> <out .kicad_sch> <tile> [--add-at REF=x,y ...] [--text "old=>new" ...] [--note x,y,"text"]

The generator (make_tile_sch.py) can't be rerun on a sheet the user has
rearranged, so this edits it in place instead. For every root part:
  * each pin's label (or no-connect) is found at the pin's end, wherever the
    user moved the symbol, and is rewritten when the net changed: new label
    text, label <-> no-connect swaps
  * Footprint, Value and LCSC properties follow the netlist
  * a part missing from the sheet is added at --add-at (its symbol UUID is the
    one tile_netlist gives the board footprint, so they stay linked)
Text notes are only changed by explicit --text replacements, and --note adds
one. Fails (writes nothing) if any pin end has no label/no-connect, or more
than one: that means the sheet isn't in the expected label-only form.
"""
import math, os, re, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_symlib
import paths
import tile_netlist as T

SYMLIB = paths.SYMLIB
FONT = "(effects (font (size 1.27 1.27))"


def top_items(s):
    """[(start, end)] spans of the sheet's top-level items."""
    out, depth, start = [], 0, None
    i, n = 0, len(s)
    in_str = False
    while i < n:
        ch = s[i]
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "(":
            depth += 1
            if depth == 2:
                start = i
        elif ch == ")":
            if depth == 2:
                out.append((start, i + 1))
            depth -= 1
        i += 1
    return out


def pin_points(sym_id, x, y, rot):
    """{pin: (x, y, angle)} of a symbol's pin ends on the sheet (no mirroring)."""
    _, pins = kicad_symlib.load(sym_id, SYMLIB)
    c, s_ = round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))
    out = {}
    for num, (px, py, ang, _) in pins.items():
        rx, ry = px * c - py * s_, px * s_ + py * c
        out[num] = (round(x + rx, 2), round(y - ry, 2), (ang + rot) % 360)
    return out


def main():
    src, dst, tile = sys.argv[1:4]
    args = sys.argv[4:]
    add_at, texts, notes = {}, [], []
    while args:
        k = args.pop(0)
        if k == "--add-at":
            ref, xy = args.pop(0).split("=")
            add_at[ref] = tuple(float(v) for v in xy.split(","))
        elif k == "--text":
            old, new = args.pop(0).split("=>")
            texts.append((old, new))
        elif k == "--note":
            x, y = (float(v) for v in args.pop(0).split(","))
            notes.append((x, y, args.pop(0)))
    c, r = next((cc, rr) for n, cc, rr in T.TILES if n == tile)
    parts = {p["ref"]: p for p in T.root_parts(c, r)}
    s = open(src, encoding="utf-8").read()
    items = [(a, b, s[a:b]) for a, b in top_items(s)]

    labels = {}          # (x, y) -> [(a, b, kind, net)]
    symbols = {}         # ref -> (a, b, text)
    for a, b, t in items:
        m = re.match(r'\((global_label|label|hierarchical_label) "((?:[^"\\]|\\.)*)"\s*.*?\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)', t, re.S)
        if m:
            labels.setdefault((round(float(m.group(3)), 2), round(float(m.group(4)), 2)), []).append((a, b, m.group(1), m.group(2)))
            continue
        m = re.match(r'\(no_connect\s*\(at ([-\d.]+) ([-\d.]+)\)', t)
        if m:
            labels.setdefault((round(float(m.group(1)), 2), round(float(m.group(2)), 2)), []).append((a, b, "nc", None))
            continue
        if t.startswith("(symbol"):
            ref = re.search(r'\(property "Reference" "([^"]+)"', t)
            if ref:
                symbols[ref.group(1)] = (a, b, t)

    edits = []           # (a, b, replacement)
    added = ""
    report = []
    for ref, p in parts.items():
        if ref not in symbols:
            if ref not in add_at:
                raise SystemExit(f"{ref} is not on the sheet: give --add-at {ref}=x,y")
            x, y = add_at[ref]
            added += new_symbol(tile, p, x, y)
            report.append(f"added {ref} at {x},{y}")
            continue
        a, b, t = symbols[ref]
        at = re.search(r'\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\)', t)
        if "(mirror" in t:
            raise SystemExit(f"{ref} is mirrored: not handled")
        x, y, rot = float(at.group(1)), float(at.group(2)), int(float(at.group(3)))
        new_t = t
        for prop, val in (("Footprint", "ChessBoard:" + p["fp"]), ("Value", p["val"])):
            new_t, k = re.subn(rf'(\(property "{prop}" )"[^"]*"', rf'\1"{val}"', new_t, count=1)
        if p.get("lcsc"):
            if '(property "LCSC"' in new_t:
                new_t = re.sub(r'(\(property "LCSC" )"[^"]*"', rf'\1"{p["lcsc"]}"', new_t, count=1)
            else:
                new_t = new_t.replace('(property "Datasheet"',
                                      f'(property "LCSC" "{p["lcsc"]}" (at {x} {y} 0) {FONT} (hide yes)))\n\t\t(property "Datasheet"', 1)
        else:
            new_t = strip_prop(new_t, "LCSC")
        if new_t != t:
            edits.append((a, b, new_t))
            report.append(f"{ref}: properties")
        seen = set()
        for num, (px, py, ang) in pin_points(p["sym"], x, y, rot).items():
            if (px, py) in seen:
                continue
            seen.add((px, py))
            here = labels.get((px, py), [])
            if len(here) != 1:
                raise SystemExit(f"{ref} pin {num} at {px},{py}: {len(here)} labels/no-connects (expected 1)")
            la, lb, kind, net = here[0]
            want = p["pins"].get(num)
            if want == net or (want is None and kind == "nc"):
                continue
            if want is None:
                edits.append((la, lb, f'(no_connect (at {px} {py}) (uuid "{uuid.uuid4()}"))'))
            elif kind == "nc":
                edits.append((la, lb, glabel(want, px, py, ang)))
            else:
                old = s[la:lb]
                edits.append((la, lb, old.replace(f'({kind} "{net}"', f'({kind} "{want}"', 1)))
            report.append(f"{ref} pin {num}: {net or 'no-connect'} -> {want or 'no-connect'}")

    edits.sort()
    for (a1, b1, _), (a2, _, _) in zip(edits, edits[1:]):
        assert b1 <= a2, "overlapping edits"
    out = s
    for a, b, rep in reversed(edits):
        out = out[:a] + rep + out[b:]
    for old, new in texts:
        n = out.count(old)
        if n != 1:
            raise SystemExit(f"--text '{old[:50]}' found {n} times (expected 1)")
        out = out.replace(old, new)
        report.append(f"text: {old[:40]}... -> {new[:40]}...")
    for x, y, txt in notes:
        added += (f'(text "{txt}" (exclude_from_sim no) (at {x} {y} 0) (effects (font (size 1.5 1.5)) '
                  f'(justify left bottom)) (uuid "{uuid.uuid4()}"))\n')
        report.append(f"note at {x},{y}")
    if added:
        k = out.rindex("(sheet_instances")
        out = out[:k] + added + "\t" + out[k:]
    # every symbol used must have its definition in the sheet's lib_symbols
    for sym in sorted({p["sym"] for p in parts.values()}):
        if f'(symbol "{sym}"' not in out:
            block = kicad_symlib.load(sym, SYMLIB)[0]
            k = out.index("(lib_symbols") + len("(lib_symbols")
            out = out[:k] + "\n\t\t" + block + out[k:]
            report.append(f"library symbol {sym} added to lib_symbols")
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print("\n".join(report) if report else "nothing to change")


def strip_prop(t, name):
    m = re.search(rf'\n?\s*\(property "{name}" ', t)
    if not m:
        return t
    i, depth = t.index("(", m.start()), 0
    j = i
    while True:
        depth += {"(": 1, ")": -1}.get(t[j], 0)
        j += 1
        if depth == 0:
            break
    return t[:m.start()] + t[j:]


def glabel(net, x, y, pin_angle):
    ang = {0: 180, 180: 0, 90: 270, 270: 90}[pin_angle]
    just = "left" if ang in (0, 90) else "right"
    return (f'(global_label "{net}" (shape passive) (at {x} {y} {ang}) {FONT} (justify {just})) '
            f'(uuid "{uuid.uuid4()}") (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {x} {y} 0) {FONT} (hide yes))))')


def new_symbol(tile, p, x, y):
    ref = p["ref"]
    inst = T.inst_path(tile, None)
    _, pins = kicad_symlib.load(p["sym"], SYMLIB)
    body = (f'(symbol (lib_id "{p["sym"]}") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) '
            f'(on_board yes) (dnp no) (uuid "{T.symbol_uuid(tile, None, ref)}")\n'
            f' (property "Reference" "{ref}" (at {x + 2.54} {y - 1.27} 0) {FONT} (justify left)))\n'
            f' (property "Value" "{p["val"]}" (at {x + 2.54} {y + 1.27} 0) {FONT} (justify left)))\n'
            f' (property "Footprint" "ChessBoard:{p["fp"]}" (at {x} {y} 0) {FONT} (hide yes)))\n'
            f' (property "Datasheet" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
            f' (property "Description" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
            + (f' (property "LCSC" "{p["lcsc"]}" (at {x} {y} 0) {FONT} (hide yes)))\n' if p.get("lcsc") else "")
            + "".join(f' (pin "{n}" (uuid "{T.uid(tile, "p", inst, ref, n)}"))' for n in pins) + "\n"
            f' (instances (project "Tile {tile}" (path "{inst}" (reference "{ref}") (unit 1)))))\n')
    for num, (px, py, ang) in pin_points(p["sym"], x, y, 0).items():
        net = p["pins"].get(num)
        body += (glabel(net, px, py, ang) if net else f'(no_connect (at {px} {py}) (uuid "{uuid.uuid4()}"))') + "\n"
    return body


if __name__ == "__main__":
    main()
