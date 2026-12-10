# sync_core: the logic of the ChessPieceSync Fusion add-in. ChessPieceSync.py reloads
# this module before every sync, so edits here take effect without restarting the add-in.
#
# The Fusion project "Chess Board CAD" mirrors the local folder Chess Board/CAD/ (user,
# 2026-11-22):
#   CAD/Pieces/King/K-Top-White.step   <->  Chess Board CAD > Pieces > King > K-Top-White
#   CAD/Pieces/King/Short/...             <->  Pieces > King > Short > ...
#   CAD/Board/..., CAD/Concepts/..., CAD/Test Parts/...  likewise
# Every .step is a design, matched by folder path and name. Folders starting with "_"
# and non-STEP files stay local. A sync, in order:
#   1. Appearances: the first time, copies the look of the bishop the user coloured
#      (bishop-white-top, bishop-black-top, the bishop middle) into a design
#      "Chess Appearances" in the project root. That design is the source from then on:
#      change a look there and every piece follows at the next sync.
#   2. Folders: creates CAD/'s folders, renames "Pieces - Saber" to "Pieces", turns
#      "<piece>-black-middle" into "<L>-Middle" (one shared metal middle per piece,
#      user 2026-11-22) and deletes "<piece>-white-middle", and moves designs that sit in
#      the wrong folder.
#   3. Changed STEPs are re-imported and saved as a NEW VERSION of the same design, with
#      the appearances applied (metal middles: the metal look; tops, bottoms, crowns: the
#      white or black plastic look). The hash skips the STEP header.
#   4. Piece designs not yet styled with the current "Chess Appearances" version get the
#      looks applied and saved.
#   5. New STEPs are uploaded (Fusion translates them; they appear minutes later and are
#      styled at the next sync).
#   6. The assembly "Pieces > Chess Set" (standard height, white row and black row) is
#      built from the part designs as REFERENCES, so it follows new versions of the parts;
#      after every sync that changed a part, its references are moved to the latest.
# Designs with no local STEP are never deleted (except the white middles above), only
# logged. A design open with unsaved changes is skipped.
#
# Fusion for Personal Use (user, 2026-11-28): at most 10 designs may be editable at once,
# and going over pops up a notice. The API can read the count (app.data.personalUseLimits)
# but can't make a design editable or read-only, so the sync never takes the count past
# MAX_EDITABLE (9, one under the limit, to stay clear of timing delays): it edits designs
# that are already editable freely (a new version doesn't use another slot), but skips a
# read-only design, an upload or a new design whenever that would need a slot past 9.
# Skipped designs stay in the queue: free a slot in the Data Panel (set a design
# read-only, make the wanted one editable) and sync again.

import adsk.core, adsk.fusion, traceback, os, json, hashlib, time, re

MAX_EDITABLE = 9          # personal-use limit is 10; keep one spare (user, 2026-11-28)


class EditLimit(RuntimeError):
    """Editing would take Fusion past MAX_EDITABLE editable designs."""

PROJECT_DIR = r"C:\Users\15129\Desktop\Projects\Chess\Chess Board"
FUSION_PROJECT = "Chess Board"
CAD = os.path.join(PROJECT_DIR, "CAD")
TOP_FOLDERS = ["Pieces", "Board", "Concepts", "Test Parts"]
OLD_FOLDER_NAMES = {"Pieces - Saber": "Pieces"}
SYNC_DIR = os.path.join(CAD, "_sync")
STATE = os.path.join(SYNC_DIR, "fusion-sync-state.json")
LOG = os.path.join(SYNC_DIR, "fusion-sync-log.txt")

