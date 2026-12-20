"""Write ChessBoard:USB_C_Receptacle_HRO_TYPE-C-31-M-12 (plain Python).

    python make_usbc_hro_footprint.py [out_dir]        # default: paths.PRETTY

Korean Hroparts TYPE-C-31-M-12, LCSC C165948 (JLC Extended, assembled by JLC), USB 2.0 Type-C
receptacle, 16 contacts, horizontal, top mount, 4 plated-slot shell legs + 2 locating pegs.
Drawn from the maker's drawing (TYPE-C-31-M-12, "Recommend P.C.B layout (component side)",
tolerance +-0.05, read from the datasheet on 2026-12-15). Distances from the drawing's PCB EDGE line:

    pad row            near end 6.29, far end 7.43 (1.14 long), x +-3.2 / +-2.4 (0.60 wide),
                       +-1.75 +-1.25 +-0.75 +-0.25 (0.30 wide)
    locating pegs      dia 0.60 at 5.79 back, x +-2.89
    rear shell slots   finished 0.60 x 1.70 at 6.29 back, x +-4.325
    front shell slots  finished 0.60 x 1.40 at 2.13 back, x +-4.325
    mating face        0.47 in front of the PCB EDGE line (side view: front legs 2.60 and rear legs
                       6.77 behind the face, 4.18 apart)

Footprint frame: same as the earlier GCT footprint, so a board only swaps the footprint: origin on
the axis, mating face at y +3.65, pads at the back (-y). The drawing's PCB EDGE line is therefore
at y +3.18 (drawn on Dwgs.User); a board edge flush with the mating face (as on A1-D4) sits 0.47 mm
in front of it, which only moves the part 0.47 mm further onto the board than the maker draws it.

Shell legs only reach 1.01 mm below the body (board 1.6 mm), so they never come out of the far side:
the slots' far-side rings are left under the solder mask (copper on both sides, mask opening on the
part's side only). Slot pads are 0.2 mm bigger than the finished slot all round (a 0.2 mm ring is
JLC's PTH minimum; plated slots must be >= 0.5 mm wide, these are 0.6).
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

F = 3.65                    # mating face (footprint y)
EDGE = F - 0.47             # the drawing's PCB EDGE line
NAME = "USB_C_Receptacle_HRO_TYPE-C-31-M-12"


def y_back(d):              # footprint y of a point d mm behind the drawing's PCB EDGE line
    return EDGE - d


sig = [("A1", -3.2, 0.6), ("B12", -3.2, 0.6), ("A4", -2.4, 0.6), ("B9", -2.4, 0.6), ("B8", -1.75, 0.3),
       ("A5", -1.25, 0.3), ("B7", -0.75, 0.3), ("A6", -0.25, 0.3), ("A7", 0.25, 0.3), ("B6", 0.75, 0.3),
       ("A8", 1.25, 0.3), ("B5", 1.75, 0.3), ("B4", 2.4, 0.6), ("A9", 2.4, 0.6), ("B1", 3.2, 0.6), ("A12", 3.2, 0.6)]
PAD_Y = y_back((6.29 + 7.43) / 2)
PAD_L = 1.14
RING = 0.2

out = f'''(footprint "{NAME}"
	(version 20241229)
	(generator "make_usbc_hro_footprint")
	(generator_version "9.0")
	(layer "F.Cu")
	(descr "Korean Hroparts TYPE-C-31-M-12 USB 2.0 Type-C receptacle, 16P, horizontal top mount, plated-slot shell legs + 2 pegs, LCSC C165948 (JLC Extended). Drawn from the maker's recommended PCB layout; mating face at y +3.65, the drawing's PCB EDGE line at y +3.18.")
	(tags "usb usb-c 2.0 hro type-c-31-m-12 c165948")
	(property "Reference" "REF**" (at 0 {F - 8.2:.2f} 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
	(property "Value" "{NAME}" (at 0 {F + 1.2:.2f} 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
	(attr smd)
'''
# outlines: body (7.35 long, 8.94 wide), PCB EDGE mark, courtyard (no silk: the slot rings fill the sides)
body_back = F - 7.35
out += f'\t(fp_rect (start -4.47 {body_back:.3f}) (end 4.47 {F}) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))\n'
out += f'\t(fp_line (start -6.0 {EDGE:.3f}) (end 6.0 {EDGE:.3f}) (stroke (width 0.1) (type dash)) (layer "Dwgs.User"))\n'
out += f'\t(fp_text user "PCB EDGE (maker)" (at 0 {EDGE - 0.6:.3f}) (layer "Dwgs.User") (effects (font (size 0.5 0.5) (thickness 0.08))))\n'
out += f'\t(fp_rect (start -5.3 {y_back(7.43):.3f}) (end 5.3 {F + 0.1}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n'
# signal pads
for n, x, w in sig:
    out += (f'\t(pad "{n}" smd rect (at {x} {PAD_Y:.3f}) (size {w} {PAD_L}) '
            f'(layers "F.Cu" "F.Paste" "F.Mask"))\n')
# shell legs: plated slots, mask opening on the part's side only
for sx in (-1, 1):
    for d, fin in ((2.13, 1.40), (6.29, 1.70)):
        out += (f'\t(pad "S1" thru_hole oval (at {sx * 4.325} {y_back(d):.3f}) (size {0.6 + 2 * RING:.2f} {fin + 2 * RING:.2f}) '
                f'(drill oval 0.6 {fin}) (layers "*.Cu" "F.Mask"))\n')
# locating pegs: plain holes
for sx in (-1, 1):
    out += (f'\t(pad "" np_thru_hole circle (at {sx * 2.89} {y_back(5.79):.3f}) (size 0.6 0.6) (drill 0.6) '
            f'(layers "*.Cu" "*.Mask"))\n')
out += ('\t(model "${KIPRJMOD}/../../lib/ChessBoard.3dshapes/TYPE-C-31-M-12.step"\n'
        '\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n')
out += ")\n"

d = sys.argv[1] if len(sys.argv) > 1 else paths.PRETTY
with open(os.path.join(d, NAME + ".kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
    f.write(out)
print("wrote", os.path.join(d, NAME + ".kicad_mod"))
