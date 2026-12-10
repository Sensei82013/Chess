"""Preview renders of the piece bodies (normal Python 3 with numpy + matplotlib).

    python render_piece_bodies.py "<...>\\Chess Board"

Reads the coarse meshes make_piece_bodies.py writes to
paths.preview_dir (_build/pieces/<style>/<height>/) and writes, per style
(into paths.style_dir: CAD/Pieces for saber, CAD/Concepts/Pieces - <style> for the rest):
  preview-lineup.png   standard height, white set then black set, with the
                       PCB disc and a rough stand-in for the assumed component
  preview-heights.png  the white set at short / standard / tall, same scale
  preview-detail.png   king close-ups: white, black, underside, section
and CAD/Pieces/overview.png (all the line-ups).
"""
import os, sys, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = sys.argv[1]
ONLY = sys.argv[2].split(",") if len(sys.argv) > 2 else None
sys.path.insert(0, HERE)
import paths                           # noqa: E402
OUT = paths.CAD_PIECES
sys.argv = [sys.argv[0], OUT]          # render_base reads argv[1] when imported
import render_base as rb               # noqa: E402
import matplotlib.pyplot as plt        # noqa: E402

CFG = json.load(open(os.path.join(HERE, "piece_bodies.json")))
ORDER = ["king", "queen", "bishop", "knight", "rook", "pawn"]
STYLES = ["tech", "saber", "classic-wood", "organic"]
PCB_PROUD, SEAT = 0.6, 1.0
COL = {"white": (0.90, 0.89, 0.86), "black": (0.20, 0.20, 0.21), "pcb": (0.06, 0.06, 0.07),
       "ic": (0.13, 0.13, 0.14), "alu": (0.72, 0.72, 0.75), "copper": (0.78, 0.45, 0.22),
       "red": (0.55, 0.12, 0.12), "can": (0.30, 0.30, 0.34)}
info = json.load(open(os.path.join(OUT, "bodies-info.json")))


