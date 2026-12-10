"""fb_sch.py board.kicad_pcb tiledir : put the bead nets of the board on the tile's schematics (text edits): the
LED/cap 5 V global labels in leds.kicad_sch (found by their deterministic UUIDs), FB<n> symbols + PWR_FLAGs + a note
in a row under the LEDs, and the gate's U7/C12 labels on the root sheet (UUIDs below are A1-D4's)."""
import sys, os, re, pcbnew
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tile_netlist as T, kicad_symlib, paths
TILE, SHEET = "A1-D4", "LEDs"
b = pcbnew.LoadBoard(sys.argv[1]); d = sys.argv[2]
inst = T.inst_path(TILE, SHEET)
FONT = "(effects (font (size 1.27 1.27))"
snap = lambda v: round(round(v / 2.54) * 2.54, 2)
uid = lambda *k: T.uid(TILE, *k)
# nets on the board
pinnet, beads = {}, []
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname().startswith("5V_FB"): pinnet[(f.GetReference(), p.GetNumber())] = p.GetNetname()
    if f.GetReference().startswith("FB"):
        beads.append((int(f.GetReference()[2:]), {p.GetNumber(): p.GetNetname() for p in f.Pads()}))
beads.sort()
# ---- leds.kicad_sch
fn = os.path.join(d, "leds.kicad_sch"); s = open(fn, encoding="utf-8").read()
assert '(generator "make_led_sch")' in s[:300]
done = 0
for (ref, num), net in sorted(pinnet.items()):
    if ref.startswith("FB") or not re.fullmatch(r"D\d+0\d|C\d+4\d", ref): continue
    u = uid("gl", f"{inst}/{ref}/{num}")
    i = s.index(f'(uuid "{u}")'); j = s.rindex("(global_label ", 0, i)
    assert s[j:i].startswith('(global_label "+5V"'), (ref, num, s[j:j + 40])
    s = s[:j] + f'(global_label "{net}"' + s[j + len('(global_label "+5V"'):]; done += 1
print("leds: relabelled", done, "pins")
body = ""
y = snap(270.5)
for k, (n, nets) in enumerate(beads):
    ref = f"FB{n}"; x = snap(40.64 + 30.48 * k)
    body += (f'(symbol (lib_id "Device:FerriteBead") (at {x} {y} 90) (unit 1) (exclude_from_sim no) (in_bom yes) '
             f'(on_board yes) (dnp no) (uuid "{T.symbol_uuid(TILE, SHEET, ref)}")\n'
             f' (property "Reference" "{ref}" (at {x} {y - 3.81} 0) {FONT}))\n'
             f' (property "Value" "{T.BEAD[2]}" (at {x} {y + 3.81} 0) {FONT} (hide yes)))\n'
             f' (property "Footprint" "ChessBoard:{T.BEAD[1]}" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Datasheet" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Description" "" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (property "LCSC" "{T.BEAD[3]}" (at {x} {y} 0) {FONT} (hide yes)))\n'
             f' (pin "1" (uuid "{uid("p", inst, ref, "1")}")) (pin "2" (uuid "{uid("p", inst, ref, "2")}"))\n'
             f' (instances (project "Tile {TILE}" (path "{inst}" (reference "{ref}") (unit 1)))))\n')
    for num, (ex, ang) in (("1", (round(x - 3.81, 2), 180)), ("2", (round(x + 3.81, 2), 0))):
        just = "left" if ang == 0 else "right"
        body += (f'(global_label "{nets[num]}" (shape passive) (at {ex} {y} {ang}) {FONT} (justify {just})) '
                 f'(uuid "{uid("gl", f"{inst}/{ref}/{num}")}") (property "Intersheetrefs" "${{INTERSHEET_REFS}}" '
                 f'(at {ex} {y} 0) {FONT} (hide yes))))\n')
    fl = f"#FLG1{n:02d}"; fx = round(x + 3.81, 2)       # PWR_FLAG on the fed net (only the bead's passive pin drives it)
    body += (f'(symbol (lib_id "power:PWR_FLAG") (at {fx} {y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) '
             f'(on_board yes) (dnp no) (uuid "{uid("s", inst, fl)}")\n'
             f' (property "Reference" "{fl}" (at {fx} {y - 1.9} 0) {FONT} (hide yes)))\n'
             f' (property "Value" "PWR_FLAG" (at {fx} {y - 3.8} 0) {FONT} (hide yes)))\n'
             f' (property "Footprint" "" (at {fx} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Datasheet" "" (at {fx} {y} 0) {FONT} (hide yes)))\n'
             f' (property "Description" "" (at {fx} {y} 0) {FONT} (hide yes)))\n'
             f' (pin "1" (uuid "{uid("p", inst, fl, "1")}"))\n'
             f' (instances (project "Tile {TILE}" (path "{inst}" (reference "{fl}") (unit 1)))))\n')
note = ("Ferrite beads FB1-FB8 (Murata BLM18KG601SN1D, 600R at 100 MHz, 1.3 A, bottom side): one in every LED 5 V run that crosses a pour slot "
        "line west of a coil, centred on the slot line, so the 100 nF caps on both sides can't close a ring round the coils at 13.56 MHz. "
        "Pin 1 on the feeding side; each fed run is its own net 5V_FB<n>.")
body += (f'(text "{note}" (exclude_from_sim no) (at 20 {snap(279)} 0) (effects (font (size 1.5 1.5)) (justify left bottom)) '
         f'(uuid "{uid("t", "beads-note")}"))\n')
libs = "".join("\t" + kicad_symlib.load(i, paths.SYMLIB)[0] + "\n" for i in ("Device:FerriteBead", "power:PWR_FLAG"))
k = s.index("(lib_symbols\n"); e = s.index("\n)\n", k)
assert s[e + 3:].startswith("(symbol (lib_id") or s[e + 3:].startswith("(global_label") or s[e + 3:].startswith("(label"), s[e + 3:e + 40]
s = s[:e + 1] + libs + s[e + 1:]
z = s.rindex("(embedded_fonts no)")
s = s[:z] + body + s[z:]
open(fn, "w", encoding="utf-8", newline="\n").write(s)
# ---- root sheet: the gate's U7 and C12
fr = os.path.join(d, f"Tile {TILE}.kicad_sch"); r = open(fr, encoding="utf-8", newline="").read()
for ref, num, u in (("U7", "5", "c480d11b-9131-408d-afe0-114cc1089569"), ("C12", "1", "9d9928aa-2eab-4d8d-a3d2-5865d6adf958")):
    net = pinnet.get((ref, num))
    if not net: continue
    i = r.index(f'(uuid "{u}")'); j = r.rindex("(global_label ", 0, i)
    assert r[j:i].startswith('(global_label "+5V"'), r[j:j + 40]
    r = r[:j] + f'(global_label "{net}"' + r[j + len('(global_label "+5V"'):]
    print("root:", ref, num, "->", net)
open(fr, "w", encoding="utf-8", newline="").write(r)
