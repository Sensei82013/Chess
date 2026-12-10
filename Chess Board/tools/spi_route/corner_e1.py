"""corner_e1.py -- hand layout of E1-H4's link corner (J3 -> U6 -> five F.Cu lanes at x = 38), as astar_route.py extras.

U6 is turned 180 deg so its CS pin faces J3.8 (one B.Cu stub) and its GND pin faces east into open pour;
D2 sits under J3.5. J3.2/J3.6/J3.8 drop to vias under the top row, J3.1/J3.7 to vias over the bottom
row; every U6 signal pin has its own via. The lanes leave east at y 21.0 SCLK, 21.65 RDCS, 22.3 CS,
22.95 MISO, 23.6 MOSI, clear of e4's F.Cu keep-out (flat at y 24, diagonal x + y = 60.3).
"""
import json, sys
X_END = 38.0
moves = [{"ref": "D2", "x": 25.5, "y": 35.0, "rot": 180}, {"ref": "U6", "x": 33.5, "y": 23.0, "rot": 180}]
V = [("LINK_MISO", 21.8, 24.5), ("LINK_RDCS", 26.88, 24.55), ("LINK_CS", 29.42, 24.5), ("LINK_SCLK", 21.8, 29.5),
     ("LINK_MOSI", 29.42, 29.5), ("LINK_RDCS", 31.2, 21.65), ("LINK_SCLK", 34.64, 21.0), ("LINK_MISO", 32.36, 24.95),
     ("LINK_MOSI", 34.64, 24.95)]
B = [("LINK_MISO", [[21.8, 22.1], [21.8, 24.5]]), ("LINK_MISO", [[32.36, 23.95], [32.36, 24.95]]),
     ("LINK_RDCS", [[26.88, 22.1], [26.88, 24.55]]), ("LINK_RDCS", [[32.36, 22.05], [31.2, 21.65]]),
     ("LINK_CS", [[29.42, 22.1], [29.42, 24.5]]), ("LINK_CS", [[29.42, 23.0], [32.36, 23.0]]),
     ("LINK_SCLK", [[21.8, 31.7], [21.8, 29.5]]), ("LINK_SCLK", [[34.64, 22.05], [34.64, 21.0]]),
     ("LINK_MOSI", [[29.42, 31.7], [29.42, 29.5]]), ("LINK_MOSI", [[34.64, 23.95], [34.64, 24.95]])]
F = [("LINK_SCLK", [[21.8, 29.5], [20.85, 28.55], [20.85, 21.15], [21.0, 21.0], [X_END, 21.0]]),
     ("LINK_RDCS", [[26.88, 24.55], [26.88, 22.3], [27.53, 21.65], [X_END, 21.65]]),
     ("LINK_CS", [[29.42, 24.5], [31.62, 22.3], [X_END, 22.3]]),
     ("LINK_MISO", [[21.8, 24.5], [22.45, 25.15], [32.16, 25.15], [32.36, 24.95], [34.36, 22.95], [X_END, 22.95]]),
     ("LINK_MOSI", [[29.42, 29.5], [33.97, 24.95], [34.64, 24.95], [35.99, 23.6], [X_END, 23.6]])]
out = {"moves": moves,
       "extra": [{"net": "+5V", "layer": "B", "width": 0.6, "pts": [[26.88, 31.7], [26.9, 35.0]]}]
                + [{"net": n, "layer": "B", "pts": p} for n, p in B] + [{"net": n, "layer": "F", "pts": p} for n, p in F],
       "extra_vias": [{"net": n, "x": x, "y": y} for n, x, y in V],
       "lanes": {"LINK_SCLK": 21.0, "LINK_RDCS": 21.65, "LINK_CS": 22.3, "LINK_MISO": 22.95, "LINK_MOSI": 23.6}, "x_end": X_END}
json.dump(out, open(sys.argv[1], "w"), indent=1)
