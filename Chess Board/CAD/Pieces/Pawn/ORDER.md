# What to order for the first pawns

**Status, 2026-12-27 (from the user):**

| | |
|---|---|
| Mouser list, TPU, felt, O-rings, screws | bought |
| JLCPCB | 5 boards of each zip ordered. Options checked by the user: Piece Drive assembled, Piece Coil 0.6 mm, latest zips |
| Motors, eBay 366670923096 | bought |
| Motors, Open Electronics | 128 requested, out of stock until 21 January 2027; can still be cancelled |
| Motors, Vic-Tech | waiting for the quote |

For **five boards' worth**: build three, keep the rest as spares. Prices and stock were looked up on 2026-12-27.
**About $190–310 in all, before shipping and tariffs.** Send the motor quote request first: it takes longest.

| Order | What | About |
|---|---|---|
| 1. JLCPCB | both boards, one of them assembled | $76 |
| 2. Vic-Tech Motor | 20 motors | $40–130, by quote |
| 3. Mouser | all the electronics that JLC can't fit | $34 |
| 4. McMaster-Carr | tyres and screws | $14 |
| 5. Amazon and Bambu Lab | felt, TPU | $10–40 |
| For the chessboard, same Mouser order | its two ESP32 modules | $14 |

Every Mouser, McMaster, Vic-Tech and Bambu Lab link was opened and checked. Mouser's pages warn of a 10–12% tariff on many parts.

## 1. Circuit boards, from JLCPCB

