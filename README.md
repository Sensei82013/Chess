# Chess

A smart chessboard that knows where every piece is. The board is four black PCB tiles that butt
together into one 448 mm board, with an NFC reader under every square, 252 side-emitting LEDs, a
speaker and an ESP32-S3. The pieces are made from power electronic components (capacitors,
inductors, MOSFETs, chips, Zener diodes) on small round PCBs. The end goal is a kit that ships to
friends as a gift and sets up with no tools.

![The tiles in the base](Chess%20Board/CAD/Board/preview-iso.png)

The full design record, with every decision and the reason for it, is
[AGENTS.md](AGENTS.md). This page is the short version.

## Where it started

In my junior year of college I was taking a power electronics course, and an electrical engineer friend of mine was deeply into chess.com. That gave me the idea to make them a chessboard whose pieces were power electronics parts. It was very much an arts and crafts project: I built it in the spring and summer of 2023 and gave it to my friend in the fall 2024 semester, the next time we saw each other.

![The original 2023 board, with pieces made from capacitors, inductors and chips](docs/images/original-2023-board.webp)

Since then I've learned to 3D print, make PCBAs and use other ways of making things, and AI has made writing web apps far easier. I had the idea to rebuild the board in March 2025 and finally set the time aside in October 2026. Working at Base Power taught me how much it pays to get to a prototype fast and keep iterating: momentum keeps me in the flow state, and that's how I find where a project should end up. I keep at it because it sits right where art and engineering meet. The plan is to make the whole thing open source, and to offer fully assembled boards if enough people want one.

## How it works

- **Four tiles, one board.** Each tile is a 224 mm square, 2-layer PCB holding a 4 × 4 quadrant of
  50 mm squares (the smallest FIDE allows) plus a 24 mm label border. The tiles are named by their
  squares: A1-D4, E1-H4, A5-D8 and E5-H8.
- **Piece tracking.** Every square has a reader coil in the copper and its own ST ST25R100 NFC
  reader chip on the back, 64 in all. Each piece has a 22 mm on-metal NTAG213 sticker in its foot,
  and the tag's factory ID tells the board which of the 32 pieces it is. On each tile a 74HC154
  decoder and an MCP23S17 expander pick the reader to talk to over one shared SPI bus.
- **One brain.** The A1-D4 tile is the master: it carries the ESP32-S3-WROOM-1 module, the USB-C
  power and data port, and a MAX98357A amplifier with a small speaker. The other three tiles have no
  processor.
- **Tool-free link.** The four tiles meet over a small link PCB at the board centre. Pogo pins on it
  touch pads under each tile, and magnets in the printed post pull on a magnet-target inductor on
  each tile, so the tiles drop in with no screws or cables.
- **Light.** 63 addressable SK6812SIDE LEDs per tile sit on the back at the diagonal corners of the
  squares and shine through dashed 0.5 mm plated slits along the octagon rims, so the glow looks
  diffused rather than like a dot. They show legal moves, pieces in danger, check and hints, and are
  never all on at once.
- **Firmware** ([firmware/chessboard](Chess%20Board/firmware/chessboard/README.md)): scans the
  readers, learns the 32 tags from the starting position, follows a game with full chess rules,
  drives the LED hints and speaks the moves. It runs its own Wi-Fi and serves the
  [web app](Chess%20Board/webapp/README.md) at `chessboard.local`, with lessons and an offline bot.
  It's running on Tile 1, the first master tile. Remote play is planned.

## The look

- **Board:** strictly black and white, a "Roboto techno" style: black solder mask with white
  silkscreen, Roboto Mono labels, zero-padded rank numbers (01 to 08), tick marks, corner brackets
  and a small coordinate label in every square. Silver lead-free HASL finish. The concept drawing
  is [chessboard.svg](Chess%20Board/chessboard.svg).
- **Base:** a 3D-printed, carved-wood-style plinth (details below). The final base must be
  non-metal so it doesn't disturb the NFC coils.
- **Pieces:** each one is a real power component on a 17 mm round PCB, sitting on a 3D-printed body
  in a lightsaber-hilt style ([CAD/Pieces](Chess%20Board/CAD/Pieces/README.md)).

| Piece | Component |
|---|---|
| King | STM32G070RBT6 (LQFP-64) with a finned heatsink |
| Queen | STM32G070RBT6 (LQFP-64) |
| Bishop | IRFP260N MOSFET (TO-247) with a Würth WE-HTO heatsink |
| Knight | Würth WE-FI toroidal choke (7447075 on the PCBA, 7447070 in the body design; see AGENTS.md) |
| Rook | Rubycon 10,000 µF electrolytic capacitor |
| Pawn | 1N5349B 5 W Zener diode, standing upright |

![Piece PCBA lineup](Chess%20Board/PCBs/product/_lineup/lineup.png)

## Self-moving pieces (in development)

The next version of the pieces drives itself: two tiny stepper motors and wheels hidden in each base,
charged by the same coils that read the pieces, with no battery to replace. The first pawn is
designed but not built yet.

