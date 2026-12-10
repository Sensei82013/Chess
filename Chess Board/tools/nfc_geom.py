"""Geometry of the NFC 2x2 test board, in one place (plain Python, mm).

Read by make_nfc_test.py (outline, silkscreen, coils), place_nfc_test.py
(placement) and route_nfc_test.py (coil fixes and keep-outs). Change a size
here and all three follow. Square size must match the tiles (make_boards.py).
"""
OFF = 20.0               # where the board sits on the KiCad page
SQ = 50.0                # square size, same as the tiles (was 55 until 2026-11-15)
N = 2                    # squares per side
MARGIN = 15.0            # border around the squares
SIZE = N * SQ + 2 * MARGIN          # 130 mm
CORNER_R = 4.0           # rounded board corners (the user's choice)

# Reader coil: circular spiral on B.Cu
COIL_R = 14.8            # centreline radius of the outer turn -> 30 mm across
COIL_TURNS = 4
COIL_W = 0.4             # track width
COIL_GAP = 0.4           # gap between turns
LEAD_HALF = 8            # coil ends sit this many degrees either side of south
VIA_D, VIA_DRILL = 0.6, 0.3

# Reader circuit area: bottom side, south of each coil
BLOCK_W, BLOCK_H, BLOCK_GAP = 22.5, 17.0, 1.5     # size; gap to the coil above
KEEPOUT_R = COIL_R + 1.7  # routing keep-out over a coil


def centre(n):
    """Page position of coil n (1..4 = a2, b2, a1, b1)."""
    i, j = (n - 1) % 2, (n - 1) // 2
    return OFF + MARGIN + i * SQ + SQ / 2, OFF + MARGIN + j * SQ + SQ / 2


def reader_origin(n):
    """Top-centre of reader n's area; nfc_netlist.py's (u, v) are measured from it."""
    cx, cy = centre(n)
    return cx, cy + COIL_R + BLOCK_GAP
