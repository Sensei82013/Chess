"""Import candidate piece components into the project library and build a small
round "piece" PCB for each one, to judge size and looks.

Run with KiCad 9's bundled python (see run_make_pieces.ps1):

    python make_pieces.py "<...>\\Chess\\Chess Board" [--force] [--no-render]

1. Inboxes (left untouched, they are drop folders for other agents):
     PCBs/lib/inbox/                 STEP models (<mfr part>.stp), vendor symbols and footprints
     any folder whose name contains "symbol" or "footprint"
   Both are scanned for .stp/.step, .kicad_mod, .pretty, .kicad_sym, legacy
   .lib, and .zip downloads (Ultra Librarian, SnapEDA, ...).
2. Everything is copied into the project library:
     lib/ChessBoard.3dshapes/<part>.step
     lib/ChessBoard.pretty/<footprint>.kicad_mod   (3D model re-pointed at the copy)
     lib/ChessBoard.kicad_sym                       (symbols merged; Footprint field set)
   A part that has a STEP model but no footprint yet gets a placeholder
   footprint "<part>_ModelOnly" (no pads, just the 3D model) so its looks can
   be judged now. It's replaced once a real footprint for the part arrives.
3. One KiCad project per part: pieces/<part>/<part>.kicad_pcb, a round
   12.7 mm (1/2 in) black-mask board with the component centred on it.
   Pads that don't fit inside the circle are reported (STATUS.md, board note).
4. 3D previews: pieces/<part>/<part>-iso.png and -top.png.

Per-part tweaks (model offset/rotation, notes) live in tools/pieces.json.
A piece board that has tracks, zones or extra footprints is not overwritten
unless --force is given.
"""
import glob, hashlib, json, os, re, shutil, subprocess, sys, tempfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from kicad_common import (MM, LIB_NAME, FONT, lib_paths, Art, circle, guide_text,
                          save, write_project)

ROOT = os.path.abspath(sys.argv[1])
FORCE = "--force" in sys.argv
RENDER = "--no-render" not in sys.argv
CLI = os.path.join(os.path.dirname(sys.executable), "kicad-cli.exe")
TOOLS = os.path.dirname(os.path.abspath(__file__))

DIA = 12.7                 # piece PCB diameter: no bigger than 1/2 in
R = DIA / 2
CU_EDGE = 0.5              # copper must stay this far inside the edge (KiCad default rule)
C = (50.0, 50.0)           # disc centre on the KiCad page
import paths
PIECES = paths.PIECE_BOARDS
LP = lib_paths(ROOT)
MODEL_DIR = paths.lib_rel(os.path.join(PIECES, "x"), paths.SHAPES) + "/"   # piece boards are 3 below PCBs/
REF = "PIECE1"
ALIASES = {}               # part -> normalised names that identify it (STEP header, symbol fields)


def norm(s):
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def add_alias(pn, name):
    """'Lib:Name', 'C:/x/Name.stp', 'Name.wrl' -> NAME (ignored if too short to be specific)."""
    base = re.split(r"[\\/]", name)[-1].split(":")[-1]
    base = re.sub(r"\.(stp|step|wrl|kicad_mod)$", "", base, flags=re.I)
    if len(norm(base)) >= 5:
        ALIASES.setdefault(pn, {norm(pn)}).add(norm(base))


