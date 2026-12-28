# Chess

A smart chessboard that knows where every piece is. The board is four black PCB tiles that butt
together into one 448 mm board, with an NFC reader under every square, side-emitting LEDs round
every square, a speaker and an ESP32-S3. The pieces are being rebuilt to drive themselves on two
tiny motors, charged by the board. The end goal is a kit that ships to friends as a gift and sets up
with no tools.

![The tiles in the base](Chess%20Board/CAD/Board/preview-iso.png)

The full design record, with every decision and the reason for it, is
[AGENTS.md](AGENTS.md). This page is the short version.

**Jump to:** [Schematics](#schematics) · [Board renders](#the-electronics) ·
[Self-moving pieces](#self-moving-pieces) · [Base](#the-base) · [Design criteria](#design-criteria) ·
[Where things stand](#where-things-stand-2026-12-27) · [Repo map](#repo-map)

## Where it started

In my junior year of college I was taking a power electronics course, and an electrical engineer friend of mine was deeply into chess.com. That gave me the idea to make them a chessboard whose pieces were power electronics parts. It was very much an arts and crafts project: I built it in the spring and summer of 2023 and gave it to my friend in the fall 2024 semester, the next time we saw each other.

![The original 2023 board, with pieces made from capacitors, inductors and chips](docs/images/original-2023-board.webp)

Since then I've learned to 3D print, make PCBAs and use other ways of making things, and AI has made writing web apps far easier. I had the idea to rebuild the board in March 2025 and finally set the time aside in October 2026. Working at Base Power taught me how much it pays to get to a prototype fast and keep iterating: momentum keeps me in the flow state, and that's how I find where a project should end up. I keep at it because it sits right where art and engineering meet. The plan is to make the whole thing open source, and to offer fully assembled boards if enough people want one.

## How it works

- **Four tiles, one board.** Each tile is a 224 mm square, 2-layer PCB holding a 4 × 4 quadrant of
  50 mm squares (the smallest FIDE allows) plus a 24 mm label border. The tiles are named by their
  squares: A1-D4, E1-H4, A5-D8 and E5-H8.
- **Piece tracking.** Every square has a reader coil in the copper and its own ST ST25R100 NFC
  reader chip on the back, 64 in all. Each piece carries an NFC tag in its base, and the tag's factory
  ID tells the board which of the 32 pieces it is. On each tile a 74HC154 decoder and an MCP23S17
  expander pick the reader to talk to over one shared SPI bus.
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
  [web app](Chess%20Board/webapp/README.md) at `chessboard.local`, with lessons and a bot.
  It's running on Tile 1, the first master tile. Remote play between two boards is planned.

## The look

- **Board:** strictly black and white, a "Roboto techno" style: black solder mask with white
  silkscreen, Roboto Mono labels, zero-padded rank numbers (01 to 08), tick marks, corner brackets
  and a small coordinate label in every square. Silver lead-free HASL finish. The concept drawing
  is [chessboard.svg](Chess%20Board/chessboard.svg).
- **Base:** a 3D-printed, carved-wood-style plinth ([details below](#the-base)). The final base must be
  non-metal so it doesn't disturb the NFC coils.
- **Pieces:** the first design put a real power component (capacitor, toroidal choke, MOSFET, chip,
  Zener) on a 17 mm round PCB on top of a lightsaber-hilt body. It is **parked**, whole, with its
  requirements, CAD and PCBs:
  [the parked design](Chess%20Board/CAD/Concepts/Pieces%20-%20component%20style%20%28parked%29/README.md).

![The parked component-style piece PCBAs](Chess%20Board/PCBs/concepts/Piece%20PCBAs%20-%20component%20style%20%28parked%29/_lineup/lineup.png)

## Self-moving pieces

The next pieces drive themselves: two tiny stepper motors and wheels hidden in each base, charged by
the same coils that read them, with no battery to replace. The first pawn is designed and its parts are
ordered; nothing is built or measured yet. Everything about it:
[CAD/Pieces/Pawn](Chess%20Board/CAD/Pieces/Pawn/README.md), what to buy:
[ORDER.md](Chess%20Board/CAD/Pieces/Pawn/ORDER.md), firmware:
[firmware/piece](Chess%20Board/firmware/piece/README.md).

| Cutaway | Exploded |
|---|---|
| ![Pawn cutaway](Chess%20Board/CAD/Pieces/Pawn/preview-cutaway.png) | ![Pawn exploded view](Chess%20Board/CAD/Pieces/Pawn/preview-exploded.png) |
| **On the board** | **Underside** |
| ![Pawn on the board](Chess%20Board/CAD/Pieces/Pawn/preview-on-board.png) | ![Pawn underside](Chess%20Board/CAD/Pieces/Pawn/preview-underside.png) |

The drive layout follows **[MiniBot](https://github.com/DDeGonge/MiniBot)**, an open-source project by
DDeGonge: see [Credits](#credits).

## Schematics

KiCad projects are in [`Chess Board/PCBs`](Chess%20Board/PCBs/); these PDFs are exports of them.

| Board | Schematic |
|---|---|
| Tile A1-D4 (master: ESP32, USB-C, speaker) | [PDF](docs/schematics/tile-A1-D4.pdf) |
| Tile E1-H4 | [PDF](docs/schematics/tile-E1-H4.pdf) |
| Tile A5-D8 | [PDF](docs/schematics/tile-A5-D8.pdf) |
| Tile E5-H8 | [PDF](docs/schematics/tile-E5-H8.pdf) |
| One-piece board (all four tiles joined) | [PDF](docs/schematics/whole-board.pdf) |
| Link PCB (pogo pins at the centre) | [PDF](docs/schematics/link-post.pdf) |
| Piece Drive (self-moving pawn) | [PDF](docs/schematics/piece-drive.pdf) |
| Piece Coil (self-moving pawn) | [PDF](docs/schematics/piece-coil.pdf) |
| NFC 2×2 test board | [PDF](docs/schematics/nfc-test-2x2.pdf) |

JLCPCB order files (Gerbers, BOM, placement) are in each board's `fab/` folder
(the link PCB's are in `Link Post/jlcpcb/`).

## The electronics

The four tiles make up the 448 × 448 mm board. On the playing side, A5-D8 and E5-H8 sit above A1-D4 and E1-H4; the underside views are flipped left to right. These are KiCad renders, so they show the component models that exist, not a full assembly. Select an image for full resolution.

[![Playing side of the assembled four-tile chess PCB, with ranks and NFC coils](docs/renders/board-top-preview.webp)](docs/renders/board-top.webp)
*Playing side, four tiles*

[![Underside of the four-tile chess PCB, flipped left to right](docs/renders/board-bottom-preview.webp)](docs/renders/board-bottom.webp)
*Underside, four tiles*

### One-piece version

The same board joined in copper, with no pogo pads and LEDs at all four corners of every square.
Not built or tested. See [tools/merge](Chess%20Board/tools/merge/README.md).

[![One-piece board from the playing side](docs/renders/whole-board-top-preview.webp)](docs/renders/whole-board-top.webp)
*One piece, playing side*

[![One-piece board from underneath](docs/renders/whole-board-bottom-preview.webp)](docs/renders/whole-board-bottom.webp)
*One piece, underside*

### Individual tiles

Top and bottom of each tile, plus an angled view of the controller tile.

#### A5-D8 (upper left)

[![A5-D8 tile from the playing side](docs/renders/tile-a5-d8-top-preview.webp)](docs/renders/tile-a5-d8-top.webp)
*Playing side*

[![A5-D8 tile from underneath](docs/renders/tile-a5-d8-bottom-preview.webp)](docs/renders/tile-a5-d8-bottom.webp)
*Underside*

#### E5-H8 (upper right)

[![E5-H8 tile from the playing side](docs/renders/tile-e5-h8-top-preview.webp)](docs/renders/tile-e5-h8-top.webp)
*Playing side*

[![E5-H8 tile from underneath](docs/renders/tile-e5-h8-bottom-preview.webp)](docs/renders/tile-e5-h8-bottom.webp)
*Underside*

#### A1-D4 (lower left, controller)

[![A1-D4 tile from the playing side](docs/renders/tile-a1-d4-top-preview.webp)](docs/renders/tile-a1-d4-top.webp)
*Playing side*

[![A1-D4 tile from underneath](docs/renders/tile-a1-d4-bottom-preview.webp)](docs/renders/tile-a1-d4-bottom.webp)
*Underside*

[![Angled KiCad 3D view of the A1-D4 controller tile](docs/renders/tile-a1-d4-angled-preview.webp)](docs/renders/tile-a1-d4-angled.webp)
*Angled view*

#### E1-H4 (lower right)

[![E1-H4 tile from the playing side](docs/renders/tile-e1-h4-top-preview.webp)](docs/renders/tile-e1-h4-top.webp)
*Playing side*

[![E1-H4 tile from underneath](docs/renders/tile-e1-h4-bottom-preview.webp)](docs/renders/tile-e1-h4-bottom.webp)
*Underside*

### Copper and silkscreen (Gerbers)

Views of selected Gerber layers, not fabrication previews. These and the close-ups below date from
21 December, before the latest silkscreen, speaker and ground-path changes.

[![Front silkscreen and board outline without copper](docs/renders/board-gerber-front-silkscreen-preview.webp)](docs/renders/board-gerber-front-silkscreen.webp)
*Front silkscreen*

[![Assembled board copper layers, front in cyan and back in amber](docs/renders/board-gerber-copper-preview.webp)](docs/renders/board-gerber-copper.webp)
*Front and back copper*

[![Underside copper layers with cream back silkscreen](docs/renders/board-gerber-back-silkscreen-preview.webp)](docs/renders/board-gerber-back-silkscreen.webp)
*Copper with back silkscreen*

### A closer look

[![Underside Gerber close-up of the USB-C connector and rank 04 border](docs/renders/detail-usb-c-and-rank-04-preview.webp)](docs/renders/detail-usb-c-and-rank-04.webp)
*USB-C and the rank 04 border*

[![Underside Gerber close-up of the ESP32 footprint beside the A3 NFC coil](docs/renders/detail-esp32-and-a3-coil-preview.webp)](docs/renders/detail-esp32-and-a3-coil.webp)
*ESP32 footprint and the A3 NFC coil*

[![KiCad 3D close-up of the A1-D4 front rims and LED slits](docs/renders/detail-front-rims-and-slits-preview.webp)](docs/renders/detail-front-rims-and-slits.webp)
*Front rims and LED slits*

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

## Design criteria

The rules the design follows. The reasons and history are in [AGENTS.md](AGENTS.md).

### What it has to be

- A gift that travels: compact, nothing fragile loose, plug-and-play with **no tools** and nothing to
  solder or configure.
- **An affordable toy**, not a competitor to commercial smart boards. Keep cost low.
- Black and white only, "Roboto techno".
- The board always knows where each of the 32 pieces is, without spoiling the look.

### Board

| | |
|---|---|
| Layout | Standard 8 × 8; a1 dark, h1 light |
| Squares | 50 mm; playing area 400 × 400 mm |
| Board | 448 × 448 mm: four 224 mm tiles, 24 mm border, 10 mm 45° chamfer on the four outer corners only |
| Stack-up | 2 layers, 1.6 mm FR4, black solder mask, white silkscreen, lead-free HASL |
| Mounting | 16 × M4 (4.5 mm plated, 9 mm pad), in line with the labels |
| Silkscreen | White squares solid with a black inset line; black squares bare with a white inset line; two octagon rims (36 and 42 mm, 0.8 mm) in every square; nothing printed across a tile join |

### NFC and power

- One reader per square: a 4-turn, 30 mm coil on the top copper, its parts on the bottom beside it.
- **No ground pour or ground plane near a coil.** The pour is a comb: each row of coils has a slot
  out to the tile's west edge, so no copper loop ever closes round a coil. A power net with
  capacitors on both sides of a slot needs a ferrite bead where it crosses.
- Every reader capacitor must reach its chip's ground over a short path (check with
  `tools/ground_paths.py` after routing changes).
- Matching capacitors C5/C6 100 pF and C9/C10 47 pF, chosen so the readers can charge the pieces.
  With them **no reader may be driven harder than `d_res` 9** (the firmware's default limit).
  Tile 1, built before this, has 47 pF and 10 pF.
- LEDs: at most 0.5 A per tile including the readers, never all on at once.
- Unplug USB before lifting or placing a tile.

### Manufacturing

- **No vias under pads** (ground vias under a chip's ground pad are fine).
- Parts from JLCPCB's library only if JLC fits them; extra charge for a part under $5 is fine,
  up to 20 % of the board price needs a yes, more than that the part is dropped.
- Order settings: black mask, white silk, lead-free HASL, "Remove Mark", tented vias.
- Printed parts: clearances about twice the usual, reliefs under everything soldered, remove as much
  material as the structure allows. 6 × 3 mm magnets press into 5.9 mm holes.

### Pieces

- 31 mm across at most, so one can pass between two others.
- Powered by a supercapacitor, not lithium: safe to post, harmless when flat. Charged by the board.
- Board identifies it even when flat, through the tag.
- Only felt, a soft ring and silicone tyres may ever touch the board.
- One base for all 32; tops swap (nice to have).

### App

- Three modes besides two players on one board: **Long Distance Relationship** (play a friend's
  board anywhere), **Bot Lover** (play an AI that tells you its moves with light and voice) and
  **Tutoring** (short checkmate lessons).
- Commentary personalities from silent to trash talk.
- No emoji; simple 8-bit drawings.

## Where things stand (2026-12-27)

| Part | State |
|---|---|
| 4 tiles | Routed, LEDs on all four, DRC clean, order files in each `Tile <name>/fab/`. The first A1-D4 (Tile 1) is built and running; it has older values (R31 = 33 Ω, 47 pF / 10 pF). The later ground-path, silkscreen, via, speaker and capacitor changes have not been built |
| One-piece board | Designed and DRC clean, not built |
| Link PCB | Routed, DRC clean, JLC files in `Link Post/jlcpcb/` |
| NFC 2×2 test board | Built and reading tags |
| Self-moving pawn | Designed (CAD, two boards, firmware); parts ordered, nothing built or measured |
| Base | 4 corner prints and a link guide designed; not printed and test-fitted yet |
| Firmware | v1.11.0 on Tile 1: all 16 squares read; Wi-Fi, web app and voice |

**Open items** (from AGENTS.md *Active tasks*):

1. Find a stronger magnet-target part for the tiles.
2. Charging test on Tile 1: change four capacitors on one square and charge a pawn there.
3. Tile 1 bring-up, including retuning the antenna matching for the next revision.
4. Web app: where the hosted setup page lives, how boards given away get an AI key, how
   long-distance games connect.
5. Pawn v1: build and test.

## Repo map

| Folder | What's in it |
|---|---|
| `Chess Board/PCBs/product/` | The parts that get made: the 4 tiles, the link PCB and the pawn's two boards |
| `Chess Board/PCBs/test boards/` | NFC 2×2 test board and the early piece test boards |
| `Chess Board/PCBs/concepts/` | One-piece board, joined halves (quote only), previews, parked piece PCBAs |
| `Chess Board/PCBs/lib/` | The project's KiCad library (symbols, footprints, STEP models) |
| `Chess Board/CAD/` | Every non-PCB 3D model (base, pawn, parked concepts), mirrored in Fusion |
| `Chess Board/firmware/` | Board firmware (ESP32-S3), piece firmware and the 2×2 test board firmware |
| `Chess Board/webapp/` | The web app the board serves |
| `Chess Board/tools/` | The generators and scripts that build the boards, base, pieces and order files |
| `Chess Board/datasheets/` | ST25R100 datasheet and NFC antenna notes |
| `docs/` | Images, renders and schematic PDFs for this page |

## Credits

This project builds on other people's open work:

- **[MiniBot](https://github.com/DDeGonge/MiniBot)** by DDeGonge (MIT licence, © 2025 DDeGonge): 34
  small robots that play chess on an 8 × 8 board. The self-moving pieces take their drive layout from it: two
  PM08-2 stepper motors back to back, with the wheels on the motor shafts. None of its code or design files
  are copied here.
- **[Roboto Mono](https://github.com/googlefonts/RobotoMono)** (SIL Open Font License): the lettering on the board.

## Say hi

This board is my try at making the electronics the art itself: the black and white tiles are the circuit, and the pieces are being built to move on their own. If you make things where the engineering and the look are the same job, or you just have a thought about the pieces, I'd love to hear it. Leave a comment in [Issues](https://github.com/Sensei82013/Chess/issues) or find me on [LinkedIn](https://www.linkedin.com/in/tobi-spitz-58b64a1b7/).
