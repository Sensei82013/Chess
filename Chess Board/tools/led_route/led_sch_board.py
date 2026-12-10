"""led_sch_board.py board.kicad_pcb <tile> <tile folder> [--at x,y] [--force] : write a tile's LED sheet
(leds.kicad_sch) from its routed board, and link it from the tile's root sheet.

For tiles whose LEDs were copied from A1-D4 by script (E1-H4, E5-H8, A5-D8, 2026-12-05): the board, not
tile_netlist, is the truth for which corners have an LED, the chain order and the bead-fed 5 V nets, so
every pin label here is the net of the board pad it belongs to. Layout and style as make_led_sch.py
(LEDs in chain order, 8 a row, cap beside each; beads FB<n> in a row underneath with a PWR_FLAG on each
fed net). Symbol UUIDs are tile_netlist's, so the board footprints (placed with T.fp_path) stay linked.
leds.kicad_sch is rewritten only while it is still generated (generator field), unless --force.
"""
import os, re, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import kicad_symlib, paths
import tile_netlist as T

bfile, tile, pdir = sys.argv[1], sys.argv[2], sys.argv[3]
FORCE = "--force" in sys.argv
at = tuple(float(v) for v in sys.argv[sys.argv.index("--at") + 1].split(",")) if "--at" in sys.argv else (440.0, 185.0)
c, r = next((cc, rr) for n, cc, rr in T.TILES if n == tile)
SHEET, GEN, FONT = T.LED_SHEET, "led_sch_board", "(effects (font (size 1.27 1.27))"
name = f"Tile {tile}"
uid = lambda *k: T.uid(tile, *k)
snap = lambda v: round(round(v / 2.54) * 2.54, 2)
inst = T.inst_path(tile, SHEET)
LOC = "/" + SHEET + "/"

b = pcbnew.LoadBoard(bfile)
fps = {f.GetReference(): f for f in b.GetFootprints()}
pnet = lambda ref: {p.GetNumber(): p.GetNetname() for p in fps[ref].Pads()}
leds = sorted(r_ for r_ in fps if re.fullmatch(r"D\d+0\d", r_))
beads = sorted((r_ for r_ in fps if re.fullmatch(r"FB\d+", r_)), key=lambda s: int(s[2:]))
# chain from LED_DIN through DIN (1) -> DOUT (3)
by_din = {pnet(r_)["1"]: r_ for r_ in leds}
chain, net = [], "LED_DIN"
while net in by_din:
    chain.append(by_din[net]); net = pnet(by_din[net])["3"]
assert len(chain) == len(leds), f"chain reaches {len(chain)} of {len(leds)} LEDs"
tpl = {p["sym"]: p for p in T.led_parts(c, r)}
LEDP, CAPP = tpl["ChessBoard:SK6812SIDE-A"], tpl["Device:C"]
sqname = {n: s for n, s, _, _ in T.tile_squares(c, r)}
where = lambda ref: f"{sqname[int(ref[1:-2])]}{T.LED_CORNER_NAME[int(ref[-1])]}"


def label(net, x, y, pin_angle, key):
    ang = {0: 180, 180: 0, 90: 270, 270: 90}[pin_angle]
    just = "left" if ang in (0, 90) else "right"
    if net.startswith(LOC):
        return (f'(label "{net[len(LOC):]}" (at {x} {y} {ang}) {FONT} (justify {just} bottom)) '
                f'(uuid "{uid("l", key)}"))\n')
    return (f'(global_label "{net}" (shape passive) (at {x} {y} {ang}) {FONT} (justify {just})) '
            f'(uuid "{uid("gl", key)}") (property "Intersheetrefs" "${{INTERSHEET_REFS}}" '
            f'(at {x} {y} 0) {FONT} (hide yes))))\n')


def symbol(sym, ref, val, fp, lcsc, x, y, rot, pins, ref_at, val_at, val_hide=False):
    pin_uuids = "".join(f'(pin "{n}" (uuid "{uid("p", inst, ref, n)}")) ' for n in pins)
    return (f'(symbol (lib_id "{sym}") (at {x} {y} {rot}) (unit 1) (exclude_from_sim no) (in_bom yes) '
            f'(on_board yes) (dnp no) (uuid "{T.symbol_uuid(tile, SHEET, ref)}")\n'
            f' (property "Reference" "{ref}" (at {ref_at[0]} {ref_at[1]} 0) {FONT}{" (justify left)" if rot == 0 else ""}))\n'
            f' (property "Value" "{val}" (at {val_at[0]} {val_at[1]} 0) {FONT}{" (justify left)" if rot == 0 else ""}{" (hide yes)" if val_hide else ""}))\n'
            f' (property "Footprint" "ChessBoard:{fp}" (at {x} {y} 0) {FONT} (hide yes)))\n'
            f' (property "Datasheet" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
            f' (property "Description" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
            + (f' (property "LCSC" "{lcsc}" (at {x} {y} 0) {FONT} (hide yes)))\n' if lcsc else "")
            + f' {pin_uuids}\n'
            f' (instances (project "{name}" (path "{inst}" (reference "{ref}") (unit 1)))))\n')


def text(s, x, y, size=1.5):
    return (f'(text "{s}" (exclude_from_sim no) (at {x} {y} 0) '
            f'(effects (font (size {size} {size})) (justify left bottom)) (uuid "{uid("t", s, str(x), str(y))}"))\n')