def sha(p):
    with open(p, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


def run(*args):
    r = subprocess.run([CLI, *args], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"kicad-cli {' '.join(args)}\n{r.stdout}\n{r.stderr}")
    return r.stdout


# ---------------------------------------------------------------- inboxes
def inbox_dirs():
    dirs = [paths.INBOX]                                  # PCBs/lib/inbox: STEP, symbols, footprints, zips
    return [d for d in dirs if os.path.isdir(d)]


def collect(tmp):
    """All candidate files from the inboxes; zips are unpacked into tmp."""
    files = []
    for d in inbox_dirs():
        for dp, dn, fn in os.walk(d):
            files += [os.path.join(dp, f) for f in fn]
    for z in [f for f in files if f.lower().endswith(".zip")]:
        dest = os.path.join(tmp, "zip_" + hashlib.sha1(z.encode()).hexdigest()[:8])
        with zipfile.ZipFile(z) as zf:
            for m in zf.infolist():                       # no path traversal
                target = os.path.abspath(os.path.join(dest, m.filename))
                if target.startswith(os.path.abspath(dest) + os.sep) and not m.is_dir():
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with zf.open(m) as src, open(target, "wb") as out:
                        shutil.copyfileobj(src, out)
        for dp, dn, fn in os.walk(dest):
            files += [os.path.join(dp, f) for f in fn]
    return files


# ---------------------------------------------------------------- STEP models
def import_steps(files):
    os.makedirs(LP["3d"], exist_ok=True)
    parts = {}
    for f in files:
        if os.path.splitext(f)[1].lower() not in (".stp", ".step"):
            continue
        pn = os.path.splitext(os.path.basename(f))[0]
        dst = os.path.join(LP["3d"], pn + ".step")
        if not os.path.exists(dst) or sha(dst) != sha(f):
            shutil.copyfile(f, dst)
            print(f"  model   {pn}.step")
        parts[pn] = dst
    # models already in the library (e.g. inbox file renamed/removed) still count
    for f in glob.glob(os.path.join(LP["3d"], "*.step")):
        parts.setdefault(os.path.splitext(os.path.basename(f))[0], f)
    for pn, f in parts.items():               # STEP header name, e.g. CAP_PKPZ_16X31P5_RUB
        ALIASES.setdefault(pn, {norm(pn)})
        with open(f, encoding="latin-1") as fh:
            m = re.search(r"FILE_NAME\s*\(\s*'([^']*)'", fh.read(4000))
        if m:
            add_alias(pn, m.group(1))
    return parts


def match_part(text, parts):
    t = norm(text)
    best, best_len = None, 0
    for pn in parts:
        for a in ALIASES.get(pn, {norm(pn)}):
            if a and a in t and len(a) > best_len:
                best, best_len = pn, len(a)
    return best


# ---------------------------------------------------------------- footprints
def set_model(fp, pn, override):
    old = list(fp.Models())
    m = pcbnew.FP_3DMODEL()
    m.m_Filename = MODEL_DIR + pn + ".step"
    if old:                                    # keep the vendor's alignment
        m.m_Offset, m.m_Rotation, m.m_Scale = old[0].m_Offset, old[0].m_Rotation, old[0].m_Scale
    else:
        m.m_Scale = pcbnew.VECTOR3D(1, 1, 1)
    if "model_offset" in override:
        m.m_Offset = pcbnew.VECTOR3D(*override["model_offset"])
    if "model_rotate" in override:
        m.m_Rotation = pcbnew.VECTOR3D(*override["model_rotate"])
    fp.Models().clear()
    fp.Models().push_back(m)


def import_footprints(files, tmp, parts, overrides):
    """Returns {part: footprint name} for real (vendor) footprints."""
    mods = [f for f in files if f.lower().endswith(".kicad_mod")]
    for f in files:
        if f.lower().endswith(".mod") and not f.lower().endswith(".kicad_mod"):
            print(f"  WARNING legacy footprint file not imported: {f}")
    found = {}
    for f in mods:
        stage = os.path.join(tmp, "stage_" + hashlib.sha1(f.encode()).hexdigest()[:8] + ".pretty")
        os.makedirs(stage, exist_ok=True)
        shutil.copy(f, stage)
        name = os.path.splitext(os.path.basename(f))[0]
        fp = pcbnew.FootprintLoad(stage, name)
        if fp is None:
            print(f"  WARNING could not read footprint {f}")
            continue
        refs = " ".join([name, os.path.basename(f)] + [m.m_Filename for m in fp.Models()])
        pn = match_part(refs, parts)
        if pn:
            set_model(fp, pn, overrides.get(pn, {}))
            found[pn] = name
        fp.SetFPID(pcbnew.LIB_ID(LIB_NAME, name))
        pcbnew.FootprintSave(LP["pretty"], fp)
        print(f"  footprint {name}" + (f"  -> {pn}" if pn else "  (no matching STEP model)"))
    # vendor footprints imported on earlier runs
    for f in glob.glob(os.path.join(LP["pretty"], "*.kicad_mod")):
        name = os.path.splitext(os.path.basename(f))[0]
        if name.endswith("_ModelOnly") or name.startswith("MountingHole"):
            continue
        pn = match_part(name, parts)
        if pn:
            found.setdefault(pn, name)
    return found


def placeholder_footprint(pn, overrides):
    name = f"{pn}_ModelOnly"
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID(LIB_NAME, name))
    fp.SetReference("REF**")
    fp.SetValue(pn)
    fp.Value().SetLayer(pcbnew.F_Fab)
    fp.SetLibDescription(f"PLACEHOLDER for {pn}: 3D model only, no pads. "
                         "Replace with the real footprint before any layout.")
    fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
    set_model(fp, pn, overrides.get(pn, {}))
    pcbnew.FootprintSave(LP["pretty"], fp)
    return name


