"""Generate 3D-printable bodies for the chess pieces (STEP + STL).

Run with FreeCAD 0.21's bundled python (see run_make_piece_bodies.ps1):

    python make_piece_bodies.py "<...>\\Chess\\Chess Board"

Every body is a pedestal: the piece's 12.7 mm round PCB (with its power
component) drops into a seat on top, and a passive NFC tag sits in a pocket
under the foot, covered by felt. Inputs (heights, foot sizes, assumed
component heights) are in tools/piece_bodies.json.

Output (folders from paths.py): saber -> CAD/Pieces/<Piece>/[Short|Tall/]<piece>-<colour>-<section>.step;
other styles -> CAD/Concepts/Pieces - <style>/<Height>/<piece>-<white|black>.step.
STEP only (user, 2026-11-22): Bambu Studio makes the print meshes. Coarse preview
meshes for the renders go to _build/ (paths.preview_dir).
  styles  : tech, classic-wood, organic
  heights : short (FIDE -10%), standard, tall (FIDE +10%) -- whole piece,
            foot to top of the component
  colours : black differs slightly from white (see STYLE NOTES below)

Coordinates: mm, Z up, Z = 0 is the underside of the foot, the body's axis
is the Z axis, the front of the piece faces -Y.

Common features, cut from every body:
  * PCB seat: dia 13.0 x 1.0 deep (12.7 mm disc + 0.3 SLA clearance); the
    1.6 mm PCB stands 0.6 mm proud.
  * Lead well under the seat: dia 11.6 x 3.5 for trimmed THT leads/solder.
  * Tag pocket in the foot: dia 20.4 x 0.5 for a ~20 mm NFC sticker; felt
    goes over it, so tag-to-board is felt + 1.6 mm PCB.
  * Ballast well above the tag: open to the bottom, narrows upward at
    <= 45 deg; fill with glass/ceramic beads + resin (NOT metal: it must
    stay non-metallic near the tag) for a low centre of gravity, then stick
    the tag over it.
  * Vent: dia 1.6 from the ballast well to the lead well, so nothing is a
    sealed cup when printing (SLA suction / trapped resin) and resin drains.
"""
import math, os, sys, json, re
sys.path.append(r"C:\Program Files\FreeCAD 0.21\bin")
import FreeCAD, Part, Mesh, MeshPart          # noqa: E402
V = FreeCAD.Vector

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ONLY = sys.argv[2].split(",") if len(sys.argv) > 2 else None      # optional style filter
CFG = json.load(open(os.path.join(ROOT, "tools", "piece_bodies.json")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths                                  # noqa: E402
OUT = paths.CAD_PIECES
FONT_DIR = os.path.join(ROOT, "fonts") + os.sep
FONT = "RobotoMono-Medium.ttf"

PCB_D, PCB_T = 12.7, 1.6
SEAT_D, SEAT_DEPTH = 13.0, 1.0
PCB_PROUD = PCB_T - SEAT_DEPTH
LEAD_D, LEAD_DEPTH = 11.6, 3.5
TAG_D, TAG_DEPTH = 20.4, 0.5
WELL_R_MAX, WELL_WALL = 7.0, 2.0
VENT_D = 1.6
TOP_NEED_R = LEAD_D / 2 + 1.0          # outer radius needed round the lead well
RESIN = 1.18                           # g/cm3, typical SLA resin
BRASS = 8.5                            # g/cm3, the M4 screw, nut and standoffs
STEEL_316L = 8.0                       # g/cm3, the middle section (316L, user 2026-11-22)
# Middle material by colour (user, 2026-11-24: "try golden brass on the white pieces"): the
# same geometry, white middles turned in brass (gold, uncoated), black in 316L (silver).
MIDDLE_MATERIAL = {"white": ("brass", BRASS), "black": ("316L", STEEL_316L)}
# No vertical flutes or ribs (user, 2026-11-24: "remove any ribbing that's not circular around
# the pieces", so the metal middles are turned parts); circular grooves (knight O-rings) stay.
SABER_FLUTES = False
# Which piece's body design each piece uses (user, 2026-11-30): the bishop's MOSFET + heatsink
# goes on the rook's cylindrical body, the knight's inductor on the bishop's curvy body, and
# the rook's capacitor on the knight's O-ring body. Heights stay with the piece.
SABER_DESIGN = {"bishop": "rook", "knight": "bishop", "rook": "knight"}
# Those three are built in the earlier lightsaber style (user, 2026-11-30, "older look"): wide
# emitter shroud, full-width grip, none of the 24 Nov slim tops, tapers or taller bottoms.
SABER_OLD_LOOK = {"bishop", "knight", "rook"}
SABER_OLD_LOOK_RISE = {"bishop": 0.15}   # 2026-12-02: metal starts lower again so the sleeve slits can reach down
# Bishop (user, 2026-12-02): a thinner metal body, and the printed bottom wider than it, rising
# round the metal for half its height as a sleeve with window slits that show the metal.
# The sleeve top stays where it was with the 35 % rise (half the metal then); the slits start
# 1 mm above the seam and stop 3.5 mm under the sleeve's top (user, 2026-12-02: taller slits,
# more clearance at the top, 10 of them).
SABER_SLEEVE = {"bishop": {"wall": 2.0, "clr": 0.2, "top_rise": 0.35, "share": 0.5, "slits": 10,
                           "slit_w": 2.6, "end_lo": 1.0, "end_hi": 3.5}}   # user, 2026-12-01: shorter metal on the bishop, more plastic below it
# King: a turned metal emitter in the style of Luke's Return of the Jedi hilt (user, 2026-12-06),
# part of the metal middle (one turned part with the grip). Bottom to top: 45 deg out to a collar
# with a groove, 45 deg back in to a short neck, a flared funnel out to the mouth, a mouth band
# with a groove near its top, a chamfer onto the rim. The printed top is only the inner cylinder
# that holds the PCB: it plugs into the mouth's bore and stands `proud` above the rim.
SABER_EMITTER = {"king": dict(share=0.42, proud=1.5, ri=8.0,
                              fins=3, fin_t=4.5, groove=4.0, groove_d=3.2, stem=8.0,     # fins, then a narrow stem
                              flange=(12.5, 4.5), neck=(7.5, 8.0), cone=4.5,             # collar disc, neck, 45 deg out
                              r1=12.0, r2=13.5, r3=14.5, chamfer=0.8,                    # stepped cup, then the rim ring
                              groove_w=0.6, groove_d2=0.4)}
# The rook's body gets the knight's body height (user, 2026-11-30): taller than FIDE for now.
SABER_BODY_H_FROM = {"rook": ("knight", 22.5)}   # (design's owner, the component height it had then)
SABER_TAPER = True                     # every piece wider at the bottom than the top (user, 2026-11-24)
SABER_SLIM_TOPS = True                 # bishop/knight/pawn printed tops slimmer (user, 2026-11-24)
BOTTOM_RISE = {"bishop": 0.35, "rook": 0.35}   # share of the metal length the printed bottom takes over

# ---- saber sections (AGENTS.md, "Piece sections: top / middle / bottom", user 2026-11-21)
# Every saber piece is three sections plus small parts:
#   top    : printed, piece colour. Everything above the ribbed grip: 45 deg step, shroud /
#            emitter with its scoop, inner cylinder with PCB seat and lead well (K, Q: the
#            cone and crown band, plus the separate crown cap). A D-key spigot under it
#            drops into the brass. The bolt head sits under the lead well.
#   middle : 316L STAINLESS (was brass until 2026-11-22), bare silver on both colours. Only the ribbed grip (rook: its fluted
#            shroud, with the top's inner cylinder plugged into it). D-key recesses top and
#            bottom, M4 clearance bore through.
#   bottom : printed, piece colour. Foot flange + pommel cone. Under it a recess for the
#            tag stack; a D-key boss rises into the brass and holds an M4 nut pocket that
#            opens downward (nut inserted from below, before the tag discs).
#   bolt   : brass M4 socket head (DIN 912, 7 x 4, McMaster, <= 25 mm) from the top through
#            top + brass into the nut; tightening it clamps all three sections. Where 25 mm
#            is too short: a brass M4 male-female standoff in the nut and the screw into it.
#   discs  : floor disc (2.5 mm plastic gap, NFC rule 2) and 0.5 mm cover disc, the 22 mm
#            on-metal tag between them (ferrite side up), glued into the recess.
# The D-keys fix the orientation, so the foot letter, the flutes and the scoop line up.
COVER_T, TAG_T, FLOOR_T = 0.5, 0.6, 2.5
RECESS_H = COVER_T + TAG_T + FLOOR_T   # 3.6
TAG_DIAM = 22.0                        # Shop NFC 22 mm on-metal NTAG213, ordered 2026-11-21
RECESS_D, DISC_D = TAG_DIAM + 0.6, TAG_DIAM + 0.4
FOOT_WALL = 1.0                        # min foot wall round the tag recess -> foot >= RECESS_D + 2 * FOOT_WALL
NUT_AF, NUT_H, NUT_CLR = 7.0, 3.2, 0.15
NUT_SPARE = 2.0                        # room under the nut for the bolt tip
POCKET_TOP = RECESS_H + NUT_SPARE + NUT_H + 0.2
CEIL = 1.2
KEY_R, KEY_FLAT, KEY_CLR = 6.0, 5.2, 0.15        # D-key: radius, flat at x = KEY_FLAT
KEY_H_MIN, TOPKEY_H = 2.0, 2.5
BRASS_FLOOR_MIN = 1.0                  # brass between the two key recesses
CUP_WALL, CUP_FLOOR = 2.0, 3.0         # brass cup: side wall (after flutes) and solid floor above the bottom key
CUP_MIN_R = 4.5                        # don't bore narrower than this
# Hardware (user, 2026-11-21: "make sure these exist in their noted length"). Checked on
# McMaster-Carr 2026-11-21: brass M4 screws only go to 25 mm (no brass cheese heads in
# metric), so pieces that need a longer reach use a brass male-female standoff screwed
# into the nut, and a short screw from the top into the standoff.
SCREW_PN = {6: "90349A211", 8: "90349A108", 10: "90349A109", 12: "90349A110",   # brass socket head
            14: "90349A111", 16: "90349A112", 20: "90349A113", 25: "90349A114"}  # M4, DIN 912, 7 x 4 head
NUT_PN = "90690A044"                   # brass hex nut M4, 7 AF x 3.2, DIN 934
# brass male-female hex standoff M4, 6 mm hex, male thread 9.5: length -> (PN, min female thread)
STANDOFF = {5: ("93655A403", 2.1), 6: ("93655A300", 2.1), 8: ("93655A406", 4.1),
            10: ("93655A302", 6.1), 12: ("93655A409", 8.1), 13: ("93655A304", 9.1),
            14: ("93655A412", 10.1), 16: ("93655A306", 11.1), 19: ("93655A308", 11.1),
            20: ("93655A415", 11.1), 22: ("93655A310", 11.1), 25: ("93655A312", 11.1),
            31: ("93655A314", 11.1)}
SO_HEX, SO_MALE = 6.0, 9.5
ENGRAVE_D = 0.3                        # depth of the letter/number engraved under the foot
# standoffs stack (male into female): one, or two where one isn't long enough. The lower one
# needs a female thread at least as deep as the male (>= 14 mm long).
SO_STACKS = sorted([((a,), a, STANDOFF[a][1]) for a in STANDOFF] +
                   [((a, b), a + b, STANDOFF[b][1]) for a in STANDOFF for b in STANDOFF
                    if STANDOFF[a][1] >= SO_MALE and a <= b], key=lambda t: (len(t[0]), t[1]))
# Knight O-rings (user, 2026-11-21: real O-rings, not part of the brass): 18 x 2 mm
# Buna-N, McMaster 9262K183 (black, 70A), in square grooves cut in a straight brass grip.
# Groove bottom 18.5 mm = ~3 % stretch, so the ring holds itself in place.
# Size per grip from McMaster's stocked 2 mm metric Buna-N rings (ID -> PN), groove bottom
# = ID x 1.03 (~3 % stretch, so the ring holds itself); groove depth aimed at ~0.85 mm.
ORINGS_2MM = {16.0: "9262K181", 16.5: "9262K855", 17.0: "9262K182", 17.5: "9262K857",
              18.0: "9262K183", 18.5: "9262K858", 19.0: "9262K185"}
ORING_CS, ORING_STRETCH, ORING_DEPTH = 2.0, 1.03, 0.85
ORING_GROOVE_W, ORING_PITCH = 2.6, 4.0


def oring_for(rg):
    """Stocked O-ring ID whose groove depth on a grip of radius rg is closest to ORING_DEPTH."""
    idd = min(ORINGS_2MM, key=lambda i: abs((rg - i * ORING_STRETCH / 2) - ORING_DEPTH))
    return idd, round(idd * ORING_STRETCH, 2)
SO_HOLE_R = SO_HEX / 2 / math.cos(math.pi / 6) + 0.25   # clearance for the hex corners
BUTTON_PN = {6: "97715A616", 8: "97715A617", 10: "97715A618", 12: "97715A619",   # brass button head
             16: "97715A621"}                                                    # hex drive, 7.6 x 2.2 head
# head type -> (head dia, head height, counterbore dia, counterbore depth, lengths -> PN)
HEADS = {"socket head": (7.0, 4.0, 7.6, 4.3, SCREW_PN), "button head": (7.6, 2.2, 8.2, 2.5, BUTTON_PN)}
CB_D, CB_DEPTH, BOLT_HOLE_D = 7.6, 4.3, 4.4
BOLT_HEAD_D, BOLT_HEAD_H, BOLT_D = 7.0, 4.0, 4.0
BOLT_LENGTHS = sorted(SCREW_PN)
ENGAGE_MIN = 2.4                       # thread in the nut (3+ turns of M4)
ENGAGE_SO = 5.0                        # screw thread inside the standoff
SABER_PLAN = {}                        # filled by saber(), read by main()


def boss_top_for(z_lo):
    return max(z_lo + KEY_H_MIN, POCKET_TOP + CEIL)


def bolt_plan(H, z_hi):
    """Socket head first; a low button head where the socket head doesn't fit (rook)."""
    for head in ("socket head", "button head"):
        p = _bolt_plan(H, z_hi, head)
        if p["bolt_ok"]:
            return p
    return p


def _bolt_plan(H, z_hi, head):
    """Pick stocked brass M4 hardware. First choice: one socket head screw from the top into
    the nut; the head bears at `seat` (under the lead well) unless no length fits, then the
    counterbore goes deeper. The tip must end between the nut (at least ENGAGE_MIN of thread)
    and the floor disc. If no stocked screw is long enough: a male-female standoff screwed
    into the nut, rising through the brass, and a short screw from the top into it."""
    hd, hh, cbd, cbh, pns = HEADS[head]
    seat = H - SEAT_DEPTH - LEAD_DEPTH - cbh
    nut_top = POCKET_TOP
    hw = {"head": head, "head_d": hd, "head_h": hh, "cb_d": cbd}
    tip_lo, tip_hi = RECESS_H + 0.3, nut_top - ENGAGE_MIN
    best = None
    for L in sorted(pns):
        seat_eff = min(seat, L + tip_hi)
        tip = seat_eff - L
        if tip < tip_lo or seat_eff < z_hi + 1.5:
            continue
        key = (seat_eff >= seat - 1e-6, L)                # prefer the normal seat, then the longest
        if best is None or key > best[0]:
            best = (key, L, seat_eff, tip)
    if best is not None:                                  # one screw (deeper counterbore if needed)
        _, L, seat_eff, tip = best
        return dict(hw, bolt_ok=True, seat=seat_eff, bolt=L, tip=tip, standoff=None,
                    engage=round(nut_top - max(tip, nut_top - NUT_H), 2))
    # standoff: male tip between the floor disc and the nut, its top below the top's key
    st_max = z_hi - 0.5                                 # z_hi here is the top's lowest face
    for deeper in [0.5 * k for k in range(13)]:          # counterbore up to 6 mm deeper if needed
        seat_s = seat - deeper
        if seat_s < z_hi + 1.5:
            break
        for stack, Ls, bmin in SO_STACKS:
            for L in sorted(pns, reverse=True):
                tip = seat_s - L
                hi = min(tip + bmin - 0.3, tip_hi + SO_MALE + Ls, st_max)
                lo = max(tip + ENGAGE_SO, tip_lo + SO_MALE + Ls)
                if hi >= lo:
                    z_top = hi
                    so_tip = z_top - Ls - SO_MALE
                    return {**hw, "bolt_ok": True, "seat": seat_s, "bolt": L, "tip": tip,
                            "standoff": Ls, "so_stack": list(stack), "so_tip": so_tip, "so_sh": so_tip + SO_MALE, "so_top": z_top,
                            "engage": round(nut_top - max(so_tip, nut_top - NUT_H), 2),
                            "engage_so": round(z_top - tip, 2)}
    return dict(hw, bolt_ok=False, seat=seat, bolt=None, tip=None, standoff=None)


def hex_prism(af, z0, h):
    R = af / 2 / math.cos(math.pi / 6)
    pts = [V(R * math.cos(k * math.pi / 3), R * math.sin(k * math.pi / 3), z0) for k in range(6)]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, h))


