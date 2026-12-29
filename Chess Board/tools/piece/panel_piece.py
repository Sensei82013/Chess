"""16-up panels of the piece's two boards, with JLCPCB order files. KiCad's Python.

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" "Chess Board/tools/piece/panel_piece.py"

Run fab_piece.py first: the panels are copies of the single boards and of the drive's checked BOM and CPL.
Writes PCBs/product/Piece Panels/: one .kicad_pcb per panel (generated, never edit) and fab/<panel>/.
A solid sheet with a 2 mm slot milled round every board; mouse-bite tabs hold it. Copper is copied filled, not refilled.
Angles are KiCad's: clockwise from the right, seen from the top.
"""
import csv, json, math, os, re, shutil, sys, tempfile
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fab_piece as fp                                                    # noqa: E402  (sets the other paths)
import paths, jlc_fit                                                     # noqa: E402
MM, TM = pcbnew.FromMM, pcbnew.ToMM
OUT = os.path.join(paths.TILES, "Piece Panels")
N, SLOT, RAIL, TAB, HOLE, HPITCH, NH = 4, 2.0, 5.0, 4.4, 0.5, 0.8, 5
C = 100.0                                                                 # the single boards are centred at (100, 100)
# tabs: (angle, radius of the row of holes). The drive's sit where copper stays > 0.6 mm away. The coil's charging turns run
# 0.28 mm from the rim, so only the back one (80 deg, where the turns step in) sits on the edge; the others leave a stub to file.
PANELS = {"Piece Drive": dict(r=14.0, pitch=34.0, tabs=[(35, 14.0), (150, 14.0), (210, 14.0), (330, 14.0)], fid=True),
          "Piece Coil": dict(r=14.9, pitch=36.0, tabs=[(80, 14.9), (200, 15.1), (320, 15.1)], fid=False)}


def size(p): return (N - 1) * p["pitch"] + 2 * (p["r"] + SLOT + RAIL)


def poly(pts):
    s = pcbnew.SHAPE_POLY_SET(); s.NewOutline()
    for x, y in pts: s.Append(MM(x), MM(y))
    return s


def line(b, p, q, w=0.05):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(w)); s.SetStart(p); s.SetEnd(q); b.Add(s)


def npth(b, ref, holes):
    f = pcbnew.FOOTPRINT(b); f.SetReference(ref); f.SetFPIDAsString("Panel:mouse-bites"); f.Reference().SetVisible(False); f.Value().SetVisible(False)
    f.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES); b.Add(f)
    f.SetPosition(pcbnew.VECTOR2I(MM(holes[0][0]), MM(holes[0][1])))
    for x, y in holes:
        p = pcbnew.PAD(f); p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); p.SetShape(pcbnew.PAD_SHAPE_CIRCLE); p.SetSize(pcbnew.VECTOR2I(MM(HOLE), MM(HOLE)))
        p.SetDrillSize(pcbnew.VECTOR2I(MM(HOLE), MM(HOLE))); p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask()); f.Add(p); p.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))


def fiducial(b, ref, x, y):
    f = pcbnew.FOOTPRINT(b); f.SetReference(ref); f.SetFPIDAsString("Panel:fiducial"); f.Reference().SetVisible(False); f.Value().SetVisible(False)
    f.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES); b.Add(f); f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    p = pcbnew.PAD(f); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p.SetShape(pcbnew.PAD_SHAPE_CIRCLE); p.SetSize(pcbnew.VECTOR2I(MM(1), MM(1)))
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask); p.SetLayerSet(ls); p.SetLocalSolderMaskMargin(MM(0.5)); f.Add(p); p.SetPosition(f.GetPosition())