def remove_stale_placeholder(pn):
    p = os.path.join(LP["pretty"], f"{pn}_ModelOnly.kicad_mod")
    if os.path.exists(p):
        os.remove(p)
        print(f"  removed placeholder {pn}_ModelOnly (real footprint available)")


# ---------------------------------------------------------------- symbols
def sexpr_children(text):
    """Top-level child blocks of the root s-expression, as strings."""
    out, depth, start, i, n = [], 0, None, 0, len(text)
    while i < n:
        ch = text[i]
        if ch == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif ch == "(":
            depth += 1
            if depth == 2:
                start = i
        elif ch == ")":
            if depth == 2:
                out.append(text[start:i + 1])
            depth -= 1
        i += 1
    return out


def symbol_name(block):
    m = re.match(r'\(symbol\s+"((?:[^"\\]|\\.)*)"', block)
    return m.group(1) if m else None


EMPTY_SYM_LIB = ('(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "kicad_symbol_editor")\n'
                 '\t(generator_version "9.0")\n)\n')


FP_PROP = r'\(property\s+"Footprint"\s+"((?:[^"\\]|\\.)*)"'


def stage_symbols(files, tmp, parts):
    """Upgrade incoming symbol libs; learn which footprint each part's symbol names."""
    staged = []
    for src in [f for f in files if f.lower().endswith((".kicad_sym", ".lib"))]:
        up = os.path.join(tmp, "sym_" + hashlib.sha1(src.encode()).hexdigest()[:8] + ".kicad_sym")
        try:
            run("sym", "upgrade", "--force", "-o", up, src)
        except RuntimeError as e:
            print(f"  WARNING could not read symbol library {src}: {e}")
            continue
        with open(up, encoding="utf-8") as f:
            for b in sexpr_children(f.read()):
                if b.startswith("(symbol"):
                    name = symbol_name(b)
                    pn = match_part(name, parts)
                    fpm = re.search(FP_PROP, b)
                    if pn and fpm and fpm.group(1):
                        add_alias(pn, fpm.group(1))
                    staged.append((name, b))
    return staged


def import_symbols(staged, parts, fps):
    if not os.path.exists(LP["sym"]):
        with open(LP["sym"], "w", encoding="utf-8") as f:
            f.write(EMPTY_SYM_LIB)
    with open(LP["sym"], encoding="utf-8") as f:
        lib = f.read()
    blocks = {symbol_name(b): b for b in sexpr_children(lib) if b.startswith("(symbol")}
    changed = False
    for name, b in staged:
        pn = match_part(name, parts)
        if pn and pn in fps:
            b = re.sub(FP_PROP, f'(property "Footprint" "{LIB_NAME}:{fps[pn]}"', b, count=1)
        if blocks.get(name) != b:
            blocks[name] = b
            changed = True
            print(f"  symbol  {name}" + (f"  -> {pn}" if pn else ""))
    if changed:
        body = "".join("\t" + b + "\n" for b in blocks.values())
        with open(LP["sym"], "w", encoding="utf-8") as f:
            f.write(EMPTY_SYM_LIB[:-2] + body + ")\n")
        run("sym", "upgrade", "--force", LP["sym"])      # validates + canonical format
    return {pn: n for n in blocks for pn in [match_part(n, parts)] if pn}