def cyl(r, z0, z1):
    return Part.makeCylinder(r, z1 - z0, V(0, 0, z0))


def dkey(r, flat, z0, z1):
    """D-shaped key: cylinder radius r with a flat at x = flat."""
    return cyl(r, z0, z1).common(Part.makeBox(r + flat, 2 * r + 2, z1 - z0 + 2, V(-r - 1, -r - 1, z0 - 1)))


def _one(s):
    try:
        s = s.removeSplitter()
    except Exception:
        pass
    return s.Solids[0] if len(s.Solids) == 1 else s


def finish_saber(body, H, plan):
    """Split a saber body into top / middle (brass) / bottom and cut the joint. Returns a
    dict of solids in assembled position: top, middle, bottom, and for previews nut, bolt,
    floor, tag, cover."""
    z_lo, z_hi, bt = plan["z_lo"], plan["z_hi"], plan["boss_top"]
    zl = H - SEAT_DEPTH - LEAD_DEPTH
    big = 80.0
    bottom = body.common(cyl(big, -5, z_lo))
    middle = body.common(cyl(big, z_lo, z_hi))
    top = body.common(cyl(big, z_hi, H + 60))
    if plan.get("plug"):                              # rook: the top's inner cylinder plugs into the brass
        zp, rp = plan["plug_z"], plan["plug_r"]
        plug = body.common(cyl(rp, zp, z_hi + 0.01))
        top = top.fuse(plug)
        middle = middle.cut(cyl(rp + KEY_CLR, zp, z_hi + 1))
    else:
        rk, fk = plan.get("topkey", (KEY_R, KEY_FLAT))
        top = top.fuse(dkey(rk, fk, z_hi - TOPKEY_H, z_hi + 0.5))
        middle = middle.cut(dkey(rk + KEY_CLR, fk + KEY_CLR, z_hi - TOPKEY_H - 0.2, z_hi + 1))
    if True:
        if plan.get("cavity"):                        # brass cup: stepped bore from the top
            prof = plan["cavity"]
            pts = [(0.0, prof[-1][1])]
            prev_r = None
            for r, z in reversed(prof):               # bottom to top
                if prev_r is not None and abs(r - prev_r) > 1e-6:
                    pts.append((prev_r, z))
                pts.append((r, z) if prev_r is None else (r, z))
                prev_r = r
            zt = plan["plug_z"] + 0.01 if plan.get("emitter") else z_hi - TOPKEY_H
            pts += [(prev_r, zt), (0.0, zt)]
            clean = [pts[0]]
            for q in pts[1:]:
                if abs(q[0] - clean[-1][0]) > 1e-6 or abs(q[1] - clean[-1][1]) > 1e-6:
                    clean.append(q)
            simp = [clean[0]]                         # drop collinear points: one face per bore step
            for i in range(1, len(clean) - 1):
                a_, b_, c_ = simp[-1], clean[i], clean[i + 1]
                if (abs(a_[0] - b_[0]) < 1e-6 and abs(b_[0] - c_[0]) < 1e-6) or                    (abs(a_[1] - b_[1]) < 1e-6 and abs(b_[1] - c_[1]) < 1e-6):
                    continue
                simp.append(b_)
            simp.append(clean[-1])
            middle = middle.cut(revolve(simp))
    bottom = bottom.fuse(dkey(KEY_R, KEY_FLAT, z_lo - 0.5, bt))
    sv = plan.get("sleeve")
    if sv:                                            # printed sleeve round the metal, with window slits
        a, b, z0, z1, c = sv["ri"], sv["ro"], sv["z0"], sv["z1"], 0.6
        sleeve = revolve([(a, z0 - 0.3), (b, z0 - 0.3), (b, z1 - c), (b - c, z1), (a + 0.3, z1), (a, z1 - 0.3)])
        w, za, zb_ = sv["w"], z0 + sv["end_lo"] + sv["w"] / 2, z1 - sv["end_hi"] - sv["w"] / 2
        if zb_ > za + 1.0:
            for k in range(sv["n"]):
                d = Part.makeCylinder(w / 2, b - a + 2, V(a - 1, 0, za), V(1, 0, 0))
                d = d.fuse([Part.makeCylinder(w / 2, b - a + 2, V(a - 1, 0, zb_), V(1, 0, 0)),
                            Part.makeBox(b - a + 2, w, zb_ - za, V(a - 1, -w / 2, za))])
                d.rotate(V(0, 0, 0), V(0, 0, 1), 360.0 * k / sv["n"] + 180.0 / sv["n"])
                sleeve = sleeve.cut(d)
        bottom = bottom.fuse(sleeve).removeSplitter()
    middle = middle.cut(dkey(KEY_R + KEY_CLR, KEY_FLAT + KEY_CLR, z_lo - 1, bt + 0.2))
    bh = BOLT_HOLE_D / 2
    bcut = [cyl(RECESS_D / 2, -1, RECESS_H)]
    so = plan.get("standoff")
    if plan["bolt_ok"]:
        bcut += [hex_prism(NUT_AF + 2 * NUT_CLR, RECESS_H - 0.05, POCKET_TOP - RECESS_H + 0.05),
                 cyl(bh, POCKET_TOP - 0.1, bt + 1)]
        if so:                                        # the standoff's hex passes up through boss and brass
            if plan["so_sh"] - 0.3 < bt + 1:
                bcut.append(cyl(SO_HOLE_R, plan["so_sh"] - 0.3, bt + 1))
            middle = middle.cut(cyl(SO_HOLE_R, z_lo - 1, z_hi + 1))
        else:
            middle = middle.cut(cyl(bh, z_lo - 1, z_hi + 1))
    bottom = bottom.cut(bcut)
    seat = plan["seat"]
    tcut = [cyl(SEAT_D / 2, H - SEAT_DEPTH, H + 1), cyl(LEAD_D / 2, zl, H - SEAT_DEPTH + 0.05)]
    if plan["bolt_ok"]:
        tcut += [cyl(plan["cb_d"] / 2, seat, zl + 0.05), cyl(bh, plan.get("plug_z", z_hi - TOPKEY_H) - 1, seat + 0.05)]
    top = top.cut(tcut)                               # no bolt (no room): the top is keyed and glued
    out = {"top": _one(top), "middle": _one(middle), "bottom": _one(bottom)}
    if plan["bolt_ok"]:
        out["bolt"] = cyl(plan["head_d"] / 2, seat, seat + plan["head_h"]).fuse(cyl(BOLT_D / 2, plan["tip"], seat + 0.01))
        out["nut"] = hex_prism(NUT_AF, POCKET_TOP - NUT_H, NUT_H).cut(cyl(1.65, 0, POCKET_TOP + 1))
        if so:
            hx = hex_prism(SO_HEX, plan["so_sh"], plan["so_top"] - plan["so_sh"])
            hx = hx.cut(cyl(1.65, plan["so_top"] - STANDOFF[plan["so_stack"][-1]][1], plan["so_top"] + 1))
            out["standoff"] = hx.fuse(cyl(BOLT_D / 2, plan["so_tip"], plan["so_sh"] + 0.01)).removeSplitter()
    if plan.get("orings"):                            # knight: rubber O-rings in grooves in the brass
        gd = plan["oring_groove_d"]
        rl = plan.get("oring_list") or [(zr, None, gd) for zr in plan["orings"]]
        out["orings"] = Part.makeCompound([Part.makeTorus(g / 2 + ORING_CS / 2, ORING_CS / 2, V(0, 0, zr))
                                           for zr, _, g in rl])
    out["floor"] = cyl(DISC_D / 2, COVER_T + TAG_T, RECESS_H)
    out["tag"] = cyl(TAG_DIAM / 2, COVER_T + 0.1, COVER_T + 0.5)
    out["cover"] = cyl(DISC_D / 2, 0.0, COVER_T)
    return out


def clamp(x, a, b):
    return max(a, min(b, x))


def lerp(x, x0, x1, y0, y1):
    t = clamp((x - x0) / (x1 - x0), 0.0, 1.0)
    return y0 + (y1 - y0) * t


class Prof:
    """Half cross-section (r, z) from the axis at the bottom to the axis at the top."""
    def __init__(self):
        self.p = [(0.0, 0.0)]

    def add(self, r, z):
        if (abs(r - self.p[-1][0]) > 1e-4) or (abs(z - self.p[-1][1]) > 1e-4):
            self.p.append((float(r), float(z)))

    def arc(self, cr, cz, rad, a0, a1, n=10):
        for i in range(1, n + 1):
            a = math.radians(a0 + (a1 - a0) * i / n)
            self.add(cr + rad * math.cos(a), cz + rad * math.sin(a))

    def vgroove(self, r, z, depth=0.4, half=0.35):
        self.add(r, z - half); self.add(r - depth, z); self.add(r, z + half)

    def close(self, H):
        self.add(0.0, H)
        return self.p


def inner_fn(samples):
    """samples: ordered (z, r) points along the outline. Returns r_min(z) over a +/-0.6 mm window."""
    dense = []
    for (za, ra), (zb, rb) in zip(samples, samples[1:]):
        n = max(1, int(math.hypot(zb - za, rb - ra) / 0.2))
        dense += [(za + (zb - za) * i / n, ra + (rb - ra) * i / n) for i in range(n + 1)]
    samples = dense

    def f(z):
        rs = [r for zz, r in samples if abs(zz - z) <= 0.6 and r > 0.01]
        return min(rs) if rs else 0.0
    return f


def revolve(points):
    w = Part.makePolygon([V(r, 0, z) for r, z in points] + [V(*[points[0][0], 0, points[0][1]])])
    return Part.Face(w).revolve(V(0, 0, 0), V(0, 0, 1), 360)


def octagon(a, z):
    """Closed octagon wire with apothem a (flats face +-X / +-Y) at height z."""
    R = a / math.cos(math.pi / 8)
    pts = [V(R * math.cos(math.pi / 8 + k * math.pi / 4), R * math.sin(math.pi / 8 + k * math.pi / 4), z)
           for k in range(8)]
    return Part.makePolygon(pts + [pts[0]])


def oct_stack(points):
    """Octagonal 'revolve' of an (apothem, z) profile: one ruled frustum per sloped/vertical segment."""
    solids = []
    pts = [p for p in points if p[0] > 0.01]
    for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
        if z1 - z0 < 1e-4:
            continue
        solids.append(Part.makeLoft([octagon(a0, z0), octagon(a1, z1)], True, True))
    s = solids[0].multiFuse(solids[1:]) if len(solids) > 1 else solids[0]
    return s.removeSplitter()


