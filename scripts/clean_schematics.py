"""Build presentation-only copies of the production tile schematics."""

from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re
import shutil
import subprocess
import tempfile
import textwrap
import uuid
import xml.etree.ElementTree as ET


PCBS = Path(__file__).resolve().parents[1] / "Chess Board" / "PCBs"
PRODUCT = PCBS / "product"
AESTHETIC = PCBS / "aesthetic-schematics"
TILES = ("A5-D8", "E5-H8", "A1-D4", "E1-H4")
GRID = 1.27
TOKEN = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')
DIRECTIONS = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}
LED_ROWS = (45.72, 76.2, 104.14, 134.62, 165.1, 195.58, 226.06, 254)


class Form(list):
    def __init__(self, start):
        super().__init__()
        self.start = start


def parse(source):
    stack = []
    for token in TOKEN.finditer(source):
        value = token.group()
        if value == "(":
            stack.append(Form(token.start()))
        elif value == ")":
            form = stack.pop()
            form.end = token.end()
            if not stack:
                return form
            stack[-1].append(form)
        else:
            stack[-1].append(value)
    raise ValueError("Incomplete KiCad expression")


def forms(node, *keys):
    return [child for child in node if isinstance(child, list) and child[0] in keys]


def child(node, key):
    return next(iter(forms(node, key)), None)


def field(node, name):
    return next(prop for prop in forms(node, "property") if prop[1] == f'"{name}"')


def dump(node):
    return "(" + " ".join(dump(value) if isinstance(value, list) else value for value in node) + ")"


def point(node):
    return tuple(round(float(v), 3) for v in child(node, "at")[1:3])


def coord(x, y):
    return round(x, 3), round(y, 3)


def add(p, q):
    return coord(p[0] + q[0], p[1] + q[1])


def snap(value):
    return round(round(value / GRID) * GRID, 3)


def set_point(node, position):
    child(node, "at")[1:3] = map(str, position)


def move(node, dx, dy):
    for drawing in [node, *forms(node, "property", "pin")]:
        if child(drawing, "at"):
            set_point(drawing, add(point(drawing), (dx, dy)))


def font(node, size):
    child(child(child(node, "effects"), "font"), "size")[1:] = [str(size)] * 2


def pin_positions(symbol, library):
    origin = point(symbol)
    rotation = int(float(child(symbol, "at")[3]))
    unit = int(child(symbol, "unit")[1])
    style = child(symbol, "convert")
    style = int(style[1]) if style else 1
    mirror = child(symbol, "mirror")

    def transform(x, y):
        x = -x if mirror and mirror[1] == "y" else x
        y = -y if mirror and mirror[1] == "x" else y
        cos, sin = DIRECTIONS[rotation]
        return coord(x * cos - y * sin, x * sin + y * cos)

    for section in forms(library, "symbol"):
        _, section_unit, section_style = section[1].strip('"').rsplit("_", 2)
        if int(section_unit) not in (0, unit) or int(section_style) not in (0, style):
            continue
        for pin in forms(section, "pin"):
            x, y = point(pin)
            vx, vy = DIRECTIONS[int(float(child(pin, "at")[3]))]
            yield add(origin, transform(x, -y)), transform(-vx, -vy)


