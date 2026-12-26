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

## b1: not a setting; its antenna circuit looks open somewhere (meter check pending)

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
- **To check with a meter** (USB unplugged; compare with a1): `b1-probe-points.png`. For a3 the same
  parts are AE501, R501, R502, C513 and C514.

## d3

Once, around a power-on while the tags were being moved, d3's chip reset 10 times and it went from
its level 7 to 9 (it kept reading). Eight restarts of the readers afterwards all stayed at 7.
