# Tile 1 (A1-D4), 2026-12-25: 16 tags, two positions, and b1

Tile face down, the tags on its underside, firmware v1.8.7. The names are the user's labels (the
user writes BK2 for the second knight, here BN2); a1's and b1's printed pieces are rook 1 and
knight 1 (confirmed by the user).

## Position 1, as the board read it (all 16 right)

| | a | b | c | d |
|---|---|---|---|---|
| **4** | BK | BB2 | BN2 | BR2 |
| **3** | BP5 | BP6 | BP7 | BP8 |
| **2** | BP1 | BP2 | BP3 | BP4 |
| **1** | BR1 | BN1 | BB1 | BQ |

## Position 2, after the user swapped them (photo)

What the board read; it matches the photo on 15 of 16. **b1 read nothing: rook 2 (BR2) is there.**

| | a | b | c | d |
|---|---|---|---|---|
| **4** | BR1 | BP5 | BN2 | BN1 |
| **3** | BQ | BK | BP7 | BP1 |
| **2** | BP8 | BP4 | BB2 | BP3 |
| **1** | BP2 | **empty** (BR2) | BB1 | BP6 |

## Position 3, after another shuffle (23:40, not yet compared with the board by the user)

All 16 squares read, each a different piece. In 30 s every square read all of its 93 or 94 polls,
except d1 (87 of 93).

| | a | b | c | d |
|---|---|---|---|---|
| **4** | BN2 | BP8 | BP7 | BP5 |
| **3** | BN1 | BR2 | BQ | BP1 |
| **2** | BP3 | BP4 | BB1 | BP6 |
| **1** | BP2 | BR1 | BK | BB2 |

## The tags

| Piece | Tag ID | Position 1 | Position 2 |
|---|---|---|---|
| BR1 | `0462A151D92A81` | a1 | a4 |
| BN1 | `04CE9A51D92A81` | b1 | d4 |
| BB1 | `04AD7951D92A81` | c1 | c1 |
| BQ | `04468551D92A81` | d1 | a3 |
| BK | `04516451D92A81` | a4 | b3 |
| BB2 | `04575F51D92A81` | b4 | c2 |
| BN2 | `04115851D92A81` | c4 | c4 |
| BR2 | `04B25B51D92A81` | d4 | b1, not read |
| BP1 | `04127551D92A81` | a2 | d3 |
| BP2 | `04F18D51D92A81` | b2 | a1 |
| BP3 | `047F7F51D92A81` | c2 | d2 |
| BP4 | `048A6C51D92A81` | d2 | b2 |
| BP5 | `04F66851D92A81` | a3 | b4 |
| BP6 | `04EC6851D92A81` | b3 | d1 |
| BP7 | `04DE6851D92A81` | c3 | c3 |
| BP8 | `04D56851D92A81` | d3 | a2 |

In position 2 every square but b1 read 78 or 79 of 79 polls in 25 s (d1 missed one).

## b1: not a setting

- **Rook 2's tag on b1: 0 of 78 polls, silent.** The same tag read 100 % on d4. Knight 1 read 100 % on
  b1, and the user saw BP8 read there, so b1 hears some tags and not others.
- No setting reaches it: silent at `d_res` 11 to 14 at every gain, with the field on for 6, 15 or
  40 ms, with the driver supply set by hand from 2.62 to 5.10 V, and with either half of the
  antenna driven alone. At `d_res` 10 the chip resets as it transmits, at 9 when the field comes on.
- **Its antenna answers differently.** The reader's own field (`iq`, I/Q magnitude) with both halves
  driven and with one (register 0x01 = 20 or 30):

| Square | both, `d_res` 12 / 11 / 10 | half 1 | half 2 |
|---|---|---|---|
| healthy (median of 8) | 2.2 / 4.1 / 5.2 | 2.2 / 3.0 / 3.2 | 2.2 / 2.2 / 3.0 |
| **b1** | 8.5 / 4.2 / 16.3 | 7.1 / 11.7 / 13.0 | 7.0 / 14.3 / 15.0 |
| **a3** | 7.6 / 14.9 / 18.4 | 7.1 / 12.1 / 13.6 | 7.1 / 13.9 / 11.2 |
| c4 | 4.5 / 8.6 / 12.0 | 4.1 / 6.4 / 7.8 | 3.0 / 5.4 / 5.8 |

