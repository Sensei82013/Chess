"""Reader escape template: B.Cu from the ST25R100's SPI pins to five lanes at TAP pitch."""
from geom import *

FILES = "ABCD"
# lane y (A4 cell, k=0) once fanned out, top -> bottom
LANE_Y = {"RD_RESET": 72.3, "BSS": 72.95, "MOSI": 73.6, "SCLK": 74.25, "MISO": 74.9}
PORT_X = 79.0           # lanes are straight east of this x (A4 cell)


def square(c, k):
    return f"{FILES[c]}{4 - k}"


def lane_net(name, c, k):
    return f"BSS_{square(c, k)}" if name == "BSS" else name


def lanes(c, k):
    """{net: y} of the reader's lanes in board coordinates."""
    return {lane_net(n, c, k): y + 50 * k for n, y in LANE_Y.items()}


def escape(c, k):
    ox, oy = 50 * c, 50 * k
    # 4 east-side pins: bundle east, 45 deg jog down 0.45 (clears XTO at y 72.15), east
    cen = [(70.963 + ox, 72.9 + oy), (71.9 + ox, 72.9 + oy), (72.35 + ox, 73.35 + oy), (77.6 + ox, 73.35 + oy)]
    names = ["RD_RESET", "BSS", "MOSI", "SCLK"]
    offs = [-0.75, -0.25, 0.25, 0.75]
    ends = {}
    for nm, d in zip(names, offs):
        p = offset_path(cen, d)
        ends[nm] = p
    # MISO from the south-side pad (the user's test-board escape), up to 74.6
    miso = [(69.75 + ox, 74.362 + oy), (69.75 + ox, 74.791 + oy), (70.035 + ox, 75.076 + oy),
            (73.0 + ox, 75.076 + oy), (73.476 + ox, 74.6 + oy), (77.6 + ox, 74.6 + oy)]
    ends["MISO"] = miso
    # fan 0.5 -> TAP pitch between x 77.6 and the port
    order = ["RD_RESET", "BSS", "MOSI", "SCLK", "MISO"]
    ys0 = [ends[n][-1][1] for n in order]
    ys1 = [LANE_Y[n] + oy for n in order]
    paths, endx = fan(ys0, ys1, 77.6 + ox, axis="x", sign=1, minc=0.36)
    assert endx <= PORT_X + ox + 1e-6, endx
    for nm, pth in zip(order, paths):
        full = ends[nm][:-1] + to_xy(pth, "x") + [(PORT_X + ox, LANE_Y[nm] + oy)]
        poly(lane_net(nm, c, k), "B", full)


if __name__ == "__main__":
    for c in range(4):
        for k in range(4):
            escape(c, k)
    dump("route_stage1.json")
