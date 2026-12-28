"""tidy_tiles_silk.py [--into DIR] [tile ...] : neat silkscreen on the product tiles (KiCad's Python).

    & "C:\\Program Files\\KiCad\\9.0\\bin\\python.exe" tidy_tiles_silk.py            (all four tiles)

The pass itself is silk_tidy.py: art trimmed off mask openings, every visible reference placed clear of pads,
holes, silk and other labels (or hidden). Only silkscreen art and reference texts change. Each board is backed up
first, into Chess-archive (A1-D4's folder holds only the two boards). A tile that is open in KiCad or
has unsaved changes (a lock or autosave file) is skipped. --into DIR writes the tidied board into DIR instead and
leaves the tile alone (a rehearsal).

Run it again after anything that redraws a tile's silkscreen (run_make_boards.ps1 -SilkOnly) or moves its parts.
"""
import os, shutil, sys, time
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths
import silk_tidy

TILES = ("A1-D4", "E1-H4", "A5-D8", "E5-H8")
ARCHIVE = os.path.normpath(os.path.join(HERE, "..", "..", "..", "Chess-archive"))
A1_ARCHIVE = os.path.join(ARCHIVE, "Tile A1-D4 backups (cleaned 2026-12-24)")


def busy(folder, name):
    """the files that show KiCad has the board open or holds changes it hasn't saved"""
    return [f for f in (f"~{name}.kicad_pcb.lck", f"~_autosave-{name}.kicad_pcb.lck", f"_autosave-{name}.kicad_pcb")
            if os.path.exists(os.path.join(folder, f))]


def main(argv):
    into = None
    if "--into" in argv:
        i = argv.index("--into")
        into = argv[i + 1]
        del argv[i:i + 2]
        os.makedirs(into, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    skipped = []
    for t in argv or TILES:
        name = f"Tile {t}"
        folder = os.path.join(paths.TILES, name)
        path = os.path.join(folder, name + ".kicad_pcb")
        if not into:
            if busy(folder, name):
                print(f"{t}: SKIPPED, open in KiCad or unsaved ({', '.join(busy(folder, name))})")
                skipped.append(t)
                continue
            keep = A1_ARCHIVE if t == "A1-D4" else os.path.join(ARCHIVE, "Tile backups")
            os.makedirs(keep, exist_ok=True)
            backup = os.path.join(keep, f"{name}.before-tidysilk-{stamp}.kicad_pcb")
            shutil.copy2(path, backup)
        b = pcbnew.LoadBoard(path)
        trimmed, shown, failed = silk_tidy.tidy(b)
        out = os.path.join(into, name + ".kicad_pcb") if into else path
        pcbnew.SaveBoard(out, b)
        print(f"{t}: {trimmed} art shapes trimmed at mask openings, references {shown} placed, "
              f"{len(failed)} left off {failed if failed else ''}")
    return 1 if skipped else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
