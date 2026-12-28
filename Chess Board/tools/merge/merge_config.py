"""Join the four reader tiles (or two of them) into one KiCad project: one board, one hierarchical schematic.

    python merge_config.py "Whole Board"      (A1-D4 + E1-H4 + A5-D8 + E5-H8, 448 x 448 mm)
    python merge_config.py "Half South"       (A1-D4 + E1-H4, 448 x 224 mm)
    python merge_config.py "Half North"       (A5-D8 + E5-H8, 448 x 224 mm)

Written for the JLCPCB quote comparison (user, 2026-12-25: "try all configurations, join the gerbers and
schematics together for the whole board version"). The product tiles are only READ. Output goes to
PCBs/concepts/<config>/ : <config>.kicad_pro/.kicad_pcb/.kicad_sch (top sheet with one box per tile), the
tiles' root, reader and LEDs sheets (leds.kicad_sch -> leds_<tag>.kicad_sch), lib tables.

What is renamed so the tiles don't short each other:
  * reference designators get a per-tile offset (A1-D4 +0, E1-H4 +2000, E5-H8 +4000, A5-D8 +6000);
  * nets of a tile's own sheets get the tile's box name in front (/E1H4/E4/RFO1), as KiCad names them;
  * global nets that appear on more than one tile get _<tag> on the end (SCLK -> SCLK_E1H4), except the
    ones the link post joins on the real board: GND, +5V, LINK_CS/MISO/MOSI/RDCS/SCLK.
The tiles' circuits are otherwise copied unchanged (link pads, regulators, buffers and all): this is the
joined-as-is version, not a redesign of the link into copper.
Pours: zone fills are dropped here; run refill.py (KiCad's Python) afterwards.
"""
import sys, os, re, json, uuid, shutil, copy
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sx
from sx import Q

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
PRODUCT = os.path.join(ROOT, "PCBs", "product")
CONCEPTS = os.path.join(ROOT, "PCBs", "concepts")
# name: (column, row, reference offset, tag)  -- column/row in the assembled board
TILES = {"A5-D8": (0, 0, 6000, "A5D8"), "E5-H8": (1, 0, 4000, "E5H8"),
         "A1-D4": (0, 1, 0, "A1D4"), "E1-H4": (1, 1, 2000, "E1H4")}
CONFIGS = {"Whole Board": ["A1-D4", "E1-H4", "A5-D8", "E5-H8"],
           "Half South": ["A1-D4", "E1-H4"],
           "Half North": ["A5-D8", "E5-H8"]}
SHARED = {"GND", "+5V", "LINK_CS", "LINK_MISO", "LINK_MOSI", "LINK_RDCS", "LINK_SCLK"}
TILE_MM = 224.0
NS = uuid.UUID("c1d5b0a2-7a41-4c2e-9d8e-5b7f3a6e1c00")

def uu(*parts):
    return str(uuid.uuid5(NS, ":".join(parts)))