def panel(name, p):
    """the panel board: every copy has its own net names, so DRC sees 16 separate boards"""
    src = os.path.join(paths.TILES, name, name + ".kicad_pcb"); out = os.path.join(OUT, name.replace(" ", "-") + "-x16")
    for d in (os.path.dirname(src), OUT):
        if any(f.endswith(".lck") for f in os.listdir(d)): raise SystemExit("close KiCad first: " + d)
    b = pcbnew.LoadBoard(src); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    outline = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(outline)
    outer = pcbnew.SHAPE_POLY_SET(outline.Outline(0))
    rim = MM(p["r"])
    onrim = lambda d: d.GetShape() == pcbnew.SHAPE_T_CIRCLE and abs(d.GetRadius() - rim) < 100
    draw = [d for d in b.GetDrawings()]
    for d in draw:                                                        # drive: the rim and its notches are the whole outline
        if d.GetLayer() == pcbnew.Edge_Cuts and (name == "Piece Drive" or onrim(d)): b.Remove(d)
    orig = (list(b.GetFootprints()), list(b.GetTracks()), list(b.Zones()), list(b.GetDrawings()))
    names = sorted({str(n) for n in b.GetNetsByName().keys()} - {""})
    keep = []
    for k in range(N * N - 1, -1, -1):                                    # copy 0 is the original itself, renamed last
        i, j = k % N, k // N; v = pcbnew.VECTOR2I(MM(i * p["pitch"]), MM(j * p["pitch"])); nets = {}
        for n in names:
            ni = pcbnew.NETINFO_ITEM(b, "%s@%d" % (n, k + 1)); b.Add(ni); nets[n] = ni; keep.append(ni)
        items = []
        for f in orig[0]:
            q = f if k == 0 else pcbnew.FOOTPRINT(f)
            if k:
                q.Move(v); q.SetPath(pcbnew.KIID_PATH()); b.Add(q)
            q.SetReference("%s_%d" % (f.GetReference(), k + 1)) if k else None
            q.Reference().SetVisible(f.Reference().IsVisible())
            items += list(q.Pads())
            for z in q.Zones(): items.append(z)
        for group in orig[1:]:
            for t in group:
                q = t if k == 0 else t.Duplicate()
                if k: q.Move(v); b.Add(q)
                if hasattr(q, "SetNet"): items.append(q)
        for q in items:
            n = q.GetNetname()
            if n: q.SetNet(nets[n])
    for f in orig[0]: f.SetReference(f.GetReference() + "_1")
    bites = 0
    for k in range(N * N):
        cx, cy = C + (k % N) * p["pitch"], C + (k // N) * p["pitch"]; R = p["r"] + SLOT
        void = poly([(cx + R * math.cos(2 * math.pi * a / 720), cy + R * math.sin(2 * math.pi * a / 720)) for a in range(720)])
        o = pcbnew.SHAPE_POLY_SET(outer); o.Move(pcbnew.VECTOR2I(MM(cx - C), MM(cy - C))); void.BooleanSubtract(o)
        for a, rh in p["tabs"]:
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); at = lambda u, w: (cx + u * c - w * s, cy + u * s + w * c)
            tab = poly([at(p["r"] - 1, -TAB / 2), at(R + 1, -TAB / 2), at(R + 1, TAB / 2), at(p["r"] - 1, TAB / 2)])
            tab.BooleanSubtract(poly([(cx + (p["r"] - 0.02) * math.cos(math.pi * m / 720), cy + (p["r"] - 0.02) * math.sin(math.pi * m / 720)) for m in range(1440)]))
            void.BooleanSubtract(tab)                                     # only outside the rim: nothing may stick into the drive's notches
            hs = []                                                       # the row follows the rim
            for h in range(NH):
                t = math.radians(a) + (h - (NH - 1) / 2) * HPITCH / rh; hs.append((cx + rh * math.cos(t), cy + rh * math.sin(t)))
            bites += 1; npth(b, "MB%d" % bites, hs)
        assert void.OutlineCount() == len(p["tabs"]), (name, k, void.OutlineCount())
        for m in range(void.OutlineCount()):
            assert void.HoleCount(m) == 0
            ln = void.Outline(m); q = [ln.CPoint(x) for x in range(ln.PointCount())]
            q = [pcbnew.VECTOR2I(x.x, x.y) for x in q]
            for u, w in zip(q, q[1:] + q[:1]):
                if (u - w).EuclideanNorm() > 0: line(b, u, w)
    S = size(p); x0 = C - p["r"] - SLOT - RAIL; x1 = x0 + S
    e = [pcbnew.VECTOR2I(MM(x), MM(y)) for x, y in ((x0, x0), (x1, x0), (x1, x1), (x0, x1))]
    for u, w in zip(e, e[1:] + e[:1]): line(b, u, w)
    if p["fid"]:
        for m, (x, y) in enumerate(((x0 + 5, x0 + 5), (x1 - 5, x0 + 5), (x0 + 5, x1 - 5))): fiducial(b, "FID%d" % (m + 1), x, y)
    b.BuildConnectivity(); pcbnew.SaveBoard(out + ".kicad_pcb", b)
    t = open(out + ".kicad_pcb", encoding="utf-8").read(); open(out + ".kicad_pcb", "w", encoding="utf-8", newline="\n").write(re.sub(r'\(paper "[^"]*"\)', '(paper "A3")', t, count=1))
    j = open(src[:-10] + ".kicad_pro", encoding="utf-8").read().replace(name + ".kicad_pro", os.path.basename(out) + ".kicad_pro")
    j = json.loads(j)                                                      # net classes follow the renamed nets
    for pat in j["net_settings"].get("netclass_patterns", []): pat["pattern"] = pat["pattern"].rstrip("*") + "@*" if not pat["pattern"].endswith("*") else pat["pattern"]
    json.dump(j, open(out + ".kicad_pro", "w", encoding="utf-8", newline="\n"), indent=2)
    if os.path.exists(src[:-10] + ".kicad_dru"): shutil.copy(src[:-10] + ".kicad_dru", out + ".kicad_dru")
    print(name, "panel %.0f x %.0f mm" % (S, S), "| %d boards, %d tabs" % (N * N, bites))
    return out