# ---------------------------------------------------------------- piece boards
def pad_reach(fp, center):
    """Furthest pad copper from the centre (mm), and pad count."""
    far, n = 0.0, 0
    for p in fp.Pads():
        n += 1
        bb = p.GetBoundingBox()
        try:
            shape = p.GetShape(pcbnew.F_Cu)
        except TypeError:
            shape = p.GetShape()
        if shape == pcbnew.PAD_SHAPE_CIRCLE:
            c = p.GetPosition()
            d = ((c.x - center.x) ** 2 + (c.y - center.y) ** 2) ** 0.5 + bb.GetWidth() / 2
        else:
            d = max(((x - center.x) ** 2 + (y - center.y) ** 2) ** 0.5
                    for x in (bb.GetLeft(), bb.GetRight()) for y in (bb.GetTop(), bb.GetBottom()))
        far = max(far, pcbnew.ToMM(d))
    return far, n


def back_label(art, text):
    """Part number on the back, scaled to fit inside the disc."""
    cap = 1.0
    ps = art.text_poly(text, 0, 0, cap, FONT, "center", "mid", pcbnew.B_SilkS, True)
    w = pcbnew.ToMM(ps.BBox().GetWidth())
    cap = max(0.8, min(1.2, cap * (DIA - 3.5) / w))
    lines = [text]
    if pcbnew.ToMM(art.text_poly(text, 0, 0, cap, FONT, "center", "mid",
                                 pcbnew.B_SilkS, True).BBox().GetWidth()) > DIA - 3:
        h = len(text) // 2
        lines = [text[:h], text[h:]]
    for k, t in enumerate(lines):
        y = C[1] + (k - (len(lines) - 1) / 2) * cap * 1.8
        art.fill(art.text_poly(t, C[0], y, cap, FONT, "center", "mid",
                               pcbnew.B_SilkS, True), pcbnew.B_SilkS)


def has_layout(path):
    if not os.path.exists(path):
        return False
    old = pcbnew.LoadBoard(path)
    extra = [f for f in old.GetFootprints() if f.GetReference() != REF]
    return len(extra) or len(old.GetTracks()) or len(old.Zones())


def piece_board(pn, fp_name, placeholder, note):
    pdir = os.path.join(PIECES, pn)
    os.makedirs(pdir, exist_ok=True)
    path = os.path.join(pdir, pn + ".kicad_pcb")
    if has_layout(path) and not FORCE:
        print(f"  SKIP board {pn}: has tracks/zones/extra footprints (use --force)")
        return None
    b = pcbnew.BOARD()
    circle(b, C[0], C[1], R, pcbnew.Edge_Cuts, 0.05)
    fp = pcbnew.FootprintLoad(LP["pretty"], fp_name)
    fp.SetFPID(pcbnew.LIB_ID(LIB_NAME, fp_name))
    fp.SetReference(REF)
    fp.Reference().SetVisible(False)
    fp.SetBoardOnly(True)
    center = pcbnew.VECTOR2I(MM(C[0]), MM(C[1]))
    fp.SetPosition(center)
    if len(fp.Pads()):                         # centre the pad pattern on the disc
        bb = None
        for p in fp.Pads():
            pb = p.GetBoundingBox()
            bb = pb if bb is None else bb.Merge(pb) or bb
        c, pos = bb.Centre(), fp.GetPosition()
        fp.SetPosition(pcbnew.VECTOR2I(pos.x + center.x - c.x, pos.y + center.y - c.y))
    b.Add(fp)
    reach, npads = pad_reach(fp, center)
    fits = None if npads == 0 else reach <= R - CU_EDGE
    status = ("no pads yet (placeholder footprint)" if npads == 0 else
              f"pads fit ({2 * reach:.1f} mm span)" if fits else
              f"PADS DON'T FIT: need about {2 * (reach + CU_EDGE):.1f} mm diameter")
    back_label(Art(b, 0, 0), pn)
    guide_text(b, C[0], C[1] - R - 4, f"PIECE {pn}  -  {DIA} mm (1/2 in) round", 1.2)
    guide_text(b, C[0], C[1] + R + 3, status + (f"  -  {note}" if note else ""), 0.9)
    ds = b.GetDesignSettings()
    ds.SetAuxOrigin(center)
    ds.SetGridOrigin(center)
    save(b, path, "A4")
    write_project(ROOT, pdir, pn)
    models = list(fp.Models())
    return {"pads": npads, "fits": fits, "status": status, "path": path,
            "model": models[0] if models else None}


