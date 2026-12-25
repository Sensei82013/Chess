# Joining the tiles into halves or one board (quote-grade)

Made on 2026-12-25 to get JLC quotes for the board as 4 tiles, 2 halves (448 x 224 mm) and 1 piece
(448 x 448 mm). **The outputs are for quotes and study only. Don't order them.** The tiles stay the design.

| Script | What it does |
|---|---|
| `merge_config.py "Whole Board"` | Builds `PCBs/concepts/<config>/` from copies of the tiles (`Whole Board`, `Half South`, `Half North`). The tiles are only read |
| `verify_merge.py "Whole Board"` | Compares the joined netlist with each tile's own, pin by pin, and runs ERC |
| `verify_geometry.py "Whole Board"` | Checks every footprint, track, via, zone and drawing of each tile is in the joined board, moved by that tile's offset (KiCad's Python) |
| `tidy_silk.py "Whole Board"` | Makes the joined silkscreen neat (KiCad's Python with `FONTCONFIG_FILE` = `tools/fonts.conf`): one board ID in place of the four tile IDs, frame lines and ticks carried across the old seams, front art trimmed off the slit openings, every shown reference clear of pads and at least 0.8 mm from other text (a label with no such spot, or only one where it would read as a neighbour's name, is left off) |
| `refill.py "Whole Board"` | Fills the pours of the joined board (KiCad's Python) |
| `fab_merged.py "Whole Board"` | Gerber zip, BOM and CPL into `<config>/fab/` (KiCad's Python) |
| `sx.py` | The small KiCad S-expression reader/writer the merge uses |

Run `merge_config`, `verify_merge`, `verify_geometry`, `tidy_silk`, `refill` and `fab_merged` in that order
(`verify_geometry` compares against the tiles, so it goes before the silkscreen is changed). `merge_config` deletes and
rewrites the config's folder, so close it in KiCad first.

**What is renamed** so the tiles don't short each other: reference designators (A1-D4 +0, E1-H4 +2000,
E5-H8 +4000, A5-D8 +6000), each tile's own nets (tile name in front) and repeated global nets (`_<tag>`).
GND, +5V and the five LINK_* nets stay shared.

**Why this isn't a manufacturable board yet:**

- The shared nets are not joined in copper across the old seams: DRC reports them as unconnected. On the
  real board the link post does that job.
- The link pads, per-tile regulators, buffers and magnet targets are all still there.
- The pours keep their gaps at the old seams. Anyone who bridges them has to keep the
  pour-slot rules (no closed ring round a coil; see AGENTS.md *Power across the pour slots*).
- Reflow bow over 448 mm and JLC's production review are unchecked.