def arrange_reader(symbol, reference):
    x, y = point(symbol)
    if y == 50.8:  # matching components: two readable rows
        index = round((x - 119.38) / 10.16)
        return coord(snap(151.13 + 24.13 * (index % 8)), 52.07 + 39.37 * (index // 8))
    if y == 149.86:  # supply decoupling
        index = round((x - 119.38) / 10.16)
        return coord(snap(151.13 + 24.13 * (index % 7)), 153.67 + 38.1 * (index // 7))
    if reference.startswith("AE"):
        return 339.09, 91.44
    return x, y


def arrange_leds(symbol, reference):
    x, y = point(symbol)
    if y > LED_ROWS[-1]:  # ferrite beads and their co-located power flags
        number = int(reference.removeprefix("FB").removeprefix("#FLG"))
        index = number - (101 if reference.startswith("#FLG") else 1)
        return coord(x + 15.24 * index, 381)
    row = LED_ROWS.index(y)
    is_cap = reference.startswith("C")
    column = round((x - (48.26 if is_cap else 30.48)) / 48)
    return coord(41.91 + 68.58 * column + (17.78 if is_cap else 0),
                 59.69 + 38.1 * row + (16.51 if is_cap else 0))


def arrange_root(symbol, reference, master):
    x, y = point(symbol)
    if master and re.fullmatch(r"L[2-5]", reference):
        return coord(69.85 + (int(reference[1:]) - 2) * 40.64, 125.73)
    if not master:
        for group, start_x, pitch in ((("R6", "R7", "R8", "R9", "R10"), 71.12, 15.24),
                                     (("R11", "R12", "R13", "R14", "R4", "R5", "R15"), 71.12, 15.24),
                                     (("C9", "C10", "C11"), 160.02, 15.24)):
            if reference in group:
                return coord(start_x + pitch * group.index(reference), y)
    return x, y


def notes(root, edits, kind):
    entries = forms(root, "text")
    if kind == "reader":
        positions = [(20, 20), (140, 31), (140, 36), (140, 131), (20, 152), (276, 116)]
        entries.sort(key=lambda node: (
            next(i for i, prefix in enumerate(("NFC READER", "Antenna", "EMC", "Supply", "27.12", "AE:"))
                 if node[1].startswith(f'"{prefix}'))))
        for entry, position in zip(entries, positions):
            set_point(entry, position)
            edits[entry.start] = (entry.end, dump(entry))
        return
    if kind == "led":
        for entry in entries:
            y = point(entry)[1]
            if y == 15:
                set_point(entry, (20, 17.78))
                edits[entry.start] = (entry.end, dump(entry))
            elif y > 100:
                set_point(entry, (20, 398))
                wrap_note(entry, 160)
                child(child(entry, "effects"), "justify")[1:] = ["left", "top"]
                edits[entry.start] = (entry.end, dump(entry))
        return
    y = 37
    for entry in sorted(entries, key=lambda node: point(node)[1]):
        x_old, y_old = point(entry)
        if y_old < 20:
            set_point(entry, (20, 20))
        elif x_old == 330 and y_old == 38:
            pass
        else:
            lines = wrap_note(entry, 82)
            font(entry, 1.65)
            effects = child(entry, "effects")
            justify = child(effects, "justify")
            if justify is None:
                effects.append(["justify", "left", "top"])
            else:
                justify[1:] = ["left", "top"]
            set_point(entry, (577.85, y))
            y += 3.4 * lines + 6
        edits[entry.start] = (entry.end, dump(entry))


def wrap_note(entry, width):
    value = entry[1][1:-1].replace(r"\n", " ")
    lines = textwrap.wrap(value, width, break_long_words=False, break_on_hyphens=False)
    entry[1] = '"' + r"\n".join(lines) + '"'
    return len(lines)


def wire(label, start, end):
    key = child(label, "uuid")[1].strip('"')
    identifier = uuid.uuid5(uuid.UUID(key), "presentation wire")
    return (f'(wire (pts (xy {start[0]} {start[1]}) (xy {end[0]} {end[1]})) '
            f'(stroke (width 0) (type default)) (uuid "{identifier}"))')


def on_segment(position, start, end):
    x, y = position
    return (min(start[0], end[0]) <= x <= max(start[0], end[0])
            and min(start[1], end[1]) <= y <= max(start[1], end[1]))


def overlaps(start, end, other_start, other_end):
    return all(max(min(a, b), min(c, d)) <= min(max(a, b), max(c, d))
               for a, b, c, d in zip(start, end, other_start, other_end))


def clean_sheet(source, kind):
    root = parse(source)
    if forms(root, "wire", "junction", "bus", "bus_entry"):
        raise ValueError("Unexpected wired source; inspect the new routing before regenerating")
    libraries = {node[1]: node for node in forms(child(root, "lib_symbols"), "symbol")}
    master = any(field(symbol, "Reference")[2] == '"U10"' for symbol in forms(root, "symbol"))
    labels = defaultdict(list)
    for node in forms(root, "label", "global_label", "hierarchical_label", "no_connect"):
        labels[point(node)].append(node)
    dirs, occupied, edits, wires = {}, set(), {}, []
    for symbol in forms(root, "symbol"):
        old = point(symbol)
        ref = field(symbol, "Reference")[2].strip('"')
        target = arrange_reader(symbol, ref) if kind == "reader" else (
            arrange_leds(symbol, ref) if kind == "led" else arrange_root(symbol, ref, master))
        delta = coord(target[0] - old[0], target[1] - old[1])
        library = libraries[child(symbol, "lib_id")[1]]
        for pin, direction in pin_positions(symbol, library):
            new = add(pin, delta)
            occupied.add(new)
            for label in labels.get(pin, ()):
                if label.start not in dirs:
                    dirs[label.start] = (label, new, direction)
        if delta != (0, 0):
            move(symbol, *delta)
            edits[symbol.start] = (symbol.end, dump(symbol))
    notes(root, edits, kind)
    if kind != "reader":
        paper = child(root, "paper")
        paper[1:] = ['"User"', "740" if kind == "root" else "594", "420"]
        edits[paper.start] = (paper.end, dump(paper))

    labels_by_net = defaultdict(list)
    if kind == "led":
        for label, start, direction in dirs.values():
            if label[0] == "label" and re.fullmatch(r'"LD\d+"', label[1]):
                labels_by_net[label[1]].append((label, start, direction))
    direct = set()
    routed = []
    for endpoints in labels_by_net.values():
        if len(endpoints) != 2:
            continue
        first, second = sorted(endpoints, key=lambda candidate: candidate[1])
        label, start, direction = first
        other, end, reverse = second
        if start[1] != end[1] or direction != (1, 0) or reverse != (-1, 0):
            continue
        if any(on_segment(p, start, end) for p in occupied - {start, end}):
            continue
        routed.append((start, end))
        middle = (snap((start[0] + end[0]) / 2), start[1])
        set_point(label, middle)
        # A mid-wire label is an electrical tap; split the run at its anchor.
        wires.append(wire(label, start, middle))
        wires.append(wire(other, middle, end))
        direct.update((label.start, other.start))
        edits[other.start] = (other.end, "")
        child(label, "at")[3] = "0"
        child(child(label, "effects"), "justify")[1:] = ["bottom"]
        edits[label.start] = (label.end, dump(label))

    for label, start, direction in dirs.values():
        if label.start in direct:
            continue
        end = start
        if label[0] != "no_connect":
            font(label, 1.0)
            if all(snap(a) == a for a in start):
                proposed = add(start, tuple(2.54 * a for a in direction))
                if (not any(on_segment(p, start, proposed) for p in occupied - {start})
                        and not any(overlaps(start, proposed, *run) for run in routed)):
                    end = proposed
                    routed.append((start, end))
                    wires.append(wire(label, start, end))
        move(label, *coord(end[0] - point(label)[0], end[1] - point(label)[1]))
        edits[label.start] = (label.end, dump(label))

    if len(dirs) != sum(map(len, labels.values())):
        unknown = [node[1:2] for group in labels.values() for node in group if node.start not in dirs]
        raise ValueError(f"Unmapped schematic terminals: {unknown}")
    cursor = root.end - 1
    result = []
    for start, (end, replacement) in sorted(edits.items(), reverse=True):
        result.extend((source[end:cursor], replacement))
        cursor = start
    cleaned = source[:cursor] + "".join(reversed(result)) + "\n" + "\n".join(wires) + "\n)\n"
    return re.sub(r"[ \t]+$", "", cleaned, flags=re.MULTILINE)


def make_copies():
    for tile in TILES:
        name = f"Tile {tile}"
        original = PRODUCT / name
        destination = AESTHETIC / name
        destination.mkdir(parents=True, exist_ok=True)
        for filename in (f"{name}.kicad_pro", "sym-lib-table", "fp-lib-table"):
            shutil.copyfile(original / filename, destination / filename)
        pending = [f"{name}.kicad_sch"]
        while pending:
            filename = pending.pop()
            source = (original / filename).read_text(encoding="utf-8")
            root = parse(source)
            pending.extend(field(sheet, "Sheetfile")[2].strip('"') for sheet in forms(root, "sheet"))
            kind = "root" if filename.startswith("Tile ") else "led" if filename == "leds.kicad_sch" else "reader"
            try:
                cleaned = clean_sheet(source, kind)
            except ValueError as error:
                raise ValueError(f"{filename}: {error}") from error
            (destination / filename).write_text(cleaned, encoding="utf-8")


def electrical_data(root, scratch):
    netlist = scratch / "nets.xml"
    erc = scratch / "erc.json"
    for command in (("export", "netlist", "--format", "kicadxml", "-o", netlist),
                    ("erc", "--format", "json", "--severity-all", "-o", erc)):
        subprocess.run(("kicad-cli", "sch", *command, root), check=True, stdout=subprocess.DEVNULL)
    xml = ET.parse(netlist)
    pins = {(node.attrib["ref"], node.attrib["pin"]): net.attrib["name"]
            for net in xml.findall("./nets/net") for node in net.findall("node")}
    parts = {comp.attrib["ref"]: (comp.findtext("value"), comp.findtext("footprint"))
             for comp in xml.findall("./components/comp")}
    issues = Counter((sheet["uuid_path"], item["severity"], item["type"],
                      tuple(sorted(entry["uuid"] for entry in item["items"])))
                     for sheet in json.loads(erc.read_text())["sheets"] for item in sheet["violations"])
    return pins, parts, issues


def verify_copies():
    with tempfile.TemporaryDirectory(prefix="chess-schematic-check-") as tmp:
        for tile in TILES:
            relative = Path(f"Tile {tile}") / f"Tile {tile}.kicad_sch"
            before, after = [electrical_data(base / relative, Path(tmp)) for base in (PRODUCT, AESTHETIC)]
            for label, old, new in zip(("pin nets", "parts"), before, after):
                diff = [(key, old.get(key), new.get(key)) for key in sorted(old.keys() | new.keys())
                        if old.get(key) != new.get(key)]
                if diff:
                    raise ValueError(f"{tile}: different {label}: {diff[:10]}")
            if after[2] - before[2]:
                added = after[2] - before[2]
                by_type = Counter()
                for (_, severity, kind, _), count in added.items():
                    by_type[severity, kind] += count
                raise ValueError(f"{tile}: new ERC violations: {by_type}")
            print(f"{tile}: {len(after[0])} identical pin nets, {len(after[1])} identical parts; "
                  f"ERC {before[2].total()} → {after[2].total()} (no new violations)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="compare copied projects against production")
    args = parser.parse_args()
    (verify_copies if args.verify else make_copies)()