- About 3 to 5 times a healthy square's signal, the same on both halves, and **a3 has the same
  pattern** (it reads its tag, but at one drive level only). A circuit model fitted to the healthy
  squares is off by a factor of 3.5 for b1 with no fault, and by 1.9 to 2.2 with the coil or a 2.2 ohm
  resistor open, or the 130 pF or 150 pF capacitors open. That says something is disconnected; it
  can't say which part.
- **Meter check by the user (`b1-probe-points.png`): nothing is open.** On b1 and a3 the coils read
  under 0.1 ohm, all four 2.2 ohm resistors 3.7 ohm (leads included) and the capacitors look soldered.
  **a3 can't read rook 2 (BR2) either.**

## Likely cause: the ground is cut in two under four readers

Measured in the ordered board file (`Tile A1-D4.ordered-JLC.kicad_pcb`): the shortest way through
ground copper (both layers, traces and vias) from each capacitor's ground end to the chip's ground
pad. Longest per group, mm:

| Square | antenna caps | VDD_DR | VDD_A, AGD | 3V3, VDD_D, VDD_AM | calibrated `d_res` |
|---|---|---|---|---|---|
| **b1** | **288** | **293** | **289** | **164** | 11 |
| **a3** | **182** | **176** | **180** | **167** | 11 |
| **d2** | 28 | 25 | 26 | **308** | 11 |
| **d1** | 20 | 12 | 18 | **131** | 10 |
| a4 | 28 | 24 | 26 | 86 | 7 |
| the other 11 | 16 to 39 | 12 to 30 | 16 to 37 | 24 to 55 | 7 |

- **The four squares that need a weaker drive are exactly the four with capacitors more than 100 mm
  from the chip's ground.** The LED data, LED 5 V and link traces under those readers cut the ground
  on both layers. DRC can't see it: the ground is still connected, the long way round.
- It fits what they do: supply capacitors that far away can't steady the chip (it resets when the
  field comes on), and on b1 and a3 one half of the antenna's capacitors has no close ground, so the
  two halves aren't balanced. Adding that detour to the circuit model lowers its error from 3.5 to
  2.5 times (b1) and 3.6 to 2.3 (a3); the healthy a1 fits best with none.
- **Not proven until b1 reads rook 2 with the ground joined.** More evidence, and what it would cost
  charging: `../2026-12-27/weak-squares.md`.

**Repair on this tile** (`b1-ground-wires.png`; the layout is the same on every square):

| Square | wire 1, 7 mm | wire 2, 4 mm |
|---|---|---|
| b1 | C1403 to C1404 | C1418 to C1422 |
| a3 | C503 to C504 | not needed (its strip is already joined) |
| d1 | not needed | C1618 to C1622 |
| d2 | not needed | C1218 to C1222 |

Ground ends only. With them every ground path is 35 mm or less (b1 with wire 1 alone: 144). No wire closes a ring round a coil:
the ground bands meet only at the east edge (x 237 and up), and each wire stays inside one band.
Then `calibrate <square>`.

**Every board, checked with `tools/ground_paths.py`** (longest path, mm):

| Board | cut (over 100) | borderline (60 to 90) |
|---|---|---|
| A1-D4, ordered and current | a3 182, b1 293, d1 131, d2 308 | a4 86 |
| E1-H4 | f1 293, h1 131, h2 308 | e4 86 |
| E5-H8 | g8 292, e8 131 | g7 90, h5 86 |
| A5-D8 | c8 292, a8 131 | c7 90, d5 86 |
| Whole Board, both halves (joined for quotes) | the same squares | the same squares |
| **2x2 test board, as ordered** | **b2 112** | none |

**The 2x2 test board shows the same thing:** b2 is its only cut square (the others are at 36 or less),
and b2 is the one that has reset with its field on since 2026-11-26. The other chips on the tiles
(ESP32, regulators, amp, expander, decoder, buffer, gates) are fine (28 mm or less); five LEDs' capacitors
are 60 to 77 mm away.

## d3

Once, around a power-on while the tags were being moved, d3's chip reset 10 times and it went from
its level 7 to 9 (it kept reading). Eight restarts of the readers afterwards all stayed at 7.
