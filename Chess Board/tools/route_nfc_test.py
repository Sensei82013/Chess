"""Autoroute the NFC 2x2 test board with Freerouting. Two stages, KiCad's Python.

    python route_nfc_test.py prep   <placed.kicad_pcb> <prepped.kicad_pcb> <out.dsn>
    (run Freerouting:  java -jar freerouting.jar -de out.dsn -do out.ses -mp N)
    python route_nfc_test.py finish <prepped.kicad_pcb> <out.ses> <routed.kicad_pcb>
    python route_nfc_test.py clean  <routed.kicad_pcb>

run_route_nfc_test.ps1 does all three on a copy and only then replaces the board.

prep does what an autorouter must not be left to decide:
  - restores a coil via if one is missing
  - wires each coil end to ITS OWN damping resistor. Both ends are the same
    net (the coil is one conductor), so a router would happily join both
    resistors to one end and bypass the coil
  - locks the coils so the router can't move them
  - adds keep-outs over the coils (both layers) so nothing is routed across
    them. finish removes them again; they are a routing aid, not a design rule
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import nfc_netlist as NL

MM, ToMM = pcbnew.FromMM, pcbnew.ToMM
from nfc_geom import (OFF, SIZE, COIL_R, COIL_TURNS, COIL_W, COIL_GAP, LEAD_HALF, VIA_D, VIA_DRILL,
                      KEEPOUT_R, centre)
TRACK = 0.15                 # routing track width and clearance, mm
CLEAR = 0.125                # clearance rule left on the finished board (5 mil class)
NECK = 0.127                 # narrowest track kept (the router necks down at fine-pitch pins)
KEEPOUT_NAME = "coil-keepout (routing aid)"


def P(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


def prep(src, dst, dsn):
    b = pcbnew.LoadBoard(src)
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    pitch = COIL_W + COIL_GAP
    a_end = 90 - LEAD_HALF + 360 * COIL_TURNS
    r_end = COIL_R - pitch * (a_end - (90 + LEAD_HALF)) / 360
    for n in range(1, 5):
        cx, cy = centre(n)
        net = b.FindNet(NL.reader_net(n, "ANT"))
        # --- coil vias: inner end and outer end of the F.Cu bridge
        want = [(cx + r * math.cos(math.radians(a_end)), cy + r * math.sin(math.radians(a_end)))
                for r in (r_end - 1.0, COIL_R + 1.2)]
        have = [(ToMM(t.GetPosition().x), ToMM(t.GetPosition().y)) for t in b.GetTracks()
                if t.GetClass() == "PCB_VIA" and t.GetNetCode() == net.GetNetCode()]
        for x, y in want:
            if not any(math.hypot(x - hx, y - hy) < 0.05 for hx, hy in have):
                v = pcbnew.PCB_VIA(b)
                v.SetViaType(pcbnew.VIATYPE_THROUGH)
                v.SetPosition(P(x, y))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetWidth(pcbnew.F_Cu, MM(VIA_D))
                v.SetDrill(MM(VIA_DRILL))
                v.SetNet(net)
                b.Add(v)
                print(f"reader {n}: restored a missing coil via at {x:.2f}, {y:.2f}")
        # --- each coil end to its own damping resistor
        ae = fps[NL.reader_ref(n, "AE1")]
        ends = sorted(((ToMM(p.GetPosition().x), ToMM(p.GetPosition().y)) for p in ae.Pads()))   # west, east
        for ref, (ex, ey) in zip(("R1", "R2"), ends):          # R1 = side 1 (west), R2 = side 2 (east)
            f = fps[NL.reader_ref(n, ref)]
            pads = {p.GetNumber(): p for p in f.Pads()}
            d = lambda p: math.hypot(ToMM(p.GetPosition().x) - ex, ToMM(p.GetPosition().y) - ey)
            if d(pads["2"]) > d(pads["1"]):                    # turn the coil-side pad towards the coil
                f.SetOrientationDegrees(f.GetOrientationDegrees() + 180)
            p2 = pads["2"].GetPosition()
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(p2)
            t.SetEnd(P(ex, ey))
            t.SetWidth(MM(COIL_W))
            t.SetLayer(pcbnew.B_Cu)
            t.SetNet(net)
            b.Add(t)
    keepouts(b)
    for t in b.GetTracks():                                   # everything present now is fixed
        t.SetLocked(True)
    pcbnew.SaveBoard(dst, b)
    b = pcbnew.LoadBoard(dst)
    # A board loaded by script doesn't pick up the project's net class, so the
    # routing rules are set here: 0.15 mm track and clearance.
    nc = b.GetDesignSettings().m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(TRACK))
    nc.SetTrackWidth(MM(TRACK))
    print("DSN export:", pcbnew.ExportSpecctraDSN(b, dsn))


def _keepout(b, pts):
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetZoneName(KEEPOUT_NAME)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        o.Append(MM(x), MM(y))
    b.Add(z)


def keepouts(b):
    """A disc over each coil, plus a 1 mm spoke from the disc to the board
    edge. With the spoke nothing can be routed all the way round a coil, so
    no net (and no pair of supply nets joined by capacitors) can form a turn
    around it. Upper coils: spoke north. Lower coils: spoke to the outer side."""
    lo, hi = OFF - 0.5, OFF + SIZE + 0.5
    for n in range(1, 5):
        cx, cy = centre(n)
        _keepout(b, [(cx + KEEPOUT_R * math.cos(2 * math.pi * k / 48),
                      cy + KEEPOUT_R * math.sin(2 * math.pi * k / 48)) for k in range(48)])
        if n <= 2:
            _keepout(b, [(cx - 0.5, lo), (cx + 0.5, lo), (cx + 0.5, cy - KEEPOUT_R + 1), (cx - 0.5, cy - KEEPOUT_R + 1)])
        elif n == 3:
            _keepout(b, [(lo, cy - 0.5), (cx - KEEPOUT_R + 1, cy - 0.5), (cx - KEEPOUT_R + 1, cy + 0.5), (lo, cy + 0.5)])
        else:
            _keepout(b, [(cx + KEEPOUT_R - 1, cy - 0.5), (hi, cy - 0.5), (hi, cy + 0.5), (cx + KEEPOUT_R - 1, cy + 0.5)])


def again(src, dst, dsn):
    """Second round on an already routed board: the coils stay fixed, every
    other track may be moved, and whatever is still unconnected gets routed."""
    b = pcbnew.LoadBoard(src)
    for t in b.GetTracks():
        t.SetLocked(t.GetNetname().endswith("/ANT"))
    keepouts(b)
    pcbnew.SaveBoard(dst, b)
    b = pcbnew.LoadBoard(dst)
    nc = b.GetDesignSettings().m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(TRACK))
    nc.SetTrackWidth(MM(TRACK))
    print("DSN export:", pcbnew.ExportSpecctraDSN(b, dsn))


def finish(src, ses, dst):
    """Import the routed session. KiCad's Python can't touch the board again in
    the same process after this import, so tidying is a separate stage."""
    b = pcbnew.LoadBoard(src)
    print("SES import:", pcbnew.ImportSpecctraSES(b, ses))
    pcbnew.SaveBoard(dst, b)


def clean(path):
    """Tidy the autorouter's output: unlock, widen its necked-down segments to
    0.127 mm, drop vias it left unused, remove the routing-aid keep-outs."""
    b = pcbnew.LoadBoard(path)
    tracks = list(b.GetTracks())       # read tracks BEFORE touching zones (afterwards GetTracks fails)
    thin = 0
    for t in tracks:
        t.SetLocked(False)
        if t.GetClass() != "PCB_VIA" and t.GetWidth() < MM(NECK):
            t.SetWidth(MM(NECK))
            thin += 1
    ends = {}                          # (x, y) -> layers that have a track end there
    for t in tracks:
        if t.GetClass() != "PCB_VIA":
            for p in (t.GetStart(), t.GetEnd()):
                ends.setdefault((p.x, p.y), set()).add(t.GetLayer())
    pads = {(p.GetPosition().x, p.GetPosition().y) for f in b.GetFootprints() for p in f.Pads()}
    dropped = 0
    for t in tracks:
        if t.GetClass() == "PCB_VIA":
            k = (t.GetPosition().x, t.GetPosition().y)
            if len(ends.get(k, ())) + (k in pads) < 2:
                b.Remove(t)
                dropped += 1
    nc = b.GetDesignSettings().m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(CLEAR))         # the router's own spacing dips to ~0.127 mm in a few spots
    nc.SetTrackWidth(MM(TRACK))
    for z in [z for z in b.Zones() if z.GetZoneName() == KEEPOUT_NAME]:
        b.Remove(z)
    pcbnew.SaveBoard(path, b)
    print(f"tracks and vias: {len(tracks) - dropped}; widened {thin} thin segments; dropped {dropped} unused vias")


if sys.argv[1] == "prep":
    prep(*sys.argv[2:5])
elif sys.argv[1] == "finish":
    finish(*sys.argv[2:5])
elif sys.argv[1] == "again":
    again(*sys.argv[2:5])
else:
    clean(sys.argv[2])
