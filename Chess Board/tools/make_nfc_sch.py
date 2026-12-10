"""Write the NFC 2x2 test board's schematic from nfc_netlist.py.

    python make_nfc_sch.py "<...>\\Chess\\Chess Board" [--force]

Plain Python (no pcbnew). Output, in PCBs/test boards/NFC Test 2x2/:
  NFC Test 2x2.kicad_sch    root: STM32, power, ST-Link header, 4 reader sheets
  reader_<SQ>.kicad_sch     one per square (A2, B2, A1, B1)

Style: every pin carries a net label and there are no wires. It is exact and
easy to regenerate, not hand-drawn. Shared nets use global labels; nets local
to one reader use local labels, which KiCad names /A1/RFO1 and so on.

Safety: a sheet that KiCad has saved since (its generator field is no longer
this script) is NOT overwritten unless --force is given.
"""
import os, re, sys, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kicad_symlib
import nfc_netlist as N

ROOT_DIR = sys.argv[1]
FORCE = "--force" in sys.argv
NAME = "NFC Test 2x2"
GEN = "make_nfc_sch"
import paths
PDIR = paths.NFC_TEST
SYMLIB = paths.SYMLIB
NS = uuid.UUID("6e666320-7465-7374-2032-783220636865")
uid = lambda *k: str(uuid.uuid5(NS, "/".join(k)))
ROOT_UUID = uid("root")
FONT = "(effects (font (size 1.27 1.27))"
snap = lambda v: round(round(v / 2.54) * 2.54, 2)


def text(s, x, y, size=2.0):
    return (f'(text "{s}" (exclude_from_sim no) (at {x} {y} 0) '
            f'(effects (font (size {size} {size})) (justify left bottom)) (uuid "{uid("t", s, str(x), str(y))}"))\n')


def label(net, x, y, pin_angle, key, is_global):
    """Net label on a pin's connection point, pointing away from the symbol."""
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
           + ('(sheet_instances (path "/" (page "1")))\n' if page_uuid == ROOT_UUID else "")
           + '(embedded_fonts no))\n')
    if os.path.exists(path) and not FORCE:
        with open(path, encoding="utf-8") as f:
            head = f.read(300)
        if f'(generator "{GEN}")' not in head and len(head) > 250:
            print("SKIP", os.path.basename(path), "(edited in KiCad; use --force)")
            return
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print("wrote", os.path.basename(path))


