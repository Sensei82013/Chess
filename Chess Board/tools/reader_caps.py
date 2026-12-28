"""reader_caps.py "<project folder>" [series] [trim] -- set every reader's matching capacitors (KiCad's Python).

    reader_caps.py "PCBs/concepts/Whole Board"            100p series, 47p trim (charging the pieces)
    reader_caps.py "PCBs/concepts/Whole Board" 47p 10p    back to ST's demo-board values

Series match = C<n>05 and C<n>06 (between the EMC filter and the match), trim = C<n>09 and C<n>10 (match to
ground). The 150p beside the trim and the crystal's 10p (C<n>01/02) are not touched. Changes the Value on the
board and in the reader sheets; LCSC numbers come from tools/jlc_parts.json. Close the project in KiCad first.
With new values the firmware must not run the readers at full drive: see AGENTS.md, Firmware.
"""
import glob
import os
import re
import sys

import pcbnew

VALUES = ("47p", "100p", "10p")              # what these four parts may hold now


def refs_to_change(board, series, trim):
    """{reference: new value} for the four matching capacitors of every reader, checked by their nets."""
    out, readers = {}, set()
    for f in board.GetFootprints():
        m = re.fullmatch(r"C(\d+)", f.GetReference())
        if not m or not f.GetSheetfile().startswith("reader_"):
            continue
        k = int(m.group(1)) % 100
        nets = sorted(p.GetNetname() for p in f.Pads())
        if k in (5, 6):
            ok = any("/EMC" in n for n in nets) and any("/MAT" in n for n in nets)
            new = series
        elif k in (9, 10):
            ok = "GND" in nets and any("/MAT" in n for n in nets)
            new = trim
        else:
            continue
        assert ok and f.GetValue() in VALUES, (f.GetReference(), f.GetValue(), nets)
        out[f.GetReference()] = new
        readers.add((f.GetSheetfile(), int(m.group(1)) // 100))
    assert out and len(out) == 4 * len(readers), ("expected four parts per reader", len(out), len(readers))
    return out


def set_in_sheet(path, new):
    """Rewrite the Value of the listed symbols (sheets saved by KiCad or written by make_tile_sch.py). Returns how
    many it found."""
    text = open(path, "rb").read().decode("utf-8")
    parts = re.split(r"(?=\n\t?\(symbol[ \r\n])", text)
    n = 0
    for i, block in enumerate(parts):
        m = re.search(r'\(property "Reference" "(C\d+)"', block)
        if m and m.group(1) in new:
            parts[i], k = re.subn(r'(\(property "Value" )"[^"]*"', r'\g<1>"%s"' % new[m.group(1)], block, count=1)
            n += k
    open(path, "wb").write("".join(parts).encode("utf-8"))
    return n


def main(folder, series="100p", trim="47p"):
    busy = glob.glob(os.path.join(folder, "~*.lck")) + glob.glob(os.path.join(folder, "_autosave*"))
    assert not busy, "close the project in KiCad first: %s" % busy
    boards = glob.glob(os.path.join(folder, "*.kicad_pcb"))
    boards = [b for b in boards if not re.search(r"ordered|before", os.path.basename(b))]
    assert len(boards) == 1, boards
    keep = {p: open(p, "rb").read() for p in glob.glob(os.path.join(folder, "*.kicad_pr[ol]"))}
    board = pcbnew.LoadBoard(boards[0])
    new = refs_to_change(board, series, trim)
    for f in board.GetFootprints():
        if f.GetReference() in new:
            f.SetValue(new[f.GetReference()])
    pcbnew.SaveBoard(boards[0], board)
    for p, data in keep.items():                # SaveBoard rewrites the project files: put them back
        open(p, "wb").write(data)
    found = sum(set_in_sheet(s, new) for s in glob.glob(os.path.join(folder, "reader_*.kicad_sch")))
    assert found == len(new), ("schematic symbols found", found, "of", len(new))
    print("%s: series %s, trim %s on %d readers (%d capacitors, board and schematics)"
          % (os.path.basename(folder.rstrip("/\\")), series, trim, len(new) // 4, len(new)))


if __name__ == "__main__":
    main(*sys.argv[1:])
