"""How well could a self-moving piece find its place on a square? Numbers behind the sensor choice in
CAD/Pieces/Pawn/SENSORS.md. Calculated, NOT measured.

    python "Chess Board/tools/nfc_sim/piece_position.py"

1. coupling of the tag and charging coils to the tile coil against sideways offset (what the reader or the piece can use
   to find a square's centre), 2. what a Hall sensor or compass would see of the magnets already in the base, 3. gyro heading error,
4. how much of a light sensor's view one printed line fills compared with the edge between two squares.
"""
import math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import piece_link as pl                                                # noqa: E402
import piece_geom as pg                                                # noqa: E402

tile = [pl.ring(r) for r in pl.R_TILE]
moved = lambda loops, dx, dy: [p + np.array([dx, dy, 0]) for p in loops]
tag0 = [np.array([(x, y, pl.GAP + z) for x, y in pg._turn(k)] + [(*pg._turn(k)[0], pl.GAP + z)]) for z in (0, pl.PCB_T) for k in range(pg.TAG_N)]
chg0 = pl.charge_loops()


def centre():
    print("1. coupling against offset from the square's centre (1.00 = centred)")
    print("   offset mm    tag, sideways (x)   tag, forward (y)   charging coil   reader's signal ~ tag^2 (worst axis)")
    t0, c0 = pl.mutual(tile, tag0), pl.mutual(tile, chg0)
    out = {}
    for d in (0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 25):
        tx, ty = pl.mutual(tile, moved(tag0, d, 0)) / t0, pl.mutual(tile, moved(tag0, 0, d)) / t0
        c = pl.mutual(tile, moved(chg0, d, 0)) / c0
        out[d] = (tx, ty, c)
        print("   %5d %16.3f %18.3f %17.3f %17.3f" % (d, tx, ty, c, min(tx, ty) ** 2 if min(tx, ty) > 0 else 0))
    return out


M = 1.28 * math.pi * 3e-3 ** 2 * 3e-3 / (4e-7 * math.pi)              # A m2: one DIYMAG 6 x 3 mm disc, N35-38 class (Br taken as 1.28 T)
SENSE_Z = 14.0                                                         # mm above the playing surface: the top of the drive board
MAG_Z = -5.3                                                           # middle of a base magnet: its top is 3.8 mm under the playing surface


def magnets(polarity=1):
    """base magnets that matter: one under each of the tiles' L2-L5 (a corner of every square) and the centre post's 4 stacks of two.
    Playing-area mm, a1's outer corner = (0, 0)"""
    q = [(x, y, MAG_Z, M * polarity) for x in (50, 150, 250, 350) for y in (50, 150, 250, 350)]
    return q + [(200 + sx * 5.6, 200 + sy * 6.9, MAG_Z - 1.5, 2 * M * polarity) for sx in (1, -1) for sy in (1, -1)]


def field(x, y, z, mags):
    """uT, dipoles standing upright"""
    B = np.zeros(3)
    for mx, my, mz, m in mags:
        r = np.array([x - mx, y - my, z - mz]) * 1e-3; n = np.linalg.norm(r)
        B += 1e-7 * m * (3 * r * r[2] / n ** 5 - np.array([0, 0, 1]) / n ** 3)
    return B * 1e6


def compass():
    print("\n2. magnetism at the drive board (%.0f mm up), uT. Earth: about 20-25 level, 45 downwards" % SENSE_Z)
    mags = magnets(); lv = []
    for i in range(8):
        for j in range(8):
            B = field(25 + 50 * i, 25 + 50 * j, SENSE_Z, mags); lv.append((math.hypot(B[0], B[1]), "abcdefgh"[i] + str(j + 1), math.degrees(math.atan2(B[1], B[0]))))
    lv.sort()
    print("   level field at the 64 square centres, from the base's magnets: %.0f (%s) to %.0f (%s), middle %.0f" % (lv[0][0], lv[0][1], lv[-1][0], lv[-1][1], lv[32][0]))
    a = lambda x, y: math.degrees(math.atan2(*field(x, y, SENSE_Z, mags)[1::-1]))
    w = max(abs((a(75 + dx, 125 + dy) - a(75, 125) + 180) % 360 - 180) for dx in (-3, 0, 3) for dy in (-3, 0, 3))
    print("   b3: direction shifts by up to %.0f deg if the piece stands 3 mm off centre; the Earth's own field shifts it by up to %.0f deg (fixed, can be learnt)" % (
        w, math.degrees(math.asin(min(1, 25 / field(75, 125, SENSE_Z, mags)[:2].__abs__().max())))))
    for d in (0, 5, 10, 15, 20, 25, 35):
        B = field(50 + d, 50, SENSE_Z, mags); print("   %2d mm from a square's corner magnet: level %5.0f, upright %5.0f" % (d, abs(B[0]), B[2]))
    for p in (1, 5):
        print("   the motors' own rotor magnets 12 mm away, if their field falls off like %d pole pair%s: about %.0f" % (p, "s" if p > 1 else "", 0.3e6 * (2 / 12) ** (p + 1) if p > 1 else 0.3e6 * (2 / 12) ** 3))


def gyro():
    print("\n3. gyro (LSM6DS3TR-C: noise 5 mdps/rtHz high-performance, offset zeroed for 0.5 s before a move)")
    n = 5e-3
    for T, turn in ((3, 90), (8, 180), (15, 360)):
        noise, bias = n * math.sqrt(T), n / math.sqrt(2 * 0.5) * T
        for scale, what in ((0.01, "as bought (+-1 %)"), (0.002, "calibrated (0.2 %)")):
            e = math.sqrt(noise ** 2 + bias ** 2 + (scale * turn) ** 2)
            print("   %2d s move turning %3d deg, scale %-18s: %.2f deg -> %.1f mm sideways after 100 mm, %.1f after 350" % (
                T, turn, what, e, 100 * math.sin(math.radians(e)), 350 * math.sin(math.radians(e))))


def light(view=(2.0, 3.0, 4.0)):
    print("\n4. light sensor: share of a round view that one 0.8 mm line fills, against a square's edge (always 100 %)")
    for d in view:
        r = d / 2; h = 0.4
        a = 2 * (h * math.sqrt(r * r - h * h) + r * r * math.asin(h / r)) / (math.pi * r * r)
        print("   view %.0f mm across: line changes the signal by %2.0f %% of black-to-white" % (d, 100 * a))


if __name__ == "__main__":
    centre(); compass(); gyro(); light()
