"""One place for the numbers the circuit boards, the CAD (make_robot_pawn.py) and the simulation share.
mm; origin = the piece's axis on the playing surface, x to the right, y forward, z up."""
import math

COIL_R, COIL_T, COIL_Z = 14.9, 0.6, 1.15                # coil board: radius, thickness, height of its underside
DRIVE_R, DRIVE_T, DRIVE_Z = 14.0, 1.0, 12.5             # drive board (its underside clears the 12 mm high wheels)
NOTCH_W, NOTCH_R = 5.4, 8.4                             # its two notches for the shell's screw bosses: width, inner radius
SCREWS = [(7.0, 8.6), (-7.0, -8.6)]                     # M2 from below, head sunk through the coil board
SCREW_HOLE = 2.1                                        # radius
WHEEL_SLOT = [(10.1, 12.85, 4.75), (12.8, 13.3, 3.3)]   # x0, x1, half length (two boxes, both sides)
LINE_LED = [(-8.3, 7.3), (8.3, -7.3)]                   # 3 mm red LEDs, lens down (front left, back right)
LINE_PT = [(-4.5, 8.6), (4.5, -8.6)]                    # 3 mm phototransistors beside them
FELT_T = 1.0                                            # self-adhesive felt under the coil board
LINE_SLOT_W = 3.2                                       # one slot in the coil board for each pair
PIN_PITCH = 2.54
TIE = 1.45                                               # the coils end this far short of their second pin (net tie)
CHG_PINS_Y, TAG_PINS_Y = -9.0, 9.0                      # the two coils' pins, at x = +-1.27
MOTOR_X = 8.6                                           # motor wire holes in the drive board, x = -+ this, along y
CAP_PITCH = 5.0

# charging coil: 3 turns on top + 3 below
CHG_R, CHG_W = (14.03, 14.29, 14.55), 0.13              # inner to outer
# tag coil: 4 turns on top + 4 below, rounded rectangle between the wheels
TAG_A, TAG_B, TAG_P, TAG_N, TAG_W, TAG_RC = 9.0, 4.6, 0.35, 4, 0.15, 1.6


def _bump(a):
    """0..1: how far the rim turns step in, at the back where their ends come together"""
    d = abs((a + 90 + 180) % 360 - 180)
    return 1.0 if d <= 16 else 0.0 if d >= 36 else 0.5 + 0.5 * math.cos(math.pi * (d - 16) / 20)


def charge_paths():
    """(top polyline, via, bottom polyline): pad 1 -> top, inner to outer -> via -> bottom, outer to inner -> pad 2"""
    DIP, J = 0.55, 7.0                                  # step in at the back; degrees used to change turn
    pt = lambda r, a: (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))
    top, bot = [(-PIN_PITCH / 2, CHG_PINS_Y)], []
    n = len(CHG_R)
    for k in range(n):
        a = 0.0 if k == 0 else -J
        a = max(a, 0.0)
        while a < 360 - J - 1e-6:
            top.append(pt(CHG_R[k] - DIP * _bump(-90 + a), -90 + a)); a += 3.0
        top.append(pt(CHG_R[k] - DIP, -90 - J))
    via = pt(CHG_R[-1] - DIP + 0.32, -90 - J + 1.8)
    top.append(via)
    bot.append(via)
    for k in reversed(range(n)):                        # below, the turn changes before it comes round to the via
        a = 0.0 if k == n - 1 else -8.0
        while a < 345 - 1e-6:
            bot.append(pt(CHG_R[k] - DIP * _bump(-90 + a), -90 + a)); a += 3.0
        bot.append(pt(CHG_R[k] - DIP * _bump(-105), -105))   # the last one leaves inwards here, before its own start
    bot.append((PIN_PITCH / 2, CHG_PINS_Y - TIE))
    return top, via, bot


def _turn(k):
    """turn k counter-clockwise from (-1, b) round to (+1, b)"""
    a, b, r = TAG_A - TAG_P * k, TAG_B - TAG_P * k, TAG_RC
    p = [(-1.0, b)]
    for cx, cy, t0 in ((r - a, b - r, 90), (r - a, r - b, 180), (a - r, r - b, 270), (a - r, b - r, 0)):
        p += [(cx + r * math.cos(math.radians(t0 + t)), cy + r * math.sin(math.radians(t0 + t))) for t in range(0, 91, 15)]
    return p + [(1.0, b)]


def tag_paths():
    top = [(-PIN_PITCH / 2, TAG_PINS_Y), (-PIN_PITCH / 2, TAG_B)]
    for k in range(TAG_N):
        top += _turn(k)[1:] if k == 0 else _turn(k)
    via = (0.0, TAG_B - TAG_P * (TAG_N - 1) - 0.75)
    top.append(via)
    bot = [via]
    for k in reversed(range(TAG_N)):
        bot += _turn(k) if k else _turn(k)[:-1]
    bot += [(PIN_PITCH / 2, TAG_B), (PIN_PITCH / 2, TAG_PINS_Y - TIE)]
    return top, via, bot


def turn_gap(path, w):
    """smallest copper gap between parts of one coil layer that are not neighbours along the path (DRC can't see
    this: it is all one net). Neighbours = less than 4 track widths of copper apart along the track."""
    P = []; run = 0.0
    for a, b in zip(path, path[1:]):
        d = math.dist(a, b); n = max(1, int(d / 0.06))
        P += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, run + d * i / n) for i in range(n)]; run += d
    cell = {}
    for p in P:
        cell.setdefault((int(p[0] // 0.5), int(p[1] // 0.5)), []).append(p)
    best = (9.0, None)
    for p in P:
        i, j = int(p[0] // 0.5), int(p[1] // 0.5)
        for q in (q for di in (-1, 0, 1) for dj in (-1, 0, 1) for q in cell.get((i + di, j + dj), ())):
            if q[2] - p[2] > 1.2:
                d = math.dist(p[:2], q[:2])
                if d < best[0]:
                    best = (d, (round(p[0], 2), round(p[1], 2)))
    return best[0] - w, best[1]


if __name__ == "__main__":
    for n, (t, v, b), w in (("charge", charge_paths(), CHG_W), ("tag", tag_paths(), TAG_W)):
        L = sum(math.dist(p, q) for x in (t, b) for p, q in zip(x, x[1:]))
        print(n, "length %.0f mm" % L, "top gap %.3f at %s" % turn_gap(t, w), "bottom gap %.3f at %s" % turn_gap(b, w))
        gv = min(math.dist(v, p) for x in (t[:-3], b[3:]) for p in x) - 0.25 - w / 2
        print("   via to the other turns: %.3f" % gv)
