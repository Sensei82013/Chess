"""Builds PCBs/product/Piece Drive/Piece Drive.kicad_pcb (placement, outline, silkscreen; no tracks) from the schematic's
netlist and piece_geom.py. KiCad's Python. route_piece_drive.sh routes it. Refuses to run over a routed board without -f."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import pcbnew, paths, piece_geom as g                                    # noqa: E401,E402
from board_util import MM, P, new_board, add_parts, arc, seg, silk, pour, fanout, finish, track   # noqa: E402

NAME = "Piece Drive"
pcb = os.path.join(paths.PRODUCT, NAME, NAME + ".kicad_pcb")
if os.path.exists(pcb) and pcbnew.LoadBoard(pcb).GetTracks() and "-f" not in sys.argv:
    sys.exit("the board has tracks: -f to start over")
ANG = math.degrees(math.atan2(g.LINE_PT[0][1] - g.LINE_LED[0][1], g.LINE_PT[0][0] - g.LINE_LED[0][0]))
PLACE = {
    # wires, supercapacitor, line sensors
    "J1": (0, g.CHG_PINS_Y, 90), "J2": (0, g.TAG_PINS_Y, 270), "J4": (-g.MOTOR_X, 0, 0), "J5": (g.MOTOR_X, 0, 180), "SC1": (0, 0, 0, "c"),
    "D4": (*g.LINE_LED[0], ANG + 90, "B"), "Q2": (*g.LINE_PT[0], ANG, "B"),
    "D5": (*g.LINE_LED[1], ANG - 90, "B"), "Q3": (*g.LINE_PT[1], ANG + 180, "B"),
    "J3": (-12.3, 0, 0),
    # controller
    "U1": (0, 4.7, 0), "C15": (-3.6, 5.1, 270), "C14": (-4.6, 5.5, 270), "C16": (-3.6, 2.88, 180),
    # motor drivers
    "U3": (-6.2, 2.2, 0), "U4": (-6.2, -1.6, 0), "C9": (-7.05, 3.98, 0), "C10": (-6.5, 0.3, 0), "C13": (-5.05, 3.98, 0),
    "U5": (6.2, -1.6, 180), "U6": (6.2, 2.2, 180), "C11": (6.92, -3.4, 180), "C12": (6.5, 0.3, 180), "C17": (4.95, -3.4, 180),
    # charging
    "C1": (-3.36, -10.2, 180), "D1": (-2.2, -5.0, 180), "D2": (2.2, -5.0, 0), "Q1": (-1.6, -12.0, 0), "U8": (3.35, -11.6, 0), "R1": (0.7, -11.15, 90),
    "C2": (-5.1, -4.45, 90), "C3": (0, -2.4, 0),
    # tag
    "U7": (0, 12.1, 180), "C4": (0, 10.57, 180), "C5": (-1.7, 12.0, 270), "R2": (-2.75, 12.0, 270), "R3": (1.8, 12.1, 90),
    # gyro, on the rim at 115 degrees; pins 5-7 look inwards
    "U9": (-5.07, 10.87, 25), "C18": (-7.14, 9.6, 125),
    # 5 V
    "L1": (12.17, 1.95, 270), "U2": (11.7, -1.5, 90), "C6": (11.8, -3.45, 180), "C7": (10.08, 1.25, 90), "C8": (10.08, 4.25, 90),
    "R4": (10.6, -4.65, 0), "R5": (10.15, -1.78, 90), "R6": (7.3, -4.72, 180),
    # sensor and status resistors
    "R9": (-10.3, 4.9, 180), "R7": (3.0, 11.75, 90), "R10": (10.6, -5.62, 0), "R8": (6.7, -10.6, 0), "D3": (-10.9, -4.6, 0), "R11": (-10.0, -6.0, 0),
}
b = new_board(NAME, thickness=g.DRIVE_T)
b.SetCopperLayerCount(4)          # In1 = ground plane, In2 = supercapacitor plane; signals on the outside
for l in (pcbnew.In1_Cu, pcbnew.In2_Cu):
    b.SetLayerType(l, pcbnew.LT_POWER)
fps = add_parts(b, NAME, PLACE)
# outline: a circle with two notches
half = math.degrees(math.asin(g.NOTCH_W / 2 / g.DRIVE_R)); a1, a2 = (math.degrees(math.atan2(y, x)) for x, y in g.SCREWS)
arc(b, g.DRIVE_R, a1 + half, a2 + 360 - half); arc(b, g.DRIVE_R, a2 + half, a1 - half)
for a in (a1, a2):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); w = g.NOTCH_W / 2
    q = [(r * c - k * s, r * s + k * c) for r, k in ((g.DRIVE_R * math.cos(math.radians(half)), -w), (g.NOTCH_R, -w), (g.NOTCH_R, w), (g.DRIVE_R * math.cos(math.radians(half)), w))]
    for u, v in zip(q, q[1:]):
        seg(b, u, v)
for r, f in fps.items():
    f.Reference().SetVisible(False)
ring = [(g.DRIVE_R * math.cos(math.radians(k)), g.DRIVE_R * math.sin(math.radians(k))) for k in range(0, 360, 6)]
pour(b, "GND", [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.B_Cu], ring); pour(b, "VCAP", [pcbnew.In2_Cu], ring)
VM = [(-10.7, 5.7), (-10.7, 4.3), (-8.7, 4.3), (-8.7, 0.0), (-6.0, 0.0), (-6.0, 1.5), (6.0, 1.5), (6.0, -4.3), (8.8, -4.3), (8.8, -2.7), (11.65, -2.7), (11.65, -0.2), (10.9, 0.4), (10.9, 5.5), (-4.2, 5.5), (-4.9, 4.1), (-6.3, 4.1), (-6.3, 5.7)]
pour(b, "VMOT", [pcbnew.In2_Cu], VM, prio=1)          # 5 V for the motors: an island in the supercapacitor plane
# short power runs laid by hand: net, width, points, via at the end, pads it serves
HAND = [
    ("VCAP", 0.25, [(-1.94, 5.2), (-3.2, 5.2), (-3.6, 5.58)], False, ("U1.3",)),
    ("GND", 0.25, [(-1.94, 4.7), (-0.85, 4.7)], True, ("U1.4",)),
    ("VCAP", 0.25, [(-5.25, 2.95), (-5.25, 3.7), (-5.53, 3.98)], False, ("U3.8",)), ("VCAP", 0.4, [(-5.53, 3.98), (-5.6, 4.72)], True, ("C13.1",)),
    ("VMOT", 0.25, [(-7.15, 2.95), (-7.15, 3.6), (-7.53, 3.98)], False, ("U3.1",)), ("VMOT", 0.25, [(-7.15, -0.85), (-7.15, 0.2)], False, ("U4.1",)),
    ("VMOT", 0.25, [(7.15, 1.45), (7.15, 0.4)], False, ("U6.1",)), ("VMOT", 0.25, [(7.15, -2.35), (7.15, -3.2)], False, ("U5.1",)),
    ("VMOT", 0.4, [(7.4, -3.4), (7.55, -3.97), (8.15, -3.97)], True, ("C11.1",)),
    ("VCAP", 0.3, [(12.2, -2.21), (12.2, -3.2)], False, ("U2.3",)), ("VCAP", 0.4, [(12.57, -3.45), (12.72, -2.58)], True, ("C6.1",)),
    ("VMOT", 0.3, [(11.2, -0.79), (11.2, -0.35), (10.4, 0.45)], False, ("U2.6",)),
    ("GND", 0.3, [(12.2, -0.79), (12.68, -0.35)], True, ("U2.4",)),
    ("Net-(U2-SW)", 0.35, [(11.7, -0.79), (11.7, 0.6)], False, ()),
    ("GND", 0.25, [(-4.684, 10.043), (-4.231, 10.254)], False, ("U9.6",)), ("/VTAG", 0.25, [(-6.441, 11.058), (-6.018, 10.152)], False, ()),
    ("VMOT", 0.2, [(8.15, -3.97), (9.4, -3.97), (10.09, -4.65), (10.09, -5.62)], False, ("R4.1", "R10.1")),
]
# the supercapacitor plane reaches the 5 V converter only between the VMOT island and D5: a track holds that neck open
NECK = [("VCAP", 0.45, [(4.6, -5.3), (5.6, -4.9), (6.2, -4.68), (9.2, -4.68), (10.0, -4.4), (12.0, -4.4)])]
for n, w, pts in NECK:
    track(b, pts, n, pcbnew.In2_Cu, w)
for t in b.GetTracks():
    t.SetLocked(True)
fanout(b, ("GND", "VCAP", "VMOT"), ep=("U3", "U4", "U5", "U6"), region={"VMOT": VM}, edge=g.DRIVE_R, pre=HAND, keep=NECK)
for p in list(fps["J3"].Pads()) + list(fps["SC1"].Pads()):
    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
silk(b, "COIL", 0, -7.42, 0.8); silk(b, "TAG", 4.2, 11.45, 0.8, 90)
for t, x, y, h, r in (("FRONT", 0, 11.4, 1.0, 0), ("COIL", 0, -7.0, 1.0, 0), ("TAG", 0, 7.0, 1.0, 0), ("L", -7.0, 0, 1.4, 0), ("R", 7.0, 0, 1.4, 0),
                      ("A+", -7.0, 2.7, 0.8, 0), ("B-", -7.0, -2.7, 0.8, 0), ("B-", 7.0, 2.7, 0.8, 0), ("A+", 7.0, -2.7, 0.8, 0), ("LED", -10.2, 5.2, 0.8, 0), ("PT", -4.6, 11.0, 0.8, 0),
                      ("LED", 10.4, -5.4, 0.8, 0), ("PT", 4.6, -11.0, 0.8, 0), ("V", -11.0, 2.54, 0.8, 0), ("IO", -10.9, 1.27, 0.8, 0), ("G", -11.0, 0, 0.8, 0), ("CK", -10.9, -1.27, 0.8, 0), ("RS", -10.9, -2.54, 0.8, 0)):
    silk(b, t, x, y, h, r, back=True)
finish(b, NAME)
