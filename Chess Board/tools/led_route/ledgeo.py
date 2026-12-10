"""Shared LED geometry for A1-D4 (page mm). LED frame: u = distance from the coil centre along the LED's
diagonal (outward), v = across it; pads: 1 DIN v +1.575, 2 VDD +0.45, 3 DOUT -0.575, 4 GND -1.575."""
import math
OFF = 16.25
U = OFF * math.sqrt(2)          # LED centre, 22.981
UP = U + 0.57                   # pad row centre
UL = U - 0.03 - 0.2 - 0.1 - 0.01   # outer lane: 0.2 mm track 0.21 from the pads = 22.641 (stubs)
UL2 = 21.83                         # inner lane: runs that pass the whole LED (0.23 from the outer slits' copper)
UV = 22.44                          # a via right in front of a pad (0.21 from the pads and from the inner lane)
PV = {"1": 1.575, "2": 0.45, "3": -0.575, "4": -1.575}
APO_S = 21.45                   # straight-side lane apothem
K = {1: (-1, -1), 2: (1, -1), 3: (1, 1), 4: (-1, 1)}
def coil(ref):
    n = int(ref[1:-2]); col, row = (n - 1) % 4, (n - 1) // 4
    return 69 + 50 * col, 45 + 50 * row
def frame(ref):
    k = int(ref[-2:]); cx, cy = coil(ref); sx, sy = K[k]; c = 1 / math.sqrt(2)
    e = (sx * c, sy * c); nv = (-e[1], e[0])
    f = lambda x, y: ((x - cx) * e[0] + (y - cy) * e[1], (x - cx) * nv[0] + (y - cy) * nv[1])
    g = lambda u, v: (cx + u * e[0] + v * nv[0], cy + u * e[1] + v * nv[1])
    return f, g
def pad(ref, num):
    return frame(ref)[1](UP, PV[str(num)])
CH = 0.54                           # stub chamfer (keeps 0.2 mm from the VDD / GND pad corners)
def dout_stub(side, lane=None):
    """pad 3 -> lane, heading -v (side -1) or +v (side +1); frame points"""
    lane = UL if lane is None else lane
    return [(UP, -0.575), (lane + CH, -0.575), (lane, -0.575 + CH * side)]
def din_stub(side, lane=None):
    """pad 1 -> lane, the lane run continuing +v (side +1) or -v (side -1); frame points, pad first"""
    lane = UL if lane is None else lane
    if side > 0: return [(UP, 1.575), (lane, 1.575 + (UP - lane))]
    return [(UP, 1.575), (lane + 0.3, 1.575), (lane, 1.275)]