PIECES = ["king", "queen", "bishop", "knight", "rook", "pawn"]
LETTER = {"king": "K", "queen": "Q", "bishop": "B", "knight": "N", "rook": "R", "pawn": "P"}
LOOKS_DESIGN = "Chess Appearances"            # in the project root
LOOK_METAL, LOOK_WHITE, LOOK_BLACK = "Metal", "Plastic White", "Plastic Black"
# White pieces' middles in golden brass (user, 2026-11-24): the shared <L>-Middle design keeps
# the stainless look; in the Chess Set the white pieces' middle occurrences get this override.
LOOK_GOLD = "Metal Gold"
GOLD_APPEARANCES = ["Brass - Satin", "Brass - Polished", "Brass"]
GOLD_MATERIALS = ["Brass", "Brass, Yellow"]
LOOK_SOURCES = {                               # captured once from the user's coloured bishop
    LOOK_WHITE: ["B-Top-White", "B-Bottom-White", "bishop-white-top", "bishop-white-bottom"],
    LOOK_BLACK: ["B-Top-Black", "B-Bottom-Black", "bishop-black-top", "bishop-black-bottom"],
    LOOK_METAL: ["B-Middle", "bishop-black-middle", "bishop-white-middle"],
}
ASSEMBLY = "Chess Set"                         # in Pieces/
FUSION_ONLY = {LOOKS_DESIGN, ASSEMBLY}         # designs that live only in Fusion
MIDDLE_RE = re.compile(r"^(king|queen|bishop|knight|rook|pawn)-(white|black)-middle$")
# Part names (user, 2026-11-22): "<L>-<Section>-<Colour>", e.g. "K-Top-Black", and the
# shared "<L>-Middle". Older designs named "<piece>-<colour>-<section>" are renamed.
OLD_PART_RE = re.compile(r"^(king|queen|bishop|knight|rook|pawn)-(white|black)-(top|bottom|crown)$")


def part_name(piece, section, colour=None):
    if section == "middle":
        return LETTER[piece] + "-Middle"
    return "%s-%s-%s" % (LETTER[piece], section.capitalize(), colour.capitalize())


def new_part_name(name):
    """The new name for an old-style piece part name, or None."""
    m = OLD_PART_RE.match(name)
    return part_name(m.group(1), m.group(3), m.group(2)) if m else None

app = adsk.core.Application.get()
ui = app.userInterface


# ------------------------------------------------------------------ helpers
def step_hashes(path):
    """(geometry hash, whole-file hash). The geometry hash skips the STEP header,
    which carries the export time."""
    with open(path, "rb") as f:
        data = f.read()
    i = data.find(b"\nDATA;")
    return (hashlib.sha1(data[i:] if i >= 0 else data).hexdigest(),
            hashlib.sha1(data).hexdigest())


def load_state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(st):
    os.makedirs(SYNC_DIR, exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=1, sort_keys=True)


def local_tree():
    """{"Pieces/King/king-white-top": path} for every STEP in CAD/, and the folder paths
    (tuples) that hold a STEP somewhere below them."""
    designs, folders = {}, {(t,) for t in TOP_FOLDERS}
    for d, subs, files in os.walk(CAD):
        subs[:] = sorted(x for x in subs if not x.startswith(("_", ".")))
        rel = os.path.relpath(d, CAD)
        parts = () if rel == "." else tuple(rel.split(os.sep))
        for fn in sorted(files):
            if fn.lower().endswith(".step"):
                designs["/".join(parts + (fn[:-5],))] = os.path.join(d, fn)
                for k in range(1, len(parts) + 1):
                    folders.add(parts[:k])
    return designs, folders


def walk(folder, path=()):
    for i in range(folder.dataFiles.count):
        yield path, folder, folder.dataFiles.item(i)
    for i in range(folder.dataFolders.count):
        sub = folder.dataFolders.item(i)
        yield from walk(sub, path + (sub.name,))


PROJECT_NAMES = ["Chess Board CAD", "Chess Board"]   # the user renamed it to "Chess Board CAD"


def find_project():
    """By the id remembered from the last sync (survives renames), else by name."""
    projs = [app.data.dataProjects.item(i) for i in range(app.data.dataProjects.count)]
    remembered = load_state().get("_project_id")
    for p in projs:
        if remembered and p.id == remembered:
            return p
    for name in PROJECT_NAMES:
        for p in projs:
            if p.name == name:
                st = load_state()
                st["_project_id"] = p.id
                save_state(st)
                return p
    raise RuntimeError("No Fusion project named %s. Projects in this hub: %s"
                       % (" or ".join('"%s"' % n for n in PROJECT_NAMES),
                          ", ".join('"%s"' % p.name for p in projs)))


def use_limits():
    """PersonalUseLimits, or None with a full licence (or an API without it)."""
    try:
        return app.data.personalUseLimits
    except Exception:
        return None


def editable_count():
    lim = use_limits()
    try:
        return None if lim is None else lim.editableFileCount
    except Exception:
        return None