def oct_groove_tool(a, z, depth=0.4, half=0.35):
    outer = Part.makeLoft([octagon(a + 3, z - half), octagon(a + 3, z + half)], True, True)
    core = Part.makeLoft([octagon(a + 0.01, z - half), octagon(a - depth, z)], True, True).fuse(
        Part.makeLoft([octagon(a - depth, z), octagon(a + 0.01, z + half)], True, True))
    return outer.cut(core)


# ============================================================ style: classic wood
def classic_wood(H, Rf, black, **_):
    """Turned Staunton-style pedestal: plinth, ovolo, cove, bead, flared stem,
    collar and a flared cup that holds the PCB. Every outward step going up is
    45 deg or less, so it also prints upright on FDM without supports.
    Black: a second (smaller) collar bead and a scribed line round the plinth."""
    Rt, r_neck = 9.0, 7.0
    r_s1 = max(5.0, 0.36 * Rf, lerp(H, 15, 32, 7.0, 5.0))
    collar = clamp(0.09 * H, 1.5, 3.5)
    rc = max(r_neck + collar, r_s1 + 1.0)
    cup_h = clamp(0.07 * H, 3.4, 6.0)
    top_h = (rc - r_s1) + 1.0 + (rc - r_neck) + 0.8 + (1.6 if black else 0.0) + cup_h + 0.5
    hb = clamp(0.13 * H, 3.5, 10.0)
    while hb > 2.4 and H - top_h - hb < 0.6:
        hb -= 0.1
    P = Prof()
    P.add(Rf - 0.6, 0); P.add(Rf, 0.6)
    p1 = max(0.28 * hb, 1.4)
    if black:
        P.vgroove(Rf, (0.6 + p1) / 2, 0.35, min(0.3, (p1 - 0.6) / 2 - 0.05))
    P.add(Rf, p1)
    q = 0.22 * hb
    P.arc(Rf - q, p1, q, 0, 90)                                  # ovolo
    ra, za = Rf - q - 0.6, p1 + q
    P.add(ra, za)
    c = 0.25 * hb
    P.arc(ra, za + c, c, -90, -180)                              # cove
    r_in, zb = ra - c, za + c
    b = 0.12 * hb
    P.add(r_in + b, zb + b); P.arc(r_in, zb + b, b, 0, 90, 6)    # bead, 45 deg underside
    zbase = zb + 2 * b
    r_s0 = max(min(r_in - 0.8, 0.62 * Rf), r_s1)
    z_ts = H - top_h
    P.add(r_s0, zbase)
    L = max(z_ts - zbase, 0.01)
    for i in range(1, 25):                                       # flared stem
        t = i / 24
        P.add(r_s1 + (r_s0 - r_s1) * (1 - t) ** 2, zbase + L * t)
    z = z_ts
    P.add(rc, z + (rc - r_s1)); z += rc - r_s1                   # collar, 45 deg underside
    P.add(rc, z + 1.0); z += 1.0
    P.add(r_neck, z + (rc - r_neck)); z += rc - r_neck           # 45 deg top
    P.add(r_neck, z + 0.4); z += 0.4
    if black:                                                    # second collar bead
        P.add(r_neck + 0.6, z + 0.6); P.arc(r_neck, z + 0.6, 0.6, 0, 90, 6); z += 1.2
        P.add(r_neck, z + 0.4); z += 0.4
    P.add(r_neck, z + 0.4); z += 0.4
    for i in range(1, 13):                                       # flared cup
        t = i / 12
        P.add(r_neck + (Rt - r_neck) * t ** 1.6, z + cup_h * t)
    z += cup_h
    P.add(Rt - 0.5, H)
    pts = P.close(H)
    return revolve(pts), inner_fn([(z, r) for r, z in pts[1:-1]])     # without the axis points


# ============================================================ style: tech
TECH_INDEX = {"K": "01", "Q": "02", "B": "03", "N": "04", "R": "05", "P": "06"}


def text_face(txt, height):
    """Roboto Mono outline of txt in the XY plane, cap height `height`, centred on the origin."""
    chars = Part.makeWireString(txt, FONT_DIR, FONT, 10.0)
    face = Part.makeFace([w for ch in chars for w in ch], "Part::FaceMakerBullseye")
    s = height / face.BoundBox.YLength
    m = FreeCAD.Matrix(); m.scale(s, s, 1)
    face = face.transformGeometry(m)
    bb = face.BoundBox
    face.translate(V(-bb.Center.x, -bb.Center.y, 0))
    return face


def seg_tool(p, q, w, depth):
    """Engraving tool for one straight trace segment in face-local (u, v), z = out of the face."""
    L = math.hypot(q[0] - p[0], q[1] - p[1])
    b = Part.makeBox(L, w, depth + 1.0, V(0, -w / 2, -depth))
    b.rotate(V(0, 0, 0), V(0, 0, 1), math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])))
    b.translate(V(p[0], p[1], 0))
    return b


def dot_tool(c, r, depth):
    return Part.makeCylinder(r, depth + 1.0, V(c[0], c[1], -depth))


def on_face(tool, a, k, z0):
    """Face-local tool (u right, v up, z outward) -> octagon face k (k = 0 front/-Y, counter-clockwise)."""
    t = tool.copy()
    t.rotate(V(0, 0, 0), V(1, 0, 0), 90)           # (u, v, z) -> (u, -z, v)
    t.translate(V(0, -a, z0))
    t.rotate(V(0, 0, 0), V(0, 0, 1), 45.0 * k)
    return t


def traces(w, h, seed, tw=0.5, depth=0.3):
    """A small circuit-trace motif on a w x h face panel (centre origin): traces with
    45 deg jogs ending in vias (ring pads) or square pads."""
    import random
    rnd = random.Random(seed)
    tools = []
    n = 2 if h < 3.6 else 3
    rows = [(-h / 2 + 0.75) + (h - 1.5) * i / max(n - 1, 1) for i in range(n)]
    for i, v in enumerate(rows):
        u0 = -w / 2 + 0.45
        jog = rnd.choice([-1, 1]) * min(0.9, (h - 1.5) / max(n - 1, 1) / 2) if n > 1 else 0
        if (v + jog) > h / 2 - 0.7 or (v + jog) < -h / 2 + 0.7:
            jog = -jog if abs(jog) > 0 else 0
        u1 = rnd.uniform(-0.2 * w, 0.1 * w)
        u2 = u1 + abs(jog)
        u3 = rnd.uniform(u2 + 0.8, w / 2 - 1.2)
        pts = [(u0, v), (u1, v), (u2, v + jog), (u3, v + jog)]
        for p, q in zip(pts, pts[1:]):
            if math.hypot(q[0] - p[0], q[1] - p[1]) > 0.05:
                tools.append(seg_tool(p, q, tw, depth))
        for p in pts[1:-1]:
            tools.append(dot_tool(p, tw / 2, depth))
        end = pts[-1]
        if rnd.random() < 0.6:                                 # via: ring pad
            ring = dot_tool(end, 0.6, depth).cut(Part.makeCylinder(0.22, depth + 2, V(end[0], end[1], -depth - 0.5)))
            tools.append(ring)
        else:                                                  # square pad
            tools.append(Part.makeBox(1.0, 1.0, depth + 1.0, V(end[0] - 0.5, end[1] - 0.5, -depth)))
    return tools


def brackets(w, h, arm=1.1, tw=0.4, depth=0.3):
    """L-shaped corner brackets inside a w x h panel, like the board's border brackets."""
    tools = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = (sx * (w / 2), sy * (h / 2))
            tools.append(seg_tool(c, (c[0] - sx * arm, c[1]), tw, depth))
            tools.append(seg_tool(c, (c[0], c[1] - sy * arm), tw, depth))
    return tools


def tech(H, Rf, black, letter, **_):
    """Octagonal 'machined' pedestal in the board's Roboto-techno style.
    Bottom to top:
      foot     octagon (across flats = foot size). Front face: piece letter in
               Roboto Mono between corner brackets; back face: zero-padded
               piece number (01 king ... 06 pawn); the other six faces carry
               engraved circuit traces ending in vias / pads
      plinth   stepped octagon with tick marks, like the board border's ticks
      core     tapered octagon wrapped in vertical heatsink fins (45 deg
               chamfered ends) that are cut into segments by V-notched rings
      pin band QFP-style row of 'leads' round a narrow band under the cap
      cap      octagonal, scribed line(s), pin-1 dot on the top rim, PCB seat
    Everything going up steps out at <= 45 deg except the small lead teeth
    and fin notches (<= 0.9 mm), fine on SLA and bridgeable on FDM.
    Black: 16 fins instead of 8, double scribed line on the cap, and the
    traces are mirrored."""
    a_cap = 9.0
    a_band = a_cap - 1.2
    a_s1 = max(6.3, 0.34 * Rf, lerp(H, 15, 32, 7.5, 6.3))
    cap_band = clamp(0.08 * H, 4.5, 7.0)
    bh = clamp(0.04 * H, 1.6, 3.0)                          # pin band height
    flare = max(a_band - a_s1, 0.0)
    top_h = flare + bh + (a_cap - a_band) + cap_band + 0.8
    hb = clamp(0.1 * H, 3.5, 7.0)
    st = clamp(0.03 * H, 1.0, 2.5)
    while hb > 2.0 and H - top_h - hb - st - 0.5 < 0.5:
        hb -= 0.1; st = max(0.6, st - 0.05)
    ch0 = clamp(Rf - TAG_D / 2 - 0.6, 0.2, 0.5)             # bottom chamfer, keeps a wall round the tag
    a_step, a_s0 = 0.8 * Rf, max(0.58 * Rf, a_s1)
    z2 = hb + st + 0.5
    z3 = H - top_h
    zb0 = z3 + flare                                         # pin band
    zc0 = zb0 + bh + (a_cap - a_band)                        # cap band
    pts = [(Rf - ch0, 0), (Rf, ch0), (Rf, hb - 1.0), (Rf - 1.0, hb), (a_step, hb), (a_step, hb + st),
           (a_step - 0.5, hb + st + 0.5), (a_s0, z2), (a_s1, z3), (a_band, zb0), (a_band, zb0 + bh),
           (a_cap, zc0), (a_cap, H - 0.8), (a_cap - 0.8, H)]
    body = oct_stack(pts)
    add, cut = [], []

    def a_stem(z):
        return a_s0 + (a_s1 - a_s0) * clamp((z - z2) / max(z3 - z2, 1e-6), 0, 1)

    # --- heatsink fins, segmented
    fd = clamp(0.2 * Rf, 2.5, 4.0)
    zf0, zf1 = z2 + 0.8, z3 - 0.8
    if zf1 - zf0 >= 2 * fd + 2.0:
        n = 16 if black else 8
        poly = [V(0, 0, zf0), V(a_stem(zf0), 0, zf0), V(a_stem(zf0 + fd) + fd, 0, zf0 + fd),
                V(a_stem(zf1 - fd) + fd, 0, zf1 - fd), V(a_stem(zf1), 0, zf1), V(0, 0, zf1)]
        fin = Part.Face(Part.makePolygon(poly + [poly[0]])).extrude(V(0, 0.9, 0))
        fin.translate(V(0, -0.45, 0))
        for k in range(n):
            f = fin.copy()
            f.rotate(V(0, 0, 0), V(0, 0, 1), 22.5 + k * 360.0 / n)
            add.append(f)
        zone0, zone1 = zf0 + fd + 1.0, zf1 - fd - 1.0
        nn = int((zone1 - zone0) / 7.0)
        for i in range(nn + 1 if nn >= 1 else 0):
            zc = zone0 + (zone1 - zone0) * (i / nn)
            rn = a_stem(zc) / math.cos(math.pi / 8) + 0.5
            h = 0.9
            cut.append(revolve([(rn, zc), (rn + h, zc - h), (rn + 20, zc - h), (rn + 20, zc + h), (rn + h, zc + h)]))
    # --- pin band: QFP-style leads on every face
    wb = 2 * a_band * math.tan(math.pi / 8)
    nt = max(int((wb - 1.6) / 1.0) + 1, 2)
    lead = Part.makeBox(0.5, 1.0, bh - 0.6, V(-0.25, 0, 0))     # 0.7 proud, 0.3 inside
    for k in range(8):
        for i in range(nt):
            u = -(nt - 1) * 0.5 + i * 1.0
            t = lead.copy()
            t.translate(V(u, -a_band - 0.7, zb0 + 0.3))
            t.rotate(V(0, 0, 0), V(0, 0, 1), 45.0 * k)
            add.append(t)
    body = body.multiFuse(add).removeSplitter()
    # --- cap: scribed lines + pin-1 dot on the top rim
    for zg in ([zc0 + cap_band * 0.38, zc0 + cap_band * 0.62] if black else [zc0 + cap_band * 0.5]):
        cut.append(oct_groove_tool(a_cap, zg))
    rd = (SEAT_D / 2 + a_cap - 0.8) / 2
    ang = math.radians(225)
    cut.append(Part.makeCylinder(0.45, 1.5, V(rd * math.cos(ang), rd * math.sin(ang), H - 0.4)))
    # --- plinth ticks: 3 per face on the step band
    if st >= 0.9:
        ws = 2 * a_step * math.tan(math.pi / 8)
        for k in range(8):
            for u in (-ws / 3, 0.0, ws / 3):
                cut.append(on_face(Part.makeBox(0.45, st - 0.2, 1.3, V(u - 0.225, 0, -0.3)), a_step, k, hb + 0.1))
    # --- foot faces: letter + brackets (front), number + brackets (back), traces (sides)
    band = hb - 1.0 - ch0 - 0.4                      # usable vertical face height
    zmid = ch0 + 0.2 + band / 2
    wf = 2 * Rf * math.tan(math.pi / 8)
    if band >= 2.2:
        try:
            th = 0.6 * band
            lf = text_face(letter, th); lf.translate(V(0, 0, -0.35))
            cut.append(on_face(lf.extrude(V(0, 0, 1.35)), Rf, 0, zmid))
            nf = text_face(TECH_INDEX.get(letter, "00"), th); nf.translate(V(0, 0, -0.35))
            cut.append(on_face(nf.extrude(V(0, 0, 1.35)), Rf, 4, zmid))
        except Exception as e:                                   # font trouble: keep the body
            print("  (text engraving skipped: %s)" % e)
        bw, bhh = min(wf - 1.6, 1.4 * th + 3.0), band - 0.2
        for k in (0, 4):
            for t in brackets(bw, bhh, arm=min(1.2, bhh / 3)):
                cut.append(on_face(t, Rf, k, zmid))
        for k in (1, 2, 3, 5, 6, 7):
            for t in traces(wf - 1.0, band, seed=k * 7 + (100 if black else 0)):
                if black:
                    t = t.mirror(V(0, 0, 0), V(1, 0, 0))
                cut.append(on_face(t, Rf, k, zmid))
    body = body.cut(cut) if cut else body
    return body.removeSplitter(), inner_fn([(z, a) for a, z in pts])