def order(name, p, out):
    import subprocess, zipfile
    n = os.path.basename(out); fab = os.path.join(OUT, "fab", n); shutil.rmtree(fab, ignore_errors=True); os.makedirs(fab)
    layers = fp.OUTER.replace("B.Cu", "In1.Cu,In2.Cu,B.Cu") if name == "Piece Drive" else "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts"
    g = tempfile.mkdtemp()
    for a in (("gerbers", "--layers", layers, "--subtract-soldermask"),
              ("drill", "--format", "excellon", "--drill-origin", "absolute", "--excellon-units", "mm", "--excellon-oval-format", "alternate", "--excellon-separate-th")):
        subprocess.run([fp.CLI, "pcb", "export", a[0], *a[1:], "-o", g + os.sep, out + ".kicad_pcb"], check=True, capture_output=True)
    fs = sorted(f for f in os.listdir(g) if not f.endswith(".gbrjob"))
    with zipfile.ZipFile(os.path.join(fab, n + "-gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for f in fs: z.write(os.path.join(g, f), f)
    shutil.rmtree(g, ignore_errors=True); S = size(p)
    txt = ("%s: 16 boards on one panel (written by tools/piece/panel_piece.py)\n\n"
           "Order 5 panels for 80 boards (2 chess sets) or 10 for 160 (5 sets).\n"
           "Delivery format: Panel by Customer, 4 columns, 4 rows. Different design: 1. Size %.0f x %.0f mm (the whole panel).\n" % (n, S, S))
    if name == "Piece Drive":
        s = os.path.join(paths.TILES, name, "fab", "BOM-CPL"); bc = os.path.join(fab, "BOM-CPL"); os.makedirs(bc)
        rows = list(csv.reader(open(os.path.join(s, "Piece-Drive-BOM.csv"), encoding="utf-8")))
        with open(os.path.join(bc, n + "-BOM.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(rows[0])
            for r in rows[1:]: w.writerow([r[0], ",".join("%s_%d" % (d, k + 1) for k in range(N * N) for d in r[1].split(",")), *r[2:]])
        rows = list(csv.reader(open(os.path.join(s, "Piece-Drive-CPL.csv"), encoding="utf-8"))); cp = os.path.join(bc, n + "-CPL.csv"); cnt = 0
        with open(cp, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(rows[0])
            for k in range(N * N):
                for r in rows[1:]:
                    w.writerow(["%s_%d" % (r[0], k + 1), "%.4fmm" % (float(r[1][:-2]) + (k % N) * p["pitch"]), "%.4fmm" % (float(r[2][:-2]) - (k // N) * p["pitch"]), *r[3:]]); cnt += 1
        mis = jlc_fit.cmd_check(out + ".kicad_pcb", fp.FPS, cp, {}, skip=set()); print("  CPL %d parts, misplaced %s" % (cnt, mis))
        if mis: raise SystemExit("not ready to order")
        txt += ("4 layers, FR4, 1.0 mm, GREEN, lead-free HASL, 1 oz outer / 0.5 oz inner, vias tented.\n"
                "Assembly: Economic, TOP side, tooling holes added by JLCPCB. %d parts per panel. The BOM and CPL list every board: C1_1 is C1 on board 1.\n"
                "JLC assembles 2 panels (32 boards) or all of them: choose all.\n"
                "Placement preview: D3's cathode mark and pin 1 of U1-U9 and Q1 on one board; U9's dot twice. All 16 must look alike.\n"
                "Boards count along each row from the top left.\n\n"
                "Breaking out: bend each of the 4 tabs, then file the small bumps. Break them out before fitting the tall parts.\n" % cnt)
    else:
        txt += ("Bare boards, no assembly. 2 layers, FR4, 0.6 mm, lead-free HASL, 1 oz copper, any colour, vias tented.\n"
                "The coil's turns are one net on purpose; JLC may ask about 'shorted' pads J1/J2: that is the coil.\n\n"
                "Breaking out: cut the 3 tabs with flush cutters on the panel's side of the holes, then file down to the round edge.\n"
                "The outer copper turn is only 0.28 mm inside the edge: file gently and stop at the edge.\n")
    open(os.path.join(fab, "README.txt"), "w", encoding="utf-8", newline="\r\n").write(txt); print("  ", len(fs), "gerber/drill files")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in ("fp-lib-table", "sym-lib-table"): shutil.copy(os.path.join(paths.POST, f), OUT)
    which = sys.argv[1:] or list(PANELS)
    if len(which) > 1:                                                    # KiCad's Python goes wrong on a second edited board
        import subprocess
        if any([q.wait() for q in [subprocess.Popen([sys.executable, __file__, n]) for n in which]]): raise SystemExit("a panel failed")
    else:
        order(which[0], PANELS[which[0]], panel(which[0], PANELS[which[0]]))