def fmt(v):
    s = ("%.6f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s

REF = re.compile(r'^(#?[A-Za-z]+)(\d+)$')
def rr(ref, off):
    m = REF.match(ref)
    if not m:
        return ref
    return m.group(1) + str(int(m.group(2)) + off)

AUTO = re.compile(r'^((?:unconnected|Net)-\()(#?[A-Za-z]+\d+)(-.*)$')

def tile_dir(t):
    return os.path.join(PRODUCT, f"Tile {t}")

def read(path):
    return open(path, encoding="utf-8").read()

def sch_files(t):
    d = tile_dir(t)
    return sorted(f for f in os.listdir(d) if f.endswith(".kicad_sch") and ".before-" not in f
                  and not f.startswith(("~", "_autosave")))

def global_names(t):
    """global label texts and power-symbol values of a tile's sheets"""
    out = set()
    for f in sch_files(t):
        d = sx.parse(read(os.path.join(tile_dir(t), f)))
        stack = [d]
        while stack:
            n = stack.pop()
            for c in n:
                if isinstance(c, list):
                    if c and c[0] == "global_label":
                        out.add(str(c[1]))
                    if c and c[0] == "symbol":
                        lid = sx.find1(c, "lib_id")
                        if lid and str(lid[1]).startswith("power:") and str(lid[1]) != "power:PWR_FLAG":
                            for p in sx.find(c, "property"):
                                if p[1] == "Value":
                                    out.add(str(p[2]))
                    if c and c[0] not in ("lib_symbols",):
                        stack.append(c)
    return out

def board_nets(d):
    return {n[1]: str(n[2]) for n in d if isinstance(n, list) and n[0] == "net"}

def collisions(parsed):
    """names that need a per-tile suffix: in more than one tile's boards or global labels, not shared"""
    seen = {}
    for t in TILES:
        names = {n for n in board_nets(parsed[t]).values() if n and not n.startswith("/") and not AUTO.match(n)}
        names |= {n for n in global_names(t) if not n.startswith("#")}
        for n in names:
            seen.setdefault(n, set()).add(t)
    return {n for n, ts in seen.items() if len(ts) > 1 and n not in SHARED}

class Plan:
    def __init__(self, parsed):
        self.collide = collisions(parsed)

    def net(self, name, t):
        _, _, off, tag = TILES[t]
        if name == "":
            return ""
        if name.startswith("/"):
            return "/" + tag + name
        m = AUTO.match(name)
        if m:
            return m.group(1) + rr(m.group(2), off) + m.group(3)
        if name in self.collide:
            return f"{name}_{tag}"
        return name

# ---------------------------------------------------------------------------------------------- board
POSITION_HEADS = {"at", "start", "end", "mid", "center", "xy"}

def shift(node, dx, dy):
    for c in node:
        if isinstance(c, list):
            if c and c[0] in POSITION_HEADS and len(c) >= 3:
                c[1] = fmt(float(c[1]) + dx)
                c[2] = fmt(float(c[2]) + dy)
            else:
                shift(c, dx, dy)

def merge_board(config, tiles, plan, roots, S):
    parsed = {t: sx.parse(read(os.path.join(tile_dir(t), f"Tile {t}.kicad_pcb"))) for t in tiles}
    cols = sorted({TILES[t][0] for t in tiles}); rows = sorted({TILES[t][1] for t in tiles})
    first = parsed[tiles[0]]
    keep_heads = ("version", "generator", "generator_version", "general", "layers", "setup")
    out = [node for node in first if isinstance(node, list) and node[0] in keep_heads]
    out.insert(0, "kicad_pcb")
    out.insert(len(out) - 0, [])  # placeholder, replaced below
    out.pop()
    # paper
    idx = [i for i, n in enumerate(out) if isinstance(n, list) and n[0] == "general"][0]
    out.insert(idx + 1, ["paper", Q("A0")])
    netid, nets = {"": 0}, [["net", "0", Q("")]]
    items = []
    stats = {}
    for t in tiles:
        d = parsed[t]
        col, row, off, tag = TILES[t]
        dx = TILE_MM * (cols.index(col)); dy = TILE_MM * (rows.index(row))
        old = {n[1]: str(n[2]) for n in d if isinstance(n, list) and n[0] == "net"}
        def newnet(oid):
            name = plan.net(old[oid], t)
            if name not in netid:
                netid[name] = len(netid)
                nets.append(["net", str(netid[name]), Q(name)])
            return netid[name], name
        oldroot, prefix = roots[t]["old"], roots[t]["prefix"]
        cnt = 0
        for n in d:
            if not isinstance(n, list):
                continue
            h = n[0]
            if h in ("version", "generator", "generator_version", "general", "paper", "layers", "setup", "net", "embedded_fonts"):
                continue
            n = copy.deepcopy(n)
            # uuids
            def fix_uuid(node):
                for i, c in enumerate(node):
                    if isinstance(c, list):
                        if c and c[0] == "uuid" and len(c) == 2:
                            c[1] = Q(uu(tag, str(c[1])))
                        else:
                            fix_uuid(c)
            fix_uuid(n)
            if h == "footprint":
                for c in n:
                    if isinstance(c, list) and c[0] == "at":
                        c[1] = fmt(float(c[1]) + dx); c[2] = fmt(float(c[2]) + dy)
                    elif isinstance(c, list) and c[0] == "zone":
                        # a footprint's own zones (U10's antenna keep-out) are stored in board coordinates,
                        # unlike its pads and graphics, so they have to be moved as well
                        shift(c, dx, dy)
                        c[:] = [z for z in c if not (isinstance(z, list) and z[0] == "filled_polygon")]
                    elif isinstance(c, list) and c[0] == "property" and c[1] == "Reference":
                        c[2] = Q(rr(str(c[2]), off))
                    elif isinstance(c, list) and c[0] == "path":
                        c[1] = Q("/" + S[t] + str(c[1]))      # board paths leave out the root sheet's uuid
                    elif isinstance(c, list) and c[0] == "sheetname":
                        s = str(c[1]); c[1] = Q("/" + tag + (s if s.startswith("/") else "/" + s))
                    elif isinstance(c, list) and c[0] == "sheetfile":
                        if str(c[1]) == "leds.kicad_sch":
                            c[1] = Q(f"leds_{tag}.kicad_sch")
                    elif isinstance(c, list) and c[0] == "pad":
                        for pn in c:
                            if isinstance(pn, list) and pn[0] == "net":
                                if len(pn) == 3:
                                    i2, nm = newnet(pn[1]); pn[1] = str(i2); pn[2] = Q(nm)
            else:
                shift(n, dx, dy)
                if h == "zone":
                    n[:] = [c for c in n if not (isinstance(c, list) and c[0] == "filled_polygon")]
                for c in n:
                    if isinstance(c, list) and c[0] == "net" and len(c) == 2:
                        i2, nm = newnet(c[1]); c[1] = str(i2)
                    elif isinstance(c, list) and c[0] == "net_name":
                        c[1] = Q(plan.net(str(c[1]), t))
            if h == "footprint":
                # the footprint's own net table is in its pads (handled above); nothing else to do
                pass
            items.append((h, n))
            cnt += 1
        stats[t] = cnt
    # drop the Edge.Cuts that now lie inside the board
    sx_ = [20 + TILE_MM * k for k in range(1, len(cols))]
    sy_ = [20 + TILE_MM * k for k in range(1, len(rows))]
    kept, removed = [], 0
    for h, n in items:
        if h == "gr_line" and any(isinstance(c, list) and c[0] == "layer" and c[1] == "Edge.Cuts" for c in n):
            s = [float(v) for v in sx.find1(n, "start")[1:3]]; e = [float(v) for v in sx.find1(n, "end")[1:3]]
            if any(abs(s[0] - x) < 1e-3 and abs(e[0] - x) < 1e-3 for x in sx_) or \
               any(abs(s[1] - y) < 1e-3 and abs(e[1] - y) < 1e-3 for y in sy_):
                removed += 1
                continue
        kept.append((h, n))
    # assemble in KiCad's order: header, nets, footprints, then the rest
    out = out + nets + [n for h, n in kept if h == "footprint"] + [n for h, n in kept if h != "footprint"]
    out.append(["embedded_fonts", "no"])
    return out, stats, removed, len(netid)

# ---------------------------------------------------------------------------------------------- schematic
def sch_root_uuid(d):
    return str(sx.find1(d, "uuid")[1])

def merge_sch(config, tiles, plan, outdir, R, S):
    roots = {}
    names = []
    for ti, t in enumerate(tiles):
        _, _, off, tag = TILES[t]
        d0 = sx.parse(read(os.path.join(tile_dir(t), f"Tile {t}.kicad_sch")))
        oldroot = sch_root_uuid(d0)
        prefix = f"/{R}/{S[t]}"
        for f in sch_files(t):
            d = sx.parse(read(os.path.join(tile_dir(t), f)))
            sel = f
            if f == "leds.kicad_sch":
                sel = f"leds_{tag}.kicad_sch"
            def walk(node):
                for i, c in enumerate(node):
                    if not isinstance(c, list) or not c:
                        continue
                    h = c[0]
                    if h == "global_label":
                        nm = str(c[1])
                        if nm in plan.collide:
                            c[1] = Q(f"{nm}_{tag}")
                    elif h == "symbol" and sx.find1(c, "lib_id") is not None:
                        lid = str(sx.find1(c, "lib_id")[1])
                        for p in sx.find(c, "property"):
                            if p[1] == "Reference":
                                p[2] = Q(rr(str(p[2]), off))
                            elif p[1] == "Value" and lid.startswith("power:") and lid != "power:PWR_FLAG" and str(p[2]) in plan.collide:
                                p[2] = Q(f"{p[2]}_{tag}")
                        walk(c)
                    elif h == "reference" and len(c) == 2:
                        c[1] = Q(rr(str(c[1]), off))
                    elif h == "project":
                        c[1] = Q(config)
                        walk(c)
                    elif h == "path" and len(c) >= 2 and isinstance(c[1], str) and str(c[1]).startswith("/" + oldroot):
                        c[1] = Q(prefix + str(c[1])[len("/" + oldroot):])
                        walk(c)
                    elif h == "page" and len(c) == 2:
                        c[1] = Q(str(int(str(c[1])) + 100 * ti))
                    elif h == "sheet_instances":
                        node[i] = ["__drop__"]
                    elif h == "property" and len(c) >= 3 and c[1] == "Sheetfile" and str(c[2]) == "leds.kicad_sch":
                        c[2] = Q(f"leds_{tag}.kicad_sch")
                    elif h in ("lib_symbols",):
                        pass
                    else:
                        walk(c)
            walk(d)
            d[:] = [c for c in d if not (isinstance(c, list) and c and c[0] == "__drop__")]
            if f == f"Tile {t}.kicad_sch":
                # the tile root is now a sub-sheet
                pass
            open(os.path.join(outdir, sel), "w", encoding="utf-8", newline="\n").write(sx.to_text(d))
            names.append(sel)
        roots[t] = {"old": oldroot, "prefix": prefix}
    return roots, names

def top_sheet(config, tiles, R, S, outdir):
    boxes = []
    for i, t in enumerate(tiles):
        _, _, off, tag = TILES[t]
        x, y = 30 + 70 * (i % 2), 40 + 40 * (i // 2)
        boxes.append(["sheet", ["at", fmt(x), fmt(y)], ["size", "50", "20"], ["exclude_from_sim", "no"], ["in_bom", "yes"],
                      ["on_board", "yes"], ["dnp", "no"], ["fields_autoplaced", "yes"],
                      ["stroke", ["width", "0.1524"], ["type", "solid"]], ["fill", ["color", "0", "0", "0", "0.0"]],
                      ["uuid", Q(S[t])],
                      ["property", Q("Sheetname"), Q(tag), ["at", fmt(x), fmt(y - 0.7), "0"],
                       ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "bottom"]]],
                      ["property", Q("Sheetfile"), Q(f"Tile {t}.kicad_sch"), ["at", fmt(x), fmt(y + 20.6), "0"],
                       ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "top"]]],
                      ["instances", ["project", Q(config), ["path", Q("/" + R), ["page", Q(str(2 + 100 * i))]]]]])
    top = ["kicad_sch", ["version", "20250114"], ["generator", Q("merge_config")], ["generator_version", Q("9.0")],
           ["uuid", Q(R)], ["paper", Q("A3")],
           ["title_block", ["title", Q(f"{config}: " + " + ".join(f"Tile {t}" for t in tiles))], ["rev", Q("A")],
            ["company", Q("Chess Board")],
            ["comment", "1", Q("The tiles' own sheets, joined as they are: tile nets carry the tile's box name or _<tag>; "
                               "GND, +5V and LINK_* are shared (the link post's job on the real board).")]],
           ["lib_symbols"]] + boxes + [["embedded_fonts", "no"]]
    open(os.path.join(outdir, f"{config}.kicad_sch"), "w", encoding="utf-8", newline="\n").write(sx.to_text(top))