# ============================================================ style: saber
def round_profile(pts, r, smooth=(), sharp=()):
    """Fillet every interior corner of an (r, z) polyline with radius r (clamped to fit).
    The first and last points (on the axis) are kept sharp. Returns profile items for
    revolve_items(): ("P", pt) a vertex, ("A", start, mid, end) a TRUE circular arc (a real
    fillet in CAD, not facets), ("S", pt) a node of a smooth spline (indices in `smooth`,
    e.g. a waisted grip: one spline face instead of many cones). User, 2026-11-22: fillets
    and revolves, not chains of chamfers."""
    out = [("P", pts[0])]
    for i in range(1, len(pts) - 1):
        p, a, b = pts[i], pts[i - 1], pts[i + 1]
        if i in smooth:
            out.append(("S", p)); continue
        if i in sharp:                                # kept sharp on purpose (e.g. a lip right at a seam)
            out.append(("P", p)); continue
        v1 = (a[0] - p[0], a[1] - p[1]); v2 = (b[0] - p[0], b[1] - p[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        if l1 < 1e-6 or l2 < 1e-6 or p[0] < 0.01:
            out.append(("P", p)); continue
        u1 = (v1[0] / l1, v1[1] / l1); u2 = (v2[0] / l2, v2[1] / l2)
        cosang = clamp(u1[0] * u2[0] + u1[1] * u2[1], -1.0, 1.0)
        ang = math.acos(cosang)
        if ang > math.radians(175):                   # nearly straight
            out.append(("P", p)); continue
        half = ang / 2
        t = r / math.tan(half)
        tmax = 0.45 * min(l1, l2)
        rr = r if t <= tmax else tmax * math.tan(half)
        t = rr / math.tan(half)
        bis = (u1[0] + u2[0], u1[1] + u2[1]); lb = math.hypot(*bis)
        bis = (bis[0] / lb, bis[1] / lb)
        c = (p[0] + bis[0] * rr / math.sin(half), p[1] + bis[1] * rr / math.sin(half))
        st, en = (p[0] + u1[0] * t, p[1] + u1[1] * t), (p[0] + u2[0] * t, p[1] + u2[1] * t)
        a0, a1 = math.atan2(st[1] - c[1], st[0] - c[0]), math.atan2(en[1] - c[1], en[0] - c[0])
        d = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        mid = (c[0] + rr * math.cos(a0 + d / 2), c[1] + rr * math.sin(a0 + d / 2))
        out.append(("A", st, mid, en, c, rr, a0, d))
    out.append(("P", pts[-1]))
    return out


def profile_points(items):
    """Polyline of a round_profile() result (arcs sampled), for wall checks and sampling."""
    pts = []
    for it in items:
        if it[0] == "A":
            _, st, mid, en, c, rr, a0, d = it
            pts += [(c[0] + rr * math.cos(a0 + d * k / 6), c[1] + rr * math.sin(a0 + d * k / 6)) for k in range(7)]
        else:
            pts.append(it[1])
    return pts


def revolve_items(items, seam=15.0):
    """Revolve a round_profile() result about Z: lines, true arcs and splines, so the solid
    has one toroidal face per fillet and one spline face per smooth run."""
    P3 = lambda q: V(q[0], 0, q[1])
    edges, cur, pend = [], None, None

    def go(q):                                        # move to q, closing any pending spline
        nonlocal cur, pend
        if pend is not None:
            nodes = [P3(x) for x in pend + [q]]
            sp = Part.BSplineCurve(); sp.interpolate(nodes)
            edges.append(sp.toShape()); pend = None
        elif cur is not None and math.hypot(q[0] - cur[0], q[1] - cur[1]) > 1e-6:
            edges.append(Part.makeLine(P3(cur), P3(q)))
        cur = q
    for it in items:
        if it[0] == "P":
            go(it[1])
        elif it[0] == "S":
            if pend is None:
                pend = [cur]
            pend.append(it[1])
        else:
            go(it[1])
            edges.append(Part.Arc(P3(it[1]), P3(it[2]), P3(it[3])).toShape())
            cur = it[3]
    go(items[0][1])                                   # close the profile
    s = Part.Face(Part.Wire(edges)).revolve(V(0, 0, 0), V(0, 0, 1), 360)
    s.rotate(V(0, 0, 0), V(0, 0, 1), seam)        # same solid; moves the surface seam off the features
    return s


def robust_cut(body, tools):
    """body.cut(tools), checked: if OCC returns an invalid or split solid, cut the tools one at
    a time, retrying any that misbehave with a small fuzzy tolerance."""
    def ok(s):
        return s.isValid() and len(s.Solids) == 1
    r = body.cut(tools)
    if not ok(r):
        r = body
        for t in tools:
            n = r.cut(t)
            if not ok(n):
                for fz in (1e-3, 1e-2):
                    n = r.cut([t], fz)
                    if ok(n):
                        break
            if ok(n):
                r = n
            else:
                print("  (a cut tool was skipped: OCC could not cut it cleanly)")
    try:
        m = r.removeSplitter()
        if ok(m):
            r = m
    except Exception:
        pass
    return r


def seam_angle(features):
    """Angle for a revolve's surface seam as far as possible from every feature angle and its
    mirror image (black pieces are mirrored x -> -x, i.e. a -> 180 - a). A flute, scoop or
    engraving cut along the seam can break OpenCASCADE booleans."""
    f = list(features) + [180.0 - a for a in features]
    dist = lambda a, b: abs((a - b + 180.0) % 360.0 - 180.0)
    return max((0.5 * k for k in range(720)), key=lambda t: min(dist(t, a) for a in f))


def soft(shape, r):
    """Fillet all edges of a small add-on part; fall back to the sharp part."""
    for rr in (r, r * 0.6, r * 0.3):
        try:
            s = shape.makeFillet(rr, shape.Edges)
            if s.isValid():
                return s
        except Exception:
            pass
    return shape


def polar(shape, deg):
    s = shape.copy(); s.rotate(V(0, 0, 0), V(0, 0, 1), deg); return s


def ring_sector(r_in, r_out, z0, h, deg, at_deg):
    """Annular sector (r_in..r_out, z0..z0+h), deg wide, centred on angle at_deg."""
    s = Part.makeCylinder(r_out, h, V(0, 0, z0), V(0, 0, 1), deg).cut(
        Part.makeCylinder(r_in, h + 2, V(0, 0, z0 - 1), V(0, 0, 1), 360))
    s.rotate(V(0, 0, 0), V(0, 0, 1), at_deg - deg / 2.0)
    return s


def bevel_cut(H, r_out, depth, at_deg):
    """45 deg bevel removing the rim beyond r_out - depth on one side (angled emitter)."""
    c = Part.makeBox(60, 60, 60, V(-30, -30, 0))
    c.rotate(V(0, 0, 0), V(0, 1, 0), 45)              # removes x + z > 0
    c.translate(V(r_out - depth, 0, H))
    c.rotate(V(0, 0, 0), V(0, 0, 1), at_deg)
    return c.cut(Part.makeCylinder(r_out - depth, 80, V(0, 0, H - 40)))


def tilted_groove(r, zc, tilt, depth=0.6, w=1.2):
    """Groove ring cut on a plane tilted by `tilt` deg (an elliptical 'slash' round the body)."""
    slab = Part.makeBox(80, 80, w, V(-40, -40, -w / 2))
    slab.rotate(V(0, 0, 0), V(1, 0, 0), tilt)
    slab.translate(V(0, 0, zc))
    ring = Part.makeCylinder(r + 3, 80, V(0, 0, zc - 40)).cut(Part.makeCylinder(r - depth, 82, V(0, 0, zc - 41)))
    return slab.common(ring)


def side_flat(r, z0, z1, depth, at_deg, width):
    """Flat facet on one side with 45 deg ends (like a belt-clip flat)."""
    y = -(r - depth)
    prof = [V(0, y, z0 + depth), V(0, y - depth - 3, z0 - 3), V(0, y - depth - 3, z1 + 3), V(0, y, z1 - depth)]
    f = Part.Face(Part.makePolygon(prof + [prof[0]])).extrude(V(width, 0, 0))
    f.translate(V(-width / 2, 0, 0))
    return polar(f, at_deg + 90)                      # face 0 is at -Y (270 deg)


def grooves(P, r, z0, z1, pitch=3.2, depth=0.55, w=0.7):
    """Append soft ring grooves on a vertical wall at radius r between z0 and z1."""
    n = int((z1 - z0 - 0.6) / pitch)
    off = ((z1 - z0) - n * pitch) / 2
    for i in range(n):
        zq = z0 + off + pitch * (i + 0.5)
        P += [(r, zq - w), (r - depth, zq - w * 0.25), (r - depth, zq + w * 0.25), (r, zq + w)]


def flutes(r, z0, z1, angles, rf=0.85):
    """Rounded vertical flutes (cut tools) on a cylinder of radius r, ball-ended."""
    tools = []
    if z1 - z0 < 2 * rf + 0.5:
        return tools
    for a in angles:
        x, y = r * math.cos(math.radians(a)), r * math.sin(math.radians(a))
        t = Part.makeCylinder(rf, z1 - z0 - 2 * rf, V(x, y, z0 + rf))
        t = t.fuse(Part.makeSphere(rf, V(x, y, z0 + rf))).fuse(Part.makeSphere(rf, V(x, y, z1 - rf)))
        tools.append(t)
    return tools


def flutes_curve(rfun, z0, z1, angles, rf=0.85):
    """Ball-ended flutes (cut tools) that follow a curved grip whose radius is rfun(z):
    a round tube swept along the surface line at each angle."""
    tools = []
    if z1 - z0 < 2 * rf + 0.5:
        return tools
    za, zb_ = z0 + rf, z1 - rf
    n = 16
    zs_ = [za + (zb_ - za) * i / n for i in range(n + 1)]
    for a in angles:
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        pts = [V(rfun(z) * ca, rfun(z) * sa, z) for z in zs_]
        sp = Part.BSplineCurve(); sp.interpolate(pts)
        path = Part.Wire(sp.toShape())
        t0 = sp.tangent(sp.FirstParameter)[0]
        circ = Part.Wire(Part.Circle(pts[0], t0, rf).toShape())
        t = path.makePipeShell([circ], True, False)
        t = t.fuse(Part.makeSphere(rf, pts[0])).fuse(Part.makeSphere(rf, pts[-1]))
        tools.append(t)
    return tools


def grip_fn(rg, z0, z1, waist, at=0.5):
    """Waisted grip (user, 2026-11-21: "curvy and dynamic in width"): full radius rg at
    both ends, narrowing smoothly to waist * rg at the fraction `at` of its length."""
    rw = waist * rg
    L = max(z1 - z0, 1e-6)

    def f(z):
        t = clamp((z - z0) / L, 0.0, 1.0)
        u = t / at if t <= at else 1 - (t - at) / (1 - at)     # 0 at the ends, 1 at the waist
        return rg - (rg - rw) * math.sin(math.pi / 2 * u) ** 1.6
    return f


def ribs(r, z0, z1, angles, h=1.2, t=1.4):
    """Raised vertical ribs with 45 deg ends (add tools), softened."""
    out = []
    if z1 - z0 < 2 * h + 1.0:
        return out
    poly = [V(r - 0.8, 0, z0), V(r, 0, z0), V(r + h, 0, z0 + h), V(r + h, 0, z1 - h), V(r, 0, z1), V(r - 0.8, 0, z1)]
    rib = Part.Face(Part.makePolygon(poly + [poly[0]])).extrude(V(0, t, 0))
    rib.translate(V(0, -t / 2, 0))
    rib = soft(rib, 0.45)
    for a in angles:
        out.append(polar(rib, a))
    return out


def orings(r, z0, z1, rm=0.8, pitch=3.6, rfun=None):
    """Raised O-rings (tori) round a grip of radius r (or rfun(z) on a curved grip),
    evenly spaced, ~1 mm proud."""
    n = int((z1 - z0 - 1.0) / pitch)
    if n < 1:
        return []
    off = (z1 - z0 - (n - 1) * pitch) / 2
    out = []
    for i in range(n):
        z = z0 + off + i * pitch
        rr = rfun(z) if rfun else r
        out.append(Part.makeTorus(rr + 1.0 - rm, rm, V(0, 0, z)))
    return out


# ---- Crown on the saber king and queen. User, 2026-11-20: "make it look like an actual
# crown" (a photo of an arched royal crown), fewer objects in the pattern, exaggerated
# arches, use the negative space. Two printed parts:
#   body : a plain circlet band round the PCB seat (part of the piece body)
#   cap  : printed separately and glued on AFTER the PCB is fitted (the arches close over
#          the top, so the PCB could not go in otherwise): a ring that sits on the band with
#          a locating lip inside it, 4 ornaments standing on the ring (king: crosses pattee,
#          queen: fleurs), two big arches crossing over the chip with open space between
#          them, and a finial (king: orb + cross pattee, queen: orb + pearl).
# The cap is symmetric, like a real crown. Inner radius 10 clears a 12 x 12 mm QFP or
# heatsink (half-diagonal 8.5 mm); the lip (9.55..9.9) too.
CROWN_RI, CROWN_RO, CROWN_BASE = 10.0, 12.0, 1.5
LIP_RI, LIP_RO, LIP_H = 9.55, 9.9, 1.5
CROWN_POST = 8.0
# Crowns removed (user, 2026-11-24: "remove the crowns entirely, we'll need to redesign
# completely"). The crown code stays for the redesign; with this False the king and queen
# get a slim top instead (SLIM_TOP below) and no crown cap is written.
SABER_CROWNS = False
LIP_OUT, LIP_BAND = 1.5, 2.0           # K/Q slim top: overhang past the metal, height of its band
CROWN = {
    # band: circlet height on the body; ring: cap ring height; post: how far the PCB seat
    # stands up from the crown floor. arch: (r, z) of the arch centreline from its foot to
    # the centre, z measured from the top of the cap ring; arch_at: angle of the first arch;
    # blade: (half-width, height of the straight sides) of the slim 45 deg fins on the
    # ring, set between the arch feet; finial: king = needle with a halo, queen = orb with
    # a ring. User, 2026-11-21: no crosses, keep the thin arches, more futuristic.
    "king": dict(band=2.2, ring=1.4, post=0.0, arch_at=0.0, arch_ab=(1.0, 0.7), blade=(0.95, 5.0),
                 arch=[(11.0, -0.3), (13.4, 3.5), (14.8, 9.0), (14.0, 14.0), (10.0, 16.0), (4.6, 13.6), (0.0, 11.2)]),
    "queen": dict(band=2.0, ring=1.4, post=2.8, arch_at=45.0, arch_ab=(0.95, 0.65), blade=(0.8, 3.6),
                  arch=[(11.0, -0.3), (13.4, 2.7), (14.6, 6.4), (13.5, 9.6), (9.6, 10.6), (4.4, 8.6), (0.0, 7.1)]),
}


def _yz_prism(polys, discs=()):
    """2D shapes drawn in the (y, z) plane, extruded radially along +x from 0 to RO + 3."""
    L = CROWN_RO + 3
    out = []
    for pts in polys:
        f = Part.Face(Part.makePolygon([V(0, y, z) for y, z in pts] + [V(0, pts[0][0], pts[0][1])]))
        out.append(f.extrude(V(L, 0, 0)))
    for y, z, r in discs:
        out.append(Part.makeCylinder(r, L, V(0, y, z), V(1, 0, 0)))
    return out[0].multiFuse(out[1:]) if len(out) > 1 else out[0]


def _blade(w, hv, z0, t=0.7):
    """Slim fin standing on z0, facing +x: straight sides and a 45 deg point (a spike),
    cut to the ring wall. Solid when too narrow for a slot."""
    def pent(w_, z_, hv_):
        return [(-w_, z_), (w_, z_), (w_, z_ + hv_), (0.0, z_ + hv_ + w_), (-w_, z_ + hv_)]
    outer = _yz_prism([pent(w, z0, hv)])
    wi = w - t
    if wi > 0.6:
        hvi = hv - t * (math.sqrt(2) - 1) - t
        outer = outer.cut(_yz_prism([pent(wi, z0 + t + 0.6, hvi - 0.6)]))
    tube = Part.makeCylinder(CROWN_RO, 30, V(0, 0, z0 - 2)).cut(Part.makeCylinder(CROWN_RI, 40, V(0, 0, z0 - 5)))
    return outer.common(tube)


def _arch(points, ab):
    """One full arch over the top, in the xz plane: a flat band (ab = half-width across,
    half-thickness in the plane) following a spline through the centreline points, its
    long edges rounded."""
    half = [V(r, 0, z) for r, z in points]
    pts = [V(-p.x, 0, p.z) for p in half] + list(reversed(half[:-1]))
    sp = Part.BSplineCurve()
    sp.interpolate(pts)
    w, t = ab
    n_s = 80
    inner, outer = [], []
    for i in range(n_s + 1):
        u = sp.FirstParameter + (sp.LastParameter - sp.FirstParameter) * i / n_s
        c = sp.value(u)
        d = sp.tangent(u)[0]
        nn = V(-d.z, 0, d.x); nn.normalize()           # in-plane normal
        outer.append(c + nn * t); inner.append(c - nn * t)
    so, si = Part.BSplineCurve(), Part.BSplineCurve()
    so.interpolate(outer); si.interpolate(inner)
    e1, e3 = so.toShape(), si.toShape()
    e2 = Part.makeLine(outer[-1], inner[-1]); e4 = Part.makeLine(inner[0], outer[0])
    face = Part.Face(Part.Wire([e1, e2, e3, e4]))
    band = face.extrude(V(0, 2 * w, 0)); band.translate(V(0, -w, 0))
    longs = [e for e in band.Edges if e.Length > 20]
    for rr in (0.6 * t, 0.4 * t):
        try:
            f = band.makeFillet(rr, longs)
            if f.isValid():
                return f
        except Exception:
            pass
    return band


def _safe_fuse(a, b):
    """a.fuse(b), checked: OCC sometimes returns an empty or shrunken shape for these
    curved unions, so retry with a fuzzy tolerance or the other order."""
    need = max(a.Volume, b.Volume) - 1e-3
    for f in (lambda: a.fuse(b), lambda: a.fuse([b], 0.005), lambda: b.fuse(a), lambda: b.fuse([a], 0.01)):
        try:
            r = f()
            if r.isValid() and r.Volume >= need and len(r.Solids) >= 1:
                return r
        except Exception:
            pass
    raise RuntimeError("crown fuse failed")


def _build_cap(piece):
    """The crown cap in local coordinates: z = 0 is the top of the body's band."""
    c = CROWN[piece]
    zr = c["ring"]                                     # top of the cap ring
    parts = [Part.makeCylinder(CROWN_RO, zr, V(0, 0, 0)).cut(Part.makeCylinder(LIP_RI, zr + 2, V(0, 0, -1))),   # ring, inner edge flush with the lip
             Part.makeCylinder(LIP_RO, LIP_H + 0.3, V(0, 0, -LIP_H)).cut(
                 Part.makeCylinder(LIP_RI, LIP_H + 2, V(0, 0, -LIP_H - 1)))]
    bw, bh = c["blade"]
    bl = _blade(bw, bh, zr - 0.2)
    for k in range(4):                                 # blades between the arch feet
        parts.append(polar(bl, c["arch_at"] + 45 + 90 * k))
    pts = [(r, zr + z) for r, z in c["arch"]]
    arch = _arch(pts, c["arch_ab"])
    parts.append(_safe_fuse(polar(arch, c["arch_at"]), polar(arch, c["arch_at"] + 90)))   # the two arches first
    zd = zr + c["arch"][-1][1] + c["arch_ab"][1]        # top of the arches where they cross
    if piece == "king":
        # needle: a tall 4-sided spike (45 deg to the arches), with a halo ring held by 4 spokes
        hn = 9.5
        needle = Part.makeCone(1.5, 0.12, hn, V(0, 0, zd - 0.8))
        hub = Part.makeSphere(1.7, V(0, 0, zd + 0.2))
        zh, Rh = zd + 3.8, 3.4
        halo = Part.makeTorus(Rh, 0.42, V(0, 0, zh))
        spokes = [polar(Part.makeCylinder(0.32, Rh - 0.6, V(0.6, 0, zh), V(1, 0, 0)), 45 + 90 * k) for k in range(4)]
        parts += [hub, needle, halo] + spokes
    else:
        # orb with a tilted ring round it, held by 4 short spokes
        ro = 2.4
        zo = zd + ro - 0.7
        orb = Part.makeSphere(ro, V(0, 0, zo))
        Rh = ro + 1.3
        ring = Part.makeTorus(Rh, 0.38, V(0, 0, 0))
        spokes = [polar(Part.makeCylinder(0.3, Rh - ro + 0.4, V(ro - 0.4, 0, 0), V(1, 0, 0)), 90 * k) for k in range(4)]
        ringset = ring
        for q in spokes:
            ringset = ringset.fuse(q)
        ringset.rotate(V(0, 0, 0), V(1, 0, 0), 18)
        ringset.translate(V(0, 0, zo))
        parts += [orb, ringset]
    cap = parts[0]
    for q in parts[1:]:                               # one at a time, each checked
        cap = _safe_fuse(cap, q)
    try:
        cap = cap.removeSplitter()
    except Exception:                                 # OCC chokes on the halo/needle faces; keep it unsimplified
        pass
    sols = cap.Solids
    return sols[0] if len(sols) == 1 else cap


_CAP_CACHE = {}
LAST_CAP = None                                        # set by saber() for the king/queen, read by main()


def crown_cap(piece):
    if piece not in _CAP_CACHE:
        _CAP_CACHE[piece] = _build_cap(piece)
    return _CAP_CACHE[piece]


def crown_top(piece):
    """Height of the top of the crown above the PCB seat top (H)."""
    c = CROWN[piece]
    return c["band"] - c["post"] + crown_cap(piece).BoundBox.ZMax


def scoop(z_top, r_in, r_out, at_deg):
    """Big 45 deg cut through a shroud wall: the plane runs from the inner wall at z_top
    down and outward at 45 deg, on the side facing at_deg. Never touches r < r_in."""
    c = Part.makeBox(80, 80, 80, V(-40, -40, 0))
    c.rotate(V(0, 0, 0), V(0, 1, 0), 45)              # removes x + z > 0
    c.translate(V(r_in, 0, z_top))
    c.rotate(V(0, 0, 0), V(0, 0, 1), at_deg)
    return c.cut(Part.makeCylinder(r_in, 120, V(0, 0, z_top - 60)))


def saber(H, Rf, black, letter, piece="pawn", comp_h=10.0, **_):
    """Lightsaber-hilt pedestals, a different hilt for every piece (user's brief:
    references Saberproject Lightsaber Database / The Saber Museum; few thin
    rings; big 45 deg cuts; 'a smaller diameter cylinder coming out of a larger
    diameter one where the larger is like an emitter with a 45 deg cut';
    vertical ribbing/flutes).

    Bottom to top, every piece:
      pommel   FIDE foot flange with letter (front) and number (back), then a
               45 deg cone (or a stepped 45 deg pommel) into the grip
      grip     vertical flutes or raised ribs, different per piece
      step     45 deg out to the shroud, the widest part of the body
      shroud   the 'emitter': open-topped tube, cut by a big 45 deg scoop
      inner    smaller cylinder rising out of the shroud; holds the PCB
    All profile corners are filleted; every outward step going up is <= 45 deg.
    Black: the mirror image plus a groove round the foot."""
    # Body designs swapped between pieces (user, 2026-11-30): each piece keeps its own height,
    # foot, letter and component; only the body design comes from another piece.
    old_look = piece in SABER_OLD_LOOK
    own = piece
    piece = SABER_DESIGN.get(piece, piece)
    ch0 = clamp(Rf - RECESS_D / 2 - 0.8, 0.2, 0.5)   # bottom chamfer, keeps a wall round the tag recess
    hp_min = RECESS_H + 0.8                           # foot flange covers the tag-stack recess with a real wall
    hp = clamp(0.08 * H, hp_min, 6.0)
    ri = 8.0 if Rf < 15 else 9.0                      # inner cylinder (seat 13.0 -> >= 1.5 wall)
    gap = 1.2                                         # slot between inner cylinder and shroud
    rg = max(0.72 * Rf, ri)                           # grip
    rs = max(rg + 1.5, ri + gap + 1.6)                # shroud (widest)
    rs_old = rs
    if SABER_SLIM_TOPS and piece in ("bishop", "knight", "pawn") and not old_look:
        # Slimmer printed tops (user, 2026-11-24): the shroud down to the smallest that still
        # holds the 13 mm PCB seat (inner cylinder 8, slot 1.0, shroud wall 1.3), the grip's
        # top 1 mm inside it; the grip's bottom keeps its width (rgb uses rs_old).
        ri, gap = 8.0, 1.0
        rs = ri + gap + 1.3
        rg = max(rs - 1.0, ri)
    stepped = piece in ("king", "queen") and Rf - rg >= 4.0
    # Wider at the bottom, narrower at the top (user, 2026-11-24, "keep the same design
    # otherwise"): the bishop/knight/pawn grip tapers from rgb at the pommel to rg at the top
    # (rgb a little wider than the shroud), and the rook's shroud from rb at the foot to rs.
    taper = SABER_TAPER and piece in ("bishop", "pawn") and not old_look   # knight: cylindrical metal again (user, 2026-11-24)
    rgb = clamp(rs_old + 1.0, rg, Rf - 1.5) if taper else rg
    rb = rs                                           # rook stays cylindrical (user, 2026-11-24)
    if stepped:
        rm = (Rf + rg) / 2
        pom = (Rf - rm) + 1.5 + (rm - rg)
    else:
        pom = Rf - rgb
    while H - hp - pom < 7.0 and hp > hp_min:
        hp -= 0.1
    zb = hp + pom                                     # top of the pommel
    cone_tip = piece in ("king", "queen") and SABER_CROWNS   # user: conical tip into the crown
    # Slim top (user, 2026-11-24): king and queen half as wide at the top as the old shroud,
    # "thinner at the top than bottom", no crown. The grip tapers from the pommel to a
    # smooth neck of radius rt, which carries straight on as the top up to the PCB seat.
    slim = piece in ("king", "queen") and not SABER_CROWNS
    rt = max(round(rs / 2, 1), SEAT_D / 2 + 1.6) if slim else None
    emit = SABER_EMITTER.get(own) if slim else None
    if emit:
        ri = emit["ri"]
    plain = piece == "rook"                           # user: rook completely cylindrical, no angles
    sl = SABER_SLEEVE.get(own) if plain else None
    if sl:                                            # thinner metal: a slimmer inner cylinder and plug
        ri, gap = 8.0, 1.0
    e = clamp(0.09 * H, 2.5, 8.0)                     # inner cylinder stands this far out of the shroud
    zs = H - e                                        # shroud top
    if plain:
        zb = hp                                       # no cone: the shroud rises straight off the foot
    if cone_tip:
        hc = 2.0 * (rs - CROWN_RO)                    # cone from the shroud in to the crown (~27 deg off vertical)
        cr = CROWN[piece]
        z_floor = H - cr["post"]                      # crown floor; the seat sits on a post when lower
        z_band = z_floor + cr["band"]                 # top of the circlet band; the crown cap sits here
        zs = z_floor - CROWN_BASE - hc                # here zs is where the cone starts
        Ls = clamp(0.2 * (H - zb), 3.0, 15.0)
    elif slim:
        zs = H                                        # no shroud or slot: the neck runs up to the seat
        Ls = clamp(0.22 * (H - zb), 8.0, 16.0)        # height of the printed top
        if emit:                                      # emitter + the inner cylinder above it
            Ls = clamp(emit["share"] * (H - zb), 12.0, 32.0)
    else:
        Ls = clamp(0.38 * (H - zb), 4.0, 30.0)
    zg1 = zs - Ls - (0.0 if slim else (rs - rg))
    if plain:
        Ls = zs - zb
    elif zg1 < zb:                                    # short pieces: shorten the shroud
        Ls = max(zs - (rs - rg) - zb, 1.5)
        zg1 = zs - Ls - (rs - rg)
    ds = None if (cone_tip or slim) else clamp(Ls - 1.5, 1.0, 8.0)   # slot depth round the inner cylinder
    # ---- sections (AGENTS.md "Piece sections"): brass = the ribbed grip only
    if plain:                                         # rook: brass is the fluted shroud, top = inner cylinder
        z_lo, z_hi = hp, zs
    elif emit:                                        # king: the metal runs on up through the emitter to its rim
        z_lo, z_hi = zb, H - emit["proud"]
    else:
        z_lo, z_hi = zb, zg1
    # Taller printed bottom on the bishop and rook (user, 2026-11-24: "cover more of the piece"):
    # the bottom/middle seam moves up by a share of the metal's length. The rook only rises as
    # far as its top's plug still fits (the short rook has no room, so it stays).
    z_base = z_lo
    rise = SABER_OLD_LOOK_RISE.get(own, 0.0) if old_look else BOTTOM_RISE.get(piece, 0.0)
    if rise:
        z_new = z_lo + rise * (z_hi - z_lo)
        if plain:
            def fits(z):                              # plug still fits, and the bolt if it fitted before
                pz = boss_top_for(z) + 0.2 + BRASS_FLOOR_MIN
                if pz > zs - 5.0:
                    return False
                return bolt_plan(H, pz)["bolt_ok"] or not bolt_plan(H, boss_top_for(z_lo) + 0.2 + BRASS_FLOOR_MIN)["bolt_ok"]
            while z_new > z_lo and not fits(z_new):
                z_new -= 0.1
        z_lo = max(z_lo, z_new)
    bt = boss_top_for(z_lo)
    plan = {"z_lo": z_lo, "z_hi": z_hi, "boss_top": bt}
    if emit:                                          # straight cylinders with abrupt steps (user's reference photo)
        fl_r, fl_t = emit["flange"]; nk_r, nk_l = emit["neck"]
        pts, z = [], zb
        for i_ in range(emit["fins"]):
            pts.append((rg, z + emit["fin_t"])); z += emit["fin_t"]
            if i_ < emit["fins"] - 1:
                pts += [(rg - emit["groove_d"], z), (rg - emit["groove_d"], z + emit["groove"]), (rg, z + emit["groove"])]
                z += emit["groove"]
        pts += [(emit["stem"], z), (emit["stem"], zg1), (fl_r, zg1), (fl_r, zg1 + fl_t), (nk_r, zg1 + fl_t)]
        z = zg1 + fl_t + nk_l
        pts.append((nk_r, z)); zcone = z; z += emit["cone"]
        pts.append((emit["r1"], z)); zc1 = z
        rem = z_hi - z
        z += 0.30 * rem; pts += [(emit["r1"], z), (emit["r2"], z)]
        z += 0.28 * rem; pts += [(emit["r2"], z), (emit["r3"], z)]
        pts += [(emit["r3"], z_hi - emit["chamfer"]), (emit["r3"] - emit["chamfer"], z_hi), (ri, z_hi)]
        plan.update({"plug": True, "plug_z": round(math.ceil((zcone + emit["cone"] * clamp((ri + KEY_CLR + 1.8 - nk_r) / (emit["r1"] - nk_r), 0.0, 1.0) + 0.3) * 10) / 10, 1), "plug_r": ri,
                     "emitter": dict(pts=pts, grooves=[(z_hi - 2.2, emit["r3"])]), "cavity_cap": ri - 1.0})
    if plain:
        plug_z = bt + 0.2 + BRASS_FLOOR_MIN          # brass floor between the bottom key and the plug
        if ds is not None:
            ds = min(ds, zs - plug_z - 1.5)           # the slot ends 1.5 mm above the plug's bottom
            if ds < 1.0:
                ds = None
        plan.update({"plug": True, "plug_z": plug_z, "plug_r": ri + gap - 0.2})
        if sl:
            rbr = math.ceil((ri + gap - 0.2 + KEY_CLR + sl["wall"]) * 2) / 2   # metal radius
            zt = z_base + sl["top_rise"] * (z_hi - z_base)
            plan["sleeve"] = {"ri": rbr + sl["clr"], "ro": rs, "z0": z_lo,
                              "z1": zt + sl["share"] * (z_hi - zt), "n": sl["slits"],
                              "w": sl["slit_w"], "end_lo": sl["end_lo"], "end_hi": sl["end_hi"]}
            plan["metal_r"] = rbr
    plan.update(bolt_plan(H, plan.get("plug_z", z_hi - TOPKEY_H)))
    SABER_PLAN.clear(); SABER_PLAN.update(plan)
    P = [(0.0, 0.0), (Rf - ch0, 0.0), (Rf, ch0)]
    if black and hp >= 3.0:
        zq = ch0 + (hp - ch0) * 0.45
        gd = clamp(Rf - RECESS_D / 2 - 0.8, 0.2, 0.45)  # shallower where the foot is thin round the tag recess
        P += [(Rf, zq - 0.45), (Rf - gd, zq), (Rf, zq + 0.45)]
    P += [(Rf, hp)]
    # waisted grip (user, 2026-11-21): king and queen pinch hard, bishop and knight a little
    # knight: straight grip again (user, 2026-11-21), with rubber O-rings in grooves
    WAIST = {"king": (0.62, 0.55), "queen": (0.66, 0.55), "bishop": (0.84, 0.5)}
    rgrip = grip_fn(rg, zb, zg1, *WAIST[piece]) if piece in WAIST and zg1 - zb > 6 else (lambda z: rg)
    if taper:                                         # straight taper rgb -> rg, waisted on the bishop
        wf = grip_fn(1.0, zb, zg1, *WAIST[piece]) if piece in WAIST and zg1 - zb > 6 else (lambda z: 1.0)

        def rgrip(z, _a=zb, _b=zg1, _wf=wf):
            t = clamp((z - _a) / max(_b - _a, 1e-6), 0.0, 1.0)
            return (rgb + (rg - rgb) * t) * _wf(z)
    if slim:                                          # concave taper rg -> rt, level at the top (smooth seam)
        def rgrip(z, _a=zb, _b=zg1):
            t = clamp((z - _a) / (_b - _a), 0.0, 1.0)
            return rt + (rg - rt) * (1.0 - t) ** 2
    smooth, sharp = set(), set()
    if plain and sl:                                  # foot -> bottom at rs, metal steps in at the seam
        sharp |= {len(P) + 1, len(P) + 2}
        P += [(rs, hp), (rs, z_lo), (plan["metal_r"], z_lo)]
    elif plain:
        P += [(rb, hp)]
    elif stepped:
        P += [(rm, hp + (Rf - rm)), (rm, hp + (Rf - rm) + 1.5), (rg, zb)]
    else:
        P += [(rgb, zb)]
    if not plain:
        if (piece in WAIST or slim) and zg1 - zb > 6 and not emit:    # spline nodes: one smooth face in CAD
            ng = 8
            i0 = len(P)
            P += [(rgrip(zb + (zg1 - zb) * i / ng), zb + (zg1 - zb) * i / ng) for i in range(1, ng)]
            smooth = set(range(i0, len(P)))
        if emit:
            sharp.add(len(P) + len(plan["emitter"]["pts"]) - 1)    # rim / inner cylinder corner sits on the seam
            P += plan["emitter"]["pts"]
        elif slim:
            # The top is a little wider than the metal's end and overhangs it (user, 2026-11-24:
            # "the inverse of the knight's top chamfer"): a flat lip right at the seam, LIP_OUT
            # proud of the neck, a short band, then a 45 deg chamfer back in to the neck. The
            # seam corner is kept sharp so no fillet spills into the metal.
            sharp.add(len(P))
            P += [(rt, zg1), (rt + LIP_OUT, zg1), (rt + LIP_OUT, zg1 + LIP_BAND),
                  (rt, zg1 + LIP_BAND + LIP_OUT)]
        else:
            P += [(rg, zg1), (rs, zg1 + (rs - rg))]
    if emit:                                          # the printed inner cylinder above the rim
        P += [(ri, H), (0.0, H)]
    elif slim:                                        # straight neck up to the PCB seat
        P += [(rt, H), (0.0, H)]
    elif cone_tip:                                      # cone, then the crown: a tube rising above the seat
        P += [(rs, zs), (CROWN_RO, z_floor - CROWN_BASE), (CROWN_RO, z_band), (CROWN_RI, z_band)]
        if z_floor < H - 0.05:                        # post carrying the PCB up inside the crown
            P += [(CROWN_RI, z_floor), (CROWN_POST, z_floor), (CROWN_POST, H)]
        else:
            P += [(CROWN_RI, H)]
        P += [(0.0, H)]
    else:
        P += [((plan["metal_r"] if sl else rs), zs), (ri, zs), (ri, H), (0.0, H)]
    items = round_profile(P, 0.9, smooth, sharp)
    Pg = list(P)
    if ds is not None and not cone_tip:               # the slot round the inner cylinder is in the profile
        k = Pg.index((ri, zs))
        Pg[k:k + 1] = [(ri + gap, zs), (ri + gap, zs - ds), (ri, zs - ds)]
    feats = [90.0, 270.0] + {"king": [k * 22.5 for k in range(16)], "queen": [k * 45 + 22.5 for k in range(8)],
                             "bishop": [k * 30 for k in range(12)] + [300], "knight": [315],
                             "rook": [k * 30 for k in range(12)],
                             "pawn": [30 + k * 24 for k in range(6)] + [250]}.get(piece, [])
    body = revolve_items(round_profile(Pg, 0.9, smooth, sharp), seam_angle(feats))
    P = profile_points(items)
    # ---- wall checks for the sections (profile only, minus the flute depth in the flute zone)
    outer = inner_fn([(pz, pr) for pr, pz in P[1:-1]])
    if plain:
        fz, frf = (hp + 1.6, zs - 1.6), (0.8 if SABER_FLUTES else 0.0)
    else:
        fz, frf = (zb + 0.6, zg1 - 0.2), {"king": 1.0, "queen": 1.4, "bishop": 1.0, "pawn": 0.9,
                                          "knight": rg - oring_for(rg)[1] / 2}.get(piece, 0.0)
        if not SABER_FLUTES and piece != "knight":
            frf = 0.0

    slim_fz1 = None
    if slim:   # flutes stop where the taper is within 1.6 mm of the neck, so the 316L keeps its wall
        slim_fz1 = zb + (zg1 - zb) * (1.0 - math.sqrt(min(1.0, 1.6 / max(rg - rt, 1e-6))))
        fz = (zb + 0.6, slim_fz1)

    def ow(z):
        return outer(z) - (frf if fz[0] <= z <= fz[1] else 0.0)

    def span(z0, z1, step=0.2):
        return [z0 + step * i for i in range(int(max(z1 - z0, 0) / step) + 1)]
    nut_R = (NUT_AF / 2 + NUT_CLR) / math.cos(math.pi / 6)
    z0w = ch0 + 0.75                                  # above the bottom-edge chamfer (cosmetic; the check looks +-0.6 mm)
    walls = {"tag_recess": min(outer(z) - RECESS_D / 2 for z in span(z0w, RECESS_H, 0.1)),
             "nut_pocket": min(min(ow(z) for z in span(RECESS_H, min(POCKET_TOP, z_lo))) - nut_R, KEY_FLAT - nut_R)}
    walls["brass_round_bottom_key"] = min(ow(z) for z in span(z_lo, bt + 0.2)) - (KEY_R + KEY_CLR)
    if plain:
        walls["brass_round_plug"] = min(ow(z) for z in span(plan["plug_z"], zs - 0.7)) - (plan["plug_r"] + KEY_CLR)
        walls["brass_floor"] = plan["plug_z"] - (bt + 0.2)
    else:
        # brass cup: a stepped bore from the top (never wider deeper down, so it can be turned),
        # CUP_WALL from the outside after the flutes, solid floor CUP_FLOOR above the bottom key
        zk = (plan["plug_z"] - 0.2) if emit else (z_hi - TOPKEY_H - 0.2)   # bottom of the top key recess
        zc0 = bt + 0.2 + CUP_FLOOR
        cav, rmax = [], None
        for z in reversed(span(zc0, zk, 0.5)):
            r = ow(z) - CUP_WALL
            rmax = r if rmax is None else min(rmax, r)
            cav.append((rmax, z))
        r_top = min(ow(z) for z in span(zk, z_hi)) - CUP_WALL - 0.95
        if emit:                                      # the bore under the plug: a shoulder for the plug to sit on
            r_top = min(min(ow(z) for z in span(zc0, zk)) - CUP_WALL, plan["cavity_cap"])
        if cav and r_top >= CUP_MIN_R and zk - zc0 >= 3.0:
            cav = [(min(r, r_top), z) for r, z in cav]
            prof, last = [], None
            for r, z in cav:                          # stepped profile, top to bottom, 0.5 mm steps
                r = math.floor(r) if r >= CUP_MIN_R else 0.0   # whole-mm steps: a few clean bores
                if r <= 0.0:
                    break
                prof.append((r, z)); last = z
            plan["cavity"] = prof
            plan["topkey"] = (r_top + 0.8, r_top)      # D-key radius and flat: the flat clears the bore
        else:
            plan["topkey"] = (KEY_R, KEY_FLAT)
        if emit:
            plan.pop("topkey", None)
            walls["brass_round_plug"] = min(ow(z) for z in span(plan["plug_z"], z_hi - 0.7)) - (ri + KEY_CLR)
        else:
            rk = plan["topkey"][0]
            walls["brass_round_top_key"] = min(ow(z) for z in span(zk, z_hi)) - (rk + KEY_CLR)
        walls["brass_floor"] = (zc0 - (bt + 0.2)) if plan.get("cavity") else zk - (bt + 0.2)
    SABER_PLAN.update(plan)                           # cavity / top key decided above
    SABER_PLAN["walls"] = {k: round(v, 2) for k, v in walls.items()}
    if ds is not None:
        samples = [(pz, (min(pr, ri) if pz > zs - ds - 0.5 else pr)) for pr, pz in P[1:-1]]
    else:
        samples = [(pz, pr) for pr, pz in P[1:-1]]
    inner = inner_fn(samples)
    Lg = zg1 - zb
    gz0, gz1 = zb + 0.6, zg1 - 0.2
    if slim:                                          # flutes on the wide lower grip, smooth neck above
        gz1 = slim_fz1
    add, cut = [], []

    if emit:                                          # a turned groove on the rim ring
        for zg_, rr in plan["emitter"]["grooves"]:
            gw = emit["groove_w"]
            cut.append(cyl(rr + 1.0, zg_ - gw / 2, zg_ + gw / 2).cut(cyl(rr - emit["groove_d2"], zg_ - 1, zg_ + 1)))
    if piece == "king":
        # stepped pommel; 16 flutes all round; conical tip
        if SABER_FLUTES:
            cut += flutes_curve(rgrip, gz0, gz1, [k * 22.5 for k in range(16)], rf=1.0)
    elif piece == "queen":
        # stepped pommel; 8 raised ribs on the grip; conical tip
        if SABER_FLUTES:
            cut += flutes_curve(rgrip, gz0, gz1, [k * 45 + 22.5 for k in range(8)], rf=1.4)   # 8 wide flutes
    elif piece == "bishop":
        # flutes on the front half only; one very deep scoop, starting below the shroud top
        if SABER_FLUTES:
            cut += flutes_curve(rgrip, gz0, gz1, [k * 30 for k in range(12)], rf=1.0)    # all round (user)
        cut.append(scoop(zs - 0.65 * Ls, ri + gap, rs, 300))
    elif piece == "knight":
        # real rubber O-rings (user, 2026-11-21) in grooves round a straight brass grip;
        # scoop facing front-right
        # 2 O-rings (user, 2026-11-22) at the thirds of the metal grip: the gaps bottom
        # plastic -> ring, ring -> ring and ring -> top plastic are equal (user, 2026-11-24)
        # (measured edge to edge: 3 equal gaps of metal round 2 grooves)
        g = (zg1 - zb - 2 * ORING_GROOVE_W) / 3
        zr = [zb + g + ORING_GROOVE_W / 2, zb + 2 * g + 1.5 * ORING_GROOVE_W]
        if g < 1.5:                                   # short grip (e.g. the rook on this design): one ring, centred
            zr = [(zb + zg1) / 2] if zg1 - zb >= ORING_GROOVE_W + 3.0 else []
        rings = []                                    # on a tapered grip each groove gets its own ring size
        for z in zr:
            rz = rgrip(z)
            oid, ogd = oring_for(rz)
            rings.append((z, oid, ogd))
            cut.append(cyl(rz + 1.5, z - ORING_GROOVE_W / 2, z + ORING_GROOVE_W / 2).cut(
                cyl(ogd / 2, z - 2, z + 2)))
        if rings:
            SABER_PLAN.update({"orings": zr, "oring_list": rings, "oring_id": rings[0][1],
                               "oring_groove_d": rings[0][2],
                               "oring_groove_depth": round(max(rgrip(z) - gd / 2 for z, _, gd in rings), 2)})
        cut.append(scoop(zs - 0.5 * Ls, ri + gap, rs, 315))
    elif piece == "rook":
        # completely cylindrical (user): straight shroud off the foot, flat top, no scoop;
        # only vertical flutes round it
        if SABER_FLUTES:
            cut += flutes(rs, hp + 1.6, zs - 1.6, [k * 30 for k in range(12)], rf=0.8)   # ends clear of the 0.9 fillets
    else:  # pawn
        # 6 ribs round the back, scoop facing front-left
        if SABER_FLUTES:
            cut += flutes(rg, gz0, gz1, [30 + k * 24 for k in range(6)], rf=0.9)      # cut in, never raised (user)
        cut.append(scoop(zs - 0.5 * Ls, ri + gap, rs, 250))

    cut.append(Part.makeCone(SEAT_D / 2, SEAT_D / 2 + 0.5, 0.5, V(0, 0, H - 0.5)))   # soft seat mouth
    if black:                                         # mirror image: the revolve is symmetric, so mirror only the
        add = [t.mirror(V(0, 0, 0), V(1, 0, 0)) for t in add]      # tools (mirroring arc/spline solids breaks OCC);
        cut = [t.mirror(V(0, 0, 0), V(1, 0, 0)) for t in cut]      # text is cut afterwards so it reads right
    if add:
        body = body.multiFuse(add).removeSplitter()
    body = robust_cut(body, cut)
    global LAST_CAP
    if cone_tip:                                      # separate crown cap, placed on the band
        cap = crown_cap(piece).copy()
        cap.translate(V(0, 0, z_band))
        LAST_CAP = cap.mirror(V(0, 0, 0), V(1, 0, 0)) if black else cap
    # Letter and number engraved UNDER the foot, on its flat faces (user, 2026-11-22: not on the
    # side): the recess ceiling where the floor disc sits (every piece; hidden once assembled,
    # an assembly mark) and the foot's underside ring round the tag recess where it is wide
    # enough (visible when the piece is lifted). Mirrored so they read right seen from below;
    # the tops of the characters point to the rim. Cut after the black mirror, so the same.
    try:
        num = TECH_INDEX.get(letter, "00")
        nut_r = (NUT_AF / 2 + NUT_CLR) / math.cos(math.pi / 6)

        def under(txt, h, rc, side, z0, z1):
            f = text_face(txt, h).mirror(V(0, 0, 0), V(1, 0, 0))
            if side < 0:
                f.rotate(V(0, 0, 0), V(0, 0, 1), 180)
            f.translate(V(0, side * rc, z0))
            return f.extrude(V(0, 0, z1 - z0))
        r0, r1 = nut_r + 0.4, RECESS_D / 2 - 0.4          # recess ceiling ring
        h = min(3.5, 0.6 * (r1 - r0))
        tcut = [under(letter, h, (r0 + r1) / 2, -1, RECESS_H - 0.5, RECESS_H + ENGRAVE_D),
                under(num, h, (r0 + r1) / 2, 1, RECESS_H - 0.5, RECESS_H + ENGRAVE_D)]
        u0, u1 = RECESS_D / 2 + 0.6, Rf - ch0 - 0.5         # underside ring of the foot
        if u1 - u0 >= 3.5:
            h = min(5.0, 0.6 * (u1 - u0))
            tcut += [under(letter, h, (u0 + u1) / 2, -1, -1.0, ENGRAVE_D),
                     under(num, h, (u0 + u1) / 2, 1, -1.0, ENGRAVE_D)]
        body = robust_cut(body, tcut)
    except Exception as e:
        print("  (text engraving skipped: %s)" % e)
    return body, inner


# ============================================================ style: organic
def organic(H, Rf, black, **_):
    """Lofted, softly lobed and twisted form (6 lobes) that swells and pinches
    like a turned gourd/stem, fading to a plain round flare at the top so the
    PCB seat is round. Black: the twist turns the other way (mirror image)."""
    nl, tw = 6, math.radians(110) * (-1 if black else 1)
    a_k = [(0, 0.02), (0.15, 0.06), (0.45, 0.10), (0.7, 0.05), (0.86, 0.0), (1.0, 0.0)]
    R0 = Rf / (1 + a_k[0][1])
    R_k = [(0, R0), (0.05, R0 * 0.99), (0.22, max(0.62 * Rf, 7.0)), (0.45, max(0.40 * Rf, 6.0)),
           (0.66, max(0.52 * Rf, 7.6)), (0.84, 7.3), (1.0, 9.0)]

    def cosint(knots, u):
        for (u0, v0), (u1, v1) in zip(knots, knots[1:]):
            if u <= u1:
                t = (u - u0) / (u1 - u0)
                return v0 + (v1 - v0) * (1 - math.cos(math.pi * t)) / 2
        return knots[-1][1]

    wires = []
    NS = 20
    for i in range(NS + 1):
        u = i / NS
        z = u * H
        R, a, ph = cosint(R_k, u), cosint(a_k, u), tw * u
        pts = [V(R * (1 + a * math.cos(nl * th + ph)) * math.cos(th),
                 R * (1 + a * math.cos(nl * th + ph)) * math.sin(th), z)
               for th in [2 * math.pi * k / 72 for k in range(72)]]
        bs = Part.BSplineCurve()
        bs.interpolate(Points=pts, PeriodicFlag=True)
        wires.append(Part.Wire(bs.toShape()))
    body = Part.makeLoft(wires, True, False)
    samples = [(u * H, cosint(R_k, u) * (1 - cosint(a_k, u))) for u in [k / 100 for k in range(101)]]
    return body, inner_fn(samples)


STYLES = {"tech": tech, "saber": saber, "classic-wood": classic_wood, "organic": organic}


# ============================================================ common cuts
def finish(body, H, inner):
    tools = []
    zt = H - SEAT_DEPTH
    tools.append(Part.makeCylinder(SEAT_D / 2, SEAT_DEPTH + 1, V(0, 0, zt)))
    zl = zt - LEAD_DEPTH
    tools.append(Part.makeCylinder(LEAD_D / 2, LEAD_DEPTH + 0.1, V(0, 0, zl)))
    tools.append(Part.makeCylinder(TAG_D / 2, TAG_DEPTH + 1, V(0, 0, -1)))
    # ballast well: radius limited by the wall, never widening upward, 45 deg roof
    z0 = TAG_DEPTH - 0.05
    ztop = min(0.42 * H, zl - 3.0)
    well_vol = 0.0
    zw = None
    if ztop - z0 > 2.5:
        prof, r_prev = [], WELL_R_MAX
        n = 60
        for i in range(n + 1):
            z = z0 + (ztop - z0) * i / n
            r = min(r_prev, inner(z) - WELL_WALL, ztop - z)
            r_prev = r
            prof.append((max(r, 0.0), z))
        if prof[0][0] >= 2.5:
            # stop where the radius runs out
            cut = [(r, z) for r, z in prof if r > 0.05]
            zw = cut[-1][1]
            pts = [(0.0, z0)] + cut + [(0.0, zw)]
            well = revolve(pts)
            tools.append(well)
            well_vol = well.Volume
    vent_from = (zw - 0.5) if zw else TAG_DEPTH - 0.1
    tools.append(Part.makeCylinder(VENT_D / 2, zl - vent_from + 0.2, V(0, 0, vent_from)))
    out = body
    for t in tools:
        out = out.cut(t)
    out = out.removeSplitter()
    sols = out.Solids
    return (sols[0] if len(sols) == 1 else out), well_vol


def overhang_area(mesh):
    """Downward-facing area steeper than 45 deg from vertical (FDM-upright view), above the build plate."""
    area = 0.0
    for f in mesh.Facets:
        n = f.Normal
        if n.z < -0.7072 and min(p[2] for p in f.Points) > 0.05:
            area += f.Area
    return area


def _mesh(shape, fine=True):
    if fine:
        return MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.02, AngularDeflection=0.15, Relative=False)
    return MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.12, AngularDeflection=0.45, Relative=False)


