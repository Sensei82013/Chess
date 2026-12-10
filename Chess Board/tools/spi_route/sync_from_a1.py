"""sync_from_a1.py <A1-D4 .kicad_pcb> <target .kicad_pcb> <tile> <out .kicad_pcb> [--dry] -- make a tile's
copper match A1-D4's where the tiles are images of each other. KiCad's Python.

The other tiles are A1-D4 shifted (E1-H4) or turned 180 deg (E5-H8, A5-D8; see copy_route.py), so
inside the squares and the S border of A1-D4 (page x 44-244, y 20-244) every track and via of
A1-D4 has an exact place on the other tile. This removes the target's tracks/vias there that
A1-D4 doesn't have and adds the ones it lacks, net by net (reader nets and chip selects renamed
square by square). Left alone: +5V and the LINK_* nets (they differ per tile), nets the
target doesn't have (the master's ESP32, USB, audio), items crossing the region's edge, and two
boxes round the J3/U6/D2 corners (A1-D4's own and the one the other tiles' J3 maps onto).
Footprint positions in the region are compared too; with --move-parts a part A1-D4 moved is
moved the same way. Run refill.py on the result in a new process, then DRC.
"""
import collections, os, re, sys
import pcbnew

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import tile_netlist as TN

SRC, DST, TILE, OUT = sys.argv[1:5]
DRY = "--dry" in sys.argv
MOVE = "--move-parts" in sys.argv
MM, TM = pcbnew.FromMM, pcbnew.ToMM
XF = {
    "E1-H4": (1, -24.0, 1, 0.0, 0, "abcd", "efgh", {1: 1, 2: 2, 3: 3, 4: 4}),
    "E5-H8": (-1, 264.0, -1, 264.0, 180, "abcd", "hgfe", {1: 8, 2: 7, 3: 6, 4: 5}),
    "A5-D8": (-1, 288.0, -1, 264.0, 180, "abcd", "dcba", {1: 8, 2: 7, 3: 6, 4: 5}),
}
sx, dx, sy, dy, ROT, F_FROM, F_TO, RANK = XF[TILE]
REGION = (44.0, 19.5, 244.5, 244.5)                       # A1-D4 page coordinates
EXCL = [(43.0, 19.0, 70.0, 46.0), (210.0, 19.0, 245.0, 47.0)]


def tp(x, y):
    return sx * x + dx, sy * y + dy


def inv(x, y):
    return (x - dx) / sx, (y - dy) / sy


def inside(x, y):
    if not (REGION[0] <= x <= REGION[2] and REGION[1] <= y <= REGION[3]):
        return False
    return not any(a <= x <= c and b <= y <= d for a, b, c, d in EXCL)


def sq_map(sq):
    f, r = sq[0].lower(), int(sq[1])
    return F_TO[F_FROM.index(f)].upper() + str(RANK[r])


SRC_SQ = {s: n for n, s, _, _ in TN.tile_squares(0, 1)}
c, r = next((cc, rr) for n, cc, rr in TN.TILES if n == TILE)
DST_SQ = {s: n for n, s, _, _ in TN.tile_squares(c, r)}
N_MAP = {SRC_SQ[s]: DST_SQ[sq_map(s)] for s in SRC_SQ}     # reader index on A1-D4 -> on the target


def net_map(n):
    if n.startswith("BSS_") or n.startswith("IRQ_"):
        return n[:4] + sq_map(n[4:])
    m = re.match(r"^/([A-H][1-8])/(.*)$", n)
    if m:
        return f"/{sq_map(m.group(1))}/{m.group(2)}"
    return n


def ref_map(ref):
    m = re.match(r"^([A-Z]+)(\d+)$", ref)
    if not m or len(m.group(2)) < 3:
        return ref                                        # root parts keep their reference
    n, k = int(m.group(2)[:-2]), m.group(2)[-2:]
    return f"{m.group(1)}{N_MAP[n]}{k}"


def skip_net(n):
    return (not n or n.startswith("LINK_") or n == "+5V" or n.startswith("unconnected-"))


S = pcbnew.LoadBoard(SRC)
D = pcbnew.LoadBoard(DST)
dnets = set(str(k) for k in D.GetNetsByName().keys())


def r2(v):
    return round(v, 4)          # 0.1 um: the user's hand nudges are a few um, keep them


def key_track(layer, net, a, b, w):
    a, b = (r2(a[0]), r2(a[1])), (r2(b[0]), r2(b[1]))
    return ("T", layer, net, min(a, b), max(a, b), r2(w))


def key_via(net, p, w, d):
    return ("V", net, (r2(p[0]), r2(p[1])), r2(w), r2(d))