body, libs = "", {LEDP["sym"], CAPP["sym"]}
for i, ref in enumerate(chain):
    cref = "C" + ref[1:-2] + "4" + ref[-1]
    col, row = i % 8, i // 8
    for sref, part, x0 in ((ref, LEDP, 30 + 48 * col), (cref, CAPP, 30 + 48 * col + 17.78)):
        _, pins = kicad_symlib.load(part["sym"], paths.SYMLIB)
        x, y = snap(x0), snap(45 + 30 * row)
        top = max(py for _, py, _, _ in pins.values())
        two_pin = len(pins) == 2 and top > 3
        ra, va = (((x + 2.54, y - 1.27), (x + 2.54, y + 1.27)) if two_pin
                  else ((x - 5.08, round(y - top - 1.27, 2)), (x + 1.27, round(y - top - 1.27, 2))))
        body += symbol(part["sym"], sref, part["val"], part["fp"], part.get("lcsc"), x, y, 0, pins, ra, va)
        nets = pnet(sref)
        for num, (px, py, ang, _) in pins.items():
            ex, ey = round(x + px, 2), round(y - py, 2)
            n_ = nets.get(num, "")
            if not n_ or n_.startswith("unconnected-"):
                body += f'(no_connect (at {ex} {ey}) (uuid "{uid("nc", inst, sref, num)}"))\n'
            else:
                body += label(n_, ex, ey, ang, f"{inst}/{sref}/{num}")
# beads in a row under the LEDs, pin 1 on the feeding side, a PWR_FLAG on each fed net
y = snap(270.5)
if beads:
    libs |= {T.BEAD[0], "power:PWR_FLAG"}
for k, ref in enumerate(beads):
    x = snap(40.64 + 30.48 * k); nets = pnet(ref)
    body += symbol(T.BEAD[0], ref, T.BEAD[2], T.BEAD[1], T.BEAD[3], x, y, 90, ("1", "2"), (x, y - 3.81), (x, y + 3.81), True)
    for num, ex, ang in (("1", round(x - 3.81, 2), 180), ("2", round(x + 3.81, 2), 0)):
        just = "left" if ang == 0 else "right"
        body += (f'(global_label "{nets[num]}" (shape passive) (at {ex} {y} {ang}) {FONT} (justify {just})) '
                 f'(uuid "{uid("gl", f"{inst}/{ref}/{num}")}") (property "Intersheetrefs" "${{INTERSHEET_REFS}}" '
                 f'(at {ex} {y} 0) {FONT} (hide yes))))\n')
    fl, fx = f"#FLG1{int(ref[2:]):02d}", round(x + 3.81, 2)
    body += (f'(symbol (lib_id "power:PWR_FLAG") (at {fx} {y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) '
             f'(on_board yes) (dnp no) (uuid "{uid("s", inst, fl)}")\n'
             f' (property "Reference" "{fl}" (at {fx} {y - 1.9} 0) {FONT} (hide yes)))\n'
             f' (property "Value" "PWR_FLAG" (at {fx} {y - 3.8} 0) {FONT} (hide yes)))\n'
             f' (property "Footprint" "" (at {fx} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Datasheet" "" (at {fx} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Description" "" (at {fx} {y} 0) {FONT} (hide yes)))\n'
             f' (pin "1" (uuid "{uid("p", inst, fl, "1")}"))\n'
             f' (instances (project "{name}" (path "{inst}" (reference "{fl}") (unit 1)))))\n')
body += text(f"LEDS  -  TILE {tile}  -  {len(chain)} x SK6812SIDE-A, one chain", 20, 15, 3)
for j, (a_, z_) in enumerate(((0, 21), (21, 42), (42, len(chain)))):
    s_ = ", ".join(f"{i + 1} {where(ref)}" for i, ref in enumerate(chain) if a_ <= i < z_)
    body += text(("Chain order (data flows D-in -> D-out): " if j == 0 else "") + s_ + ("," if j < 2 else ""), 20, 21 + 4 * j)
body += text("LED_DIN comes from U7 (74AHCT1G08) on the root sheet through R16: MOSI passes only while LED_EN (U3 GPB1) is high "
             "and the expander is not selected (U8). 100 nF at every LED.", 20, 33)
body += text("The corner at the board centre has no LED (J3's pads sit where its slits would go). LEDs, slits, routing and beads "
             "copied from A1-D4; written from the board by tools/led_route/led_sch_board.py.", 20, 37)
if beads:
    body += text(f"Ferrite beads {beads[0]}-{beads[-1]} (Murata BLM18KG601SN1D, 600R at 100 MHz, 1.3 A, bottom side): one in every "
                 "LED 5 V run that crosses a pour slot line west of a coil, centred on the slot line, so the 100 nF caps on both "
                 "sides can't close a ring round the coils at 13.56 MHz. Pin 1 on the feeding side; each fed run is its own net "
                 "5V_FB<n>.", 20, snap(279))

libtxt = "".join("\t" + kicad_symlib.load(i, paths.SYMLIB)[0] + "\n" for i in sorted(libs))
out = (f'(kicad_sch (version 20250114) (generator "{GEN}") (generator_version "9.0")\n'
       f'(uuid "{uid("page", SHEET)}") (paper "A3")\n'
       f'(title_block (title "Tile {tile}: LEDs") (rev "A") (company "Chess Board"))\n'
       f'(lib_symbols\n{libtxt})\n{body}(embedded_fonts no))\n')
path = os.path.join(pdir, "leds.kicad_sch")
if os.path.exists(path) and not FORCE:
    head = open(path, encoding="utf-8").read(300)
    if f'(generator "{GEN}")' not in head:
        sys.exit("leds.kicad_sch is not this script's (saved in KiCad, or another generator's); use --force")
open(path, "w", encoding="utf-8", newline="\n").write(out)
print("wrote", path, len(chain), "LEDs,", len(beads), "beads; chain", chain[0], "...", chain[-1])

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