def part_name(piece, section, colour=None):
    """Saber part file name (user, 2026-11-22): "<L>-<Section>-<Colour>", e.g. "K-Top-Black",
    "Q-Crown-White"; the metal middle is shared by both colours: "B-Middle"."""
    L = CFG["pieces"][piece]["letter"]
    if section == "middle":
        return L + "-Middle"
    return "%s-%s-%s" % (L, section.capitalize(), colour.capitalize())


def middle_name(piece):
    """Shared metal middle of a saber piece, both colours: "B-Middle" for the bishop."""
    return part_name(piece, "middle")


def _export(shape, base):
    shape.exportStep(base + ".step")


SABER_PARTS = ("top", "middle", "bottom", "nut", "bolt", "standoff", "orings", "floor", "tag", "cover")
_SABER_CLEANED = set()


def _clean_saber_outputs(cdir, pdir):
    """Remove files from earlier saber builds (one-piece bodies, hilt/core, old previews)."""
    import glob
    for d in (cdir, pdir):
        if d in _SABER_CLEANED:
            continue
        _SABER_CLEANED.add(d)
        for f in glob.glob(os.path.join(d, "*")):
            b = os.path.basename(f)
            if (b.endswith(("-hilt.step", "-hilt.stl", "-core.step", "-core.stl",
                            "-white-middle.step", "-black-middle.step", ".stl"))   # middles are shared now; no STL
                    or ("-white-x-" in b or "-white-sec-" in b or "-black-x-" in b)
                    or (d == cdir and re.match(r"^[a-z]+-(white|black)-(top|bottom|crown)\.step$", b))
                    or (b.count("-") == 1 and b.endswith((".step", ".stl")) and d == cdir)):
                os.remove(f)