def place(parts, inst_path, ref_of, net_of, lib_ids):
    """Symbols + a label (or no-connect flag) on every pin."""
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
        pin_uuids = "".join(f'(pin "{n}" (uuid "{uid("p", inst_path, ref, n)}")) ' for n in pins)
        bom = "no" if p["sym"] == "ChessBoard:NFC_Coil" else "yes"
        body += (f'(symbol (lib_id "{p["sym"]}") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom {bom}) '
                 f'(on_board yes) (dnp no) (uuid "{uid("s", inst_path, ref)}")\n'
                 f' (property "Reference" "{ref}" (at {rx} {ry} 0) {FONT} (justify left)))\n'
                 f' (property "Value" "{p["val"]}" (at {vx} {vy} 0) {FONT} (justify left)))\n'
                 f' (property "Footprint" "ChessBoard:{p["fp"]}" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' (property "Datasheet" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' (property "Description" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
                 f' {pin_uuids}\n'
                 f' (instances (project "{NAME}" (path "{inst_path}" (reference "{ref}") (unit 1)))))\n')
        done = set()
        for num, (px, py, ang, _) in pins.items():
            ex, ey = round(x + px, 2), round(y - py, 2)
            net = p["pins"].get(num)
            if (ex, ey) in done:                       # stacked pins share one point
                continue
            done.add((ex, ey))
            if net is None:
                body += f'(no_connect (at {ex} {ey}) (uuid "{uid("nc", inst_path, ref, num)}"))\n'
            else:
                name, is_global = net_of(net)
                body += label(name, ex, ey, ang, f"{inst_path}/{ref}/{num}", is_global)
    return body


# ---------------------------------------------------------------- reader sheets
os.makedirs(PDIR, exist_ok=True)
sheets = ""
for n, sq in enumerate(N.SQUARES, 1):
    sheet_uuid = uid("sheet", sq)
    inst = f"/{ROOT_UUID}/{sheet_uuid}"
    libs = set()
    net_of = lambda net, sq=sq: ((net[1:].format(sq=sq), True) if net[0] == "=" else (net, False))
    body = place(N.READER, inst, lambda r, n=n: N.reader_ref(n, r), net_of, libs)
    body += text(f"NFC READER, SQUARE {sq}  -  ST25R100", 20, 15, 3)
    body += text("Antenna path. Values are ST demo-board starting points: measure the coil, then recompute (AN6065).", 115, 30)
    body += text("EMC filter | series | parallel | trim | Q damping | receive divider", 115, 34, 1.5)
    body += text("Supply decoupling, one bulk + 10n pair per pin", 115, 132)
    body += text("27.12 MHz crystal", 20, 152)
    body += text("AE: printed coil. One conductor, so both pads are net ANT. Fit the 2R2 parts after measuring.", 200, 118, 1.5)
    sheet_file(os.path.join(PDIR, f"reader_{sq}.kicad_sch"), uid("page", sq), "A3",
               f"NFC reader, square {sq}", body, libs)
    sx, sy = 330, 40 + 30 * (n - 1)
    sheets += (f'(sheet (at {sx} {sy}) (size 40 20) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
               f'(stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0)) (uuid "{sheet_uuid}")\n'
               f' (property "Sheetname" "{sq}" (at {sx} {sy - 0.7} 0) {FONT} (justify left bottom)))\n'
               f' (property "Sheetfile" "reader_{sq}.kicad_sch" (at {sx} {sy + 20.6} 0) {FONT} (justify left top)))\n'
               f' (instances (project "{NAME}" (path "/{ROOT_UUID}" (page "{n + 1}")))))\n')

# ---------------------------------------------------------------- root sheet
libs = {"power:PWR_FLAG"}
inst = f"/{ROOT_UUID}"
body = place(N.ROOT, inst, lambda r: r, lambda net: (net, True), libs)
for k, net in enumerate(N.ROOT_FLAGS):
    x, y = snap(330 + 15 * k), snap(190)
    ref = f"#FLG0{k + 1}"
    body += (f'(symbol (lib_id "power:PWR_FLAG") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) '
             f'(on_board yes) (dnp no) (uuid "{uid("s", inst, ref)}")\n'
             f' (property "Reference" "{ref}" (at {x} {y - 1.9} 0) {FONT} (hide yes)))\n'
             f' (property "Value" "PWR_FLAG" (at {x} {y - 3.8} 0) {FONT}))\n'
             f' (property "Footprint" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Datasheet" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Description" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (pin "1" (uuid "{uid("p", inst, ref, "1")}"))\n'
             f' (instances (project "{NAME}" (path "{inst}" (reference "{ref}") (unit 1)))))\n')
    body += label(net, x, y, 90, f"{inst}/{ref}", True)
body += sheets
body += text("NFC TEST 2x2  -  STM32G070RBT6, power, ST-Link", 20, 15, 3)
body += text("Generated by tools/make_nfc_sch.py from tools/nfc_netlist.py. Every pin is labelled; there are no wires.", 20, 21, 1.5)
body += text("SPI1: PA5 SCLK, PA6 MISO, PA7 MOSI. PB0/1/2/10 = reader selects. PB3..6 = reader IRQs. PA8 = reader reset (active high).", 20, 26, 1.5)
body += text("JP1: reader supply. Bridged 1-2 = 5 V (default). Cut it and bridge 2-3 for 3.3 V.", 255, 135, 1.5)
body += text("J1: STDC14 (Samtec FTSH-107-01-L-DV-K). Pin 13 is the probe's output (to MCU RX), pin 14 its input (from MCU TX).", 195, 40, 1.5)
body += text("Decoupling and pull-downs", 35, 232)
body += text("Reader sheets", 330, 34)
sheet_file(os.path.join(PDIR, NAME + ".kicad_sch"), ROOT_UUID, "A3", "NFC test 2x2", body, libs)
