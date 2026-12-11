# Presentation-only tile schematics

These [editable KiCad copies](../../Chess%20Board/PCBs/aesthetic-schematics/) are for reading and presentation only. Each includes the root, all 16 NFC reader sheets, and the LED chain. Use the original production schematics for PCB updates and fabrication.

The copies follow [KiCad-Tools' schematic guidance](https://github.com/Sensei82013/KiCad-Tools/blob/main/KICAD_SKILLS.md#5-schematics-from-scripts): short orthogonal stubs keep local and global labels clear of pins, while long or off-row connections remain labeled instead of crossing other signals. LED data runs are wired within each row, with the original net names kept at the wire taps. The reader matching and decoupling parts are spaced in rows, and root-sheet notes have their own column.

| Tile | Before | Presentation copy |
| --- | --- | --- |
| A5–D8 | [Root](tile-a5-d8-schematic-root.png) | [Root](tile-a5-d8-schematic-root-clean.png) · [A8 reader](tile-a5-d8-schematic-reader-a8-clean.png) · [LED chain](tile-a5-d8-schematic-leds-clean.png) |
| E5–H8 | [Root](tile-e5-h8-schematic-root.png) | [Root](tile-e5-h8-schematic-root-clean.png) · [E8 reader](tile-e5-h8-schematic-reader-e8-clean.png) · [LED chain](tile-e5-h8-schematic-leds-clean.png) |
| A1–D4 | [Root](tile-a1-d4-schematic-root.png) · [A4 reader](tile-a1-d4-schematic-reader-a4.png) | [Root](tile-a1-d4-schematic-root-clean.png) · [A4 reader](tile-a1-d4-schematic-reader-a4-clean.png) · [LED chain](tile-a1-d4-schematic-leds-clean.png) |
| E1–H4 | [Root](tile-e1-h4-schematic-root.png) | [Root](tile-e1-h4-schematic-root-clean.png) · [E4 reader](tile-e1-h4-schematic-reader-e4-clean.png) · [LED chain](tile-e1-h4-schematic-leds-clean.png) |

## Regenerate and verify

With KiCad CLI 9 and its standard symbol libraries, Python 3 with Pillow, and Poppler's `pdftoppm`:

```sh
scripts/render_kicad.sh --schematics
python3 scripts/clean_schematics.py --verify
```

The first command regenerates only the presentation copies and the clean PNGs; it does not overwrite the originals or the before images. The second compares each tile's exported pin-to-net assignments, component values and footprints, and ERC violations against production. Baseline ERC warnings are not design changes and were not fixed in the copies.