def emit_saber(body, H, total, foot, name, colour, cfg, pc, cdir, pdir, sdir, info):
    """Saber: split into top / brass middle / bottom, write every part, previews and info."""
    _clean_saber_outputs(cdir, pdir)
    plan = dict(SABER_PLAN)
    parts = finish_saber(body, H, plan)
    cap = LAST_CAP
    base = os.path.join(cdir, "%s-%s" % (name, colour))
    files = [("top", parts["top"]), ("middle", parts["middle"]), ("bottom", parts["bottom"])]
    if cap is not None:
        files.append(("crown", cap))
    ok = True
    for k, sh in files:
        if k == "middle":
            # One middle per piece for both colours (user, 2026-11-22): the white and black
            # middles are identical (checked 2026-11-22: no difference at any height; the
            # D-keys are cut after the black mirror, so they face the same way). Written once,
            # from the black build, as "<letter>-Middle" (K-, Q-, B-, N-, R-, P-Middle).
            if colour == "black":
                _export(sh, os.path.join(cdir, middle_name(name)))
        else:
            _export(sh, os.path.join(cdir, part_name(name, k, colour)))
        ok = ok and sh.isValid() and len(sh.Solids) == 1
    pm = Mesh.Mesh()                                  # assembled preview (line-ups, heights)
    for _, sh in files:
        pm.addMesh(_mesh(sh, False))
    pm.write(os.path.join(pdir, "%s-%s.stl" % (name, colour)))
    every = dict(parts)
    if cap is not None:
        every["crown"] = cap
    if cfg == "standard":                             # per-part previews: exploded view, sections line-up
        for k, sh in every.items():
            _mesh(sh, False).write(os.path.join(pdir, "%s-%s-x-%s.stl" % (name, colour, k)))
        if colour == "white":
            cutter = Part.makeBox(80, 80, H + 80, V(0, -40, -10))
            for k, sh in every.items():
                if k != "crown":
                    _mesh(sh.cut(cutter), False).write(os.path.join(pdir, "%s-white-sec-%s.stl" % (name, k)))
            if name in ("king", "rook"):              # single-colour section used by preview-detail
                sec = Mesh.Mesh()
                for _, sh in files:
                    sec.addMesh(_mesh(sh.cut(cutter), False))
                sec.write(os.path.join(pdir, "%s-white-section.stl" % name))
    resin = sum(sh.Volume for k, sh in files if k != "middle") / 1000 * RESIN
    mid_mat, mid_rho = MIDDLE_MATERIAL[colour]
    brass_mid = parts["middle"].Volume / 1000 * mid_rho
    small = sum(parts[k].Volume for k in ("nut", "bolt", "standoff") if k in parts) / 1000 * BRASS
    so = plan.get("standoff")
    hw = []
    if plan["bolt_ok"]:
        hw.append({"part": "screw", "desc": "brass %s M4 x %d, hex drive" % (plan["head"], plan["bolt"]),
                   "mcmaster": HEADS[plan["head"]][4][plan["bolt"]], "qty": 1})
        for a in (plan.get("so_stack") or []):
            hw.append({"part": "standoff", "desc": "brass male-female hex standoff M4, %d mm, 6 mm hex" % a,
                       "mcmaster": STANDOFF[a][0], "qty": 1})
        hw.append({"part": "nut", "desc": "brass hex nut M4 (DIN 934)", "mcmaster": NUT_PN, "qty": 1})
    if plan.get("orings"):                            # white silicone (user, 2026-11-24); part to be sourced
        from collections import Counter
        for oid, q in sorted(Counter(i for _, i, _ in plan.get("oring_list", [])).items()):
            if colour == "white":                     # white rings on white knights, black on black (user)
                hw.append({"part": "o-ring", "desc": "O-ring %g x 2 mm, white silicone (VMQ)" % oid,
                           "mcmaster": "TBD (white; Buna-N size ref %s)" % ORINGS_2MM[oid], "qty": q})
            else:
                hw.append({"part": "o-ring", "desc": "O-ring %g x 2 mm Buna-N, black" % oid,
                           "mcmaster": ORINGS_2MM[oid], "qty": q})
    walls = plan.get("walls", {})
    hb = body.BoundBox
    fide_lo, fide_hi = 0.4 * total, 0.5 * total
    rec = {
        "body_height": round(H, 2), "total_height": round(total, 2),
        "foot": round(foot, 2), "foot_pct_of_height": round(100 * foot / total, 1),
        "foot_within_fide": fide_lo - 1e-6 <= foot <= fide_hi + 1e-6,
        "max_width": round(max(hb.XLength, hb.YLength), 2),
        "seam_bottom_middle_z": round(plan["z_lo"], 2), "seam_middle_top_z": round(plan["z_hi"], 2),
        "brass_middle_height": round(plan["z_hi"] - plan["z_lo"], 2),
        "brass_middle_max_dia": round(max(parts["middle"].BoundBox.XLength, parts["middle"].BoundBox.YLength), 2),
        "brass_middle_g": round(brass_mid, 1),
        "middle_material": mid_mat,
        "bolt": (("M4 x %d brass %s" % (plan["bolt"], plan["head"])) + (" + standoff %s mm" % " + ".join(str(a) for a in plan["so_stack"]) if so else ""))
                if plan["bolt_ok"] else None,
        "bolt_len": plan["bolt"], "standoff_len": so, "bolt_seat_z": round(plan["seat"], 2),
        "hardware": hw,
        "oring_groove_depth": plan.get("oring_groove_depth"),
        "resin_g": round(resin, 1),
        "mass_g_total_est": round(resin + brass_mid + small + 0.6 * RESIN, 1),
        "min_walls_mm": walls,
        "valid_single_solids": ok,
        "component": pc["component"], "component_height": pc["component_height"],
        "top_of_piece": round(max(hb.ZMax, cap.BoundBox.ZMax if cap is not None else 0.0,
                                  H + PCB_PROUD + pc["component_height"]), 2),
    }
    info["saber/%s/%s-%s" % (cfg, name, colour)] = rec
    bad = (not ok) or (not plan["bolt_ok"]) or min(walls.values() or [9]) < 0.8
    print("saber/%-26s body %5.1f  brass %4.1f-%4.1f (%4.1f mm, %5.1f g)  bolt %-6s total %5.1f g  foot %4.1f%s  walls %s%s" % (
        "%s/%s-%s" % (cfg, name, colour), H, plan["z_lo"], plan["z_hi"], plan["z_hi"] - plan["z_lo"], brass_mid,
        (("M4x%d" % plan["bolt"]) + ("+SO%d" % so if so else "")) if plan["bolt_ok"] else "NONE",
        rec["mass_g_total_est"], foot,
        "" if rec["foot_within_fide"] else "(!FIDE)", walls, "   <-- CHECK" if bad else ""))
    sys.stdout.flush()


