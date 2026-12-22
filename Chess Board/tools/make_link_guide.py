"""Link guide: one small printed part that clips onto the link post PCB and keeps each
tile lined up with its pogo pins until they have let go (user, 2026-12-20: "lift the PCBA
without risk to shorting a 5V rail to the SPI ... restrict the motion of the pads").

Why here: on each tile +5V (J3.5) is next to GND and LINK_MOSI, 2.54 mm pitch, so a tile
that slides ~1 mm on live pins bridges them. The magnet target L1 sits in the middle of
the pads and hangs 2 mm under the tile; the pins (free tip Z 53) let go after the tile
has risen 1.0 mm. So a collar round L1 holds the tile sideways for the whole contact.
It can't be part of the 4 corners: the link post PCB lies between them and the tiles, and
its magnet holes are full of magnet.

Base coordinates (make_base.py). Run: FreeCAD's python tools/make_link_guide.py
Prints as it stands (Z 48 face on the plate), no supports.
"""
import json, math, os, sys
sys.path.append(r"C:\Program Files\FreeCAD 0.21\bin")
import FreeCAD, Part, MeshPart  # noqa: E402
V = FreeCAD.Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths                                   # noqa: E402
import link_post_fixture as F                  # noqa: E402

C, Z0, TILE = F.C, F.PCB_TOP, F.B.BOARD_Z      # 224, 48.0, 52.0
LX, LY = F.MAG_AT                              # L1 / magnet centre, one per tile
# L1: cjiang FXL0420, 4.4 +-0.35 x 4.2 +-0.25 x 2.0 max (Bourns SRP4020TA 4.45 x 4.06 x 1.8)
L1 = (4.4, 4.2)
PLAY = 0.3                                     # collar to L1, per side
WX, WY = L1[0] / 2 + PLAY, L1[1] / 2 + PLAY    # half window: 2.5 x 2.4
LEAD = 0.15                                    # 45 deg lead-in at the collar's top
TOP = TILE - 0.15                              # 51.85: as tall as it can be, for the longest grip
# Pivot at the board's centre, where the 4 tiles' corners meet. Without it a tile lifted by its
# outer corner can rock on something further out, and the pins nearest the centre let go late.
PIV_HX, PIV_HY, PIV_TOP = 1.0, 0.6, TILE - 0.05
SLAB = 49.9                                    # base plate: pogo housing height, under the tiles' U6/D2
SLAB_HX, SLAB_HY = 11.8, 14.2
COL_X0, COL_X1 = 0.0, LX + WX + 2.1            # collars joined across x = 0, 2.1 mm wall outside
COL_HY = 3.3                                   # half width in y: clear of the pogo barrels and J3's pads
MAG_R = 3.3                                    # round the 6 mm magnet; narrows to the window above it
# pogo housings: 10.2 x 2.5 mm, centred on F.STRIPS
H_X, H_Y, H_GAP = 5.1, 1.25, 0.25
RIB_W, RIB_OVER = 0.6, 0.05                    # crush ribs: 0.05 mm interference on the housing's sides


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(C + x0, C + y0, z0))


def guide():
    slab = F.rrect(SLAB_HX, SLAB_HY, 1.5, Z0, SLAB)
    adds, cuts, ribs = [], [], []
    for sy in (-1, 1):
        cy = sy * LY
        col = box(-COL_X1, COL_X1, cy - COL_HY, cy + COL_HY, SLAB - 0.5, TOP)
        col = col.makeFillet(1.0, [e for e in col.Edges if e.BoundBox.ZLength > 1])
        adds.append(col)
        for sx in (-1, 1):
            cx = sx * LX
            cuts.append(Part.makeCylinder(MAG_R, SLAB - Z0 + 1, V(C + cx, C + cy, Z0 - 1)))
            r1 = 2.4
            cuts.append(Part.makeCone(MAG_R, r1, MAG_R - r1, V(C + cx, C + cy, SLAB)))   # 45 deg, holds the magnet down
            cuts.append(box(cx - WX, cx + WX, cy - WY, cy + WY, SLAB, TOP + 1))
            def rect(g, z):
                p = [V(C + cx + a * (WX + g), C + cy + b * (WY + g), z) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                return Part.makePolygon(p + [p[0]])
            cuts.append(Part.makeLoft([rect(0, TOP - LEAD), rect(LEAD + 0.1, TOP + 0.1)], True))
    for cx, cy in F.STRIPS:
        cuts.append(box(cx - H_X - H_GAP, cx + H_X + H_GAP, cy - H_Y - H_GAP, cy + H_Y + H_GAP, Z0 - 1, TOP + 1))
        for s in (-1, 1):
            for dx in (-2.54, 2.54):
                a, b = sorted((cy + s * (H_Y - RIB_OVER), cy + s * (H_Y + H_GAP + 0.3)))
                ribs.append(box(cx + dx - RIB_W / 2, cx + dx + RIB_W / 2, a, b, Z0 + 0.5, SLAB))
    adds.append(box(-PIV_HX, PIV_HX, -PIV_HY, PIV_HY, SLAB - 0.5, PIV_TOP))
    body = slab.fuse(adds).cut(cuts).fuse(ribs).removeSplitter()
    return body


def main():
    g = guide()
    bb = g.optimalBoundingBox()
    pcb = F.link_post_pcb()
    post = F.post()
    parts = []
    for name, x0, x1, y0, y1, z0 in F.B.pcba_boxes():
        if abs((x0 + x1) / 2 - C) < 20 and abs((y0 + y1) / 2 - C) < 20:
            b = Part.makeBox(x1 - x0, y1 - y0, TILE - z0, V(x0, y0, z0))
            d = round(g.distToShape(b)[0], 2)
            parts.append({"tile": name, "x": [round(x0 - C, 2), round(x1 - C, 2)], "y": [round(y0 - C, 2), round(y1 - C, 2)],
                          "hang": round(TILE - z0, 2), "gap": d, "overlap": round(g.common(b).Volume, 3)})
    mags = Part.makeCompound([Part.makeCylinder(3, 6, V(C + a * LX, C + b * LY, F.MAG_TOP - 6)) for a in (-1, 1) for b in (-1, 1)])
    info = {"size_mm": [round(v, 2) for v in (bb.XLength, bb.YLength, bb.ZLength)], "volume_cm3": round(g.Volume / 1000, 2),
            "solids": len(g.Solids), "valid": g.isValid(),
            "pcb_overlap_mm3 (crush ribs)": round(g.common(pcb).Volume, 3),
            "post_overlap_mm3": round(g.common(post).Volume, 3), "magnet_overlap_mm3": round(g.common(mags).Volume, 3),
            "magnet_gap_mm": round(g.distToShape(mags)[0], 2),
            "magnet_can_lift_out": g.common(mags.translated(V(0, 0, 1.0))).Volume < 0.01,
            "l1_play_mm": PLAY, "collar_top_z": TOP, "pivot_top_z": PIV_TOP, "tile_parts": parts}
    print(json.dumps(info, indent=1))
    q = g.copy(); q.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
    q.exportStep(os.path.join(paths.CAD_BOARD, "link_guide.step"))
    with open(os.path.join(paths.CAD_BOARD, "link-guide-info.json"), "w") as f:
        json.dump(info, f, indent=1)
    MeshPart.meshFromShape(Shape=g, LinearDeflection=0.03, AngularDeflection=0.2).write(os.path.join(paths.BUILD, "linkguide.stl"))


if __name__ == "__main__":
    main()
