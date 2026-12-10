"""link_pieces.py <A1-D4 .kicad_pcb> <tile> <out.json> [cut] -- the user's hand routing of the link lines
next to the U5 group on A1-D4 (everything below y = CUT), moved onto another tile with the same
transform copy_route.py used for the bus and the U5 group. KiCad's Python.

The pieces end in the U5 group's resistors (R6-R10), which copy_route.py placed as on A1-D4, so
their nets carry over unchanged. Their top ends are left for astar_route.py to join to J3/U6.
Output: {"extra": [...], "extra_vias": [...]} in astar_route.py's job format.
"""
import json, sys
import pcbnew

SRC, TILE, OUT = sys.argv[1:4]
CUT = float(sys.argv[4]) if len(sys.argv) > 4 else 33.5   # A1-D4 y; above it the routing belongs to A1-D4's own J3 corner
TM = pcbnew.ToMM
XF = {"E1-H4": (1, -24.0, 1, 0.0), "E5-H8": (-1, 264.0, -1, 264.0), "A5-D8": (-1, 288.0, -1, 264.0)}
sx, dx, sy, dy = XF[TILE]
NETS = {"LINK_SCLK", "LINK_MOSI", "LINK_MISO", "LINK_CS", "LINK_RDCS"}


def tp(x, y):
    return [round(sx * x + dx, 4), round(sy * y + dy, 4)]


S = pcbnew.LoadBoard(SRC)
extra, vias = [], []
for t in S.GetTracks():
    n = t.GetNetname()
    if n not in NETS:
        continue
    if t.GetClass() == "PCB_VIA":
        x, y = TM(t.GetPosition().x), TM(t.GetPosition().y)
        if y >= CUT and x > 200:
            vias.append({"net": n, "x": tp(x, y)[0], "y": tp(x, y)[1]})
        continue
    a = [TM(t.GetStart().x), TM(t.GetStart().y)]; b = [TM(t.GetEnd().x), TM(t.GetEnd().y)]
    if max(a[1], b[1]) < CUT or min(a[0], b[0]) < 200:
        continue
    if a[1] > b[1]:
        a, b = b, a
    if a[1] < CUT:          # clip the part above the cut
        k = (CUT - a[1]) / (b[1] - a[1])
        a = [a[0] + (b[0] - a[0]) * k, CUT]
    if abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6:
        continue
    extra.append({"net": n, "layer": "F" if t.GetLayer() == pcbnew.F_Cu else "B",
                  "width": round(TM(t.GetWidth()), 4), "pts": [tp(*a), tp(*b)]})
json.dump({"extra": extra, "extra_vias": vias}, open(OUT, "w"), indent=1)
print(f"{TILE}: {len(extra)} tracks, {len(vias)} vias")
