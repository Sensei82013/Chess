"""Write a tile's LED sheet (leds.kicad_sch) and link it from the tile's root sheet. Plain Python.

    python make_led_sch.py <tile folder> <tile> [--at x,y]

The sheet holds the chained SK6812SIDE-A LEDs and their 100 nF caps from
tile_netlist.led_parts (same style as the reader sheets: every pin labelled, no
wires; '=' nets are global labels, the chain links LD01.. are local). Symbol and
sheet UUIDs come from tile_netlist, so place_leds.py's footprints are linked.
The root sheet (the user's, on A1-D4) only gets the sheet block if it has none;
nothing else in it is touched (its gate parts come from sync_root_sheet.py).
leds.kicad_sch is generated: it is rewritten unless KiCad has saved it since
(generator field changed), which needs --force.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_symlib
import paths
import tile_netlist as T

pdir, tile = sys.argv[1], sys.argv[2]
FORCE = "--force" in sys.argv
at = tuple(float(v) for v in sys.argv[sys.argv.index("--at") + 1].split(",")) if "--at" in sys.argv else (440.0, 185.0)
c, r = next((cc, rr) for n, cc, rr in T.TILES if n == tile)
SYMLIB = paths.SYMLIB
GEN = "make_led_sch"
FONT = "(effects (font (size 1.27 1.27))"
SHEET = T.LED_SHEET
name = f"Tile {tile}"
uid = lambda *k: T.uid(tile, *k)
snap = lambda v: round(round(v / 2.54) * 2.54, 2)


def label(net, x, y, pin_angle, key, is_global):
    ang = {0: 180, 180: 0, 90: 270, 270: 90}[pin_angle]
    just = "left" if ang in (0, 90) else "right"
    if is_global:
        return (f'(global_label "{net}" (shape passive) (at {x} {y} {ang}) {FONT} (justify {just})) '
                f'(uuid "{uid("gl", key)}") (property "Intersheetrefs" "${{INTERSHEET_REFS}}" '
                f'(at {x} {y} 0) {FONT} (hide yes))))\n')
    return (f'(label "{net}" (at {x} {y} {ang}) {FONT} (justify {just} bottom)) '
            f'(uuid "{uid("l", key)}"))\n')


def text(s, x, y, size=2.0):
    return (f'(text "{s}" (exclude_from_sim no) (at {x} {y} 0) '
            f'(effects (font (size {size} {size})) (justify left bottom)) (uuid "{uid("t", s, str(x), str(y))}"))\n')


inst = T.inst_path(tile, SHEET)
body, libs = "", set()
for p in T.led_parts(c, r):
    ref = p["ref"]
    _, pins = kicad_symlib.load(p["sym"], SYMLIB)
    libs.add(p["sym"])
    x, y = snap(p["at"][0]), snap(p["at"][1])
    top = max(py for _, py, _, _ in pins.values())
    two_pin = len(pins) == 2 and top > 3
    rx, ry = (x + 2.54, y - 1.27) if two_pin else (x - 5.08, round(y - top - 1.27, 2))
    vx, vy = (x + 2.54, y + 1.27) if two_pin else (x + 1.27, round(y - top - 1.27, 2))
    pin_uuids = "".join(f'(pin "{n}" (uuid "{uid("p", inst, ref, n)}")) ' for n in pins)
    body += (f'(symbol (lib_id "{p["sym"]}") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) '
             f'(on_board yes) (dnp no) (uuid "{T.symbol_uuid(tile, SHEET, ref)}")\n'
             f' (property "Reference" "{ref}" (at {rx} {ry} 0) {FONT} (justify left)))\n'
             f' (property "Value" "{p["val"]}" (at {vx} {vy} 0) {FONT} (justify left)))\n'
             f' (property "Footprint" "ChessBoard:{p["fp"]}" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Datasheet" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Description" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
             + (f' (property "LCSC" "{p["lcsc"]}" (at {x} {y} 0) {FONT} (hide yes)))\n' if p.get("lcsc") else "")
             + f' {pin_uuids}\n'
             f' (instances (project "{name}" (path "{inst}" (reference "{ref}") (unit 1)))))\n')
    for num, (px, py, ang, _) in pins.items():
        ex, ey = round(x + px, 2), round(y - py, 2)
        net = p["pins"].get(num)
        if net is None:
            body += f'(no_connect (at {ex} {ey}) (uuid "{uid("nc", inst, ref, num)}"))\n'
        else:
            body += label(net.lstrip("="), ex, ey, ang, f"{inst}/{ref}/{num}", net.startswith("="))

# a PWR_FLAG on each bead-fed 5 V net (only a bead's passive pin drives it)
for k, (ref_b, (_, bnet)) in enumerate(sorted(T.LED_BEADS.get(tile, {}).items())):
    libs.add("power:PWR_FLAG")
    x, y = snap(30 + 48 * k), snap(45 + 30 * 10)
    ref = f"#FLG1{k + 1:02d}"
    body += (f'(symbol (lib_id "power:PWR_FLAG") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) '
             f'(on_board yes) (dnp no) (uuid "{uid("s", inst, ref)}")\n'
             f' (property "Reference" "{ref}" (at {x} {y - 1.9} 0) {FONT} (hide yes)))\n'
             f' (property "Value" "PWR_FLAG" (at {x} {y - 3.8} 0) {FONT}))\n'
             f' (property "Footprint" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Datasheet" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Description" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (pin "1" (uuid "{uid("p", inst, ref, "1")}"))\n'
             f' (instances (project "{name}" (path "{inst}" (reference "{ref}") (unit 1)))))\n')
    body += label(bnet.lstrip("="), x, y, 90, f"{inst}/{ref}", bnet.startswith("="))
chain = T.led_chain(c, r)
body += text(f"LEDS  -  TILE {tile}  -  {len(chain)} x SK6812SIDE-A, one chain", 20, 15, 3)
body += text("Chain order (data flows D-in -> D-out): " + ", ".join(
    f"{i + 1} {s}{T.LED_CORNER_NAME[k]}" for i, (n, s, k) in enumerate(chain[:21])) + ",", 20, 21, 1.5)
body += text(", ".join(f"{i + 22} {s}{T.LED_CORNER_NAME[k]}" for i, (n, s, k) in enumerate(chain[21:42])) + ",", 20, 25, 1.5)
body += text(", ".join(f"{i + 43} {s}{T.LED_CORNER_NAME[k]}" for i, (n, s, k) in enumerate(chain[42:])), 20, 29, 1.5)
body += text("LED_DIN comes from U7 (74AHCT1G08) on the root sheet through R16: MOSI passes only while LED_EN (U3 GPB1) is high and the expander is not selected (U8). 100 nF at every LED.", 20, 33, 1.5)
if T.LED_BEADS.get(tile):
    body += text("5 V by band (the pour's teeth between rows of coil slots): " + ", ".join(
        f"band {b_}: {n_.lstrip('=')}" for b_, n_ in sorted(T.LED_5V.get(tile, {}).items())) + ". A 5 V run never crosses a slot line west of a coil "
        "(it would ring the coils east of it at 13.56 MHz); where a band can only be fed across one, a ferrite bead sits in the crossing: "
        + ", ".join(f"{r_} {a_.lstrip('=')} -> {b_.lstrip('=')}" for r_, (a_, b_) in sorted(T.LED_BEADS[tile].items())) + " (Murata BLM18KG601SN1D).", 20, 41, 1.5)
body += text("The corner at the board centre has no LED (J3's pads sit where its slots would go). Generated by tools/make_led_sch.py from tile_netlist.led_parts.", 20, 37, 1.5)

libtxt = "".join("\t" + kicad_symlib.load(i, SYMLIB)[0] + "\n" for i in sorted(libs))
out = (f'(kicad_sch (version 20250114) (generator "{GEN}") (generator_version "9.0")\n'
       f'(uuid "{uid("page", SHEET)}") (paper "A3")\n'
       f'(title_block (title "Tile {tile}: LEDs") (rev "A") (company "Chess Board"))\n'
       f'(lib_symbols\n{libtxt})\n{body}(embedded_fonts no))\n')
path = os.path.join(pdir, "leds.kicad_sch")
if os.path.exists(path) and not FORCE:
    head = open(path, encoding="utf-8").read(300)
    if f'(generator "{GEN}")' not in head:
        sys.exit("leds.kicad_sch was saved in KiCad since; use --force")
open(path, "w", encoding="utf-8", newline="\n").write(out)
print("wrote", path, len(chain), "LEDs")

# ---- the root's sheet block
root = os.path.join(pdir, name + ".kicad_sch")
s = open(root, encoding="utf-8", newline="").read()
su = T.sheet_uuid(tile, SHEET)
if su in s:
    print("root already has the LEDs sheet")
else:
    pages = [int(p) for p in re.findall(r'\(page "(\d+)"\)', s)]
    page = max(pages) + 1 if pages else 18
    x, y = at
    blk = (f'(sheet (at {x} {y}) (size 40 20) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
           f'(stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0)) (uuid "{su}")\n'
           f' (property "Sheetname" "{SHEET}" (at {x} {y - 0.7} 0) {FONT} (justify left bottom)))\n'
           f' (property "Sheetfile" "leds.kicad_sch" (at {x} {y + 20.6} 0) {FONT} (justify left top)))\n'
           f' (instances (project "{name}" (path "/{T.root_uuid(tile)}" (page "{page}")))))\n')
    k = s.rindex("(sheet_instances")
    s = s[:k] + blk + s[k:]
    open(root, "w", encoding="utf-8", newline="").write(s)
    print(f"root: LEDs sheet block added at ({x}, {y}), page {page}")