# ---- what A1-D4 has in the region, in target coordinates
want = {}
for t in S.GetTracks():
    n = t.GetNetname()
    if skip_net(n):
        continue
    nm = net_map(n)
    if nm not in dnets:
        continue
    if t.Type() == pcbnew.PCB_VIA_T:
        p = (TM(t.GetPosition().x), TM(t.GetPosition().y))
        if not inside(*p):
            continue
        q = tp(*p)
        want[key_via(nm, q, TM(t.GetWidth(pcbnew.F_Cu)), TM(t.GetDrill()))] = ("V", nm, q, t.GetWidth(pcbnew.F_Cu), t.GetDrill())
    elif t.Type() == pcbnew.PCB_TRACK.__class__ or t.GetClass() == "PCB_TRACK":
        a = (TM(t.GetStart().x), TM(t.GetStart().y)); b = (TM(t.GetEnd().x), TM(t.GetEnd().y))
        if not (inside(*a) and inside(*b)):
            continue
        qa, qb = tp(*a), tp(*b)
        L = S.GetLayerName(t.GetLayer())
        want[key_track(L, nm, qa, qb, TM(t.GetWidth()))] = ("T", nm, qa, qb, t.GetWidth(), t.GetLayer())
    else:
        raise SystemExit("arc tracks are not handled")

# ---- what the target has in the region (same nets: those A1-D4 can have there)
have = {}
for t in D.GetTracks():
    n = t.GetNetname()
    if skip_net(n):
        continue
    if t.Type() == pcbnew.PCB_VIA_T:
        p = (TM(t.GetPosition().x), TM(t.GetPosition().y))
        if not inside(*inv(*p)):
            continue
        have[key_via(n, p, TM(t.GetWidth(pcbnew.F_Cu)), TM(t.GetDrill()))] = t
    else:
        a = (TM(t.GetStart().x), TM(t.GetStart().y)); b = (TM(t.GetEnd().x), TM(t.GetEnd().y))
        if not (inside(*inv(*a)) and inside(*inv(*b))):
            continue
        have[key_track(D.GetLayerName(t.GetLayer()), n, a, b, TM(t.GetWidth()))] = t

remove = [k for k in have if k not in want]
add = [k for k in want if k not in have]
stat = collections.Counter()
for k in remove:
    stat[(k[2] if k[0] == "T" else k[1], "-")] += 1
for k in add:
    stat[(k[2] if k[0] == "T" else k[1], "+")] += 1
by_net = collections.defaultdict(lambda: [0, 0])
for (n, s), v in stat.items():
    by_net[n][0 if s == "-" else 1] += v
print(f"{TILE}: region items A1-D4 {len(want)}, target {len(have)}; remove {len(remove)}, add {len(add)}")
for n, (rm, ad) in sorted(by_net.items(), key=lambda kv: -(kv[1][0] + kv[1][1]))[:40]:
    print(f"   {n:22s} -{rm:4d} +{ad:4d}")

# ---- footprints in the region
moves = []
for fs in S.GetFootprints():
    p = (TM(fs.GetPosition().x), TM(fs.GetPosition().y))
    if not inside(*p):
        continue
    ref = ref_map(fs.GetReference())
    fd = D.FindFootprintByReference(ref)
    if fd is None:
        continue
    q = tp(*p)
    pd = (TM(fd.GetPosition().x), TM(fd.GetPosition().y))
    rot_want = (fs.GetOrientationDegrees() + ROT) % 360
    if abs(pd[0] - q[0]) > 0.01 or abs(pd[1] - q[1]) > 0.01 or abs(((fd.GetOrientationDegrees() - rot_want) + 180) % 360 - 180) > 0.1 \
            or fd.GetLayer() != fs.GetLayer():
        moves.append((fs.GetReference(), ref, pd, q, fd.GetOrientationDegrees(), rot_want))
print(f"   parts placed differently from A1-D4: {len(moves)}")
for m in moves[:30]:
    print(f"     {m[0]} -> {m[1]}: target ({m[2][0]:.2f},{m[2][1]:.2f}) rot {m[4]:.0f}; A1-D4 maps to ({m[3][0]:.2f},{m[3][1]:.2f}) rot {m[5]:.0f}")

if DRY:
    sys.exit(0)
if MOVE:
    for src_ref, ref, pd, q, _, rw in moves:
        fd = D.FindFootprintByReference(ref)
        fd.SetPosition(pcbnew.VECTOR2I(MM(q[0]), MM(q[1])))
        fd.SetOrientationDegrees(rw)
for k in remove:
    D.Remove(have[k])
for k in add:
    w = want[k]
    if w[0] == "V":
        v = pcbnew.PCB_VIA(D)
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetPosition(pcbnew.VECTOR2I(MM(w[2][0]), MM(w[2][1])))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetDrill(w[4]); v.SetWidth(pcbnew.F_Cu, w[3])
        v.SetNet(D.FindNet(w[1])); D.Add(v)
    else:
        t = pcbnew.PCB_TRACK(D)
        t.SetStart(pcbnew.VECTOR2I(MM(w[2][0]), MM(w[2][1]))); t.SetEnd(pcbnew.VECTOR2I(MM(w[3][0]), MM(w[3][1])))
        t.SetWidth(w[4]); t.SetLayer(w[5]); t.SetNet(D.FindNet(w[1])); D.Add(t)
D.Save(OUT)
print(f"{TILE}: saved {OUT}")