def check_edit_room(df):
    """Raise EditLimit if saving df would need a new editable slot past MAX_EDITABLE."""
    n = editable_count()
    if n is None:
        return
    try:
        read_only = df.isReadOnly
    except Exception:
        read_only = False
    if read_only and n >= MAX_EDITABLE:
        raise EditLimit("read-only, and %d designs are already editable (the sync stops at %d of "
                        "Fusion's %d): set one read-only in the Data Panel, make this one editable, "
                        "sync again" % (n, MAX_EDITABLE, MAX_EDITABLE + 1))


def check_new_room(pending=0):
    """Raise EditLimit if one more new design (upload or saveAs) would pass MAX_EDITABLE."""
    n = editable_count()
    if n is not None and n + pending >= MAX_EDITABLE:
        raise EditLimit("not created: %d designs editable (+%d new this sync); the sync stops at %d"
                        % (n, pending, MAX_EDITABLE))


def open_doc_for(df):
    for i in range(app.documents.count):
        d = app.documents.item(i)
        try:
            if d.dataFile and d.dataFile.id == df.id:
                return d
        except Exception:
            pass
    return None


def design_of(doc):
    return adsk.fusion.Design.cast(doc.products.itemByProductType("DesignProductType"))


def all_bodies(design):
    out = []
    for c in design.allComponents:
        for i in range(c.bRepBodies.count):
            out.append(c.bRepBodies.item(i))
    return out


class Folders:
    """Get-or-create Fusion folders by path, cached."""
    def __init__(self, root):
        self.cache = {(): root}

    def get(self, path, notes=None):
        path = tuple(path)
        if path in self.cache:
            return self.cache[path]
        parent = self.get(path[:-1], notes)
        for i in range(parent.dataFolders.count):
            f = parent.dataFolders.item(i)
            if f.name == path[-1]:
                self.cache[path] = f
                return f
        f = parent.dataFolders.add(path[-1])
        if notes is not None:
            notes.append("created folder " + "/".join(path))
        self.cache[path] = f
        return f


def find_file(folder, name):
    for i in range(folder.dataFiles.count):
        df = folder.dataFiles.item(i)
        if df.name == name:
            return df
    return None


class Opened:
    """Open a design (reusing an open one); close it again if we opened it.
    edit=True (the default) checks the personal-use editable limit first."""
    def __init__(self, df, edit=True):
        self.df, self.doc, self.mine, self.edit = df, open_doc_for(df), False, edit

    def __enter__(self):
        if self.edit:
            check_edit_room(self.df)
        if self.doc is None:
            # a design saved moments ago can fail to open ("Missing key for
            # PIMOpenWorkflowTracker") until Fusion's cloud copy is ready: retry ~30 s
            for attempt in range(16):
                try:
                    self.doc = app.documents.open(self.df, True)
                    break
                except RuntimeError:
                    if attempt == 15:
                        raise
                    for _ in range(20):
                        adsk.doEvents()
                        time.sleep(0.1)
            self.mine = True
        else:
            self.doc.activate()
        return self.doc

    def __exit__(self, *a):
        if self.mine and self.doc is not None:
            try:
                self.doc.close(False)
            except Exception:
                pass
        return False


# ------------------------------------------------------------------ geometry
def replace_geometry(doc, step):
    design = design_of(doc)
    was_param = design.designType == adsk.fusion.DesignTypes.ParametricDesignType
    design.designType = adsk.fusion.DesignTypes.DirectDesignType   # drops the old history
    root = design.rootComponent
    for coll in (root.occurrences, root.bRepBodies, root.meshBodies, root.sketches):
        for i in range(coll.count - 1, -1, -1):
            coll.item(i).deleteMe()
    before = root.occurrences.count
    opts = app.importManager.createSTEPImportOptions(step)
    if not app.importManager.importToTarget(opts, root):
        raise RuntimeError("STEP import failed")
    # A single-part STEP comes in as one child component: lift its bodies to the root
    # so the design looks like the original upload.
    if root.occurrences.count == before + 1:
        occ = root.occurrences.item(root.occurrences.count - 1)
        comp = occ.component
        if comp.occurrences.count == 0 and comp.bRepBodies.count > 0:
            for i in range(comp.bRepBodies.count - 1, -1, -1):
                occ.bRepBodies.item(i).moveToComponent(root)
            if occ.component.bRepBodies.count == 0:
                occ.deleteMe()
    if was_param:
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType


