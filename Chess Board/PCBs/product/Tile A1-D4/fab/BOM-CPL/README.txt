Tile A1-D4: JLCPCB order files (written by tools/fab_tiles.py)

Gerbers: ../Tile-A1-D4-gerbers.zip
Board: 224 x 224 mm, 2 layers, FR4 1.6 mm, black solder mask, white silkscreen, lead-free HASL, 1 oz copper.
Plated slots: 0.5 mm wide (the LED slits), in the PTH drill file.
Vias: 0.3 mm hole / 0.6 mm pad, so "Min via hole size" 0.3 mm (the standard option). Via covering: Tented (not Plugged or filled: the 0.5 mm slits must stay open for the LED light).
Order number: choose "Remove Mark" (or specify a location), so JLC prints nothing on the art.
Assembly: bottom side only. The CPL is in JLC's own terms: each part's angle and centre are for
JLC's footprint of that LCSC part (bottom side: counter-clockwise as seen from below), checked
so that every part's pads land on ours. Glance at JLC's placement preview all the same.

Parts placed by JLC: 734 on 35 BOM lines.

Not in the BOM/CPL (fitted by hand):
  U10: ESP32-S3-WROOM-1-N16R8 (JLC places it only with Standard PCBA: bought separately (Mouser 356-ESP32S3WRM1N16R8, LCSC C2913202) and hand-soldered; JLC still pastes its pads)
  J2: GCT USB4216-03-A USB-C (not stocked by LCSC: bought separately and hand-soldered; snip its two plastic locating pegs)

LCSC numbers: 22 lines from tools/jlc_parts.json (looked up on JLC 2026-12-06: part, rating, stock), the rest from the boards' LCSC fields.