# ------------------------------------------------------------ mesh primitives
def box(cx, cy, z0, sx, sy, sz):
    x0, x1, y0, y1, z1 = cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, z0 + sz
    v = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                  [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]])
    f = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
         (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    return v[np.array(f)]


def cyl(cx, cy, z0, r, h, n=40):
    t = np.linspace(0, 2 * np.pi, n + 1)
    tris = []
    for a, b in zip(t, t[1:]):
        p0, p1 = [cx + r * np.cos(a), cy + r * np.sin(a)], [cx + r * np.cos(b), cy + r * np.sin(b)]
        tris += [[[*p0, z0], [*p1, z0], [*p1, z0 + h]], [[*p0, z0], [*p1, z0 + h], [*p0, z0 + h]],
                 [[cx, cy, z0 + h], [*p0, z0 + h], [*p1, z0 + h]], [[cx, cy, z0], [*p1, z0], [*p0, z0]]]
    return np.array(tris, float)


def torus_upright(cx, cy, zc, R, r, n=40, m=16):
    """Ring in the XZ plane (a toroid standing on its edge)."""
    u, v = np.linspace(0, 2 * np.pi, n + 1), np.linspace(0, 2 * np.pi, m + 1)

    def P(a, b):
        rr = R + r * np.cos(b)
        return [cx + rr * np.cos(a), cy + r * np.sin(b), zc + rr * np.sin(a)]
    tris = []
    for a0, a1 in zip(u, u[1:]):
        for b0, b1 in zip(v, v[1:]):
            tris += [[P(a0, b0), P(a1, b0), P(a1, b1)], [P(a0, b0), P(a1, b1), P(a0, b1)]]
    return np.array(tris, float)


def component(name, z):
    """Rough stand-ins for the ASSUMED components (tools/piece_bodies.json), sitting on the PCB at z."""
    if name == "king":     # LQFP64 + finned heatsink, 12 mm
        parts = [(box(0, 0, z, 12, 12, 0.3), "alu"), (box(0, 0, z, 10, 10, 1.4), "ic"),
                 (box(0, 0, z + 1.4, 12, 12, 1.6), "alu")]
        parts += [(box(0, -5 + 2.5 * k, z + 3.0, 12, 1.0, 9.0), "alu") for k in range(5)]
        return parts
    if name == "queen":    # bare LQFP64
        return [(box(0, 0, z, 12, 12, 0.3), "alu"), (box(0, 0, z, 10, 10, 1.6), "ic")]
    if name == "bishop":   # TO-220 + clip heatsink, 25 mm
        return [(box(0, 0, z + 2, 10, 4.5, 15), "ic"), (box(0, 1.6, z + 2, 10, 1.3, 21), "alu"),
                (box(0, 3.2, z + 1, 16, 1.2, 24), "alu")]
    if name == "knight":   # Wurth 7447070 toroid at its largest (datasheet: OD 25 +/-2, 11.5 max thick, 1.0 standoff)
        return [(torus_upright(0, 0, z + 1.0 + 13.5, 7.75, 5.75), "copper")]
    if name == "rook":     # Rubycon 16 x 31.5 can
        return [(cyl(0, 0, z + 2.0, 8.0, 31.5), "red"), (cyl(0, 0, z + 33.4, 6.8, 0.1), "can")]
    return [(cyl(0, 0, z, 4.0, 12.0), "can")]                               # pawn


SILVER = (0.80, 0.81, 0.83)                # 316L middle, black pieces
GOLD = (0.86, 0.68, 0.32)                  # brass middle, white pieces (user, 2026-11-24)
MID = {"white": GOLD, "black": SILVER}


def section_meshes(style, cfg, name, colour):
    """Saber sections (top / brass middle / bottom / crown) if the generator wrote them for
    this height, as [(triangles, rgb)]; else None."""
    d = paths.preview_dir(style, cfg)
    f = lambda k: os.path.join(d, "%s-%s-x-%s.stl" % (name, colour, k))
    if not os.path.exists(f("middle")):
        return None
    out = []
    for k in ("bottom", "middle", "top", "crown", "orings"):
        if os.path.exists(f(k)):
            out.append((rb.read_stl(f(k)), MID[colour] if k == "middle" else ORINGC[colour] if k == "orings" else COL[colour]))
    return out


def piece_polys(style, cfg, name, colour, x, y=0.0, with_comp=True):
    secs = section_meshes(style, cfg, name, colour)
    if secs:
        polys, cols = [], []
        for t, rgb in secs:
            t = t + np.array([x, y, 0.0])
            polys += list(t); cols += list(rb.shade(t, rgb))
    else:
        t = rb.read_stl(os.path.join(paths.preview_dir(style, cfg), "%s-%s.stl" % (name, colour)))
        t = t + np.array([x, y, 0.0])
        polys, cols = list(t), list(rb.shade(t, COL[colour]))
    if with_comp:
        H = info["%s/%s/%s-%s" % (style, cfg, name, colour)]["body_height"]
        pcb = cyl(0, 0, H - SEAT, 6.35, 1.6) + np.array([x, y, 0])
        polys += list(pcb); cols += list(rb.shade(pcb, COL["pcb"]))
        for tri, c in component(name, H + PCB_PROUD):
            tri = tri + np.array([x, y, 0])
            polys += list(tri); cols += list(rb.shade(tri, COL[c]))
    return polys, cols


def squares(n, x0=-25.0, y0=-25.0, start_dark=False):
    q, c = [], []
    for i in range(n):
        xa = x0 + 50 * i
        q.append([[xa, y0, -0.05], [xa + 50, y0, -0.05], [xa + 50, y0 + 50, -0.05], [xa, y0 + 50, -0.05]])
        dark = (i % 2 == 0) == start_dark
        c.append((0.10, 0.10, 0.11) if dark else (0.80, 0.80, 0.78))
    return q, c


def lineup(style, cfg, colours, with_comp=True):
    polys, cols = [], []
    k = 0
    for colour in colours:
        for name in ORDER:
            p, c = piece_polys(style, cfg, name, colour, 50.0 * k, with_comp=with_comp)
            polys += p; cols += c; k += 1
    q, c = squares(k)
    return polys + q, cols + c, k


def label_stack(pngs, labels, out, title=None, width=16):
    imgs = [plt.imread(p) for p in pngs]
    hs = [im.shape[0] / im.shape[1] for im in imgs]
    fig, axs = plt.subplots(len(imgs), 1, figsize=(width, width * sum(hs) * 1.12 + (0.6 if title else 0)),
                            gridspec_kw={"height_ratios": hs})
    axs = np.atleast_1d(axs)
    for ax, im, lab in zip(axs, imgs, labels):
        ax.imshow(im); ax.set_axis_off()
        ax.set_title(lab, loc="left", fontsize=13, family="monospace")
    if title:
        fig.suptitle(title, fontsize=16, family="monospace", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(out, dpi=110, facecolor="white")
    plt.close(fig)
    print("wrote", out)


BRASSC = (0.86, 0.70, 0.34)
ORINGC = {"white": (0.93, 0.93, 0.91), "black": (0.10, 0.10, 0.11)}   # O-rings match the piece (user, 2026-11-24)
XLABEL = [("top", "top (SLA, piece colour)"), ("crown", "crown cap (SLA, piece colour)"),
          ("middle", "middle: brass (white) / 316L (black)"), ("bottom", "bottom (SLA, piece colour)"),
          ("orings", "O-rings 2 mm (knight; white on white, black on black)"),
          ("bolt", "M4 brass socket head screw"), ("standoff", "M4 brass standoff (long pieces)"), ("nut", "M4 brass nut"),
          ("floor", "floor disc 2.5 / cover disc 0.5 (SLA)"), ("tag", "22 mm on-metal NFC tag")]


def xcol(k, colour):
    return {"top": COL[colour], "crown": COL[colour], "bottom": COL[colour], "middle": MID[colour],
            "bolt": BRASSC, "nut": BRASSC, "standoff": BRASSC, "orings": ORINGC[colour], "floor": (0.55, 0.55, 0.57), "cover": (0.55, 0.55, 0.57),
            "tag": (0.12, 0.40, 0.48)}[k]


def saber_underside():
    """preview-underside.png: the white set's bottom sections seen from below, without the tag
    stack, so the letter and number engraved on the recess ceiling and the foot ring show."""
    pdir = paths.preview_dir("saber", "standard")
    tmp = paths.RENDER_TMP
    pngs = []
    for name in ORDER:
        f = os.path.join(pdir, "%s-white-x-bottom.stl" % name)
        t = rb.read_stl(f)
        cols = np.array(rb.shade(t, COL["white"], light=(-0.3, -0.5, -0.9)))
        zm = t[:, :, 2].mean(axis=1)                  # engraving floors (0.3 mm deep) in a dark tone
        flat = np.abs(t[:, :, 2].max(axis=1) - t[:, :, 2].min(axis=1)) < 1e-3
        eng = flat & ((np.abs(zm - 0.3) < 0.02) | (np.abs(zm - 3.9) < 0.02))
        cols[eng] = (0.25, 0.25, 0.27)
        o = os.path.join(tmp, "saber-under-%s.png" % name)
        rb.render(o, -88, -90, list(t), list(cols), center=(0, 0, 2), span=48, size=(700, 700), ss=2)
        pngs.append(o)
    fig, axs = plt.subplots(1, 6, figsize=(18, 3.6))
    for ax, o, name in zip(axs, pngs, ORDER):
        ax.imshow(plt.imread(o)); ax.set_axis_off(); ax.set_title(name, fontsize=11, family="monospace")
    fig.suptitle("saber bottoms from below (white, standard, tag stack removed): letter and number on the "
                 "recess ceiling, and on the foot ring where it is wide enough", family="monospace", x=0.01, ha="left", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    out = os.path.join(paths.style_dir("saber"), "preview-underside.png")
    fig.savefig(out, dpi=110, facecolor="white"); plt.close(fig)
    print("wrote", out)


def saber_exploded():
    """Saber sections (standard height):
    preview-sections.png  both sets assembled: top and bottom in the piece colour, brass middle silver
    preview-exploded.png  the white set pulled apart along the axis, in assembly order
    preview-joint.png     the white set assembled and cut in half"""
    sdir = os.path.join(paths.style_dir("saber"))
    pdir = paths.preview_dir("saber", "standard")
    tmp = paths.RENDER_TMP
    from matplotlib.patches import Patch

    def load(name, colour, part, kind="x"):
        f = os.path.join(pdir, "%s-%s-%s-%s.stl" % (name, colour, kind, part))
        return rb.read_stl(f) if os.path.exists(f) else None

    def legend(colour="white", extra=True):
        h = [Patch(facecolor=xcol(k, colour), edgecolor="0.4", label=t) for k, t in XLABEL]
        if extra:
            h.append(Patch(facecolor=COL["pcb"], label="PCB + component (stand-in)"))
        return h

    # ---- 1. both sets assembled, coloured by section
    p, c, k = lineup("saber", "standard", ["white", "black"])
    out = os.path.join(sdir, "preview-sections.png")
    rb.render(out, 8, -90, p, c, center=(50 * (k - 1) / 2, 0, 52), span=125.0,
              size=(int(1000 * (50 * k + 20) / 125.0), 1000), ss=1)
    im = plt.imread(out)
    fig, ax = plt.subplots(figsize=(18, 18 * im.shape[0] / im.shape[1] + 1.3))
    ax.imshow(im); ax.set_axis_off()
    ax.set_title("saber, standard height: white set (white top, gold brass middle, white bottom) | "
                 "black set (black top, 316L silver middle, black bottom)", family="monospace", fontsize=11, loc="left")
    fig.legend(handles=[Patch(facecolor=COL["white"], edgecolor="0.4", label="top / bottom, white pieces"),
                        Patch(facecolor=COL["black"], label="top / bottom, black pieces"),
                        Patch(facecolor=GOLD, edgecolor="0.4", label="middle, white: brass"),
                        Patch(facecolor=SILVER, edgecolor="0.4", label="middle, black: 316L")],
               loc="lower center", ncol=3, frameon=False, fontsize=11)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out, dpi=110, facecolor="white"); plt.close(fig)
    print("wrote", out)

    # ---- 2. exploded, white set
    cols_all = []
    for name in ORDER:
        r = info["saber/standard/%s-white" % name]
        H = r["body_height"]
        m = {kk: load(name, "white", kk) for kk in ("bottom", "middle", "top", "crown", "nut", "bolt", "standoff", "orings", "floor", "tag", "cover")}
        zmin = lambda t: t[:, :, 2].min()
        zmax = lambda t: t[:, :, 2].max()
        dz = {"bottom": 0.0}
        under = zmin(m["bottom"])
        if m["nut"] is not None:
            dz["nut"] = under - 8.0 - zmax(m["nut"]); under = zmin(m["nut"]) + dz["nut"]
        for kk in ("floor", "tag", "cover"):
            dz[kk] = under - 5.0 - zmax(m[kk]); under = zmin(m[kk]) + dz[kk]
        if m["standoff"] is not None:
            dz["standoff"] = 0.0
        lo_top = max(zmax(m["bottom"]), zmax(m["standoff"]) if m["standoff"] is not None else 0.0)
        dz["middle"] = lo_top + 10.0 - zmin(m["middle"])
        dz["orings"] = dz["middle"]
        dz["top"] = zmax(m["middle"]) + dz["middle"] + 10.0 - zmin(m["top"])
        top_end = zmax(m["top"]) + dz["top"]
        if m["bolt"] is not None:
            dz["bolt"] = top_end + 8.0 - zmin(m["bolt"]); top_end = zmax(m["bolt"]) + dz["bolt"]
        pcb_dz = top_end + 8.0 - (H - SEAT)
        comp_top = H + PCB_PROUD + r["component_height"] + pcb_dz
        if m["crown"] is not None:
            dz["crown"] = comp_top + 8.0 - zmin(m["crown"])
        polys, cols = [], []
        for kk, t in m.items():
            if t is None:
                continue
            t = t + np.array([0, 0, dz[kk]])
            polys += list(t); cols += list(rb.shade(t, xcol(kk, "white")))
        pcb = cyl(0, 0, H - SEAT + pcb_dz, 6.35, 1.6)
        polys += list(pcb); cols += list(rb.shade(pcb, COL["pcb"]))
        for tri, cc in component(name, H + PCB_PROUD + pcb_dz):
            polys += list(tri); cols += list(rb.shade(tri, COL[cc]))
        cols_all.append((name, polys, cols))
    zs = np.concatenate([np.array(pp)[:, :, 2].ravel() for _, pp, _ in cols_all])
    z0, z1 = zs.min() - 4, zs.max() + 4
    span = z1 - z0
    pngs = []
    for name, polys, cols in cols_all:
        o = os.path.join(tmp, "saber-x-%s.png" % name)
        rb.render(o, 10, -90, polys, cols, center=(0, 0, (z0 + z1) / 2), span=span,
                  size=(int(1500 * 60 / span), 1500), ss=1)
        pngs.append(o)
    imgs = [plt.imread(pp) for pp in pngs]
    fig, axs = plt.subplots(1, 6, figsize=(16, 14))
    for ax, im, name in zip(axs, imgs, ORDER):
        r = info["saber/standard/%s-white" % name]
        ax.imshow(im); ax.set_axis_off()
        ax.set_title("%s\nbrass %.0f mm, %.0f g\n%s, ~%.0f g total" % (
            name, r["brass_middle_height"], r["brass_middle_g"],
            (("M4x%d" % r["bolt_len"]) + (" +SO%d" % r["standoff_len"] if r.get("standoff_len") else "")) if r["bolt_len"] else "glued", r["mass_g_total_est"]),
            fontsize=10, family="monospace")
    fig.legend(handles=legend(), loc="lower center", ncol=3, fontsize=10, frameon=False)
    fig.suptitle("saber sections, exploded (white set, standard height). Assembly: nut, then floor disc + tag + cover "
                 "into the bottom; brass middle on the bottom's key; top on the brass; bolt down through all three; "
                 "PCB; crown cap", family="monospace", x=0.01, ha="left", fontsize=10, wrap=True)
    fig.tight_layout(rect=(0, 0.07, 1, 0.95))
    out = os.path.join(sdir, "preview-exploded.png")
    fig.savefig(out, dpi=110, facecolor="white"); plt.close(fig)
    print("wrote", out)

    # ---- 3. assembled half sections, white set
    pngs = []
    for name in ORDER:
        polys, cols = [], []
        for kk in ("bottom", "middle", "top", "crown", "nut", "bolt", "standoff", "orings", "floor", "tag", "cover"):
            t = load(name, "white", kk, "sec")
            if t is None and kk == "crown":
                t = load(name, "white", kk, "x")
            if t is None:
                continue
            polys += list(t); cols += list(rb.shade(t, xcol(kk, "white"), light=(0.9, -0.3, 0.5)))
        o = os.path.join(tmp, "saber-sec-%s.png" % name)
        rb.render(o, 4, 0, polys, cols, center=(0, 0, 50), span=104, size=(560, 1100), ss=2)
        pngs.append(o)
    imgs = [plt.imread(pp) for pp in pngs]
    fig, axs = plt.subplots(1, 6, figsize=(16, 6.6))
    for ax, im, name in zip(axs, imgs, ORDER):
        ax.imshow(im); ax.set_axis_off(); ax.set_title(name, fontsize=11, family="monospace")
    fig.legend(handles=legend(extra=False), loc="lower center", ncol=4, fontsize=10, frameon=False)
    fig.suptitle("saber sections, assembled and cut in half (white set, same scale)", family="monospace", x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.1, 1, 0.95))
    out = os.path.join(sdir, "preview-joint.png")
    fig.savefig(out, dpi=110, facecolor="white"); plt.close(fig)
    print("wrote", out)


def main():
    tmp = paths.RENDER_TMP
    os.makedirs(tmp, exist_ok=True)
    lineups = []
    for style in STYLES:
        if ONLY and style not in ONLY:
            continue
        sdir = os.path.join(paths.style_dir(style))
        # 1. line-up, standard height, white then black
        p, c, k = lineup(style, "standard", ["white", "black"])
        span = 125.0
        out = os.path.join(sdir, "preview-lineup.png")
        rb.render(out, 8, -90, p, c, center=(50 * (k - 1) / 2, 0, 52), span=span,
                  size=(int(1000 * (50 * k + 20) / span), 1000), ss=1)
        lineups.append(out)
        # 2. heights, white set, same scale for all three
        pngs = []
        for cfg in CFG["heights"]:
            p, c, k = lineup(style, cfg, ["white"])
            o = os.path.join(tmp, "%s-%s.png" % (style, cfg))
            rb.render(o, 8, -90, p, c, center=(125, 0, 56), span=128, size=(int(900 * 330 / 128), 900), ss=1)
            pngs.append(o)
        label_stack(pngs, ["%s  (FIDE x %.1f: king %.1f mm ... pawn %.1f mm, foot to top of component)" % (
            cfg.upper(), s, 95 * s, 50 * s) for cfg, s in CFG["heights"].items()],
            os.path.join(sdir, "preview-heights.png"), "%s: three heights, white set" % style, width=13)
        # 3. detail: king white / black iso, underside, section
        pngs = []
        for colour in ("white", "black"):
            p, c = piece_polys(style, "standard", "king", colour, 0, with_comp=False)
            o = os.path.join(tmp, "%s-king-%s.png" % (style, colour))
            rb.render(o, 18, -70, p, c, center=(0, 0, 42), span=92, size=(900, 1100), ss=2)
            pngs.append(o)
        t = rb.read_stl(os.path.join(paths.preview_dir(style, "standard"), "king-white.stl"))
        o = os.path.join(tmp, "%s-king-under.png" % style)
        rb.render(o, -62, -70, list(t), list(rb.shade(t, COL["white"], light=(-0.4, -0.7, -0.9))),
                  center=(0, 0, 20), span=70, size=(900, 1100), ss=2)
        pngs.append(o)
        t = rb.read_stl(os.path.join(paths.preview_dir(style, "standard"), "king-white-section.stl"))
        o = os.path.join(tmp, "%s-king-section.png" % style)
        rb.render(o, 4, 0, list(t), list(rb.shade(t, COL["white"], light=(0.9, -0.3, 0.5))),
                  center=(0, 0, 42), span=92, size=(900, 1100), ss=2)
        pngs.append(o)
        imgs = [plt.imread(x) for x in pngs]
        fig, axs = plt.subplots(1, 4, figsize=(18, 6.2))
        for ax, im, lab in zip(axs, imgs, (["king, white", "king, black", "underside (tag-stack recess)",
                                            "section (core, slug pocket, bolt)"] if style == "saber" else
                                           ["king, white", "king, black", "underside (tag pocket, ballast well)",
                                            "section (seat, lead well, vent, ballast well)"])):
            ax.imshow(im); ax.set_axis_off(); ax.set_title(lab, fontsize=11, family="monospace")
        fig.suptitle("%s: detail (standard height, no PCB/component)" % style, family="monospace", x=0.01, ha="left")
        fig.tight_layout()
        fig.savefig(os.path.join(sdir, "preview-detail.png"), dpi=110, facecolor="white")
        plt.close(fig)
        print("wrote", os.path.join(sdir, "preview-detail.png"))
        if style == "saber":
            saber_exploded()
        saber_underside()
    if not ONLY:
        label_stack(lineups, ["%s   white: K Q B N R P   |   black: K Q B N R P" % s.upper() for s in STYLES],
                    os.path.join(OUT, "overview.png"),
                    "Piece bodies, standard height (PCB + rough component stand-ins on top)", width=18)


main()