def write_saber_discs(sdir):
    for k, h in (("floor-disc", FLOOR_T), ("tag-cover", COVER_T)):
        _export(cyl(DISC_D / 2, 0.0, h), os.path.join(sdir, k))


def main():
    info = {}
    if not ONLY or "saber" in ONLY:
        os.makedirs(paths.style_dir("saber"), exist_ok=True)
        write_saber_discs(paths.style_dir("saber"))
    for style, fn in STYLES.items():
        if ONLY and style not in ONLY:
            continue
        sdir = paths.style_dir(style)
        for cfg, scale in CFG["heights"].items():
            pdir = paths.preview_dir(style, cfg)
            os.makedirs(pdir, exist_ok=True)
            for name, pc in CFG["pieces"].items():
                cdir = paths.piece_dir(style, cfg, name)
                os.makedirs(cdir, exist_ok=True)
                total = pc["fide_height"] * scale
                H = total - PCB_PROUD - pc["component_height"]
                if style == "saber" and name in CROWN and SABER_CROWNS:   # the crown, not the chip, is the top
                    H = total - crown_top(name)
                foot = clamp(pc["foot"], 0.405 * total, 0.495 * total)   # FIDE 6.3.3 at this height
                if style == "saber":                       # the foot must hold the 22 mm tag recess
                    foot = max(foot, RECESS_D + 2 * FOOT_WALL)
                if style == "saber" and name in SABER_BODY_H_FROM:
                    # Body as tall as the design's original owner had it (user, 2026-11-30: an
                    # "illegal" height for now); the foot stays as for the piece's FIDE height.
                    src_name, src_comp = SABER_BODY_H_FROM[name]   # frozen: the knight's body before the 28 mm toroid
                    H = CFG["pieces"][src_name]["fide_height"] * scale - PCB_PROUD - src_comp
                    total = H + PCB_PROUD + pc["component_height"]
                Rf = foot / 2
                for colour in ("white", "black"):
                    global LAST_CAP
                    LAST_CAP = None
                    body, inner = fn(H, Rf, colour == "black", letter=pc["letter"], piece=name, comp_h=pc["component_height"])
                    tight = min(inner(z) for z in [H - 4.4 + 0.5 * i for i in range(9)])
                    if style == "saber":
                        emit_saber(body, H, total, foot, name, colour, cfg, pc, cdir, pdir, sdir, info)
                        continue
                    solid, well_vol = finish(body, H, inner)
                    tag = "%s/%s/%s-%s" % (style, cfg, name, colour)
                    ok = solid.isValid() and len(solid.Solids) == 1
                    base = os.path.join(cdir, "%s-%s" % (name, colour))
                    solid.exportStep(base + ".step")
                    m = MeshPart.meshFromShape(Shape=solid, LinearDeflection=0.02, AngularDeflection=0.15, Relative=False)
                    pm = MeshPart.meshFromShape(Shape=solid, LinearDeflection=0.15, AngularDeflection=0.5, Relative=False)
                    cap = LAST_CAP
                    cap_ok = None
                    if cap is not None:                    # separate crown cap: own files, and in the previews
                        cap_ok = cap.isValid() and len(cap.Solids) == 1
                        cap.exportStep(base + "-crown.step")
                        pm.addMesh(MeshPart.meshFromShape(Shape=cap, LinearDeflection=0.08, AngularDeflection=0.4, Relative=False))
                    pm.write(os.path.join(pdir, "%s-%s.stl" % (name, colour)))
                    if cfg == "standard" and colour == "white" and name in ("king", "rook"):
                        half = solid.fuse(cap) if cap is not None else solid
                        half = half.cut(Part.makeBox(60, 60, H + 40, V(0, -30, -5)))
                        hm = MeshPart.meshFromShape(Shape=half, LinearDeflection=0.1, AngularDeflection=0.4, Relative=False)
                        hm.write(os.path.join(pdir, "%s-%s-section.stl" % (name, colour)))
                    bb = solid.BoundBox
                    top = max(bb.ZMax, cap.BoundBox.ZMax if cap is not None else 0.0, H + PCB_PROUD + pc["component_height"])
                    rec = {
                        "body_height": round(H, 2), "total_height": round(total, 2),
                        "foot": round(foot, 2), "foot_pct_of_height": round(100 * foot / total, 1), "max_width": round(max(bb.XLength, bb.YLength), 2),
                        "volume_cm3": round(solid.Volume / 1000, 2),
                        "mass_g_resin": round(solid.Volume / 1000 * RESIN, 1),
                        "ballast_well_cm3": round(well_vol / 1000, 2),
                        "valid_single_solid": ok,
                        "min_r_round_lead_well": round(tight, 2),
                        "overhang_mm2_fdm": round(overhang_area(m), 1),
                        "component": pc["component"], "component_height": pc["component_height"],
                        "top_of_piece": round(top, 2),
                    }
                    if cap is not None:
                        rec.update({"crown_cap_valid_single_solid": cap_ok,
                                    "crown_cap_mass_g_resin": round(cap.Volume / 1000 * RESIN, 1),
                                    "crown_cap_max_width": round(max(cap.BoundBox.XLength, cap.BoundBox.YLength), 2)})
                        ok = ok and cap_ok
                    info[tag] = rec
                    flag = "" if ok and tight >= TOP_NEED_R - 0.05 else "   <-- CHECK"
                    print("%-36s body %5.1f  total %5.1f  %5.1f g  well %4.1f cm3  ovh %6.1f%s" % (
                        tag, H, total, rec["mass_g_resin"], rec["ballast_well_cm3"], rec["overhang_mm2_fdm"], flag))
                    sys.stdout.flush()
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "bodies-info.json")
    old = json.load(open(path)) if (ONLY and os.path.exists(path)) else {}
    old.update(info)
    json.dump(old, open(path, "w"), indent=1)
    print("wrote", path)


main()
