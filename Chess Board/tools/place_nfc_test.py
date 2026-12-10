"""Tidy the placement of the NFC 2x2 test board. Moves footprints only.

    python place_nfc_test.py <in.kicad_pcb> [<out.kicad_pcb>]

Run with KiCad's Python. Works on the board KiCad made with "Update PCB from
Schematic", so the links to the schematic are kept. Nothing is routed,
added or deleted. Close the board in KiCad before writing over it.

  - Reader parts go back to the cell layout in nfc_netlist.py, under each coil.
  - J2 (USB-C), U2 (regulator), U1 (STM32) and J1 (ST-Link header) stay where
    the user put them. Their small parts are pulled in next to the pins they
    serve.
  - Reference text of the small reader parts is hidden (it can't fit).
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import nfc_netlist as NL

MM = pcbnew.FromMM
src = sys.argv[1]
dst = sys.argv[2] if len(sys.argv) > 2 else src

from nfc_geom import reader_origin

b = pcbnew.LoadBoard(src)
fps = {f.GetReference(): f for f in b.GetFootprints()}


def put(ref, x, y, ang, hide_ref=False):
    f = fps[ref]
    if not f.IsFlipped():
        f.SetLayerAndFlip(pcbnew.B_Cu)
    f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    f.SetOrientationDegrees(ang)
    if hide_ref:
        f.Reference().SetVisible(False)


def pad_xy(ref, num):
    p = next(p for p in fps[ref].Pads() if p.GetNumber() == num).GetPosition()
    return pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)


def beside(ref, anchor_ref, anchor_pad, dist, along=0.0):
    """Put a 2-pad part `dist` mm outside anchor pad (away from the anchor's
    centre, snapped to an axis), turned so its pads sit side by side along
    the anchor's edge. `along` shifts it sideways."""
    c = fps[anchor_ref].GetPosition()
    cx, cy = pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
    px, py = pad_xy(anchor_ref, anchor_pad)
    if abs(px - cx) >= abs(py - cy):
        dx, dy = math.copysign(1, px - cx), 0
    else:
        dx, dy = 0, math.copysign(1, py - cy)
    put(ref, px + dx * dist - dy * along, py + dy * dist + dx * along, 90 if dy == 0 else 0)


# ---------------------------------------------------------------- readers
for n in range(1, 5):
    cx, y0 = reader_origin(n)
    for q in NL.READER:
        u, v, ang = q["uv"]
        put(NL.reader_ref(n, q["ref"]), cx + u, y0 + v, ang, hide_ref=q["ref"][0] in "CLR")

# ---------------------------------------------------------------- STM32
# U1 stays put. Pin numbers: 8 VDD, 7 VREF+, 12 NRST, 21 PA4 (LED).
beside("C1", "U1", "8", 2.0)             # 100n on VDD
beside("C3", "U1", "8", 3.5)             # 100n on VREF+ (next pin over)
beside("C2", "U1", "8", 5.2)             # 4.7u bulk
beside("C4", "U1", "12", 2.0, 0.6)       # 100n on NRST
beside("R3", "U1", "21", 2.4)            # LED resistor
beside("D1", "U1", "21", 5.0)

# ---------------------------------------------------------------- power
# J2 and U2 stay put. U2 pins: 1 IN, 2 GND (tab), 3 OUT. J2: A5/B5 = CC.
beside("C6", "U2", "1", 2.6)             # regulator input
beside("C7", "U2", "3", 2.6)             # regulator output
beside("R1", "J2", "A5", 2.4, -1.6)      # CC pull-downs
beside("R2", "J2", "B5", 4.0, 1.6)
u2 = fps["U2"].GetPosition()
ux, uy = pcbnew.ToMM(u2.x), pcbnew.ToMM(u2.y)
put("C5", ux, uy - 6.5, 0)               # 5 V bulk, between the connector and the regulator
put("JP1", ux - 7.5, uy - 3.0, 90)       # reader supply select, clear of the coil below
put("C8", ux - 7.5, uy - 7.0, 0)         # reader supply bulk

pcbnew.SaveBoard(dst, b)
print("placed", len(fps), "footprints ->", dst)