# ------------------------------------------------------------------ appearances
def look_of_key(key):
    """Which look a design in Pieces/ gets, or None."""
    if not key.startswith("Pieces/"):
        return None
    name = key.rsplit("/", 1)[-1]
    if name.endswith("-Middle"):
        return LOOK_METAL
    if name.endswith("-White") or "-white-" in name:
        return LOOK_WHITE
    if name.endswith("-Black") or "-black-" in name:
        return LOOK_BLACK
    if name in ("floor-disc", "tag-cover"):
        return LOOK_WHITE
    return None


def find_library_material(name):
    libs = app.materialLibraries
    for i in range(libs.count):
        try:
            m = libs.item(i).materials.itemByName(name)
            if m:
                return m
        except Exception:
            pass
    return None


def apply_look(design, bodies, appearance, material, log):
    """Give bodies a physical material (if any) and then an appearance, copied into
    this design."""
    for b in bodies:
        if material is not None:
            try:
                b.material = material
            except Exception:
                m = find_library_material(material.name)
                if m is not None:
                    try:
                        b.material = m
                    except Exception as e:
                        log.append("material %s: %s" % (material.name, e))
        if appearance is not None:
            a = design.appearances.itemByName(appearance.name)
            if a is None:
                a = design.appearances.addByCopy(appearance, appearance.name)
            b.appearance = a


def find_library_appearance(names):
    libs = app.materialLibraries
    for name in names:
        for i in range(libs.count):
            try:
                a = libs.item(i).appearances.itemByName(name)
                if a:
                    return a
            except Exception:
                pass
    return None


def ensure_gold(df, notes, failed):
    """Add the "Metal Gold" body (a brass appearance from Fusion's library) to the looks design."""
    with Opened(df) as doc:
        design = design_of(doc)
        if any(b.name == LOOK_GOLD for b in all_bodies(design)):
            return
        a = find_library_appearance(GOLD_APPEARANCES)
        m = next((x for x in (find_library_material(n) for n in GOLD_MATERIALS) if x), None)
        if a is None:
            failed.append("appearances: no brass appearance in Fusion's library (%s)" % ", ".join(GOLD_APPEARANCES))
            return
        tbm = adsk.fusion.TemporaryBRepManager.get()
        obb = adsk.core.OrientedBoundingBox3D.create(
            adsk.core.Point3D.create(9.0, 0, 0.5), adsk.core.Vector3D.create(1, 0, 0),
            adsk.core.Vector3D.create(0, 1, 0), 2.0, 2.0, 1.0)
        comp = design.rootComponent
        try:
            b = comp.bRepBodies.add(tbm.createBox(obb))
        except Exception:      # parametric design: bodies go in through a base feature
            bf = comp.features.baseFeatures.add()
            bf.startEdit()
            b = comp.bRepBodies.add(tbm.createBox(obb), bf)
            bf.finishEdit()
            b = comp.bRepBodies.item(comp.bRepBodies.count - 1)
        b.name = LOOK_GOLD
        log = []
        apply_look(design, [b], a, m, log)
        failed.extend("appearances: " + x for x in log)
        if not doc.save("Added Metal Gold (brass) for the white pieces' middles"):
            raise RuntimeError("could not save %s" % LOOKS_DESIGN)
        notes.append('appearance "%s" added to %s (%s)' % (LOOK_GOLD, LOOKS_DESIGN, a.name))


def gold_white_middles(doc, looks):
    """Override the appearance of the white pieces' middle occurrences with the gold look."""
    if looks is None or LOOK_GOLD not in looks.map:
        return 0
    gold = looks.map[LOOK_GOLD][0]
    design = design_of(doc)
    a = design.appearances.itemByName(gold.name) or design.appearances.addByCopy(gold, gold.name)
    n = 0
    occs = design.rootComponent.occurrences
    for i in range(occs.count):
        g = occs.item(i)
        if not g.component.name.endswith(" White"):
            continue
        kids = g.childOccurrences
        for j in range(kids.count):
            o = kids.item(j)
            if "middle" in o.component.name.lower():
                o.appearance = a
                n += 1
    return n


class Looks:
    """The three looks, read from the "Chess Appearances" design (kept open)."""
    def __init__(self, df):
        self.df = df
        self.version = df.latestVersionNumber
        self.opened = Opened(df, edit=False)     # read only: the looks are copied from it
        self.doc = self.opened.__enter__()
        self.map = {}
        for b in all_bodies(design_of(self.doc)):
            self.map[b.name] = (b.appearance, b.material)

    def apply(self, doc, look, log):
        if look not in self.map:
            raise RuntimeError('no body "%s" in %s' % (look, LOOKS_DESIGN))
        app_, mat = self.map[look]
        d = design_of(doc)
        apply_look(d, all_bodies(d), app_, mat, log)

    def close(self):
        self.opened.__exit__()