def model_extent(step_path, model):
    """Rough placed size of a STEP model (mm): (height above board, footprint
    width). Uses the file's raw points with the footprint's rotation/offset."""
    import math
    with open(step_path, encoding="latin-1") as f:
        s = f.read()
    pts = re.findall(r"CARTESIAN_POINT\s*\(\s*'[^']*'\s*,\s*\(\s*([-\d.E+]+)\s*,"
                     r"\s*([-\d.E+]+)\s*,\s*([-\d.E+]+)\s*\)", s)
    if not pts:
        return 20.0, 20.0
    k = 25.4 if "INCH" in s[:20000].upper() and ".MILLI." not in s else 1.0
    # KiCad's model rotation turns the opposite way to the right-hand rule
    rx, ry, rz = (-math.radians(a) for a in (model.m_Rotation.x, model.m_Rotation.y,
                                             model.m_Rotation.z))
    o = model.m_Offset
    xs, ys, zs = [], [], []
    for p in pts[:: max(1, len(pts) // 3000)]:
        x, y, z = (float(v) * k for v in p)
        y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
        x, z = x * math.cos(ry) + z * math.sin(ry), -x * math.sin(ry) + z * math.cos(ry)
        x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
        xs.append(x + o.x); ys.append(y + o.y); zs.append(z + o.z)
    return max(zs), max(max(xs) - min(xs), max(ys) - min(ys))


def render(path, pn, step_path, model):
    """Angled and top views, framed on the part. Angles are given as positive
    values: kicad-cli mistakes a leading '-' for an option (305 = -55 deg)."""
    pdir = os.path.dirname(path)
    h, w = model_extent(step_path, model)
    size = max(h, w, DIA)
    zoom = f"{min(0.6, 6.3 / size):.3f}"
    pivot = f"0,0,{max(h, 0) / 20:.2f}"          # cm, half the part's height
    run("pcb", "render", "--side", "top", "--rotate", "305,0,35", "--perspective",
        "--pivot", pivot, "--zoom", zoom, "--quality", "high", "--width", "1000",
        "--height", "1000", "-o", os.path.join(pdir, f"{pn}-iso.png"), path)
    run("pcb", "render", "--side", "top", "--zoom", f"{min(0.6, 7.5 / max(w, DIA)):.3f}",
        "--quality", "high", "--width", "800", "--height", "800",
        "-o", os.path.join(pdir, f"{pn}-top.png"), path)


# ---------------------------------------------------------------- main
def main():
    overrides = {}
    jp = os.path.join(TOOLS, "pieces.json")
    if os.path.exists(jp):
        with open(jp, encoding="utf-8") as f:
            overrides = {k: v for k, v in json.load(f).items() if not k.startswith("_")}
    os.makedirs(PIECES, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        files = collect(tmp)
        print("importing")
        parts = import_steps(files)
        staged = stage_symbols(files, tmp, parts)
        fps = import_footprints(files, tmp, parts, overrides)
        syms = import_symbols(staged, parts, fps)

    rows = []
    print("piece boards")
    for pn in sorted(parts, key=str.lower):
        if pn in fps:
            remove_stale_placeholder(pn)
            fp_name, ph = fps[pn], False
        else:
            fp_name, ph = placeholder_footprint(pn, overrides), True
        note = overrides.get(pn, {}).get("note", "")
        res = piece_board(pn, fp_name, ph, note)
        if res is None:
            continue
        if RENDER and res["model"] is not None:
            render(res["path"], pn, parts[pn], res["model"])
        print(f"  {pn}: {res['status']}")
        rows.append((pn, fp_name, ph, syms.get(pn), res, note))

    with open(os.path.join(PIECES, "STATUS.md"), "w", encoding="utf-8") as f:
        f.write("# Piece component boards\n\n"
                f"Generated by `tools/make_pieces.py`. Each board is a {DIA} mm (1/2 in) "
                "round PCB with the component centred on it. Don't edit this file by hand.\n\n"
                "| Part | Footprint | Symbol | Pads on the 1/2 in disc | Note |\n|---|---|---|---|---|\n")
        for pn, fpn, ph, sym, res, note in rows:
            f.write(f"| {pn} | {fpn}{' (placeholder)' if ph else ''} | {sym or 'none yet'} "
                    f"| {res['status']} | {note} |\n")
    print("wrote pieces/STATUS.md")


main()
