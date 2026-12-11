# Chess board: KiCad render gallery

The four production tiles form a 448 × 448 mm board. In the playing-side views, A5–D8 is at the upper left, E5–H8 at the upper right, A1–D4 at the lower left, and E1–H4 at the lower right. Underside views show the board flipped left to right, so the back silkscreen reads normally.

## Assembled board

[![Playing side of the four assembled tiles](board-top.png)](board-top.png)

| View | What to look for |
| --- | --- |
| [Playing side](board-top.png) / [Underside](board-bottom.png) | Straight-on KiCad 3D renders of the four production PCBs, composited edge to edge. |
| [Front silkscreen](board-gerber-front-silkscreen.png) | Front artwork and the board outline, without copper. |
| [Both copper layers](board-gerber-copper.png) | Front copper in cyan, back copper in amber, and the outline in slate, seen from the playing side. |
| [Both copper layers + back silkscreen](board-gerber-back-silkscreen.png) | The same copper layers seen from below, with cream back silkscreen added. |

## Individual tiles and schematics

| Tile | KiCad 3D | KiCad schematic |
| --- | --- | --- |
| A5–D8 (NW) | [Top](tile-a5-d8-top.png) · [Bottom](tile-a5-d8-bottom.png) | [Root sheet](tile-a5-d8-schematic-root.png) |
| E5–H8 (NE) | [Top](tile-e5-h8-top.png) · [Bottom](tile-e5-h8-bottom.png) | [Root sheet](tile-e5-h8-schematic-root.png) |
| A1–D4 (SW / controller) | [Top](tile-a1-d4-top.png) · [Bottom](tile-a1-d4-bottom.png) · [Angled](tile-a1-d4-angled.png) | [Root sheet](tile-a1-d4-schematic-root.png) · [Square A4 NFC reader](tile-a1-d4-schematic-reader-a4.png) |
| E1–H4 (SE) | [Top](tile-e1-h4-top.png) · [Bottom](tile-e1-h4-bottom.png) | [Root sheet](tile-e1-h4-schematic-root.png) |

## Close-ups

- [USB-C and the rank 04 border](detail-usb-c-and-rank-04.png): underside Gerber view.
- [ESP32 footprint and A3 NFC coil](detail-esp32-and-a3-coil.png): underside Gerber view.
- [Front rims and LED slits](detail-front-rims-and-slits.png): crop from the A1–D4 KiCad render.

## Reproduce

Use KiCad CLI 9, Gerbv, Poppler's `pdftoppm`, and Python 3 with Pillow installed in the active environment. From the repository root:

```sh
scripts/render_kicad.sh
# Optional: write to a different directory
scripts/render_kicad.sh --output-dir /path/to/renders
```

The script reads the live tile projects and their checked-in `fab/Tile-*-gerbers.zip` files, not the concept overview. It does not modify the project or fabrication files. The 3D previews show the board and any component models available to KiCad; they are not placement proofs. The Gerber images are layer illustrations, not fabrication previews; solder mask, paste and drill files are not shown.
