"""Add the tile-link parts to the ChessBoard library (plain Python). Safe to rerun.

    python add_link_parts.py "<...>\\Chess Board"

Copies stock KiCad footprints into lib/ChessBoard.pretty, writes three custom
footprints, and adds a single-unit 74LVC125 symbol (the stock one has four
gate units, which the label-only schematic generators can't place).

Parts (chosen 2026-11-22, see AGENTS.md "Master tile and tool-free link"):
  ESP32-S3-WROOM-1-N16R8          LCSC C2913202   RF_Module:ESP32-S3-WROOM-1
  MCP23S17T-E/SS (SPI expander)   LCSC C128577    Package_SO:SSOP-28_5.3x10.2mm_P0.65mm
  74HC154PW (4-to-16 decoder)     LCSC C21061     Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm
  74LVC125APW (bus buffer)        LCSC C6059      Package_SO:TSSOP-14_4.4x5mm_P0.65mm
  MAX98357AETE+T (I2S amp)        LCSC C910544    TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm
  Bourns SRP4020TA-3R3M (magnet target, unpowered; carbonyl powder, not brittle)  LCSC C2045523
    (replaced on the tiles by cjiang FXL0420-3R3-M, LCSC C167207, footprint L_cjiang_FXL0420, 2026-12-06)
    (replaced the Sunlord SWPA6045S ferrite, 2026-11-22)
  (TS-1187A buttons dropped 2026-11-22; JP1 solder-jumper recovery pad instead)
  Hroparts TYPE-C-31-M-12 (USB-C 16P, LCSC C165948, shell legs in plated slots): footprint written by
    make_usbc_hro_footprint.py, 3D model by make_usbc_hro_model.py (back since 2026-12-15, so JLC places it)
  (the GCT USB4216-03-A all-SMD part below was J2 from 2026-11-22 to 2026-12-15: not on LCSC, hand-soldered;
    its footprint stays in the library, unused)
  Xinyangze YZ85915058P-04025-02 (4-pin pogo, 2.54 mm, 5.8 mm free, 4.0 mm working)  LCSC C55111298
  KELIKING KLJ-01304T-08R07W (13 x 13 x 4 mm SMD speaker, reflow 260 C 10 s, x2)    LCSC C18186315
    (replaced the hand-fitted INGHAi GSPK1506025TN spring-contact speaker, 2026-11-22)
"""
import os, re, shutil, sys

ROOT = sys.argv[1]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
PRETTY, SYMLIB = paths.PRETTY, paths.SYMLIB
STOCK = r"C:\Program Files\KiCad\9.0\share\kicad\footprints"

COPY = {
    "SSOP-28_5.3x10.2mm_P0.65mm": "Package_SO",
    "TSSOP-24_4.4x7.8mm_P0.65mm": "Package_SO",
    "TSSOP-14_4.4x5mm_P0.65mm": "Package_SO",
    "TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm": "Package_DFN_QFN",
    "ESP32-S3-WROOM-1": "RF_Module",
    "MountingHole_2.2mm_M2": "MountingHole",
    "SOT-23-6": "Package_TO_SOT_SMD",          # ESDA6V1-5SC6 (C6650), USBLC6-2SC6 (C7519)
    "D_SOD-123F": "Diode_SMD",                 # SMF5.0A TVS (C151296)
    "SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm": "Jumper",
}
for name, lib in COPY.items():
    shutil.copyfile(os.path.join(STOCK, lib + ".pretty", name + ".kicad_mod"), os.path.join(PRETTY, name + ".kicad_mod"))

# The ESP32 footprint's 12 thermal vias (pad 41, 0.2 mm drill) are below JLC's
# standard 2-layer drill size: drop them, keeping the exposed pad itself.
_p = os.path.join(PRETTY, "ESP32-S3-WROOM-1.kicad_mod")
with open(_p, encoding="utf-8") as f:
    _s = f.read()
while True:
    _m = re.search(r'\n\t\(pad "41" thru_hole', _s)
    if not _m:
        break
    _j, _d = _m.start() + 2, 0
    while True:
        _d += {"(": 1, ")": -1}.get(_s[_j], 0)
        _j += 1
        if _d == 0:
            break
    _s = _s[:_m.start()] + _s[_j:]
