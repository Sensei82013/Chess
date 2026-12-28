# Joining the tiles into halves or one board

Made on 2026-12-25 to get JLC quotes for the board as 4 tiles, 2 halves (448 x 224 mm) and 1 piece
(448 x 448 mm). Since 2026-12-26 the **Whole Board** is also a real one-piece design (user), joined in copper
with all four LEDs on every square. **The halves are for quotes and study only. Don't order them.** The tiles
keep their pogo pads and stay as they are; neither version has been built as one piece.

| Script | What it does |
|---|---|
| `merge_config.py "Whole Board"` | Builds `PCBs/concepts/<config>/` from copies of the tiles (`Whole Board`, `Half South`, `Half North`). The tiles are only read |
| `verify_merge.py "Whole Board"` | Compares the joined netlist with each tile's own, pin by pin, and runs ERC |
| `verify_geometry.py "Whole Board"` | Checks every footprint, track, via, zone and drawing of each tile is in the joined board, moved by that tile's offset (KiCad's Python) |
| `tidy_silk.py "Whole Board"` | Makes the joined silkscreen neat (KiCad's Python with `FONTCONFIG_FILE` = `tools/fonts.conf`): one board ID in place of the four tile IDs, frame lines and ticks carried across the old seams, front art trimmed off the slit openings, every shown reference clear of pads and at least 0.8 mm from other text (a label with no such spot, or only one where it would read as a neighbour's name, is left off) |
| `refill.py "Whole Board"` | Fills the pours of the joined board (KiCad's Python) |
| `one_piece.py all "<board path>"` | **Whole Board only.** Turns it into one board (KiCad's Python); see its header for the stages |
| `one_piece_sch.py "<project folder>"` | **Whole Board only.** The matching schematic change: pogo-pin parts off the root sheets, the four centre LEDs and capacitors on the LED sheets (normal Python) |
| `coil_rings.py "<board path>"` | Any loop of ground copper round any of the 64 coils (normal Python). Run it after touching ground copper |
| `fab_merged.py "Whole Board"` | Gerber zip, BOM and CPL into `<config>/fab/` (KiCad's Python) |
| `sx.py` | The small KiCad S-expression reader/writer the merge uses |

Run `merge_config`, `verify_merge`, `verify_geometry`, `tidy_silk` and `refill` in that order (`verify_geometry`
compares against the tiles, so it goes before the silkscreen is changed). For the Whole Board then run
`one_piece.py all`, `one_piece_sch.py`, a DRC with schematic parity (expect 0 unconnected) and `coil_rings.py`.
Finish with `fab_merged`. `merge_config` deletes and rewrites the config's folder, so close it in KiCad first.

**What is renamed** so the tiles don't short each other: reference designators (A1-D4 +0, E1-H4 +2000,
E5-H8 +4000, A5-D8 +6000), each tile's own nets (tile name in front) and repeated global nets (`_<tag>`).
GND, +5V and the five LINK_* nets stay shared.

**What `one_piece.py` changes on the Whole Board**

- Off, on every tile: the link pads J3, the centre magnet target L1, the ESD array U6 and the +5V TVS D2.
  There are no exposed contacts left to protect; USB keeps its own protection (U13).
- On: the four LEDs and capacitors the pads had no room for (d4 NE, e4 NW, e5 SW, d5 SE), in their tile's
  chain, with their slits. Each tile's chain is now 64 LEDs, so the firmware's LED map needs a variant.
- The link nets run straight across the centre. +5V is one tree: from A1-D4 (where USB comes in) round
  through A5-D8, E5-H8 and E1-H4.
- The four grounds meet at the centre only. A second meeting place anywhere else would ring coils.

**The halves aren't manufacturable:** their shared nets aren't joined across the old seam, and the link pads,
buffers and magnet targets are all still there.

**Unchecked on either:** reflow bow over 448 mm, and JLC's production review.
