"""Write ChessBoard:Speaker_GSPK351607BOX_WirePads (plain Python).

    python make_speaker_pads_footprint.py [out_dir]        # default: paths.PRETTY

Two hand-solder pads for the wires of the INGHAi GSPK351607BOX-8R1W-L100 boxed speaker (35 x 16 x 7 mm,
8 ohm 1 W, LCSC C46961947), with the box's outline on the silkscreen to show where it sticks down.
Nothing for the assembler: excluded from the BOM and the position file (user, 2026-12-25).

Footprint frame: origin at the box centre, pads at y +24 (one end of the box, where its wires come out),
pad 1 = + (red wire) at x +1.75, pad 2 = - at x -1.75.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

NAME = "Speaker_GSPK351607BOX_WirePads"


def line(x0, y0, x1, y1, layer, w):
    return (f'\t(fp_line (start {x0} {y0}) (end {x1} {y1}) (stroke (width {w}) (type solid)) '
            f'(layer "{layer}"))\n')


def loop(pts, layer, w):
    return "".join(line(*a, *b, layer, w) for a, b in zip(pts, pts[1:] + pts[:1]))


out = f'''(footprint "{NAME}"
	(version 20241229)
	(generator "make_speaker_pads_footprint")
	(generator_version "9.0")
	(layer "F.Cu")
	(descr "Two hand-solder pads for the wires of the INGHAi GSPK351607BOX-8R1W-L100 boxed speaker (35 x 16 x 7 mm, 8 ohm 1 W, LCSC C46961947); the box sticks down inside the silk outline.")
	(tags "speaker boxed wire pads gspk351607 c46961947")
	(property "Reference" "REF**" (at 0 27.4 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
	(property "Value" "{NAME}" (at 0 -21.5 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
	(attr smd exclude_from_pos_files exclude_from_bom)
'''
out += loop([(-8.2, -17.7), (8.2, -17.7), (8.2, 17.7), (-8.2, 17.7)], "F.SilkS", 0.15)
out += loop([(-8, -17.5), (8, -17.5), (8, 17.5), (-8, 17.5)], "F.Fab", 0.1)
out += loop([(-8.5, -20), (8.5, -20), (8.5, 18), (3.5, 18), (3.5, 26), (-3.5, 26), (-3.5, 18), (-8.5, 18)],
            "F.CrtYd", 0.05)
# + beside pad 1, - beside pad 2
out += line(3.6, 24, 4.8, 24, "F.SilkS", 0.2) + line(4.2, 23.4, 4.2, 24.6, "F.SilkS", 0.2)
out += line(-4.8, 24, -3.6, 24, "F.SilkS", 0.2)
for num, x in (("1", 1.75), ("2", -1.75)):
    out += f'\t(pad "{num}" smd roundrect (at {x} 24) (size 2 3) (layers "F.Cu" "F.Mask") (roundrect_rratio 0.2))\n'
out += f'''	(model "${{KIPRJMOD}}/../../lib/ChessBoard.3dshapes/GSPK351607BOX-8R1W-L100.step"
		(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))
)
'''
path = os.path.join(sys.argv[1] if len(sys.argv) > 1 else paths.PRETTY, NAME + ".kicad_mod")
open(path, "w", newline="\n").write(out)
print("wrote", path)
