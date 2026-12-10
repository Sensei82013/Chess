"""make_wiring.py -- draw wiring/ad2-wiring.png and wiring/board-points.png (matplotlib).

Wire colours: Digilent's AD2 pinout (WaveForms doc/images/start3.pinout.png).
Pad positions: read from NFC Test 2x2.kicad_pcb on 2026-11-25 (top-view mm); the board is drawn
as seen from the BOTTOM (flipped left to right), which is the side you probe.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wiring")
COL = {"W1": "#E6C200", "1+": "#F2711C", "1-": "#F2711C", "2+": "#1F5FBF", "2-": "#1F5FBF", "GND": "#111111"}
NAME = {"W1": "W1  yellow", "1+": "1+  orange", "1-": "1-  orange/white", "2+": "2+  blue", "2-": "2-  blue/white",
        "GND": "ground  black"}


def wire(ax, pts, pin, lw=3.2):
    x, y = zip(*pts)
    ax.plot(x, y, color=COL[pin], lw=lw, solid_capstyle="round", zorder=2)
    if pin.endswith("-"):
        ax.plot(x, y, color="white", lw=lw * 0.45, ls=(0, (2.5, 2.5)), zorder=3)


def lead(ax, pts):
    x, y = zip(*pts)
    ax.plot(x, y, color="#555555", lw=1.6, zorder=2)


def dot(ax, x, y):
    ax.add_patch(Circle((x, y), 0.09, color="#222222", zorder=4))


def tag(ax, x, y, pin, ha="right"):
    ax.text(x, y, NAME[pin], ha=ha, va="center", fontsize=10, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=COL[pin], lw=2), zorder=5)


def resistor(ax, x, y, text):
    ax.add_patch(Rectangle((x - 0.7, y - 0.22), 1.4, 0.44, fc="white", ec="#222222", lw=1.6, zorder=4))
    ax.text(x, y + 0.45, text, ha="center", va="bottom", fontsize=9.5)


def cap(ax, x, y, text, vertical=False, left=False):
    if vertical:
        ax.add_patch(Rectangle((x - 0.35, y - 0.14), 0.7, 0.28, fc="white", ec="none", zorder=3))
        for d in (-0.14, 0.14):
            ax.plot([x - 0.38, x + 0.38], [y + d, y + d], color="#222222", lw=2.2, zorder=4)
        ax.text(x - 0.5 if left else x + 0.5, y, text, ha="right" if left else "left", va="center", fontsize=9.5)
    else:
        ax.add_patch(Rectangle((x - 0.14, y - 0.35), 0.28, 0.7, fc="white", ec="none", zorder=3))
        for d in (-0.14, 0.14):
            ax.plot([x + d, x + d], [y - 0.38, y + 0.38], color="#222222", lw=2.2, zorder=4)
        ax.text(x, y + 0.55, text, ha="center", va="bottom", fontsize=9.5)


def socket(ax, x, ytop, ybot, label):
    ax.add_patch(FancyBboxPatch((x - 0.25, ybot - 0.35), 0.9, ytop - ybot + 0.7, boxstyle="round,pad=0.05",
                                fc="#EDEDED", ec="#222222", lw=1.4, zorder=1))
    for y, s in ((ytop, "DUT+"), (ybot, "DUT-")):
        ax.add_patch(Circle((x, y), 0.14, fc="white", ec="#222222", lw=1.4, zorder=4))
        ax.text(x + 0.28, y, s, ha="left", va="center", fontsize=8.5, zorder=4)
    ax.text(x + 0.25, ybot - 0.75, label, ha="center", va="top", fontsize=10)


def panel(ax, title, sub):
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8.6)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(Rectangle((0.02, 0.02), 13.96, 8.56, fc="none", ec="#BBBBBB", lw=1))
    ax.text(0.3, 8.25, title, fontsize=13.5, fontweight="bold", va="top")
    ax.text(0.3, 7.55, sub, fontsize=10, va="top", color="#333333")


def connector(ax):
    top = ["1+", "2+", "GND", "V+", "W1", "GND", "T1", "0", "1", "2", "3", "4", "5", "6", "7"]
    bot = ["1-", "2-", "GND", "V-", "W2", "GND", "T2", "8", "9", "10", "11", "12", "13", "14", "15"]
    colours = ["#F2711C", "#1F5FBF", "#111111", "#D62728", "#E6C200", "#111111", "#999999"] + \
              ["#F49AC1", "#2CA02C", "#7B2D8E", "#7F4F24"] * 2
    ax.set_xlim(0, 30)
    ax.set_ylim(0, 4.4)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.text(0.2, 4.2, "AD2 flywire plug (as Digilent draws it). Bright = used here; faded = leave unconnected "
            "(V+ is a power output: keep it away from the board).", fontsize=11, va="top")
    for row, names, y in ((0, top, 2.35), (1, bot, 0.85)):
        for i, n in enumerate(names):
            used = n in ("1+", "2+", "1-", "2-", "W1") or (n == "GND" and i == 2)
            x = 1.0 + i * 1.9
            a = 1.0 if used else 0.22
            ax.add_patch(Rectangle((x - 0.75, y), 1.5, 1.0, fc=colours[i], ec="#222222", lw=1.2 if used else 0.5, alpha=a))
            if row == 1 and i not in (2, 5):
                ax.plot([x - 0.75, x + 0.75], [y + 0.5, y + 0.5], color="white", lw=3, alpha=a)
            ax.add_patch(Rectangle((x - 0.45, y + 0.2), 0.9, 0.6, fc="white", ec="none", alpha=0.9 if used else 0.5))
            ax.text(x, y + 0.5, {"GND": "GND"}.get(n, n), ha="center", va="center", fontsize=10,
                    fontweight="bold" if used else "normal", alpha=1 if used else 0.5)


def fixture_a(ax):
    panel(ax, "A  one-port fixture:  cal, coil, rfo", "Calibrate with the open / short / load tails in this same socket. Tape the wires down.")
    ya, yb = 5.2, 1.8
    lead(ax, [(3.6, ya), (11.0, ya)])
    resistor(ax, 7.0, ya, "R ref 49.9 ohm\n(any ~50 ohm)")
    for pin, y in (("W1", 5.9), ("1+", 4.5)):
        tag(ax, 2.9, y, pin)
        wire(ax, [(2.9, y), (3.7, y), (4.4, ya)], pin)
    dot(ax, 4.4, ya)
    tag(ax, 10.0, 6.35, "2+", ha="center")
    wire(ax, [(10.0, 6.1), (10.0, ya)], "2+")
    dot(ax, 10.0, ya)
    lead(ax, [(4.4, yb), (11.0, yb)])
    for pin, y, x in (("1-", 2.7, 4.8), ("2-", 1.8, 4.4), ("GND", 0.8, 4.8)):
        tag(ax, 2.9, y, pin)
        wire(ax, [(2.9, y), (3.7, y), (x, yb)], pin)
    dot(ax, 4.8, yb)
    socket(ax, 11.0, ya, yb, "2-pin socket\n(tails plug in here)")
    ax.text(4.5, ya - 0.35, "node A", fontsize=9, color="#555555")
    ax.text(9.0, ya - 0.35, "node B", fontsize=9, color="#555555")


def fixture_b(ax):
    panel(ax, "B  tank fixture:  q, shift", "Keep the coil tail at 2 cm or less. The coil tail moves from A to B.")
    y, yg = 5.2, 1.5
    lead(ax, [(3.6, y), (5.2, y)])
    cap(ax, 5.2, y, "5.6 pF")
    lead(ax, [(5.2, y), (11.0, y)])
    for pin, yy in (("W1", 5.9), ("1+", 4.5)):
        tag(ax, 2.9, yy, pin)
        wire(ax, [(2.9, yy), (3.2, yy), (3.9, y)], pin)
    dot(ax, 3.9, y)
    for x, t in ((6.5, "150 pF"), (7.9, "15 pF")):
        lead(ax, [(x, y), (x, yg)])
        cap(ax, x, 3.3, t, vertical=True, left=x < 7)
        dot(ax, x, y)
        dot(ax, x, yg)
    lead(ax, [(9.6, y), (9.6, 6.1)])
    cap(ax, 9.6, 5.9, "5.6 pF", vertical=True)
    lead(ax, [(9.6, 6.1), (9.6, 6.5)])
    tag(ax, 8.6, 6.55, "2+")
    wire(ax, [(8.6, 6.55), (9.6, 6.5)], "2+")
    dot(ax, 9.6, y)
    lead(ax, [(4.4, yg), (11.0, yg)])
    for pin, yy, x in (("1-", 2.4, 4.8), ("2-", 1.5, 4.4), ("GND", 0.6, 4.8)):
        tag(ax, 2.9, yy, pin)
        wire(ax, [(2.9, yy), (3.7, yy), (x, yg)], pin)
    dot(ax, 4.8, yg)
    socket(ax, 11.0, y, yg, "coil tail\n(DUT+ is node T)")
    ax.text(8.3, y - 0.35, "node T", fontsize=9, color="#555555")
    ax.text(6.0, 0.5, "capacitors: C0G / NP0 only", fontsize=10)


def coupling(ax):
    panel(ax, "C  coupling:  couple A2 B2", "From A: move 1+ to node B; take 2+ and 2- off the fixture onto the second coil's tail.\n"
          "Run once, swap the two blue wires, run again. Keep blue away from orange and yellow.")
    ya, yb = 4.9, 2.0
    tag(ax, 2.6, 5.6, "W1")
    wire(ax, [(2.6, 5.6), (3.1, 5.6), (3.5, ya)], "W1")
    lead(ax, [(3.5, ya), (7.0, ya)])
    resistor(ax, 4.7, ya, "R ref")
    tag(ax, 6.2, 6.0, "1+", ha="center")
    wire(ax, [(6.2, 5.75), (6.2, ya)], "1+")
    dot(ax, 6.2, ya)
    lead(ax, [(3.9, yb), (7.0, yb)])
    for pin, y, x in (("1-", 2.8, 4.3), ("GND", 1.2, 4.3)):
        tag(ax, 2.6, y, pin)
        wire(ax, [(2.6, y), (3.4, y), (x, yb)], pin)
    dot(ax, 4.3, yb)
    socket(ax, 7.0, ya, yb, "coil 1 tail\n(first square)")
    for y, pin in ((ya, "2+"), (yb, "2-")):
        ax.add_patch(Circle((10.0, y), 0.14, fc="white", ec="#222222", lw=1.4, zorder=4))
        tag(ax, 11.4, y, pin, ha="left")
        wire(ax, [(11.4, y), (10.15, y)], pin)
        ax.text(9.7, y, "pad 1" if pin == "2+" else "pad 2", ha="right", va="center", fontsize=9)
    ax.text(10.0, 0.9, "coil 2 tail pins\n(second square)\nnothing else on them", ha="center", va="center", fontsize=10)


def powered(ax):
    panel(ax, "D  powered board:  power, field   (W1 UNPLUGGED)", "No fixture. Flywires go straight to the board, on a pin or a short wire.")
    rows = [("step", "1+ orange", "2+ blue", "1- and 2-"),
            ("power", "U2 pin 1  (+5V)", "U2 pin 3  (+3V3)", "U2 tab  (GND)"),
            ("field: RFO", "L101 pad 1  (RFO1)", "L102 pad 1  (RFO2)", "GND"),
            ("field: RFI", "C113 pad 1  (RFI1)", "C114 pad 1  (RFI2)", "GND")]
    for i, row in enumerate(rows):
        y = 5.7 - i * 1.0
        for j, (x, t) in enumerate(zip((0.5, 3.4, 7.2, 11.0), row)):
            ax.text(x, y, t, fontsize=11, fontweight="bold" if i == 0 or j == 0 else "normal", va="center")
        ax.plot([0.4, 13.6], [y - 0.5, y - 0.5], color="#CCCCCC", lw=1)
    ax.text(0.5, 1.7, "RFO/RFI refs shown for A2. Other squares: see board-points.png.\n"
            "GND: any mounting-hole ring or the U2 tab.\n"
            "These pads are small and close together: do not bridge them with the pin while powered.\n"
            "At 13.56 MHz the flywires read LOW. Check the 6.0 V and 3 Vpp limits with a real scope.", fontsize=10.5, va="top")


def wiring():
    fig = plt.figure(figsize=(16, 13.2))
    gs = fig.add_gridspec(3, 2, height_ratios=[0.62, 1, 1], hspace=0.04, wspace=0.03, left=0.01, right=0.99, top=0.99, bottom=0.01)
    connector(fig.add_subplot(gs[0, :]))
    fixture_a(fig.add_subplot(gs[1, 0]))
    fixture_b(fig.add_subplot(gs[1, 1]))
    coupling(fig.add_subplot(gs[2, 0]))
    powered(fig.add_subplot(gs[2, 1]))
    fig.savefig(os.path.join(OUT, "ad2-wiring.png"), dpi=120)
    plt.close(fig)


# reader A2 pads, top-view board mm: ref -> (x, y, width, height); other readers are offset by 50 mm
A2 = {"AE101.1": (57.70, 77.80, 1.6, 2.0), "AE101.2": (62.30, 77.80, 1.6, 2.0),
      "R101": (57.20, 80.10, 1.6, 0.64), "R102": (62.80, 80.10, 1.6, 0.64),
      "L101.1": (59.10, 82.79, 0.95, 0.88), "L101.2": (59.10, 81.21, 0.95, 0.88),
      "L102.1": (60.90, 82.79, 0.95, 0.88), "L102.2": (60.90, 81.21, 0.95, 0.88),
      "C113.1": (53.75, 79.02, 0.62, 0.56), "C113.2": (53.75, 79.98, 0.62, 0.56),
      "C114.1": (66.25, 79.02, 0.62, 0.56), "C114.2": (66.25, 79.98, 0.62, 0.56)}
OTHERS = {"C103": (57.20, 82.20), "C104": (62.80, 82.20), "C105": (57.20, 81.15), "C106": (62.80, 81.15),
          "C107": (55.25, 81.15), "C108": (64.75, 80.10), "C109": (55.25, 80.10), "C110": (64.75, 81.15),
          "C111": (55.25, 79.05), "C112": (64.75, 79.05)}
OFFSET = {"A2": (0, 0), "B2": (50, 0), "A1": (0, 50), "B1": (50, 50)}


def mx(x):
    return 170.0 - x          # seen from the bottom: left and right swap


def board():
    fig = plt.figure(figsize=(18, 9.6))
    ax = fig.add_axes([0.005, 0.01, 0.485, 0.93])
    ax.set_xlim(14, 156)
    ax.set_ylim(156, 14)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Board seen from the BOTTOM: title text at the top, USB-C on the LEFT", fontsize=13, fontweight="bold")
    ax.add_patch(FancyBboxPatch((24, 24), 122, 122, boxstyle="round,pad=4", fc="#2E2A27", ec="#111111"))
    for x, y in ((28, 28), (142, 28), (28, 142), (142, 142)):
        ax.add_patch(Circle((x, y), 4.5, fc="#D9B72B"))
        ax.add_patch(Circle((x, y), 2.25, fc="white"))
    ax.text(85, 33, "gold rings = GND", color="white", ha="center", fontsize=11)
    n = {"A2": 1, "B2": 2, "A1": 3, "B1": 4}
    for sq, (dx, dy) in OFFSET.items():
        cx, cy = mx(60 + dx), 60 + dy
        for r in (15, 14.2, 13.4, 12.6):
            ax.add_patch(Circle((cx, cy), r, fc="none", ec="#8C7B6B", lw=1))
        ax.text(cx, cy, sq, color="white", ha="center", va="center", fontsize=26, fontweight="bold")
        ax.text(cx, cy + 7, f"reader {n[sq]}", color="#CCCCCC", ha="center", fontsize=10)
        for key, (x, y, w, h) in A2.items():
            col = "#FFD21F" if key.startswith("AE") else "#E24A33" if key.startswith("R1") else "#BBBBBB"
            ax.add_patch(Rectangle((mx(x + dx) - w / 2, y + dy - h / 2), w, h, fc=col, ec="none"))
        ax.add_patch(Rectangle((mx(62 + dx), 85.4 + dy), 4, 4, fc="#555555", ec="#AAAAAA"))
        ax.text(mx(60 + dx), 92.2 + dy, f"U{n[sq]}01", color="#DDDDDD", ha="center", fontsize=9)
    ax.add_patch(Rectangle((mx(90.7), 79.5), 11.4, 11.4, fc="#555555"))
    ax.text(mx(85), 85.2, "STM32\nU1", color="white", ha="center", va="center", fontsize=9)
    ax.add_patch(Rectangle((mx(91), 133), 11, 6.4, fc="#999999"))
    ax.text(mx(85.5), 143, "J1 ST-Link", color="white", ha="center", fontsize=9)
    ax.add_patch(Rectangle((mx(150), 88), 9, 9.6, fc="#DDDDDD"))
    ax.text(mx(145.5), 92.8, "J2\nUSB-C", color="black", ha="center", va="center", fontsize=9)
    for (x, y, w, h), t in (((136.75, 97.5, 2.0, 1.5), "pin 1  +5V"), ((136.75, 99.8, 2.0, 1.5), ""),
                            ((136.75, 102.1, 2.0, 1.5), "pin 3  +3V3"), ((130.45, 99.8, 2.0, 3.8), "tab GND")):
        ax.add_patch(Rectangle((mx(x) - w / 2, y - h / 2), w, h, fc="#FFD21F" if t else "#BBBBBB"))
        if t.startswith("pin"):
            ax.annotate(t, (mx(x), y), (27, 82) if "5V" in t else (22.5, 113), color="white", fontsize=10, fontweight="bold",
                        arrowprops=dict(arrowstyle="->", color="white"))
        elif t:
            ax.annotate(t, (mx(x), y), (27, 121), color="white", fontsize=10, fontweight="bold",
                        arrowprops=dict(arrowstyle="->", color="white"))
    ax.text(mx(133.6), 94, "U2", color="white", ha="center", fontsize=9)

    z = fig.add_axes([0.5, 0.27, 0.495, 0.67])
    z.set_xlim(mx(70.5), mx(49.5))
    z.set_ylim(86.2, 73.5)
    z.set_aspect("equal")
    z.axis("off")
    z.set_title("Zoom on reader A2 (every reader is the same), seen from the bottom", fontsize=13, fontweight="bold")
    z.add_patch(Rectangle((mx(70.5), 73.5), 21, 12.7, fc="#2E2A27"))
    for key, (x, y) in OTHERS.items():
        z.add_patch(Rectangle((mx(x) - 0.75, y - 0.31), 1.5, 0.62, fc="#6E655E"))
        z.text(mx(x), y, key, color="white", ha="center", va="center", fontsize=8)
    for key, (x, y, w, h) in A2.items():
        col = "#FFD21F" if key.startswith("AE") else "#E24A33" if key.startswith("R1") else "#C9C9C9"
        z.add_patch(Rectangle((mx(x) - w / 2, y - h / 2), w, h, fc=col, ec="#111111", lw=0.8))
        if key.startswith("R1"):
            z.text(mx(x), y, key, color="white", ha="center", va="center", fontsize=9, fontweight="bold")
        elif key.endswith(".1") or key.startswith("AE"):
            z.text(mx(x), y, key.split(".")[1], color="black", ha="center", va="center", fontsize=9, fontweight="bold")
    z.add_patch(Rectangle((mx(62), 85.3), 4, 1, fc="#555555"))
    z.text(mx(60), 85.8, "U101 (chip)", color="white", ha="center", va="center", fontsize=9)

    def call(text, xy, at, colour="#FFD21F"):
        z.annotate(text, (mx(xy[0]), xy[1]), (mx(at[0]), at[1]), color=colour, fontsize=10.5, fontweight="bold", ha="center", va="center",
                   arrowprops=dict(arrowstyle="->", color=colour, lw=1.6))

    call("AE101 pad 1\ncoil tail DUT+\n(coupling: 2+)", (57.2, 77.3), (53.3, 75.0))
    call("AE101 pad 2\ncoil tail DUT-\n(coupling: 2-)", (62.8, 77.3), (66.7, 75.0))
    call("R101: LIFT\nfor coil, q, couple", (57.0, 79.8), (51.9, 77.1), "#FF8A75")
    call("R102: LIFT", (63.0, 79.8), (68.2, 77.1), "#FF8A75")
    call("L101 pad 1 = RFO1\nrfo DUT+ / field 1+", (59.1, 83.1), (53.8, 84.5), "white")
    call("L102 pad 1 = RFO2\nrfo DUT- / field 2+", (60.9, 83.1), (66.3, 84.5), "white")
    call("C113 pad 1\nRFI1", (53.75, 78.9), (51.4, 80.9), "#9BD1FF")
    call("C114 pad 1\nRFI2", (66.25, 78.9), (68.8, 80.9), "#9BD1FF")

    t = fig.add_axes([0.5, 0.01, 0.495, 0.25])
    t.axis("off")
    head = ["square", "coil pads", "LIFT", "RFO1 / RFO2 (pad 1)", "RFI1 / RFI2 (pad 1)", "match: EMC, series, parallel"]
    rows = [[sq, f"AE{i}01", f"R{i}01 R{i}02", f"L{i}01 / L{i}02", f"C{i}13 / C{i}14",
             f"C{i}03-04, C{i}05-06, C{i}07-10"] for sq, i in (("A2", 1), ("B2", 2), ("A1", 3), ("B1", 4))]
    tb = t.table(cellText=rows, colLabels=head, loc="center", cellLoc="center", colWidths=[0.08, 0.11, 0.15, 0.2, 0.2, 0.27])
    tb.auto_set_font_size(False)
    tb.set_fontsize(10.5)
    tb.scale(1, 1.7)
    fig.savefig(os.path.join(OUT, "board-points.png"), dpi=120)
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    wiring()
    board()
    print("written to", OUT)