_s = _s.replace('(descr "', '(descr "Thermal vias (0.2 mm drill) removed for JLC 2-layer drill sizes by tools/add_link_parts.py. ', 1)
with open(_p, "w", encoding="utf-8", newline="\n") as f:
    f.write(_s)

HEAD = '''(footprint "{name}"
	(version 20241229)
	(generator "add_link_parts")
	(generator_version "9.0")
	(layer "F.Cu")
	(descr "{descr}")
	(property "Reference" "REF**" (at 0 {ry} 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
	(property "Value" "{name}" (at 0 {vy} 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
	(attr {attr})
'''


def rect(layer, w, h, width=0.12):
    return (f'\t(fp_rect (start {-w / 2:.3f} {-h / 2:.3f}) (end {w / 2:.3f} {h / 2:.3f}) '
            f'(stroke (width {width}) (type solid)) (fill no) (layer "{layer}"))\n')


def write(name, body):
    with open(os.path.join(PRETTY, name + ".kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
        f.write(body + ")\n")


# Tile side of the link (2026-11-22): 8 bare pads in two rows of 4 at 2.54 mm, rows
# 9.6 mm apart (+-4.8), with the magnet target L1 (placed separately) in the middle.
# Odd pins = row A (y -4.8), even pins = row B (y +4.8); pins 3-6 are the inner pads
# (nearest L1). Placed on the tile's bottom. Courtyard: one rectangle per row, so
# L1's courtyard fits between them.
ROW = 4.8
pads = ""
for k in range(4):
    x = -3.81 + 2.54 * k
    for pin, y in ((2 * k + 1, -ROW), (2 * k + 2, ROW)):
        pads += f'\t(pad "{pin}" smd oval (at {x:.2f} {y}) (size 2 2.6) (layers "F.Cu" "F.Mask") (zone_connect 2))\n'
crt = "".join(f'\t(fp_rect (start -5.35 {y - 1.6:.2f}) (end 5.35 {y + 1.6:.2f}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n'
              for y in (-ROW, ROW))
fab = "".join(f'\t(fp_rect (start -5.1 {y - 1.35:.2f}) (end 5.1 {y + 1.35:.2f}) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))\n'
              for y in (-ROW, ROW))
write("TileLink_Pads_2x4_P2.54mm",
      HEAD.format(name="TileLink_Pads_2x4_P2.54mm", ry=-7.2, vy=7.2, attr="smd exclude_from_pos_files exclude_from_bom",
                  descr="Bare contact pads for the tile link: two rows of 4 pogo pins from the centre post, magnet target L1 between the rows. No part is fitted.")
      + crt + fab + pads)

# Magnet target: Bourns SRP4020TA, 4.45 x 4.06 x 1.8 mm, carbonyl powder core.
# Datasheet recommended layout: 5.2 mm overall, pads 1.5 x 2.4 mm, 2.2 mm gap.
pads = "".join(f'\t(pad "{p}" smd rect (at {x} 0) (size 1.5 2.4) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
               for p, x in (("1", -1.85), ("2", 1.85)))
write("L_Bourns_SRP4020TA",
      HEAD.format(name="L_Bourns_SRP4020TA", ry=-3.2, vy=3.2, attr="smd",
                  descr="Bourns SRP4020TA shielded power inductor, 4.45 x 4.06 x 1.8 mm, carbonyl powder core (datasheet recommended layout), https://www.bourns.com/docs/Product-Datasheets/SRP4020TA.pdf")
      + rect("F.CrtYd", 5.7, 4.6, 0.05) + rect("F.Fab", 4.45, 4.06, 0.1)
      + '\t(fp_line (start -0.6 -2.15) (end 0.6 -2.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
      + '\t(fp_line (start -0.6 2.15) (end 0.6 2.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
      + pads)

# Magnet target since 2026-12-06 (user: a JLC-stocked substitute of the same size; the SRP4020TA
# isn't stocked at JLC): cjiang FXL0420-3R3-M, LCSC C167207, moulded metal-powder core,
# 4.4 +-0.35 x 4.2 +-0.25 x 2.0 max, terminals 0.8 x 2.0 at the ends. The Bourns land pattern
# above fits it (KOHERelec MDA4020's recommended one is the same, 0.1 mm taller), so the pads,
# courtyard and silk are the same; the model is tools/make_fxl0420_model.py.
pads = "".join(f'\t(pad "{p}" smd rect (at {x} 0) (size 1.5 2.4) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
               for p, x in (("1", -1.85), ("2", 1.85)))
write("L_cjiang_FXL0420",
      HEAD.format(name="L_cjiang_FXL0420", ry=-3.2, vy=3.2, attr="smd",
                  descr="cjiang FXL0420 moulded power inductor, 4.4 x 4.2 x 2.0 mm max, metal-powder core (pads as the Bourns SRP4020TA land pattern), LCSC C167207")
      + rect("F.CrtYd", 5.7, 4.6, 0.05) + rect("F.Fab", 4.4, 4.2, 0.1)
      + '\t(fp_line (start -0.6 -2.15) (end 0.6 -2.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
      + '\t(fp_line (start -0.6 2.15) (end 0.6 2.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
      + pads
      + '\t(model "${KIPRJMOD}/../../lib/ChessBoard.3dshapes/FXL0420-3R3-M.step"\n'
        '\t\t(offset (xyz 0 0 0))\n\t\t(scale (xyz 1 1 1))\n\t\t(rotate (xyz 0 0 0))\n\t)\n')

# USB-C: GCT USB4216-03-A, USB 2.0 16P, top mount, horizontal, shell legs SMT (no holes).
# NOT USED since 2026-12-15 (J2 is the Hroparts TYPE-C-31-M-12; see make_usbc_hro_footprint.py).
# From GCT drawing USB4216 rev A2 "Recommended PCB Layout" (mm from the mating face):
# front shell pads 2.10 (1.55 x 1.50), rear shell pads 6.025 (1.55 x 1.25), both at
# x +-5.095 (10.19 apart); 12 signal pads 1.15 long starting 6.10 back (4.00 behind
# the front shell pads); GND +-3.20, VBUS +-2.40 (0.60 wide), 8 x 0.30 at 0.50 pitch.
# The two plastic locating pegs (dia 0.65 holes at 5.40 back, x +-3.00) are left
# out: no holes in the board; snip the pegs before soldering (hand-fitted).
# Checked 2026-11-22 against the drawing's vector geometry (scale from the 10.19 mm
# shell spacing): every pad size and position matches to 0.01 mm; A1/B12 on the left
# with the mouth facing the viewer, as KiCad's other USB-C footprints.
# Origin as KiCad's HRO footprint: mating face at y +3.65, pads at the back (-y).
F = 3.65
pads = ""
sig = [("A1", -3.2, 0.6), ("B12", -3.2, 0.6), ("A4", -2.4, 0.6), ("B9", -2.4, 0.6), ("B8", -1.75, 0.3),
       ("A5", -1.25, 0.3), ("B7", -0.75, 0.3), ("A6", -0.25, 0.3), ("A7", 0.25, 0.3), ("B6", 0.75, 0.3),
       ("A8", 1.25, 0.3), ("B5", 1.75, 0.3), ("B4", 2.4, 0.6), ("A9", 2.4, 0.6), ("B1", 3.2, 0.6), ("A12", 3.2, 0.6)]
for n, x, w in sig:
    pads += f'\t(pad "{n}" smd rect (at {x} {F - 6.675:.3f}) (size {w} 1.15) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
for sx in (-1, 1):
    pads += f'\t(pad "S1" smd rect (at {sx * 5.095} {F - 2.10:.3f}) (size 1.55 1.5) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
    pads += f'\t(pad "S1" smd rect (at {sx * 5.095} {F - 6.025:.3f}) (size 1.55 1.25) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
body_back = F - 6.50
outline = (f'\t(fp_rect (start -4.47 {body_back:.3f}) (end 4.47 {F}) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))\n'
           f'\t(fp_line (start -6.0 {F}) (end 6.0 {F}) (stroke (width 0.1) (type dash)) (layer "Dwgs.User"))\n'
           f'\t(fp_text user "PCB EDGE" (at 0 {F - 0.6}) (layer "Dwgs.User") (effects (font (size 0.5 0.5) (thickness 0.08))))\n'
           f'\t(fp_line (start -4.6 {F - 3.0:.3f}) (end -4.6 {F - 4.5:.3f}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
           f'\t(fp_line (start 4.6 {F - 3.0:.3f}) (end 4.6 {F - 4.5:.3f}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
           f'\t(fp_rect (start -6.12 {F - 7.5:.3f}) (end 6.12 {F}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n')
write("USB_C_Receptacle_GCT_USB4216-03-A",
      HEAD.format(name="USB_C_Receptacle_GCT_USB4216-03-A", ry=F - 8.6, vy=F + 1.2, attr="smd exclude_from_pos_files",
                  descr="GCT USB4216-03-A USB 2.0 Type-C receptacle, 16P, top mount, horizontal, SMT shell legs, no holes (locating pegs left out: snip them). Hand-fitted. https://gct.co/connector/usb4216")
      + outline + pads)

# Post side: Xinyangze YZ85915058P-04025-02, 4 pogo pins at 2.54 mm, housing 10.2 x 2.5 mm,
# tails dia 0.9 into 1.1 mm holes, 2.2 mm pads (datasheet "recommended PCB layout").
pads = "".join(f'\t(pad "{k + 1}" thru_hole circle (at {-3.81 + 2.54 * k:.2f} 0) (size 2.2 2.2) (drill 1.1) '
               f'(layers "*.Cu" "*.Mask"))\n' for k in range(4))
# 3D models (2026-11-27): the maker's model from LCSC/EasyEDA (CONN-TH_YZ85915058P-04025-02,
# SolidWorks STEP, user OK'd the download), saved as YZ85915058P-04025-02.step. In it the
# Ø2.0 collars that sit on the board end at z -0.5, so it is lifted 0.5 mm: tails 0.8 mm
# below the board, plunger tips 5.0 mm above (free height). The _working copy has the
# plungers pushed 1.0 mm in (tips 4.0 mm above the board, the working height); it is
# hidden, switch it on in the 3D viewer to check the stack-up under the tiles.
MODELS = "".join(
    f'\t(model "${{KIPRJMOD}}/../../lib/ChessBoard.3dshapes/YZ85915058P-04025-02{sfx}.step"{hide}\n'
    f'\t\t(offset (xyz 0 0 0.5)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n'
    for sfx, hide in (("", ""), ("_working", " (hide yes)")))
write("PogoPin_Xinyangze_YZ85915058P_1x04_P2.54mm",
      HEAD.format(name="PogoPin_Xinyangze_YZ85915058P_1x04_P2.54mm", ry=-2.6, vy=2.6, attr="through_hole",
                  descr="Xinyangze YZ85915058P-04025-02 pogo pin connector, 4P, 2.54 mm, 5.0 mm free above the board (5.8 mm with the 0.8 mm tail) / 4.0 mm working height, LCSC C55111298")
      + rect("F.SilkS", 10.2, 2.7) + rect("F.CrtYd", 10.9, 3.1, 0.05) + rect("F.Fab", 10.2, 2.5, 0.1) + pads + MODELS)

# Speaker: KELIKING KLJ-01304T-08R07W, 13 x 13 x 4 mm, 8 ohm 0.7 W (1.0 W max), reflowable
# (datasheet: 260 C peak for 10 s max, two reflows). Land pattern = JLC/EasyEDA's for C18186315
# (BUZ-SMD_4P-L13.0-W13.0-P11.4-BL): four 2.0 x 2.5 mm pads at +-5.7 / +-4.35 mm. Top view:
# pad 1 LEAD(+) and pad 2 LEAD(-) on the +y side, the two chamfered-end "dummy leads" on the -y
# side (unnumbered, no net). Sound port on the top face (faces the base on the bottom side).
pads = "".join(f'\t(pad "{p}" smd rect (at {x} {y}) (size 2 2.5) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
               for p, x, y in (("1", -5.7, 4.35), ("2", 5.7, 4.35), ("", 5.7, -4.35), ("", -5.7, -4.35)))
plus = ''.join(f'\t(fp_line (start {a}) (end {b}) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))\n'
               for a, b in (("-8.3 4.35", "-7.3 4.35"), ("-7.8 3.85", "-7.8 4.85")))
write("Speaker_KELIKING_KLJ-01304T_13x13mm",
      HEAD.format(name="Speaker_KELIKING_KLJ-01304T_13x13mm", ry=-7.8, vy=7.8, attr="smd",
                  descr="KELIKING KLJ-01304T-08R07W SMD speaker 13x13x4 mm, 8 ohm 0.7 W, reflow 260 C 10 s (x2), LCSC C18186315. Land pattern from JLC/EasyEDA BUZ-SMD_4P-L13.0-W13.0-P11.4-BL. Pad 1 = LEAD(+); unnumbered pads are the dummy leads.")
      + rect("F.SilkS", 14.0, 14.0) + rect("F.CrtYd", 14.4, 14.4, 0.05) + rect("F.Fab", 13, 13, 0.1) + plus + pads)

# ---------------------------------------------------------------- symbol
SYM_NAME = "74LVC125_1U"
pins = [  # number, name, type, x, y, angle
    ("1", "~{1OE}", "input", -10.16, 8.89, 0), ("2", "1A", "input", -10.16, 6.35, 0),
    ("4", "~{2OE}", "input", -10.16, 3.81, 0), ("5", "2A", "input", -10.16, 1.27, 0),
    ("10", "~{3OE}", "input", -10.16, -1.27, 0), ("9", "3A", "input", -10.16, -3.81, 0),
    ("13", "~{4OE}", "input", -10.16, -6.35, 0), ("12", "4A", "input", -10.16, -8.89, 0),
    ("3", "1Y", "tri_state", 10.16, 6.35, 180), ("6", "2Y", "tri_state", 10.16, 1.27, 180),
    ("8", "3Y", "tri_state", 10.16, -3.81, 180), ("11", "4Y", "tri_state", 10.16, -8.89, 180),
    ("14", "VCC", "power_in", 0, 15.24, 270), ("7", "GND", "power_in", 0, -15.24, 90),
]


def prop(k, v, x, y, hide=False):
    return (f'\t\t(property "{k}" "{v}" (at {x} {y} 0) (effects (font (size 1.27 1.27))'
            + (" (hide yes)" if hide else "") + "))\n")


pin_txt = "".join(f'\t\t\t(pin {t} line (at {x} {y} {a}) (length 2.54) (name "{n}" (effects (font (size 1.27 1.27)))) '
                  f'(number "{num}" (effects (font (size 1.27 1.27)))))\n' for num, n, t, x, y, a in pins)
sym = (f'\t(symbol "{SYM_NAME}"\n\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)\n'
       + prop("Reference", "U", -7.62, 13.97) + prop("Value", "74LVC125", 2.54, 13.97)
       + prop("Footprint", "ChessBoard:TSSOP-14_4.4x5mm_P0.65mm", 0, 0, True)
       + prop("Datasheet", "https://assets.nexperia.com/documents/data-sheet/74LVC125A.pdf", 0, 0, True)
       + prop("Description", "Quad buffer/line driver, 3-state, single-unit symbol", 0, 0, True)
       + f'\t\t(symbol "{SYM_NAME}_0_1"\n\t\t\t(rectangle (start -7.62 12.7) (end 7.62 -12.7) '
         f'(stroke (width 0.254) (type default)) (fill (type background)))\n\t\t)\n'
       + f'\t\t(symbol "{SYM_NAME}_1_1"\n{pin_txt}\t\t)\n\t)\n')
with open(SYMLIB, encoding="utf-8") as f:
    lib = f.read()
m = re.search(r'\n\t\(symbol "' + SYM_NAME + r'"', lib)
if m:
    depth, i = 0, m.start() + 2
    while True:
        depth += {"(": 1, ")": -1}.get(lib[i], 0)
        i += 1
        if depth == 0:
            break
    lib = lib[:m.start() + 1] + sym.rstrip("\n") + lib[i:]
else:
    end = lib.rstrip().rfind(")")
    lib = lib[:end] + sym + lib[end:]
with open(SYMLIB, "w", encoding="utf-8", newline="\n") as f:
    f.write(lib)
print(f"copied {len(COPY)} stock footprints, wrote 5 custom footprints and symbol {SYM_NAME}")
