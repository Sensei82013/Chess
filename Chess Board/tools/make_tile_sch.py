"""Write the four reader tiles' schematics. Plain Python (no pcbnew).

    python make_tile_sch.py "<...>\\Chess\\Chess Board" [--force] [--root-only] [--tiles-dir <folder>]

--tiles-dir writes the "Tile <name>" folders somewhere else (a staging copy);
--root-only writes only the root sheets (the reader sheets don't change).

Per tile, in tiles/Tile <name>/:
  Tile <name>.kicad_sch   root: link pads, bus buffer, SPI expander + decoder, power,
                          16 reader sheets; on the master tile also the ESP32-S3,
                          USB-C and audio (tile_netlist.root_parts, option B)
  reader_<SQ>.kicad_sch   one per square (e.g. reader_E4.kicad_sch)

Same circuit and style as the test board's schematic (make_nfc_sch.py): parts
and values from nfc_netlist.py, every pin labelled, no wires. The MCU's
16-square pin map and the UUIDs come from tile_netlist.py, which the board
generator (make_reader_tiles.py) also uses, so every footprint on the tile is
already linked to its symbol here.

Safety: a sheet KiCad has saved since (generator field no longer this script)
is NOT overwritten unless --force.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_symlib
import paths
import nfc_netlist as N
import tile_netlist as T

ROOT_DIR = sys.argv[1]
FORCE = "--force" in sys.argv
GEN = "make_tile_sch"
ROOT_ONLY = "--root-only" in sys.argv
TILES_DIR = sys.argv[sys.argv.index("--tiles-dir") + 1] if "--tiles-dir" in sys.argv else paths.TILES
SYMLIB = paths.SYMLIB
FONT = "(effects (font (size 1.27 1.27))"
snap = lambda v: round(round(v / 2.54) * 2.54, 2)


def build(tile, c, r):
    name = f"Tile {tile}"
    pdir = os.path.join(TILES_DIR, name)
    uid = lambda *k: T.uid(tile, *k)
    root_uuid = T.root_uuid(tile)

    def text(s, x, y, size=2.0):
        return (f'(text "{s}" (exclude_from_sim no) (at {x} {y} 0) '
                f'(effects (font (size {size} {size})) (justify left bottom)) (uuid "{uid("t", s, str(x), str(y))}"))\n')

    def label(net, x, y, pin_angle, key, is_global):
        ang = {0: 180, 180: 0, 90: 270, 270: 90}[pin_angle]
        just = "left" if ang in (0, 90) else "right"
        if is_global:
            return (f'(global_label "{net}" (shape passive) (at {x} {y} {ang}) {FONT} (justify {just})) '
                    f'(uuid "{uid("gl", key)}") (property "Intersheetrefs" "${{INTERSHEET_REFS}}" '
                    f'(at {x} {y} 0) {FONT} (hide yes))))\n')
        return (f'(label "{net}" (at {x} {y} {ang}) {FONT} (justify {just} bottom)) '
                f'(uuid "{uid("l", key)}"))\n')

    def sheet_file(path, page_uuid, paper, title, body, lib_ids):
        libs = "".join("\t" + kicad_symlib.load(i, SYMLIB)[0] + "\n" for i in sorted(lib_ids))
        out = (f'(kicad_sch (version 20250114) (generator "{GEN}") (generator_version "9.0")\n'
               f'(uuid "{page_uuid}") (paper "{paper}")\n'
               f'(title_block (title "{title}") (rev "A") (company "Chess Board"))\n'
               f'(lib_symbols\n{libs})\n{body}'
               + ('(sheet_instances (path "/" (page "1")))\n' if page_uuid == root_uuid else "")
               + '(embedded_fonts no))\n')
        if os.path.exists(path) and not FORCE:
            with open(path, encoding="utf-8") as f:
                head = f.read(300)
            if f'(generator "{GEN}")' not in head and len(head) > 250:
                print("SKIP", os.path.relpath(path, ROOT_DIR), "(edited in KiCad; use --force)")
                return
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(out)

    def place(parts, sq, ref_of, net_of, lib_ids):
        inst = T.inst_path(tile, sq)
        body = ""
        for p in parts:
            ref = ref_of(p["ref"])
            _, pins = kicad_symlib.load(p["sym"], SYMLIB)
            lib_ids.add(p["sym"])
            x, y = snap(p["at"][0]), snap(p["at"][1])
            top = max(py for _, py, _, _ in pins.values())
            two_pin = len(pins) == 2 and top > 3
            rx, ry = (x + 2.54, y - 1.27) if two_pin else (x, round(y - top - 5.08, 2))
            vx, vy = (x + 2.54, y + 1.27) if two_pin else (x, round(y - top - 2.54, 2))
            pin_uuids = "".join(f'(pin "{n}" (uuid "{uid("p", inst, ref, n)}")) ' for n in pins)
            bom = "no" if p["fp"] in ("NFC_Coil_Pads", "TileLink_Pads_2x4_P2.54mm",
                                       "SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm") else "yes"
            body += (f'(symbol (lib_id "{p["sym"]}") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom {bom}) '
                     f'(on_board yes) (dnp no) (uuid "{T.symbol_uuid(tile, sq, ref)}")\n'
                     f' (property "Reference" "{ref}" (at {rx} {ry} 0) {FONT} (justify left)))\n'
                     f' (property "Value" "{p["val"]}" (at {vx} {vy} 0) {FONT} (justify left)))\n'
                     f' (property "Footprint" "ChessBoard:{p["fp"]}" (at {x} {y} 0) {FONT} (hide yes)))\n'
                     f' (property "Datasheet" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
                     f' (property "Description" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
                     + (f' (property "LCSC" "{p["lcsc"]}" (at {x} {y} 0) {FONT} (hide yes)))\n' if p.get("lcsc") else "")
                     + f' {pin_uuids}\n'
                     f' (instances (project "{name}" (path "{inst}" (reference "{ref}") (unit 1)))))\n')
            done = set()
            for num, (px, py, ang, _) in pins.items():
                ex, ey = round(x + px, 2), round(y - py, 2)
                if (ex, ey) in done:
                    continue
                done.add((ex, ey))
                net = p["pins"].get(num)
                if net is None:
                    body += f'(no_connect (at {ex} {ey}) (uuid "{uid("nc", inst, ref, num)}"))\n'
                else:
                    n_, is_global = net_of(net)
                    body += label(n_, ex, ey, ang, f"{inst}/{ref}/{num}", is_global)
        return body

    # ---- reader sheets
    sheets = ""
    squares = T.tile_squares(c, r)
    for n, sq, _, _ in squares:
        libs = set()
        net_of = lambda net, sq=sq: ((net[1:].format(sq=sq), True) if net[0] == "=" else (net, False))
        body = place(N.READER, sq, lambda ref, n=n: N.reader_ref(n, ref), net_of, libs)
        body += text(f"NFC READER, SQUARE {sq}  -  ST25R100  -  TILE {tile}", 20, 15, 3)
        body += text("Antenna path. Values are ST demo-board starting points: measure the coil, then recompute (AN6065).", 115, 30)
        body += text("EMC filter | series | parallel | trim | Q damping | receive divider", 115, 34, 1.5)
        body += text("Supply decoupling, one bulk + 10n pair per pin", 115, 132)
        body += text("27.12 MHz crystal", 20, 152)
        body += text("AE: printed coil. One conductor, so both pads are net ANT.", 200, 118, 1.5)
        if not ROOT_ONLY:
            sheet_file(os.path.join(pdir, f"reader_{sq}.kicad_sch"), uid("page", sq), "A3",
                       f"NFC reader, square {sq}", body, libs)
        col, row = (n - 1) % 4, (n - 1) // 4
        sx, sy = 330 + 55 * col, 45 + 35 * row
        sheets += (f'(sheet (at {sx} {sy}) (size 40 20) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
                   f'(stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0)) (uuid "{T.sheet_uuid(tile, sq)}")\n'
                   f' (property "Sheetname" "{sq}" (at {sx} {sy - 0.7} 0) {FONT} (justify left bottom)))\n'
                   f' (property "Sheetfile" "reader_{sq}.kicad_sch" (at {sx} {sy + 20.6} 0) {FONT} (justify left top)))\n'
                   f' (instances (project "{name}" (path "/{root_uuid}" (page "{n + 1}")))))\n')

    # ---- root sheet
    libs = {"power:PWR_FLAG"}
    inst = T.inst_path(tile)
    body = place(T.root_parts(c, r), None, lambda ref: ref, lambda net: (net, True), libs)
    for k, net in enumerate(N.ROOT_FLAGS):
        x, y = snap(330 + 15 * k), snap(200)
        ref = f"#FLG0{k + 1}"
        body += (f'(symbol (lib_id "power:PWR_FLAG") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) '
                 f'(on_board yes) (dnp no) (uuid "{uid("s", inst, ref)}")\n'
                 f' (property "Reference" "{ref}" (at {x} {y - 1.9} 0) {FONT} (hide yes)))\n'
                 f' (property "Value" "PWR_FLAG" (at {x} {y - 3.8} 0) {FONT}))\n'
                 f' (property "Footprint" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' (property "Datasheet" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' (property "Description" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' (pin "1" (uuid "{uid("p", inst, ref, "1")}"))\n'
                 f' (instances (project "{name}" (path "{inst}" (reference "{ref}") (unit 1)))))\n')
        body += label(net, x, y, 90, f"{inst}/{ref}", True)
    body += sheets
    idx = T.TILE_INDEX[tile]
    master = tile == T.MASTER
    body += text(f"TILE {tile}  -  link pads, bus buffer, SPI expander + decoder, power, 16 NFC readers"
                 + ("  -  MASTER: ESP32-S3, USB-C, audio" if master else ""), 20, 15, 3)
    body += text("Generated by tools/make_tile_sch.py (circuit: nfc_netlist.py + tile_netlist.root_parts). Every pin is labelled; there are no wires.", 20, 21, 1.5)
    body += text("J3 = 8 bare pads on the bottom at the tile's inner corner; the centre post's pogo pins press on them. LINK_* nets are the bus shared by all 4 tiles. ESD: U6 ESDA6V1-5SC6 on the 5 link signals and D2 SMF5.0A on +5V, at the pads.", 20, 26, 1.5)
    body += text(f"U3 MCP23S17: hardware address A2:A1:A0 = {idx >> 2}:{(idx >> 1) & 1}:{idx & 1} (address {idx}); firmware must set IOCON.HAEN. GPA0-3 = reader address, GPA4 = TILE_EN_N (low = this tile's decoder and MISO driver on), GPB0 = RD_RESET (active high, R15 pull-down).", 20, 30, 1.5)
    body += text("U4 74HC154: output S(n-1) = BSS of reader n (row-major from the tile's north-west square). Enabled only while TILE_EN_N and RD_CS_N (the ESP32's reader chip select, LINK_RDCS) are both low. Reader IRQs are not used (polled over SPI).", 20, 34, 1.5)
    body += text("L1: cjiang FXL0420-3R3-M (moulded metal powder), unpowered (pad 1 GND, pad 2 open, so never a shorted turn): the magnet target, in the middle of the J3 pads.", 20, 38, 1.5)
    body += text("L2-L5: the same FXL0420-3R3-M with both pads open (no net): extra magnet targets on the bottom at the four junctions one square in from the tile's corners, for magnets in the base.", 20, 42, 1.5)
    if master:
        body += text("ESP32-S3 pins: IO12 SCLK, IO11 MOSI, IO13 MISO, IO10 expander CS, IO9 reader chip select (RD_CS_N), IO4/5/6 I2S BCLK/LRCLK/DIN, IO7 amp enable, IO19/20 USB D-/D+. No buttons: USB resets it into download mode; JP1 is a recovery pad. J2 GCT USB4216-03-A: hand-soldered (not on LCSC), snip its two locating pegs.", 20, 395, 1.5)
        body += text("MAX98357A SD_MODE through R24 from IO7: check R24 against the datasheet's SD_MODE table for the (L+R)/2 mode. Volume is set in software only (no pot).", 20, 399, 1.5)
    body += text("Reader sheets (row-major from the tile's north-west square)", 330, 38)
    sheet_file(os.path.join(pdir, name + ".kicad_sch"), root_uuid, "A2", f"Tile {tile}: NFC readers", body, libs)
    print(f"wrote {name}: root + {len(squares)} reader sheets")


for tile, c, r in T.TILES:
    build(tile, c, r)