The drive layout follows **[MiniBot](https://github.com/DDeGonge/MiniBot)**, an open-source project by
DDeGonge: see [Credits](#credits).

## The electronics

The four tiles make up the 448 × 448 mm board. On the playing side, A5-D8 and E5-H8 sit above A1-D4 and E1-H4; the underside views are flipped left to right. These are KiCad renders, so they show the component models that exist, not a full assembly. Select an image for full resolution.

[![Playing side of the assembled four-tile chess PCB, with ranks and NFC coils](docs/renders/board-top-preview.webp)](docs/renders/board-top.webp)
*Playing side, four tiles*

[![Underside of the four-tile chess PCB, flipped left to right](docs/renders/board-bottom-preview.webp)](docs/renders/board-bottom.webp)
*Underside, four tiles*

## Copper and silkscreen (Gerbers)

Views of selected Gerber layers, not fabrication previews. The order files themselves are in each `Chess Board/PCBs/product/Tile <name>/fab/` folder.

[![Front silkscreen and board outline without copper](docs/renders/board-gerber-front-silkscreen-preview.webp)](docs/renders/board-gerber-front-silkscreen.webp)
*Front silkscreen*

[![Assembled board copper layers, front in cyan and back in amber](docs/renders/board-gerber-copper-preview.webp)](docs/renders/board-gerber-copper.webp)
*Front and back copper*

[![Underside copper layers with cream back silkscreen](docs/renders/board-gerber-back-silkscreen-preview.webp)](docs/renders/board-gerber-back-silkscreen.webp)
*Copper with back silkscreen*

## Individual tiles

Top and bottom of each tile, plus an angled view of the controller tile.

### A5-D8 (upper left)

[![A5-D8 tile from the playing side](docs/renders/tile-a5-d8-top-preview.webp)](docs/renders/tile-a5-d8-top.webp)
*Playing side*

[![A5-D8 tile from underneath](docs/renders/tile-a5-d8-bottom-preview.webp)](docs/renders/tile-a5-d8-bottom.webp)
*Underside*

### E5-H8 (upper right)

[![E5-H8 tile from the playing side](docs/renders/tile-e5-h8-top-preview.webp)](docs/renders/tile-e5-h8-top.webp)
*Playing side*

[![E5-H8 tile from underneath](docs/renders/tile-e5-h8-bottom-preview.webp)](docs/renders/tile-e5-h8-bottom.webp)
*Underside*

### A1-D4 (lower left, controller)

[![A1-D4 tile from the playing side](docs/renders/tile-a1-d4-top-preview.webp)](docs/renders/tile-a1-d4-top.webp)
*Playing side*

[![A1-D4 tile from underneath](docs/renders/tile-a1-d4-bottom-preview.webp)](docs/renders/tile-a1-d4-bottom.webp)
*Underside*

[![Angled KiCad 3D view of the A1-D4 controller tile](docs/renders/tile-a1-d4-angled-preview.webp)](docs/renders/tile-a1-d4-angled.webp)
*Angled view*

### E1-H4 (lower right)

[![E1-H4 tile from the playing side](docs/renders/tile-e1-h4-top-preview.webp)](docs/renders/tile-e1-h4-top.webp)
*Playing side*

[![E1-H4 tile from underneath](docs/renders/tile-e1-h4-bottom-preview.webp)](docs/renders/tile-e1-h4-bottom.webp)
*Underside*

## A closer look

[![Underside Gerber close-up of the USB-C connector and rank 04 border](docs/renders/detail-usb-c-and-rank-04-preview.webp)](docs/renders/detail-usb-c-and-rank-04.webp)
*USB-C and the rank 04 border*

[![Underside Gerber close-up of the ESP32 footprint beside the A3 NFC coil](docs/renders/detail-esp32-and-a3-coil-preview.webp)](docs/renders/detail-esp32-and-a3-coil.webp)
*ESP32 footprint and the A3 NFC coil*

[![KiCad 3D close-up of the A1-D4 front rims and LED slits](docs/renders/detail-front-rims-and-slits-preview.webp)](docs/renders/detail-front-rims-and-slits.webp)
*Front rims and LED slits*

## Where things stand (2026-12-27)

| Part | State |
|---|---|
| 4 tiles | Routed, LEDs on all four, DRC clean. JLCPCB order files (Gerbers, BOM, CPL) in each `Tile <name>/fab/`. The first A1-D4 (Tile 1) is built and running; it still has R31 = 33 Ω, so unplug USB before lifting it. Before ordering more, the ground cut under some readers has to be fixed in the board files (open item 2) |
| Link PCB | Routed, DRC clean, JLC files in `Link Post/jlcpcb/` |
| NFC 2×2 test board | Built and reading tags. B2 resets with its field on (open item 3) |
| Piece PCBAs | All six designed on 17 mm boards, DRC clean |
| Piece bodies | Saber style modelled at three heights. Not printed yet; their PCB seat still needs resizing from 13 mm to the 17 mm boards |
| Base | 4 corner prints with a solid floor, held together by magnets, plus a small link guide. Not printed and test-fitted yet |
| Firmware | Builds, host tests pass. Running on Tile 1 since 2026-12-23: all 16 readers calibrated, Wi-Fi, the web app (v1.10.0) and the board's voice |

**Open items** (from AGENTS.md *Active tasks*):

1. NFC check on the tapered pawn: its metal starts lower than the brass ballast rule wants.
2. Ground cut in two under some readers: LED and link traces split the ground under a reader, so
   its capacitors reach the chip's ground the long way round. Test two repair wires on Tile 1's b1,
   and fix the board files on all four tiles before ordering any tile.
3. B2 on the 2×2 test board resets with its field on: inspect its antenna path and decoupling.
   Likely the same ground cut.
4. Find a stronger magnet-target part for the tiles (the FXL0420 is the stand-in).
5. LEDs on the other three tiles: done, waiting for your OK to close.
6. A1-D4 USB-C: glance at J2 in JLC's placement preview when ordering, then test USB on the first
   board with the new connector.
7. Web app: choose where the hosted setup page lives, how boards given away get an AI key, and how
   long-distance games connect.

## Repo map

| Folder | What's in it |
|---|---|
| `Chess Board/PCBs/product/` | The parts that get made: the 4 tiles, the link PCB and the piece PCBAs |
| `Chess Board/PCBs/test boards/` | NFC 2×2 test board and the early piece test boards |
| `Chess Board/PCBs/concepts/` | Previews and trials, never sent to a fab |
| `Chess Board/PCBs/lib/` | The project's KiCad library (symbols, footprints, STEP models) |
| `Chess Board/CAD/` | Every non-PCB 3D model (base, pieces, concepts), mirrored in Fusion |
| `Chess Board/firmware/` | ESP32-S3 product firmware and the 2×2 test board firmware |
| `Chess Board/tools/` | The generators and scripts that build the boards, base, pieces and order files |
| `Chess Board/datasheets/` | ST25R100 datasheet and NFC antenna notes |

## The base

The four PCB tiles sit in a 3D-printed, carved-wood-style base. Details: [Chess Board/CAD/Board](Chess%20Board/CAD/Board/README.md).

- **4 corner prints**, one under each tile, each 243 mm square so it fits a 256 mm printer bed.
  They have a solid floor and an octagonal post under every square to carry the tile inside its coil.
- **Held together by magnets only**, no puzzle tabs: 6 × 3 mm discs pressed into the seam faces,
  in the frame and in the floor. The link PCB at the centre clips onto all four corners and ties
  them together there.
- **Clear silicone O-rings** round the top of each post catch the LED light and spread it round the
  octagon. On the four centre posts the ring cuts straight through a slit in the post, so it never
  crosses the link PCB and the PCB can be lifted out with the rings in place.
- **Magnet columns** under the four extra magnet-target inductors on each tile (16 in all), one magnet
  each, so the tiles are pulled down at their junctions as well as at the centre.
- **Link guide:** a small fifth print that presses onto the link PCB's pin strips. Collars round
  each tile's magnet-target inductor keep a lifted tile from sliding +5V onto a signal pad. Still
  unplug USB before lifting a tile.
- A finger opening at the h8 corner to lift the first tile, and thin sound slits hidden in the fluting
  for the speaker.

| One tile left out | The 4 printed corners |
|---|---|
| ![Support posts under the tiles](Chess%20Board/CAD/Board/preview-open.png) | ![The 4 corners, pulled apart](Chess%20Board/CAD/Board/preview-pieces.png) |
| **Finger opening at h8, to lift the first tile** | **Center post with the link PCB** |
| ![Finger opening on the h8 corner](Chess%20Board/CAD/Board/preview-finger-opening.png) | ![Link PCB held by all 4 corners](Chess%20Board/CAD/Board/preview-centre-post-pcb.png) |
| **Centre O-rings through slits, clear of the link PCB** | **Link guide on the pin strips** |
| ![O-rings on the centre posts](Chess%20Board/CAD/Board/preview-ring-slits-pcb.png) | ![Link guide](Chess%20Board/CAD/Board/preview-link-guide.png) |
| **Magnet column under an extra target** | |
| ![Magnet column](Chess%20Board/CAD/Board/preview-magnet-fixture.png) | |

## Credits

This project builds on other people's open work:

- **[MiniBot](https://github.com/DDeGonge/MiniBot)** by DDeGonge (MIT licence, © 2025 DDeGonge): 34
  small robots that play chess on an 8 × 8 board. The self-moving pieces take their drive layout from it: two
  PM08-2 stepper motors back to back, with the wheels on the motor shafts. None of its code or design files
  are copied here.
- **[Roboto Mono](https://github.com/googlefonts/RobotoMono)** (SIL Open Font License): the lettering on the board.

## Say hi

This board is my try at making the electronics the art itself: the black and white tiles are the circuit, and every piece is a real power component. If you make things where the engineering and the look are the same job, or you just have a thought about the pieces, I'd love to hear it. Leave a comment in [Issues](https://github.com/Sensei82013/Chess/issues) or find me on [LinkedIn](https://www.linkedin.com/in/tobi-spitz-58b64a1b7/).