| | Piece Drive | Piece Coil |
|---|---|---|
| Upload | `PCBs/product/Piece Drive/fab/Piece-Drive-gerbers.zip` | `PCBs/product/Piece Coil/fab/Piece-Coil-gerbers.zip` |
| Quantity | 5 | 5 |
| Layers, thickness | **4 layers, 1.0 mm** | 2 layers, **0.6 mm** |
| Colour, finish | **green** (required for cheap assembly), lead-free HASL | any, lead-free HASL |
| Via covering | **Tented** | **Tented** (other choices add $16.55) |
| Assembly | **Economic**, top side, 5 pieces, with the BOM and CPL from `fab/BOM-CPL/` | none |
| Price | $7.10 + about **$64** assembly with parts (worked out from JLC's price list, not quoted) | $5.70 |

Shipping was estimated at $25.68 for these alone, so **put them in the same order as the chessboard**. Tariffs are extra.
In the placement preview, check the mark on D3 and pin 1 of U1–U9. **U9, the gyro, twice:** JLC has no drawing for it.

### The boards for 2 to 5 chess sets, once a pawn works

The goal is **at least 2 chessboards, at most 5** (user, 2026-12-28): 64 to 160 pieces. At that number **two panel files
are cheapest: 16 Piece Drives on one, 16 Piece Coils on the other.** **The files are ready (2026-12-28); order
them once a pawn works.** JLC's quote page, 2026-12-28, bare boards
plus JLC's 35% US import charge; parts, soldering and shipping (about $26-30) come on top and are about the same each way:

| | 2 sets | 5 sets |
|---|---|---|
| **Two panel files, 16-up, 5 or 10 panels of each** | 80 pieces: $43.30 + $16.80 = $60.10, **$81 with tariff** | 160 pieces: $56.60 + $28.40 = $85.00, **$115 with tariff** |
| One mixed panel, 16 + 16 (with its extra $8.18 assembly fee) | 80 pieces: $76.22, $103 with tariff | 160 pieces: $97.82, $132 with tariff |
| Single boards, in lots of 30 of each | 60 pieces: $84.40, $114 with tariff | 180 pieces: $253.20, $342 with tariff |


| Upload | Piece Drive x16 | Piece Coil x16 |
|---|---|---|
| Folder | `PCBs/product/Piece Panels/fab/Piece-Drive-x16/` | `PCBs/product/Piece Panels/fab/Piece-Coil-x16/` |
| Quantity | 5 panels for 2 sets, 10 for 5 | the same |
| Size, delivery format | 144 x 144 mm, Panel by Customer, 4 columns, 4 rows | 152 x 152 mm, the same |
| Board | 4 layers, 1.0 mm, green, lead-free HASL, tented | 2 layers, 0.6 mm, lead-free HASL, tented |
| Assembly | Economic, top side, **all panels**, BOM and CPL from `BOM-CPL/` | none |

- **If the test pawn needs a board change:** change the board, run `tools/piece/fab_piece.py`, then `tools/piece/panel_piece.py`.
  The panels are copies, so never edit them by hand.
- Snap the boards out by hand and file the bumps. On the coil board file gently: its copper is 0.28 mm from the edge.
- JLC publishes no rules for the break-off tabs and none about 0.6 mm panels. If it queries the coil panel, 0.8 mm is not a drop-in: it
  changes the pawn's height.
- The mixed panel would also force the coil board to 4 layers and 1.0 mm, so its fit and tuning would have to be redone.
- JLC assembles 2 or all 5 of a 5-panel order: 32 or 80 pieces.
- Motors: 2 sets need 128, 5 sets need 320, before spares.

### Shipping and US tariff at JLC

- **JLC adds 35% for the US to bare and assembled boards alike**, on top of shipping ([its rates](https://jlcpcb.com/news/logistics-update-us-china-tariff),
  since 17 March 2026). The shipping estimate on the quote page leaves it out. Check: about $77 of pawn boards x 35% = $27, plus $25.54
  shipping, is about $52, which fits the user's "last piece order was >$50 in shipping".
- **The label doesn't change that 35%.** JLC sets it by product type and doesn't refund the difference ([FAQ](https://jlcpcb.com/help/article/us-tariff-policy-faq),
  22 December 2026). It may also replace a code that doesn't match the goods.
- **Truthful label, and the lowest found:** HTS **9504.90.6000**, chess and other board games "and parts there of (including their
  boards)": base duty free ([official schedule](https://hts.usitc.gov/search?query=9504.90.60)). Trackers list 12.5% extra from China, not confirmed
  on an official page. Ordinary circuit boards pay that plus 25%. Description: "Printed circuit board assembly, part of an electronic chess game".
- Only a real company account can choose to pay the duty itself (JLC's CPT shipping), which is where the code would count.
  The carrier's own fees for that weren't looked up.

## 2. Motors: a normal shop has them, and ask the factory too

**20 pieces of PM08-02**, a two-phase stepper: 8 mm across, 9.2 mm long, 0.8 mm shaft, 40 Ω. That is 10 for five pawns
and 10 spare. A full set needs 64, so ask for the price at 20 and at 100 in the same message.

| Source | Price | Notes |
|---|---|---|
| **[Vic-Tech Motor, PM08](https://www.micro-steppermotor.com/sale-11879303-8mm-micro-stepper-motor-2-phase-4-wire-mini-stepper-motor-with-copper-gear-for-camera-lenses-pm08.html)** (Changzhou; motors are what they make) | $2–6.50 | **First choice.** Minimum 1, says it can make 1,000,000 a year, 15–30 working days. Sold by e-mail quote |
| **[Open Electronics, 8 mm micro stepper](https://www.open-electronics.org/product/micro-stepper-motor-8-mm-diameter/)** (Futura Group, Italy) | €1.56, or €1.37 each from 15, before shipping and duty | **Same published size, shaft, 40 Ω and pull as the PM08-02, no quote needed.** Out of stock until 21 January 2027, but takes orders now. **No wires attached:** solder four per motor |
| **[eBay 366670923096](https://www.ebay.com/itm/366670923096)** (ships from North Carolina) | $24.22, free shipping | **Good for the first test; found by the user.** Right size and shaft, wires already on, in pairs. Title says 50, another field says 10: ask. Rated 1.5–3 V, coil resistance not given: measure it first and turn the motor power down in the settings if it is well under 40 Ω. Its 1.8 mm gear needs `Pawn-Wheel-for-1.8mm-gear.step`. No returns |
| [eBay 388451281696](https://www.ebay.com/itm/388451281696) | $4.99 for 10 | last resort. Ships from China; the listing says 1.5 mm shaft (ours is 0.8), and one buyer reports an order from this seller never arrived |

**Taking them out of toys isn't worth it.** No toy found with a motor this size. The small robot Cubetto does use steppers,
but costs about $450. The motor's usual home is the motorised zoom lens of a security camera, at roughly $15–50 a lens
for motors of unconfirmed size.

**Ask Vic-Tech for:** the dimension drawing, coil resistance, wires already soldered on (100 mm), and a plain shaft or the
small copper gear (either works: `Pawn-Wheel.step` or `Pawn-Wheel-for-gear.step`). Their pages contradict each other
on some figures, so the drawing decides. The shaft must stick out at least 3.5 mm.

Ready to paste into their enquiry form (or to sales@vic-motor.com):

> Hello, I'd like a quote for your PM08-02 stepper motor (8 mm diameter, 9.2 mm long, 0.8 mm shaft, 2-phase, about 40 ohm):
> 20 pieces now, and the price for 100 pieces later. Please include shipping to the USA. I need plain shafts at least 3.5 mm
> long and four 100 mm wires soldered on. Please send the dimension drawing with the coil resistance, holding torque and
> maximum voltage, and tell me the delivery time. I also need the pull-out torque at 50 steps per second: is it at least 3 gf.cm? Thank you.

**Why no famous brand:** they exist, at the wrong price or size.

| | |
|---|---|
| [MinebeaMitsumi SM8-F20](https://www.findchips.com/search/SM8-F20-HHE0) | right size, sold by DigiKey and Mouser, but **$45–57 each**: about $2,900 for a set |
| [StepperOnline 10PM20L02](https://www.omc-stepperonline.com/10-25x11mm-pm-stepper-motor-18deg-1-96mn-m-0-278oz-in-0-2a-4-wires-10pm20l02) | known shop, $3.22 at 100, but only 18 in stock and 11 mm long: two don't fit in a 31 mm piece |

## 3. Electronics, one Mouser order

| Part | Buy | Each | Stock |
|---|---|---|---|
| **Supercapacitor**, 5 F, 2.7 V, 10 × 20 mm: Cornell Dubilier [DGH505Q2R7](https://www.mouser.com/ProductDetail/598-DGH505Q2R7) | 10 | $1.41 | 1,513 |
| **Light sensor**: Vishay [TEPT4400](https://www.mouser.com/ProductDetail/782-TEPT4400) | 12 | $0.46 | 72,521 |
| **Red LED**, 3 mm: Kingbright [WP710A10ID](https://www.mouser.com/ProductDetail/604-WP710A10ID) | 12 | $0.15 | ~50,000 |
| **Ferrite sheet**, 120 × 60 × 0.2 mm, sticky on one side: Laird [MHLL12060-200](https://www.mouser.com/ProductDetail/875-MHLL12060-200) | 1 | $8.59 | 981 |
| Programming pins, a tool and not part of the pawn: any 1 × 5 header with 1.27 mm spacing, e.g. [M50-3530542](https://www.mouser.com/ProductDetail/855-M50-3530542) | 1 | $0.21 | 8,767 |

The ferrite sheet makes 8 discs, one per pawn. **Don't buy the Würth 354004 that this list named before:** it soaks up
energy at the reader's frequency.

**Small capacitors** (0402, C0G, 50 V):

| Value | Buy | For |
|---|---|---|
| 100 pF: Murata [GRM1555C1H101JA01D](https://www.mouser.com/ProductDetail/81-GRM1555C1H101JA1D) | 50 | changing squares on Tile 1 (two per square); $0.02 each |
| 47 pF: Murata [GRM1555C1H470JA01D](https://www.mouser.com/ProductDetail/81-GRM1555C1H470JA1D) | 50 | the same, two per square; $0.02 each |
| 15 pF: Samsung [CL05C150JB5NNNC](https://www.mouser.com/ProductDetail/187-CL05C150JB5NNNC) | 10 | tuning the pawn's two coils |
| 22 pF: Samsung [CL05C220JB5NNNC](https://www.mouser.com/ProductDetail/187-CL05C220JB5NNNC) | 10 | tuning |
| 33 pF: Samsung [CL05C330JB5NNNC](https://www.mouser.com/ProductDetail/187-CL05C330JB5NNNC) | 10 | tuning |
| 56 pF: Murata [GRM1555C1H560JA01D](https://www.mouser.com/ProductDetail/81-GRM1555C1H560JA1D) | 10 | tuning |
| 68 pF: Samsung [CL05C680JB5NNNC](https://www.mouser.com/ProductDetail/187-CL05C680JB5NNNC) | 10 | tuning |

New chessboards from JLC already have the 100 and 47 pF parts.

**If the supercapacitor sells out**, two other big makers have one:

| Part | Price at 10, stock | Check |
|---|---|---|
| KYOCERA AVX [SCCS20B505SRB](https://www.mouser.com/ProductDetail/581-SCCS20B505SRB) | $1.66, 496 | legs listed 5.5 mm apart, not 5: bend them slightly |
| Eaton [HV1020-2R7505-R](https://www.mouser.com/ProductDetail/504-HV1020-2R7505-R) | $1.84, 63 | listed 22.3 mm tall, not 20: the pawn is drawn for that, so it fits |

### For the chessboard, in the same order

| Part | Buy | Each | Stock |
|---|---|---|---|
| ESP32 module: Espressif [ESP32-S3-WROOM-1-N16R8](https://www.mouser.com/ProductDetail/356-ESP32S3WRM1N16R8) | 2 | $6.90 | 24,279 |

It is the one part JLC leaves off the board. JLC assembles at least two boards, so two are needed.

## 4. Mechanical

| Part | Buy | Price | Notes |
|---|---|---|---|
| **Tyres**: silicone O-ring, 9 mm inside, 1.5 mm thick, red: McMaster [5233T385](https://www.mcmaster.com/5233T385/) | 1 pack of 50 | $7.56 | not black rubber, which can mark the white squares |
| **Screws**, M2 × 8 mm for plastic, stainless: McMaster [99461A916](https://www.mcmaster.com/99461A916/) | 1 pack of 25 | $6.53 | cut their own thread; can be taken out and put back a few times |
| **Felt**, self-adhesive, black, about 1 mm: [LEGLO, 12 A4 sheets](https://www.amazon.com/dp/B07BF7VMW1) or [YaoHui, 3 A4 sheets](https://www.amazon.com/dp/B0BYM5LQQZ) | 1 pack | not seen | **not opened**: Amazon blocks me, so thickness is from search results. Measure it: over 1.1 mm would drag |
| **TPU filament**: Bambu Lab [TPU 95A HF](https://us.store.bambulab.com/products/tpu-95a-hf), black | 1 kg spool | $25.19 | **skip it if you have any TPU**: a few grams are enough. Doesn't feed through an AMS |

McMaster doesn't show stock or shipping without an account.

## 5. Tools

An ST-Link, which you have, and five thin wires. A fine soldering tip, tweezers and flux for the 0402 capacitors on
Tile 1.

**Programming** (ordinary jumper-wire pins are 0.64 mm square and don't fit J3's 0.65 mm round holes): solder the wires to the 5-pin header once, take the pawn's top off, and hold the header's pins in J3's
holes, slightly tilted, while it flashes. One header does every pawn. **Don't solder it in:** J3 is right above a wheel, so
its pins would rub the tyre, and the top wouldn't close over it. For flashing all 32, a spring-pin clip ("1x5P 1.27 mm")
is quicker: about [€9.50](https://www.tinytronics.nl/en/tools-and-mounting/tools/measuring/accessories/test-probe-with-clamp-pogo-pin-1x5p-1.27mm), sold under many names.

## What JLC fits, and what it can't

**JLC fits every chip and small part on the drive board: 43 parts, 21 kinds, all from its library.** The gyro joined
them on 2026-12-27. Scarcest in its library: the over-voltage chip (XC61CC2502, 518 left) and the gyro (958); a set
needs 32 of each.

| Fitted by hand | Why not JLC |
|---|---|
| Supercapacitor | no 5 F, 2.7 V part in JLC's library |
| 2 light sensors, 2 LEDs | they hang under the board at a set height inside the printed chassis |
| Motors, coil board | joined by wires during assembly |
| Programming header (J3) | left empty on purpose: see *Tools* |

The light sensors and LEDs are the ones that could go one day: see [SENSORS.md](SENSORS.md).

## Before ordering 32

Build one, then measure charging, reading, grip and how straight it drives. Any of those may change a board. At
quantity I now estimate **$15–17 a piece, about $480–550 for the set**, before shipping and tariffs. That uses today's
prices for everything here and assumes $2–3 a motor at 100, which only the factory's quote can confirm.
