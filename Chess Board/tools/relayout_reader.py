"""Re-place the master reader (A2) with the ST25R100 turned 90 degrees, so its
SPI pins face east into the free band instead of south into the next coil's
keep-out. Placement only: no tracks are added. KiCad's Python.

    python relayout_reader.py <in.kicad_pcb> <out.kicad_pcb>

Then copy_reader_layout.py and copy_reader_routing.py (clear, copy) repeat it
on the other squares.

Chip at 90 degrees (A2 coil-centre coordinates, u east, v south, mm):
  north edge  VDD_A, AGD, RFI1, RFI2     -> antenna network above
  east edge   XTI, XTO, RESET, BSS, MOSI, SCLK -> crystal NE, bus exits east
  south edge  IRQ, MISO (SE corner), +3V3, VDD_D, VDD_AM -> cap row below
  west edge   VRD, VDD_DR, RFO1, RFO2    -> caps SW, RFO channel NW

Kept free for routing: a 1.3 mm channel west of the chip for RFO1/RFO2 to
run north, a strip between the chip and the inductors for the RF crossings,
everything east of the chip (bus) and south-east of it (IRQ, MISO).

Tracks: in every reader area the STM32-net traces are removed (they must now
leave east); in A2 every trace touching a moved part and all supply traces
are removed; then any trace left with an open end. Only the coil and the
antenna-network traces between parts that don't move (C103-C114, R101/R102,
coil pads) stay. No new traces are drawn.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import nfc_geom as G
import nfc_netlist as NL

MM, ToMM = pcbnew.FromMM, pcbnew.ToMM
CHIP = (0.0, 27.4, 90)

# ref: (u, v, "v" vertical | "h" horizontal | angle, pad-1 target pin of U101 or None)
PLACE = {
    "L101": (-0.9, 22.0, 90, None), "L102": (0.9, 22.0, 90, None),       # 1 mm up: room for RF crossings
    # south row under the chip, small cap nearest its pin, pad 1 (the rail) up
    "C128": (-0.30, 31.0, "v", "3"),    # +3V3 10n
    "C120": (-1.35, 31.0, "v", "5"),    # VDD_D 10n
    "C122": (-2.40, 31.0, "v", "6"),    # VDD_AM 10n
    "C116": (-3.45, 31.0, "v", "7"),    # VRD 10n
    "C115": (-4.50, 31.0, "v", "7"),    # VRD 2.2u
    "C121": (-5.55, 31.0, "v", "6"),    # VDD_AM 2.2u
    "C119": (-6.60, 31.0, "v", "5"),    # VDD_D 2.2u
    "C127": (-7.65, 31.0, "v", "3"),    # +3V3 1u
    # west of the chip, below the RFO exit
    "C118": (-3.60, 28.45, "h", "8"),   # VDD_DR 10n
    "C117": (-5.55, 28.45, "h", "8"),   # VDD_DR 2.2u
    # north-west, leaving a channel next to the chip for RFO1/RFO2
    "C124": (-4.90, 25.40, "h", "14"),  # VDD_A 10n
    "C123": (-6.85, 25.40, "h", "14"),  # VDD_A 2.2u
    "C126": (-4.90, 26.45, "h", "15"),  # AGD 10n
    "C125": (-6.85, 26.45, "h", "15"),  # AGD 1u
    # crystal north-east, next to XTI/XTO, above the bus exit
    "Y101": (4.40, 25.20, 180, None),
    "C101": (6.70, 25.20, "v", None),   # XTI load
    "C102": (7.75, 25.20, "v", None),   # XTO load
}

b = pcbnew.LoadBoard(sys.argv[1])
cx, cy = G.centre(1)
fps = {f.GetReference(): f for f in b.GetFootprints()}
P = lambda u, v: pcbnew.VECTOR2I(MM(cx + u), MM(cy + v))

moving = ["U101"] + list(PLACE)
old_pads = [(p.GetPosition(), p.GetNetCode(), p) for r in moving for p in fps[r].Pads()]

# 1. clear the reader areas. Kept: the coil, and the antenna-network traces
#    whose parts don't move (they're pruned below if left open). Removed on
#    every reader: the STM32 nets (they'll leave east now). Removed on A2:
#    everything touching a moving part, and all supply/local traces; the
#    other readers get A2's result through copy_reader_routing.py.
STM32 = {"SCLK", "MOSI", "MISO", "RD_RESET"} | {f"{p}_{sq}" for p in ("IRQ", "BSS") for sq in NL.SQUARES}
KEEP_LOCAL = {"ANT", "MAT1", "MAT2", "EMC1", "EMC2", "RFI1", "RFI2"}


def region(n, pad=(3, 2, 3, 3)):
    xs = [ToMM(fps[NL.reader_ref(n, q["ref"])].GetPosition().x) for q in NL.READER]
    ys = [ToMM(fps[NL.reader_ref(n, q["ref"])].GetPosition().y) for q in NL.READER]
    return min(xs) - pad[0], min(ys) - pad[1], max(xs) + pad[2], max(ys) + pad[3]


regions = {n: region(n) for n in range(1, 5)}
inside_n = lambda p, n: regions[n][0] <= ToMM(p.x) <= regions[n][2] and regions[n][1] <= ToMM(p.y) <= regions[n][3]
inside = lambda p: any(inside_n(p, n) for n in regions)
ends_of = lambda t: [t.GetPosition()] if t.GetClass() == "PCB_VIA" else [t.GetStart(), t.GetEnd()]

tracks = list(b.GetTracks())
gone = set()
for t in tracks:
    net = t.GetNetname()
    ends = ends_of(t)
    if net in STM32 and any(inside(e) for e in ends):
        gone.add(t.m_Uuid.AsString())
    elif any(p.HitTest(e) and p.GetNetCode() == t.GetNetCode() for e in ends for _, _, p in old_pads):
        gone.add(t.m_Uuid.AsString())
    elif any(inside_n(e, 1) for e in ends) and net != "GND" and net.split("/")[-1] not in KEEP_LOCAL:
        gone.add(t.m_Uuid.AsString())

static_pads = [p for f in b.GetFootprints() if f.GetReference() not in moving for p in f.Pads()]
while True:
    live = [t for t in tracks if t.m_Uuid.AsString() not in gone]
    more = set()
    for t in live:
        if t.GetClass() == "PCB_VIA" or (t.GetNetname().endswith("/ANT") and t.GetWidth() == MM(0.4)):
            continue
        for e in (t.GetStart(), t.GetEnd()):
            if not inside(e):
                continue
            on_pad = any(p.HitTest(e) and p.GetNetCode() == t.GetNetCode() for p in static_pads)
            on_track = any(o is not t and o.GetNetCode() == t.GetNetCode() and o.HitTest(e) for o in live)
            if not (on_pad or on_track):
                more.add(t.m_Uuid.AsString())
    for t in live:
        if t.GetClass() == "PCB_VIA" and inside(t.GetPosition()):
            joined = [o for o in live if o is not t and o.GetClass() != "PCB_VIA" and o.GetNetCode() == t.GetNetCode()
                      and t.HitTest(o.GetStart()) | t.HitTest(o.GetEnd())]
            if len(joined) < 2 and not any(p.HitTest(t.GetPosition()) for p in static_pads):
                more.add(t.m_Uuid.AsString())
    if not more - gone:
        break
    gone |= more
for t in tracks:
    if t.m_Uuid.AsString() in gone:
        b.Remove(t)
print(f"removed {len(gone)} tracks/vias (moved parts, STM32 nets in the reader areas, open ends)")

# 2. place the chip, then the rest
u = fps["U101"]
u.SetPosition(P(CHIP[0], CHIP[1]))
u.SetOrientationDegrees(CHIP[2])
pin = {p.GetNumber(): p.GetPosition() for p in u.Pads()}
for ref, (pu, pv, rot, target) in PLACE.items():
    f = fps[ref]
    f.SetPosition(P(pu, pv))
    if rot in ("v", "h"):
        options = (90, -90) if rot == "v" else (0, 180)
        best = None
        for a in options:
            f.SetOrientationDegrees(a)
            p1 = next(p for p in f.Pads() if p.GetNumber() == "1").GetPosition()
            goal = pin[target] if target else u.GetPosition()
            d = math.hypot(p1.x - goal.x, p1.y - goal.y)
            if best is None or d < best[0]:
                best = (d, a)
        f.SetOrientationDegrees(best[1])
    else:
        f.SetOrientationDegrees(rot)
pcbnew.SaveBoard(sys.argv[2], b)
print("placed U101 at 90 degrees and", len(PLACE), "parts around it")