def ensure_looks(proj, notes, failed):
    """Return the "Chess Appearances" design, creating it the first time from the
    user's coloured bishop."""
    root = proj.rootFolder
    df = find_file(root, LOOKS_DESIGN)
    if df is not None:
        return df
    src = {}
    for path, folder, f in walk(root):
        if path[:2] == ("Pieces", "Bishop") and len(path) == 2:
            src[f.name] = f
    looks, holders = {}, []
    try:
        for look, names in LOOK_SOURCES.items():
            f = next((src[n] for n in names if n in src), None)
            if f is None:
                failed.append("appearances: no %s in Pieces/Bishop to copy the %s look from"
                              % (" or ".join(names), look))
                continue
            o = Opened(f, edit=False)
            doc = o.__enter__()
            holders.append(o)
            bodies = all_bodies(design_of(doc))
            if bodies:
                looks[look] = (bodies[0].appearance, bodies[0].material, f.name)
        if not looks:
            return None
        check_new_room()
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = design_of(doc)
        design.designType = adsk.fusion.DesignTypes.DirectDesignType
        tbm = adsk.fusion.TemporaryBRepManager.get()
        for i, look in enumerate((LOOK_METAL, LOOK_WHITE, LOOK_BLACK)):
            if look not in looks:
                continue
            obb = adsk.core.OrientedBoundingBox3D.create(
                adsk.core.Point3D.create(3.0 * i, 0, 0.5), adsk.core.Vector3D.create(1, 0, 0),
                adsk.core.Vector3D.create(0, 1, 0), 2.0, 2.0, 1.0)
            b = design.rootComponent.bRepBodies.add(tbm.createBox(obb))
            b.name = look
            log = []
            apply_look(design, [b], looks[look][0], looks[look][1], log)
            failed.extend("appearances: " + x for x in log)
            notes.append('appearance "%s" copied from %s (%s)' % (
                look, looks[look][2], looks[look][0].name if looks[look][0] else "none"))
        if not doc.saveAs(LOOKS_DESIGN, root, "Appearance source for the CAD sync: Metal, Plastic White, Plastic Black", ""):
            raise RuntimeError("could not save %s" % LOOKS_DESIGN)
        doc.close(False)
        notes.append('created "%s" in the project root (change a look there and every piece follows)' % LOOKS_DESIGN)
    finally:
        for o in holders:
            o.__exit__()
    return find_file(root, LOOKS_DESIGN)


# ------------------------------------------------------------------ folders
def organize(proj, folders, local, notes, failed):
    root = proj.rootFolder
    names = [root.dataFolders.item(i).name for i in range(root.dataFolders.count)]
    for i in range(root.dataFolders.count):
        f = root.dataFolders.item(i)
        new = OLD_FOLDER_NAMES.get(f.name)
        if new and new not in names:
            old = f.name
            f.name = new
            names.append(new)
            notes.append('renamed folder "%s" to "%s"' % (old, new))
    designs, dirs = local
    for d in sorted(dirs, key=lambda p: (len(p), p)):
        folders.get(d, notes)
    # One shared metal middle per piece (user, 2026-11-22): keep the black one as
    # "<L>-Middle" (its versions and appearance stay), delete the white one.
    for path, folder, df in list(walk(root)):
        m = MIDDLE_RE.match(df.name)
        if not m or not path or path[0] != "Pieces":
            continue
        piece, colour = m.groups()
        target = LETTER[piece] + "-Middle"
        key = "/".join(path + (df.name,))
        try:
            if colour == "black" and find_file(folder, target) is None:
                df.name = target
                notes.append("renamed %s to %s" % (key, target))
            else:
                df.deleteMe()
                notes.append("deleted %s (the middle is shared: %s)" % (key, target))
        except Exception as e:
            failed.append("%s: %s (rename or delete it by hand)" % (key, e))
    # New part names (user, 2026-11-22): "king-black-top" -> "K-Top-Black", keeping
    # each design's versions, appearance and the assembly's references to it.
    for path, folder, df in list(walk(root)):
        target = new_part_name(df.name)
        if not target or not path or path[0] != "Pieces":
            continue
        key = "/".join(path + (df.name,))
        try:
            if find_file(folder, target) is None:
                df.name = target
                notes.append("renamed %s to %s" % (key, target))
            else:
                failed.append("%s: %s already exists next to it (delete one by hand)" % (key, target))
        except Exception as e:
            failed.append("%s: %s (rename it by hand)" % (key, e))
    present = list(walk(root))
    taken = {"/".join(p + (df.name,)) for p, _, df in present}
    for path, _, df in present:
        key = "/".join(path + (df.name,))
        if key in designs or df.name in FUSION_ONLY:
            continue
        here = list(reversed(path))

        def score(k):   # prefer the candidate whose trailing folders match (King/Short -> .../King/Short)
            there, n = list(reversed(k.split("/")[:-1])), 0
            while n < min(len(here), len(there)) and here[n] == there[n]:
                n += 1
            return n
        cands = sorted((k for k in designs if k.rsplit("/", 1)[-1] == df.name and k not in taken),
                       key=lambda k: (-score(k), k.count("/"), k))
        if not cands:
            continue
        dest = cands[0]
        try:
            if df.move(folders.get(dest.split("/")[:-1], notes)):
                taken.discard(key)
                taken.add(dest)
                notes.append("moved %s to %s" % (key, dest))
        except Exception as e:
            failed.append("moving %s: %s" % (key, e))


