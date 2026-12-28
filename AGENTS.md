# Chess Board PCB: Agent Guide

This file is the source of truth for **what this project is meant to become**
and the decisions taken so far. Read it before doing any work here.

## Rule: keep this file current

Whenever the user gives new context, a preference, a constraint or a pivot
about the vision or design, **update this file in the same turn**:

- Edit the relevant section of *Vision* or *Design decisions* so it reflects
  the current intent. Don't just append a note that contradicts what's above.
- Add a dated line to the *Change log* at the bottom saying what changed and why.
- If the user reverses an earlier decision, replace it and record the reversal
  in the log. Don't leave both versions standing.
- Keep the user's own wording where it carries intent, such as "Roboto techno"
  or "black tinted fiberglass".

Implementation details (code, file paths) belong here only when they affect how
an agent should work. Don't log every small tweak, only changes to intent.

---

## Vision

- **What:** a physical chessboard made of **4 equally sized PCB tiles** that
  butt together into one standard 8×8 board. (User, 2026-11-22: back to
  tiles after briefly choosing one 448 mm board on 2026-11-21, because tiles
  pack into a smaller, sturdier box for shipping, while assembly stays plug
  and play.)
- **End goal (user, 2026-11-22): package and ship the finished board to
  friends, as a gift, for them to play with.** So design for a kit that
  travels well and that someone who isn't the designer can set up:
  - compact, sturdy packaging (board, base and the 32 pieces), nothing
    fragile left loose;
  - **plug-and-play assembly with no tools** (no screwdriver or Allen key)
    and nothing to solder or configure;
  - powered and connected simply (USB-C; Wi-Fi web app planned);
  - robust enough to survive the post and repeated setup.
- **Phase 1 (now): looks only, no electronics.** White silkscreen on black,
  which the user described as "black tinted fiberglass". In practice that means
  black solder mask over standard FR4. Fully black-core FR4 is a special order
  at a few fabs.
- **LEDs are back (user, 2026-11-28):** to show **which pieces are in danger or which piece
  to move** (playing a friend on the other side of the globe, or an AI on the same board).
  **4 LEDs per square** round the coil, glowing at different speeds or colours depending on
  the move, with brightness flowing round the coil ("a dynamic circular flow of bright to
  dim"). The light must look **diffused under the tile, not like one obvious dot**, so the
  LED is **not directly under its slot** (a diffuser film is fine). **Never all on at once**
  (no need, and too bright). **Light path (user, 2026-11-28, "pretty sold" after the mock-ups):
  dashed 0.5 mm plated slits along both octagon rims**, hidden in the black: on white squares
  inside a black rim, on dark squares just inside the white rim, **rims 0.8 mm on both colours**
  (the first wide milled slots and the bold 1.5 mm rims were rejected for their look). One LED
  per diagonal corner. Details in *LEDs*. Piece tracking is
  still the main circuitry; no copper pours or ground planes near the coils still applies.
- **Style:** strictly **black and white**, with a **"Roboto techno"** look:
  - Roboto Mono font
  - zero-padded rank numbers (01–08)
  - tick marks, corner brackets and thin frame lines
  - small coordinate labels in every square
- **Visual reference:** [chessboard.svg](Chess%20Board/chessboard.svg), the concept the
  PCBs are built from.
- **Base:** the PCBs sit on a raised base with room for electronics
  underneath. Now: **3D-printed test bases** in black PLA on a **Bambu Lab
  P1P** (256 mm cube), "4 (or more)" pieces, to test fit and play with
  aesthetics. The official base must be **non-metal** (it would disturb the
  NFC coils), "perhaps SLA as well" on a Form 4L. First style: a **"classy wooden aesthetic, carved looking"**
  version. More styles may follow.
  - Output folders are labelled by process, because the design changes when
    it's CNC-machined. The current one (carved-wood PLA) is in `CAD/Board/`.
- **Pieces:** the chess pieces are made from **power electronic components**,
  **purely for aesthetic purposes** (nothing is powered). Each piece is a
  component on a small round PCB fixed to an SLA-printed body, and the
  pieces move freely on the board. Most of these aesthetic choices are
  **subject to change**. See *Pieces* under *Design decisions*.
- **Piece tracking (next vision):** use **NFC readers, "or some form of
  wireless information transaction method"**, so the board knows where each
  individual piece (32 total) is **at all times**. It must stay
  **aesthetically pleasing to the player**. Chosen method: **per-square
  NFC**. See *Piece tracking* under *Design decisions*.
- **Web app (user, 2026-12-22):** onboarding that sets up Wi-Fi, a skippable
  tutorial, three game modes, **Long Distance Relationship** (play a friend's board
  anywhere in the world), **Bot Lover** (play Claude Sonnet, which tells you its
  moves with LEDs and voice) and **Tutoring** (Duolingo-style checkmate lessons), and
  commentary personalities from kind to unhinged. See *Web app*.

## Design decisions

### Board

| Item | Decision |
|---|---|
| Layout | Standard 8×8; a1 is dark, h1 is light (a8 light) |
| Square size | **50 mm**, the smallest FIDE allows. FIDE C.02 (in force from 1 Mar 2026) says squares "should measure between 5 and 6 centimetres per side". Was 55 mm until the user found the board "too big". US Chess is commonly quoted as 2–2.5 in (50.8–63.5 mm), so 50 mm is 0.8 mm under its low end |
| Regulation fit (FYI, not a goal) | Size meets FIDE. FIDE also wants a matte, non-reflective finish and "non-aggressive, natural colours"; a black/white PCB isn't that, which is fine for a showpiece. For pieces, FIDE gives a king of 95 mm with base 40–50% of height, and "four pawns must fit comfortably on a single square" |
| Playing area | 400 × 400 mm |
| Split | 4 tiles, each a 4×4 quadrant plus its share of the label border on its 2 outer edges (user, 2026-11-22: back to tiles; the single 448 mm board of 2026-11-21 is dropped) |
| Border | **24 mm** on the outer edges (was 44 mm, mostly empty) |
| Tile size | **224 × 224 mm**, all four identical in size; assembled board is **448 × 448 mm**, the smallest that keeps FIDE squares and the border |
| Corners | **10 mm 45° chamfer on the assembled board's 4 outer corners only** (1 per tile). Corners where tiles meet stay square so the tiles butt together with no gaps or notches |
| Border notches (user, 2026-11-24; reshaped and centred 2026-11-28) | **7 cut-outs in the outer border, 45° walls, 44 mm wide at the edge and 5.3 mm deep** (the shape the user gave A1-D4's S notch), **centred between the labels** (user, 2026-11-28: "cut out to letter G distance should be the same as cutout to letter F distance"): N edge at x 124 and 324, E edge at y 124 and 324, S edge at x 124 and 324, W edge at y 124 (board mm), i.e. on the b/c and f/g file boundaries and the 7/6 and 3/2 rank boundaries, halfway between the mounting holes. Positions and sizes in `tools/board_notches.json` (border only, no square touched). **None on A1-D4's west edge** (ESP32, USB-C, speaker). A1-D4's S notch was moved by the user, who rerouted the bus round it; the other three tiles got the same bus rework by copying A1-D4 (see *Tiles finished*), so their N/S notches fit; the E/W notches clear all copper. The base is **not** changed yet (user: wait to see the PCB works first); its pocket and ledge still follow the plain 448 mm outline |
| Tile files | 4 separate boards (their silkscreen differs): A5-D8 (NW), E5-H8 (NE), A1-D4 (SW), E1-H4 (SE) |
| Stackup | 2 layers, 1.6 mm FR4, **black solder mask, white silkscreen**, **silver finish: lead-free HASL** (user, 2026-11-24: "gold to silver plating"; set as the stackup's copper finish on the 4 tiles and the overview so renders show silver pads, not gold; ENIG is not used) |

### Silkscreen (front)

- **White squares:** solid white silkscreen. A thin outline set slightly inward
  (4 mm inset, 0.8 mm wide) and the square's label are left unprinted, so they
  show black.
- **Black squares:** bare black mask with a **white** inset outline and white
  label. The user's rule: the inner outline is always the *opposite* colour of
  its square.
- **Coil octagons** (user, 2026-11-24): two octagon rims in every square,
  centred, mimicking the coil keep-out planes: **36 mm** across the flats (the
  B.Cu keep-out) and **42 mm** (the F.Cu one, column A), 0.4 mm lines, flats
  N/S/E/W; **0.8 mm on tiles with LED slits** (`tile_netlist.RIM_W`, user 2026-11-28: white rims
  on black as wide as the black rims on white; A1-D4 so far). Black rims on white squares, white on
  black (the inset-ring rule). Kept 1 mm off the square label. Slits are not drawn. Generator:
  `make_boards.py` (`OCT_APO`, `octagon_rim`). **For the user's routed tiles
  run `run_make_boards.ps1 -SilkOnly`**: it backs each tile up
  (`*.before-octsilk-*.kicad_pcb`), deletes only the board-level F.Silkscreen
  drawings and redraws them; copper and footprints are untouched. KiCad must
  not have the tile open. **The outline notches** are applied to the routed
  tiles the same way by `run_make_boards.ps1 -Notches` (moves the Edge.Cuts
  segments, backup `*.before-notches-*.kicad_pcb`, refills the pours); after
  changing `board_notches.json` rerun `plan_notches.py` only if the copper
  moved, then `-Notches`.
- **Square labels** (`a1` … `h8`) sit in the top-left of every square (4.3 mm cap height). They were moved and
  shrunk for the LED slots on 2026-11-28 and put back the same day when the slots went. `slot_cuts` in
  `make_boards.py` only cuts the silk while `tile_netlist.LED_SLOTS` is True (now False).
- **Border:**
  - letters A–H top and bottom, numbers 01–08 left and right (Roboto Mono Medium)
  - heavy frame around the playing area plus a thin outer frame
  - tick marks at every square boundary
  - L-shaped corner brackets
- **Tile joins:** nothing is printed across a join. Silkscreen stops 0.3 mm
  from every board edge.
- The SVG's footer line (`CHESSBOARD // 8×8 // 64 SQ`) is **not** on the PCBs
  because there's no room.

### Silkscreen (back)

- **Tile ID in the border** (user, 2026-12-05: "distribute the bottom silk screen tile label on the edges
  of the board rather than inside"; until then two lines turned 90° in the a/b or g/h street): five pieces,
  `CHESS BOARD`, `TILE <name>`, `224 x 224 MM`, `SQ 50 MM`, `REV A`, 3.5 mm cap height, along the tile's
  two outer edges, each centred in a gap between the outer corner, a hole, a part and the tile join.
  Rank-side edge (N/S), in the label row (9.5 mm in, in line with the front's A–H and the mounting holes):
  CHESS BOARD in the corner gap, TILE in the join gap. File-side edge (E/W), **17.5 mm in** (user,
  2026-12-05: "move the text inward a bit ... only the ones too close to the edge", marked at ~17.4 mm on
  the file edge; "they can land on tracks a bit", so they run over the +5V on the east-edge tiles but stay
  ≥ 3.4 mm from every bottom pad, courtyard and via): 224 x 224 MM in the corner gap, SQ 50 MM between the
  corner-side hole and the notch, REV A between the join-side hole and the join (s 201.25, like TILE).
  Positions are measured from each tile's outer corner, so the layout
  mirrors about the board's middle lines. **A1-D4** differs (ESP32, USB-C and speaker on its west edge):
  SQ 50 MM on the south edge, centred between the two south holes (s 124, over the notch; user, 2026-12-05: "center this between the mounting holes"), REV A on the west edge below the
  ESP32 (s 89.4, also 17.5 mm in). Vertical pieces read top to bottom from below; on the west-edge tiles
  the pour slot lines run out under them (as they did at 9.5 mm). Generator:
  `tile_id_pieces` in `make_boards.py`; `run_make_boards.ps1 -SilkOnly` redraws it with the front silk (its
  strip pass removes every board-level back-silk drawing in the border and the old street ID; the coil
  names stay).
- **Square names inside the coils** (user, 2026-11-26: "small and subtle"):
  `a1` … `h8` in lowercase, Roboto Mono Regular, 2 mm cap height, in the middle
  of each coil on the tiles' bottom, upright with rank 8 at the top. Generator:
  `coil_labels` in `make_boards.py`; on the user's routed tiles
  `run_make_boards.ps1 -CoilLabels` only adds them (backup
  `*.before-coillabels-*.kicad_pcb`; skips a tile that already has them).

### Mounting holes

- **16 total:** 2 on each *outer* edge of each tile. The edges where tiles join
  have no border space.
- **M4:** 4.5 mm plated hole with a **9 mm round pad** on both sides. Pad "1"
  can later be tied to GND, but not through a ground plane or pour near the
  NFC coils (see *Piece tracking*). An 8 mm M4 pan head sits
  entirely on the pad.
- **Placement:** in line with the letter/number rows, halfway between labels
  (A·B, C·D, E·F, G·H and 01·02, 03·04, 05·06, 07·08), a regular 100 mm pitch
  all round.
- **Constraint from the user:** don't enlarge the board's outer size for the
  holes. Fit them between the existing silkscreen.

### Base (3D-printed test version)

| Item | Decision |
|---|---|
| Purpose | Test fit and aesthetics. Not the final base (that's non-metal, probably Form 4L SLA) |
| Printer / material | Bambu Lab P1P, black PLA; every piece ≤ 256 mm cube, printed upright with no supports (overhangs ≤ ~45°) |
| Variant 1 | `carved-wood`: classic cabinet plinth with bracket feet, base ovolo and cove, fluted frieze in sunken panels, lozenge at each side centre, flute on each chamfered corner, ogee-moulded cap with roundover and a scribed rim line |
| Footprint | 486 × 486 × 56 mm. The PCBs drop into a pocket (0.5 mm clearance, chamfered like the board) and rest at Z 52 |
| Support | 8.5 mm ledge all round and a Ø16 pilaster under each of the 16 M4 holes. **No interior ribs or bridges** (user, 2026-11-15: they aren't necessary and would get in the way of electronic components). A solid floor and an octagonal post under every square (below) |
| M4 inserts | ruthex M4 × 8.1 (smallest OD 5.5). **User's rule: hole = smallest OD + 0.25 mm** → Ø5.75, 9.5 mm deep (L + 1.4) so the insert can be melted in. 5.1 mm wall around it |
| Electronics space | The whole interior above the 8 mm floor, 44 mm under the PCBs, between the square posts |
| Split (4 pieces) | **4 corners, nothing else to print** (user, 2026-12-19: "combine the center (5th) piece into the other parts so theres only 4 prints to be made"; was 4 corners + a centre piece). **One corner (quadrant) per tile** (user, 2026-11-15). The seams are through the middle of each frame side (the lozenge is split in half) and across the floor. No seam lands on a mounting hole. All 4 quadrants are 243 mm (253.8 while they had tabs). The old 5-piece version (STEP, generators, README) is parked in `CAD/Concepts/Base 5-piece (old)/` |
| Joinery | **Magnets only, no puzzle tabs** (user, 2026-12-21: "remove the puzzle piece connections, make them stick by using magnets instead"; the jigsaw tabs of 2026-11-15 are gone). 2 pairs per frame seam (Z 14 and 36) and 2 pairs per half floor seam (50 and 150 mm from the board centre, centred in the 8 mm floor). Away from the frame the corners stand 0.2 mm back from each seam, so the frame faces touch. The link post PCB on the 4 centre-post quarters ties the corners at the middle. Every quadrant prints upright |
| Solid floor and centre post | **Flat solid floor, 8 mm thick, flat on the table** (user, 2026-12-19: "make the bases solid on the ground for now (dont optimize for least material use, give them a flat-filled floor)"). It replaces the floor beams, the rails and the open bottoms of the square posts; the beams' R 16 concave fillet now runs up all the walls (`floor()` in `tools/make_base.py`). **The centre post for the link post PCB is split into quarters, one per corner** (`tools/link_post_fixture.py`): a whole post on one corner would make that corner 259 mm, over the 256 mm bed. Each quarter has its own hook, pin and magnet pocket (4 hooks, 5 mm wide, 1–6 mm either side of the W/E seam; were 2 on the centre line), so the snapped-in PCB also ties the corners together. The column is solid. Heights, magnets and solder reliefs are unchanged |
| Square posts and O-rings (user, 2026-11-29) | "Octagonal beams that will support the tiles right inside the coils", with "transparent silicone O-rings around these supports" near the LEDs so their light looks diffused round the octagon. **One octagonal post per square (64)**, printed with its base corner (`square_posts()` in `tools/make_base.py`), flats N/S/E/W like the silkscreen octagons, standing on the table: an **open octagonal tube** (apothem 11.5–14 mm, 2.5 mm wall) inside the coil (coil copper 11.8–15 mm); near the top a **45° flare to a shelf** at Z 50.1 (out to 17.25 mm) and a **seat wall** (16.25 mm) that the O-ring wraps. The seat wall runs **up to the tile (Z 52), as tall as the ring**, so the stretched ring hugs it and can't roll off; the post's top face (11.5–16.25 mm) carries the tile, and each ring stands 0.1 mm proud of it (5 % squeeze), so it always presses on the board (user, 2026-12-01: plastic may touch the board, "just want those o-rings as close as possible to the board"). **O-ring: clear silicone, 2 mm section, ~33 × 2 mm ID** (32 × 2 grips tighter; 64 needed, not sourced yet): it spans 16.25–18.25 mm at Z 50.1–52.1, so its top presses lightly on the tile **right under the inner rim's slits** (17.75–18.25) and its side faces the LEDs' lenses (21.5 mm, Z 50–52). Clear under every coil out to 18.4 mm (the reader cells' 0402s on the N/S sides; LEDs and their caps from ~19.5 mm on the diagonals), measured from all four tiles' STEPs; every part near a post gets the usual 2× pocket, which notches the shelf's outer edge under the N/S 0402s (the ring spans the notches). The posts stand on the solid floor. The four centre squares' posts (d4, e4, d5, e5) have their inner corner trimmed above Z 28, 1 mm clear of the link post PCB and its hooks, so the PCB drops in; **their rings take a short cut through a 2.4 mm slit across that corner** (user, 2026-12-21: so a ring never crosses over the PCB and traps it; `ring_slit()`, 1.6 mm clear of the PCB), so they need **31 × 2 mm rings** (path 108.5 mm, 4.7 % stretch). NFC: PLA sits on the coil (dielectric only, the same on every square); the A1-D4 diagonal LEDs and the J3 corner are as before |
| Link guide (user, 2026-12-20) | "Some form of guide in the center region such that the user can lift the PCBA without risk to shorting a 5V rail to the SPI ... restrict the motion of the pads near the pogo pins". **`link_guide`, a small 5th print** (23.6 × 28.4 × 4 mm, `tools/make_link_guide.py`; it can't be part of the corners, the link post PCB lies in between) pressed onto the 8 pogo housings with crush ribs. Four collars round the tiles' L1 (5.0 × 4.8 mm, 0.3 mm play per side, top Z 51.85) hold each tile sideways while the pins touch (they let go after 1.0 mm of lift), a pivot at the exact centre (Z 51.95) makes a lifted tile hinge there so the pins let go early, and the holes narrow over the post's magnets so none can leave with a tile. **L1's body size is now a fit**: a replacement magnet target needs `L1` in that script changed (and must hang ~2 mm). Simulated: no +5V short below 9.4° of tilt (~53 mm at the outer corner), 6.3° (~35 mm) with the thinner Bourns L1; steeper *and* shoved sideways can still short, so the unplug rule stays. Not printed |
| Finger opening (user, 2026-12-19) | "A tab on one of the bases (not all 4) such that a human can stick a finger through and lift a PCBA, once one is lifted the others are easy", "located considering a geometrical aesthetic": **one opening, centred on the NE corner's chamfer** (tile E5-H8, square h8), on the board's diagonal, through the rim and ledge, open at the top. 24 mm wide with 45° walls, its floor (Z 34.5, 17.5 mm under the tile) as wide as the PCB's chamfer; the corner's carved flute runs up into it. No bottom parts within ~35 mm. E5-H8 lifted by that corner also loses +5V before the ground next to it. `finger_opening()` in `tools/make_base.py` |
| Link PCB finger slits (user, 2026-12-19: "finger slits on this one too, one on each side") | One under the link post PCB's north edge and one under its south edge: 14 mm wide, 5 mm in under the PCB, 45° floor. The west and east edges carry the hooks. The hooks' lips now slope 40° underneath (0.55 mm over the edge, was flat and 0.75), so a straight pull opens all 4; est. ~20 N, not tested. The gap between the neighbouring square posts is 15.5 mm, tight for a thick finger |
| Sound slits (user, 2026-12-18) | "Cut holes in the side of the frame where theres already some ribbing ... to let sound out easier, don't make them obvious just slits like on the board": a **1.2 × 7.6 mm vertical slit with round ends at the bottom of every frieze flute**, 14 per panel, 112 in all, the same on all four sides. The wall is 17.5 mm thick there, so behind a 3 mm skin each slit opens into a hidden 4.5 mm wide channel (Z 25.5–36.3, 45° gable roof, no supports) to the inside; the 2 flutes in front of each pilaster reach their neighbours' channels through a gallery in the wall, so pilasters and inserts are untouched. `sound_slits()` in `tools/make_base.py` |
| PCBA clearances (user, 2026-11-28) | Cut from each tile's exported STEP (`PCBs/product/Tile <name>/Tile <name>.step`, tile-local; **all four exported 2026-12-18**, with the LEDs, L2–L5 and the new USB-C, with `kicad-cli pcb export step --subst-models --user-origin 20x244mm`): every bottom-side part that reaches the ledge, a pilaster or a square post gets a pocket (bbox + 1.5 mm, 2 mm deeper: **clearances 2× over tolerance**, user: "super duper clear, no need to keep it tight"). A1-D4: the ESP32-S3 module and the U11 regulator and its caps (west ledge); U2 and the speaker need none. J2 and LS1 now have 3D models in the export, so `PCBA_EXTRA` is empty. **USB-C opening** 12.85 × 7.0 mm (r 1), a **snug fit** round the 12.35 × 6.5 mm max Type-C overmold (0.25 mm per side; user, 2026-11-28: the one exception to the 2× clearances), through the west wall at y 207.8, centred on J2's axis (Z 50.4); the user moved J2 so its mouth is flush with the board edge. Re-export the STEPs and rerun `run_make_base.ps1` whenever a tile's bottom side changes |
| Printed-part rules (user, 2026-11-28) | **Clearances generous, ~2× the usual tolerance**; **solder reliefs under every soldered part a printed part touches, and remove as much material as the structure allows** (open-bottom hollows with 45° roofs, deep pockets). The first FDM print of the post hooks worked with no supports. Magnet holes: Ø5.9 press fit in the base; the post's vertical pockets are Ø6.0 (5.9 was too tight) |
| Magnets | DIYMAG 6 × 3 mm disc (Amazon B07KZQGWNN), **72 in all**: 16 in the frame seams and 32 in the floor seams (press fit, **user's rule: hole 0.1 mm under the stated diameter, no glue** → Ø5.9, 3.2 mm deep), 8 in the centre post and **16 in the magnet fixtures under L2–L5** (user, 2026-12-21: one solid Ø12 column per target, top face Z 49.8, **one** magnet in a Ø6.0 pocket 3.1 mm deep so a second can't fit; `mag_fixtures()` in `tools/make_base.py`). Vertical pockets are Ø6.0 (5.9 was too tight): glue those |

### Pieces

Aesthetic only. The user calls every choice here an idea that is **subject to
change**, so treat it as a direction, not a spec.

| Piece | Component idea | White | Black |
|---|---|---|---|
| Rook | Big electrolytic capacitor: the **Rubycon 16PX10000MEFC16X31.5** (10,000 µF, 16 V, 16 × 31.5 mm) on the rook's PCBA since 2026-12-06 (see *Piece PCBAs*) | Golden or silver: bare can with the sleeve cut off by hand, or a sleeve in the lighter colour that matches the other white pieces | Not stated yet |
| Knight | **Würth 7447070** (WE-FI, 100 µH, 6 A; user, 2026-12-01), designed for its **largest case** per the datasheet: OD 25 ± 2 → **27 mm**, **11.5 mm max** thick, 1.0 mm min standoff, 8.0 mm lead pitch, so **28 mm** above its PCB. **Kept (user, 2026-12-02): the knight is built for this maximum, 60 mm tall overall**. **Open (found 2026-12-21):** the knight's PCBA (2026-12-06, *Piece PCBAs*) carries the **7447075** (860 µH, 14 mm lead pitch, ~25 mm Ø × 16 mm), not the 7447070 the body is drawn for. Ask the user which part the knight is, then align the other | Orange | Red |
| Bishop | **Infineon IRFP260N** (TO-247-3; user, 2026-12-01) with the **Würth WE-HTO 40902100191909** heatsink (user, 2026-12-01), a 19 × 19 × 9.7 mm U-channel turned **to face inwards**: its slotted flanges point back over the MOSFET body (16.65 mm between them round the 15.9 mm TO-247), plate on the tab, M3 hole near the top; top stays 25.3 mm above the PCB. The three candidates were shown side by side in `CAD/Concepts/Bishop heatsinks/` (`preview-heatsinks.png`, one STEP per option, `tools/make_bishop_heatsinks.py`): Würth WE-HTO 40902100191909 (19 × 19 × 9.7, M3 screw, keeps the MOSFET's 25.3 mm top), Würth WE-HTO 40901100243007 curved (29.8 × 24.6 × 7, M3 screw, needs the MOSFET 2.5 mm higher, top 27.8), Aavid/Boyd Max Clip M47098B011000G (24.9 × 19.4 × 31.5, clip; **no maker model exists**, so it's an approximate model from the datasheet). MOSFET model: KiCad's own `TO-247-3_Vertical.step` (no download). The TO-247's leads didn't fit the old 12.7 mm piece PCB (13.4 mm span on KiCad's pads); **settled 2026-12-06** by the 17 mm piece PCBs and the middle pad moved 4.9 mm out (see *Piece PCBAs*) | Not stated yet | Not stated yet |
| Queen | IC such as an STM32, bare: the **STM32G070RBT6** (LQFP-64) since 2026-12-06 | Not stated yet | Not stated yet |
| King | IC such as an STM32, with a heatsink: the **STM32G070RBT6** (LQFP-64) with a 9 × 9 finned heatsink since 2026-12-06 | Not stated yet | Not stated yet |
| Pawn | **Standing axial Zener diode, the 1N5349B for both colours (user, 2026-12-06, reversing the same day's BZX85C-white / 1N5349B-black split)**: 5 W, black body, grey band; see *Piece PCBAs* | 1N5349B | 1N5349B |

- **Construction:** component → mounted on a **small circular PCB** → fixed
  to an **SLA-printed mount** that forms the body of the piece, with a
  **brass ballast slug** low in the foot for weight (see *Brass ballast*
  under *Piece NFC tag*). The pieces are free to move on the
  board. Mount height isn't decided. A piece must fit within a 50 mm square.
- **Piece PCB:** a **17 mm circle** (user, 2026-12-06: "increase the pcb
  diameter such that all the pieces fit with their respective footprint";
  this replaced the earlier 1/2 in, 12.7 mm limit). The component can
  overhang it; its pads can't. 1.6 mm FR4, black mask, white silkscreen
  (same stackup as the tiles). The piece test boards in
  `PCBs/test boards/piece boards/` are still 12.7 mm, and the printed
  bodies' PCB seat is still sized for 13 mm. See *Piece PCBAs*.
- **Sourcing:** a DigiKey list called **"Chess"**, in the user's account:
  <https://www.digikey.com/en/mylists/list/IDEVIURCVW>. Its job is to find
  parts that suit the board by looking at product **images**, **specs and
  filters**, and the **.stp (STEP) models**, which show size and appearance.
  - Agents read the list through Claude in Chrome, which uses the user's
    sign-in. A Cloudflare check appears briefly and clears on its own.
  - Ask the user before downloading any STEP file.
  - Save STEP files and any 3D modelling reference in
    `Chess Board/PCBs/lib/inbox/`, named `<mfr part>.stp`.
  - STEP links are on each part's DigiKey models page,
    `digikey.com/en/models/<product id>`.
    - Manufacturer-provided files link straight to the maker's site.
    - Würth's server answers scripted downloads with a bot check, so download
      Würth files through Chrome. Their working link format is
      `we-online.de/katalog/download/<pn>%20(rev1).stp`.
    - Some parts only have Ultra Librarian models. Downloading those means
      clicking DigiKey's button, which agrees to DigiKey's model download
      agreement. The user approved this on 2026-11-14 for the Eaton and
      Rubycon parts; ask again for new parts.
    - In Ultra Librarian, choose **STEP + KiCad v6+**. The zip holds the STEP
      file, a `.kicad_sym` and a `footprints.pretty/` folder. If the viewer
      stays grey, reload the page.
    - For Würth parts the same chooser offers "KiCad by CADENAS" instead. It
      downloads the whole series library (WE-FI: ~34 MB, all parts).
      - Copy only the parts needed.
      - Split symbols out of the series `.kicad_sym` with a parser that
        respects S-expression nesting, not a line-based cut.
  - Save KiCad symbols and footprints for piece parts in
    the same inbox, `Chess Board/PCBs/lib/inbox/`:
    - symbols as `<mfr part>.kicad_sym`
    - footprints in `PCBs/lib/inbox/footprints.pretty/`
    - Ultra Librarian writes `/` in some names as `&slash;`, which KiCad
      rejects. Remove the `/` (e.g. `CAP_PK/PZ_…` → `CAP_PKPZ_…`).
    - Board footprints stay in `PCBs/lib/ChessBoard.pretty`.
    - Loading DigiKey pages quickly brings back the Cloudflare check. Wait a
      few seconds between pages.
### Piece bodies (started 2026-11-19)

First pass, for the user to choose a direction. Generated by
`tools/make_piece_bodies.py` (FreeCAD) + `tools/render_piece_bodies.py`, run
with `tools/run_make_piece_bodies.ps1`; inputs in `tools/piece_bodies.json`.
Output and details: `CAD/Pieces/README.md` (see *CAD files and Fusion*).

- **3 styles** (user): `tech`, `classic-wood` ("wodden classy"),
  `organic`. **3 heights** (user): short / standard / tall = FIDE −10% / 0 /
  +10%, measured foot to top of the component.
- **Black differs slightly from white** (user). tech: 16 fins instead of 8 and
  a double scribed line. wood: a second collar bead and a plinth line.
  organic: the twist turns the other way.
- **3D printed** (user): designed for SLA, but kept at ≤45° overhangs so they
  also print upright on FDM. Each body has a PCB seat, a lead well, an NFC
  tag pocket under the foot, a ballast well and a vent. The ballast well is
  now for a brass slug and must follow the *Brass ballast* rules (ferrite
  tag, 2–3 mm plastic floor between tag pocket and slug); the generated
  bodies haven't been checked against them yet.
- **User picked `tech`** (2026-11-19) and asked for more texture and features,
  keeping heights to the regulations. The other two styles are parked.
  Tech now has engraved letter, number, brackets and traces on the foot,
  plinth ticks, segmented fins, a QFP lead band and a pin-1 dot. Foot is
  clamped to 40–50% of each piece's actual height (FIDE 6.3.3) at every
  height config; height order and ±10% hold in all three.
- **Style `saber`** (user, 2026-11-19): "less symmetric", "a few 45°
  angles sprinkled in", no sharp edges ("I do not like the sharp edges"),
  lightsabers as inspiration. Then: **no switches** (no activation box,
  button or clamp lever), a **wider body** so it doesn't look skinny next to
  the foot (now ~78% of the foot radius), and **a different hilt for every
  piece** so the user can pick the best ones and iterate. Shared: FIDE foot
  flange with letter/number, 45° cone into the body, every profile corner
  filleted, black = mirror image + foot groove. Current structure (v3, after
  the guidance below), bottom to top: FIDE foot with letter/number → 45° cone
  (king/queen: stepped 45° pommel) → grip with vertical flutes or raised
  ribs → 45° step out to a wide **shroud** → big **45° scoop** cut into the
  shroud on one side → a smaller **inner cylinder** rising out of the shroud
  (open slot between them) that holds the PCB. Per piece: king = 16 flutes,
  **conical tip into a crown**; queen = 8 wide flutes, **conical tip into a
  crown**; bishop = 12 flutes **all round** (user), deepest scoop; knight = **real rubber O-rings** in grooves round a **straight** brass grip (user; first raised rings in the body, then on 2026-11-21 separate O-rings),
  front-right scoop; rook = **completely cylindrical** (user: no 45° cone,
  step or scoop; straight fluted shroud off the foot, flat top, inner
  cylinder; only ~21 mm tall); pawn = 6 flutes round the back, front-left
  scoop. **Crowns (user, "a crown of sorts with the chip on top"; 2026-11-20: "make
  it look like an actual crown", from a photo of an arched royal crown, "less
  objects in the pattern", "more exaggerated arches", "use the negative
  space"):** a real crown, symmetric (replaces the asymmetric points-and-lobes
  rim). **Two printed parts:** the body ends in a plain circlet band round the
  PCB; a separate **crown cap** (`<piece>-<colour>-crown.step`) is glued
  onto the band **after the PCB is fitted**, because the arches close over the
  top. The cap is a ring with a locating lip that drops inside the band, **two
  thin arches crossing over the chip** (flaring out past the band and dipping
  to the centre, open space between them; the user likes this "thin arches"
  concept), 4 slim 45°-pointed fins on the ring between the arch feet, and a
  finial. **No crosses** (user, 2026-11-21); fleurs were also dropped for a
  **futuristic** look (the user offered a floral shape as an alternative).
  King: needle spike with a halo ring on 4 spokes. Queen: orb with a tilted
  Saturn-style ring. The chip (queen) or heatsink (king) sits
  inside like the velvet cap; the queen's PCB stands on a post so the chip
  shows above the ring. The crown is now the top of the piece, so the body is
  shorter to keep the FIDE height (standard king body 70 mm, queen 71 mm).
  Clears a 12 × 12 mm QFP or heatsink. The cap's arches dip downward and
  need supports (SLA); it breaks the ≤45° FDM rule.  `tech` is kept for comparison.
  **Crowns removed (user, 2026-11-24): "remove the crowns entirely, we'll need
  to redesign completely".** The old crown caps are parked in
  `CAD/Concepts/Crowns (old)/` (and in Fusion under the same folder, history
  kept); the crown code stays in the generator behind `SABER_CROWNS = False`
  for the redesign. **King and queen now have a slim top** (user: top "2x
  smaller in diameter", "thinner at the top than bottom"): the grip tapers
  from the pommel (concave, flutes on its wide lower part only) to a smooth
  neck **half the old shroud's width** (~17 mm Ø; the 13 mm PCB seat keeps a
  ≥ 1.6 mm wall), which runs straight up to the PCB seat as the printed top.
  The printed top **overhangs the metal** (user, 2026-11-24: "a little wider
  than the top of the metal ... like the inverse of the knight's top
  chamfer"): a flat lip right at the seam, 1.5 mm proud of the neck, a 2 mm
  band, then a 45° chamfer back in to the neck (`LIP_OUT`, `LIP_BAND`). The
  seam corner is kept sharp so the 316L part is unchanged.
  Heights are back to foot + body + PCB + component (FIDE). Side effects: the
  316L middle is longer (standard king ~54 mm, ~117 g of steel; queen ~55 mm,
  ~101 g), and king and queen bodies now look alike, so FIDE 6.2.3 (king top
  clearly different from queen) rests on the components until the crowns
  return.
  **King: turned metal emitter** (user, 2026-12-06: "a brass piece that looks like the emitter of
  Luke Skywalker's lightsaber in Return of the Jedi"; then, from a photo of the hilt, "less curvy and
  more dramatic on the cylinder diameter differences"; `SABER_EMITTER`). The king's whole metal middle
  (`K-Middle`, one turned part, no new part or setup) is now **straight cylinders with abrupt steps**,
  no curved taper, bottom to top:
  3 fins (Ø30.2, 4.5 mm thick, grooves 3.2 mm deep) on the pommel, a long narrow Ø16 stem, a Ø25 collar
  disc (4.5 mm thick, same as the fins), a long Ø15 neck (8 mm), a 45° step out to a Ø24 cup, a step to
  Ø27, a step to the Ø29 rim ring (one groove, chamfered rim; user, 2026-12-06: top diameters wider,
  longer neck, thicker collar and fins). The printed top (`K-Top-<Colour>`) is only the inner
  cylinder that holds the PCB: it plugs into the cup and stands 1.5 mm above the rim.
  Same FIDE height; standard king metal 13.4–80.9 mm, ~179 g brass; plug wall 1.6 mm.
  Brass on white, 316L on black. The queen keeps the slim top, so the tops differ (FIDE 6.2.3).
  Picture: `CAD/Pieces/King/preview-emitter.png`.
- **User's design guidance for `saber` (2026-11-19), keep applying it:**
  - References: **Saberproject's Lightsaber Database** and **The Saber
    Museum** (online), for how real hilts are built.
  - **Avoid** stacks of many skinny O-ring-like grooves (like the first white
    king).
  - **More and bigger 45° angles**, like the chamfer on the first white
    bishop: e.g. "a smaller diameter cylinder coming out of a larger diameter
    one where the larger is like an emitter with a 45° cut".
  - The user liked the **vertical ribbing/cutting** on the first white
    knight (vertical flutes); use more of it.
  - **Ribbing is only ever cut in, never raised** (user, 2026-11-19). The
    knight's O-rings stand proud, but they are separate rubber O-rings
    sitting in grooves, not part of the body (user, 2026-11-21).
- **Curvy, waisted grips** (user, 2026-11-21: "curvy and dynamic in
  width", thinner in the middle; **bishop and above only**, more drastic on
  king and queen): the grip narrows smoothly to a waist and back, and its
  flutes follow the curve. Waist as a share of the grip radius:
  king 62 %, queen 66 %, bishop 84 %. **The knight's grip is a straight
  cylinder** (user, 2026-11-21, white and black), so its O-rings are all
  the same size. Rook and pawn stay straight too. The wall round the brass pocket stays ≥ ~2 mm
  after the flute depth.
- **Letter and number engraved under the foot, not on its side** (user,
  2026-11-22: "engrave at the bottom wherever you see a flat face"). On the
  recess ceiling where the floor disc sits (every piece; hidden once
  assembled, so it works as an assembly mark) and on the flat ring under the
  foot round the tag recess where it's at least 3.5 mm wide (king and
  queen: visible when the piece is lifted). 0.3 mm deep, mirrored so it reads
  right from below. The side of the foot is now plain.
- **Clean CAD geometry** (user, 2026-11-22: chains of chamfers are
  "taxing in the CAD softwares"). Round shapes are made with a **revolve**
  and real **fillets** (true arcs, one toroidal face each), never many
  short chamfers or straight segments approximating a curve. A waisted grip
  is one spline in the revolve profile; the middle cup's bore steps are whole
  millimetres; collinear profile points are dropped. Generator:
  `round_profile` → `revolve_items` in `tools/make_piece_bodies.py`.
- **Body designs swapped (user, 2026-11-30):** the **bishop** (MOSFET + heatsink) now
  uses the **rook's** cylindrical body, the **knight** (inductor) the **bishop's** curvy
  waisted body with the deep scoop, and the **rook** (capacitor) the **knight's** straight
  O-ring body. Each piece keeps its own FIDE height, foot, letter and component ("don't
  change the heights just yet"); only the body design moved. So the descriptions above
  ("rook = completely cylindrical", "bishop = waisted, deepest scoop", "knight = O-rings")
  now describe the designs, which sit on bishop, knight and rook respectively.
  Generator: `SABER_DESIGN` in `tools/make_piece_bodies.py`.
  **Older look on those three (user, 2026-11-30):** bishop, knight and rook are built
  in the earlier lightsaber style (19–21 Nov): wide emitter shroud and full-width grip,
  without the 24 Nov slim tops, tapers and taller printed bottoms (`SABER_OLD_LOOK`).
  **The bishop's printed bottom covers more of its metal** (user, 2026-12-01: "make the brass base for the bishop shorter so more plastic is visible"): its bottom/middle seam rises by 35 % of the metal's length (`SABER_OLD_LOOK_RISE`), which also lifts the metal clear of the tag.
  **Bishop sleeve (user, 2026-12-02):** the bishop's metal body is **thinner** (Ø22, was Ø26; its printed inner cylinder r 8 and plug r 8.8 to match), and its printed bottom stays Ø26 and **rises round the metal for half the metal's height as a sleeve** (0.2 mm clearance, 1.8 mm wall) with **10 window slits** (2.6 mm wide, rounded ends; user, 2026-12-02: taller, from 1 mm above the seam to 3.5 mm under the sleeve's top) that show the metal. For the taller slits the metal starts lower (printed bottom 15 % of the metal span, standard ~10 mm up) while the sleeve's top stays where half the metal was with the 35 % rise, like the rook's printed bottom surrounding its metal (`SABER_SLEEVE`, built in `finish_saber`). The metal slides down into the sleeve onto the D-key as before.
  **The rook's body takes the knight's body height** (user: an "illegal" height for
  now, `SABER_BODY_H_FROM`), so the rook is taller than FIDE allows (standard ~71 mm,
  just over the bishop's 70) until heights are revisited; its foot stays sized for
  its FIDE height.
- **Saber is built in three sections** (user, 2026-11-21): printed top,
  **316L stainless middle** (was brass until 2026-11-22), printed bottom.
  See *Piece sections* below; it replaces
  the hilt + core + hidden slug build of 2026-11-20.
- Body height depends on **assumed** component heights (JSON). Update them
  when parts are chosen.
- **Fusion 360:** `tools/make_fusion_set.py` (FreeCAD Python, arg: height)
  bundles a saber height set into one STEP assembly,
  `CAD/Pieces/saber-set-<height>.step` (one named component per piece, its
  sections inside). **Agents' edits must land in the same Fusion files**
  (user, 2026-11-22), and **the Fusion project mirrors `CAD/`**: see *CAD
  files and Fusion* under *Project layout*.

#### Piece sections: top / middle / bottom (user, 2026-11-21)

Every piece is made of **three sections**, so different agents (and the user)
can work on one section at a time without touching the others. This applies to
`saber` now; any new style should follow it.

| Section | Material and colour | What it is (saber) |
|---|---|---|
| **Top** | 3D printed (SLA), **piece colour**: white on white pieces, black on black pieces | Everything above the ribbed grip: the 45° step out, the shroud/"emitter" with its scoop, the inner cylinder with the PCB seat and lead well; on K/Q the cone and crown band, plus the separate **crown cap** (also piece colour). The bolt head sits in the top, under the PCB |
| **Middle** | **Trying (user, 2026-11-24): golden brass on the white pieces, 316L silver on the black.** Same geometry and the same `<L>-Middle` file for both; only the bar stock differs (uncoated brass, e.g. C360, against annealed 316L, bead-blasted or satin, no plating). Before: 316L on both colours (user, 2026-11-22: "white top, silver middle, white bottom") | **Only the ribbed grip**, like a lightsaber body that starts below the emitter: from the top of the pommel cone to the start of the 45° step. The rook has no grip, so its metal is the shroud (the top is its inner cylinder). **Turned parts only** (user, 2026-11-24: "remove any ribbing that's not circular around the pieces", so the middles can be machined simply): no vertical flutes or ribs on any piece; circular features (the waist, the K/Q taper, the knight's O-ring grooves) stay. The knight's O-rings are separate rubber parts |
| **Bottom** | 3D printed (SLA), **piece colour** | The foot flange and the pommel cone; the letter and number are engraved **under** the foot (see below), not on its side. Holds the NFC tag stack in a recess underneath and the brass nut for the bolt |

**Rules for every agent:**

- **Piece heights don't change.** The sections split the existing height; the
  metal middle is as tall as each piece's grip already is (user: "do not increase
  piece height").
- **The metal shows where the grip starts** (user: "brass shows later down",
  said when it was brass); the pommel is not made taller to push it up.
- **Interfaces are fixed contracts.** An agent may reshape the outside of its
  section freely, but keep each interface as the generator defines it: the
  seam height and the outer radius at the seam, the D-shaped key between
  sections (it sets the orientation, so the foot's letter, the grip's flutes
  and the scoop line up), and the bolt axis. Change an interface only with the
  user's OK, and update this table and `CAD/Pieces/README.md`.
- **One brass M4 screw holds all three:** from the top (head under the PCB),
  through the top and the 316L middle, into a brass M4 nut held in a pocket in the
  bottom section (inserted from below, before the tag discs). Where no
  stocked screw is long enough, a brass M4 male-female standoff is screwed
  into the nut first and the screw from the top goes into the standoff.
- **Only stocked hardware** (user, 2026-11-21: "make sure these exist in
  their noted length"). Checked on McMaster-Carr 2026-11-21: brass M4
  screws are stocked only up to 25 mm (socket head 90349A: 6, 8, 10, 12, 14,
  16, 20, 25 mm; pan head 90928A to 25 mm), and there are no metric brass
  cheese heads. Also used: brass M4 nut 90690A044, brass M4 male-female
  standoffs 93655A (6 mm hex, 5–31 mm), knight O-rings 2 mm Buna-N
  (9262K182 / 9262K183). Part numbers per piece are in `bodies-info.json` (`hardware`).
  Before changing a fastener, check that the length exists.
- **The NFC rules still apply** (*Brass ballast*): nothing metal under the
  tag except what's listed there; the 316L middle starts at the grip
  (7–13 mm above the tag depending on the piece); no open metal tube near the
  tag; the middle is solid or a closed-bottom cup. The rules were written for
  brass and apply the same to 316L (see *316L middle* under *Brass ballast*).
- **File names** (`CAD/Pieces/<Piece>/` at standard height, `<Piece>/Short/`
  and `<Piece>/Tall/`), **named by the piece's letter** (user, 2026-11-22: K king,
  Q queen, B bishop, N knight, R rook, P pawn): `<L>-Top-<Colour>`,
  `<L>-Bottom-<Colour>` (e.g. `K-Top-Black`; `<L>-Crown-<Colour>` on K/Q
  while crowns existed), and **one shared metal middle per piece,
  `<L>-Middle`** (K-, Q-, B-, N-, R-, P-Middle; user, 2026-11-22, to cut
  machining setups). The white and black middles were checked identical at
  every height (the black mirror doesn't change them, and the D-keys are cut
  after the mirror), so one part fits both colours.
- **Built for saber (2026-11-21)** by `tools/make_piece_bodies.py`
  (`finish_saber`, `bolt_plan`); details, per-piece sizes and assembly order
  in `CAD/Pieces/README.md`, pictures in `CAD/Pieces/`
  (`preview-sections.png`, `preview-exploded.png`, `preview-joint.png`).
  The interfaces as built:
  - **Seams:** bottom/middle at the top of the pommel cone; middle/top at the
    start of the 45° step (rook: at the shroud's top face). Each piece's
    heights are in `bodies-info.json` (`seam_bottom_middle_z`,
    `seam_middle_top_z`).
  - **Bottom key:** a D-shaped boss on the bottom, Ø12 with a flat 5.2 mm
    from the axis, rising into the middle; 0.15 mm clearance. It holds the
    M4 nut pocket.
  - **Top key:** a D-shaped spigot under the top, 2.5 mm deep. Its radius is
    sized per piece to the middle cup's bore, with the flat at the bore
    radius. The rook's top instead plugs round into the middle.
  - **316L middle:** a cup bored from the top in steps that never widen
    going down, so it can be turned. Walls are 2 mm after the flutes, the
    solid floor is at least 3 mm above the bottom key, and an M4 clearance
    hole runs through.
  - **Screw and nut:** M4 nut pocket from 3.6 to 9.0 mm, leaving room under
    the nut for the screw tip. The screw is a brass M4 socket head (Ø7 × 4
    head, Ø7.6 × 4.3 counterbore) from the top; on long pieces it goes into
    a standoff (6 mm hex, through a Ø7.4 hole in the brass and the boss).
    Where a socket head doesn't fit under the PCB (standard and tall rook),
    a brass button head (97715A, Ø7.6 × 2.2) in a Ø8.2 × 2.5 counterbore.
    Lengths per piece are in the README.
  - **Knight O-rings:** **2 per knight** (user, 2026-11-22; was 2–4 by
    height), **spaced so the three bands of metal (bottom plastic → ring,
    ring → ring, ring → top plastic) are equal, measured groove edge to groove
    edge** (user, 2026-11-24). **O-rings match the piece** (user, 2026-11-24):
    white silicone on white knights (16.5 × 2 mm, 2 per knight; source found by the user, 2026-11-28), black Buna-N on black. The knight's metal
    is a **straight cylinder** again (user, 2026-11-24), so both rings are one
    size (16.5 × 2). 2 mm cross-section Buna-N, size picked per grip
    from McMaster's stocked metric rings (standard and tall: 18 × 2,
    9262K183; short: 17 × 2, 9262K182), in 2.6 mm wide grooves whose bottom
    is 3 % over the ring's ID (so they hold themselves), ~0.85 mm deep,
    at least 4 mm apart.
  - **Standoffs stack:** where one standoff plus a 25 mm screw doesn't
    reach (king and queen), two are stacked, male into female.
  - **Tag stack:** recess Ø22.6 × 3.6 for the 22 mm tag, with a floor disc
    and a cover disc Ø22.4.
  - **Foot:** every saber foot is at least 24.6 mm, so it can hold the tag.
  - **Short rook:** no room for the bolt, so its top is glued.

### Piece NFC tag (planning started 2026-11-16; tag ordered 2026-11-21)

The user asked whether each piece needs "a coil of similar size and a
solid-state switch". It doesn't: each piece carries one **passive NFC tag**
(a tiny chip plus its own antenna coil, no battery). The reader's field
powers it, and the chip itself does the signalling (load modulation), so no
switch or circuit is needed in the piece.

| Item | Proposal |
|---|---|
| Tag | **Ordered (user, 2026-11-21): Shop NFC "On-metal Round NFC Tags NTAG213 22mm"**, genuine NXP NTAG213, flexible on-metal sticker: <https://www.shopnfc.com/en/on-metal-nfc-tags/282-609-on-metal-round-nfc-tags-ntag213-22mm.html>. Off-the-shelf round **on-metal ("anti-metal") NFC sticker**: an ordinary tag with a thin ferrite sheet laminated on its back. Needed because of the brass ballast (see below). **One size for all 32 pieces** so every square is tuned for the same load |
| Size | **22 mm** (the ordered tag), in all 32 pieces. It needs a pawn foot of about 24.5 mm or more (FIDE pawn base 20–25 mm, so still inside it). The piece bodies are still drawn for a 20 mm tag (`TAG_DIAM` in `tools/make_piece_bodies.py`, pawn foot in `tools/piece_bodies.json`): update both before printing |
| Chip | NTAG213/215 (ISO 14443 Type A): cheap, everywhere, 7-byte unique ID, fast to read. Alternative: ICODE SLIX (ISO 15693), more range but slower. The ST25R100 reads both. Piece identity = the tag's factory ID, mapped in firmware |
| Position | In a pocket at the **bottom of the foot**, under about 0.5 mm of SLA. **No felt** (user, 2026-11-19: looks better). Tag to reader coil ≈ skin + 1.6 mm board ≈ 2–2.5 mm |
| Metal in the piece | The brass ballast sits just above the tag, behind its ferrite (rules below). The decorative parts on top (capacitor cans, heatsinks, toroid cores) are far enough up not to matter |
| Weight | **Brass ballast slug** in the foot (user, 2026-11-19). See *Brass ballast* below |
| Test | Try 2–3 tag types and sizes on the 2×2 test board (Step 6 of the test plan) before buying 32+, including the brass-slug test below |

#### Brass ballast (user's choice, 2026-11-19; depends on the test board)

The user wants the pieces **bottom-heavy** (FIDE 6.4.1: no tipping at 30°)
with metal low in the foot. **Chosen: brass.** Tungsten-filled resin or
putty is the **last resort only** (user: "soooo expensive").

**Stack, from the board up:**

```
reader coil (PCB, bottom layer) → 1.6 mm FR4 → bare SLA skin (~0.5 mm, no felt)
→ on-metal NFC tag (tag + ferrite sheet, ferrite side up)
→ plastic floor, 2–3 mm (part of the SLA body)
→ brass slug
→ SLA upper body → 12.7 mm component PCB → power component
```

**Why brass and not aluminium:**

- For the tag, **non-ferrous doesn't help.** At 13.56 MHz the problem is
  electrical conductivity, not magnetism: the reader's field drives eddy
  currents in any metal and they cancel the field. The field only gets about
  20 µm into copper alloys or aluminium, so any slug acts as a full shield.
  Aluminium (a very good conductor) and brass behave about the same for the
  tag, so neither is better there.
- **Weight:** brass is ~8.5 g/cm³ against aluminium's ~2.7 and SLA resin's
  ~1.2. Aluminium barely beats the resin, so it brings the RF downside with
  almost no weight gain. Example, pawn foot: a 20 × 8 mm slug is ~21 g in
  brass, ~7 g in aluminium.
- **Cost and availability:** brass rod is cheap and everywhere. It's easy to
  cut and turn to length, and it doesn't rust.
- Steel would be as dense, but it's also magnetic, which pulls the tuning
  around more. Use brass.

**Rules for using brass (all of them, every piece):**

1. **Never put brass directly on a plain NFC sticker.** It will usually
   stop the tag reading. The tag must be an **on-metal type with ferrite**
   between it and the brass. Insulation alone (plastic, tape, felt) does
   nothing, because the effect is magnetic, not electrical contact.
2. **Keep a 2–3 mm plastic floor** between the tag (with its ferrite) and the
   slug, moulded into the SLA body. It keeps the tuning steady and still puts
   the brass only ~3–4 mm above the board. The exact gap is an estimate;
   the test board decides it.
3. **The slug is no wider than the tag/foot.** Brass hanging outside the
   tag covers more of the reader coil and detunes it more, and could reach
   toward the next square.
4. **A solid disc or cylinder is fine. No closed rings.** A brass ring,
   tube or hollow skirt around the tag's axis acts as a shorted turn. If a
   ring or skirt is ever used, **cut a slit right through it.**
5. **Same slug diameter and the same gap for all 32 pieces; only the
   height changes.** Every piece is a different height and needs a
   different amount of brass (user, 2026-11-19). That's fine for tuning,
   because at 13.56 MHz the field gets only ~20 µm into brass: the tag and
   the reader coil "see" only the **bottom face** of the slug (its size and
   its distance), not how tall it is. So a 4 mm pawn slug and a 25 mm king
   slug load the reader the same way if their bottoms match. Rules:
   - **Bottom face:** same diameter (about the tag's, ~20–23 mm), flat, at
     the same gap above the tag in every piece.
   - **Weight per piece:** set only by the slug's height. Example at
     Ø20 mm: ~2.1 g per mm of height (Ø23 mm: ~3.5 g/mm).
   - **More brass than a tall slug can give** (wide king/queen feet): add a
     wider brass ring or disc **at least ~10 mm above the tag**, where the
     reader field has mostly died away. A ring must be slit (rule 4).
   - **What else changes per piece:** the decorative component on top
     (cans, heatsinks, ferrite) is 40–90 mm up, far enough away to ignore.
   - **Reader tuning, belt and braces:** the matching network is fixed in
     hardware, so design it for the loaded case (a piece on the square)
     with Q low enough (the damping resistor) to tolerate empty squares and
     small piece-to-piece spread. If the test shows spread, firmware can
     measure each square's antenna amplitude/phase and set the driver output
     per square. Never tune per piece type.
   - **Check on the test board:** a short (pawn) and a tall (king) slug of
     the same diameter should give the same resonance shift on the VNA. If
     they don't, revisit this rule.
6. **No other metal in the bottom ~10 mm** of the piece except the slug:
   no metal screws, inserts or magnets near the tag. Fix the slug with
   adhesive or a press fit in the SLA.
7. Brass detunes the **reader coil** too, not only the tag. Expect a square
   to tune differently with a piece on it than without. Measure that shift
   on the VNA (test below) before fixing matching values for the tiles.

**Joining the brass and the plastic** (user's question, 2026-11-20; the
user then asked for it to be built into the saber bodies: see *Built (saber)*
below). The user's ideas: screws; or one brass screw at the
bottom for weight; or the plastic threaded at manufacture to screw into the
brass, with the brass tapped at the top.

- **No screw from underneath.** The bottom of the foot is taken: the tag
  lies flat there under a closed 0.5 mm skin, with no felt to hide a screw
  head (rule 6). A screw head there would also sit right on the tag with no
  gap. All fasteners go in **from the top**.
- **Fasteners are brass or nylon, never steel** (steel is magnetic and
  detunes more). Above ~10 mm from the tag they don't matter much, but keep
  to brass/nylon anyway for consistency.
- **Heat-set inserts don't work in SLA.** SLA resin is a thermoset and
  doesn't melt, so a hot insert just cracks or burns it. In SLA use printed
  threads, tapped holes, or inserts glued in with epoxy. (Heat-set inserts
  are fine in the FDM/PLA test prints.)
- **Threads in SLA:** a tapped hole works from about M3; a printed thread
  wants to be coarse and about M6 or bigger. Use a tough or rigid resin;
  standard resin is brittle and can split at the thread. Don't use
  anaerobic thread locker (Loctite 242 etc.), because it attacks and cracks
  many plastics; use friction, a drop of CA glue, or a plastic-safe locker.
- **The user's tapped-brass idea works** (option B): cut the slug from brass
  rod, drill and tap its top, and give the SLA upper body a printed male
  thread (≥ M8, coarse) that screws into it. Brass holds a thread well. The
  downside is that every slug needs drilling and tapping, and the plastic
  male thread is the weak point.

**Superseded build (saber, 2026-11-20):** a hilt + round core plug with a
hidden 3/8" hex brass slug and an M4 bolt. Replaced on 2026-11-21 by the three
sections (*Piece sections*), where the brass is the visible grip. Kept as a
lesson: a screw-on foot cup round the tag doesn't fit a pawn foot, so
everything is joined from the top.

**316L middle (user's choice, 2026-11-22; replaces brass for the middle
section).** The user is looking at **Xometry**, which machines 316L. Agent's
assessment, recorded for the NFC rules:

- **Magnetism isn't the issue.** 316L is austenitic: annealed bar has a
  relative permeability of about 1.003–1.05 (ferrite is in the hundreds).
  Heavy cold work can make stainless slightly magnetic (much less in 316L than
  in 304); a fridge magnet on the finished part should barely tug. Even then it
  sits 7–13 mm above the tag, behind the tag's ferrite. The "steel" ruled out
  under *Brass ballast* is carbon steel, which is strongly magnetic.
- **At 13.56 MHz conductivity matters**, and 316L conducts about 10× worse
  than brass: skin depth ~0.12 mm against ~0.035 mm. Both are a full shield at
  2 mm walls, so the detuning is about the same; the lower conductivity means
  ~3× more loss for the eddy currents it carries, which may lower the reader
  coil's Q a little. Expected to be small at that height. **Test:** a 316L cup
  next to the brass one in the 2×2 board's slug test (resonance shift and read
  success).
- **For it:** silver with no plating (bead-blast or satin: matte, fits FIDE),
  so no ferromagnetic nickel layer and nothing to wear through; doesn't
  tarnish. 8.0 g/cm³ against brass's 8.5, about 6 % lighter.
- **Against:** harder to machine (gummy, work-hardens), so flutes, waisted
  grips, bores and O-ring grooves cost more per part. Ask Xometry to quote both
  metals on the same STEP files.
- **Order spec:** annealed 316L bar, bead-blast or satin finish, no plating.
- **Fasteners stay brass** (the stocked M4 screw, nut and standoffs).
- **Geometry unchanged:** same 2 mm walls and closed-bottom cup. The generator
  uses 8.0 g/cm³ for the middle (`STEEL_316L`); some info keys and notes still
  say "brass" for the middle section.

The brass-middle notes below are how the middle was designed; where they
discuss the alloy or the finish, the 316L choice above replaces them.

**Brass middle body** (user, 2026-11-21; built, see *Piece sections*).
The user's goal for splitting the piece into top, middle and bottom was a
**solid-looking brass middle with no 3D-printed cover**: "3D printed top, into
brass body, and brass body into 3D printed bottom". Colours: "silver brass"
(the user's wording; exact meaning for white vs black to confirm). Agent's
rules so it keeps the NFC working:

- **The printed bottom is the foot and pommel/cone**, so the brass starts
  about 8–10 mm above the tag. Below that, the brass must be no wider than
  the tag and the same on every piece (rules 3 and 5); above it, any width.
  On the saber this is: printed pommel → **brass grip and shroud** → printed
  emitter/crown. Pawn (16 mm grip) and knight (20 mm) already fit; king, queen,
  bishop and rook need a taller printed bottom or a narrow brass neck.
- **Hollow but closed at the bottom** (a cup, ~1.5–2 mm walls): solid brass is
  far too heavy (solid king middle ~280 g, pawn ~70 g). Never an open tube
  near the tag: it acts as a shorted turn over the reader coil (rule 4). A
  closed cup behaves like a solid block to the field.
- **Joining:** one M4 brass bolt from the top (under the PCB) through the
  printed top and a bore in the brass, into a short brass hex nut or slug in
  the foot, inserted from below before the tag discs (as now). Flats or keys
  between the parts set the orientation, so the foot's letter, the scoop and
  the crown line up.
- **Finish:** the same alloy for both colours (e.g. C360 free-machining brass)
  so weight and RF match; white = satin nickel/chrome plating or solid nickel
  silver, black = black nickel, chemical brass-black or PVD. Light silver vs
  black also meets FIDE's colour-blind rule; silver vs natural gold brass
  might not. Nickel plating is slightly magnetic: include it in the
  brass-slug test.
- **Making:** CNC turning with milled flutes and scoops, 32 custom parts:
  get quotes (JLCCNC, PCBWay, Xometry). Printing a set with the brass
  section as a separate part first is a cheap way to judge the look.

**The on-metal NFC stickers (ferrite-backed)** (agent research,
2026-11-19; nothing bought yet):

- **What they are:** an ordinary NFC inlay (chip + antenna) with a thin
  **ferrite sheet laminated between the antenna and the adhesive**. The
  ferrite carries the field behind the tag, so little of it reaches the
  metal. Sold as "on-metal", "anti-metal" or "metal-mount" NFC stickers.
  They're slightly thicker than plain stickers because of the ferrite.
- **Which way up:** the **adhesive/ferrite side goes toward the brass** (up
  in our foot) and the printed/antenna face toward the board (down). Upside
  down, the ferrite sits between the tag and the reader and blocks it.
- **What to buy:**
  - **Chip: NTAG213.** We only use the factory UID, so its 144 bytes are
    plenty. It's the cheapest and the most common on-metal option.
    NTAG215 works too but costs more for nothing we need.
  - **Ferrite thickness:** 0.10–0.20 mm versions exist. The thicker one
    shields better; test both if cheap.
  - **Size:** about 20 mm round, to fit the pawn foot (FIDE 20–25 mm).
    Seen offered: 20 mm round from Chinese makers (e.g. JIA RFID, usually
    bulk/custom); **23 mm round thin (0.10 ferrite) from GoToTags**, which
    needs a foot of at least ~25 mm; 25/30 mm round from several sellers.
    If no 20 mm part is easy to get, using 23 mm means the pawn foot goes to
    the top of FIDE's 20–25 mm range. The same size goes in all 32 pieces.
  - Not a match: plain NTAG stickers (no ferrite), and hard ABS/epoxy
    "on-metal" disc tags (too thick for the foot).
- **Read range:** sellers quote centimetres; we need only ~3–4 mm, so any
  working on-metal tag should be enough. Confirm on the test board.
- **Buying:** a small pack of 2–3 kinds (20 vs 23 mm, 0.10 vs 0.20
  ferrite) for the test, plus plain NTAG213 stickers as the baseline. Buy 32+
  only after the test. Agents don't order; give the user links.
- Links found: GoToTags on-metal range
  <https://store.gototags.com/nfc-tags/nfc-stickers/on-metal-nfc-stickers/>,
  23 mm thin <https://store.gototags.com/thin-on-metal-nfc-sticker-ntag213-23-mm-circle-white/>,
  JIA RFID anti-metal (20 mm option)
  <https://jiarfidtag.com/nfc-passive-tag-sticker-anti-metal-rfid-tag>,
  Avery Dennison Circus On-Metal inlay (ferrite, NTAG213)
  <https://rfid.averydennison.com/en/home/product-finder/circus-on-metal.html>.

**Bought (2026-11-20):** Dedoda "50 Pcs Anti-Metal NFC Stickers 25mm Round"
(Amazon B0GWKNL4PL; specs from the product page the user saved):

| Item | Spec | For us |
|---|---|---|
| Type | Anti-metal, "anti-metal isolation layer" (ferrite) | Right type for the brass ballast |
| Chip | "NTAG215-compatible", 504 bytes user memory | Reads on the ST25R100 (Type A). "Compatible" may mean a clone chip: check on the test board that every tag has its own UID |
| Size | **25 mm round** | **Too big for the pawn (foot 23 mm) and the rook (25 mm, no room for a pocket wall)** in `tools/piece_bodies.json` |
| Thickness | Not stated | Measure with calipers; it sets the tag pocket depth |

Agent's advice (not decided): use these 25 mm tags on the test board (they
are on-metal, so the brass tests can run), and buy ~20 mm on-metal tags
for the pieces, keeping one size in all 32. The alternative, a 25 mm tag in
every piece, needs a pawn foot of ~27 mm: above FIDE's 20–25 mm pawn base at
standard height and too wide for four pawns on one 50 mm square.

**20 mm-class on-metal tags for the pieces** (agent research, 2026-11-20; nothing bought):

- **Ordered by the user (2026-11-21): Shop NFC, "On-metal Round NFC Tags NTAG213 22mm"**, flexible on-metal sticker, genuine NXP NTAG213, about €0.75 each:
  <https://www.shopnfc.com/en/on-metal-nfc-tags/282-609-on-metal-round-nfc-tags-ntag213-22mm.html>.
  The saber pawn needs its foot widened to about 24.5 mm for it (see *Built (saber)*).
- Smaller fallback: GoToTags On-Metal FPC NTAG213, 16 mm, 0.77 mm thick, orange, MOQ 10 at $0.68:
  <https://store.gototags.com/on-metal-fpc-nfc-tag-ntag213-16-mm-circle>. Fits every foot easily; smaller antenna, so weaker coupling.
- GoToTags 23 mm thin (0.41 mm, 0.10 ferrite) is too big for the 23 mm pawn foot.
- **No transparent on-metal tag exists**: the ferrite layer is dark and opaque. The user asked for transparent "for aesthetic purposes"; the tag is hidden inside the foot under the SLA skin anyway, and only shows (as a dark disc) if the foot is printed in clear resin.

**Fallback, last resort:** tungsten-filled resin or tungsten putty (about
7–10 g/cm³, insulated particles, conducts very little). It could sit right
at the tag with no ferrite, but it's expensive and also untested. Steel or
lead shot set in epoxy is a cheaper non-continuous option to try first.

**Test needed on the 2×2 board** (add to Step 6 of the test plan), on one
square, measuring read success over the square and the coil's resonance
shift on the VNA, piece on vs off:

- plain NTAG sticker + brass slug (expected to fail; the baseline)
- on-metal sticker + brass slug, 0 mm gap
- on-metal sticker + brass slug, 3 mm plastic gap
- on-metal sticker, no brass (reference)

If the on-metal + 3 mm case reads every time and the resonance shift is
small enough for one set of matching values, brass is confirmed.

### Piece regulations (reference for the pieces work)

From FIDE Handbook C.02, *Chess Equipment without Electronic Components*, in
force from 1 March 2026
(<https://handbook.fide.com/chapter/ChessEquipmentWithoutElectronicComponenets032026>).
This is **reference, not a decision**. The pieces are aesthetic showpieces and
the user hasn't said how strictly to follow it. Use it as the default sizing
guide, and flag where a design departs from it. Clause numbers are FIDE's.

**Heights and bases (6.3).** Height order must be King > Queen > Bishop >
Knight > Rook > Pawn (6.3.1). Heights may vary ±10% as long as that order
holds (6.3.2). Base diameter should be 40–50% of the piece's height (6.3.3).

| Piece | Standard height | Allowed (±10%) | Base Ø (40–50% of standard height) |
|---|---|---|---|
| King | 95 mm | 85.5–104.5 mm | 38–47.5 mm |
| Queen | 85 mm | 76.5–93.5 mm | 34–42.5 mm |
| Bishop | 70 mm | 63–77 mm | 28–35 mm |
| Knight | 60 mm | 54–66 mm | 24–30 mm |
| Rook | 55 mm | 49.5–60.5 mm | 22–27.5 mm |
| Pawn | 50 mm | 45–55 mm | 20–25 mm |

The last two columns are worked out from FIDE's rules, not printed in the
standard.

**Fit with the board.**
- "Four pawns must fit comfortably on a single square" (3.3.2). On our 50 mm
  squares that caps a pawn at roughly 22–23 mm across.
- Every piece, including whatever overhangs its base, must fit inside a 50 mm
  square. The KEMET SHBC24W (~58 mm) already fails this.
- US Chess is commonly quoted as a king base of about 78% of the square side
  (≈39 mm on 50 mm squares). The rulebook wording is ambiguous, so treat this
  as secondary to FIDE.

**Look, colour and finish (6.1, 6.2).**
- Staunton style in wood or plastic is the norm (6.1.1).
- "White" pieces are white, cream or light; "black" pieces are dark (6.1.2).
- The two sides must be "clearly distinguishable … even to colour-blind
  individuals" (6.2.1). **Flag:** the current knight idea, orange (white) vs
  red (black), may fail this. Red/orange is a classic colour-blind confusion.
- Finish should be "non-reflective, matte, or opaque", not excessively shiny
  (6.1.3). Bare aluminium cans and shiny copper winding break this; that's
  acceptable for a showpiece, but note it.
- Each piece must be recognisable from about 2 m (6.2.2).
- The King's top must clearly differ from the Queen's (6.2.3). The STM32 bare
  vs STM32 with heatsink idea fits this.
- The Bishop's top must clearly differ from the Pawn's (6.2.4).

**Handling (6.1.4, 6.4).**
- Pieces must be "neither top-heavy nor awkward to move" (6.1.4).
- They must not topple at about 30° tilt (6.4.1). A heavy component on top
  of an SLA body means the weight belongs low, in the foot: a brass slug
  behind an on-metal tag (see *Brass ballast*).
- Weight should be comfortable; no number is given (6.4.2).
- Felt or similar silent, non-slip material goes underneath (6.4.3).
  **We depart from this:** no felt, because bare looks better (user,
  2026-11-19). The bottom is smooth sanded SLA with a small fillet on the
  outer edge so it doesn't drag on the silkscreen. If the test pieces
  scratch the tiles or click, add a thin black PTFE/UHMW film disc or a
  flush-inset pad (recessed 0.3–0.5 mm, invisible from the side). Keep the
  tag hidden under the SLA skin, never stuck on the outside. Run the NFC
  tests with the real bottom finish, not felt.

**What counts in our design.**
- **Height** is the whole piece: foot + body + 12.7 mm PCB + component.
- **Base Ø** is the foot of the body, not the 12.7 mm PCB on top.

### Piece tracking

**Decided by the user (2026-11-15):**

| Item | Decision |
|---|---|
| Method | **Per-square NFC**: knows the exact piece on every square |
| Reader coils | PCB traces embedded in the board tiles, one per square |
| Tags | One NFC tag in each piece's **foot** (not on the 12.7 mm PCB at the top). Each tag's unique ID identifies the piece, so all 32 are distinct |
| Piece bodies | **SLA-printed**, with a **brass ballast slug** in the foot behind a ferrite-backed tag (user, 2026-11-19; was "no metal"). Rules under *Brass ballast* |
| Base / frame | **Non-metal**, "perhaps SLA as well" |
| Copper | **No copper pours or ground planes near the coils** |
| LEDs | 4 per square at the diagonal corners, outside both keep-outs (user, 2026-11-28); see *LEDs* |
| Reader architecture | Leaning to **one reader chip per square, 64 total**. Not final |

**Layout rules for the reader electronics** (agent advice, untested):

- **Scanning is firmware's to tune, not a fixed rule.** The user: "we'll
  play with the controls". Several squares can be read at the same time if
  they're spaced far enough apart. The hardware must let firmware switch
  every reader's field on and off independently.
- Reader coil roughly 30–35 mm across, centred in the 50 mm square. That
  leaves ~15–20 mm "streets" between coils.
- Chips and their passives go on the **bottom** side, in the streets,
  **outside** the coils. The top stays flat and clean.
- Power, ground and bus traces run in the streets as a **tree or comb, never
  a closed loop** around a coil (a loop acts as a shorted turn).
- Only thin traces may cross a coil. Anything placed inside a coil (an LED,
  for example) must be tiny, at the centre, with thin traces leaving
  radially.
- A 4-layer stackup may be needed for routing. Not decided.

**Rejected or set aside:**

- Energizing only the squares a lifted piece can move to (user's idea
  against crosstalk): set aside, because fast polling of all squares already
  shows which piece left, and it would miss illegal moves and setup.
- Load cells with designed piece weights: "calibration hell throughout the
  board's life".
- All-metal piece bodies and a CNC metal base: both disturb the coils. (A
  small brass slug in the foot, behind ferrite, is allowed: see *Brass
  ballast*.)

**NFC 2×2 test board** (started 2026-11-15, user: "start the hardware
design as you propose"). It exists to measure read reliability and crosstalk
with real piece bodies before committing to four tiles.

| Item | State |
|---|---|
| Project | `Chess Board/PCBs/test boards/NFC Test 2x2/`. Geometry for all the NFC scripts lives in `tools/nfc_geom.py` (square size, coil, reader area) |
| Board | **130 × 130 mm** with 4 mm rounded corners: squares a1, a2, b1, b2 at **50 mm** (same as the tiles since 2026-11-15; was 140 mm with 55 mm squares), 15 mm border, 4 M4 corner holes |
| Coil | One per square, centred, on the **bottom** layer. Circular spiral, 4 turns, **30 mm** outer (was 32.4 mm), 0.4 mm track / 0.4 mm gap, **estimated ~0.76 µH** (formula, not measured) |
| Coil ends | Both at the south side, on two pads (`ANT1`–`ANT4`) for a VNA. The inner end crosses the turns on a ~5 mm top-layer bridge, which is faintly visible on dark squares |
| Reader area | About 22.5 × 17 mm on the bottom, south of each coil (drawn on `Dwgs.User`) |
| REV A | All parts placed. **The user routes by hand.** Not ordered |
| Reader chip | ST **ST25R100** (4 × 4 mm, SPI, reads ISO 14443A and ISO 15693 tags, ~$1.80 at 1,000 on LCSC, active). Proposed by the agent; the user went ahead with it. The usual hobby chip, NXP MFRC522, is on last-time-buy, so it's ruled out |
| Netlist | `tools/nfc_netlist.py` is the single source for parts, values and nets; the schematic and the board scripts read it. Shared nets: `GND`, `+3V3`, `+5V`, `SCLK`, `MOSI`, `MISO`, `RD_RESET`, `BSS_<sq>`, `IRQ_<sq>`. Local per square: `/A1/RFO1` and so on. `VRD` no longer exists (merged into `+3V3`) |
| Microcontroller | User: "ideally an STM32", cheapest that fits, readily available. Agent's pick: **STM32G070RBT6** (LQFP64, 128 KB flash, about $1.20–2.35 each, tens of thousands in stock across distributors on 2026-11-15). 64 pins leaves room for 16 readers, so the same part can run a whole tile later. It has no USB: use a UART + SWD header with an ST-Link |
| Power | 5 V in over USB-C, a 3.3 V linear regulator, and **everything on 3.3 V**: the STM32 and the readers' `VDD` and `VDD_IO` (user, 2026-11-15: "keep it all 3.3V logic"). Lower reader supply means somewhat less field strength than 5 V would give; the VNA tuning and firmware power settings cover it |
| VNA | The user has one. Antenna-path values are ST demo-board starting points (see below), to be recomputed after measuring the real coil. **Decided (user, 2026-11-25: "sounds like ad2 is the way"): an Analog Discovery 2** (the user's, with flywires) **is the VNA for this test.** Test script and wiring: `tools/ad2/` (README, `ad2_test.py`, `wiring/*.png`). It runs plan Steps 2–6 and the added shift tests as logged commands, with open/short/load calibration at the end of plug-in coil "tails", Q at 13.56 MHz from a resonance tank (two perfboard fixtures to build), coupling with the second coil's wires swapped to cancel crosstalk, and `--sim` / `selftest` modes. **Not** the ~183 MHz self-resonance (simulated 0.94 pF used; ST tool's R_P@fres is back-calculated from the measured Q: don't feed it the simulated R_P). Powered-board RFO/RFI levels read low through flywires, so the 6.0 V / 3 Vpp limits need a real scope. Passes on the simulated bench and the SDK demo device; **not yet run on real hardware**. Results: `PCBs/test boards/NFC Test 2x2/lab/<date>/` |
| Library | Symbols `ST25R100`, `NFC_Coil`; every footprint the board uses is copied into the `ChessBoard` library |
| Schematic (added 2026-11-15) | `NFC Test 2x2.kicad_sch` (STM32, power, ST-Link header) plus `reader_A2/B2/A1/B1.kicad_sch`, written by `tools/make_nfc_sch.py` from `tools/nfc_netlist.py`. That netlist file is now the single source for parts, values and nets; the board generator reads it too, so references and nets match. Every pin has a net label and there are no wires. ERC: 1 harmless warning (regulator symbol copy). KiCad's exported netlist matches the intended one on all 440 pins. A sheet saved in KiCad is not overwritten without `-Force` |
| Who routes | **The user routes by hand** from the schematic. Run "Update PCB from Schematic" to bring in the STM32, power and header footprints (not placed by the generator). Don't regenerate the board once it has routing |
| Decided by the user | 3.3 V **linear regulator**, not a buck (AP7361C-33E, 1 A, SOT-223). No supply jumper: the readers run on 3.3 V only (JP1 removed 2026-11-15). One ST-Link header: Samtec FTSH-107-01-L-DV-K (STDC14), carrying SWD and the virtual COM port |
| Values from ST's demo board | X-NUCLEO-NFC09A1 schematic (in the data brief in `datasheets/`): `VDD_A` gets 2.2 µF + 10 nF (the user suggested 100 nF and asked to check; ST's value is used); crystal load caps 10 pF; antenna path 270 nH, 270 pF, 47 pF series, 150 pF + 10 pF parallel, 2.2 Ω damping, 12 pF / 130 pF receive divider. Starting points only, to be recomputed after the VNA measurement |
| Verified 2026-11-15 | Board vs schematic parity: the only differences are the 17 root-sheet parts not yet placed. STDC14 pin 13 is the probe's output (wired to MCU RX, PA3) and pin 14 its input (from MCU TX, PA2), per ST forum and manual copies; firmware can swap them if wrong. AP7361C-33E in SOT-223 is 1 IN, 2 GND (tab), 3 OUT, from the Diodes datasheet |
| To verify | The header and USB-C footprints against the exact parts bought. The schematic has not been looked at as a drawing (no viewer here), only checked electrically |
| One ST-Link for several STM32s | The user wants a single STDC14 header on the full board (one STM32 per tile), with "transistors" choosing the chip. Agent's proposal, not designed or tested: one dual 4-way analog switch IC (74HC4052 class) routing SWDIO and SWCLK to the chosen STM32, set by 2 select bits. Discrete transistors are a poor fit because SWDIO is driven both ways. The test board has one STM32, so it has no switch |
| Board is the user's | The user ran "Update PCB from Schematic" and owns the board. **No script may regenerate it**; scripts work on a copy and replace the board only after a backup, with KiCad closed |
| Scripts | `tools/place_nfc_test.py` (place every part), `tools/copy_reader_layout.py` (copy one reader's hand placement to the other three, default from A2), `tools/copy_reader_routing.py` (copy one reader's hand routing to the other three, leaving out the nets that run to the STM32 and any copy that fails DRC), `tools/fab_nfc_test.py` (JLCPCB order files into `PCBs/test boards/NFC Test 2x2/fab/`: Gerber zip, drill, BOM and bottom-side CPL, from a copy with the pours refilled; rerun after every board change), `tools/run_route_nfc_test.ps1` (`-Rebase` redraws the board from `nfc_geom.py` after a size change; autoroutes a copy with Freerouting; `-Apply` replaces the board after a backup) |
| Routing | Freerouting 2.5.0 + portable Java 25 are in `tools/vendor/` (downloaded with the user's OK). The 50 mm board was autorouted to 0 unconnected and applied, then **the user re-did the routing by hand**, starting with A2, and asked for B2, A1 and B1 to be placed like A2 (2026-11-15). The user's board now has a B.Cu GND pour with an `RF Keepout` around each coil |
| Ground pour and keep-outs (2026-11-15) | The user added a B.Cu GND pour. The first square keep-outs let the pour touch the coils and ring them (a shorted turn). **Agreed with the user:** one octagon keep-out per coil, flats 3 mm outside the coil (36 mm across), blocking pour only (tracks and vias may cross), merged with a 1 mm slot. **All slots point west** (user: keep it modular for the tile grid), so on a tile each row's slots chain to the tile's west edge and the pour is a comb joined along the east side; no ring can close round a coil. Drawn by `tools/nfc_keepouts.py`. On 2026-11-15 the user added a second GND pour on **F.Cu** (the playing surface); the same keep-outs and slots apply to it, it stays 3 mm from every coil and rings none (checked). Caution for the tiles: copper under black mask looks different from bare FR4, so the octagons, slots and top-layer traces will show faintly on the dark squares (since 2026-11-28 the coils themselves are on F.Cu, so they show too). **Rule: never bridge a slot with GND copper on either layer**, nor with a power net that has decoupling
caps on both sides of the slot (at 13.56 MHz the caps make it ground: see *Power across the pour slots*),
unless a ferrite bead sits in the crossing. The slots don't split the ground into separate nets; but on the test board the dense readers and the STM32 cut off two pour pieces in the middle row (west of A2's reader, and round the STM32), whose GND pads need ground traces |
| Top-pour A/B test (2026-11-15) | User's request: compare the columns on the VNA. Bottom pour identical everywhere (3 mm octagon + west slot). **Top (F.Cu) pour: column A (A2, A1) keeps out 6 mm from the coil (42 mm octagon); column B (B2, B1) has no top copper over the whole square.** Both keep the west slot; no coil is ringed (checked). Drawn by `tools/nfc_keepouts.py` then `tools/nfc_top_keepouts.py` (zones "RF Keepout" = B.Cu, "RF Keepout top" = F.Cu). Pick the winner for the tiles after measuring |
| Reader cell (modular, 2026-11-15) | The user wants every square identical, "to make the full/bigger board tile matrix". Each reader sits south of its coil, between its own keep-out and the next coil's: **18–32 mm south of the coil centre** on 50 mm squares. **The ST25R100 is turned 90°** (user approved) so its SPI pins face east into the free band, never south into the next coil's keep-out: RFI edge north (to the antenna network), crystal + SPI/RESET east, IRQ/MISO at the south-east corner, VRD/VDD_DR/RFO west. Decoupling: 10 nF caps nearest their pins, bulk caps beside them (row under the chip, pairs west and north-west). Kept free for routing: a channel west of the chip for RFO1/RFO2, a strip between chip and inductors, everything east and south-east (bus). Placed by `tools/relayout_reader.py` (placement only, the user routes). A2 is the master: change A2, then `copy_reader_layout.py` and `copy_reader_routing.py` (`clear`, `copy`) repeat it on every square |
| Connector parts (2026-11-15) | ST-Link header J1: Samtec **FTSH-107-01-L-DV-K**, LCSC/JLCPCB **C5307809** (user's choice). USB-C J2: GCT **USB4125-GF-A**, LCSC/JLCPCB **C3151650**, the exact part the `USB4125-xx-x_6P` footprint is drawn for. Not the `-0190` variant (C5246813), which uses a different KiCad footprint. Both are JLCPCB Extended parts. To get LCSC numbers into the BOM, add a field named `LCSC` to the symbol; `fab_nfc_test.py` reads it from the footprint |
| Mounting holes | The 4 M4 corner holes are tied to GND (user, 2026-11-15). They are board-only footprints, so their net isn't in the schematic; check it survives an "Update PCB from Schematic" |
| Ordered (2026-11-16) | The user ordered the test boards from JLCPCB. Test plan for when they arrive (VNA coil measurements, matching, power-up, read tests, and what each result decides for the tiles): Claude doc "NFC 2x2 test board: VNA and bring-up test plan", https://claude.ai/artifact/ShjVnb6CUx7p9cyoFkWMhs |
| Test goals (2026-11-16) | Prove per-square NFC on the real board before committing to four 224 mm tiles. Three questions: **1. Reads reliably on its own square**: every piece, every time, anywhere a player would leave it on the square, with the tag in an SLA foot (no felt, brass slug above it) and the readers on 3.3 V. **2. Quiet next door**: a piece is not picked up by a neighbouring square's reader; also shows whether firmware can run two readers at once and how far apart. **3. Settle the tile design**: top ground pour 6 mm away (column A) or none over the squares (column B); whether the 30 mm, 4-turn coil is good enough; one set of matching values for every square or per position; roughly how long a 64-square scan takes. The VNA measures the real coils so the ST demo-board matching values can be retuned for our coil |
| Link hardware tests (user, 2026-11-22) | Add to the test plan: **(1) magnet target near a coil:** put a Bourns SRP4020TA-3R3M with a 6 × 3 mm magnet under it about 3.9 mm from a coil's copper (as at the tiles' inner corners), and measure the resonance shift and read success on the VNA, target on vs off. **(2) pull vs springs:** measure the magnet's pull on the SRP4020TA across the ~0.3 mm gap and check it beats 8 pogo pins × ~0.4 N ≈ 3.2 N per corner (the part is smaller than the Sunlord it replaced, so the pull is unmeasured). Also lay the ESP32 module 13 mm from a coil and the bare J3 pads ~4 mm from one |
| Simulation (2026-11-23, user: "simulate ... what we would get out of a VNA test ... so we can use your sim for the larger board tiles") | `tools/nfc_sim/` (see its README): coil as filament rings (skin, proximity), the real GND pours as eddy-current sheets, turn capacitance from a 2D field solve, coupling, and the antenna network. Results in `PCBs/test boards/NFC Test 2x2/sim/`: `predictions.md`, Touchstone files for every test-plan measurement (`coil_<SQ>.s1p` probe A, `pair_*.s2p` S21, `rfo_<SQ>.s1p` probe B), `plots/`; the same numbers are in the test plan doc's Results tables as "sim" rows next to the lab rows (2026-11-26). **Predicted, before calibration:** L at 1 MHz 809 nH (a2, b2) and 814–815 nH (a1, b1), R at 1 MHz 0.45 Ω, Q at 13.56 MHz 93–94, self-resonance 183–184 MHz (C_par 0.94 pF), R_P 42–61 kΩ. **Column A vs B (top pour 6 mm vs none) differs by under 0.3 nH: the sim says the A/B test won't show a difference**; the rows differ more (the top row loses ~11 nH to the pour, the bottom row 4–6 nH, because the top border pour sits right next to a2/b2). Coupling k −0.006 to −0.010 side by side and across the reader band, −0.002 diagonal (S21 −41 to −44 dB and −53 dB); the pour adds 10–60 % to it. During probe A the other coils' networks resonate at ~17.2 MHz and put a +0.2 Ω bump in R there (an easy check). **Probe B with the fitted demo values resonates at 17.2 MHz, not 13.56** (1.9 − 24j Ω at 13.56 MHz): our 0.81 µH coil needs about 285 pF per side in the parallel slot (270 + 15) to centre it, before ST's tool sets the target impedance. Not modelled: a piece on the square, the unpowered chip's pins, the fitted 270 nH inductor's real DCR (0.5 Ω assumed). **Workflow:** export each VNA sweep as Touchstone, run `compare.py`; once the coils agree, `--apply` the calibration and simulate the tiles with `extract.py` + `run_sim.py` on a tile board |
| Bring-up firmware (2026-11-26, user: "make sure it works and have a visual LED ... on/off if a tag is readable or not") | `Chess Board/firmware/nfc_test_2x2/` (README): bare-metal C for the STM32G070, no HAL. It self-tests each ST25R100: SPI identity, oscillator, regulator adjust, IRQ line. It then polls A2, B2, A1, B1 in turn: one field on at a time, 5 ms guard time, ISO14443A WUPA, then anticollision and SELECT for the UID. **LED D1 on while any square has a tag**; it blinks fast if no reader answers. The ST-Link VCP (115200) prints the self-test and each tag's UID. Build and flash with `build.ps1` / `flash.ps1`, which use the GCC and CubeProgrammer CLI inside STM32CubeIDE. Builds clean (4 KB). **First run on the board, 2026-11-26:**
  - All 4 readers pass the self-test.
  - **`dec_f` (register 0x0D) must be 2, not the default 3.** At 3 the tag's subcarrier is seen but no frame decodes.
  - **B2 browns itself out (power-on reset) with its field at full drive**, even with VDD_DR capped at 2.9 V. That's a hardware fault on B2's antenna path or supply, still to inspect. The firmware steps `d_res` up per reader until the chip survives; B2 runs at `d_res` 11.
  - The NTAG on B2 then reads steadily: UID `04:CC:9A:51:D9:2A:81`.
  - The user then confirmed all 4 squares read the same tag.
  - **4 tags at once (one per square):** every square read 107 of 107 polls per 5 s, with no brownouts and a distinct UID each (no crosstalk). A2, A1 and B1 run at full drive (`d_res` 0). B2 still resets at `d_res` 0–10, so the fault is B2's alone.
  - The poll loop now checks for a brownout on every field-on and prints per-square stats every 5 s.
  - User: to be retuned on the full board and with the real pieces.
  - The VCP also takes console commands for live register tuning (README) |
| Status (user, 2026-11-28) | The test board "works well enough": the readers find tags, so the detailed AD2 test plan is dropped for now and the amp-resistor check is closed. Come back to tuning (and R24) only if efficiency needs improving. B2's brown-out is still open (Active tasks) |

**Full board: readers on the four tiles** (user, 2026-11-21: copy the test
board's components and A2's routing to all 64 squares; don't route the SPI
bus to the readers, don't route the tiles to each other).

| Item | State |
|---|---|
| What's on each tile | 16 copies of **A2's hand layout** from the test board: coil (AE pads + spiral + bridge; the spiral is on **F.Cu** since 2026-11-28, see *Coils on top*), all 35 reader parts at A2's offsets, and A2's routing (its own nets plus GND and +3V3 stubs inside its area). Ground pours on F.Cu and B.Cu with A2's keep-outs: B.Cu octagon 3 mm clear, F.Cu octagon 6 mm clear (column A of the A/B test, **pending the VNA result**), each with a 1 mm **west** slot to the tile edge. No coil is ringed (checked) |
| Coils on top (user, 2026-11-28: "move the coils to be on the top copper layer rather than the bottom one ... Just the coils, the components should stay at the bottom") | On all 64 squares the spiral is on **F.Cu** and the bridge that carries the inner end over the turns is on **B.Cu** (the other way round before); the outer lead drops through a via 0.7 mm outside the coil to its AE pad. The AE pads, the antenna network and the readers stay on the bottom. `tools/coils_to_top.py` (checks first that no other net's F.Cu copper is near a coil; there was none); DRC unchanged on all four tiles; backups `*.before-coilstop-20261128-085109.*`. **Effects:** the tag sits ~1.6 mm closer to the coil than on the 2×2 test board (stronger coupling, but also more detuning by a piece's metal), and the in-plane pour is now the F.Cu one at 6 mm (B.Cu pour 3 mm out, 1.6 mm below), so the matching values from the test board may shift; the coils now show faintly through the black mask on the dark squares (the white squares' silkscreen covers them). The keep-outs and slots are unchanged |
| A1-D4 routed (user, 2026-11-27) and DRC-fixed (2026-11-28) | The user finished routing A1-D4. Fixed on 2026-11-28 (same backup): two missing F.Cu lane pieces (RD_RESET, MOSI at x ≈ 104, y 213–223); the MOSI via at (242.3, 223.6) left 0.45 mm beside its lane; USB-C J2's VBUS pad A9 left off its stub; two +3V3 breaks round U3/U4 (R5.2 to R4.2, and C11/U4 to C10/U3 by a B.Cu run at x 154.4); and **the ground split into 10 islands**: the new B.Cu +3V3 run at y ≈ 125.6 and the lanes at the east end cut the a3–d3 reader strip off the comb's spine. Rejoined with 7 stitching vias (where an island's pour overlaps the main pour on the other layer) and short GND traces through the a3 reader (C528.2), the ESP32 corner, round U3, the c3/d3 readers and from U6.2 (hops a link trace on F.Cu); none crosses a slot or enters an octagon. Removed dead leftovers: a via on I2S_LRCLK, two GND vias (one was U6's boxed-in stub), a 4 µm LINK_SCLK segment. **Result: 0 unconnected, no clearance errors, parity 0**; left are 55 `starved_thermal` (the reader pads known since the copy) and 42 silkscreen warnings |
| SPI bus routed on A1-D4 (2026-11-22, user: "route all the SPI bus across all NFC tiles on only the A1-D4 PCBA") | SCLK, MOSI, MISO, RD_RESET, the 16 BSS chip selects, plus EXP_CS, RD_CS_N and TILE_EN_N (they run the same way between U5 and U3/U4, and the bundles would otherwise block them). **Top layer** (F.Cu, 0.15 mm tracks) in bundles: up each file boundary (a/b, b/c, c/d) and the east edge, joined by a run along the south border under the c/d mounting hole. Pitch 0.65 where vias sit (reader taps), 0.35 through the gaps between coils, with 45° fan-outs. Each reader taps in with 5 vias on a 5-lane B.Cu stub (the test board's pattern; B2 and B3 use fewer). U4's west-row chip selects leave on B.Cu through the b/c gap below U4 and go up to F.Cu in B2's room. **123 vias.** Nothing enters a coil octagon on either layer (closest ~0.08 mm outside); the bundles do cross the 1 mm pour slots, at right angles midway between coils, at 10 places (every reader's room is closed by slots and reader cells, and the keep-outs only block pour). Ground: the B.Cu pour stays the connected plane; DRC shows no new ground islands. New DRC items: 2 starved thermals (U5 GND pins 1 and 7, still connected). **U4's decoder outputs were reassigned** so the chip selects leave U4 in order (saves ~15 vias): see `DEC_REMAP` in `tools/tile_netlist.py` and *Firmware*. Generator: `tools/spi_route/` (`build_all.py` writes `route_all.json`, `apply_route.py` adds it to a board copy, `refill.py`); it was applied once to the user's board after a backup (`*.before-spi-20261122-183859.*`). The tile is the user's: don't rerun it on the real board. Then still unrouted on A1-D4 (the user has since routed it all, 2026-11-27): DEC_A0–A3, EXP_RST and +3V3 around U3/U4 (the bus fills the bottom layer there, so these need short top-layer jumpers or the space under the ICs), the +3V3 bus between readers, and the other root nets |
| SPI bus copied to E1-H4, E5-H8, A5-D8 (2026-11-22, user: "copy/paste the routing from this A1-D4 tile to all the other 3") | The tiles are images of A1-D4: **E1-H4 = A1-D4 shifted 24 mm west, E5-H8 = A1-D4 turned 180°, A5-D8 = E1-H4 turned 180°**, so A1-D4's bus (1427 tracks, 123 vias) was copied with that transform (`tools/spi_route/copy_route.py`), chip-select nets renamed square by square. To match, the **U5 group (U5, C9, R6–R14, with the user's routing inside it) was moved to the same place as on A1-D4**, and on the turned tiles the U3/U4 group was turned 180°. Each tile's U4 outputs got its own `DEC_REMAP` (see *Firmware*). J3, L1 stay put (the link post is built from J3's pads). Consequence: on **E1-H4 and A5-D8 the U5 group is now on the far side of the tile from J3**, so the link lines run ~190 mm (unbuffered, on the shared link bus) before U5; on E5-H8 it is ~35 mm from J3, as on A1-D4 |
| Link lines J3 → U6 → R6–R10 on the other tiles (2026-11-22) | A1-D4's hand routing can't be copied (J3 doesn't turn with the tile), so: the user's fan-in into R6–R10 *was* copied (`tools/spi_route/link_pieces.py`, cut at A1-D4 y 33.5, E5-H8 at y 40), and the rest routed with `tools/spi_route/astar_route.py`. **E1-H4:** done; corner laid out by hand (`corner_e1.py`): U6 turned 180° (CS pin faces J3.8, GND pin faces open pour), **D2 moved under J3.5** (+5V stub), J3 pads hop on short F.Cu jumpers, five F.Cu lanes along the north seam (y 21.0–23.6) and down the NE to the copied pieces; 17 vias. **E5-H8:** done; 8 vias, plus GND vias at U6.2 and between J3's rows (as the user did on A1-D4) because the lanes would otherwise strand J3.3/J3.4/L1.1; its F.Cu lanes run in the band between e5's B.Cu and F.Cu keep-outs (3–6 mm from the coil). **A5-D8: five F.Cu lanes along the south seam from x 222 to the copied pieces are in, but the J3/U6 corner hookup (J3 → U6 → the lane ends at x 222, y 240.6–243.2: MISO, SCLK, MOSI, CS, RDCS from north to south) is not**: every router attempt either failed a net or cut U6/D2's ground off. Five `track_dangling` warnings mark the lane ends. Backups `*.before-spi-20261122-233604.*`; parity 0, ERC 0 errors, no new clearance errors on all three |
| Tiles finished (2026-11-28, user: "finish routing the other tiles with the same concepts as done on A1-D4") | **All four tiles routed: DRC 0 unconnected, no clearance errors, schematic parity 0**; left are `starved_thermal` notes on reader pads (same pads since the A2 copy) and silkscreen warnings. Backups `*.before-power-20261128-100808.*`. How the three non-master tiles were done:
  - **Copied from A1-D4** with `tools/spi_route/sync_from_a1.py` (same shift / 180° transforms as the bus copy): inside the squares and the S/N border every track and via of A1-D4 is mirrored onto the tile and anything else there removed: the reader +3V3 row runs and their links through U3/U4, DEC_A0–A3, EXP_RST, the user's bus rework round the S notch, the user's few reader-local edits, the ground fixes. +5V, the LINK_* nets and the J3 corners are left alone. **When A1-D4 changes, rerun it on copies** (it matches to 0.1 µm: the user's hand nudges are a few µm).
  - **Regulator: A1-D4's layout** (U2 SOT-223 with C6 at pin 1, C7/C8 at pin 3, the tab on the pour with 6 vias, 0.6 mm +5V/+3V3) copied to each tile's U2 and turned to face its feeds (pins south on E1-H4/E5-H8, west on A5-D8); C5 beside C6. U2's +3V3 joins the reader runs with a 0.6 mm trace; **+5V from J3 is 0.6 mm** all the way (a 0.6 mm, 35 µm trace carries ~2 A at a 10 °C rise; a tile draws well under 0.5 A). U3's address straps per tile (A0/A1 to +3V3 as `tile_netlist` says, the rest GND).
  - **+5V paths:** E1-H4 along the north strip on B.Cu (hugging the e4 keep-out, then the coil tops), past the link bundle, down the east border; E5-H8 along the south strip and up the east border; A5-D8 along the south strip and up the **west edge** round the W notch. **D2** (the +5V TVS) sits next to J3.5 on E1-H4 and E5-H8, but on A5-D8 at U2's end of the +5V (25.7, 210 on its page): the J3 corner there is full, and +5V only feeds U2 on that tile.
  - **Ground (comb rules):** a long power trace along a band can cut it off its spine. E1-H4: LINK_SCLK/MISO/MOSI now stay on F.Cu through the north-east corner and drop to B.Cu only below y 57, so the north strip joins the spine on B.Cu again (J3's ground pads depend on it). **A5-D8 exception:** its south band (bottom halves of a5–d5) can only reach the spine through the south-east corner, which J3, U6, the link lines and the +5V fill; it is joined instead by **one ground bridge across the rank-5 slot at the far west (x 31, y 217–221.5 on its page)**. That is ring-free only because the band has no ground connection at its east end: **if that corner is ever reworked so the band reaches the spine there, remove the bridge first**, or the pours ring a5–d5. U6.2 on A5-D8 has its own via to the F.Cu ground.
  - The A5-D8 link corner (J3 → U6 → the lanes ending at x 222) is routed |
| Orientation | South tiles (A1-D4, E1-H4): cells exactly as A2, readers south of their coils, rank 1's readers reach ~7 mm into the south border. **North tiles (A5-D8, E5-H8): every cell turned 180°**, because rank 5's readers would otherwise cross the tile join; their readers sit north of the coils and rank 8's reach into the north border |
| Per tile root circuit (option B, placed 2026-11-22, not routed) | **No STM32s** (user, 2026-11-22). Every tile, all on the bottom: link pads **J3** (8 bare pads, two rows of 4 at 2.54 mm, rows 9.6 mm apart) with the magnet target **L1** (Bourns SRP4020TA-3R3M until 2026-12-06, now cjiang FXL0420-3R3-M; pad 1 GND, pad 2 open) **in the middle of the pads** (user, 2026-11-22), at the tile's inner corner (the board centre), pads 0.8 mm off both seams; bus buffer **U5** (74LVC125) with 33 Ω series resistors R6–R10 and pull-ups/downs R11–R14 in the 10 mm strip along the seam next to them; SPI expander **U3** (MCP23S17) + 4-to-16 decoder **U4** (74HC154) with C10, C11, R4, R5, R15 at the tile's centre junction (where the STM32 was); regulator U2 + C5–C8 kept. The old U1, C1–C4, D1, R3, J1 (STDC14) and the 6-pin USB-C J2 are gone (R1/R2 too, except on the master). **Master tile A1-D4 (agent's choice)** adds, in its west border: **ESP32-S3-WROOM-1-N16R8 U10** (footprint without the 12 under-module thermal vias, 0.2 mm drill, which JLC's standard process can't drill; the ground pad stays and joins the B.Cu pour; the module runs well under 1 W, user OK'd 2026-11-22) centred on the rank 3/2 boundary (y 100) with its antenna end at the board edge (13.4 mm from the nearest coil; its antenna keep-out zone hangs off the edge), 16-pin USB-C **J2** (**Hroparts TYPE-C-31-M-12**, LCSC **C165948**, JLC Extended, power + USB data; **shell legs in plated slots and two Ø0.6 pegs, so JLC places and solders it** (user, 2026-12-15: "add the through holes to the usbC such that we can have it be auto populated by jlcpcb"; reverses the 2026-11-22 "I don't want through holes if we don't need them", because J2 was the GCT USB4216-03-A, an all-SMD part not on LCSC that the user hand-soldered; no hole would have fixed it). Footprint `USB_C_Receptacle_HRO_TYPE-C-31-M-12` (`tools/make_usbc_hro_footprint.py`) drawn from the maker's recommended layout, read from LCSC's datasheet viewer 2026-12-15: 12 signal pads 1.14 long, **plated slots 0.6 × 1.4 (front) and 0.6 × 1.7 (rear)** at x ±4.325 (pads 1.0 wide, ring 0.2 mm, the far-side ring left under the mask because the legs only reach 1.0 mm below the body), pegs Ø0.6 NPTH; 3D model `TYPE-C-31-M-12.step` (`tools/make_usbc_hro_model.py`). Mouth kept flush with the west edge, so the pad row is **0.655 mm further east** than the GCT's; R1/R2 and the CC/GND/+5V/USB stubs were re-laid there on 2026-12-15 (see the Change log) at y 131 below the keep-out, mouth at the west edge, CC resistors R1/R2, **no buttons** (user, 2026-11-22) but a bare recovery pad pair JP1 (GPIO0 to GND), EN pull-up/RC R20 + C22, GPIO0 pull-up R21, ESP32 regulator **U11** + C20, C21, C23, C24 and the tile regulator U2 between the y 50 pilaster and the keep-out, series resistors R30–R33 on the ESP32's SPI pins; I2S amp **U12** (MAX98357A) + R24, C26, C27 and speaker **LS1** in the south-west corner, clear of the base ledge: **KELIKING KLJ-01304T-08R07W** (user, 2026-11-22; LCSC C18186315, JLC extended part), 13 × 13 × 4 mm, 8 Ω, 0.7 W rated / 1.0 W max, 87 dB; **reflowed by JLC** (datasheet: 260 °C peak for 10 s max, two reflows allowed); land pattern copied from JLC/EasyEDA's footprint for the part (four 2.0 × 2.5 mm pads, two of them unnumbered dummy leads); sound port on its top face, so it sounds down into the base; ~21 mm from the a1 coil's copper; **3D model** `KLJ-01304T-08R07W.step` (2026-11-28, user) drawn from the datasheet's appearance drawing by `tools/make_speaker_model.py` (13 × 13 × 4 mm, cross-divided sound port on top, leads in the corners, ⊕ beside LEAD+), on the library footprint and on A1-D4's LS1. Replaced the INGHAi GSPK1506025TN, which was hand-fitted (adhesive back, spring contacts) and had 18 in stock. Positions: `tools/update_tiles_link.py` |
| Bus and pin map (option B, 2026-11-22) | Pads J3 (2026-11-22, user: power, reset and ground nearest the magnet target, SPI farthest): inner pads 3 GND, 4 GND, 5 +5V, 6 LINK_RDCS; outer pads 1 LINK_SCLK, 2 LINK_MISO, 7 LINK_MOSI, 8 LINK_CS (odd pins one row, even the other; SCLK and MISO each sit beside a GND). Per tile: U5 buffers SCLK, MOSI and the reader chip select in (always on) and drives LINK_MISO out only when TILE_EN_N is low. U3 MCP23S17 at hardware address A1-D4 0, E1-H4 1, A5-D8 6, E5-H8 7 (2026-12-01; were 2 and 3 for A5-D8/E5-H8; firmware sets IOCON.HAEN), GPA0–3 = reader address, GPA4 = TILE_EN_N (pulled up: off at power-up). U4 output S(n−1) = BSS of reader n (row-major from the tile's NW square), so only one reader per tile can be selected. **Reader select fix (2026-11-22, user agreed):** U4's second enable E2 is **RD_CS_N**, the ESP32's reader chip select (LINK_RDCS, through U5), so a reader is selected only while TILE_EN_N and RD_CS_N are both low. Before this, a reader stayed selected while the ESP32 wrote the expander, and the ST25R100 (framed by BSS) took those bytes as part of its own transfer (after a register write it writes the next registers). Now the expander only holds the address and each reader transfer is framed by RD_CS_N like a normal SPI chip select. **Reader reset** (RD_RESET, active high per DS14139) moved off the link to U3 **GPB0**, with a 100 kΩ pull-down **R15** so the readers run at power-up while U3's pins are still inputs; R13 is now a pull-up on RDCS_IN (an unplugged tile selects nothing). Reader IRQs are not connected (polled over SPI; 16 dangling-label ERC warnings per tile, expected). ESP32: IO12 SCLK, IO11 MOSI, IO13 MISO, IO10 expander CS, IO9 reader chip select RD_CS_N (through R30–R33), IO4/5/6 I2S BCLK/LRCLK/DIN, IO7 amp enable (SD_MODE via R24: check its value against the MAX98357A datasheet), IO19/20 USB. **Volume: software only** (user, 2026-11-22): the ESP32 scales the audio, set from the web app; no potentiometer (the amp takes digital audio, so a pot has nothing to turn down). All in `tools/tile_netlist.py` (`root_parts`; the STM32 version is kept as `root_parts_v1`) |
| Names | Reader n = 1..16, row-major from the tile's NW square: U101 … U1601, C101 … (as `nfc_netlist.reader_ref`). Local nets `/<square>/X` with real square names (`/E4/RFO1`); `IRQ_E4`, `BSS_E4`; tile-wide `GND`, `+3V3`, `+5V`, `SCLK`, `MOSI`, `MISO`, `RD_RESET` |
| Schematics | Per tile: root `Tile <name>.kicad_sch` (the option B circuit above, 16 sheet boxes) + `reader_<SQ>.kicad_sch` per square (unchanged since 2026-11-21), written by `tools/make_tile_sch.py` (`--root-only`, `--tiles-dir` for a staging copy) in the test board's style (every pin labelled, no wires). Parts carry an `LCSC` field. PDFs: `Tile <name>-schematic.pdf`. **Every board footprint is linked to its symbol** (deterministic UUIDs from `tile_netlist.py`), so "Update PCB from Schematic" matches them. Checked 2026-11-22 on all four: ERC no errors (warnings: regulator `lib_symbol_mismatch`, 16 unused IRQ labels, tri-state pin pairings), **schematic parity 0** |
| DRC (2026-11-21) | 0 clearance/short/edge errors on all four tiles. Errors left: 2–3 `starved_thermal` per square, the same A2 pads (C103, C118, C124) flagged on the test board, plus the MCU's C4. Unconnected (152 per tile): the unrouted nets above, now including the 16 IRQ + 16 BSS runs to the MCU |
| Hand edits (2026-11-21) | **The tiles are now the user's** (edited and saved in KiCad). The user moved the RFI1 and XTI vias off the pads on D4 (no via-in-pad) and rerouted RFI1, XTI and XTO round them; `tools/copy_tile_square_edit.py` repeated it on all 64 squares (north tiles turned 180°), from copies, after a backup (`*.before-via-move-*.kicad_pcb`). The user's D4 edit had dropped the B.Cu stub from the crystal's XTI pad; the copy kept that stub so the pad stays connected (also put back on D4). For future hand edits: the user edits one square, saves and closes KiCad, then run `copy_tile_square_edit.py` with `--master <tile>:<square> --ref <untouched square> --nets <local nets>`. **The test board's A2 still has the old via positions**, so `make_reader_tiles.py` would bring them back: don't regenerate the tiles |
| Generator | **A1-D4's root sheet is the user's** (2026-11-22: rearranged and annotated in KiCad, with notes in the user's words): never regenerate it with `make_tile_sch.py` (it skips it anyway); bring it up to date with `tools/sync_root_sheet.py`, which rewrites only the labels at each pin, the Footprint/Value/LCSC fields, adds missing parts at a given spot, and changes text only on explicit `--text` replacements. First build: `tools/make_reader_tiles.py` (readers, the STM32 root circuit; can't be rerun now). Option B: `tools/add_link_parts.py` (library parts), `tools/make_tile_sch.py --root-only`, then `tools/update_tiles_link.py` in two passes per tile, each in its own process (`strip`, then `add`; removing footprints breaks KiCad's Python for the rest of a process). They write to **`Chess Board/PCBs/product/_staging/`**; `tools/apply_tiles_staging.ps1` then swaps the staged boards and root sheets into `PCBs/product/` after a backup (`*.before-link-<time>.*`), refusing while KiCad has a tile open or if a tile was saved after staging. **Once the user routes or edits a tile in KiCad, the tile is theirs: no script may regenerate it**; the option B scripts only remove/add the root parts. Renders: `PCBs/product/Tile <name>/Tile <name>-top.png`, `-bottom.png` |

**Master tile and tool-free link** (back in force with the 4 tiles, user
2026-11-22; it was briefly superseded by the single board). **Controller
decided (user, 2026-11-22): option B**, one ESP32-S3 on the master tile and an
SPI expander per tile, no STM32s; see *Controller, computer link and speaker*. (History: link decided by the
user 2026-11-21: "I'm down with this option"; the separate hub board was then
dropped for a master tile, user 2026-11-21: "Down with the master tile idea".)

| Item | State |
|---|---|
| Architecture | **4 tiles, no hub, no STM32s** (user, 2026-11-22, option B). The **ESP32-S3 on the master tile (A1-D4, agent's choice)** drives all 64 readers through an SPI expander + decoder on each tile; the bus and +5V reach the other tiles through 8 pads per tile and the **link post** PCB's pogo pins. USB-C on the master only |
| User's rules | **Plug and play, no screwdriver or Allen key** in assembly; **few pogo/spring pins** per tile (14 was too much spring force); centre must not bulge; level and rigid in play. No SMT nuts and no screws at the tile corners (user dropped both) |
| Contacts | **8 pads per tile** (user agreed 7 signals; the 8th is a second GND): +5V, GND, GND, LINK_RDCS (inner, nearest the magnet target) and LINK_SCLK, LINK_MISO, LINK_MOSI, LINK_CS (outer), the same on every tile (LINK_RST became LINK_RDCS on 2026-11-22: see *Bus and pin map*); the post joins all four tiles' pads net by net. 33 Ω series resistors at every tile's pads (and at the ESP32); 100 kΩ pulls keep an unplugged tile quiet. No load switch: plug the tiles in before connecting USB. **ESD (fitted 2026-11-22, user):** on every tile **U6 ST ESDA6V1-5SC6** (LCSC C6650, 5-line TVS array, SOT-23-6) on LINK_SCLK/MOSI/MISO/CS/RDCS and **D2 Littelfuse SMF5.0A** (C151296, SOD-123FL) on +5V, at the pads (pad side of the 33 Ω resistors), along the seam beside the pad block (8–10 mm from the corner coil's copper); on the master **U13 ST USBLC6-2SC6** (C7519) on USB D+/D− and VBUS, between the CC resistors next to J2. The USB shell is tied straight to GND (no protective earth: the board floats on USB power). TVS diodes rather than MOVs (user asked): MOVs are for mains surges, clamp far too high for 3.3 V logic (tens of volts), are slow, have hundreds of pF that would round the SPI and USB edges, and wear with each hit; TVS arrays clamp at ~6–17 V within a nanosecond with a few pF, in tiny packages, for ~$0.05–0.20 |
| Tile side | **No connector**: J3 (8 bare pads, oval 2.0 × 2.6 mm, solid to the pour) in two rows 9.6 mm apart with the magnet target L1 **between the rows** (user, 2026-11-22: the magnet pulls at the middle of the springs, a more robust connection), on the **bottom** at the tile's inner corner, centre 5.61 / 6.9 mm from the two seams. Nothing through-hole, so nothing shows on the playing surface. **HASL finish** (user, 2026-11-21). Closest copper to the corner squares' coils is ~3.9 mm (J3's far pads): test on the 2×2 board |
| Centre post (link post PCB, rev B 2026-11-22) | `Chess Board/PCBs/product/Link Post/`: **32 × 34 mm** (rev A was 44 × 38 with a window), 2 layers, routed (Freerouting, 0.3 mm tracks), DRC 0, parity 0, ERC 0. **8 Xinyangze YZ85915058P-04025-02** 4-pin pogo strips (2.54 mm, **5.0 mm free above the board** (5.8 mm is the whole length with the 0.8 mm tail), **4.0 mm working height**, 3.65 mm compression limit, 40 g ±20 % per pin at working height, LCSC C55111298, ~$1.9 each; THT tails only 0.8 mm long, so they stop halfway into a 1.6 mm board; the drawing shows a plastic pick-up cap over each strip, 6.2 mm tall, to pull off after soldering. Checked 2026-11-26: 700 in stock at LCSC and in JLCPCB's library as an extended part, assembled by wave soldering. Not the **-01** (LCSC C5200681): same heights and materials, but **2.50 mm pitch**, no pick-up cap, bag-packed; it would fit the 2.54 mm holes only with its end pins 0.06 mm off centre), one under each tile pad row, each pin carrying the net of the pad above it (read from the tiles by `tools/make_link_post.py`; rebuild with `tools/run_make_link_post.ps1` after any tile pad change). A **6.3 mm hole under each tile's L1**, between its two pogo strips, for a **6 × 3 mm disc magnet** (the DIYMAG part the base uses) that sits in the printed post and rises through the hole to ~0.3 mm under L1 (L1 hangs 1.8–2.0 mm under the tile; the post top is 4.0 mm under it, Z 48); 4 × M2 holes in the corners. Printed post built 2026-11-28 (see below). **GND pour on both layers** (user, 2026-11-26), because the post is the only place the four tiles' grounds meet: it keeps out of the d4/e4/d5/e5 coils' 36 mm octagon keep-out projected down (the post's corners reach under those coils, 4.0 / 5.6 mm below them), with 10 stitching vias; `make_link_post.py pour` / `pourfill`, applied to the routed board with `run_make_link_post.ps1 -PourOnly` (backup `*.before-pour-*`). DRC: 2 starved thermals (J5, J6 GND pads), parity 0. **Fixing it to the printed post (user, 2026-11-26):** the PCB must snap onto the printed fixture, with no screws, no heat staking and nothing else that adds to the BOM or the build. **Agent's recommendation: order the PCB as it is.** **Built (user chose the hook/cantilever strategy, 2026-11-28; since 2026-12-19 split into quarters on the 4 base corners, with 4 hooks and a solid column, see *Solid floor and centre post*):** made against the user's `Link Post.step`: post top Z 46.4 (PCB top 48.0), 2 cantilever hooks (arms tapering 2.4 → 1.6 mm, ~20 mm free, 0.75 mm lip 0.1 mm over the PCB, 45° lead-in), 4 Ø2.0 pins, solder reliefs under each pogo strip, 1.5 mm deep and 1.5 / 0.7 mm clear of the pads with 4 mm-deep channels below, and a hollow column (open bottom, 45° roof) (2026-11-28, after the first print; was 11.8 × 3.6 × 1.2 mm; user: relief in depth, length and width), and a Ø6.0 pocket (was Ø5.9, too tight) under each magnet hole for a **stack of two 6 × 3 mm magnets** (top at Z 49.8; a single disc can't be held there). The hook tops (Z 49.5) sit ~1 mm under the tiles' U6/D2.
  - **Hold:** two printed cantilever hooks over the board's west and east edges, at mid-height (y 97–103). The 2 mm next to each of those edges carries only the GND pour under solder mask.
  - **Locate:** the 4 × Ø2.2 holes (2.0–2.4 mm from the edges) take plain printed Ø2.0 pins. They are not snaps: a split snap pin that small is too fragile to print.
  - **Why it holds:** the pogo springs and the corner magnets both push the PCB down into the post, so the hooks only have to stop it falling out while the post is handled.
  - **Snaps through the holes would need a PCB change:** ≥ Ø3.2 holes moved inward, which the pogo strips leave no room for.
  - **The 6.3 mm magnet holes can't carry a snap:** they clear the pogo strips by only 0.07 mm.
  - All-plastic fixing also suits the corner coils above the post (no metal screws).

  **3D model of the pogo strips (2026-11-27, user: "model the height accurately"):** the maker's model from LCSC/EasyEDA (downloaded with the user's OK), in `PCBs/lib/ChessBoard.3dshapes/YZ85915058P-04025-02.step`.
  - Heights, from the board's top surface: tails 0.8 mm below; Ø2.0 collars 0–0.5 mm (they sit on the board); housing 10.2 × 2.5 mm from 0.5 to 1.9 mm; barrels to 3.4 mm; plunger tips at 5.0 mm (free).
  - `YZ85915058P-04025-02_working.step` has the plungers pushed 1.0 mm in, so the tips are at 4.0 mm (the working height). It's on the footprint but hidden; turn it on in KiCad's 3D viewer to check the stack-up.
  - Both are on the library footprint, with a +0.5 mm Z offset because the model's zero is the housing bottom.
  - A routed board gets them with `tools/add_pogo_models.py`, or KiCad's *Update Footprints from Library* |
  - **Magnet pull vs springs** (user, 2026-11-22; check in CAD, then on the first print): 8 pogo pins × ~0.4 N ≈ 3.2 N per corner, and the 6 × 3 mm magnet's pull on the SRP4020TA across its ~0.3 mm gap must beat it, with margin. Pogo stroke is 1.35 mm (5.0 free, 4.0 working, 3.65 limit), so the post height needs about −0.3 / +0.5 mm accuracy across the stack-up (base, post, post PCB, pogo height, tile)
  - **Magnet target part: to be replaced (user, 2026-11-28; spec for the agent who searches). The same part is also L2–L5 at four junctions per tile (2026-12-05, see *Extra magnet targets*): whatever replaces L1 replaces them too (their pads have no net; check it still fits the junctions).** The SRP4020TA's pull is unmeasured and probably too weak, and smaller magnets on raised printed bosses would pull even less, so the plan is a stronger target on each tile, keeping the post's magnets (two stacked DIYMAG 6 × 3 mm N-grade discs per corner, Ø5.9 press fit, top face at Z 49.8, centred under the target). Requirements:
    - **Job:** a ferromagnetic part on each tile's bottom that the post's magnet pulls down. It must beat the 8 pogo pins under that tile (8 × ~0.4 N ≈ **3.2 N**, up to ~3.8 N at +20 %) with margin: **aim for ≥ 6 N at a 0.3 mm air gap** to a Ø6 × 6 mm magnet stack.
    - **Material, best first:** low-carbon steel or iron (saturates ~1.5–2 T; tin-plated steel is fine), then iron/carbonyl powder cores, ferrite last (weaker, ~0.4 T, and brittle: the user's ferrite parts snapped at the edges). **Not magnetic, so no use:** brass, phosphor bronze, nickel silver, most stainless (304/316), copper. Pull is set mostly by the part's ferromagnetic volume and how flat and large its face over the magnet is. The face must cover at least the magnet's Ø6 area.
    - **Space:** in the middle of J3, between its two pad rows. On each tile the free area between J3's two courtyards is **10.7 × 6.4 mm** (rows 9.6 mm apart; pads 2.0 × 2.6 mm, oval). So the part's body must fit about **10 × 5.9 mm**, centred on J3's centre (where L1 is now; the magnet is centred there). The pads may go in that area, or under the body.
    - **Height:** **≤ 2.0 mm** under the tile (the tile underside is Z 52, and the stack's top is at Z 49.8). A taller part needs the post's magnets lowered (`MAG_TOP` in `tools/link_post_fixture.py`), which costs pull, so keep it flat.
    - **Assembly:** reflowable SMD that JLC can place (LCSC/JLC stock preferred), **no through-holes** (they'd show on the playing surface), no screw or pilot hole. The magnet's pull goes through the solder joints, so prefer large pads or extra anchor pads, plus a dab of epoxy.
    - **Electrical:** if it's an inductor, pad 1 to GND and pad 2 open, so the winding is never a closed loop (a shorted turn near the coils). A plain steel part can sit on GND pads.
    - **Not magnets:** neodymium can't be reflowed (it loses strength well below solder temperatures). A magnet glued on after assembly is the fallback, and so is a glued steel disc (no footprint change).
    - **NFC:** the target sits at the corner where the d4/e4/d5/e5 coils meet. J3's far pads are ~3.9 mm from coil copper. Steel there detunes those 4 coils more than powder or ferrite does, so keep the part no bigger than needed, use the same part on all 4 tiles, and check the resonance shift on the 2×2 board's VNA, target on vs off.
    - **Candidates to check** (earlier search, see *Magnet targets*): tin-plated steel SMD parts without a pilot hole (small shield-can frames or clips: check it's steel, not nickel silver or phosphor bronze); bigger iron-powder or shielded inductors with a large flat top that fit 10 × 5.9 × 2.0 mm; steel SMT spacers only if they need no hole.
    - **Link guide fit (2026-12-20):** its collars are sized for a 4.4 × 4.2 × 2.0 mm body; it can be resized in x, but between the pin rows (y) there's almost no spare room, so a target deeper than ~4.2 mm means redesigning the guide.
    - **Deliverable:** part number, LCSC/JLC stock and price, its magnetic material, its size, the pull at a 0.3 mm gap (datasheet, or measured on the first print), and the footprint to swap in for L1 on all 4 tiles (the tiles are the user's: change only L1, after a backup).
    - **Same-size substitute, found 2026-12-05** (user: "find a substitute inductor with similar form factor available on jlc library"; the SRP4020TA, LCSC C2045523, isn't stocked at JLC). It's not the stronger target above: the same size and the same kind of core (metal powder moulded in resin), so expect about the same pull. **Pick: cjiang FXL0420-3R3-M**, JLC/LCSC **C167207**, Extended, 50,947 in stock, $0.14 each at 1+ (40 per two-set order). It's a wire-wound moulded inductor, 4.4 ± 0.35 × 4.2 ± 0.25 × **2.0 mm max**, with end terminals 0.8 ± 0.3 × 2.0 ± 0.3. **Fallback: KOHERelec MDA4020-3R3M**, **C2847470**, Extended, 4,492 in stock, $0.83: alloy (metal-dust) moulded, AEC-Q200, 4.45 ± 0.25 × 4.1 ± 0.2 × 1.8 ± 0.2 mm, terminals 0.8 × 2.0; its recommended land pattern (5.2 overall, 2.2 gap, 2.5 tall) is the Bourns one but 0.1 mm taller. Also listed: cjiang FAUL0420-3R3MT (C3040384), 2,415 in stock. **Both fit the existing `L_Bourns_SRP4020TA` footprint** (pads 1.5 × 2.4 at ± 1.85, courtyard 5.7 × 4.6), No JLC Basic part exists in this size. **Fitted on L1–L5 of all four tiles (user, 2026-12-06: "Swap the FXL0420-3R3-M onto L1–L5 on all four tiles")**: own footprint `ChessBoard:L_cjiang_FXL0420` (the Bourns pads, courtyard and silk, fab outline 4.4 × 4.2, written by `add_link_parts.py`), 3D model `FXL0420-3R3-M.step` from `tools/make_fxl0420_model.py` (drawn at the 2.0 mm maximum), Value `FXL0420-3R3-M (magnet target)`, LCSC C167207. On the boards L1–L5 were replaced with fresh copies of that footprint by `tools/swap_mag_targets.py` (`strip`, then `add`, each in its own process, then refill), keeping place, side, symbol link, field placement and pad nets. On the root sheets `sync_root_sheet.py` updated the three fields and the L1 and L2–L5 notes (only the part name in the user's A1-D4 L1 note). Backups `*.before-fxl-20261206-014123.*` (board and root sheet). DRC unchanged on all four, 0 unconnected, parity 0, ERC unchanged. **Post clearance:** the part is 2.0 mm max under the tile, the envelope the post was built for (`MAG_TOP` 49.8, "L1 hangs 1.8–2.0 mm"), so the magnets stay ≥ ~0.15 mm clear with solder. |
| Level and rigid | A floor-level **inner support lattice** (beams on the junction lines x/y = 124, 224, 324, printed as part of the base corners since 2026-11-28) with posts up to the board underside (Z 52, same as the outer ledge) at the free junctions between coils: **12 seam posts** (tile joins) with a magnet each side of the seam pulling a ferrous disc on each tile, **12 plain posts**, and the centre post. Junctions under each tile's STM32 and J1 are skipped. 28 magnets in all |
| Clearances (sketch) | Every contact is ≥ 5 mm from coil copper and ≥ 9.5 mm from reader/MCU/header parts. The closest is each tile's corner disc (~5 mm from the d4/e4/d5/e5 coils): **test a magnet + steel disc next to a coil on the 2×2 board** before committing |
| Magnet targets (agent, 2026-11-22) | **3D model (2026-11-28, user): `PCBs/lib/ChessBoard.3dshapes/SRP4020TA-3R3M.step`**, built in FreeCAD from the datasheet outline (4.45 × 4.06 × 1.8 mm dark body, tinned end terminals, colours written into the STEP), on the library footprint and on L1 of all four tiles; Bourns's own STEP was not downloaded (ask first). **Replaced on all four tiles on 2026-12-06 by the cjiang FXL0420-3R3-M** (see *Magnet target part* → *Same-size substitute*); the rest of this row is the Bourns history. **Chosen (user, 2026-11-22): Bourns SRP4020TA-3R3M**, 4.45 × 4.06 × 1.8 mm, **carbonyl powder core** (LCSC C2045523, none in stock there on 2026-11-22; Avnet, Newark and others stock it), because the user's own tests showed ferrite parts' edges snapping (brittle). Pad 1 GND, pad 2 open, so the winding is never a shorted turn near the coils. Carbonyl powder has a low permeability (~10–30), but for a small flat part in a magnet's field the pull is set mostly by its shape and volume, not its permeability, and its iron particles saturate higher than ferrite; it is smaller than the Sunlord part, so **its pull is unmeasured: test it against the 3.2 N of springs**. The rest of this row is the earlier search. PCB copper isn't magnetic, so each tile carries a **steel target** under the magnet. **Magnets can't be reflowed** (neodymium loses its strength well below solder temperatures), so a magnet on the tile would be glued on after assembly. Options, part not chosen: (1) an SMD part made of **tin-plated steel** that JLC places like any part, e.g. a small SMD shield-can frame or an SMD steel spacer such as Würth's WA-SMSI, used with no screw (check it is steel, not nickel silver, which isn't magnetic, and that JLC/LCSC stock it); (2) a **steel disc glued** to the bottom; (3) a **second magnet glued** to the tile, facing the post's magnet: stronger and self-centring; (4) **the user's idea (2026-11-22): an SMD ferrite part, such as a shielded power inductor** of the kind used in buck converters, unconnected (no current needed), with the printed stands shaped round it. Agent's notes: ferrite is attracted but saturates at ~0.4–0.5 T against ~1.5–2 T for steel, so it pulls weaker per size; it is brittle; the magnet's pull goes through its solder joints, so add extra anchor pads or a dab of adhesive; leave it floating or on GND. **Agent's pick (2026-11-22): the ferrite inductor (4) as the reflowed target, a glued steel disc (2) as the fallback.** Why not SMD steel: the steel SMT standoffs (Würth WA-SMSI, Sinhoo SMTSO tin-plated iron on LCSC, Adafruit 4207) all need a ~3.3–4.3 mm non-plated hole through the board for their pilot/thread, which would show in the playing area at the tile's inner corner; tin-plated steel shield frames are hole-free but the smallest found (~21 × 15 mm) is too big for the corner and only a thin wall; most SMD shield clips are phosphor bronze (not magnetic). Inductor spec: **ferrite-shielded** SMD power inductor (ferrite sleeve or ferrite resin shield, e.g. Sunlord SWPA, Taiyo Yuden NR or Bourns SRR class), ~6 × 6 to 8 × 8 mm, flat top; **avoid "molded" metal-composite types** (low permeability, weaker pull). Value doesn't matter; pick a JLC basic part if one fits. Pads floating or on GND; a dab of epoxy round it so the solder joints don't carry the pull alone. Check the pull against the 7 springs on the first printed post. Any steel near a coil detunes it: test on the 2×2 board |
| Lifting a tile while powered (user's question, 2026-12-19; traced from the boards) | **Rule: unplug USB before lifting or placing a tile** (the printed *Link guide* on the link post PCB, 2026-12-20, greatly cuts the risk but doesn't remove it). The link carries no 3.3 V, so +5V can't reach a 3.3 V rail directly. But on every tile +5V (J3.5) sits between GND (J3.3) and **LINK_MOSI (J3.7)**, pads 0.54 mm apart, so a tile that slides ~1 mm sideways on live pogo pins can bridge them. +5V on MOSI reaches the ESP32's IO11 (not 5 V tolerant) through R31 alone: with the original 33 Ω roughly 40 mA, enough to kill it. The ESDA6V1 clamps at ~6 V, too high to help; the tiles' 74LVC125 inputs are 5 V tolerant. +5V to GND shorts the USB supply (no fuse on the board). Also: if both grounds let go before +5V, the tile's supply current returns through the signal lines; by distance from the inner corner that is the order on **A5-D8** when lifted by its outer corner, not on the other three. And a post magnet that comes out stuck to L1 is a loose conductor over live pins: glue the post magnets in. **R31 is 220 Ω since 2026-12-19** (user; LCSC C25091, Basic), which limits it to ~6 mA; check MOSI's edges at 1–2 MHz on the first board that has it. **The A1-D4 tile the user already has ("Tile 1") was built with 33 Ω** and will be tested as it is: it has no such protection. Same copper, so it can be reworked by swapping one 0402 |
| Extra magnet targets L2–L5 (user, 2026-12-05: "add some more inductors in these locations of every tile? Not connected to anything, just for magnetic adhesion") | **Four more magnet targets per tile, the same part as L1** (SRP4020TA-3R3M when added; cjiang FXL0420-3R3-M since 2026-12-06), on the bottom at the junctions one square in from each corner of the tile's 4 × 4 grid (between files a/b and c/d, or e/f and g/h, and ranks 4/3 and 2/1, or 8/7 and 6/5), rotation 0 (pads east–west), **both pads with no net** (each pad its own `unconnected-(L<n>-Pad<k>)`, so no loop and no ground). Each sits 0.75 mm off its junction, away from the reader bus taps (vias 2.3–3.6 mm south of the junction on the south tiles, north on the north tiles), with no track under it; every square then has one target at one corner, ~20 mm from its coil's copper. Board mm: x 74 / 174 / 274 / 374, y 74.75 / 174.75 (north tiles) and 273.25 / 373.25 (south tiles); page positions in `tile_netlist.MAG_TARGETS`; boards by `tools/add_mag_targets.py` (on a copy, then refill in its own process). On the root sheets (all four, added in place by `sync_root_sheet.py --add-at`, with a note); references on B.Fab like L1. **The base has no magnets under them yet.** Applied 2026-12-05 (backups `*.before-magtargets-20261205-221720.*`, board and root sheet): DRC unchanged, 0 unconnected, parity 0, ERC unchanged |
| Link options (user, 2026-11-22: "not yet sold on the strategy for connecting power and signals across all 4 tiles"; 4 vs 7 contacts makes no real difference to the user) | (A) **STM32 per tile + UART**: 4 contacts (GND, +5V, TX, RX). (B) **One ESP32-S3 + an SPI expander per tile**: 7 contacts, the reader bus through spring pins. (C) **A small ESP32 (ESP32-C3 class) per tile, talking wirelessly** to the master (ESP-NOW): contacts carry **power only** (GND, +5V, can be doubled for reliability), every tile updates over Wi-Fi, same cost as an STM32. (C) is the user's earlier "power by pogo, data wireless" idea. **Decided (user, 2026-11-22): option B** ("if we have to figure out how to connect 2 pins from each tile, may as well have it work with up to 7 pins"; the only extra cost is the spring pins, ~$0.1–0.3 each) |
| Programming | No SWD headers (no STM32s): the ESP32 is programmed and powered over the master's USB-C (native USB). **No buttons** (user, 2026-11-22: reset = power cycle). The ESP32's USB resets it into download mode by itself, so GPIO0 is simply pulled **up** (R21, normal boot). Holding it low permanently, as the user suggested by analogy with the STM32's BOOT0, would make it boot into the downloader every time and never run its firmware (the STM32's BOOT0 is tied the other way, to boot from flash). For recovery, if a bad firmware ever stops the USB port: bridge the JP1 pads (GPIO0 to GND) with tweezers while plugging in USB. Supersedes the 4-pin ST-Link V2 header of 2026-11-21 |
| PC data link | **Solved by the ESP32-S3**: USB on the master's USB-C, plus Wi-Fi / Bluetooth for the planned web app |
| Files | `tools/make_hub_sketch.py` (FreeCAD) → `Chess Board/CAD/Concepts/Hub link/` (`hub-concept.step`, `inner-support-concept.step`, `concept-info.json` with every pad/disc position in board and KiCad tile coordinates and the clearance checks); `tools/render_hub_sketch.py` → `preview-*.png`. The sketch still calls the post's board "hub PCB" (26 × 26 mm); it becomes the passive post PCB, same place and size. Placeholders (header height 4 mm compressed, disc, post PCB size) are constants at the top of the script. Not split for printing yet (the lattice is 431 mm; it needs splitting for the P1P) |
| Cost estimate (2026-11-21, agent, unquoted) | First full build from JLCPCB with assembly, as sketched. It buys **2 complete sets**, because JLC assembles at least 2 boards per design. **Parts $425–595** (the 64 readers are ~$165–230 per set, the biggest item); **fabrication $185–355** (ENIG is ~$80–160 of it); **assembly fees $190–390** (per design: setup, stencil and ~$3 per extended part, so the count of designs matters); **shipping $25–80**; plus **duties/tariffs**, which depend on the country and can be large. Total about **$825–1,420**. The user found this too high (2026-11-21) and chose: **HASL**, **generic spring headers**, the **master tile** (no hub board), and a cheap **4-pin SWD header kept on every tile**. Still open: each column's N and S tiles as **one 224 × 448 panel design**, V-scored at the join and snapped apart (2 designs instead of 4, saves ~$70–150 of per-design fees; the snapped edge needs light sanding to butt cleanly; check JLC's assembly size limit and the V-score clearance to silkscreen 0.3 mm from the edge). New estimate: about **$650–1,100** as 4 designs, **$580–950** with column panels, plus duties. The link mechanics (pads, discs, magnets, posts) cost ~$15–25. Get a real JLC quote before ordering |

**Single 448 mm board: dropped** (user, 2026-11-22: back to 4 tiles for
compact shipping; it was chosen on 2026-11-21, "Im down with the 448 single
board"). Kept for its JLC prices and the comparison. JLC makes 2-layer FR4
up to 1020 × 600 mm (<https://jlcpcb.com/help/article/pcb-dimensions>), and
its assembly limit for a single board is 460 × 500 mm (standard) or
470 × 500 mm (economic) (<https://jlcpcb.com/capabilities/pcb-assembly-capabilities>),
so the whole board can be one PCB. No V-cut is needed.

| Item | State |
|---|---|
| JLC bare-board prices (online calculator, 2026-11-21, 5 pcs, 2-layer, black, lead-free HASL, before coupons) | **448 × 448, 1.6 mm: $241.10** (of which "Large Size" surcharge $134.90; UPS duties-paid shipping estimate $55.37, 3.62 kg). 448 × 448, 2.0 mm: $304.35. **224 × 224, 1.6 mm: $30.40 per design**, so 4 tile designs = $121.60 |
| First build, single board (agent's estimate; assembly not quoted) | Parts for 2 sets $350–490 (+ ~$15–20 per set for ESP32 + speaker, see below); fabrication $241 (or $304 at 2.0 mm); assembly fees **one design** $70–130; shipping ~$55–80; support posts $5–15. **About $720–960** without the ESP32/speaker, ~$750–1,000 with them |
| Same estimate, 4 tiles + master tile | Parts $350–480; fabrication $122; assembly fees 4 designs $160–320; shipping ~$60–90; link mechanics and post PCB $20–30. **About $710–1,040** |
| Verdict | **Same price either way**; the single board's extra fabrication cost (the large-size surcharge) roughly cancels the 3 sets of assembly fees it saves. Choose on other grounds |
| For one board | No inter-tile link at all (no spring pins, no centre post contacts, no shared UART across boards); no seams in the playing area, so the art can run across the old joins; one stiff piece; one design to maintain; one USB |
| Against | **Reflow sag and bow:** JLC recommends ≤ 250 × 250 mm for stable SMT soldering, and IPC allows up to 0.75 % bow (≈ 3.4 mm over 448 mm), so consider 2.0 mm FR4 (+$63) and rely on the support posts. One bad board loses a whole set of parts. Bigger, heavier parcel. Reverses the original "4 equally sized PCBs" vision and means merging the four tile layouts (now the user's) into one new board |
| Base | Unchanged outside (same 448 mm pocket, chamfers and 16 M4 holes). The inner support keeps plain posts for flatness; the seam magnets and centre contact post are no longer needed |

**Controller, computer link and speaker** (user, 2026-11-21: the board needs
to talk to something, "either wifi connection to make a web app or a
connector to a similar board. Maybe ESP32?", plus a speaker to call out check,
checkmate, "checkmate in 3").

- **Decided (user, 2026-11-21): one ESP32-S3 runs everything; no STM32s on the board** ("Totally cool with removing the stm32s in favor of only esp32"). It drives all 64 ST25R100s itself and does Wi-Fi/Bluetooth, USB and audio. One firmware, no chip-to-chip protocol, programmed over USB. (The 2×2 test board keeps its STM32G070.)
- **With 4 tiles (user, 2026-11-22: "do we really need 4 stm 32s? ... why not have the ESP32 and a multiplexer?").** **Decided as option B (user, 2026-11-22).** Agent's design:
  - The ESP32-S3 sits on the master tile. **Each tile gets an SPI I/O expander** (MCP23S17 class: 16 outputs = the tile's 16 chip selects) and a buffer at its pads. Each tile design straps the expander's address pins differently (the 4 tiles are different PCBs anyway), so all four share one expander-select line. Reader IRQs are polled.
  - The SPI bus crosses the centre post's spring pins: **7 contacts per tile instead of 4** (GND, +5V, SCLK, MOSI, MISO, EXP_CS, RD_RESET; 6 if the readers can be reset in software).
  - **For:** one firmware; Wi-Fi updates reach everything (useful for boards given to friends); no SWD header or STM32 on the tiles; no tile-to-tile protocol; about the same cost (expander ~$1–1.5 vs STM32 ~$1.2–2.4 + header).
  - **Against:** 3 more spring pins per tile, so more spring force against the corner magnet (choose light springs, ~0.3–0.5 N, or add a magnet); SPI over spring contacts (run it at 1–2 MHz, series resistors and ESD protection at the pads, check every read).
  - Picking a reader costs one expander write (~20 µs), so scanning is no slower than on the single board.
- **Module, assembled by JLC** (agent's recommendation; user agreed chip-down is out because of the RF layout): **ESP32-S3-WROOM-1**, 18 × 25.5 mm, castellated pads plus a large ground pad underneath. Planned to be reflowed by JLC, but **hand-soldered** since 2026-12-06 (user): JLC places it only with Standard PCBA, which raised the price a lot (see *Order files*). Suggested variant **N16R8** (16 MB flash for voice clips, 8 MB PSRAM for an on-board engine); the octal PSRAM uses GPIO35–37, which leaves enough pins (~19 needed). Chip-down was rejected: ≤ ~$1 saved per board, lost again in part-loading fees, Espressif recommends 4 layers with a 50 Ω feed and a tuned matching network, and it loses the module's radio certification. The WROOM-1U (U.FL connector for an external antenna) is the fallback if the base blocks Wi-Fi.
- **Place (agent's recommendation, measured 2026-11-21, drawing `Chess Board/PCBs/concepts/ESP32 fit/esp32-fit.png` from `tools/draw_esp32_fit.py`):** on the bottom, **mid-edge in the border, at a file boundary** (e.g. d/e on the north edge, x = 224), antenna end at the board edge. There it is 13.4 mm from the nearest coil copper, 8.1 / 7.8 mm from the d8/e8 reader cells (north half as on the tiles) and 33 mm from each pilaster; the module (25.5 mm deep) runs 1.5 mm past the 24 mm border. **The base ledge (0–8 mm under the board edge) needs a notch under it** (and a wall cutout wherever the USB-C goes). **Not in the middle of the board:** at a junction between four coils the module just fits (18 mm between reader cells, about 5.2 mm from four coils' copper), but its shield and ground would detune those four squares (every square must tune the same) and the antenna would sit in ground pour and coil copper. **The edge spot detunes too, just less; this is an estimate, not a measurement** (agent, 2026-11-21): by Biot-Savart, the coil's field at the module's nearest point is ~4× weaker at the edge spot (13.4 mm from copper) than at the junction (5.2 mm), so the eddy-current loading (∝ field²) is ~16× smaller, and it touches 2 coils (d8, e8) at one corner each instead of 4. For scale, the ground pours every square already has (3 / 6 mm away) see 3–7× more field than the edge module, but they are the same on every square and get tuned out. **Check on the 2×2 board:** lay an ESP32-S3 module (or a dev board) 13 mm and 5 mm from a coil and read the resonance shift on the VNA. On a single board the north cells no longer need turning 180°; facing them south too would free the whole north border. The base is non-metal, so Wi-Fi passes. 2.4 GHz Wi-Fi and 13.56 MHz NFC don't interfere.
- **Reader bus (agent's plan):** one SPI bus (SCLK, MOSI, MISO) plus reset and a few address lines, routed as a **tree along the streets** (trunk + one branch per row), never a loop round a coil. Chip selects come from a **4-to-16 decoder per quadrant** (74LVC138/74HC154 class) placed in that quadrant, so the 64 select lines stay short; only ~6 address lines travel. Reader IRQs are polled over SPI (or ORed per quadrant).
- **Bus length, worked out for 448 mm:** the longest run is ~670–900 mm and the whole tree ~3.5–4 m of trace. At ~6.5 ps/mm that's ~6 ns one way, longer than a fast GPIO edge, so the lines behave as transmission lines: ringing on **SCLK** can double-clock (the classic long-SPI failure). Load is ~64 × 5 pF of inputs + ~0.1 pF/mm of trace ≈ 600–700 pF. **What this means:** run SPI slowly (**1–2 MHz** is plenty: a read moves ~50–100 bytes, ≈ 0.5 ms against ~5–10 ms of RF), use the ESP32's low drive strength and **22–47 Ω series resistors at the ESP32** on SCLK/MOSI, and pause the bus while a reader is listening. That will very likely work with no buffers. **Buffers: decided (user, 2026-11-21), ~$1–3 per board:** one 74LVC244-class buffer per quadrant for SCLK/MOSI/address, and one tri-state 74LVC125-class buffer per quadrant on MISO, enabled by that quadrant's decoder. Each driver then sees 16 readers instead of 64, edges stay clean, the bus could run faster, and a fault stays in its quadrant.
- **Speed:** each read is limited by the RF exchange (~5–10 ms), which the reader chip does on its own, so one controller keeps several readers going at once; crosstalk limits how many may run together. Estimate: 64 squares in ~40–160 ms, 6–25 full scans per second.
- **Fewer reader chips** (switching 2–4 coils per reader) is the only change that saves real money (~$80–110 per set), but it puts RF switches in the antenna path (high RF current, per-coil matching differences). Not for this build; revisit after the 2×2 test.
- **Speaker: decided (user, 2026-11-21): on the PCB, no separate connectors** ("more plug n play the better"). An SMD or wire-lead micro speaker (~15–20 mm) on the bottom in a border corner, ≥ 15–20 mm from any coil, sounding into the base through a grille; I2S class-D amp (MAX98357A class). No through-hole parts (they show on the playing surface). The user's concern: the speaker's magnet near the coils; to be fine-tuned on the hardware. Agent's suggestion: hold a speaker next to a coil on the 2×2 board and look at the VNA before fixing its position. **Chosen (user, 2026-11-22): KELIKING KLJ-01304T-08R07W**, reflowable SMD (see *Per tile root circuit*).
- **"Checkmate in 3":** check and checkmate detection are cheap on the ESP32. Mate-in-N search can run in the web app (Stockfish runs in a browser) or in a small engine on the ESP32-S3 for standalone play. Voice lines are clips in the ESP32's flash.
- **USB-C** on the ESP32's native USB: power, wired PC link and programming. No ST-Link needed on the board.

**ST25R100 facts used for the design** (datasheet DS14139 rev 5 and antenna
guide AN6065 rev 3, both in `Chess Board/datasheets/`):

- Supply 2.7–5.5 V on `VDD` and on `VDD_IO`. SPI mode 1 (clock idles low,
  data sampled on the falling edge), plus `IRQ` (active high) and `RESET`.
- Needs its own 27.12 MHz crystal.
- Decoupling: 2.2 µF + 10 nF on each of `VDD`, `VDD_DR`, `VDD_D`, `VDD_AM`;
  1 µF + 10 nF on `AGD` and `VDD_IO`.
- Antenna is driven differentially from `RFO1`/`RFO2` through: an EMC filter
  (series inductor + capacitor, cutoff 17–22 MHz), series and parallel
  matching capacitors, a Q-damping resistor, and a capacitive divider back
  to `RFI1`/`RFI2` (at most 3 Vpp, aim for 2.5 Vpp).
- ST's target antenna inductance is 200–1500 nH, so the ~0.85 µH coil is in
  range.
- **ST's method needs a VNA:** measure the real coil (inductance, resistance,
  self-resonance), then get the matching values from ST's free matching tool
  (STSW-ST25R004). The matching values can't be finalised from the estimate.
- About 32 parts per reader (chip, crystal, ~30 small passives): roughly
  90 mm² of the 204 mm² reserved per square. This is an area budget, not a
  placement.

### LEDs (A1-D4 placed 2026-11-28, slits 2026-11-29, routed and beaded by 2026-12-05; copied to the other three tiles 2026-12-05)

The user's LED idea (*Vision*). The user approved the plan and asked to start on A1-D4 ("Good to start testing on A1-D4!"). The first milled slot holes were removed the same day (user: not comfortable with their look); after mock-ups (1.0 mm unplated slits with 1.5 mm rims: too bold; then 0.5 mm plated slits with 0.8 mm rims, tin vs gold close-ups) the user chose **0.5 mm plated slits** ("pretty sold") and asked to put them on A1-D4 and route all the LEDs, signals bundled, power 0.3–0.6 mm.

| Item | State |
|---|---|
| LED | **OPSCO SK6812SIDE-A**: addressable RGB, **side-emitting** (right-angle), frosted lens, 120°, 5 V (VDD 3.7–5.5 V, DIN high ≥ 0.65 VDD), 12 mA per colour (datasheet: 70 % grey level max with all three colours on), 256 grey levels, 1 kHz PWM, GRB order, 800 kbit/s, LCSC **C5378721** (134,740 in stock on 2026-11-28, ~$0.05–0.10), JLC Extended. **Body 4.0 × 1.6 mm on the board, 2.0 mm tall**, lens on a 4.0 × 2.0 face, terminals 0.75 deep along the back edge. Footprint `LED_SK6812SIDE-A` from the datasheet's recommended pads (rev B/2; pads 1 and 4 L-shaped; 1 DIN, 2 VDD, 3 DOUT, 4 GND), lens side checked against JLCEDA/EasyEDA's footprint; symbol `SK6812SIDE-A`; 3D model `SK6812SIDE-A.step` from `tools/make_led_model.py` (FreeCAD) |
| No chip selects | Addressable LEDs are **daisy-chained**: each keeps the first 24 colour bits it receives and passes the rest on, so one data wire drives a whole tile, addressed by place in the chain (the multiplexing is inside each LED) |
| Light path: plated slits (user, 2026-11-28) | **Dashed 0.5 mm plated slits along both octagon rims** of every square: inner (36 mm) rim on its E, W and 4 diagonal sides, 4 dashes per side; outer (42 mm) rim on its 4 diagonals, the **2** middle dashes, one each side of the LED's centre (the side fits 4; `SLIT_OUTER_N` is 3, but `side_dashes` keeps the count's parity so the dashes stay centred, which gives 2; the end ones met the reader cell above on most squares, so none anywhere, for one pattern). **Per-square count (2026-12-05): the full pattern is 32 dashes (24 inner, 8 outer); every square loses the 4 that run through its label (inner NW 2nd/3rd, outer NW both), so 28 is the most. On A1-D4 every square has 28 except d4 22 (no LED at its NE corner, and dashes there cut band 0's ground on both layers next to J3: can't be done; the user accepted it)**: 442 slits. **The last corners went in on 2026-12-05** (user: "geometrically aesthetic"; picture `Tile A1-D4-corner-slits.png`): **b3 SE**: D603/C643 back at the standard spot (they sat 1.8 mm along the slot line) and its 2nd outer slit added; R15 (RD_RESET pull-down) moved beside U3 at (138.19, 68.5), the 5V_FB3 via to (134.6, 114.15) with a short F jog, LD01 along y 109.58. **d3 NE**: the user's LED was 0.46 mm behind and 0.25 mm off the standard spot and their 2 slits 0.6 mm along the rim off the pattern, and both slits shorted the F TILE_EN_N and BSS_D4 lanes that ran over the rim (5 V clearance was fine); LED, cap and slits snapped to the standard, the F bundle to d4's taps moved 0.6 mm out from the rim, R8/R13 moved off U5's and C842's courtyards, C842's GND pad tied to D802 pad 4. **d1 SE**: 2 outer slits, the +3V3 jog moved in to 20.15 mm from the coil centre. **d1 NE**: the B bus lanes (RD_RESET, BSS_D2, MOSI, SCLK, MISO) and their vias 0.3 mm north, D1602/C1642 0.4 mm further out along the diagonal (the user's idea; the only LED off the standard spot), +3V3 and LD48 as lanes in front of the slits (21.82 / 22.23 mm from the coil centre), LD47's via at y 175.2, the 5V_FB8 via at (235.45, 179.15). Dash 2.0 mm centre line (hole 2.5 × 0.5 mm), 1.25 mm apart, 1.2 mm clear of the octagon corners. Light squares: slit centred in the 0.8 mm black rim; dark squares: 0.25 mm of black between the slit and the white rim. Each is an unnumbered PTH oval pad, no net, copper ring 0.25 mm (JLC's PTH minimum is 0.2; plated slots ≥ 0.5 mm) **under the black mask** (local mask margin −0.25, so the mask opening is the hole): the only metal that shows is the slit's inner wall. One board-only footprint `SL<n>` per square (excluded from BOM and position files), by `tools/place_slits.py`; geometry in `tile_netlist` (`SLIT_*`, `RIM_W`). Left out: the dashes at each square label and the 6 at the LED-less board-centre corner (d4 NE). **d1's inner E side (4) went in on 2026-12-05**: before, the +3V3 vertical at x 238.3 left only a 0.7 mm strip between it and the rim, the only ground neck between band 3 (d2's reader) and the east spine, and the slits closed it; the vertical moved to x 239.3 with both diagonals extended along their own 45° lines, so the neck is 0.7 mm between the slits and the +3V3. The inner NW 4th dash on c4, d3, a2 and c2 also went in (the label rule had dropped it though it clears the glyph by 0.4-0.6 mm), and the user's hand-added a4 one was snapped onto the pattern; `place_slits.py`'s label rule still leaves those out, so the tile, not the generator, is the truth. **On A1-D4: 442 slits** (426 from 2026-11-29, 435 earlier on 2026-12-05), rims 0.8 mm on both colours. **Finish: lead-free HASL** (user, 2026-12-05; ENIG was the alternative). Tin can stick in a 0.5 mm hole (JLC: PTH ≥ 0.5 mm recommended for HASL); a plugged slit is solder that can be cleared with an iron and wick (fiddly, near the silk), so check the slits when the boards arrive |
| LED placement | On the bottom at each diagonal corner, **lens facing the coil**, lens face 21.5 mm from the coil centre: right behind the outer rim's middle slit. A **100 nF 0402** (`C<n>4<k>`, LCSC C1525) on the VDD line (see the routing row). Refs `D<n><k>`, k = 1 NW, 2 NE, 3 SE, 4 SW, n = square 1..16 row-major from the tile's NW. Per-corner nudges in `tools/led_layout.json` where copper is in the way (A1-D4: B2 NE 0.5 mm, D3 NE 0.3 mm, **B3 SE 1.8 mm along the slot line**: U3's MOSI/MISO tap vias and R15 sat at that corner). **On the tile they are stale** (2026-12-05): every LED and cap is at the standard spot except d1 NE (D1602/C1642), 0.4 mm further out along its diagonal, and b2 NE (D1002), 0.68 mm nearer the coil and 0.5 mm to the side (found 2026-12-05) |
| Data to each tile | **No new link contacts.** `LED_DIN` = MOSI AND LED_EN AND EXP_CS: **U8 74LVC1G08GV** (3.3 V, LCSC C19829591) makes LED_EN · EXP_CS, **U7 74AHCT1G08GV** (5 V, TTL inputs, LCSC C52140418) passes MOSI and shifts it to 5 V, **R16 33 Ω** to the first LED; **LED_EN = U3 GPB1** with **R17 100 kΩ** pull-down; C12/C13 100 nF. The EXP_CS term matters: without it the expander write that clears LED_EN would itself reach the LEDs. Placed north of U3. **Chain order (2026-11-28, for the routing): a walk over the junctions** (`tile_netlist.LED_WALK`, `led_chain`): junction to junction along the vertical streets beside the SPI bundles, and along a row only where its lanes are open (band 2's lanes, rank 3/2, carry U4's chip selects and are closed even to a 0.2 mm line; the street between the centre junctions is full on both layers; U5's junction (4,1) is a dead end). It starts at the gate's junction (b3 SE) and ends at d3 SE, with two short out-and-backs; each junction's LEDs in their shortest order. Tiles without a walk fall back to row by row. The order is printed on the LEDs sheet |
| Diffusion / light path | **Decided: the plated slits** (row above). The LED's side-emitting lens sits against the outer rim's middle slit; the inner rim's slits get the light that spreads under the board. Earlier ideas (bare-fibreglass windows under the silk, reflector cups) are dropped. The separate session "LED light path without holes" is overtaken by this |
| NFC | The slits are copper rings (no net, each a tiny closed loop round its hole) 1.6 mm or more from the coil copper; they only dent the pours. LEDs identical on every square, ~7 mm from coil copper. Firmware sends no LED data during an RF exchange. **The LED 5 V must not bridge a pour slot** (it carries 100 nF at every LED): see *Power across the pour slots* |
| Power (user, 2026-11-28: cap at 0.5 A per tile) | **0.5 A per tile in total, readers included.** The +5V reaches the other three tiles through A1-D4's single +5V pogo pin (Xinyangze YZ85915058P-04025-02: 2 A rated, 50 mΩ, per LCSC), so that pin carries all three: 3 × 0.5 = 1.5 A (75 % of its rating). Readers per tile: one field on ≈ 180 mA driver max (DS14139 ISCR) + ~20 mA, 15 idle readers 4–10 mA each in Ready mode (µA in power-down) → **≈ 0.2–0.35 A**, so **the LEDs get ≈ 0.25 A per tile** with idle readers powered down (~7 LEDs at full white, ~20 at one full colour, all 63 at ~1/10 of one colour). Whole board ≈ 2.5–2.7 A with the master's ESP32 and audio: a **5 V / 3 A USB-C supply** for the full budget; on a laptop port firmware must cut further (option, not done: the USB-C CC1/CC2 lines to two ESP32 ADC pins, to read what the source offers) |
| LED 5 V (planned 2026-11-28; trial-routed on a copy only, **not on the tile**) | **Superseded on A1-D4 (2026-12-05) by the row *Ferrite beads at the LED +5V slot crossings* below; kept as the earlier plan.** **Never across a slot line west of a coil with caps on both sides** (*Power across the pour slots*), so the LED 5 V is split by band (the pour's comb teeth between two rows of coils): band 0 (the top row of LEDs) drops straight to the +5V run along the north edge; **band 1** is net `5V_B1` behind ferrite bead **FB1** at the west border; **bands 3 and 4 and band 2's east junction** are net `5V_B3`, fed from J2's +5V by **FB6** down the west border (the feed carries no cap until it reaches band 3, so crossing bands 1-2 rings nothing) and joined at their east ends in the strip along the east edge, east of every coil; band 2's other junctions are closed in by the reader rows (U4's chip selects run along them), so each has its own net and bead from the band beside it: `5V_B2A` (FB2), `5V_B2B` (FB3), `5V_B2D` (FB5) from 5V_B3, `5V_B2C` (FB4, the centre junction, also U7 and C12) from 5V_B1. Beads: **Murata BLM18KG601SN1D** (600 Ω at 100 MHz, 1.3 A, 0603, LCSC C85833, JLC Extended), on the LEDs sheet, positions in `tools/led_layout.json` "beads". All LED 5 V nets are global (`tile_netlist.LED_5V`, `LED_5V_ROOM`, `LED_BEADS`, `LED_GATE_5V`). In each band the 5 V is one tree (0.5 mm), never a loop. FB6 would see ~1.3 A only with every LED of the lower half at full white (the power budget gives the LEDs ~0.25 A per tile). A 5 V trunk down the east edge was tried first and dropped: the link lines from J3 fence that strip off on both layers between y 28 and 62. **The beads, these nets and the junction-walk chain exist only in `tile_netlist` and the scratch copies: the tile and its schematic still have the old chain and every LED on +5V. Don't run `make_led_sch.py` or `sync_root_sheet.py` on the real tile until the routing is applied with them** |
| Built on A1-D4 (2026-11-28) | `tools/place_leds.py` (LEDs, caps, slots, gate parts; fresh library load per part, or the copies share UUIDs), `tools/make_led_sch.py` (sheet `leds.kicad_sch` + its block on the root), `tools/sync_root_sheet.py` (U7, U8, R16, R17, C12, C13 and a note on the user's root sheet; U3 pin 2 → LED_EN), `make_boards.py` silk. **Copper moved to make room** (kept after the slots went): three GND stitching vias under LEDs removed (the island stitcher re-joined the one that needed it); C3 NW and D1 NE/SE +3V3 runs (they ran along the slot line) moved out to 21.2 mm from the coil centre; D3 NE's +3V3 dip round the MOSI tap raised 0.9 mm; B2's GND trace raised to y 126.44 (it is the only ground link of band 2's south strip and the ESP32 corner). **DRC 0 clearance errors, parity 0, ERC no errors**; 202 unconnected = the LED routing (chain, LED +5V, gate nets, 3 LED GND pads the pour misses); 9 more starved thermals. Backups `*.before-leds-20261128-135001.*`; slots removed and the silk restored with backup `*.before-noslots-20261128-172311.*` (DRC: 64 starved thermals, 21 silk-over-copper, 22 silk-overlap notes, 202 unconnected, parity 0). **Slits and 0.8 mm rims applied 2026-11-29** (`place_slits.py`, `run_make_boards.ps1 -SilkOnly`, a short GND trace at C942.2 that the slits had cut off; backups `*.before-slits-20261129-093835.*`, `*.before-octsilk-20261129-093849.*`): 0 clearance errors, 202 unconnected (the same LED items), parity 0, 83 starved thermals (+19, the slits dent the pour by some LED/cap pads; all still connected), 64 silk-over-copper (the LEDs' bottom silk over the slits' B.Cu rings, which are under mask: harmless), 22 silk-overlap |
| Routing trial (2026-11-29, on copies only) | `tools/led_prep.py` (a 3-via cell per LED: vias in front of DIN, VDD, DOUT, cap on the VDD line; nudges or the cap moved aside where copper is in the way) + `tools/led_jobs.py` → `spi_route/astar_route.py`. It routes the outer squares, but **not cleanly enough to apply**: 28 clearance errors, a few pour pieces cut off, and the **U3/U4 junction is over capacity** (LED_DIN, the gate nets, the chain in and out of the four centre LEDs and FB4's 5 V all have to pass between U3/U4's own fan-out and the bus lanes; the result wanders). **B3 SE (D603)** can't be reached at all: its pads are walled in by U3's bus taps and the link lines. **Second blocker (found 2026-11-29): the ground comb.** Each row of LEDs needs a 5 V and a data run along the whole row, and on whichever layer it runs it cuts that layer's pour tooth lengthwise: with the outer routing kept and the centre stripped, every reader's C<n>18 ground cap and dozens of pour pieces on both layers were left floating (25 GND unconnected). Fixing it needs per-band planning (which layer each run uses, GND stitching vias into every cut-off piece where it overlaps the other layer's pour; stitching is ring-free as long as no GND copper crosses a slot line), not a blind autoroute. **The user takes the LED routing over by hand** (2026-11-29, "if it's not possible just lmk and I'll figure it out"); the tile has the LEDs, caps and gate placed and no LED routing |
| U3 out of the centre (user, 2026-12-01: "rip it!", then "finish the vias ... make it neat ... apply it to the other tiles") | **Done on all four tiles.** U3 sits in the b/c street between b4 and c4 (A1-D4: 144, 63), **turned −90°** so its decoder pins face down the street (south edge, in lane order TILE_EN_N, DEC_A3 … DEC_A0) and its bus and gate pins face the gate; C10 between U3 and the gate (145.3, 57.3), R5 under U3's east end (147.6, 69.1); the LED gate (U7, U8, R16, R17, C12, C13) north of it at about (144, 52) (on every tile since the LED copy of 2026-12-05). U4 stays in the centre. **U3 → U4 bundle laid as straight lanes** (`tools/spi_route/u3_lanes.py`): B stubs to staggered vias under U3, then five parallel 0.15 mm lanes on F at x 144.68–146.12 (0.36 mm pitch) down the street to y 100–103, then short routed ends to the original U4-side stubs (one via each). EXP_CS and TILE_EN_N keep their old loop round the tile (U5 → east edge → south border → up the b/c street) and join U3 from the centre; a straight run east to U5 along the rank 4/3 street was tried and dropped (it passes over the c4/d4 readers' crystals on F and cut their C318/C418 ground vias). The old C10 ground remnant and U3.9's old +3V3 stub were removed. **Expander addresses changed** (see *Firmware*): A5-D8 6, E5-H8 7 (were 2, 3), because the copied strap layout ties pins 16 and 17 together and gives pin 15 its own net, which allows 0, 1, 6, 7. The other tiles got the move with `sync_from_a1.py --move-parts`, then `dangle_box.py` (gate copper they don't have), their own strap copper (`u3_straps_turned.py` on the turned tiles; E1-H4 routed) and three links the sync had dropped because A1-D4 differs there (E5-H8: a +3V3 B diagonal at (37, 88.5)–(25.7, 77.2), the +3V3 edge link (214.4, 150.2)–(202.75, 138.55), GND stitching via (80.55, 85); A5-D8: the +3V3 edge link + via at (66.8, 138.2), GND via (90.38, 85)). **After any future `sync_from_a1.py` run, redo the strap pins and check those links.** DRC on all four: no clearance errors, parity 0; E1-H4, E5-H8, A5-D8 0 unconnected; A1-D4 192 (its LED routing). Backups `*.before-u3move-20261201-182613.*` |
| LED data chain routed (2026-12-02, user: "make sure the LEDs are laid out with geometrical consistency around each of the coils ... Use the ones I routed as a reference and rout the rest of the board"; comm signals only, power later) | **On A1-D4: 59 of the 63 data links routed**, on the chain the tile already has (LED_DIN → b3 SE → b2 NE → c2 NW → … → a4 NW; `LED_WALK` in `tile_netlist` is not on the tile). Every LED and cap moved to one standard place per corner (taken from the user's hand-routed ones), and each link built from the same stubs: DOUT leaves NW-west / NE-north / SE-east / SW-south, DIN enters NW-north / NE-east / SE-south / SW-west, stubs on the lane 22.64 mm from the coil centre and through-runs on the lane 21.83 mm (in front of the LED, just outside the outer slits' copper; `ledgeo.UL`, `UL2`; this row said 21.69 until 2026-12-05, which was wrong), B lanes outside the 36 mm octagon and F lanes outside the 42 mm one, 45° corners following the octagon. **Checked 2026-12-05** (after the NW-corner re-lay): b3 NW's DOUT, a2 NW's DOUT, a3 NE's DIN and a2 SW's DOUT follow the pattern; off it are c2 NW's DIN (LD02, the user's jog), a4 SW's DOUT (LD62, lane 22.36), b3 SW's DOUT (LD32, lane 21.91 with a jog to 22.60) and a3 SW's DIN (LD59, runs back behind the LED to a via); the NW DINs of a4, b3 and a2 come in from the west on the 21.83 lane (the chain runs SW → NW inside the square) with a 0.44 mm chamfer instead of 0.3. **Ground-comb rule learnt here: an LED B lane must not cut a band's ground neck or the east spine**: LD47 and LD45 hop to F under the reader taps, LD28 and LD16 run their band-2 stretches on F, LD10/14/18 hop over the +3V3 rows, LD44 takes a niche lane at x 238.3; every pour piece the lanes cut off is rejoined by a GND stitching via (14 added, one per cut piece, inside one band, so ring-free). C9 (U5's decoupling) gets its own GND trace and via into the F pour, beside its +3V3 trace. Found on the user's board and fixed by a stitch: the a3 reader's ground (U501) was floating. **Not routed (need a decision, picture `Tile A1-D4-led-open-links.png`):** LED_DIN, LD01 and LD02 (the chain's first three hops: since U3 and the gate moved north, the gate sits 60 mm from b3 SE; **b3 SE (D603) and b2 NE (D1002) are walled in on both layers** by U4's west fan-out and the ground run at y 125.4, so nothing reaches them without moving bus copper) and **LD22** (c2 SW → b2 SE: the b/c street south of the centre is closed, the F bus bundle at x 138.5–149 and the B +3V3 run at x 148 / x 140.3 fence it; the router only finds a 60 mm U-turn with 4 vias that clashes with EXP_CS). **The user's 4 netless B tracks** at (20.6, 144.1)–(78.9, 178.1) are still there (2 `track_dangling`). Applied to the tile 2026-12-02 (backup `*.before-ledroute-20261202-113002.*`): 0 clearance errors, parity 0; unconnected = 128 +5V and 43 LED GND pads/caps (the power pass) + those 4 links. Scratch tools: `gconn.py` (ground clusters), `autostitch.py` (one stitch via per cut-off cluster), `ccrender.py`, `lz.py` (see `Projects/KiCad/projects/Chess/NOTES.md`) |
| Centre junction findings (2026-12-02, user: try reworking U4's west fan-out; stopped at the usage limit, nothing changed) | **U4's fan-out is only one of the walls.**
  - **On F:** the SPI bus (MISO, MOSI, RD_RESET, SCLK, EXP_CS) bends west round U4 to reach b3's reader taps (vias at x 131–134, y 122–125). It runs along b3's SE side and b2's NE side at u 21.2–24 from the coil centres, which is right over D603 and D1002, so no via can land at either LED.
  - **On B, behind D603:** the RD_RESET via (136.6, 112.45) with R15, C643, and the +3V3 via (134.3, 115.1). The LINK lanes run at y 114.8, just off its DIN.
  - **On B, behind D1002:** the BSS fan (BSS_B2 at x 137.3, 1.2 mm from DIN) and C1042. The GND trace at y 126.44 cuts its front lane to the NW.
  - **So each LED has one open direction on B:** D603 to the NE, up b3's E side (x 140.7, free up the north street); D1002 to the SE, down b2's E side (x 140.7, free to b2's SE corner, 0.7 mm west of BSS_B2). Both of an LED's links would have to leave that way as a pair of front lanes (u ≈ 21.3 and 21.7).
  - **Chain order that fits:** LED_DIN (down the street on B) → b3 SE → b3 NE, and b2 SE → b2 NE → b1 NE (taking over LD23's run). That frees c3 NW / c3 SW / c2 NW (D701, D704, D1101), which then need new places in the c-file run, so it is a re-plan of about eight links round the centre column.
  - **LD22:** the street is closed on both layers from y 135 to 150. At y 155–170, B holds only BSS_B2 (x 141.38, down to y 172.95), +3V3 (x 148, then diagonal) and LD23 (x 138.14), but F carries the whole bus (x 137.8–150.4, LD21 at 150.4). A possible opening: BSS_B2 could hop to F in the gap between EXP_CS (140.4) and BSS_B1 (142.0) at y 160, freeing B. D1104 and D1003 each have their cap behind and a neighbouring link in front, so their stubs need care too. |
| LED power, easy part (2026-12-02, user: "give the power routes a shot? Connect what seems easy, I can take care of the rest later") | **Applied to A1-D4** (backup `*.before-ledpower-20261202-173614.*`): 0 clearance errors, parity 0. Picture: `Tile A1-D4-led-5v.png` (green = fed, orange = not yet, numbered islands).
  - **Every LED's VDD joined to its 100 nF cap** (63 short 0.3 mm B tracks), and **every LED/cap GND pad tied to the main ground** by a short B track into the pour or a via into the other layer's pour (one per pad, inside its band), except **b2 NW (D1001/C1041) and b1 SW (D1404/C1444)**, whose pour pockets have no main pour within 3 mm.
  - **+5V between LEDs (0.4 mm, router):** the two LEDs on each side of a junction across the file street, and each junction's upper pair to its lower pair (one via where it hops to F). **No new slot crossings** (every job had the four slot lines as walls; checked). Ground cut off by the new runs was rejoined with stitch vias, one per piece, inside its band (28 GND vias in all).
  - **Fed so far: 9 LEDs** (the 7 along the north edge, dropped to the north +5V trunk at y 22.1, and a4 SW / a3 NW, joined to the west +5V by U2 inside band 1). **54 LEDs in 26 islands wait for feeds**: band 1 east of a4 (junctions x 94, 144 with the gate's U7/C12, 194, and the east edge), and all of bands 2, 3 and 4, which have no +5V of their own: they need the planned beads (`LED_BEADS` in `tile_netlist`, not on the tile or schematic yet) or another feed. Left alone: the centre junction (144, 120: U4's fan-out) and the east-edge corners (x 244: the spine must stay whole; a run there cut the d3 reader's ground off).
  - Also removed: 20 exact duplicate tracks (the RFI1 stubs doubled on every square by the 2026-11-21 via-move copy, and 2 LINK_SCLK pieces).
  - Scripts in `tools/led_route/`: `pw1.py` (VDD-cap links + GND pad ties), `pw2.py` (router jobs), `rm5.py`, `dedupe.py`, `slotx.py` (slot crossings + +5V islands), `p5pic.py` (the picture) |
| LED power, the user's pattern (2026-12-02/03, user: "made some additions to the layout, can you spot these differences and keep going with the same ideas I introduced?") | **The user's additions:** LED_DIN routed from the gate (F round U3, down x 132.4, B down the b/c street at x 139.5) into b3 SE (D603) from the north; the gate's +5V (C12) fed straight up the b/c street at x 146.12 to the band-0 pair; a +5V line down the a-file's west street at x 46.6, 1 mm outside the LD60 data lane, from the west +5V into band 2; **F hops along the junction row at the bottom of the corridor** (y 124.1 band 2, y 173.4 band 3) with 45° ends to vias by the lower LEDs; x 90.5 from band 3 down to band 4 beside a1's octagon; band 4 along the south border (B, y 229.1); small ground and bus nudges to make room.
  - **Continued the same way and applied** (backup `*.before-ledpower2-20261203-000714.*`; 0 clearance errors, parity 0; picture `Tile A1-D4-led-5v.png`): **49 of 63 LEDs fed.** Street runs crossing a slot line as one straight segment: a/b street x 97.3 (band 0 → a/b junction of band 1), c/d street x 197.6 (band 1 → band 2, and band 4 → band 3), a-file west street x 46.8 beside the data lane (band 2 → band 3, as the user's x 46.6); F hop at the corridor bottom gate → c/d junction (band 1); band 4 along the rank-1 bottoms on F under the reader cells, west to east. The +5V is a tree (no closed loop: `loops.py`).
  - **Still unfed (14 LEDs):** east edge d4 SE / d3 NE, d3 SE / d2 NE, d2 SE / d1 NE (their verticals run in the east spine and cut it: the band-2 one cut the whole south half off, so it was removed); the centre: b3 SE, b2 NE, c3 SW, c2 NW; the (144, 170) group (c2 SW, b1 NE, c1 NW) and b2 SE: **a feed up the b/c street at x 147.6 routed but shut band 3's a/b-file ground in** (with the user's x 90.5 run the a2 and b2 readers had no way to the main ground left), so it was removed.
  - **Ground lessons:** the F corridor between two coil rows passes under the upper coil's lead "V" (its tip at the coil's x, row − 1); an F hop through the middle of the corridor closes it (the a-file band-1 hop cut U2's whole band-1 west off), so hops go at the corridor bottom, as the user's do. In band 1 the corridor bottoms are full of reader parts on F, so band-1 groups are fed down the streets instead. The user's x 90.5 run (with the y 179 link) and x 146.12 run each cut a ground piece off; each was rejoined with one stitch via inside its band. Ground: all on the main pour except the old b2 NW pocket (C1041).
  - **Slot crossings by the LED +5V now:** y 45 at x 97.3 and 146.12; y 95 at x 46.6 and 197.6; y 145 at x 46.8; y 195 at x 90.5 and 197.6 (plus the old west-edge ones). Each has LED caps on both sides, so by *Power across the pour slots* each wants a bead in that straight segment (the FB plan of 2026-11-28 is otherwise superseded by this layout). **Not decided.**
  - Scripts: `pw3.py` (these jobs), `loops.py` (closed loops in a net), `bdiff.py` (what changed between two boards); the router's netbox terminals were fixed (several boxes in one terminal used to keep only the last) |
| A1-D4 check (2026-12-04, user: "think i finished routing A1-D4, is anything missing?") | The user routed LD01, LD02, LD22 and more +5V by hand (saved 2026-12-04 21:30). Checked on a copy (DRC with parity, ground clusters, +5V tree): **0 clearance errors, the +5V is a tree, but not finished.** (1) **Ground cut off** in bands 2 and 3: the a3, b3, a2, b2 and c2 reader areas and the ESP32 corner (GND unconnected 9). Causes found by undoing one change at a time: the east-edge +5V on B (x 239.35, y 132-154) cuts the spine; LD22's B run along y 183.7 under b1 NE / c1 NW closes the last B gap between the b and c files in band 3; and three +5V F corridor runs (b3 SW to b3 SE at y 122.3, the c3 SW to c2 NW jog at x 158.8, d2 to d1 NE at y 172.45) cut the band's F pour where it was the only path (under a coil's lead V). Undoing all the +5V changes restores every reader's ground. (2) **9 LEDs unfed**: d4 SE, d3 NE, d3 SE (east-edge stubs) and the centre group D704, D1101, D1104, D1003, D1402, D1501 (12 mm gap at y 115.2, x 139.3-151.2). (3) A **lone slit** at (59.8, 28.9) (a4's inner NW side) is a footprint with no reference: parity's only item. (4) The user's 4 netless B tracks are still there. LED pockets off ground: C1041 (b2 NW, old), D1101/C1141, D1402/C1442. Picture: `Tile A1-D4-missing.png`. The other tiles wait for A1-D4 to be clean, since they copy it |
| A1-D4 fixes (2026-12-04, user: "fix A1-D4's ground cuts and unfed LEDs ... let me know if any requires excessive routing"; applied after the user's 22:09 save, backup `*.before-gndfix-20261204-222759.*`) | **Fixed:** (1) the c2 reader's ground: the d-file band-3 +5V F run under the d2 coil (y 172.45) ran just under the user's +3V3 F join at y 173.25 and walled the corridor; it now runs **below** the +3V3 (y 174.6, 45° ends, 0.4 mm). (2) The ESP32 corner / band 2 west / U4-east ground: the c-file +5V F jog (153.5, 117.5)–(158.8, 122.8)–(153.6, 128.7) removed with its via; it only joined LEDs inside the unfed centre island. (3) The lone slit at (59.8, 28.9) folded into SL1 (parity 0). (4) One GND via at (103.0, 114.5) joins the a3 and b3 pieces to each other. **Result:** 0 clearance errors, parity 0, 7 unconnected, 56 of 63 LEDs fed, +5V a tree. **Left, not straightforward (user's call; magenta in `Tile A1-D4-missing.png`):** (A) **LD22's B run** (130.7, 177.7)–(135.35, 183.7)–(149.45, 183.7)–(150.6, 182.55) closes the last B gap between the b and c files in band 3, so the **a2/b2 reader area** has no ground: re-route LD22 or find a GND bridge (no clean spot found). (B) **The b3 SW → SE +5V F run** (102.5, 110.4)–(114.4, 122.3)–(126.3, 122.3)–(127.3, 115.8)–(134.2, 113.9) crosses the whole corridor under b3's lead V, so the **a3/b3 readers** have no ground: remove it and feed b3 SE / b2 NE another way (e.g. +5V beside LED_DIN from the gate, a new slot crossing that wants a bead). (C) **7 LEDs unfed:** d3 SE (its feed would be an east-edge vertical in band 2, which cuts the spine) and the centre group D704, D1101, D1104, D1003, D1402, D1501 (the 12 mm gap at y 115.2, x 139.3–151.2 is walled). (D) LED ground pockets off the pour: C1041 (b2 NW), D1101/C1141, D1402/C1442, C1541. Tools: `tools/led_route/revert.py` (undo the user's changes on chosen nets, optionally in a box, to find which run cuts what), `rmx.py` (remove tracks in a box) |
| A1-D4 after the user's 23:01 save (2026-12-04, user: "how are we looking now?") | The user rerouted LD22 down to y 194.9 (a2/b2 ground back), added ground stitches round the centre (ESP32 corner back), joined every LED ground pocket, put the b3 SW → SE +5V's west half on B (0.15 mm, y 121.89) and re-added the c-file jog (x 159.1). The b3 run still cut the a3/b3 readers: its F part hopped up at (114.4, 121.89) and ran at y 122.2, right in the **neck under b3's coil-lead via** (/B3/AGD at 115.24, 121.15). The GND pour keeps **0.5 mm** from other copper with a **0.25 mm** minimum width, so that neck (via bottom + 0.5 to the LINK lanes at y 123.2 − 0.5) is only ~0.68 mm deep: any F run through it at 0.3 mm or more closes it. **Fixed and applied** (backup `*.before-neck-20261204-231525.*`): the B part now ends at a via at (110.6, 121.89), west of the neck, and the F part runs **0.15 mm at y 122.83** (0.22 mm above LINK_MISO) to (126.6, 122.83) → (127.3, 122.13) → (127.3, 121.3); one GND stitch via at (112.09, 121.54) for C617/C618; the dangling via (102.5, 110.4) and its stub from D604.2 removed. **Now: 0 clearance errors, parity 0, every GND piece on the main pour, +5V a tree, 56 of 63 LEDs fed; 2 unconnected = the 2 unfed islands** (`Tile A1-D4-missing.png`): (1) the centre six, D704, D1101, D1003, D1104, D1402, D1501, behind the B gap at y 115.2 (x 139.3 → 151.2), walled on B by the diagonal (144.6, 111.4)–(139.7, 116.3) and on F by the verticals at x 140 and 144.6; (2) d3 SE (D803), whose feed from d2 NE (C1242) would be a B vertical in the east spine. Still there: the user's 2 netless B tracks ((78.9, 178.1), 0.17 mm; (27.5, 144.1), 6.9 mm) |
| Centre +5V (2026-12-05, user: "try the centre gap") | The centre six (D704, D1101, D1003, D1104, D1402, D1501) fed from b3 SE's via at (139.3, 115.2) without moving any copper: B 0.4 mm up-right to a via at (141.3, 113.2) (in the B pocket above the +3V3 diagonal (139.75, 116.35)–(144.75, 111.35)), a 45° F hop to a via at (143.0, 114.9) through the free F column between TILE_EN_N (x 140.13) and the GND trace (x 143.75), then B up-right parallel to the +3V3 diagonal to (145.7, 112.2) and east along y 112.2, 0.55 mm above U4's decoder vias, onto C744.1 (151.43, 112.69). Applied (backup `*.before-centre5v-20261205-084259.*`): 0 clearance errors, parity 0, ground whole, +5V a tree, **62 of 63 LEDs fed**. Left: **d3 SE (D803)** and the user's 2 netless B tracks |
| d3 SE +5V, A1-D4 LED power done (2026-12-05, user: "try d3 SE") | D803 fed from d2 NE's +5V via (237.0, 128.15) on **F**, so the B spine and band 2's only B link to it (the window x 236–244, y 120–127 under the LINK vias) stay whole: B stub from C843.1 to a via at (236.2, 113.6), then F 0.3 mm down x 236.47, between the LINK vias (x 235–235.8; 0.22 mm) and LD45's F lane (x 236.94; 0.22 mm), and a jog west round LD45's via (236.94, 126.43) into the existing via. (The corridor route under d3's coil leads is closed by the user's GND bridge at y 121.77.) Applied (backup `*.before-d3se-20261205-085103.*`): **all 63 LEDs fed, 0 unconnected, 0 clearance errors, parity 0, every GND piece on the main pour, +5V a tree.** `Tile A1-D4-missing.png` deleted (nothing missing); `Tile A1-D4-led-5v.png` is current. The user's netless B chain (4 segments, (78.9, 178.1) to the west edge at (20.6, 144.1)) deleted at the user's word the same day (backup `*.before-netless-*`): **DRC 0 unconnected, only starved-thermal and silk notes left**. Left on A1-D4: the bead decision at the LED +5V slot crossings |
| Ferrite beads at the LED +5V slot crossings (2026-12-05, user: "add beads yea, but keep their placement as geometrical as much as possible ... only on the bottom layer") | **8 beads FB1–FB8 on A1-D4**, Murata **BLM18KG601SN1D** (600 Ω at 100 MHz, 1.3 A, 0603, LCSC C85833, `ChessBoard:L_0603_1608Metric`), one at every LED +5V crossing of a slot line west of a coil, **on the bottom, each centred on its slot line at the run's x, pads along the run**: FB1 (97.3, 45), FB2 (146.12, 45), FB3 (46.8, 95), FB4 (197.6, 95), FB5 (46.8, 145), FB6 (147.8, 145), FB7 (90.5, 195), FB8 (197.6, 195). The crossing track was split onto the pads, so no new routing, except FB6: that crossing was on F, so it gets a via 2 mm each side of the bead. To make FB3 and FB5 sit alike (and FB3 clear the speaker's courtyard), both a-file west +5V runs are at x 46.8 (the user's y 95 run moved 0.2 mm east) and both data lanes LD60/LD58 at x 47.6 (LD58 moved 0.1 mm east). **Each fed run is its own net `5V_FB<n>`** (pad 1 on the feeding side): FB1 band 1 a/b junction; FB2 the gate (U7, C12) and band 1 east, which feeds FB4 (band 2 c/d junction); FB3 band 2 west and centre, which feeds FB5 (band 3 west), FB6 (the (144, 170) group); FB5 feeds FB7 (band 4), which feeds FB8 (band 3 c/d). 11 LEDs stay on +5V (band 0's seven along the north edge, a4 SW / a3 NW by U2, d4 SE / d3 NE at the east edge), 52 sit behind beads; band 3 east is behind four in series (~0.15 V drop at the 0.25 A LED budget). On `leds.kicad_sch`: the 52 LEDs' and caps' 5 V labels renamed, FB1–FB8 with PWR_FLAGs and a note in a row under the LEDs; on the root sheet only U7.5 and C12.1 relabelled `5V_FB2`. Applied (backup `*.before-beads-20261205-090845.*`, board and both sheets): **DRC 0 unconnected, 0 clearance errors, parity 0; ERC unchanged; ground whole; every 5 V net a tree; no LED 5 V run crosses a slot line west of a coil any more** (left: the main +5V at the west edge, task 5, and two east-edge crossings that enclose no coil). Firmware tile map unchanged. Picture `Tile A1-D4-led-5v.png` (beads yellow). Scripts `tools/led_route/fb_place.py`, `fb_nets.py`, `fb_sch.py`. `tile_netlist`'s `LED_BEADS`/`LED_5V` (the 2026-11-28 FB1–FB6 plan) are stale like `LED_WALK`: don't run `make_led_sch.py` on A1-D4 |
| Copied to E1-H4, E5-H8, A5-D8 (2026-12-05, user: "finish the other tiles") | **LEDs, caps, slits, LED routing, beads and the gate on all three**, as images of A1-D4 (E1-H4 = A1-D4 shifted 24 mm west; E5-H8 = turned 180°, (264 − x, 264 − y); A5-D8 = (288 − x, 264 − y); on the turned tiles a corner k becomes (k + 1) % 4 + 1, NW↔SE, NE↔SW), from copies, applied with backups `*.before-leds-20261205-190037.*` (board and root sheet). Each tile has 63 LEDs, none at its own J3 corner: **E1-H4** e4 NW (D101/C141 left out; h4 NE's D402/C442 added, chain renumbered from LD43), **E5-H8** e5 SW (D1304), **A5-D8** d5 SE (D1603/C1643 left out; a5 SW's D1304/C1344 added, renumbered from LD43). Slits: E1-H4 446 (the NW J3 corner loses only 2), E5-H8 and A5-D8 442. Beads FB1–FB8 sit at the images of A1-D4's crossings; **E1-H4 adds FB9** at (22.8, 45) on e4's slot line: J3's +5V runs down x 22.8 through FB9 (net 5V_FB9) to e4 SW / e3 NW (D104, D501) and on to FB3. **E1-H4's own fixes:** its north +5V (J3 → U2, which ran on B at y 26.6 right through the band-0 LEDs) now drops to F at (37, 26.6), runs at y 24.356 under the link lanes to x 206.5 and on B at y 24.356 to the east +5V at x 228 (the B north strip above the LED lanes stays 3 mm wide where it meets the spine); band-0 pairs drop to it at x 77.2, 127.2, 177.2 as on A1-D4; h4 NE / h4 SE / h3 NE are fed from the east +5V by a B run at y 36.25 and F down x 216 (A1-D4's d4 SE feed); the +3V3 from U2 jogs north to y 125.55 round h2 NE's LED, cap and LD46 via (h2 NE's ground then needed a tie and a via at (209, 127.233)); U3's address strap put back to E1-H4's own (the sync had brought A1-D4's); LINK_MISO's last hop moved off R13's +3V3; 3 stitch vias. A1-D4 itself got a small re-lay of a few NW-corner LED stubs (LD02, LD32, LD33, LD58, LD59, LD62), two 5 V pieces and two GND vias during the copy (backup `Tile A1-D4.before-nwlanes-20261205-142457.kicad_pcb`). **Schematics:** the three root sheets regenerated with `make_tile_sch.py --root-only` (now with U7, U8, R16, R17, C12, C13 and U3.2 = LED_EN; `tile_netlist.LED_TILES` holds all four tiles and `LED_GATE_5V` is 5V_FB2 everywhere, A1-D4 included), and each `leds.kicad_sch` written **from the board** by `tools/led_route/led_sch_board.py` (parts, chain order and bead nets read off the pads; `tile_netlist.led_chain`/`LED_BEADS` don't describe these tiles). Front silk redrawn (`-SilkOnly`, 0.8 mm rims). **Result on the real tiles:** 0 clearance errors, schematic parity 0, ERC no errors, ground whole, every 5 V net a tree; E1-H4 0 unconnected. **One LED pair on each turned tile had no +5V after the copy**: E5-H8 e6 SW / e5 NW (D904, D1301, x 28.75, y 185–203) and A5-D8 a6 SW / a5 NW (x 52.75), the images of A1-D4's d4 SE / d3 NE, which J3's +5V fed from the east edge (these tiles' J3 is elsewhere). **Also found (2026-12-05): the copy left 5V_FB8 crossing the y 119 slot line with no bead** on both turned tiles (E5-H8 x 24.65, A5-D8 x 48.65): it is A1-D4's east-edge run at x 239.35, which encloses no coil there, but a 180° image puts the east strip on the west edge, west of every coil in the row. The check after the copy used A1-D4's slot rows, so it missed it: check each tile against its own rows (y 69/119/169/219 on the north tiles). **Both fixed** (2026-12-05: routed on copies while the user was away, then applied at the user's word, backups `*.before-pairfeed-20261205-205859.*` (board) and `leds.before-pairfeed-*` (sheet)): **FB9** on the y 119 crossing (the copper south of it, e7 SW / e6 NW's LEDs, becomes 5V_FB9); D904's DIN via moved straight behind its pad (u 24.70), which frees the strip; a **0.4 mm B run** from e6 NW's 5 V via (27.8, 150.4) down x 24.9, 0.8 mm outside the LED lane at x 25.7, with **FB10** on the y 169 slot line, then 45° onto the pair's via (5V_FB10). A5-D8 is the same 24 mm east. On both tiles: 0 clearance errors, 0 unconnected, parity 0, ERC no errors, ground whole, every 5 V net a tree, no LED 5 V slot crossing left, all 63 LEDs fed. The pair sits behind six beads (FB3, FB5, FB7, FB8, FB9, FB10), ~0.2 V drop at most. Scripts `tools/led_route/pairfeed.py` then `pairnets.py` (own process), refill, `led_sch_board.py --force`. `Tile <name>-led-5v.png` refreshed (all green). |
| Next | **All four tiles' LEDs are fed (2026-12-05).** STEPs for the base pockets and the JLC order files, **once all four tiles are ready** (user, 2026-12-05). Finish: lead-free HASL (decided). **JLC order files written 2026-12-06** (see *Order files*); the STEP export is left |

### Order files (2026-12-06)

User, 2026-12-06: "for each tile board, a zip folder for the gerbers and keep a separate folder for BOM
and CPL files". `tools/fab_tiles.py` (KiCad's Python; no argument = all four) writes, from a refilled
temporary copy, into **`PCBs/product/Tile <name>/fab/`** (rewritten each run, refuses while KiCad has the
tile open):

- `Tile-<name>-gerbers.zip`: F/B Cu, Paste, Silkscreen (soldermask subtracted), Mask, Edge.Cuts, and the
  Excellon drills, PTH and NPTH apart, absolute origin, mm. The slits are plated G85 slots ("alternate"
  oval mode, as JLC asks): 442 per tile, 446 on E1-H4. PTH tools 0.3 (vias), 0.5 (slits), 4.5 (holes).
  **JLC settings for them (user asked, 2026-12-06):** every via is 0.3 mm hole / 0.6 mm pad, so "Min via
  hole size" is the standard **0.3 mm** (smaller costs more for nothing); **via covering Tented**, not
  Plugged or filled, so no mask ink ends up in the 0.5 mm slits (written in each README).
- `BOM-CPL/Tile-<name>-BOM.csv` (Comment, Designator, Footprint, LCSC Part #), `-CPL.csv` (Designator,
  Mid X, Mid Y, Layer, Rotation) and a `README.txt` with the order settings: 224 × 224, 2 layers, 1.6 mm,
  black mask, white silk, lead-free HASL; **"Remove Mark"** so JLC prints no order number on the art;
  bottom-side assembly. The BOM and CPL hold the same parts: A1-D4 735 on 36 lines (J2, the USB-C, joined
  on 2026-12-15), E1-H4 715,
  E5-H8 and A5-D8 716 (31 lines). Left out: the slits, coil pads, holes, link pads, JP1, and on A1-D4
  one part **the user hand-solders**: **U10, the ESP32-S3
  module** (user, 2026-12-06: "Hand-solder U10", because JLC places it only with Standard PCBA, which
  raised the price a lot; buy it at Mouser 356-ESP32S3WRM1N16R8 or LCSC C2913202). JLC still pastes
  U10's pads, its big ground pad included, so the hand-soldering starts from tinned pads.
- **The CPL is in JLC's own terms** (user, 2026-12-06, from JLC's placement preview: "Can you edit it to
  match what JLC should do instead?"). KiCad's position export put the ICs 90° or 180° off, the side LEDs
  turned and 0.57 mm off their pads, and every bottom part at 45° (the LED caps) across its pads. JLC
  places its own footprint for each LCSC number and reads a bottom-side angle counter-clockwise as seen
  from below, so each row is `R = (180 − θ + α) mod 360` at JLC's footprint origin (Gerber frame x, −y),
  with θ KiCad's orientation and α and the origin per LCSC number in **`tools/jlc_rotations.json`**,
  made by `KiCad/tools/jlc_fit.py fit` from JLC's pads in **`tools/jlc_footprints.json`**. The rule
  fitted all 14 parts readable in the preview. `fab_tiles.py` then runs `jlc_fit.py check`, which places
  JLC's footprints the way JLC reads the CPL: **0 misplaced on all four tiles**, worst pad 0.29 mm (JLC's
  pads differ a little from ours). A part with no entry stops the run. Not fetched from JLC, so assumed:
  C883487 (270 nH; JLC has no footprint for it, entered as a plain 0603) and six passives (copied from
  the same-size ones). **Look at JLC's placement preview again after uploading the new CPL.**
- **Every BOM line has an LCSC number** (user, 2026-12-06: "look up LCSC numbers for those lines and add
  them to the BOMs"). Parts with an `LCSC` field keep it; the 22 value + footprint pairs that had none (the
  reader cell copied from the 2×2 test board, the root passives, ST25R100, crystal, AP7361C) come from
  **`tools/jlc_parts.json`** (read by `jlc_parts.py`; `fab_nfc_test.py` uses it too), looked up on JLC on
  2026-12-06. **`fab_tiles.py` exits with an error if any line is still blank**: add the pair to the JSON.
  Rules used: JLC Basic where one fits; C0G/NP0 50 V for the RF, matching and crystal caps; 10 µF 25 V on
  5 V, 2.2 µF 6.3 V only on the readers' 3.3 V. **Extended (a loading fee each per design):** 130 p
  (C576705), 150 p (C106998), 270 p (C107003), 270 nH Murata LQW18CNR27J0ZD (C883487, 160 mΩ, 750 mA),
  2.2 Ω (C25101, 62.5 mW), AP7361C-33E-13 (C500795, **216 in stock**, 10 needed for two sets), ST25R100-CMET
  (C29603415, 1,307 in stock, 128 needed), NDK NX2016SA 27.12 MHz CL 10 pF (C3008209). The 2×2 test board's
  hand-matched parts aren't recorded, so these may differ from what's on it (the 270 nH most of all).

### Power across the pour slots (found 2026-11-28)

The pour on every tile is a comb: each row's slot line (coil centre height, from the west edge through every octagon) splits the pours, and the bands meet only at the **east spine**. A **power net with decoupling caps on both sides of a slot line** (+3V3, +5V, +3V3_ESP) is ground at 13.56 MHz (a 10 nF cap is ~1 Ω), so where it crosses a slot line it closes a loop through the pours round **every coil east of the crossing**: the shorted turn the slots exist to prevent. Not measured or simulated yet; the loops are larger than a ring at one coil, so the effect should be smaller, but it differs from square to square.

| Where | Crossings (west of the coils they enclose) |
|---|---|
| All four tiles | +3V3 between the tile's 2nd and 3rd file on two rows (A1-D4: x 144.8 row 3, x 148 row 2 → c3, d3, c2, d2 enclosed). Copied with the A1-D4 sync |
| A1-D4 | +5V at the west edge across row 4's slot (a4–d4), +3V3_ESP across row 3's (a3–d3) |
| A5-D8 | +3V3 near the west edge across rank 8's slot; +5V at the west edge across ranks 6 and 5 (the A5-D8 west GND bridge is the documented ring-free exception) |
| E5-H8 | +3V3 near the west edge across rank 8's slot |
| A1-D4 LED +5V (2026-12-03; **beaded 2026-12-05**) | y 45 at x 97.3 and 146.12; y 95 at x 46.8 and 197.6; y 145 at x 46.8 and 147.8; y 195 at x 90.5 and 197.6: **a bead (FB1–FB8) sits in each**, on the bottom, centred on the slot line (see *LEDs* → *Ferrite beads*) |
| E1-H4, E5-H8, A5-D8 LED +5V (2026-12-05) | The images of A1-D4's eight, each with its bead FB1–FB8; E1-H4 also FB9 at (22.8, 45) (J3's +5V to e4 SW / e3 NW). The other crossings `slotx.py` lists there are east of every coil (E1-H4's own +5V down the east border at x 228, the LED feed at x 216, 5V_FB8's image at x 215.35). **On E5-H8 and A5-D8, 5V_FB8 crosses y 119 at x 24.65 / 48.65 with no bead** (A1-D4's east-edge run, mirrored to the west edge); FB9 there since 2026-12-05, and FB10 at (24.9, 169) / (48.9, 169) for the new pair feed |
| 2×2 test board | +3V3 across row 1's slot between A1 and B1: **B1 is enclosed, A1 is not** — a free A/B check (VNA or the reader's antenna amplitude measurement); B2's brown-out is not explained by it (B2 is not enclosed) |

Fixes: a **ferrite bead** (high impedance at 13.56 MHz, e.g. ~600 Ω at 100 MHz, 0603, ≥ 1 A) in series at each crossing, or reroute the crossings into the east spine. For the main power nets above the user closed the task on 2026-12-05 (no beads or reroute planned). **The LED 5 V follows the rule** (2026-12-05, A1-D4): eight beads FB1–FB8, one per crossing, see *LEDs* → *Ferrite beads* (the six-bead plan of 2026-11-28 is superseded). On A1-D4 the east spine can't take a 5 V trunk (J3's link lines fill it on both layers from y 28 to 62).

### Candidate parts: where everything is and where it stands

*Last checked 2026-11-15.* **Since 2026-12-06 the chosen parts are on the
piece PCBAs (see *Piece PCBAs*): rook 16PX10000MEFC16X31.5, knight 7447075;
the table below is the early test-board survey.** Keep this section current: update it whenever a
part is added, dropped, assigned to a piece, or its files or findings change.

There are 6 candidate parts, all from the DigiKey "Chess" list. No
quantities are set and none is assigned to a piece yet.

**Where each part's files are** (`<part>` is the manufacturer part number,
paths are under `Chess Board/PCBs/`):

| What | Where |
|---|---|
| STEP model as downloaded (inbox) | `lib/inbox/<part>.stp` |
| Vendor symbol (inbox) | `lib/inbox/<part>.kicad_sym` |
| Vendor footprint (inbox) | `lib/inbox/footprints.pretty/<footprint>.kicad_mod` |
| STEP model KiCad uses | `lib/ChessBoard.3dshapes/<part>.step` |
| Symbol KiCad uses | `lib/ChessBoard.kicad_sym`, symbol named `<part>` |
| Footprint KiCad uses | `lib/ChessBoard.pretty/<footprint>.kicad_mod` (names in the table below) |
| Piece test board | `test boards/piece boards/<part>/<part>.kicad_pro` and `.kicad_pcb` |
| 3D renders | `test boards/piece boards/<part>/<part>-iso.png` and `-top.png`; all six side by side in `test boards/piece boards/pieces-overview.png` |
| 3D model position fixes | `tools/pieces.json`, keyed by `<part>` |
| Generated status table | `test boards/piece boards/STATUS.md` |

All 6 parts have every file above. The one exception is
SHBC24W-2R1B0065V, which has no vendor symbol or footprint.

**Status of each part:**

| Part | Maker, DigiKey PN | What it is | Looks (placed size from the STEP model) | Footprint in `ChessBoard` | 3D model | Pads on the 12.7 mm disc |
|---|---|---|---|---|---|---|
| 16PX10000MEFC16X31.5 | Rubycon, 1189-1125-ND | Electrolytic capacitor, 10,000 µF, 16 V, radial. **Rook candidate** | Tall dark-red can, 16 mm Ø × 31.5 mm, top at ~33.5 mm | `CAP_PKPZ_16X31P5_RUB` (Ultra Librarian) | Correct as supplied | **Fit**: 7.5 mm lead pitch, 9.1 mm pad span |
| 7447060 | Würth, 732-1430-ND | WE-FI toroidal line choke, 300 µH, 2 A | Toroid ~20 mm Ø × 11 mm thick, ~19 mm tall. STEP has no colours, so it renders plain white | `L_Wurth_WE-FI_7447060` (Würth library) | Fixed: rotated 90° about Z, lifted 9.72 mm | **Fit**: 9 mm pitch, 10.4 mm span |
| 7447070 | Würth, 732-1425-ND | WE-FI toroidal line choke, 100 µH, 5 A | Red toroid with copper winding, ~22 mm Ø × 10 mm thick, ~22.5 mm tall | `L_Wurth_WE-FI_7447070` (Würth library) | Fixed: rotated 90° about Z, lifted 11.23 mm | **Fit**: 8 mm pitch, 10.0 mm span |
| 7447075 | Würth, 732-1434-ND | WE-FI toroidal line choke, 860 µH, 3 A | Red toroid, dense winding, ~25 mm Ø × 16 mm thick, ~25 mm tall | `L_Wurth_WE-FI_7447075` (Würth library) | Fixed: rotated 90° about Z, lifted 12.37 mm | **Don't fit**: 14 mm pitch, needs ~16.6 mm |
| CTX20-2-52LP-R | Eaton, 283-5113-ND | Inductor, 20 µH, 3.2 A | Squat black drum, ~12.5 mm Ø × 7.5 mm tall, about the size of the disc | `CTX20-2-52LP-R` (Ultra Librarian) | Correct as supplied | **Don't fit**: 11 mm pitch, needs ~13.6 mm |
| SHBC24W-2R1B0065V | KEMET (now YAGEO), 399-19154-ND | Choke, 65 µH, 30 A | Orange toroid with KEMET logo, **~58 × 31 × 58 mm: wider than a 50 mm square** | Placeholder `SHBC24W-2R1B0065V_ModelOnly`: 3D model only, no pads (KEMET supplies no footprint) | Fixed: stood upright (−90° about X), lifted 28.8 mm | Unknown: no footprint |

Notes:
- **What "fit" means:** the copper stays at least 0.5 mm inside the disc
  edge, which is KiCad's default rule and what DRC checks. The 3 parts that
  fit pass DRC. The 2 that don't fail it with board-edge clearance errors,
  as expected.
- **Leads that don't fit:** such a part could still be a piece if its leads
  are bent inward or the 1/2 in limit is relaxed. That's the user's call.
- **The Würth parts** are the closest match to the ~1 in exposed-winding
  knight idea. Their leads hang 14–25 mm below the board because the models
  show them untrimmed.
- **Vendor library names:** the vendor files point at their own libraries
  (`Inductor_THT_Wurth:…`, `${WE_3DMODEL_DIR}`). The import step rewrites
  both to the project library.
- **Piece boards** are board-only: their schematics are empty.

### Piece PCBAs (2026-12-06)

User, 2026-12-06: "Use this capacitor and inductor's cad models. Also the IRF260N and stm components ... Make the PCBAs for each piece. Lets forget about the brass and 3D printed bodies for a sec ... include an smt inductor at the bottom for a magnet, same as used on the chess board". Then: "increase the pcb diameter such that all the pieces fit with their respective footprint" (the knight's bent-in leads looked wrong).

- **Boards:** `PCBs/product/Piece <Name>/` (Rook, Knight, Bishop, Queen, King), each a **17 mm round board** (**reverses the 12.7 mm / 1/2 in limit** for the piece PCBs; the printed bodies' 13 mm PCB seat still has to be redone), 2-layer, black mask, white silk, HASL, board-only (no nets), component centred on top, **cjiang FXL0420-3R3-M magnet target (L2, `L_cjiang_FXL0420`) on the bottom**. 17 mm = the widest stock pad reach (knight 7.8 mm) + 0.5 mm copper-to-edge, with margin. DRC 0 violations on all five. Generator `tools/make_piece_pcbas.py` (KiCad Python; `--force`, `--no-render`, `--only=<Name>`), `tools/make_chip_heatsink.py` (king heatsink STEP). **Pitfall:** `BOX2I.Merge` on pad bounding boxes crashes KiCad on many pads and the process hangs on the Windows crash dialog; the script uses min/max.
- **Parts, all with their stock footprints (nothing bent or narrowed):** Rook = Rubycon 16PX10000MEFC16X31.5. Knight = Wurth 7447075 (860 uH, 14 mm lead pitch). Bishop = IRFP260N (KiCad TO-247-3 pads, 5.45 mm pitch) with the WE-HTO 40902100191909 heatsink; its **middle pad is moved 4.9 mm out of the way (user, 2026-12-06: "have the middle pin out of the way so we put the inductor in the middle")**, so the magnet inductor is centred like the others (the middle lead is bent to reach it: custom model `PCBs/lib/ChessBoard.3dshapes/IRFP260N_WE-HTO_40902100191909_bent.step` from `tools/make_bishop_bent_lead.py` (FreeCAD): KiCad's straight middle lead cut away, replaced by a 1.2 x 0.6 mm ribbon leaving the body, angled ~51 degrees over the board, then straight down through the hole). Queen = STM32G070RBT6 in LQFP-64 10x10; King = the same with a 9x9 finned heatsink (a generated stand-in).
- **Keying notch (user, 2026-12-06: "circular cutout on the pcbs so they face one direction only when placed on the piece bodies"):** one **R 1.0 mm half-round bite** in the rim of every piece PCB, at KiCad +y (the "south" edge in the top view), the same on all five (`NOTCH_R`, `outline()` in `make_piece_pcbas.py`). It sits clear of every pad (nearest 1 mm). The printed body's PCB seat needs a matching tab, still to do.
- **Pawn candidates (user, 2026-12-06: "a big and colorful Zener diode ... ECG5278A ... and another example with the BZX85C ... stand up vertically like the picture"):** two boards, `Piece Pawn ECG5278A` and `Piece Pawn BZX85C`, same 17 mm disc, notch and bottom magnet inductor. No maker CAD found (NTE, SnapEDA, PCB-3D have none for the DO-5; none for the BZX85C either), so both are **hand-made approximate STEPs** (`tools/make_pawn_zeners.py`, FreeCAD; `ECG5278A.step`, `BZX85C_vertical.step`). **ECG5278A = NTE5278A**, 50 W 56 V zener in a **DO-5 stud case** (hex 17.5 mm across flats, ~32 mm tall with its flexible lead; steel and copper, not colourful; dimensions are the typical JEDEC outline, not read from the NTE datasheet), standing on its hex face on a Ø12 case pad, stud left off (it would land under the magnet inductor). **BZX85C56** = Vishay 1.3 W glass DO-41 (2.6 x 4.1 mm, red with white/black/blue bands), standing on lead 1 with lead 2 arched over into a hole 5.08 mm away (~9 mm tall). Footprints `DO-5_ECG5278A_Standing`, `DO-41_BZX85C_Standing`. The pawn component is **not chosen** between them.
- **Pawn, glass and 5 W (user, 2026-12-06: "I like the small glass one", then a photo of a 1N5349B: "the same for something like this one ... ideally the biggest possible one that fits the PCB", and the glass one "with an orange and black glass (if they have it)"):** `Piece Pawn BZX85C` now has an **orange body with black bands** (the real part's body colour is not confirmed; Vishay's cathode band is black) and `Piece Pawn 1N5349B` is new: **1N5349B, 12 V 5 W**, onsemi case 017AA / DO-201AE (the 5 W family 1N5333B-1N5388B shares the body), black body with a grey cathode band, standing on lead 1 with lead 2 arched over into a hole **10.16 mm** away (pads Ø2.6, drill 1.5; the biggest pitch that keeps copper 0.5 mm inside the 17 mm edge with the body inside it), ~17 mm tall. Body 5.2 x 8.9 mm and 1.2 mm leads are approximate (the onsemi drawing wasn't readable). Models `1N5349B_vertical.step`, `BZX85C_vertical.step`; footprint `DO-201AE_1N5349B_Standing`. The ECG5278A board is kept but the user preferred the glass style.
- **Pawns decided (user, 2026-12-06: "lets only use the 1N5349B for both pawns"; earlier the same day BZX85C white / 1N5349B black):** both pawns = `Piece Pawn 1N5349B`; the BZX85C and ECG5278A boards are dropped (left in place, unused). Lineup of all pieces: `PCBs/product/_lineup/lineup.png`. Renders `Piece <Name>-iso/-wide/-bottom.png`.

### Piece test boards

The user wants **one small PCB per candidate component**, "to move around to
gauge size and aesthetic as much as we can". Each is a 12.7 mm round board
with the part centred on it and its part number on the back silkscreen.
They're generated by `tools/make_pieces.py` (see *How to work on it*).

## Firmware

**Started 2026-12-02** in `Chess Board/firmware/chessboard/` (ESP-IDF v5.5.6; its
README has build, flash, first-tile bring-up and what is unproven). One ESP32-S3
(WROOM-1-N16R8) on the master tile runs everything. **Done:** tile and reader
start-up and scan, tag -> piece table (`learn` from the starting position), full
chess rules and move detection, LED hints with a per-tile current budget, capped
tones, USB console, and (2026-12-21) **Wi-Fi, a web dashboard and OTA**: the board
always runs its own network **`CHESSBOARD`** (one plain name on every board since
v1.5, user 2026-12-22: a number on the end "looks like a scam"; `NET_AP_NAME` in
`net.h`; WPA2 test password `chessboard`, 192.168.4.1) and joins the home Wi-Fi saved in NVS
(`wifi` console command or `POST /api/wifi`, hostname `chessboard`); HTTP API
`GET /api/state` (JSON: tiles, readers, game, 64 squares), `POST /api/cmd` (runs any
console command, returns its output), `POST /api/ota` (new app into the other OTA
slot, rollback if it doesn't mark itself good within 20 s); `ota.ps1` sends a build
over Wi-Fi. Since 2026-12-22 (web app v1.4, built and host-tested, not run on the
board yet): `/` serves the web app, the first dashboard moved to `/dash`,
`GET /api/wifi/scan`, unknown paths redirect to the app, and a DNS on the board's
own network answers every name with 192.168.4.1 so phones open the app as a
"sign in to network" page. **Voice (2026-12-23, built and host-tested, not run on the board yet):**
clips rendered with Kokoro-82M in each personality's voice (the moves' words and every line with
no blanks), packed as 16 kHz IMA ADPCM into the `storage` partition (`tools/voice/`, README *The
voice pack*); the board says moves, check and mate on its own when no app polls
(`/api/state?app=1`), and `POST /api/say` lets the app use it. **The partition table changed
(user OK'd "try all", 2026-12-23): app slots 4 MB to 2 MB, `storage` 11.9 MB at 0x420000** (was
8 MB at 0x820000), so all 11 voices fit at 16 kHz; a board flashed before needs one USB flash.
**Not done:** remote play; the engine opponent lives in the web app (Stockfish since v1.8.0), not the firmware; the web app is being built separately (*Web app*). It builds without warnings and the host tests
pass (`python tests/run.py`).
**First run on Tile 1 (A1-D4), 2026-12-21:** it boots, PSRAM is found, the
expander answers, Wi-Fi and the dashboard work (seen on the user's phone), but
**all 16 readers answer "NO ANSWER"** (suspects shared by all 16: RD_CS_N /
LINK_RDCS through U5 to U4's E2, U4, RD_RESET on U3 GPB0, the readers' 3.3 V), and
**the USB-C J2 has a bad solder joint that carries power too**: the board runs only
while J2 is pressed, so Wi-Fi OTA can't replace the cable until J2 is reflowed (user
reflows it 2026-12-22). Every boot and console output is logged to
`firmware/chessboard/lab/2026-12-21/serial-log.txt`. **The readers were fixed on
2026-12-23 (v1.8.1):** a reader's select reaches it through U5 and U4 ~50 ns after IO9,
and the SPI hardware clocked right after IO9 fell; with 2 clocks of chip-select setup
and hold all 16 answer (firmware README, bring-up step 2).
`components/core/tile_map_gen.c` is generated from the tile schematics
(`python tools/gen_tile_map.py`): **rerun it after changing the LED chain, U3's
address straps, U4's outputs, or adding LEDs to a tile.**

Facts the hardware fixes:

- **Pins:** IO12 SCLK, IO11 MOSI, IO13 MISO, IO10 expander CS (`LINK_CS`),
  IO9 reader chip select (`RD_CS_N`, `LINK_RDCS`), IO4/5/6 I2S BCLK/LRCLK/DIN,
  IO7 amp enable, IO19/20 USB D−/D+. Strapping pins GPIO0 (pulled up), 3, 45
  and 46 are left alone.
- **Reader bus:** SPI mode 1 for the readers, **mode 0 for the MCP23S17** (it
  has no mode 1), 1–2 MHz (~0.7–0.9 m of bus over pogo pins). MISO is driven
  only by the enabled tile, so an expander can only be read while its tile is
  enabled. **With HAEN off, an expander whose A2 pin is high answers only with
  A2 = 1** (Microchip errata DS80311A), so HAEN is written to addresses 0 and 4.
  Each tile has an MCP23S17 at hardware address A1-D4 0, E1-H4 1,
  **A5-D8 6, E5-H8 7** (changed 2026-12-01 from 2 and 3; `tile_netlist.TILE_INDEX`): GPA0–3 = reader number (decoder address), GPA4 =
  TILE_EN_N (low = that tile's decoder and MISO driver on), GPB0 = RD_RESET
  (active high; 100 kΩ pull-down, so readers run at power-up). Only one tile
  may be enabled at a time (they share MISO). Reader n is row-major from the
  tile's NW square. IRQs are not wired: poll the readers over SPI.
- **Decoder code per reader (tile-specific):** the code written to GPA0–3 is the
  74HC154 output Yk; pins 1–11 are Y0–Y10 and pins 13–17 are Y11–Y15. **Every
  tile's outputs were reassigned for routing (2026-11-22)**, the other three by
  copying A1-D4's bus:
  - A1-D4: Y0 D2, Y1 B4, Y2 D3, Y3 D4, Y4 A1, Y5 B3, Y6 A2, Y7 A3, Y8 A4, Y9 B1,
    Y10 B2, Y11 C1, Y12 C2, Y13 C3, Y14 C4, Y15 D1
  - E1-H4: Y0 H2, Y1 F4, Y2 H3, Y3 H4, Y4 E1, Y5 F3, Y6 E2, Y7 E3, Y8 E4, Y9 F1,
    Y10 F2, Y11 G1, Y12 G2, Y13 G3, Y14 G4, Y15 H1
  - E5-H8: Y0 E7, Y1 G5, Y2 E6, Y3 E5, Y4 H8, Y5 G6, Y6 H7, Y7 H6, Y8 H5, Y9 G8,
    Y10 G7, Y11 F8, Y12 F7, Y13 F6, Y14 F5, Y15 E8
  - A5-D8: Y0 A7, Y1 C5, Y2 A6, Y3 A5, Y4 D8, Y5 C6, Y6 D7, Y7 D6, Y8 D5, Y9 C8,
    Y10 C7, Y11 B8, Y12 B7, Y13 B6, Y14 B5, Y15 A8

  Source of truth: `DEC_REMAP` in `tools/tile_netlist.py`; firmware should use a
  per-tile 16-entry table.
- **Flashing:** over the master's USB-C. The ESP32-S3's built-in
  USB-Serial/JTAG lets esptool reset the chip into download mode by itself,
  including on a blank module, so no button is needed. JP1 (bridge GPIO0 to
  GND while plugging in) recovers it if a firmware ever breaks USB. Never burn
  the eFuses that disable USB-Serial/JTAG or USB download; if the firmware
  switches the USB port to TinyUSB (USB-OTG), keep a way back to download
  mode (or use JP1).
- **Volume:** software only (scale the I2S samples); set from the web app.

**Rules the firmware follows** (written as a to-do before it existed; keep them):

1. **Reader transfers are framed by RD_CS_N** (user asked to track this,
   2026-11-22). Write the expander only while RD_CS_N is high (no reader
   selected), to pick the tile and reader; then frame each reader SPI transfer
   with RD_CS_N low ... high, like a normal chip select. Never clock the bus
   while a reader is selected unless the bytes are meant for it. **RD_CS_N must
   lead the first clock and trail the last** (it reaches the reader's BSS through U5
   and U4, ~50 ns late): the driver gives every chip select 2 clocks of setup and
   hold (`cs_ena_pretrans`/`posttrans`, `CS_LEAD_CLOCKS` in `bus.c`). Without it no
   reader answers (Tile 1, 2026-12-23).
2. At start-up, write IOCON.HAEN = 1 to the expanders (until then all four
   answer address 0), set GPA0–4 and GPB0 as outputs with TILE_EN_N high, and
   pulse RD_RESET if the readers need a reset.
3. **Per-tile decoder table** (each tile differs; see *Decoder code per reader*).
4. **Cap the speaker volume.** The speaker is rated 0.7 W (1.0 W max), but
   the MAX98357A on 5 V can drive well over 1 W into 8 Ω (GAIN_SLOT is left
   unconnected, which is the 9 dB gain setting). Scale the I2S samples so the
   web app's top volume stays within the speaker's rating; check by ear and
   with the amp's supply current on the first board. **Tile 1 was far too quiet**
   (user, 2026-12-23: "super quiet, can you make it like 10 times louder? or do we
   need a bigger speaker?"): the caps are now 0.9 of full scale for speech (the
   pack, high-passed at 300 Hz and levelled to ~-12 dBFS RMS behind a soft limiter,
   averages ~0.2 W at volume 100) and 0.62 for tones (0.61 W sine); new boards start
   at volume 80. About 25x the power of volume 50 before, roughly 2.5-3x as loud to
   the ear; a true 10x louder needs a bigger speaker. Not yet judged by ear.
5. **LEDs** (all four tiles, 63 each; `tile_map_gen.c` regenerated 2026-12-05): set U3 GPB1 (LED_EN) high, send the frame as SPI bytes
   (SK6812: 4 SPI bits per LED bit at 3.2 MHz: `1000` = 0, `1100` = 1; GRB, MSB
   first) with every chip select high, clear LED_EN; latch = data low > 80 µs.
   Never run a reader transfer while LED_EN is set. Map chain index → square and
   corner from `tile_netlist.led_chain` (printed on each tile's LEDs sheet).
   **Budget 0.5 A per tile including the readers** (≈ 0.25 A for LEDs; ~36 mA
   per LED at full white, ≤ 70 % grey level with all three colours on); power
   down idle readers.
6. **Readers with the charging capacitors (C5/C6 100p, C9/C10 47p): never stronger than
   d_res 9** (user, 2026-12-27; built in v1.11.0). Simulated (`tools/nfc_sim/piece_link.py`'s
   model, not measured): at full drive an empty square draws ~160 mA with the coil as modelled
   and up to ~280 mA if its inductance is 10-15 % lower; the ST25R100's absolute maximum is
   **180 mA**, and its own limiter only acts at 250 mA. At d_res 9 it stays under 150 mA over
   ±15 %, the receive pins stay under their 3 Vpp limit, and a piece still gets ~22 mA (26 at
   full drive). The firmware can't see the capacitors, so **every square is limited to 9 unless
   told otherwise** (console `limit`, saved per square; 0 = no limit). It holds in `st_write()`,
   the one way to a reader's registers: keep it that way. **Tile 1 as built (47p/10p) has its
   limit off (`limit A1-D4 0`, 2026-12-27), except d1, kept at 11; a square that gets the new
   capacitors needs `limit <square> 9` before it is powered with them.** Tested on simulated chips and
   run on Tile 1, which has the old capacitors.

## Web app (started 2026-12-22)

User, 2026-12-22: "start iterating on the web app. First get the fundamentals of
functionality": an **onboarding** that sets up Wi-Fi as the board gets connected (a
QR code or link to a site that finds the board, then steps to connect it and set up
Wi-Fi), a **one-time tutorial** that can be skipped or replayed (how the pieces and
LEDs work, and the game modes), the **game modes** and **commentary levels** below.
"Own this to the fullest ... don't stop iterating until you hit the limits";
"make sure each version is labeled like v1.0.1"; "constantly push to github and
merge to main. Watch out for regressions on every push."

### Game modes (names are the user's)

| Mode | What happens |
|---|---|
| **Long Distance Relationship** | One player moves a piece and it shows up on the opponent's board somewhere else in the world: the LEDs show the friend's move (from-square to to-square) and the speaker gives "an occasional reminder" when it's your turn. App extras: invite link/code, reminder cadence and quiet hours, nudges and emoji reactions that ripple across the friend's LEDs; a friend without a board plays in the web app |
| **Bot Lover** | The player plays an AI ("like Claude with Sonnet"): the player moves, the AI tells the player where to move its pieces with the LEDs and a speaker voice, "Knight to g4" |
| **Tutoring** | The player sets up pieces in different layouts and the AI guides them through the checkmate. Built like **Duolingo's lessons** (Duolingo Chess, launched 2025, teaches with short puzzles, 4–6 per lesson, guided by a coach, Oscar; hints; the opponent "reacts" to a mistake; after repeated misses it shows the answer; aims for ~1500 Elo): a path of units, short lessons, hearts, XP, a daily streak, levels per lesson, review of missed puzzles. The board's LEDs guide the setup (each square to fill glows; green when the right piece is on it) |
| Face to Face (agent) | Two players on the same board, the basic game (the firmware already does this) |

### Commentary (user: "different levels of commentary with each game mode, from kind to aggressive"; name them like Tesla does, e.g. FSD's Sloth / Chill / Standard / Hurry / **Mad Max**, "have fun")

Agent's names, kind to aggressive, chosen per game: **Library** (silent: only "your
move", check and mate), **Zen Garden** (calm, few words), **Grandma's Porch** (warm,
encouraging, chatty), **Play-by-Play** (a sportscaster calling each move; default),
**Park Hustler** (park-chess trash talk, PG-13), **Full Bongcloud** (unhinged: cusses
at every capture, check and blunder, screams when its pieces are taken, after the
user's example of Michael Reeves's robot vacuum that cusses when it hits something;
swears bleeped unless "Bleep" is switched off; **hidden until the player plays the
Bongcloud, 1.e4 e5 2.Ke2**). Plus a chattiness setting
(every move / big moments / only when asked).

**Secrets (user, 2026-12-22: "keep those coming, like unlocking characters and vehicles
in mario kart. Keep instructions for these hidden, players only know about them by word
of mouth or by finding them themselves (but let me know of course so we can design
appropriately)").** Hidden voices, a piece set and win light shows, unlocked by things
done on the board; **the app never hints at them** (locked ones aren't listed, no
tooltips; the Settings collection appears only after the first find). The designers'
list with every trigger is `webapp/SECRETS.md` (Full Bongcloud, Holy Hell, Speedrunner,
Stable Hand, Opera Box, Night Owl, Ghost pieces, Stampede, Rainbow Run); code in
`secrets.js`. Tell the user about any new one. A hidden workshop (7 taps on the version
label) unlocks or locks all for testing.

**In Bot Lover the player must pick a colour before the game starts** (user,
2026-12-22: "so the bot comments accordingly in favor of his team/color"): every voice
has rival lines (`rStart`, `rMove`, `rTake`, `rLost`, ... with `{side}` = the bot's
colour), so the bot cheers its own pieces and teases the player's; Claude is told the
same.

### Decisions and architecture (agent, 2026-12-22; open points marked)

- **One single-file app** (`Chess Board/webapp/`, built into `dist/chessboard.html`):
  the board serves it (works in the setup captive portal with no internet) and the
  same file can be hosted on the web. **Demo mode** simulates a board (tap to lift
  and place pieces, the LEDs drawn as on the PCB: 4 per square at the octagon's
  diagonal corners), so it can be tried without hardware; with a real board it uses
  `/api/state` and `/api/cmd`.
- **Look (user, 2026-12-22):** **no emoji, ever**: every icon and piece is a simple
  8-bit drawing in the Roboto techno style (`pixel.js`; a build test fails on an emoji).
  Pieces flat, not glossy. The on-screen board follows the PCB **edge cuts** exactly
  (chamfers, notches, holes, slits). No visible scrollbars. **QR codes have no
  background**: white modules on the black page (or the reverse), never a white box.
- **Setup order (v1.5):** welcome, **"Connect your device"** (skipped when the board
  serves the app; methods "1 · QR code", "2 · Join the network", "3 · USB cable or
  Bluetooth"; the app runs on a computer, or on a phone after scanning, so the first
  steps also live on the box and in the manual), **tiles** (read from `/api/state`, no
  checkboxes; a missing tile flashes red with the fix), lights ("I saw the lights":
  the user loves it), home Wi-Fi, names, pieces, done. Inside the app there is one
  board, called **CHESSBOARD**.
- **Tutorial (user, 2026-12-22):** called a tutorial on **how the board works**, not
  chess rules ("I'll figure it out" / "Show me how it works"). A step done as asked
  shows **"Next step"**. On a real board the player sets up each position the demo
  skips, from a checklist with the lights, and the board's moves reach the app through
  `mirror.js`.
- **Onboarding paths:** (1) a **Wi-Fi QR sticker** on the board (joins
  `CHESSBOARD`; phones join from the camera) → the board's captive portal opens
  the app → pick the home network from a scan → the board joins it and shows
  `http://chessboard.local`; (2) **Improv Wi-Fi** (open standard, used by ESPHome)
  over USB (Web Serial) or Bluetooth (Web Bluetooth) from Chrome/Edge; (3) a hosted
  **"find my board"** page using the Philips Hue idea (the board reports its local IP
  to a small service; the page lists boards on the same public IP). An HTTPS page
  can't fetch a plain-http local board (mixed content), so the hosted page hands the
  user over to `http://chessboard.local` by a link. **In the firmware since v1.4
  (built, not yet run on the board):** the board serves the app itself at `/`
  (gzipped copy written by `webapp/build.py` into `firmware/chessboard/main/web/`;
  **rebuild the firmware after every app version**), `GET /api/wifi/scan`, and a
  captive-portal DNS on its own network. **mDNS `chessboard.local` since v1.8.6** (user,
  2026-12-24: "Add chessboard.local"; `espressif/mdns` 1.16.1 from Espressif's component
  registry, pinned in `dependencies.lock`; a second board becomes `chessboard-2.local`).
  **Firmware to-do:** Improv. **Open: where the hosted page
  lives** (GitHub Pages on this public repo, or the user's site) and so what the
  box's QR code points to.
- **LED language** (matches `ledfx.c`): place here dim white, wrong red, lifted piece
  white, legal target green, capture orange, check bright red, in danger amber, hint
  blue; added for the modes: **bot's move cyan**, **friend's move pink**, setup done
  green sweep, win a rainbow spin. **Light check** (setup's "Check the lights"): a white
  band over every square, row by row, in 3.6 s, as fast on the board as in the app
  (user, 2026-12-23; `led sweep`, `ledfx_sweep()`); `led walk` (one LED every 0.7 s,
  forever) is only the LED map check. **Setting up**: every square still waiting for its
  piece glows, also on an empty board (it used to stay dark). **After a light show** the
  game's lights fade in from dark over 1 s and breathing starts at its dimmest (user,
  2026-12-23: "from nothing to dim to bright then into the breathing motion";
  `ledfx_fade()`; the app's board the same). **Power on: red rings ripple out from the USB-C
  socket** (user, 2026-12-23: "a ripple of red LEDs emerging from the USB port
  outwards", to check the cable is in properly; `ledfx_ripple()`, mirrored on screen by
  `ripple.js`). Brightness "flows" round each square's 4 LEDs (spin speed = urgency),
  and never all on at once.
- **Board speaker (v1.10.0; user, 2026-12-26: "add this to the board settings in the main app"):** Settings has a voice to
  try, the board's volume, an equaliser (bass cut, five bands, treble cut, presets) and test words. The equaliser runs **on
  the board** (`eq` command, saved in NVS) with peak and average-power limits; the voice pack is **flat** (no tone baked in,
  levelled per voice). Default: the softer treble the user preferred in the listening test (bass cut 400 Hz, -2 dB at
  900 Hz, +4 dB at 3.9 kHz, treble cut 7.5 kHz, no compression). All 11 voices only fit at 16 kHz, which sounds rougher
  than the 48 kHz test did.
- **Voice:** the board's speaker says a fixed vocabulary from clips in flash (piece
  names, squares, "Knight to", "takes", check, mate, and each persona's lines with no
  blanks to fill), so "Knight to g4" is stitched from clips; anything else (filled-in
  lines, Claude's words) is spoken by the phone. Built in v1.6 (below).
  **Voices (user, 2026-12-22: "the actual voices need tweaking: search online for good
  open-source AI voices"):** since v1.5 the app ranks the browser's voices (neural /
  "Online (Natural)" / Premium first) and matches one to each personality, with gentle
  pitch and speed. **Kokoro-82M (Apache 2.0) in both places since v1.6 (user,
  2026-12-23: "try all")**: Settings → Natural voices downloads it into the browser
  (`kokoro-js@1.2.1`; full model on WebGPU, ~3x real time, 8-bit model on the CPU
  without a GPU; fp16 gave NaN audio), and the same voices are rendered into the
  board's voice pack. One Kokoro voice per personality (`voice.kokoro` in
  `personas.js`: Library bf_isabella, Zen af_nicole, Grandma af_heart, Play-by-Play
  am_michael, Hustler am_fenrir, Bongcloud am_puck, and the hidden ones). Settings →
  Who speaks: the board (when it has the clips) or this device. Piper is GPL-3.0 with
  a licence per voice; Chatterbox is reported unmaintained; Coqui XTTS weights are
  non-commercial.
- **AI:** **Stockfish picks the moves (user, 2026-12-23: "add stockfish as the chess
  engine to decide where to move pieces"; v1.8.0):** Stockfish 19 "lite, single-threaded"
  WebAssembly (stockfish.js by Nathan Rugg, npm `stockfish@19.0.2`, pinned), 28 KB loader +
  1.8 MB engine, **fetched from unpkg** (jsDelivr refuses the 205 MB package) the first time
  and kept by the browser's cache; it runs in a Web Worker started from a blob, over UCI
  (`src/js/stockfish.js`). Single-threaded because the board serves the app over plain
  http, where `SharedArrayBuffer` (needed by the threaded builds) doesn't exist. It plays the
  bot and the pretend friend, gives hints and scores Claude's candidates. **The built-in
  engine stays** as the fallback whenever Stockfish can't run (no internet, as on the
  board's own network; the claude.ai copy, which blocks downloads; an engine that stops
  answering), and for Tutoring, whose mate prover is exact. Settings → Chess engine picks
  either. **Levels 1-10** (`LEVELS` in `engine.js`): 1-8 score the moves with a Stockfish
  search that deepens per level and add noise that shrinks per level (as the built-in engine
  does with its own scores); 9 Grandmaster and 10 Full Stockfish are Stockfish with only a
  time limit (0.4 s, 2 s) and play like level 8 without it. Stockfish's own rating limit
  (UCI_Elo) is not used: at under a second a move its 1400 lost to our level 5. GPL-3.0:
  the app never bundles or links Stockfish (it loads it at run time and talks UCI), and
  Settings credits it with links to its source. **Don't bundle it into the firmware or
  the app file** without sorting out the GPL's source-offer duty first. Tests: the
  unit tests force the built-in engine (`CB.Brain.force`); one UI test downloads and plays
  the real engine. **`tests/browser.py` runs Chrome on real time** (pages post results to
  its server): `--virtual-time-budget` jumps the page's clocks while a worker computes,
  which times Stockfish out. **Claude (v1.3):**
  the engine lists up to six scored candidates plus its own pick at the chosen
  strength; Claude (default `claude-sonnet-5-5`; Opus 5.5 / Haiku 5.5 selectable)
  picks one and writes a spoken line in the game's persona, as JSON (structured
  output), low effort, one stateless request per move, server-side refusal fallback
  on Sonnet and Opus. Any failure falls back to the engine's move. In Tutoring it
  gives leading hints and explains a solved mate from the engine's proven line.
  Calls go from the browser through the official SDK (`@anthropic-ai/sdk`, pinned,
  loaded from jsDelivr on first use) with the player's own key, stored only in that
  browser. **Open: boards given to friends** need a small proxy that holds the
  user's key with per-board limits (a key in a friend's browser isn't acceptable).
- **Long distance transport:** the game runs over a small session protocol that
  doesn't care how messages travel (`ldr-core.js`: hello / welcome / move with a ply
  number / sync, plus nudge, emoji, resign, rematch; the longer agreeing move list
  wins, so either side can reload and catch up). Built in v1.1: a **pretend friend**
  (the engine at a human pace, to try it alone) and a **second tab** on the same
  device (BroadcastChannel). Real options: the **Lichess Board API** (OAuth
  `board:play`, rapid/classical/correspondence; a friend without a board plays on
  Lichess) or a small relay server. Not chosen.
- **Real board in Long Distance and Bot Lover (v1.1):** the app sends the opponent's
  move to the board as `hint <uci>` (blue on the board today). **Firmware to-do:** a
  command that lights a move in the opponent's colour (pink for a friend, cyan for
  the bot) and accepts it as the game's next move once the pieces have been moved.
- **Ideas taken from other boards' apps** (ChessUp, GoChess, Square Off, Chessnut,
  DGT): colour-coded move help for beginners, AI levels, puzzles, online play through
  Chess.com/Lichess, PGN export; their reviews complain about lost games when the
  phone sleeps and apps that stop in the background, which this design avoids
  because the board itself keeps the game.
- **Versions:** each push is a version `vX.Y.Z` (shown in the app, in
  `webapp/CHANGELOG.md`, git tag `webapp-vX.Y.Z`); each goes through a pull request
  that is merged to main after the tests pass (`webapp/tests/`, run by CI on every
  push together with the firmware host tests). **Regression check on every update (user,
  2026-12-23):** `python webapp/tests/browser.py` runs the UI tests (`tests/ui.test.js`: the
  built app in a frame, clicked like a person, the screen checked against the game after
  every click) and the unit tests in headless Chrome, on real time; CI runs it too. Run it before every
  version, and **add a UI test for every bug the user finds by hand**. Shipped: v1.0.0 (setup, tour, Bot
  Lover with the engine, Face to Face, personalities, Board tab), v1.0.1 (CI test
  runner), v1.1.0 (Long Distance Relationship), v1.2.0 (Tutoring), v1.3.0 (Claude in
  Bot Lover and Tutoring), v1.4.0 (the board serves the app), v1.5.0 (8-bit look,
  edge-cut board, CHESSBOARD, automatic tile check, board tutorial on real pieces,
  Bot Lover sides, secrets, voice choice), v1.6.0 (Kokoro natural voices in the app
  and on the board), v1.7.0 (power-on ripple on the board and on screen), v1.7.1 (fast
  light check, set-up lights on an empty board, louder speaker, voice pick plays it), v1.7.2
  (the app reloads after a board update, current firmware label), v1.7.3 (lights fade in
  after a light show, eye button on password fields), v1.7.4 (a piece picked up to be
  captured stays on screen; UI regression tests in headless Chrome on every push), v1.7.5
  (bigger game-mode icons; `diag` wiring check in the firmware), v1.7.6 (`diag` MISO tests and
  a hold mode for a meter), v1.8.0 (Stockfish picks the moves, levels 9 and 10, Settings →
  Chess engine), v1.8.1 (the readers answer: chip select timing; `diag <sq> timing`), v1.8.2 (troubled readers run at d_res 11; `iq`, `dres`), v1.8.3 (they stay at 11 while scanning), v1.8.4 (noise is not a reply: replies that aren't a tag's ATQA are noise, on every square; no ghost pieces; a lifted piece goes after 3 silent reads), v1.8.5 (the board records why it restarted and when it lost the home Wi-Fi; its own network stays usable while the router is away; `ota.ps1` finds the board over USB), v1.8.6 (`chessboard.local`; a reader at d_res 11 only goes weaker if the chip resets, after d1 started a session deaf at 12), v1.8.7 (`calibrate`: each reader finds and saves its own drive and gain; none starts at full drive), v1.9.0 (Tutoring says and lights where each piece goes, one at a time, again after 20 s), v1.10.0 (Settings, Board speaker: try a voice, set volume and equaliser), v1.11.0 (drive limit: no reader stronger than d_res 9 unless its square is told so).
- **Checks once the board works:** listed in `firmware/chessboard/README.md` ("Checks
  with the web app"), first of all **tile sensing**: unplug USB, take a tile out, plug
  in, and the setup must show that tile missing.
- **Tutoring as built (v1.2):** 3 units, 11 lessons, 49 puzzles (`lessons.js`), each a
  forced mate in n. Any move that keeps the forced mate on counts (the engine's mate
  prover judges it), so there is no single fixed answer; the defence answers with the
  longest resistance. Endgame puzzles come from a seeded search with exact mate
  depth; the patterns are the classics, some colour-swapped so you play Black. CI
  checks every puzzle is legal and a mate of exactly its depth: **add puzzles only
  with that test passing.** Hearts come back one per 20 minutes.
  **Set-up is guided one piece at a time (v1.9; user, 2026-12-25: "make sure LEDs and voice
  tells you where to set up pieces for tutoring, (like black king to a1, white king to a3 etc)
  and also to make sure it repats instructions after 20 seconds"):** the voice says "Black king
  to a1.", that square is the bright one (the others faint), and it moves on when the piece is
  there. After 20 s with nothing moving it says it again (15 times at most). Kings first, pawns
  last; three or more pieces the puzzle doesn't use come off in one go ("Take the pieces off the
  red squares."). The steps come from `Table.setupStep()`, the words from `Lessons.stepText()`;
  the board lights the square through the `guide` command. The tour and the setup's own piece
  check still light every square at once. Pieces on tiles that aren't plugged in count as placed, but
  the firmware only follows a game once all pieces stand, so with Tile 1 alone the moves are tapped.
  **`mirror.js` (the app following a real board) was never started until v1.9.0** although it was
  written for v1.5.0; `App.followBoard()` starts it. `fakeBoard()` in `tests/ui.test.js` behaves like
  the firmware: use it to test anything that involves real pieces. On the real board the
  set-up and "your own position" read the pieces from the NFC readers (firmware
  to-do: report the board's pieces to the app).

## Project layout

**Every KiCad project lives in `PCBs/`, sorted into the official product, test
boards and concepts** (user, 2026-11-22). Put new boards in the right one.
**Every other 3D model lives in `CAD/`**, laid out exactly like the Fusion
project (user, 2026-11-22; see *CAD files and Fusion* below). Scripts get their
folders from `tools/paths.py`, so a future move is one edit there.

```
Chess/
├── AGENTS.md                 ← this file
├── KICAD_SKILLS.md           ← pointer only: all KiCad know-how is in Projects/KiCad/ (README.md, KICAD_SKILLS.md, projects/Chess/NOTES.md); read it before KiCad work and write lessons back there
├── CLAUDE.md                 ← loads this file for Claude Code
└── Chess Board/
    ├── PCBs/
    │   ├── product/                       ← THE OFFICIAL PRODUCT (what gets manufactured)
    │   │   ├── Tile <name>/               ←   the 4 reader tiles (+ renders, schematic PDF, fab/ = JLC order files)
    │   │   ├── Link Post/                 ←   centre-post PCB: pogo pins under the tiles' link pads (routed)
    │   │   ├── Piece <Name>/              ←   the piece PCBAs, 17 mm round (King, Queen, Bishop, Knight, Rook, Pawn 1N5349B; Pawn BZX85C/ECG5278A unused)
    │   │   ├── _lineup/                   ←   renders of every piece PCBA side by side (lineup.png)
    │   │   └── _staging/                  ←   staged tile boards/root sheets waiting for apply_tiles_staging.ps1
    │   ├── test boards/
    │   │   ├── NFC Test 2x2/              ←   NFC test board: 4 squares, one reader coil each (ordered)
    │   │   └── piece boards/<mfr part>/   ←   one 12.7 mm round board per candidate part (+ STATUS.md, pieces-overview.png)
    │   ├── concepts/
    │   │   ├── Board Overview/            ←   assembled 448 mm overview (Chess Board.kicad_pro), PREVIEW ONLY, never fab; preview-overview.png
    │   │   └── ESP32 fit/                 ←   scale drawing of where the ESP32 module fits
    │   └── lib/                           ← PROJECT LIBRARY (the copies KiCad uses)
    │       ├── ChessBoard.pretty/         ←   footprints
    │       ├── ChessBoard.kicad_sym       ←   symbols
    │       ├── ChessBoard.3dshapes/       ←   STEP models, <mfr part>.step
    │       └── inbox/                     ←   INBOX: vendor STEP models, symbols, footprints.pretty/, zips
    ├── chessboard.svg                     ← design concept / visual reference
    ├── fonts/                             ← Roboto Mono Regular + Medium (googlefonts/RobotoMono, OFL)
    ├── datasheets/                        ← PDFs for chosen ICs (ST25R100 datasheet, AN6065, X-NUCLEO-NFC09A1 brief)
    ├── CAD/                               ← EVERY NON-PCB 3D MODEL, mirrored in Fusion (see below)
    │   ├── Pieces/                        ←   the official pieces (saber): <Piece>/ = standard height,
    │   │   ├── King/ (+ Short/, Tall/)    ←     <Piece>/Short/, <Piece>/Tall/; Queen, Bishop, Knight, Rook, Pawn alike
    │   │   └── saber-set-standard.step, floor-disc, tag-cover, README.md, bodies-info.json, preview-*.png
    │   ├── Board/                         ←   the base (carved-wood PLA quadrants + assemblies, previews)
    │   ├── Concepts/                      ←   Pieces - tech / classic-wood / organic (Short, Standard, Tall),
    │   │                                  ←     Hub link (hub + inner support sketch), Base 9-piece split (old), Base 5-piece (old)
    │   ├── Test Parts/                    ←   fit and function test prints (empty so far)
    │   └── _sync/                         ←   Fusion sync request, state and log
    ├── firmware/
    │   ├── nfc_test_2x2/                  ← STM32G070 bring-up firmware for the 2×2 test board (tag → LED, UID on the VCP)
    │   └── chessboard/                    ← THE PRODUCT FIRMWARE, ESP32-S3 (ESP-IDF; see *Firmware* and its README)
    ├── webapp/                            ← THE WEB APP (see *Web app*): src/, build.py → dist/chessboard.html, tests/, CHANGELOG.md
    ├── _build/                            ← rebuildable cache: preview meshes (STL) and render scratch, not CAD
    └── tools/                             ← generators, paths.py, per-part tweaks (pieces.json)
        ├── spi_route/                     ←   the SPI bus router used on A1-D4 (see KICAD_SKILLS.md)
        ├── led_route/                     ←   LED data-chain templates, router, ground-cluster and stitch tools (2026-12-02)
        ├── nfc_sim/                       ←   NFC coil / VNA simulator (README.md); results in each board's sim/ folder
        └── ad2/                           ←   Analog Discovery 2 test script + wiring drawings (README.md); results in the board's lab/ folder
```

The inbox is a drop folder; never point KiCad at it. Every project has an
`fp-lib-table` and `sym-lib-table` with one library, `ChessBoard`, pointing
into `PCBs/lib/` by a relative path. Footprints refer to their 3D model as
`${KIPRJMOD}/../../lib/ChessBoard.3dshapes/<part>.step`, which works from any
project two folders below `PCBs/` (`product/<x>`, `test boards/<x>`,
`concepts/<x>`). The piece boards sit one level deeper and use
`../../../lib` (`paths.lib_rel()` works it out; `make_pieces.py` uses it).
Add new footprints, such as LEDs, to `PCBs/lib/`.

### CAD files and Fusion

**`Chess Board/CAD/` and the Fusion project "Chess Board CAD" are the same tree**
(renamed by the user from "Chess Board"; the sync finds it by the id it saved,
then by either name)
(user, 2026-11-22: "make sure the projects folder matches the one on autodesk
and gets updated the same"). Every `.step` in `CAD/` is a Fusion design in the
same folder with the same name: `CAD/Pieces/King/Short/K-Top-White.step` is
*Chess Board CAD > Pieces > King > Short > K-Top-White*. PNG, JSON and README
files and `_sync/` stay local.

- **STEP only, no STL in `CAD/`** (user, 2026-11-22: "I only need the .step /
  autodesk files. The .stl gets auto generated by Bambu studio"). Generators
  write STEP only; the coarse meshes the preview renders need go to
  `Chess Board/_build/` (`paths.BUILD`, `preview_dir`, `BOARD_PREVIEW`,
  `HUB_PREVIEW`, `RENDER_TMP`), which is a rebuildable cache, not CAD.

- **Top folders (user):** `Pieces` (one subfolder per piece: King, Queen,
  Bishop, Knight, Rook, Pawn; the standard height in it, Short/ and Tall/
  below), `Board` (the base), `Concepts` (parked piece styles, the hub/link
  sketch, the old 9-piece and 5-piece base splits), `Test Parts` (fit and function test
  prints).
- **Put new CAD in the right folder** and give generators their folder through
  `tools/paths.py` (`CAD_PIECES`, `CAD_BOARD`, `CAD_CONCEPTS`, `CAD_TEST`,
  `style_dir`, `piece_dir`, `preview_dir`). The product piece style
  (`paths.PRODUCT_STYLE`, now `saber`) goes in `Pieces/`; any other style in
  `Concepts/Pieces - <style>/`.
- **The sync:** the Fusion add-in **ChessPieceSync** (source
  `tools/fusion/ChessPieceSync/`, installed by `tools/install_fusion_sync.ps1`;
  Fusion loads it at start). `ChessPieceSync.py` is only a loader; the logic is
  in `sync_core.py`, which is **reloaded before every sync**, so a change there
  needs only a reinstall, not a Stop/Run (a change to the loader does).
  It runs when a build writes `CAD/_sync/fusion-sync-request.txt`
  (`run_make_piece_bodies.ps1`, `run_make_base.ps1`; `-NoFusion` skips it) or
  from the "Sync chess pieces" button (Utilities → Add-Ins panel). It creates
  missing folders, moves a design that's in the wrong folder, saves a changed
  STEP as a **new version of the same design** (the change hash skips the STEP
  header, so a rebuild with the same geometry changes nothing), and uploads
  STEPs that have no design yet (Fusion translates them; they appear minutes
  later). It never deletes a design (the one exception: the old
  `<piece>-white-middle` designs, at the user's request when the middles were
  merged; `<piece>-black-middle` is renamed to `<L>-Middle`, keeping its
  history); ones with no local STEP are listed in the log. Designs open with
  unsaved changes are skipped. **Fusion for Personal Use limit (user, 2026-11-28):** at most 10 designs can be editable at once, so the sync never takes the count past **9** (`MAX_EDITABLE` in `sync_core.py`). The API can read the count (`app.data.personalUseLimits`) but can't make a design editable or read-only, so the sync edits already-editable designs freely, and skips (and logs) a read-only design, an upload or a new design whenever it would need a slot past 9. Free a slot in the Data Panel and sync again. A sync replaces the design's geometry, so the
  user's own geometry edits in Fusion survive only in the version history.
- **Appearances (user, 2026-11-22: "color all the individual parts as I did
  for the bishop"):** the first sync copies the looks of the user's coloured
  bishop (`bishop-white-top`, `bishop-black-top`, the bishop middle; now `B-Top-White` etc.) into a
  Fusion-only design **"Chess Appearances"** in the project root, as three
  bodies named `Metal`, `Plastic White`, `Plastic Black` (appearance and
  physical material). From then on that design is the source: every piece
  design in `Pieces/` gets its look after each re-import (middles `Metal`;
  `-White` parts and the discs `Plastic White`; `-Black` parts `Plastic
  Black`), and when "Chess Appearances" gets a new version every piece is
  re-coloured. Without it, the sync won't re-import piece parts (so it never
  wipes the user's colours).
- **Assembly "Pieces > Chess Set"** (user, 2026-11-22): a Fusion-only design
  built by the sync from **references** to the part designs (standard height,
  white row and black row, one square apart; each piece a component holding its
  top, shared middle, bottom and crown). When parts get new versions, the sync
  moves its references to the latest and saves it. It's built once every
  standard-height part exists in Fusion. (`saber-set-standard.step` is still
  written as a plain STEP copy of the set.) State and log: `CAD/_sync/fusion-sync-state.json`,
  `fusion-sync-log.txt`. Fusion must be running; otherwise it syncs at the
  next start.

## How to work on it

- **Generated, not hand-drawn.** The silkscreen, outlines, guides and mounting
  holes are all produced by `Chess Board/tools/make_boards.py`. Change the
  design in the script, then run:

  ```powershell
  & "Chess Board\tools\run_make_boards.ps1"
  ```

  It uses KiCad 9's bundled Python
  (`C:\Program Files\KiCad\9.0\bin\python.exe`). `fonts.conf` points font
  lookup at `Chess Board/fonts/`, so Roboto Mono doesn't need to be installed. All text is
  converted to outline shapes, so the boards and Gerbers look the same on
  any machine.
- **Coordinates:** the script works in assembled-board millimetres: 448 mm
  square, playing area starting at 44 mm. Each tile is shifted onto its own
  KiCad page at a 20 mm offset.
- **Safety:** the script **skips** any tile that contains footprints, tracks or
  zones it didn't create itself, unless run with `-Force`. Once real layout
  (LEDs etc.) starts on a tile, confirm with the user before regenerating it.
  **The tiles now carry the NFC readers** (`make_reader_tiles.py`, see *Full
  board*): regenerating the art means `run_make_boards.ps1 -Force` followed by
  `run_make_reader_tiles.ps1`. Once the user routes a tile by hand, neither
  may be run on it again.
- The back-silkscreen tile ID sits in the border's label row (*Silkscreen (back)*); its
  positions were measured against the routed copper, so recheck them if a bottom part moves
  into the border.
  Schematics are never overwritten.
- **KiCad 9 Python gaps:** page size and stackup aren't exposed to Python, so
  the script edits the saved file text and then loads and re-saves it through
  KiCad.
- **Verify after every change:**
  - `kicad-cli pcb drc` on each tile, expecting 0 violations
  - `kicad-cli pcb render --side top` to check it visually
  - refresh `PCBs/concepts/Board Overview/preview-overview.png` from the overview board
- **New piece parts:** whenever new files land in `PCBs/lib/inbox/`, run:

  ```powershell
  & "Chess Board\tools\run_make_pieces.ps1"
  ```

  It does the following, and is safe to rerun:
  - copies the STEP models into `PCBs/lib/ChessBoard.3dshapes/`
  - imports footprints and symbols into the `ChessBoard` library, upgrades
    them to KiCad 9, and rewrites footprint/3D-model links to the project
    library
  - matches parts by part number, the STEP header name, or the footprint
    named in the symbol
  - gives a part with only a STEP model a placeholder `<part>_ModelOnly`
    footprint (no pads), which is deleted once a real footprint arrives
  - builds or refreshes `PCBs/test boards/piece boards/<part>/` and its renders,
    and rewrites its `STATUS.md`

  Also handles `.zip` downloads and legacy `.lib` symbols. `-NoRender` skips
  the slow 3D renders. Then:
  - look at the new `-iso.png`
  - remake `PCBs/test boards/piece boards/pieces-overview.png`
  - update *Candidate parts: where everything is and where it stands* above
- **3D model alignment:** vendor STEP files often sit wrong, e.g. centred on
  the body, or lying on their side. Fix them per part in
  `tools/pieces.json` (`model_offset` in mm, `model_rotate` in degrees). Check
  with `kicad-cli pcb render --side front`.
  - KiCad's model rotation turns the opposite way to the right-hand rule.
  - kicad-cli reads a leading `-` in `--rotate` as an option, so write `305`
    rather than `-55`.
- **3D-printed base:** generated by `tools/make_base.py` (FreeCAD 0.21's
  bundled Python, OpenCASCADE). Change the design in the script, then run:

  ```powershell
  & "Chess Board/tools/run_make_base.ps1"
  ```

  It rebuilds `CAD/Board/` and its `preview-*.png` renders
  (`tools/render_base.py`, a small numpy z-buffer renderer in normal Python).
  The script reports each piece's size and whether it fits the P1P. Check
  every piece is a single valid solid. Board facts (448 mm, chamfer, hole
  positions) are copied from `make_boards.py`; keep them in sync.
- **Use the latest KiCad renders of the real board in CAD pictures** (user,
  2026-12-18), never a plain checkerboard. `tools/render_tiles.py` renders the 4
  tiles into `_build/tiles/` and re-renders any tile whose `.kicad_pcb` is newer;
  `render_base.py` draws them through `board_planes()` (pass `planes=` to
  `render()`), so a base rebuild always shows the current board.
- **The user's site** (<https://sensei82013.github.io/projects/chess/>, repo
  `Sensei82013/Sensei82013.github.io`) shows these renders: update it when the
  board or base changes visibly. Its own AGENTS.md wants a pull request and a
  review before merging to `main`, which publishes it.
- **Piece board safety:** a piece board with tracks, zones or extra
  footprints isn't regenerated unless you pass `-Force`.

## Open items and tasks

**Rule (user, 2026-11-22): at the end of every reply, remind the user of each
item still under *Active tasks*, as a short numbered list, until they say it's
done.** When the user confirms an item, delete it here and note it in the
change log. New tasks that come up go into *Active tasks*; things that are
waiting on a decision or not started go into *Backlog*.

### Active tasks

1. **NFC check on the tapered pawn** (2026-11-24): its metal starts ~6 mm up
   and is 21.7 mm across at the bottom (just under the 22 mm tag), below the
   ~8–10 mm the *Brass ballast* rule asks for. Bishop and knight are fine again
   (bishop's metal now starts 12.9 mm up; knight is a Ø18.6 cylinder from
   9.1 mm). Test the pawn on the 2×2 board, or raise its printed bottom too.
2. **Ground cut in two under some readers: solder the wires on Tile 1, fix the board files** (found 2026-12-25): LED and link traces split the ground under the reader, so capacitors reach the chip's ground only over 130 to 308 mm of copper. DRC doesn't show it.
   - **Tile 1 (user):** solder two short wires on b1 (USB unplugged; `firmware/chessboard/lab/2026-12-25/b1-ground-wires.png`) and test it with rook 2, which b1 and a3 can't read. If it reads, a3 needs only wire 1 (7 mm), and wire 2 (4 mm) on d1 and d2 is optional; then `calibrate` those squares. This is the proof that the cut is the cause.
   - **Board files ("Routing & layout" session, user 2026-12-25), before ordering any tile:** A1-D4 a3, b1, d1, d2; E1-H4 f1, h1, h2; E5-H8 e8, g8; A5-D8 a8, c8; and the joined boards in `PCBs/concepts/`. Join the ground beside the reader, inside its own band, never across a slot line. Check with `tools/ground_paths.py <board> --all` after any routing change; aim for under 60 mm.
3. **B2 on the 2×2 test board resets with its field on** (2026-11-26): inspect
   B2's antenna path (RFO1/RFO2 → 270 nH → caps → coil) for a short, a solder
   bridge or a wrong part, and its VDD_DR / +3V3 decoupling. Then check that B2
   runs at `d_res` 0. (A2, A1 and B1 are confirmed: with 4 tags at once they read
   every poll at full drive, and only B2 browns out.)
   **Likely cause (2026-12-25):** B2 is the only square there whose ground is cut in two (112 mm from
   capacitor to chip, the others 36 or less), like Tile 1's b1: see the ground cut task above.
4. **Magnet target part** (2026-11-28): find a stronger ferromagnetic part for the
   tiles' L1 spot (and L2–L5, the same part since 2026-12-05), to the spec under
   *Centre post* → *Magnet target part* (the user is giving this to another agent).
   Meanwhile L1–L5 carry a same-size JLC part (fitted 2026-12-06): cjiang FXL0420-3R3-M,
   C167207, about the same pull as the Bourns part it replaced.
5. **LEDs on the other three tiles** (2026-11-28; copied 2026-12-05, see *LEDs* →
   *Copied to E1-H4, E5-H8, A5-D8*): all 63 LEDs fed on every tile (the last pair
   on E5-H8 and A5-D8 applied 2026-12-05), DRC 0 unconnected and parity 0 on all
   four. Finish decided: lead-free HASL. JLC order files written 2026-12-06
   (`Tile <name>/fab/`). STEPs exported and the base rebuilt on them 2026-12-18.
6. **USB-C J2 through-hole for JLC assembly** (user, 2026-12-15: "add the through holes to the usbC such that we can have it be auto populated by jlcpcb"):
   **Done on A1-D4 on 2026-12-15**: J2 is now the Hroparts TYPE-C-31-M-12 (LCSC C165948, JLC Extended) with plated shell slots and
   two pegs; it is in A1-D4's BOM and CPL (fitted by JLC at (24.966, -36.2), bottom, 90°; the fit puts its pads within 0.3 mm of ours),
   and the schematic, footprint, 3D model and tools agree. (The STEP re-export and base rebuild were done 2026-12-18.) Left: (a) glance at JLC's placement
   preview for J2 when ordering, and confirm the 0.6 mm pegs and 0.6 × 1.4 / 1.7 mm slots pass JLC's drill check; (b) the new USB
   fan-out has not been plugged in: check on the first board that VBUS, CC and D+/D− still work and the shell sits flush.
   **The A1-D4 the user has and will test soon has R31 = 33 Ω, not the 220 Ω now in the files** (2026-12-19): unplug USB before lifting a tile.
7. **Tile 1 bring-up** (2026-12-21): J2 reflowed by the user (2026-12-23); the board joins the home Wi-Fi, serves the app and takes firmware over Wi-Fi (`ota.ps1`, which tries `http://chessboard.local/` (v1.8.6), then asks the board over USB: the router restarted on 2026-12-24 and moved it from .28 to .10). **Readers fixed 2026-12-23 (v1.8.1)**: the chip select now leads and trails the clock. **v1.8.2**: b1, d1, d2, d3, a3 and c4 (and d4 now and then) can't run at full drive, because their antennas draw far more current (`iq <square>`; b1's own field at d_res 10 is bigger than a1's at full drive); they now run at d_res 11, where all 8 of the user's tags read (v1.8.3: b1 and d2 93-98 %, d1 75-97 % but shown steadily, the rest 100 %). a3 decodes noise on ~16 % of polls with no tag, which made ghost pieces until v1.8.4 (on every square, replies that aren't a tag's ATQA now count as noise, and 8 unidentified answers in a row are needed). v1.8.4 ran on the board 2026-12-24: healthy squares 100 %, a3's junk all counted as noise and no ghost. v1.8.6: d1 had started a session at d_res 12 (three unclean checks at 11), deaf to its tag; it now stays at 11 unless the chip resets. **v1.8.7 (2026-12-25): calibrated with a tag on all 16 squares** (`calibrate <square>`, saved on the board; table in the firmware README): every square read 139 or 140 of 140 polls, b1 included (62 % before; a lower receiver gain fixed it). The 16 tags are the black pieces, labelled by the user and registered with `assign`. d2 and a3 read at one drive level only. No reader may be driven hard to test it: d1 pulled the whole board's supply down. Left: calibrate again with the tile face up and the real pieces (the tags were on the underside); see what `restarts` says after the next unexplained restart (the board restarted at 8:45 on 2026-12-24 with no record of why); time how fast d1 and a3 clear a lifted or tipped piece; b1 and a3 miss rook 2 (see the ground cut task); confirm the ripple and the voice by eye and ear. **Rev B: retune the readers' matching network** for the tile coils (measure them; the 2x2 board's demo values were never recomputed, and the sim predicted they resonate at ~17 MHz). **v1.11.0 on the board since 2026-12-27**: drive limit off on its squares (old capacitors), except `limit d1 11`, because d1 missed about 1 poll in 8 after some starts at its calibrated 10 and none at 11; then all 16 squares read every one of ~100 polls each.
8. **Web app** (2026-12-22): keep iterating in versions (see *Web app*). Open for the user: where the hosted setup page lives, the Claude API key for boards given away (proxy), the long-distance transport (Lichess Board API or a relay). Kokoro voices done in v1.6.0: on Tile 1, USB-flash the new partition table, upload `voice\voice.bin`, and listen.

### Backlog

- Tiles rev B: retune the readers' antenna matching network for the tile coils (b1, d1, d2, d3, a3, c4 on Tile 1 draw too much current at full drive; measure the coils, recompute with ST's tool); found 2026-12-23.
- Tiles rev B: a 100k pull-down on each tile's MISO (U5 pin 12), which floats whenever no chip on the tile is selected (74LVC125 inputs must not float); found 2026-12-23.
- Firmware (`firmware/chessboard/`): bring it up on the first tile (README steps);
  then Wi-Fi and the web app, remote play / engine opponent, voice clips, OTA.
- Base: source the clear silicone O-rings (2 mm section: 60 × ~33 × 2 mm, plus 4 × 31 × 2 mm for the d4/e4/d5/e5 posts) for the square posts, and test-print one post with a ring and an LED to see the glow.
- Base: print and test-fit the carved-wood variant. Not decided yet:
  - power/USB port
  - any more style variants

- Piece tracking (per-square NFC chosen). Not decided:
  - tag type
  - final call on one chip per square (64) vs. multiplexed coils
  - 2 or 4 copper layers
  - **Deferred by the user ("we'll add it when needed"):** an analog switch
    so one ST-Link header can flash several STM32s on the full board. See
    *One ST-Link for several STM32s* under the NFC test board table
  - NFC 2×2 test board: route the readers, add the STM32G070, power and
    headers, then the schematic
  - Full board tiles (readers placed, schematics linked 2026-11-21): SPI bus
    routed on all four tiles and the link lines on all but A5-D8's J3 corner
    (2026-11-22); the +3V3 bus between readers, +5V to each regulator and the
    U3/U4 leftovers still to route
  - Link, option B (placed 2026-11-22, see *Master tile and tool-free
    link*): route the root circuits (user) including the new ESD parts; check the MAX98357A SD_MODE resistor; design the printed post (magnets
    under the 4 ferrites, the post PCB 4.0 mm under the tiles, a notch in
    the base ledge for the ESP32 and USB-C on A1-D4's west edge); test a
    magnet + ferrite and the ESP32 module next to a coil on the 2×2 board;
    decide on column panels
- Mechanical joining of the tiles: outer edges keep their M4 holes; inside
  the board the tiles are held by the magnetic posts of the inner support (see
  *Master tile and tool-free link*). No screws or holes inside the playing area.
- Fab ordering: the order files are written, every BOM line with an LCSC number (2026-12-06,
  *Order files*); ordering is the user's.
- Pieces:
  - Choose a component for each piece type from the DigiKey list.
  - Gauge size and looks from the piece test boards and their renders.
  - Decide what to do about parts whose pads don't fit the 1/2 in disc
    (7447075, CTX20-2-52LP-R).
  - SHBC24W-2R1B0065V: no footprint (KEMET offers none), and it's wider than
    a square. Draw a footprint from the datasheet only if it stays a
    candidate.
  - Fill in the colours not stated yet.
  - Design the body/mount: first pass in `CAD/Pieces/` and `CAD/Concepts/` (3 styles × 3 heights); user to pick a direction.
  - Saber in three sections (built 2026-11-21): print the tops and bottoms
    and a plastic stand-in for the middle to test-fit; then get CNC quotes for
    the 316L middles on Xometry (annealed bar, bead-blast or satin, no
    plating; quote brass alongside to compare).
    Open: the short rook is glued (no room for a bolt); the rook's brass is
    0.6 mm at the flute bottoms; the pawn foot is 24.6 mm (above FIDE for the
    short pawn).
  - Brass ballast: run the brass-slug test on the 2×2 board, then set the
    slug size and plastic gap, and check the body generator's ballast well
    and tag pocket against the *Brass ballast* rules. Buy on-metal NFC
    stickers (see *The on-metal NFC stickers*: NTAG213, ~20–23 mm, 2–3
  kinds) and brass rod for the test.
  - The piece boards are board-only for now. Their schematics are empty.

## Change log

- **2026-11-14:** Started the project.
  - Standard board decided: 8×8, 55 mm squares.
  - Black-and-white "Roboto techno" style chosen (chessboard.svg).
  - Inverted inset outline added to every square.
  - Goal set: 4 equal PCBs, white silkscreen on black, LEDs later.
  - KiCad 9 project created by upgrading the empty existing `Chess Board`
    project.
  - Tiles set at 264 mm (quadrant plus border), full silkscreen generated.
  - Mounting holes: first M3 near the edge. Changed to M4 4.5 mm plated with a
    6 mm pad, then moved in line with the labels with 9 mm pads.
  - Rule added: agents update this file whenever the vision changes.
  - Pieces direction set: power electronic components, aesthetic only, all
    subject to change:
    - rooks are big electrolytics; white ones gold or silver, bare or with a
      light sleeve
    - knights are ~1 in toroids with exposed 18–10 AWG wire, orange (white)
      and red (black)
    - bishops are transistors with heatsinks
    - the queen is a bare STM32 and the king an STM32 with a heatsink
    - pawns are small capacitors and covered inductors
    - each piece is on a round PCB with a metal or plastic body
  - DigiKey "Chess" list recorded with its first 6 candidate parts.
  - `Chess Board/stp files/` chosen as the home for STEP files and 3D
    modelling reference.
  - `Chess Board/footprints and symbols/` added for vendor KiCad symbols and
    footprints. STEP models downloaded for all 6 list parts. Symbols and
    footprints downloaded for 5 of them; KEMET offers none.
  - Project library set up in `lib/`: symbols, footprints and 3D models, fed
    from the two inboxes by `tools/make_pieces.py`.
  - Piece PCB constraint set: a circle no bigger than 1/2 in (12.7 mm).
  - One test board per candidate part added in `pieces/`, "to gauge size and
    aesthetic".
  - Findings: 2 parts' pads don't fit 12.7 mm, and the KEMET choke is wider
    than a square.
- **2026-11-15:** Board corners chamfered: 10 mm at 45°, on the assembled
  board's outer corners only. Chamfering every tile corner was rejected because
  it would leave notches mid-edge and a hole at the centre.
- **2026-11-15:** Candidate parts section rewritten as one status table with
  file locations, measured from the STEP models (user request). The Eaton
  CTX20's size was corrected to ~12.5 × 7.5 mm (earlier written as ~16 mm).
- **2026-11-15:** Base added: a 3D-printed test base that raises the PCBs to
  leave room for electronics. It's printed on a P1P in black PLA in 4 or more
  pieces. The final base will be CNC metal or Form 4L SLA. First variant is
  "carved-wood". The P1P's 256 mm limit meant 9 pieces instead of 4, because
  a 264 mm tile quadrant plus its frame doesn't fit.
- **2026-11-15:** Piece tracking added to the vision: the board should know
  where all 32 pieces are at all times, by NFC or another wireless method,
  without hurting the look. Per-square NFC coils are the leading idea; load
  cells were raised and doubted by the user. Nothing decided yet.
- **2026-11-15:** Base joinery changed at the user's request.
  - Bowtie keys and dowels were replaced by puzzle-piece (jigsaw) bottoms.
  - Press-fit 6 × 3 mm magnets were added in the seam faces, in holes 0.1 mm
    under the stated diameter.
  - Insert holes were resized by the user's rule (smallest OD + 0.25 mm).
  - The folder was renamed `carved-wood-PLA`, because a CNC version will
    differ.
- **2026-11-15:** The user will route the test board themselves and asked
  for schematics. Schematic generated from a shared netlist file
  (`tools/nfc_netlist.py`) and checked against KiCad. User's decisions:
  linear regulator instead of a buck, a jumper for the reader supply, one
  Samtec STDC14 header for the ST-Link. `VDD_A` uses ST's demo-board value
  (2.2 µF + 10 nF) in place of the user's suggested 100 nF.
  `run_make_nfc_test.ps1` now writes the board and the schematic.
- **2026-11-15:** The user has a VNA, wants an STM32 (agent to pick the
  cheapest readily available one) and expects 3.3 V, open to a 5 V → 3.3 V
  buck. Picked STM32G070RBT6. Proposed readers on 5 V with a 3.3 V LDO in
  place of a buck (awaiting the user). All 4 readers got a first-pass
  placement on the test board; nothing is routed.
- **2026-11-15:** ST25R100 datasheet and antenna guide downloaded (user
  approved) into `Chess Board/datasheets/`; chip symbol and footprint added
  to the library. A project KiCad skill was added at
  `.claude/skills/kicad/SKILL.md` at the user's request, so agents don't
  re-learn KiCad; keep it current when a new KiCad quirk is found.
- **2026-11-15:** NFC hardware design started with a 2×2 test board (coils
  only so far). "Scan one coil at a time" was dropped as a rule at the
  user's request: scanning is firmware's to tune. MFRC522 ruled out
  (last-time-buy); ST25R100 proposed. `fonts.conf` was repointed to
  `Chess Board/fonts/`, because the fonts folder had been moved there.
- **2026-11-15:** Per-square NFC chosen for piece tracking. Consequences the
  user accepted: piece bodies are SLA (metal dropped), the base/frame is
  non-metal (CNC metal dropped), no copper pours or ground planes near the
  coils, and LEDs are now unlikely. The user is leaning to one reader chip
  per square (64 total).
- **2026-11-15:** Cleaned up after the base work landed: removed the stale
  `base/carved-wood/` placeholder from the project layout (the folder is now
  `carved-wood-PLA`, documented under *Base*) and repaired the
  `run_make_base.ps1` command path (written with forward slashes so the
  `	` and `
` in a backslash path can't be turned into control characters).
- **2026-11-15:** Square-size reference corrected after checking FIDE C.02
  (Chess Equipment without Electronic Components, from 1 Mar 2026): 5–6 cm,
  not 5–6.5 cm. Our 55 mm squares still comply. Added a note on how the board
  compares with the rest of the standard.
- **2026-11-15:** Added *Piece regulations*: FIDE C.02 piece heights, base
  sizes, colour/finish and stability rules as the default sizing guide
  (reference, not a decision). Flagged that orange vs red knights may not be
  colour-blind safe. The user is handing the pieces work to a separate agent.
- **2026-11-15:** 45° fillets added between each rib-seam foot pad and its
  rib, at the user's request, so the centre cross prints upside down with no
  overhangs.
- **2026-11-15:** Board shrunk at the user's request (528 mm felt "too big").
  Squares 55 → 50 mm (FIDE minimum), border 44 → 24 mm, so tiles are 224 mm
  and the board 448 mm. The border now holds one row of labels and holes
  14.5 mm out from the squares; holes are on a 100 mm pitch. The base was
  resized to match (486 mm, still 9 pieces). The NFC test board was left at
  55 mm because the user is routing it.
- **2026-11-15:** The user decided the NFC 2×2 test board moves to 50 mm
  squares to match the resized tiles. Not done yet; another agent is working
  on the test board and will be told.
- **2026-11-15:** NFC test board resized to 50 mm squares (130 mm board,
  30 mm coils) to match the tiles, autorouted with Freerouting and applied.
  The user then re-routed by hand from A2 and asked for the other readers to
  copy A2's placement; `tools/copy_reader_layout.py` does that.
- **2026-11-15:** Ground-pour keep-outs around the NFC coils changed to
  slotted octagons 3 mm clear of each coil (user approved), because the
  square keep-outs let the pour touch the coils and ring them.
- **2026-11-15:** Base re-split from 9 pieces into 4 quadrants, one per tile,
  at the user's request, now that the 448 mm board fits. Seams are on the
  centre lines. The puzzle tabs shrank to a Ø9.5 head so a quadrant with
  tabs stays inside the P1P's 256 mm.
- **2026-11-15:** Rib crossing at the base's centre removed at the user's
  request: a 40 × 40 mm opening, with the inner arches moved out so each
  half-rib ends on a solid leg instead of overhanging.
- **2026-11-15:** Reader made modular at the user's request: A2's crystal group
  and VDD_IO caps pulled up to clear the next coil's keep-out, A2's layout and
  routing repeated on B2, A1 and B1, and all keep-out slots turned west so
  the pattern repeats across a tile.
- **2026-11-15:** Base interior redesigned at the user's request: all ribs,
  arches and rib pads removed ("not necessary and will get in the way of
  some electronic components"). The outside is unchanged. 8 male puzzle tabs
  on the inside of the walls are ready for a custom inner support, to be
  printed once the PCBA is ready.
- **2026-11-15:** Reader chip turned 90° so the SPI lines leave east instead of
  diving into the next coil's keep-out (the user's concern). Components only
  were placed, at the user's request; old SPI and supply traces in the reader
  areas were removed for the user to re-route.
- **2026-11-15:** Magnet holes added in the inner wall face above each
  inner-support tab (2 per tab, 16 total), at the user's request.
- **2026-11-15:** A2's placement and routing (all but the STM32 nets) repeated
  on B2, A1 and B1. Top-layer pour A/B test set up per column for VNA
  comparison: column A 6 mm keep-out, column B no top pour over the square.
- **2026-11-15:** Readers moved from 5 V to 3.3 V at the user's request ("keep
  it all 3.3V logic"): net VRD merged into +3V3, keeping its routing, and the
  5 V / 3.3 V jumper JP1 removed. Reverses the earlier 5 V reader supply.
- **2026-11-16:** NFC 2×2 test boards ordered from JLCPCB. VNA and bring-up test plan written as a Claude doc (link in the test board table).
- **2026-11-16:** Goals of the NFC 2×2 test recorded in the test board table (user request).
- **2026-11-16:** Piece tag planning started: each piece gets a passive NFC sticker (no coil or switch to design), ~20 mm, one size for all, in the foot, kept away from metal and ferrite. Proposal only.
- **2026-11-19:** Piece bodies started at the user's request: 3 styles (tech, classic wood, organic) × 3 heights (FIDE −10%/standard/+10%), with black slightly different from white. Built for 3D printing, with a tag pocket, a ballast well and a PCB seat in each body.
- **2026-11-19:** User chose the tech style for the pieces; elaborate it with more texture and features and keep FIDE heights and base sizes. Asked for ideas on holding the PCB in place.
- **2026-11-19:** User asked for a less symmetric, softer piece stand with 45° accents, inspired by lightsabers: new `saber` style added next to `tech`. Also repaired this file's special characters, which an earlier agent edit had garbled (encoding).
- **2026-11-19:** Saber pieces reworked at the user's request: switches removed, bodies made wider, and a different hilt for each piece so the user can choose and iterate.
- **2026-11-19:** Pieces get a **brass ballast slug** in the foot to make them bottom-heavy (user's choice). This reverses "no metal in the piece bodies". It works only with an on-metal (ferrite-backed) NFC tag and a 2–3 mm plastic floor between the tag and the brass. Brass was chosen over aluminium because it's ~3× denser, cheap and easy to get, and both metals shield the tag the same way. Tungsten resin is the last resort because of cost. Rules and the test-board check are under *Brass ballast*.
- **2026-11-19:** On-metal (ferrite-backed) NFC stickers written up under *Brass ballast*: what they are, which way up, what to buy (NTAG213, ~20–23 mm, 0.10–0.20 mm ferrite), and the links found. Nothing bought.
- **2026-11-19:** No felt under the pieces (user: looks better); smooth SLA bottom, film or inset pad only if testing shows scratching. Tag-to-coil distance now ~2–2.5 mm. Brass rule 5 expanded for pieces of different heights: same slug diameter and gap everywhere, only the height (weight) changes, which leaves the tuning unchanged because the field only sees the slug's bottom face.
- **2026-11-19:** Saber design guidance from the user: references (Saberproject Lightsaber Database, The Saber Museum), fewer thin O-ring grooves, bigger 45° emitter-style cuts with a smaller cylinder rising out of a larger one, and more vertical ribbing.
- **2026-11-19:** Saber tweaks from the user: rooks completely cylindrical (no angles), king and queen tips conical instead of chamfered/cut, knight grip with O-rings instead of vertical cuts.
- **2026-11-19:** Saber: all ribbing cut inwards only (queen and pawn ribs became flutes), bishop flutes all round, king and queen tops made into crowns framing the chip (user).
- **2026-11-20:** Saber king and queen crowns made asymmetric at the user's request: an arc of triangular points plus an arc of rounded lobes round the rim, and diamond and round holes through the band.
- **2026-11-20:** User asked how to join brass and plastic (screws, a brass screw at the bottom, or a plastic thread into tapped brass). Advice recorded under *Brass ballast → Joining the brass and the plastic*: nothing from underneath (the tag is there), brass/nylon fasteners only, no heat-set inserts in SLA. Recommended: a two-part piece, an SLA foot cup holding tag, spacer and a brass hex-head bolt, with the upper body screwed down onto it; bolt length sets each piece's weight. Not decided.
- **2026-11-20:** User bought 50 Dedoda anti-metal NTAG215-compatible stickers, 25 mm (Amazon B0GWKNL4PL). Right type, but 25 mm doesn't fit the pawn or rook feet; proposed using them for the test board and buying ~20 mm on-metal tags for the pieces. Not decided.
- **2026-11-20:** Saber king and queen crowns redone as real arched crowns from the user's photo (fewer ornaments, big arches over the chip, negative space): symmetric, which replaces the asymmetric rim from earlier the same day. The arched top is a separate glue-on cap, since the arches close over the PCB.
- **2026-11-20:** User asked for a trustworthy 20 mm anti-metal tag, transparent preferred. Recommended Shop NFC's 22 mm on-metal NTAG213 (genuine NXP); noted that on-metal tags can't be transparent (opaque ferrite).
- **2026-11-20:** Brass joint built into the saber bodies at the user's request. A screw-on foot cup didn't fit the pawn, so each piece is now a hilt and a round core plug, a 3/8" hex brass slug in a pocket above the tag stack, and an M4 brass bolt from under the PCB clamping it all; the tag sits between a 2.5 mm floor disc and a 0.5 mm cover disc glued in from below. Saber foot flange raised to 4.4 mm minimum. Exploded view in `piece-bodies/saber-SLA/preview-exploded.png`.
- **2026-11-21:** User's goal for the 3-part piece is a visible **brass middle body** ("3D printed top, into brass body, and brass body into 3D printed bottom", "silver brass"), not a slug hidden in a print. Recorded with the RF rules it needs (printed foot and pommel, brass starting ~8–10 mm above the tag, hollow closed-bottom cup, one through-bolt, same alloy for both colours). Not built yet. Also noted that the floor disc is glued into the recess, not fixed to the slug.
- **2026-11-21:** User ordered Shop NFC's 22 mm on-metal NTAG213 stickers for the pieces. Tag size is now 22 mm in all 32 pieces; the piece bodies (drawn for 20 mm) and the pawn foot still need updating before printing. The 25 mm Dedoda tags stay for the test board.
- **2026-11-21:** Saber crowns: crosses and fleurs removed (user), replaced with a futuristic look that keeps the thin arches: slim fins, a needle with a halo on the king, an orb with a ring on the queen. Grips of the knight, bishop, queen and king made curvy and waisted, strongest on king and queen (user).
- **2026-11-21:** Pieces defined as **three sections** so agents can work on them separately: printed top and bottom in the piece's colour, a **silver brass middle** on both colours (user). On the saber the brass is only the ribbed grip ("the body starts after the emitter"); the rook's brass is its fluted shroud. Piece heights don't change; brass shows from where the grip starts. Interfaces (seam heights, D-key, bolt axis) are fixed contracts. See *Piece sections*.
- **2026-11-21:** Saber rebuilt as **three sections**: printed top and bottom in the piece colour, **silver brass middle** (the ribbed grip only; rook: its fluted shroud), joined by D-keys and one M4 brass bolt from under the PCB into a nut in the bottom. Piece heights unchanged. The brass is a cup bored from the top (2 mm walls), so a standard king is ~127 g. Tag recess set for the ordered 22 mm tags, and saber feet are at least 24.6 mm. Replaces the hilt + core + hidden slug build of 2026-11-20.
- **2026-11-21:** Knight: the rings are now real rubber O-rings (2 mm Buna-N, stocked McMaster sizes) in grooves, not part of the brass, and its grip is a straight cylinder again (no waist), on white and black (user). Fasteners checked on McMaster at the user's request: brass M4 screws only go to 25 mm, so the M4 × 30–60 cheese heads were replaced by stocked brass socket heads, plus a brass male-female standoff in the nut where 25 mm doesn't reach.
- **2026-11-21:** Full 8×8 reader board started at the user's request: A2's hand layout and routing from the NFC test board copied onto all 64 squares of the four tiles, with a placed (unrouted) STM32G070, power and headers per tile; SPI bus and inter-tile connections left unrouted (user). North tiles have their cells turned 180° so rank 5's readers don't cross the tile join. The back tile ID was moved into the outer file street to clear the readers. See *Full board: readers on the four tiles*.
- **2026-11-21:** Tile schematics generated at the user's request (root + 16 reader sheets per tile) and every tile footprint linked to its symbol, so the tiles can be updated from the schematic. Agent chose the MCU pin map: IRQs on PB0–PB15 (one EXTI line each), selects on PC0–PC12 and PD0–PD2. Parity 0 on all four tiles.
- **2026-11-21:** The user moved D4's RFI1 and XTI vias off the pads by hand; repeated on all 64 squares with `copy_tile_square_edit.py` (keeping the crystal pad's B.Cu stub the edit had dropped). The tiles are now the user's: no regeneration. The user is considering 5 boards (4 reader tiles + one MCU/power hub with pogo pins) instead of one STM32 per tile; not decided.
- **2026-11-21:** Tile-to-hub connection: the user wants tool-free "plug and play" assembly, so the SMT nuts and the screws at the tile corners are dropped, and only a few pogo pins per tile. Brainstorm and decision matrix given; agent recommends a small MCU per tile with a 4-contact magnetic spring-loaded connector (5 V, GND, UART) plus magnetic hold-down posts. Not decided.
- **2026-11-21:** Tile-to-hub link decided by the user: 5 boards, each tile keeps its STM32, 4 contacts per tile (GND, +5V, TX, RX). Agent's refinement: gold pads + a ferrous disc on the tile bottom (nothing through-hole), spring headers and magnets on the hub side in a printed centre post, and a magnetic inner-support lattice for levelness. Concept sketch in `hub/concept/`; first-build cost estimated at ~$850–1,300 (unquoted).
- **2026-11-21:** The user found the first-build cost too high and asked for it split into parts, manufacturing, shipping and the rest before more CAD. Split recorded in the *Cost estimate* row, with savings options (HASL, no tile headers, generic springs, column panels, master tile instead of hub). Nothing decided.
- **2026-11-21:** User's cost choices: HASL instead of ENIG, generic spring headers instead of Mill-Max, and a **master tile instead of the hub board** (4 boards; reverses the 5-board plan, the section is now *Master tile and tool-free link*). Each tile keeps a programming header, now 4-pin SWD (SWDIO, SWCLK, 3.3V, GND) for an ST-Link V2 instead of the STDC14. Column panels explained with a drawing; not decided. Open: which tile is the master, and whether the board needs a PC data link (the G070 has no USB).
- **2026-11-21:** User proposed making the whole board **one 448 mm PCB** (JLC makes up to 1020 × 600 mm and assembles up to 460–470 × 500 mm). JLC's online price checked: $241 for 5 bare boards vs $122 for the 4 tile designs; overall first build about the same either way (~$720–1,000). Agent concurs on other grounds (no inter-tile link, no seams); **awaiting the user's confirmation**, so the 4-tile plan still stands. User also wants a **computer link (Wi-Fi web app, maybe ESP32)** and a **speaker** for check/checkmate call-outs: ESP32-S3 + I2S amp proposed, fits on the board, no separate board. See *Single 448 mm board* and *Computer link and speaker*.
- **2026-11-21:** **Single 448 mm board decided** by the user ("Im down with the 448 single board"): reverses the 4-tile split in *Vision* and *Board*, and supersedes the master tile/link design. User asked about one STM32 plus multiplexing, speaker placement, and an ESP32 module vs chip-down; agent recommends one ESP32-S3 module driving all 64 readers (no STM32s), the speaker on the PCB, and the module (not chip-down). None of these three decided yet.
- **2026-11-21:** User decided: **ESP32-S3 only, no STM32s** on the board, and the **speaker on the PCB with no separate connectors**. Agent's answers recorded under *Controller, computer link and speaker*: ESP32-S3-WROOM-1 module reflowed by JLC (not chip-down), placed mid-edge; one slow SPI bus (1–2 MHz) with series resistors, per-quadrant decoders and recommended per-quadrant buffers for the ~0.7–0.9 m runs.
- **2026-11-21:** User decided to include the per-quadrant bus buffers. Asked where the ESP32 fits: scale drawing `esp32-fit/esp32-fit.png`; recommended mid-edge in the border with a notch in the base ledge, not between coils.
- **2026-11-22:** End goal added to *Vision*: the board will be packaged and shipped to friends as a gift to play with (compact packaging, tool-free plug-and-play setup). Because of it the user is reconsidering the single 448 mm board and leaning back to 4 tiles, which pack into a ~28 × 28 × 30 cm box instead of a ~52 × 52 × 10 cm flat one. Comparison given (cost, electronics, assembly, yield, shipping): close overall; with tiles the ESP32-only plan becomes ESP32 on one tile + an STM32 per tile over the 4-pin link. Not decided.
- **2026-11-22:** Back to **4 tiles** (user), mainly for compact shipping; the single 448 mm board is dropped and the master tile / tool-free link is back in force. The user asked to drop the STM32s anyway and use the ESP32 with multiplexing: agent proposed an SPI I/O expander per tile with the bus over 7 spring contacts per tile. Not confirmed.
- **2026-11-22:** Knight down to **2 O-rings** (user). Saber bodies rebuilt with clean CAD geometry at the user's request: every rounded corner is now a true fillet arc in a revolve instead of a chain of short chamfers, waisted grips are one spline, and the brass bore has whole-mm steps (the standard king's brass went from ~1,100 faces to far fewer).
- **2026-11-22:** User keeps the 4 tiles; STM32 per tile vs a single ESP32 left open, and the user isn't sold on the tile-to-tile connection yet (4 vs 7 contacts is no big difference to them). Recorded how the magnets work (steel target on the tile: an SMD steel part, a glued disc or a glued second magnet; magnets can't be reflowed) and a third option: a small ESP32 per tile with wireless data and power-only contacts.
- **2026-11-22:** **Option B decided** (user): one ESP32-S3 on the master tile, an SPI expander per tile, 7 spring contacts per tile (28 in the post), no STM32s. User suggested an SMD ferrite part (e.g. a shielded buck-converter inductor, unpowered) as the magnet target, with the printed stands shaped round it. Agent noted static magnets don't disturb the SPI bus; the things to keep them away from are ferrite-cored inductors in the reader antenna circuits and the coils.
- **2026-11-22:** Magnet target chosen as an agent proposal: a ferrite-shielded SMD power inductor (the user's idea), glued steel disc as fallback. Steel SMT standoffs were ruled out because they need a hole through the board, which would show in the playing area.
- **2026-11-22:** Saber: the engraved letter and number moved from the side of the foot to its flat underside faces (the recess ceiling under the floor disc on every piece, and the ring round the tag recess where it's wide enough), at the user's request.
- **2026-11-22:** **Option B laid out in KiCad** (user: "map the layout in kicad for all the latest changes"). Tiles: STM32s, ST-Link headers and the non-master USB-Cs removed; link pads, ferrite target, bus buffer, SPI expander and decoder placed on every tile; ESP32-S3, USB-C, regulators, buttons, amp and speaker on the master tile A1-D4 (agent's choice); placement only, schematics regenerated, parity 0. Done on staged copies in `tiles_staging/` because KiCad had A1-D4 open; `tools/apply_tiles_staging.ps1` swaps them in. New link post PCB (`post/Link Post`), routed, with 8 four-pin pogo strips; the contacts became 8 per tile (a second GND beside SCLK). Parts found on LCSC/JLC (numbers in `tools/add_link_parts.py`).
- **2026-11-22:** Staged option B tiles swapped into `tiles/` at the user's request, with A1-D4 still open in KiCad (`apply_tiles_staging.ps1 -IgnoreOpen`; backups `*.before-link-20261122-022926.*`); parity 0 and no new DRC problems on all four. Added *Pending user checks*: the user wants reminders every reply until each item is confirmed.
- **2026-11-22:** Piece edits now update the user's existing Fusion designs (new versions of the same files) through the ChessPieceSync add-in, at the user's request, instead of re-uploading.
- **2026-11-22:** Fusion "Pieces - Saber" folder renamed to "Pieces", with a subfolder per piece (user); done by ChessPieceSync.
- **2026-11-22:** Base STEP files (4 quadrants + 2 assemblies) added to a Fusion folder "Board" via ChessPieceSync (user); base rebuilds now sync to it.
- **2026-11-22:** Buttons removed at the user's request (reset = power cycle): GPIO0 stays pulled up for normal boot, USB puts the ESP32 into download mode by itself, and a bare pad pair JP1 (GPIO0 to GND) is the recovery path. Volume is software only (user; no pot). Swapped into the real tiles (backups `*.before-link-20261122-024044.*`); parity 0, no new DRC problems.
- **2026-11-22:** Link and master tile revised at the user's request: (1) reader-select bug fixed: U4's second enable is now the ESP32's reader chip select RD_CS_N (the reset contact became LINK_RDCS), the reader reset moved to U3 GPB0 with pull-down R15, so expander writes no longer clock into a selected reader; (2) USB-C changed to the all-SMD **GCT USB4216-03-A** (no through-holes; user hand-solders it, not on LCSC); (3) magnet target changed to the **Bourns SRP4020TA-3R3M** (carbonyl powder, because ferrite edges snapped in the user's tests), pad 2 open; (4) **L1 moved into the middle of the link pads** (two rows of 4), power/ground/select pads nearest it and the SPI lines outermost (user); the link post is rev B, 32 × 34 mm, with a 6.3 mm magnet hole under each L1. The user's edited A1-D4 root sheet was updated in place by the new `tools/sync_root_sheet.py`, keeping their layout and notes. Swapped in with KiCad closed (backups `*.before-link-20261122-095245.*`); parity 0 and no new DRC problems on all four tiles; the post is routed with DRC 0. The old pending check about a stale open KiCad window no longer applies.
- **2026-11-22:** Link hardware tests (magnet target + magnet next to a coil on the VNA; magnet pull vs the 3.2 N of springs) added to the NFC 2×2 test board's list (user).
- **2026-11-22:** Folder clean-up (user): every KiCad project moved into `Chess Board/PCBs/`, sorted into `product/` (the 4 tiles, the link post, `_staging/`), `test boards/` (NFC Test 2x2, the piece boards) and `concepts/` (the board overview, the ESP32 fit drawing); the library moved to `PCBs/lib/` with the vendor inbox as `PCBs/lib/inbox/` (was `footprints and symbols/`). Old folders `tiles/`, `post/`, `nfc/`, `pieces/`, `tiles_staging/`, `esp32-fit/` and the overview files at the top are gone. Scripts now take their paths from `tools/paths.py`; lib tables and the piece boards' 3D paths were rewritten for the new depths. Every moved board loads with no library errors and the same DRC/parity as before.
- **2026-11-22:** User went through the pending checks: confirmed the A1-D4 sheet edits; dropped the master-tile, contact-order, speaker-pad, IRQ, no-buttons and ESP32-thermal-via items as not tasks (OK with them). USB4216-03-A confirmed as a real stocked part (Mouser, TME, Newark, Future, DigiKey) and its footprint checked against GCT's drawing geometry (exact; pegs left out), so that item is closed. *Pending user checks* became *Open items and tasks* with *Active tasks* (reminded every reply) and *Backlog*; magnet pull vs springs is now a CAD task; a *Firmware* section was added with the RD_CS_N framing rule as a to-do.
- **2026-11-22:** **Middle section changed from brass to 316L stainless** (user; looking at Xometry, which machines 316L). Agent's assessment recorded under *Brass ballast → 316L middle*: annealed 316L is essentially non-magnetic and sits 7–13 mm above the tag behind ferrite; its lower conductivity may cost a little reader Q, so a 316L cup joins the brass one in the 2×2 slug test. Bare bead-blast/satin finish, no plating; fasteners stay brass; generator uses 8.0 g/cm³ for the middle.
- **2026-11-22:** CAD reorganised to match the Fusion project (user): every non-PCB 3D model is now in `Chess Board/CAD/` with `Pieces/<Piece>/` (+ `Short/`, `Tall/`), `Board/`, `Concepts/` (tech, classic-wood and organic styles, the hub sketch, the old 9-piece base) and `Test Parts/`. The old `piece-bodies/`, `base/` and `hub/` folders are gone; scripts take their paths from `tools/paths.py`. ChessPieceSync now mirrors the whole `CAD/` tree into Fusion (folders, moves, new versions, uploads) instead of only the saber standard set and the base.
- **2026-11-22:** ESD protection added at the user's go: TVS arrays, not MOVs (MOVs clamp too high and too slowly for 3.3 V logic and add hundreds of pF). Every tile: U6 ESDA6V1-5SC6 on the 5 link signals and D2 SMF5.0A on +5V at the link pads; master: U13 USBLC6-2SC6 on the USB-C (R1/R2 moved 1 mm apart to fit it). `sync_root_sheet.py` now also adds missing symbol definitions to the sheet. Swapped in (backups `*.before-link-20261122-121110.*`); parity 0 on all four tiles, ERC no errors; new DRC notes are only bottom-silk reference overlaps by the USB-C and thermal-spoke warnings. The ESD task is closed.
- **2026-11-22:** **No STL files in `CAD/`** (user: Bambu Studio makes its own meshes); all 234 deleted, generators write STEP only, and the preview meshes moved to `Chess Board/_build/`.
- **2026-11-22:** **One metal middle per piece for both colours** (user, for cheaper machining): `<L>-Middle.step` (K/Q/B/N/R/P) at each height, from the black build; the white and black middles were checked identical. Local white/black middle files removed; in Fusion the sync renames `<piece>-black-middle` to `<L>-Middle` and deletes `<piece>-white-middle` (user). The sync also colours every piece part from a new "Chess Appearances" design captured from the user's bishop, and builds a referenced assembly "Pieces > Chess Set" that follows part updates. The add-in's logic moved to `sync_core.py`, reloaded on every sync.
- **2026-11-22:** Speaker changed to the reflowable **KELIKING KLJ-01304T-08R07W** (user; LCSC C18186315, 13 × 13 × 4 mm, 0.7 W, rated for two reflows at 260 °C), replacing the hand-fitted INGHAi spring-contact speaker (18 in stock). Footprint copies JLC/EasyEDA's land pattern. Firmware to-do added: cap the volume, since the amp can drive more than the speaker's 0.7 W. Only LS1 was swapped on A1-D4 (moved 1 mm east to x 17), keeping the user's routing and their edited root sheet (fields updated by `sync_root_sheet.py`); backups `*.before-speaker-20261122-140544.*`. Parity 0, ERC no errors; the refill also cleared 6 stale-fill clearance errors along the user's new LINK_MOSI routing.
- **2026-11-22:** Fusion project renamed by the user to "Chess Board CAD"; the sync now remembers the project id (survives renames) and logs a timestamped line when the add-in loads and when each sync starts and finishes.
- **2026-11-22:** Piece part files renamed by the piece's letter (user): `<L>-Top-<Colour>`, `<L>-Bottom-<Colour>`, `<L>-Crown-<Colour>` and the shared `<L>-Middle` (e.g. `K-Top-Black`, was `king-black-top`). Local STEPs renamed and the generator writes the new names; the sync renames the Fusion designs in place (history, colours and the Chess Set's references kept).
- **2026-11-22:** **SPI bus routed on A1-D4** at the user's request ("Beautiful job"): SCLK/MOSI/MISO/RD_RESET, the 16 chip selects and EXP_CS/RD_CS_N/TILE_EN_N, top-layer bundles along the file boundaries, the east edge and the south border, 5 vias per reader tap, 123 vias in all; nothing inside a coil octagon, 10 right-angle slot crossings. U4's decoder outputs reassigned for a planar fan-out (`DEC_REMAP`, firmware table added). Root sheet synced (12 U4 labels), parity 0, ERC no errors, DRC +2 starved thermals only; backups `*.before-spi-20261122-183859.*`. Router kept in `tools/spi_route/`. Added `KICAD_SKILLS.md` next to this file (user) with the KiCad know-how and every KiCad Python tool.
- **2026-11-22:** **A1-D4's SPI bus copied to E1-H4, E5-H8 and A5-D8** (user: "copy/paste the routing from this A1-D4 tile to all the other 3 remaining", moving parts to match was OK). The tiles are shifted/turned images of A1-D4, so the bus, the U5 group with the user's routing in it and (on the turned tiles) the U3/U4 group were moved over with that transform; each tile's U4 got its own `DEC_REMAP` (firmware tables updated). The link lines couldn't be copied (J3 doesn't turn): the user's fan-in into R6–R10 was copied and the rest routed with a new small router (`astar_route.py`): E1-H4 and E5-H8 complete (E1-H4: U6 turned 180°, D2 moved under J3.5; E5-H8: GND stitching vias at J3 and U6, as on A1-D4); A5-D8's long run is in but its J3/U6 corner hookup is left as an active task. On E1-H4 and A5-D8 the U5 group now sits on the far side from J3, so ~190 mm of link line runs before the buffer. Backups `*.before-spi-20261122-233604.*`; parity 0, ERC 0 errors, no new clearance errors. Router notes in `KICAD_SKILLS.md`.
- **2026-11-23:** **NFC coil simulator** (`tools/nfc_sim/`, user: to compare with the lab VNA and then use on the tiles). Predicts every VNA reading in the 2×2 test plan from the board file (coil L/R/Q/self-resonance, coupling S21, the RFO impedance with the network) and writes Touchstone files to compare against; `compare.py` turns a lab sweep into calibration factors. First predictions are in the NFC test board table: ~810 nH, Q ~93, self-resonance ~183 MHz; no visible column A/B difference; the demo-value network resonates at ~17.2 MHz with this coil.
- **2026-11-24:** **King and queen crowns removed** (user: to be redesigned completely) and their tops made **half as wide** (user: thinner at the top than the bottom): a concave fluted taper into a ~17 mm neck that carries the PCB. Crown STEPs moved to `CAD/Concepts/Crowns (old)/`; the sync moves the Fusion crown designs there too (history kept) and removes the crowns from the Chess Set assembly. The 316L middles of K/Q got longer (~54 mm, ~100–117 g).
- **2026-11-24:** Knight O-rings spaced so the metal between bottom plastic, rings and top plastic is three equal bands (user). King/queen printed tops now overhang the metal: a 1.5 mm lip at the seam, then a 45° chamfer in to the neck (user: the inverse of the knight's step).
- **2026-11-24:** **No vertical flutes or ribs on any piece** (user: only ribbing that goes round the piece, so the metal middles are simple turned parts; `SABER_FLUTES = False`); the knight's O-ring grooves stay. **White pieces try golden brass middles**, black keep 316L (user: "try golden brass on the white pieces"): same `<L>-Middle` geometry, two bar stocks; the generator weighs white middles as brass, the renders show them gold, and in Fusion the sync adds a "Metal Gold" (library brass) look to *Chess Appearances* and puts it on the white pieces' middles in the Chess Set. The D-shaped key bores inside each middle still need a small milling step (or a broach) after turning.
- **2026-11-24:** Knight O-rings white (user; white silicone, part still to be sourced). **Every piece now wider at the bottom than the top** (user: "smaller diameter at the top and larger at the bottom, keep the same design otherwise"; `SABER_TAPER`): the bishop/knight/pawn grips taper from a little wider than the shroud at the pommel to the old grip width at the top (bishop keeps its waist), the rook's shroud tapers from 23.4 to 21.6 mm; K/Q already tapered. Side effect flagged as a task: the metal now starts lower and wider than the tag on some pieces.
- **2026-11-24:** Rook back to a **cylindrical** metal body (user). **Bishop, knight and pawn printed tops slimmer** (user; `SABER_SLIM_TOPS`): shroud Ø20.6 mm, the smallest that still holds the 13 mm PCB seat (inner cylinder r 8, slot 1.0, wall 1.3; was Ø21.6–26), grip top 1 mm inside it; the grip bottoms keep their width, so the taper is stronger.
- **2026-11-24:** Coil-keep-out octagons (36 and 42 mm) added to the front silkscreen of every square, opposite colour to the square (user). Applied to the four routed tiles with the new `run_make_boards.ps1 -SilkOnly` (silkscreen only, backups made).
- **2026-11-24:** Knight metal back to a **cylinder** (user); O-rings **white on white knights, black on black** (user). **Taller printed bottoms on the bishop and rook** (user: "cover more of the piece"; `BOTTOM_RISE`): the bottom/middle seam moves up by 35 % of the metal's length (standard bishop 6.4 → 12.9 mm, rook 4.4 → 9.1 mm, limited so the rook's screw still fits; the short rook has no room and is unchanged). This also lifts the bishop's metal clear of the NFC tag.
- **2026-11-24:** Border cut-outs added to the tile outlines (user's sketch, border only): 7 chamfered notches planned against the routed copper, applied with `run_make_boards.ps1 -Notches`. DRC unchanged on all four tiles. Base left as is until the PCB is confirmed.
- **2026-11-24:** Copper finish set to lead-free HASL (silver) in the tiles' and overview's stackup, replacing the gold look (user). User asked about deepening the top-edge notch to ~55 x 18 mm: it clears every part but crosses the 19-net SPI bundle, and the band under it holds the b8/c8 reader parts, so it needs a reroute; not done.
- **2026-11-24:** Tried a deeper top-edge notch (user's sketch, centre x 124, ~55 mm wide) on a copy of A5-D8 by cutting the 19-net SPI bundle where it crosses the notch and re-joining the pieces with the grid router (`tools/notch_reroute/`: `strip.py`, `make_jobs.py`, driving `spi_route/astar_route.py`). **It does not work by script**: at 18 mm deep 15 of 26 re-joins routed and 11 failed; at 15, 13 and 11 mm still 10-14 failed (the b8/c8 reader cells and the 19 parallel lanes leave no room). Needs a hand reroute or moving the b8/c8 reader cells. The test copy was deleted; the board is unchanged (notch stays 28 x 9 at x 134).
- **2026-11-25:** User asked whether an Analog Discovery 2 with custom code can serve as the VNA for the 2×2 test; assessment recorded in the test board table (*VNA*). Then decided ("sounds like ad2 is the way"): test script, logging and wiring drawings written in `tools/ad2/`; `compare.py` now takes the resonance-measured Q (`<sweep>.q.json`) and accepts sweeps with no self-resonance.
- **2026-11-26:** Bring-up firmware for the 2×2 test board (user: check the readers work, with an LED that shows whether a tag is readable): `Chess Board/firmware/nfc_test_2x2/`. STM32G070 bare metal; self-tests each ST25R100, then polls the 4 squares with ISO14443A WUPA and reads the UID. LED on while a tag is present; the UID is printed on the ST-Link VCP. Builds clean; not yet run on hardware.
- **2026-11-26:** Simulated predictions added to the test plan doc's Results tables as "sim" rows beside the lab rows (user): bare coils, coupling, the as-fitted network and the ~285 pF centring hint, with a note on where they come from and how to compare.
- **2026-11-26:** First tag read on the 2×2 board (user: "try different values and find it"). Two findings: (1) the ST25R100 correlator decimation `dec_f` must be 2, because at the default 3 no frame ever decodes; (2) B2 power-on-resets at full drive, a hardware fault still to inspect (active task). The firmware now sets `dec_f` 2 and steps the driver down per reader. The tag (NTAG, UID 04:CC:9A:51:D9:2A:81) reads steadily on B2. A serial console was added for live tuning.
- **2026-11-26:** Square names added inside every coil on the tiles' bottom silkscreen, small and subtle (user), with `run_make_boards.ps1 -CoilLabels`. DRC counts unchanged.
- **2026-11-26:** GND pour added to the link post on both layers (user), cut back from the four corner coils by their octagon keep-out; the M2 screws under those coils must be nylon.
- **2026-11-26:** Link post PCB to snap onto its printed fixture, with no screws, heat staking or anything else added to the BOM (user). Agent's recommendation: order the PCB as it is, and hold it with two printed edge hooks plus 4 locating pins in the existing M2 holes. Snaps through 2.2 mm holes are too fragile to print, and bigger holes don't fit beside the pogo strips. Replaces the nylon M2 screws.
- **2026-11-27:** Pogo strip 3D model added (user, to model the post's height accurately): the maker's STEP from LCSC/EasyEDA, plus a copy at the 4.0 mm working height, both on the library footprint. Checked against the datasheet: tips 5.0 mm above the board at free height, tails 0.8 mm below.
- **2026-11-28:** Active tasks trimmed by the user: the R24 amp-resistor check and the AD2 test plan are closed (the 2×2 test board "works well enough"; revisit for efficiency), the base and printed-post CAD goes to another agent, the magnet-pull spec moved into the *Centre post* row, the firmware to-dos stay in *Firmware*, and the user found white O-rings for the white knights.
- **2026-11-28:** Inner support and link post fixture built (user): a floor
  lattice (4 quadrant crosses + a centre piece) on the base's 8 inner-wall tabs
  and magnets, and the printed centre post for the user's `Link Post.step`,
  held by hooks/cantilevers. Tile supports are left for when the tiles are
  finished. The post takes two stacked magnets per hole.
- **2026-11-28:** **Coils moved to F.Cu** on all 64 squares (user; components stay on the bottom): spiral on F.Cu, bridge on B.Cu, a via in each outer lead, `tools/coils_to_top.py`. The user finished routing A1-D4; its DRC fixes: 2 bus lane gaps, a MOSI via off its lane, the USB-C VBUS pad, 2 +3V3 breaks, and a ground split into 10 islands by the new +3V3 B.Cu run (rejoined with stitching vias and short GND traces, no slot crossed). A1-D4 now has 0 unconnected items and no clearance errors. Backups `*.before-coilstop-20261128-085109.*` on all four tiles.
- **2026-11-28:** Link post fixture: solder reliefs enlarged in all three
  dimensions, and the hook arms tapered and lengthened for FDM (the user is
  test-printing the hooks on FDM with no supports). Best process for the
  hooks: MJF/SLS PA12, or tough SLA resin. **Fusion sync capped at 9
  editable designs** (the user's Fusion for Personal Use licence allows 10).
- **2026-11-28:** Smaller magnets on printed bosses were rejected (too little
  pull). Instead the tiles' magnet target (L1) will be replaced with a
  stronger ferromagnetic part. The spec is written under *Centre post* for
  another agent to search, and the search is added to *Active tasks* (user).
- **2026-11-28:** Base cut to A1-D4's PCBA from its STEP (user): pockets in the
  west ledge for the ESP32 module and the U11 regulator (U2 and the speaker
  needed none), and a USB-C opening through the west wall. Found that J2's
  mouth is 2.05 mm inside the board edge, so a plug can't seat; added to
  *Active tasks* for the user.
- **2026-11-28:** **All four tiles routed** (user: finish the other tiles like A1-D4): A1-D4's reader +3V3 runs, decoder/expander routing and bus rework copied to the other three with the new `sync_from_a1.py`; each tile's regulator laid out like A1-D4's, with 0.6 mm +5V/+3V3 feeds; U3 address straps; A5-D8's link corner routed; ground islands rejoined (E1-H4's link lines kept on F.Cu through the north-east, one documented west-end ground bridge on A5-D8). Notches centred between the labels and given A1-D4's 44 × 5.3 mm shape (user). L1 (SRP4020TA) has a 3D model (user). DRC 0 unconnected and parity 0 on all four; backups `*.before-power-20261128-100808.*`.
- **2026-11-28:** **LEDs back in the vision** (user): 4 per square at the octagon's diagonal corners, glowing to show pieces in danger / the move to make, diffused (LED beside its slot, not under it), never all on. Proposal recorded in *LEDs (planning)*: addressable side-view SK6812SIDE-A chained per tile (no chip selects), fed from the shared MOSI through one gate per tile, free space measured on A1-D4. The user kept A5-D8's west ground bridge.
- **2026-11-28:** The user moved J2 flush with A1-D4's edge (task closed). Base PCBA clearances doubled (1.5 mm round, 2 mm below; USB-C opening 14.85 × 9.5) at the user's request. The post's hooks printed fine on FDM without supports; its solder reliefs deepened (1.5 mm relief + 4 mm channels), its column hollowed (open bottom, 45° roof) and its magnet pockets opened to Ø6.0 (user).
- **2026-11-28:** **LEDs placed on A1-D4** (user: "Good to start testing on A1-D4"): two slots per diagonal side (user), 4.5 × 1.6 mm with a 2 mm bridge between the octagon rims, a side-view SK6812SIDE-A behind each bridge with a 100 nF cap, 63 per tile (none at the board-centre corner, J3 is there); gate U7/U8 (MOSI · LED_EN · EXP_CS) on U3 GPB1; LEDs sheet and root parts added, parity 0. A few +3V3/GND runs and three stitching vias moved for room. Square labels moved into the corner and shrunk to 2.8 mm, back tile ID to 3.5 mm (the slots sit where they were). LED power cap set to **0.5 A per tile including the readers** (user): the master's +5V pogo pin (2 A) carries the other three tiles. Found: power nets bridge the pour slots through their decoupling caps on every tile and on the 2×2 board (new section and task). Not routed.
- **2026-11-28:** **LED slot holes removed** (user: not comfortable with their look); the LEDs stay where they are, the square labels are back at 4.3 mm in their old place, the back tile ID stays at 3.5 mm (5 mm runs into the LED caps). The light is to shine through the board itself (the user's phone-torch check: dimmer through the silk than bare fibreglass, but "good enough"); that and the test-coupon question moved to a separate session. Backup `*.before-noslots-20261128-172311.*`. **Speaker 3D model** made from the datasheet drawing (user) and put on A1-D4's LS1 (backup `*.before-speaker3d-20261128-172549.*`).
- **2026-11-28:** **Base is now 5 pieces** (user: "4 corners and the center piece"): each inner-support cross is printed as one with its base corner (floor beams fused to the wall with a 45° gusset, end blocks dropped), so the inner-wall tabs and the 16 wall magnets are gone; the centre piece is unchanged and drops onto the corners' 8 beam tabs. All 5 are single solids that fit the P1P; no clashes. The other Ø5.9 magnet holes stay as they are (user); only the post's pockets are Ø6.0.
- **2026-11-28:** Floor beams thicker (16 × 16 mm, was 10 × 12) and joined to the walls with fillets instead of the 45° gusset (user): R 50.8 mm (2 in) in plan on both sides of each beam, R 16 up the wall face. The centre piece's arms follow the beam size. Corners ~726 cm³ each, centre piece 150 cm³; all single solids, fit the P1P, no clashes.
- **2026-11-29:** **Plated slits applied to A1-D4** (user: "pretty sold"; route the LEDs neatly, signals bundled, power 0.3–0.6 mm): 426 dashed 0.5 mm slits along both octagon rims, rims 0.8 mm on light and dark squares alike. Four slits on d1's inner E side are left out because they cut band 3's ground off the spine; DRC 0 clearance errors, parity 0. LED 5 V planned per band behind six ferrite beads (FB1–FB6), chain reordered as a walk over the junctions; both live in `tile_netlist` but not yet on the tile. The routing trial was not clean enough to apply (centre junction over capacity, D603 unreachable), so the LEDs are still unrouted. Task 7 (light path) closed: decided.
- **2026-11-28:** Beam fillets extended (user): R 25.4 plan fillets where each corner's two beams cross, and the R 16 wall fillet now runs across the whole flared top face (clipped to the flare, so its ends are vertical). Corners ~742 cm³; still single solids, fit the P1P, no clashes.
- **2026-11-29:** LED auto-routing on A1-D4 stopped (user: "Don't try too hard ... I'll figure it out"): besides the full centre junction, every row-long 5 V/data run cuts the comb pour's teeth and floats the readers' ground caps, which needs hand-planned layers and stitching. The tile keeps the slits and the placed (unrouted) LEDs; the user routes them.
- **2026-11-28:** USB-C opening in the base made snug (user): 12.85 × 7.0 mm, r 1, 0.25 mm per side round the Type-C overmold envelope (12.35 × 6.5). Every other PCBA clearance stays 2× (1.5 mm round, 2 mm below).
- **2026-11-29:** **Square posts with O-ring seats** (user: octagonal supports right inside the coils, clear silicone O-rings round them near the LEDs). All four tiles exported to STEP. 64 octagonal tubes printed with the base corners carry the tiles inside the coils; each has a shelf for a 2 mm clear silicone O-ring whose top touches the tile under the inner-rim slits. Floor rails tie the posts; the centre piece's pads went to 20 mm and its arms to 12 mm so it still drops in. Every part near a post gets the 2× pocket. Corners ~1000 cm³ each.
- **2026-11-30:** Saber body designs swapped between pieces (user): bishop on the rook's cylindrical body, knight on the bishop's curvy body, rook on the knight's O-ring body. Heights, feet and components unchanged (`SABER_DESIGN`).
- **2026-11-30:** Bishop, knight and rook (swapped bodies) built in the earlier lightsaber look, without the 24 Nov slim tops, tapers and taller bottoms (user). The rook's body takes the knight's body height, taller than FIDE for now (user), so the O-ring body fits under its capacitor.
- **2026-12-01:** Bishop's component set to the **IRFP260N** (TO-247) and three heatsinks modelled on it for the user to choose (Würth WE-HTO simple and curved, downloaded with the user's OK; Aavid Max Clip approximated, no model exists). Knight's component set to the **Würth 7447070 at its largest datasheet size** (Ø27 × 11.5 mm, 28 mm above the PCB), so the knight's body is shorter to keep its FIDE 60 mm; the rook keeps the body height it had (`SABER_BODY_H_FROM` now fixes the knight's old 22.5 mm component).
- **2026-12-01:** **Only the O-rings touch the tiles** (user): the square posts' plastic now stops 1 mm under the tile (Z 51) and the O-ring shelf moved up 0.15 mm, so each 2 mm ring stands 0.15 mm proud of the tile's underside (~7 % squeeze) and carries the tile. The rings now set the tiles' height in the middle: if the squeeze lifts a tile off its ledge, lower the shelf (`RING_SQUEEZE` in `make_base.py`).
- **2026-12-01:** O-ring retention fixed (user: would the rings strap on? plastic may touch the board): the seat wall stopped at Z 51, below the ring's middle, so a ring could roll off. It now runs up to the tile (Z 52), as tall as the ring, and carries the tile again with the post's top face; each ring stands 0.1 mm proud (5 % squeeze) so it always touches the board. Replaces the same day's "only the rings touch" version.
- **2026-12-01:** **U3 moves out of the centre** (user): to the b/c street between b4 and c4 with the LED gate, U4 stays. Trialled on a copy of A1-D4: everything routes and checks clean except one decoder line (DEC_A0); waiting for the user before it goes on the tile. The 5 V stays for later (user).
- **2026-12-01:** U3 move re-done from scratch on the moved parts' nets (user): every connection now routes on a copy, with 4 small clearance spots and one gate ground pad left for hand cleanup; the earlier patched copy is kept for comparison. Neither is on the tile.
- **2026-12-01:** **U3 moved out of the centre on all four tiles** (user: "finish the vias ... make it neat ... apply it to the other tiles. Lets get this ordered"): U3 turned −90° in the b/c street between b4 and c4, decoder lines as five straight lanes down the street, EXP_CS/TILE_EN_N on their old loops, copied to E1-H4/E5-H8/A5-D8 with the sync; expander addresses of A5-D8 and E5-H8 changed to 6 and 7 (U3 pin 17 now +3V3 on those two; root sheets and `tile_netlist.py` updated). DRC clean on all four (A1-D4's only unconnected items are its LEDs), parity 0. The LEDs themselves are still unrouted, so the board isn't ready to order yet.
- **2026-12-01:** TILE_EN_N / EXP_CS in the centre of every tile re-laid as two parallel B diagonals 0.6 mm apart from the U3 lanes down to U4's west side, and TILE_EN_N's lower run as one F diagonal (user's sketch: "group the lines closer together"). DRC unchanged on all four tiles, parity 0; backups `*.before-pair-20261201-195107.*`. LED data-chain planning started (comm only, power later): each LED's DOUT faces the next LED counterclockwise round its square, so the natural chain runs down each file's west side and up its east side. Junction rows need an F hop (2 vias) over the +3V3 B row run. Files a and d can pass under their rank-1 readers (on F), but b and c can't: the street-2 bundle fills the south border under b1 and c1 on both layers. Chain order still to settle; nothing routed yet.
- **2026-12-01:** Bishop heatsink chosen: **Würth WE-HTO 40902100191909**, turned so its flanges wrap back over the MOSFET (user: "face inwards"). Bishop's metal middle shortened, the printed bottom taking 35 % of it (user: more plastic visible).
- **2026-12-02:** Knight kept at the 7447070's datasheet maximum (60 mm tall; user). Bishop's metal made thinner (Ø22) and its printed bottom extended up round it as a sleeve for half the metal's height, with window slits showing the metal (user).
- **2026-12-02:** Bishop sleeve: 10 slits, reaching lower (the metal starts lower, ~10 mm up) and stopping 3.5 mm under the sleeve's top (user).
- **2026-12-02:** **LED data chain routed on A1-D4** (user: lay the LEDs out consistently round every coil, take the room from the ones they routed, route the rest neatly along the octagons; data only, power later). LEDs and caps put in one standard place per corner, 59 of 63 links routed with the same stubs and lanes, ground-comb cuts fixed with F hops and 14 stitch vias, applied to the tile (backup `*.before-ledroute-20261202-113002.*`; 0 clearance errors, parity 0). The chain's first three hops (b3 SE and b2 NE are walled in by U4's fan-out) and LD22 (the b/c street south of the centre is closed) wait for the user's decision.
- **2026-12-02:** Tried reworking U4's west fan-out to reach b3 SE and b2 NE (user; stopped at the usage limit, nothing changed on the tile). The F SPI bus bending round U4 sits right over both LEDs, and B parts sit behind them, so each LED has only one open direction. The chain order that fits, and an opening for LD22, are under *LEDs* → *Centre junction findings*. The user is picking it up.
- **2026-12-02:** **LED power, easy part, on A1-D4** (user: "connect what seems easy, I can take care of the rest later"): every LED's VDD joined to its cap, the LED/cap ground pads tied to the pour (2 pockets left), +5V runs between neighbouring LEDs at each junction with no new slot crossings, ground cut-offs re-stitched inside their bands. 9 LEDs are fed (north edge and the a4/a3 corner); 54 in 26 islands wait for feeds (beads). Applied with a backup; 0 clearance errors, parity 0.
- **2026-12-03:** **LED +5V continued in the user's pattern** (user: "keep going with the same ideas I introduced"): the user had routed LED_DIN into b3 SE and fed +5V down the west and into the gate, with F hops at the corridor bottoms and street runs across slot lines. Continued the same way (street runs crossing a slot line as one straight segment, corridor-bottom hops, band 4 along the rank-1 bottoms): 49 of 63 LEDs fed, the +5V a tree, ground whole again (two cuts from the user's runs and several from the new runs re-stitched). East-edge and b/c-street feeds were dropped because they cut the spine or shut band 3's ground in. The LED +5V now crosses slot lines 7 times; beads there are not decided. Applied with a backup; 0 clearance errors, parity 0.
- **2026-12-04:** A1-D4 checked after the user's hand routing (user: "is anything missing? if not, proceed to the other tiles"): not finished. New +5V runs and LD22 cut five reader areas off the ground, 9 LEDs have no +5V, and a lone slit has no reference. Details and causes under *LEDs* → *A1-D4 check*; the other tiles wait.
- **2026-12-04:** A1-D4 ground fixes (user: fix the ground cuts and unfed LEDs, flag anything that needs heavy rerouting): the d-file +5V corridor run moved below the user's +3V3 join (c2 reader's ground back), the c-file +5V jog removed (ESP32 corner and band 2 west back), the lone slit folded into SL1, one GND via joining a3 and b3. Applied after a backup; 0 clearance errors, parity 0, 56 of 63 LEDs fed. Left for the user: LD22 and the b3 SW → SE +5V run still cut the a2/b2 and a3/b3 readers off the ground, 7 LEDs unfed, 4 LED ground pockets (under *LEDs* → *A1-D4 fixes*).
- **2026-12-04:** A1-D4's ground is whole (user: "how are we looking now?"). The user fixed LD22, the centre ground and the LED pockets; the b3 SW → SE +5V still cut a3/b3 because its top-layer part ran through a ~0.7 mm neck under b3's coil-lead via (the pour keeps 0.5 mm clear, 0.25 mm minimum width). It now hops up west of the neck and runs 0.15 mm along the LINK lanes; one stitch via, a dangling via and stub removed. Applied with a backup: 0 clearance errors, parity 0, 56 of 63 LEDs fed; the centre six and d3 SE still need +5V.
- **2026-12-05:** A1-D4's centre six LEDs fed (user: "try the centre gap"): a B run, a short F hop between TILE_EN_N and a GND trace over the +3V3 diagonal, and a B run along y 112.2 above U4's decoder vias, with no other copper moved. Applied with a backup; 62 of 63 LEDs fed, ground whole, DRC clean, parity 0. Only d3 SE is left.
- **2026-12-05:** d3 SE fed on A1-D4 (user: "try d3 SE"): a top-layer run down the east strip between the LINK vias and LD45's lane, into d2 NE's +5V via, leaving the bottom-layer spine alone. Applied with a backup: all 63 LEDs fed, 0 unconnected, DRC clean, parity 0, ground whole. A1-D4's LED routing is done apart from the user's 2 netless tracks and the bead decision.
- **2026-12-05:** The user's netless B tracks on A1-D4 deleted (user: "Delete them"). A1-D4's LED routing is finished: DRC 0 unconnected, 0 clearance errors, parity 0; open only the bead decision at the LED +5V slot crossings.
- **2026-12-05:** **Ferrite beads at A1-D4's LED +5V slot crossings** (user: "add beads yea, but keep their placement as geometrical as much as possible ... only on the bottom layer"): FB1–FB8 (BLM18KG601SN1D, 0603) on the bottom, each centred on its slot line in the existing straight run, so no new routing except two vias at FB6 (that crossing was on the top layer). Each fed run is its own net 5V_FB<n>; the LED sheet and the gate's U7/C12 labels updated. The a-file west +5V runs and data lanes were lined up (x 46.8 / 47.6) so FB3 and FB5 sit alike. Applied with a backup: DRC 0 unconnected, 0 clearance errors, parity 0, ERC unchanged, ground whole, every 5 V net a tree. Supersedes the six-bead plan of 2026-11-28. A1-D4's LEDs are done; next, the other three tiles.
- **2026-12-05:** Active tasks trimmed by the user: the A5-D8 link corner (routed 2026-11-28) and the main power slot crossings (task 5) are closed.
- **2026-12-05:** **More slits on A1-D4** (user: "yes add them ... lmk if you have to move copper significantly"): the inner NW 4th dash on c4, d3, a2 and c2, the user's a4 dash snapped onto the pattern, and d1's inner E side (4), after sliding the +3V3 vertical there 1 mm east so the ground neck stays open. 435 slits; DRC unchanged, parity 0, ground whole (backups `*.before-labelslits-20261205-093321.*`, `*.before-d1slits-20261205-093748.*`). Not done, for the user: b3 SE outer 1 and d3 NE outer 2 (bus lanes on the rim), d1 NE/SE outer 4 (+3V3 feed and LD48 on the rim); d4 NE can't take any.
- **2026-12-05:** **Last corner slits on A1-D4** (user: fix b3 SE, check d3 NE, add d1 SE and NE; d4 NE can stay without): b3 SE's LED back at the standard spot with its 2nd outer slit (R15 moved beside U3); the user's d3 NE LED and slits checked (off the pattern, and the slits shorted two top-layer bus lanes) and snapped to the standard, with the bus moved 0.6 mm out; d1 SE's 2 outer slits; d1 NE's bus 0.3 mm north and its LED 0.4 mm out for its 2. 442 slits, every square 28 but d4 22. Applied with a backup (`*.before-cornerslits-20261205-105154.kicad_pcb`): DRC 0 unconnected, 0 clearance errors, parity 0, ground whole, +5V a tree.
- **2026-12-02:** **Product firmware started** (user: "start making the firmware for the chess board", assuming the settled hardware being routed on A1-D4): `Chess Board/firmware/chessboard/`, ESP-IDF, scan + piece tracking + chess rules + LED hints + sounds + USB console. With the user's OK, ESP-IDF v5.5.6 (`%USERPROFILE%\esp\esp-idf`, tools in `%USERPROFILE%\.espressif`) and the `ziglang` pip package were installed. Pin map, decoder table, expander addresses and A1-D4's LED chain checked against the schematic netlists. Builds clean, host tests pass; not run on hardware.
- **2026-12-05:** **LEDs copied to E1-H4, E5-H8 and A5-D8** (user: "finish the other tiles"): LEDs, caps, slits, LED routing, beads and the gate as images of A1-D4, with each tile's own J3 corner left without an LED (E1-H4 gains h4 NE, A5-D8 a5 SW). E1-H4 needed its own north +5V moved off the band-0 LEDs (now on F under the link lanes), a feed for the h4 east LEDs, a ninth bead FB9 for e4 SW / e3 NW, a +3V3 jog at h2 NE, its U3 strap and one link hop. Root sheets regenerated with the gate; LED sheets written from the boards by the new `led_sch_board.py`; silk redrawn; firmware tile map regenerated (63 LEDs on every tile). Applied with backups `*.before-leds-20261205-190037.*`: 0 clearance errors, parity 0, ERC no errors. Left for the user: one unfed LED pair on E5-H8 and one on A5-D8 (feeds would cross the link lanes, and on E5-H8 a slot line).
- **2026-12-05:** Finish decided: **lead-free HASL** (user). LED pair feeds for E5-H8 and A5-D8 routed **on copies** (user away: "route the two pairs on a copy and send me pictures"): FB9 on a 5V_FB8 slot crossing the copy had left bare on both turned tiles (A1-D4's east-edge run lands on the west edge in the 180° image), a 0.4 mm bottom run down the west strip with FB10, and D904's DIN via moved behind its pad. Copies clean (DRC, parity, ERC, ground, trees, slots), staged in `PCBs/product/_staging/pairfeed-20261205/` (applied later the same day and the staging folder removed). A1-D4's re-laid NW stubs checked against the pattern (user): the lanes are 22.64 (stubs) and 21.83 mm (through-runs), not 21.69 as written; a few older stubs and b2 NE's LED are off the pattern (see *LED data chain routed*).
- **2026-12-05:** Pair feeds applied to E5-H8 and A5-D8 (user: "yea apply it"; backups `*.before-pairfeed-20261205-205859.*`): every tile now has all 63 LEDs fed, DRC 0 unconnected, parity 0, ERC no errors. A1-D4's off-pattern stubs stay as they are (user: "its ok"). **Back tile ID moved into the border** (user: "distribute the bottom silk screen tile label on the edges of the board rather than inside", with a sketch of E5-H8): five pieces in the label row of each tile's two outer edges, A1-D4 adapted round the ESP32; tried on copies, then redrawn on all four tiles with `-SilkOnly` (backups `*.before-octsilk-20261205-2108*`), DRC unchanged, renders refreshed.
- **2026-12-05:** File-side pieces of the back tile ID moved 17.5 mm in from the edge (where the user marked them), and REV A from beside the notch to the gap between the join-side hole and the join (user: "move the text inward a bit on all tiles ... only the ones too close to the edge", marked on an E5-H8 render; "they can land on tracks a bit"; the rank-side pieces stay in the label row). Redrawn on all four tiles with `-SilkOnly` (backups `*.before-octsilk-20261205-2136*`): DRC 0 unconnected, parity 0, counts unchanged; renders refreshed.
- **2026-12-05:** **Extra magnet targets L2–L5 on every tile** (user: "add some more inductors in these locations of every tile? Not connected to anything, just for magnetic adhesion", circled on an A1-D4 render): the same SRP4020TA-3R3M as L1, both pads with no net, on the bottom at the four junctions one square in from the tile's corners, 0.75 mm off each junction clear of the reader bus taps and with no track under them. Added to all four root sheets in place with `sync_root_sheet.py` (regenerating the three generated ones dropped their LEDs sheet block) and to the boards from staged copies; backups `*.before-magtargets-20261205-221720.*`: DRC unchanged, 0 unconnected, parity 0, ERC unchanged. The base has no magnets under them yet.
- **2026-12-05:** A1-D4's back `SQ 50 MM` centred between its two south mounting holes (user: "center this between the mounting holes please"; was at s 105.75, between the a/b hole and the bus lanes); only two bottom tracks run under it, 2.4 mm clear of the notch. Redrawn on A1-D4 only (backup `Tile A1-D4.before-octsilk-20261205-225300.kicad_pcb`): DRC unchanged, 0 unconnected, parity 0.
- **2026-12-05:** Same-size JLC substitute found for the magnet targets L1–L5 (user: "find a substitute inductor with similar form factor available on jlc library"; the SRP4020TA isn't stocked at JLC): **cjiang FXL0420-3R3-M**, C167207, 50,947 in stock, $0.14, 4.4 × 4.2 × 2.0 mm max, moulded metal-powder core. Fallback: KOHERelec MDA4020-3R3M, C2847470. Both fit the existing footprint, so the swap only changes the Value and LCSC fields. Not applied; details under *Centre post* → *Magnet target part*.
- **2026-12-06:** **Magnet targets L1–L5 swapped to the cjiang FXL0420-3R3-M** (C167207) on all four tiles (user: "Swap the FXL0420-3R3-M onto L1–L5 on all four tiles please"): new footprint `L_cjiang_FXL0420` (same pads as the Bourns one) and 3D model, replaced on the boards by the new `swap_mag_targets.py`, with fields and notes updated on the root sheets and in `tile_netlist`/`make_tile_sch`. Applied with backups `*.before-fxl-20261206-014123.*`: DRC unchanged, 0 unconnected, parity 0, ERC unchanged.
- **2026-12-06:** **JLC order files for all four tiles** (user: "for each tile board, a zip folder for the gerbers and keep a separate folder for BOM and CPL files"): new `tools/fab_tiles.py` writes `Tile <name>/fab/Tile-<name>-gerbers.zip` and `fab/BOM-CPL/` (BOM, CPL, README with the order settings) from a refilled copy. Checked: 9 layers + PTH/NPTH drills in every zip, the slits as plated G85 slots, BOM and CPL agree, every CPL part on its paste openings. J2 (hand-soldered USB-C) is left out; 21–22 BOM lines per tile have no LCSC number yet. See *Order files*.
- **2026-12-06:** **LCSC numbers on every BOM line** (user: "look up LCSC numbers for those lines and add them to the BOMs. Is there a way to integrate this into the script?"): the 22 value + footprint pairs with no `LCSC` field looked up on JLC and kept in the new `tools/jlc_parts.json`; `fab_tiles.py` (and `fab_nfc_test.py`) fill blanks from it, and `fab_tiles.py` now fails if a line is still blank. Order files regenerated: 0 blank lines on all four tiles (A1-D4 36 lines, the others 31). The rule (always fill every line before handing over order files) and the browser lookup helper `KiCad/tools/jlc_search.js` are in the shared KiCad skill (`KICAD_SKILLS.md` §9 and every copy of `SKILL.md`).
- **2026-12-06:** King given a turned metal emitter modelled on Luke's Return of the Jedi hilt (user), as part of its metal middle: grooved collar, neck, flared funnel, grooved mouth band. The printed top is now only the PCB-holding inner cylinder, plugged into the mouth. Height unchanged; the king and queen tops now differ.
- **2026-12-06:** King metal reshaped from the user's hilt photo: fins, narrow stem, collar disc, neck and a stepped cup instead of the curved taper (user: "less curvy and more dramatic on the cylinder diameter differences").
- **2026-12-06:** King emitter proportions changed (user): cup and rim diameters wider (Ø24 / 27 / 29), neck 8 mm, collar and fins 4.5 mm thick.
- **2026-12-06:** **Piece PCBAs built** (user): five 12.7 mm boards in `PCBs/product/Piece <Name>/` (rook Rubycon cap, knight 7447075, bishop IRFP260N + WE-HTO heatsink, queen/king STM32 LQFP-32), each with the FXL0420 magnet inductor on the bottom; DRC clean. See *Piece PCBAs*.
- **2026-12-06:** Piece PCBs enlarged from 12.7 to **17 mm** so every part uses its stock footprint (user: "increase the pcb diameter such that all the pieces fit"); queen/king moved to STM32G070RBT6 LQFP-64, knight and bishop un-narrowed, bishop magnet inductor offset. DRC clean.
- **2026-12-06:** Bishop PCB: middle TO-247 pad moved 4.9 mm off-centre so the magnet inductor sits in the middle (user); DRC clean.
- **2026-12-06:** Bishop MOSFET given a custom STEP with the middle lead bent into the moved pad (user: "make a custom step file for that mosfet so the middle leg goes angled and into the hole"); bishop footprint now uses it. DRC clean.
- **2026-12-06:** Keying notch (R 1 mm half-round cut-out at the rim) added to all five piece PCBs so they seat one way (user). DRC clean.
- **2026-12-06:** Two pawn candidates built as piece PCBs (user): ECG5278A (NTE DO-5 stud zener, 50 W 56 V) and BZX85C56 (DO-41 glass), both standing upright with hand-made approximate STEPs (no maker models exist); DRC clean.
- **2026-12-06:** Pawn: BZX85C recoloured orange with black bands, and a 1N5349B (5 W, DO-201AE) board added as the biggest standing axial zener that fits (user); DRC clean.
- **2026-12-06:** Pawns decided (user): BZX85C (orange/black glass) for white, 1N5349B (5 W) for black; ECG5278A dropped. Lineup render of all piece PCBAs made.
- **2026-12-06:** Pawns changed (user): the 1N5349B for both colours; BZX85C and ECG5278A dropped.
- **2026-12-06:** **Tile CPLs rewritten in JLC's terms** (user, from JLC's placement preview: "Can you edit it to match what JLC should do instead?"): KiCad's position export had ICs 90/180° off, side LEDs turned and shifted and the 45° caps across their pads, because JLC places its own footprint per LCSC number and reads a bottom angle counter-clockwise from below. `fab_tiles.py` now uses α and origin per part (`tools/jlc_rotations.json`, from the new `KiCad/tools/jlc_fit.py`) and checks every CPL in a model of JLC's placement: 0 misplaced on all four tiles. **U10 (ESP32 module) is hand-soldered** (user: JLC places it only with Standard PCBA), so it left A1-D4's BOM and CPL like J2.
- **2026-12-15:** User asked to add through holes to the USB-C so JLCPCB can assemble it. Checked: GCT USB4216-03-A has no LCSC/JLC listing (only the sibling USB4215-03-A, C37616412), so adding its two peg holes would not help; the stocked through-hole-shell part is the Hroparts TYPE-C-31-M-12 (C165948, Extended, listed in stock; this is the part J2 was before 2026-11-22). Plan and open check recorded under *Active tasks* 5; nothing on the board changed yet.
- **2026-12-15:** **J2 swapped to the Hroparts TYPE-C-31-M-12 (C165948) on A1-D4 so JLC places it** (user: "add the through holes to the usbC such that we can have it be auto populated by jlcpcb", then OK to download the datasheet and update the main design). Datasheet read in the built-in browser (scripted downloads get a bot page). New footprint, 3D model and `tile_netlist.py` entry (LCSC C165948); J2 left `fab_tiles.py`'s `HAND_FIT` (only U10 is hand-soldered now); `jlc_footprints.json` and `jlc_rotations.json` have C165948 (alpha 0, origin 0/-1.315). With the mouth flush the pad row moved **0.655 mm east**, so on a copy R1/R2 moved to x 28.5 and the CC1/CC2/GND/+5V/USB_DP/USB_DN stubs and the F.Cu +5V feed were re-laid (the +5V ran across a peg hole): DRC identical to the same board refilled before the change (0 new violations, 0 unconnected, parity 0, ERC unchanged), rendered top and bottom and looked at. Applied after a backup `Tile A1-D4.before-usbc-th-20261215-182847.kicad_pcb/.kicad_sch` (board and sheet), library copy `ChessBoard.pretty` / `ChessBoard.3dshapes`. A1-D4's JLC files regenerated (735 parts on 36 lines, 0 misplaced, drill files hold the 4 J2 slots and 2 pegs). Task 5 left items: STEP re-export for the base, JLC preview glance, first-board USB check.
- **2026-12-18:** **Sound slits in the base** (user: let the sound out through the side's existing ribbing, not obvious, like the board's slits): a 1.2 mm slit at the bottom of all 112 frieze flutes, with wider hidden channels behind. All four tiles' STEPs re-exported (LEDs, L2–L5, new USB-C) and the base and centre piece rebuilt on them.
- **2026-12-18:** CAD previews now show the real tiles from KiCad, refreshed automatically (user: "use the latest board remders from kicad when modeling here"), with a new `preview-open.png`. The Chess page on the user's GitHub site updated to match, in a pull request.
- **2026-12-19:** **Base is now 4 prints with a solid floor** (user): an 8 mm flat filled floor replaces the floor beams and rails (the wall fillet now runs all round), and the centre piece is gone: its post is split into quarters on the 4 corners, each with its own hook, because a whole post would make one corner 259 mm. 8 more jigsaw tabs join the floors. The 5-piece version is kept in `CAD/Concepts/Base 5-piece (old)/`.
- **2026-12-19:** Finger opening added to one base corner to lift the first tile (user), centred on the h8 chamfer (user: placed with a geometrical aesthetic; first tried on the north edge). Finger slits under the link post PCB's north and south edges, with self-releasing hook lips (user). Live tile removal traced: +5V can bridge to MOSI and damage the ESP32, so unplug first; R31 change proposed.
- **2026-12-19:** **R31 on A1-D4 changed from 33 to 220 Ω** (user), so +5V bridged onto MOSI during a live lift can't push a damaging current into the ESP32. Board, schematic, `tile_netlist`, JLC tables and A1-D4's order files updated (backup `*.before-r31-20261219-*`); Gerbers and CPL unchanged, DRC/ERC unchanged, parity 0. The user's already built A1-D4 keeps 33 Ω and will be tested that way.
- **2026-12-20:** **Link guide added** (user: a guide at the centre so a tile can only lift one way and +5V can't reach the SPI pads): a small printed part on the link post PCB with a collar round each tile's L1 and a centre pivot; it also traps the post magnets. The 4 corners are unchanged. Unplugging USB first stays the rule.
- **2026-12-21:** **Base joined by magnets only** (user: remove the puzzle tabs), with 2 more magnet pairs in each half floor seam; all 4 corners are now 243 mm. **Magnet fixtures under L2–L5** (user): a column under each of the 16 extra targets, with a pocket deep enough for only one magnet (user). **O-ring slits on the d4/e4/d5/e5 posts** (user): their rings cut straight through the post's inner corner instead of crossing over the link post PCB, so those 4 take 31 × 2 mm rings.
- **2026-12-21:** First firmware run on Tile 1 (A1-D4) over USB, then Wi-Fi, a web dashboard and OTA added (user: flash over Wi-Fi "so I don't have to use the toothpicks"). Found: all 16 readers silent, and J2's bad joint cuts the power too. Every ESP32 output is logged (user: in case the USB-C breaks).
- **2026-12-22:** **Web app started** (user): onboarding with Wi-Fi setup, a skippable tutorial, game modes Long Distance Relationship, Bot Lover (Claude Sonnet) and Tutoring (Duolingo-style), and commentary personalities named Tesla-style (Library → Full Bongcloud). Versioned `vX.Y.Z`, each merged to main through a PR after the tests and CI pass. See *Web app*.
- **2026-12-22:** Web app v1.1 (Long Distance Relationship over a pretend friend or a second tab), v1.2 (Tutoring: 11 Duolingo-style lessons, 49 proven puzzles) and v1.3 (Claude Sonnet 5.5 as the Bot Lover opponent and the tutor's coach, with the player's own API key) shipped, each merged to main after CI.
- **2026-12-23:** **Stockfish picks the moves** (user: "add stockfish as the chess engine to decide where to move pieces"): Stockfish 19 lite in the web app, downloaded once from unpkg, for the bot, the pretend friend, hints and Claude's candidates, with the built-in engine as the offline fallback and for Tutoring. Two new strength levels (Grandmaster, Full Stockfish). Web app v1.8.0.
- **2026-12-23:** **Tile 1's readers answer** (user, after metering the select path, the readers' supplies and the bus continuity: "is it possible the NFC tag is not getting read or is the chip literally not responding?", then "keep trying"): the chips were alive and wired, but the ESP32 started clocking before the chip select had passed U5 and U4. Every chip select now leads and trails the clock by 2 clocks; all 16 readers answer, a1 reads a tag, five squares still misbehave (b1, d1, d3 reset at full drive; a3, c4 fail every poll). Firmware sent over Wi-Fi for the first time. Web app v1.8.1.
- **2026-12-24:** **No ghost pieces from reader noise** (user, via a side session: a3's LEDs turn on with nothing on it; and "we should be careful" a lifted or fallen piece isn't kept): then "add this fix for every tile, not just a3 - i.e, make sure noise is not a reply": on every square, a reply that isn't a well-formed ATQA counts as noise and can't add, keep or remove a piece; behind that, an empty square needs 8 unidentified answers in a row (was 2), and only a piece's own ID keeps it. Web app v1.8.4; on Tile 1 the same day the healthy squares still read every poll and a3 stayed dark.
- **2026-12-24:** **Why the board dropped off Wi-Fi** (user: "root cause why that may be through the USB to laptop connection if you can"): the laptop's logs show the home router restarted at 8:17 (the laptop's old address was refused when it came back), so the board came back at a new address (.10, was .28) and was on Wi-Fi all along; the board also restarted at 8:45 with no record of why. v1.8.5: the board records why it started (`restarts`, `status`, `/api/state`) and its Wi-Fi drops (`wifi`), backs off its retries so CHESSBOARD stays usable while the router is away, and `ota.ps1` asks the board over USB for its address.
- **2026-12-24:** **chessboard.local** (user: "Add chessboard.local", after I explained it needs Espressif's mdns component, a download): the board announces `http://chessboard.local/` and its web server on both networks; `ota.ps1` tries the name first; the set-up's last screen also shows the address for phones that can't open `.local`. Same version: d1 started deaf at level 12 after a restart (user: "d1 didn't read well after the reboot"), because three failed checks at 11 stepped it weaker though the chip never reset; now only a reset does. Web app v1.8.6.
- **2026-12-25:** **Readers calibrated** (user, with tags on all 16 squares of Tile 1: "can you calibrate these tiles? make sure all pieces read cleanly, find their needed speed etc."): new `calibrate` command, settings per reader saved on the board, from weak drive to strong because mapping d1 hard cut the board's power; uncalibrated readers start at d_res 11 and 34 dB instead of full drive. All 16 squares read every poll. The user's labelled tags are registered as the black pieces. Web app v1.8.7.
- **2026-12-25:** **Tags moved round Tile 1** (user, with a photo; "a1 is the black rook 1, b1 the black knight 1"): the board read 15 of 16 right. b1 can't hear rook 2's tag at any setting; its antenna and a3's measure as if a part is disconnected. Both positions, the tag list and the probe points are in `firmware/chessboard/lab/2026-12-25/`. No firmware change.
- **2026-12-25:** **Ground cuts found under four of Tile 1's readers** (user: a3 misses rook 2 like b1, and the coils, resistors and solder joints check out): a3, b1, d1 and d2, exactly the squares that need a weaker drive, have capacitors 130 to 308 mm of copper from their chip's ground. The other tiles have the same cuts. Repair wires drawn for b1, not tried yet. Tutoring set-up by voice and light, repeated every 20 seconds, added to the tasks (user).
- **2026-12-25:** Ground check made into a tool (`tools/ground_paths.py`) and run on every board: the 2x2 test board's b2, which has always reset with its field on, is that board's only cut square. The layout fix for all tiles and the joined boards went to the "Routing & layout" session (user), before any new order.
- **2026-12-25:** Active tasks reordered (user): the wires for Tile 1 and the ground fix in the board files are one task, right above B2 on the 2×2 test board; the speaker task is closed (what is left to know about that speaker is under *Speaker*). The user moved the 16 tags again: every square read one, positions in the lab notes.
- **2026-12-26:** **Tutoring says and lights where each piece goes** (user: "Build it now"): one piece at a time by voice and by one bright square, repeated after 20 s without a change, spare pieces off in one instruction. New firmware command `guide`; the board's voice pack gets "white", "black", "take the", "piece", "off" and that line (66 clips; the other 1,747 unchanged; 12.29 of 12.45 MB, so it is nearly full). A lesson can now be set up with tiles missing. Running it on Tile 1 showed that the app had never followed a real board's pieces outside the first set-up; fixed. Web app v1.9.0. The tutoring task is closed.
- **2026-12-23:** **d1 sees its piece** (user, setting up pieces on Tile 1: "seems like d1 isn't working?"): six squares' antennas draw far more current than the rest (new `iq` command), and at strong drive d1 and b1 keep running but can't hear a tag; every tagged square reads at d_res 11, so a reader with any trouble at full drive now goes straight there. All 8 of the user's tags read. Rev B should retune the matching network. Web app v1.8.2.
- **2026-12-23:** User asked whether a capacitor or resistor is missing round the expander, decoder and buffer (first used on Tile 1, never on the 2x2 board): checked against the ST25R100, MCP23S17, 74HC154 and 74LVC125A datasheets and the LCSC parts in the order, nothing is missing; the reader cells match the test board value for value. Found the tile's MISO pulled low by something static; the earlier "no reader drives MISO" claim from test 4 was withdrawn (the pull-up was on the far side of U5). `diag` got the MISO tests and `diag <sq> hold` for a meter. Rev B: add a 100k pull-down on the tile MISO (it floats whenever no chip is selected). Web app v1.7.6.
- **2026-12-23:** The user's pieces and tags weren't seen on Tile 1: the readers still answer NO ANSWER. New `diag` console command checks the wiring without a meter; it clears the ESP32, IO9, the expander, reset and the bus buffer's MISO path, leaving U5's chip-select channel, decoder U4 or the readers' +3V3. Game-mode icons redrawn on larger 8-bit canvases (user: "a little too compact"). Web app v1.7.5.
- **2026-12-23:** Bug found by the user: on White's turn a black piece that White could take vanished from the screen when tapped (it was "taken off" for a capture-first move); it now shows in hand. The user asked for an automated regression check on every update: UI tests that click through the built app in headless Chrome, run locally and in CI on every push. Web app v1.7.4.
- **2026-12-23:** After a light show the lights fade in from dark and then breathe (user: "from nothing to dim to bright then into the breathing motion"), on the board and in the app; eye button to show the Wi-Fi password (user). Web app v1.7.3.
- **2026-12-23:** From the user's first setup run on Tile 1: the light check is a 3.6 s sweep on the board too (the old `led walk` took minutes and never ended, which also hid the set-up lights); an empty board lights its 32 starting squares while setting up; the speaker is much louder (speech cap 0.9, louder voice pack, volume 100 on Tile 1); tapping a voice picks it and plays it. Web app v1.7.1, flashed to Tile 1 with the new voice pack.
- **2026-12-23:** Power-on ripple (user: an LED "Power On" sequence to check the USB cable is in properly, "a ripple of red LEDs emerging from the USB port outwards"): three red rings run out from J2's socket across all four tiles for 2.4 s at every power-up, within the LED budget; `led ripple` replays it. The app's board shows the same ripple. Web app v1.7.0.
- **2026-12-23:** Kokoro natural voices (user: "try all"): in the app (download on demand, WebGPU) and on the board (a voice pack of 1,780 clips in the personalities' voices, 16 kHz ADPCM, played by the firmware's new voice module). The board's partition table changed (app slots 2 MB, voice storage 11.9 MB at 0x420000), so Tile 1 needs one USB flash. Web app v1.6.0.
- **2026-12-22:** Web app v1.5 from the user's notes: no emoji (8-bit drawings only), flat pieces, board drawn from the edge cuts, no scrollbars, QR codes without background, "Connect your device", one network name **CHESSBOARD** (firmware too), automatic tile check, a tutorial about the board (not chess) with "Next step" and real-board set-ups, a colour pick in Bot Lover so the bot roots for its side, hidden unlockables (designers' list in `webapp/SECRETS.md`), and better voice choice; Kokoro-82M recommended for natural voices.
- **2026-12-26:** **Board speaker settings in the app** (user: "add this to the board settings in the main app"): an equaliser in the board firmware, set from Settings with a voice picker, volume and test words; the voice pack is now flat. Web app v1.10.0. Old packs keep playing as before, with the equaliser off.
- **2026-12-27:** **Reader drive limit in the firmware** (user, through the Routing & layout chat: "Yes, send it"): with the charging capacitors no reader may run stronger than d_res 9, so every square is limited to that unless told otherwise (`limit`), whatever asks. Found on the way: the `field` test command could turn on a chip that had just reset, at full drive. Tested on simulated chips, not on a board; Tile 1 wasn't reachable. Web app v1.11.0.
- **2026-12-27:** **Tile 1 updated to v1.11.0** (user: "board should be available now ... merge and flash the latest on tile 1"), over Wi-Fi: the drive limit works on real readers and is remembered through a restart. Its limit is off (old capacitors), except d1 at 11, which reads better there than at its calibrated 10. All 16 squares read every poll.
- **2026-12-27:** **Weak squares checked again** (user: "are we suspecting and slightly confident this is fixed by the shorter grounding traces? if not we should deep dive"): on Tile 1 at d_res 10 and 9 only the four squares with cut ground fail (b1 and a3 fully, d2 and d1 partly), the other 12 read 30 of 30; the 3.3 V side is fine on every board. Very likely the cause, not proven until a repaired square is measured. Data and charging estimate: `firmware/chessboard/lab/2026-12-27/weak-squares.md`.