def main(config):
    tiles = CONFIGS[config]
    parsed = {t: sx.parse(read(os.path.join(tile_dir(t), f"Tile {t}.kicad_pcb"))) for t in TILES}
    plan = Plan(parsed)
    outdir = os.path.join(CONCEPTS, config)
    if os.path.isdir(outdir):
        shutil.rmtree(outdir)
    os.makedirs(outdir)
    R = uu(config, "root")
    S = {t: uu(config, "sheet", t) for t in tiles}
    roots, names = merge_sch(config, tiles, plan, outdir, R, S)
    top_sheet(config, tiles, R, S, outdir)
    board, stats, removed, nnets = merge_board(config, tiles, plan, roots, S)
    open(os.path.join(outdir, f"{config}.kicad_pcb"), "w", encoding="utf-8", newline="\n").write(sx.to_text(board))
    # project files
    for lib in ("fp-lib-table", "sym-lib-table"):
        shutil.copy(os.path.join(tile_dir("A1-D4"), lib), os.path.join(outdir, lib))
    pro = json.load(open(os.path.join(tile_dir("A1-D4"), "Tile A1-D4.kicad_pro"), encoding="utf-8"))
    pro["meta"]["filename"] = f"{config}.kicad_pro"
    pro["sheets"] = [[R, "Root"]] + [[S[t], TILES[t][3]] for t in tiles]
    json.dump(pro, open(os.path.join(outdir, f"{config}.kicad_pro"), "w", encoding="utf-8", newline="\n"), indent=2)
    json.dump({"config": config, "tiles": tiles, "root_uuid": R, "sheet_uuids": S, "collide": sorted(plan.collide),
               "shared": sorted(SHARED), "ref_offsets": {t: TILES[t][2] for t in tiles}, "tags": {t: TILES[t][3] for t in tiles}},
              open(os.path.join(outdir, "merge-info.json"), "w", encoding="utf-8"), indent=1)
    print(f"{config}: {len(names)} sheets, board items {stats}, Edge.Cuts lines removed {removed}, nets {nnets}, "
          f"renamed global nets {len(plan.collide)} -> {outdir}")

if __name__ == "__main__":
    main(sys.argv[1])