# ------------------------------------------------------------------ assembly
def section_keys(piece, colour):
    P = piece.capitalize()
    keys = [(s.capitalize(), "Pieces/%s/%s" % (P, part_name(piece, s, colour)))
            for s in ("top", "middle", "bottom")]
    # no crowns since 2026-11-24 (user: removed, to be redesigned)
    return keys


def drop_crowns(doc):
    """Remove crown occurrences from the assembly (crowns removed, user 2026-11-24)."""
    n = 0

    def visit(occs):
        nonlocal n
        for i in reversed(range(occs.count)):
            o = occs.item(i)
            name = o.component.name if o.component else ""
            if "crown" in name.lower():
                o.deleteMe()
                n += 1
            elif not o.isReferencedComponent:
                visit(o.childOccurrences)
    visit(design_of(doc).rootComponent.occurrences)
    return n


def ensure_assembly(proj, folders, by_key, changed, notes, failed, looks=None):
    """Build Pieces/Chess Set from references to the part designs, or bring its
    references up to date."""
    pieces_folder = folders.get(("Pieces",))
    df = find_file(pieces_folder, ASSEMBLY)
    if df is not None:
        st = load_state()
        gold_ver = looks.version if (looks is not None and LOOK_GOLD in looks.map) else None
        need_gold = gold_ver is not None and st.get("_white_gold") != gold_ver
        if not changed and st.get("_crowns_dropped") and not need_gold:
            return
        with Opened(df) as doc:
            if need_gold:
                try:
                    k = gold_white_middles(doc, looks)
                    if k:
                        doc.save("White pieces' middles in brass")
                        notes.append("%s: %d white middles shown in brass" % (ASSEMBLY, k))
                    st = load_state(); st["_white_gold"] = gold_ver; save_state(st)
                except Exception as e:
                    failed.append("%s: brass on the white middles: %s" % (ASSEMBLY, e))
            if not st.get("_crowns_dropped"):
                try:
                    k = drop_crowns(doc)
                    if k:
                        doc.save("Crowns removed (to be redesigned)")
                        notes.append("%s: removed %d crown parts" % (ASSEMBLY, k))
                    st = load_state(); st["_crowns_dropped"] = True; save_state(st)
                except Exception as e:
                    failed.append("%s: removing crowns: %s" % (ASSEMBLY, e))
            n = 0
            refs = doc.documentReferences
            for i in range(refs.count):
                r = refs.item(i)
                try:
                    if r.isOutOfDate:
                        r.getLatestVersion()
                        n += 1
                except Exception as e:
                    failed.append("%s: updating a reference: %s" % (ASSEMBLY, e))
            if n:
                doc.save("Parts updated to their latest versions")
                notes.append("%s: %d parts moved to their latest version" % (ASSEMBLY, n))
        return
    need = [k for p in PIECES for c in ("white", "black") for _, k in section_keys(p, c)]
    missing = [k for k in need if k not in by_key]
    if missing:
        notes.append("%s not built yet: waiting for %s" % (ASSEMBLY, ", ".join(missing[:4])
                                                       + (" ..." if len(missing) > 4 else "")))
        return
    check_new_room()
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    root = design_of(doc).rootComponent
    for row, colour in enumerate(("white", "black")):
        for col, piece in enumerate(PIECES):
            t = adsk.core.Matrix3D.create()
            t.translation = adsk.core.Vector3D.create(5.0 * col, 6.0 * row, 0)   # cm: one square apart
            grp = root.occurrences.addNewComponent(t)
            grp.component.name = "%s %s" % (piece.capitalize(), colour.capitalize())
            for label, key in section_keys(piece, colour):
                try:
                    grp.component.occurrences.addByInsert(by_key[key], adsk.core.Matrix3D.create(), True)
                except Exception:
                    try:      # Fusion may only allow inserts at the root: place it there instead
                        root.occurrences.addByInsert(by_key[key], t, True)
                    except Exception as e:
                        failed.append("%s: inserting %s: %s" % (ASSEMBLY, key, e))
    try:
        gold_white_middles(doc, looks)
    except Exception as e:
        failed.append("%s: brass on the white middles: %s" % (ASSEMBLY, e))
    if not doc.saveAs(ASSEMBLY, pieces_folder, "Standard-height set, built from references to the part designs", ""):
        failed.append("could not save %s" % ASSEMBLY)
    else:
        notes.append("created Pieces/%s from references to the part designs" % ASSEMBLY)
    doc.close(False)


