# Component-topped pieces (parked 2026-12-26)

The first piece design: a power component (capacitor, inductor, MOSFET, chip, Zener diode) on a small
round PCB, on a lightsaber-like printed and metal body, moved by hand.

**Parked on 2026-12-26 (user):** "lets stash any previous design limitations on the pieces, the aesthetic and
design intentions can wait", because the pieces now move themselves on motors. **Nothing here binds the new
pieces.** It is kept whole so the look can come back later, for example as tops on the motorised base.
The new design: `AGENTS.md`, *Self-moving pieces*, and `CAD/Pieces/Pawn/README.md`.

## Where everything is

Paths are from `Chess Board/`.

| What | Where |
|---|---|
| Body CAD, all six pieces, three heights (STEP) | this folder: `King/`, `Queen/`, `Bishop/`, `Knight/`, `Rook/`, `Pawn/`, each with `Short/` and `Tall/` |
| Whole set in one file | `saber-set-standard.step` |
| Tag stack discs | `floor-disc.step`, `tag-cover.step` |
| How the bodies are built, hardware, assembly order | `BODIES.md` (was `CAD/Pieces/README.md`), sizes in `bodies-info.json` |
| Pictures of the bodies | `overview.png`, `preview-*.png`, `King/preview-emitter.png` |
| Piece PCBAs, 17 mm round (King, Queen, Bishop, Knight, Rook, three Pawn options) | `PCBs/concepts/Piece PCBAs - component style (parked)/` (was `PCBs/product/Piece <Name>/`); line-up picture in its `_lineup/` |
| Candidate-part test boards, 12.7 mm | `PCBs/test boards/piece boards/` (not moved) |
| Component STEP models, footprints, symbols | `PCBs/lib/` (`ChessBoard.3dshapes/`, `ChessBoard.pretty/`, `inbox/`; not moved, shared) |
| Older looks and studies | `CAD/Concepts/`: `Pieces - tech/`, `Pieces - classic-wood/`, `Pieces - organic/`, `Crowns (old)/`, `Bishop heatsinks/` |
| Generators | `tools/`: `make_piece_bodies.py`, `render_piece_bodies.py`, `make_fusion_set.py` (run with `run_make_piece_bodies.ps1`), `make_piece_pcbas.py`, `make_pieces.py`, `make_pawn_zeners.py`, `make_bishop_heatsinks.py`, `make_bishop_bent_lead.py`, `make_chip_heatsink.py`; inputs `piece_bodies.json`, `pieces.json`. They now write into these parked folders (`tools/paths.py`: `CAD_SABER`, `PIECE_PCBAS`) |
| Bought | 22 mm on-metal NTAG213 tags (Shop NFC) and 25 mm Dedoda tags; still useful for testing the readers |

In Fusion, the next sync moves these designs into the same parked folder (they are matched by name).

## The requirements, as they stood

Copied word for word from `AGENTS.md` on 2026-12-26. Paths inside are the old ones: read `CAD/Pieces/` as this
folder and `PCBs/product/Piece ...` as the parked PCBA folder above.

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

### Open points when parked

- **Pieces:** the chess pieces are made from **power electronic components**,
  **purely for aesthetic purposes** (nothing is powered). Each piece is a
  component on a small round PCB fixed to an SLA-printed body, and the
  pieces move freely on the board. Most of these aesthetic choices are
  **subject to change**. See *Pieces* under *Design decisions*.
- Tags: One NFC tag in each piece's **foot** (not on the 12.7 mm PCB at the top). Each tag's unique ID identifies the piece, so all 32 are distinct
- Piece bodies: **SLA-printed**, with a **brass ballast slug** in the foot behind a ferrite-backed tag (user, 2026-11-19; was "no metal"). Rules under *Brass ballast*
- **NFC check on the tapered pawn** (2026-11-24): its metal starts ~6 mm up
   and is 21.7 mm across at the bottom (just under the 22 mm tag), below the
   ~8–10 mm the *Brass ballast* rule asks for. Bishop and knight are fine again
   (bishop's metal now starts 12.9 mm up; knight is a Ø18.6 cylinder from
   9.1 mm). Test the pawn on the 2×2 board, or raise its printed bottom too.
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