# ------------------------------------------------------------------ main
def mark(text):
    """Append one timestamped line to the log straight away (so a stuck or crashed sync shows)."""
    try:
        os.makedirs(SYNC_DIR, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("%s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
    except Exception:
        pass


def run_sync(reason):
    mark("sync STARTED (%s)" % reason)
    lines, updated, styled, skipped, failed, uploaded, notes, orphans = [], [], [], [], [], [], [], []
    start_doc = app.activeDocument
    prog = None
    looks = None
    try:
        proj = find_project()
        n_edit = editable_count()
        if n_edit is not None:
            notes.append("personal use: %d designs editable (the sync stops at %d)" % (n_edit, MAX_EDITABLE))
        local = local_tree()
        designs = local[0]
        folders = Folders(proj.rootFolder)
        try:   # before anything is re-imported: the user's bishop holds the looks
            looks_df = ensure_looks(proj, notes, failed)
            if looks_df is not None:
                try:
                    ensure_gold(looks_df, notes, failed)
                except Exception:
                    failed.append("gold look: " + traceback.format_exc())
            looks = Looks(looks_df) if looks_df is not None else None
        except Exception:
            failed.append("appearances: " + traceback.format_exc())
        try:
            organize(proj, folders, local, notes, failed)
        except Exception:
            failed.append("organizing folders: " + traceback.format_exc())
        state = load_state()
        recent = state.setdefault("_uploads", {})
        for k in [k for k in recent if "/" not in k]:      # keys before 2026-11-22 were bare names
            recent["Board/" + k] = recent.pop(k)
        for k in list(recent):                             # uploads made under the old part names
            d, _, n = k.rpartition("/")
            nn = new_part_name(n)
            if nn:
                recent[d + "/" + nn] = recent.pop(k)
        styles = state.setdefault("_styled", {})
        todo, restyle, present, by_key = [], [], set(), {}
        for path, _, df in walk(proj.rootFolder):
            key = "/".join(path + (df.name,))
            by_key[key] = df
            step = designs.get(key)
            if not step:
                if df.name not in FUSION_ONLY:
                    orphans.append(key)
                continue
            present.add(key)
            geo, whole = step_hashes(step)
            st = state.get(df.id, {})
            if st.get("sha1") == whole:                     # synced before the header-free hash
                st["sha1"] = geo
            if st.get("sha1") != geo:
                if looks is None and look_of_key(key):
                    # never wipe the user's colours: without the looks, leave piece parts alone
                    skipped.append(key + " (no appearances to re-apply; see FAILED)")
                    continue
                todo.append((df, key, step, geo))
            elif looks is not None and look_of_key(key) and styles.get(df.id) != looks.version:
                restyle.append((df, key))
        ups = [k for k in sorted(designs)
               if k not in present and time.time() - recent.get(k, 0) > 3600]
        total = len(todo) + len(restyle) + len(ups)
        if total:
            prog = ui.createProgressDialog()
            prog.isCancelButtonShown = True
            prog.show("Sync CAD with Fusion", "Step %v of %m: %p%", 0, total, 0)
        n = 0

        def step_progress(msg):
            prog.progressValue = n - 1
            prog.message = "%s (%d of %d)" % (msg, n, total)
            adsk.doEvents()

        for df, key, step, h in todo:
            n += 1
            if prog.wasCancelled:
                skipped.append(key + " (cancelled)")
                continue
            step_progress("Updating " + key)
            try:
                with Opened(df) as doc:
                    if doc.isModified:
                        skipped.append(key + " (open with unsaved changes)")
                        continue
                    replace_geometry(doc, step)
                    look = look_of_key(key)
                    if looks is not None and look:
                        log = []
                        looks.apply(doc, look, log)
                        failed.extend("%s: %s" % (key, x) for x in log)
                    if not doc.save("Synced from CAD/%s.step" % key):
                        raise RuntimeError("save failed")
                state[df.id] = {"name": df.name, "key": key, "sha1": h, "step": step,
                                "synced": time.strftime("%Y-%m-%d %H:%M:%S")}
                if looks is not None and look_of_key(key):
                    styles[df.id] = looks.version
                save_state(state)
                updated.append(key)
            except EditLimit as e:
                skipped.append("%s (%s)" % (key, e))
            except Exception as e:
                failed.append("%s: %s" % (key, e))
        for df, key in restyle:
            n += 1
            if prog.wasCancelled:
                skipped.append(key + " (cancelled)")
                continue
            step_progress("Colouring " + key)
            try:
                with Opened(df) as doc:
                    if doc.isModified:
                        skipped.append(key + " (open with unsaved changes)")
                        continue
                    log = []
                    looks.apply(doc, look_of_key(key), log)
                    failed.extend("%s: %s" % (key, x) for x in log)
                    if not doc.save("Appearance from %s" % LOOKS_DESIGN):
                        raise RuntimeError("save failed")
                styles[df.id] = looks.version
                save_state(state)
                styled.append(key)
            except EditLimit as e:
                skipped.append("%s colour (%s)" % (key, e))
            except Exception as e:
                failed.append("%s colour: %s" % (key, e))
        for key in ups:
            n += 1
            if prog.wasCancelled:
                skipped.append(key + " (upload cancelled)")
                continue
            step_progress("Uploading " + key)
            try:
                check_new_room(len(uploaded))
                folders.get(key.split("/")[:-1], notes).uploadFile(designs[key])
                uploaded.append(key)
                recent[key] = time.time()
                save_state(state)
            except EditLimit as e:
                skipped.append("%s upload (%s)" % (key, e))
            except Exception as e:
                failed.append("%s upload: %s" % (key, e))
        save_state(state)
        try:
            ensure_assembly(proj, folders, by_key, bool(updated), notes, failed, looks)
        except Exception:
            failed.append("assembly: " + traceback.format_exc())
    except Exception:
        failed.append(traceback.format_exc())
    finally:
        if looks is not None:
            looks.close()
        if prog is not None:
            prog.progressValue = prog.maximumValue
            prog.hide()
            adsk.doEvents()
        try:
            if start_doc is not None and start_doc.isValid:
                start_doc.activate()
        except Exception:
            pass
    lines.append("%s  sync FINISHED (%s)" % (time.strftime("%Y-%m-%d %H:%M:%S"), reason))
    lines += ["  " + x for x in notes]
    lines += ["  updated: " + x for x in updated]
    lines += ["  coloured: " + x for x in styled]
    lines += ["  uploaded (new): " + x for x in uploaded]
    lines += ["  skipped: " + x for x in skipped]
    lines += ["  FAILED: " + x for x in failed]
    lines += ["  in Fusion, not in CAD/ (left alone): " + x for x in orphans]
    if not (updated or styled or uploaded or skipped or failed or notes):
        lines.append("  nothing changed")
    try:
        os.makedirs(SYNC_DIR, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except Exception:
        pass
    msg = ("CAD sync: %d updated, %d coloured, %d uploaded, %d skipped, %d failed, %d other changes."
           % (len(updated), len(styled), len(uploaded), len(skipped), len(failed), len(notes)))
    if uploaded:
        msg += "\n\nNew uploads take a few minutes to appear (Fusion translates them). Sync again after that to colour them."
    if skipped or failed:
        msg += "\n\n" + "\n".join(x for x in lines[1:] if "skipped" in x or "FAILED" in x)[:1500]
    msg += "\n\nLog: CAD/_sync/fusion-sync-log.txt"
    if reason == "by hand":   # a modal box would block the next build-triggered sync until clicked
        ui.messageBox(msg, "Sync chess pieces")
