# Tile 1's four weak squares, 2026-12-27: is it the cut ground, and does it hurt charging?

The user asked whether the shorter ground traces in the new board files fix b1, d1, d2 and a3, before
those squares throttle charging. Tile 1, firmware v1.11.0, one tag on every square, old capacitors
(47p/10p). Nothing was driven harder than `d_res` 9 (the limit was set to 9 for the tests and put
back after). Ground paths: `tools/ground_paths.py` on the ordered board file.

## Measured: only the cut squares fail

30 reads each (`trial <square> 30 <d_res> 5 6`):

| Square | Longest ground path | `d_res` 11 | 10 | 9 |
|---|---|---|---|---|
| **b1** | antenna 288, supply 293 mm | 30 | **0** | **0** (chip resets) |
| **a3** | antenna 182, supply 176 mm | 30 | **0** | **0** (chip resets) |
| **d2** | antenna 28, supply 307 mm | 30 | **23** (1 bad SPI read) | **24** (10 bad SPI reads) |
| **d1** | antenna 20, supply 131 mm | 30 | 30 | **27** |
| the other 12 | 24 to 85 mm | 30 (b2: 0, too weak for it) | 30 | 30, no fault of any kind |

- The two squares whose antenna capacitors are cut off fail completely; the two where only the
  digital supply capacitors are cut off fail partly, and the longer cut is worse.
- Own-field signal (`iq`, three passes): at `d_res` 14 b1 is 4.1 and a3 4.5, the other 14 are 1.0 to 2.2.
  At 9 only b1 and a3 lose their field. d1 and d2 look normal, as they should: their antenna ground is whole.
- The driver supply adjustment (`regc`) at `d_res` 11 is 0 on b1 and a3 and 3 to 5 on the other 14.
- The 2x2 test board fits too: b2 is its only cut square (112 mm) and the only one that resets with its field on.
- Ruled out: the 3.3 V side of the capacitors (within 5 mm of the chip on every reader of the ordered
  A1-D4, the current A1-D4 and the one-piece board).

So the cut ground is very likely the cause. **Still not proven: no square has been measured before and
after a repair.** The circuit model also explains only part of b1's signal (2.5 times off with a detour,
3.5 without). These numbers are the "before" for that test.

## In the new files

Every reader's ground path is 42 mm or less (a3, supply only; antenna 27 or less) on A1-D4 and the
one-piece board. Tile 1 reads cleanly at `d_res` 9 with paths up to 85 mm.

## Calculated: what it would cost charging

Pawn with ferrite, new capacitors (100p/47p), ngspice model (`tools/nfc_sim/piece_link.py` with
the ground detour added as an inductance; supply effects are not in it):

| Reader | Charge, empty / near full | Reader draws |
|---|---|---|
| good ground, `d_res` 9 | 27.5 / 19.9 mA | 61 mA |
| good ground, `d_res` 11 | 21.1 / 12.1 mA | 57 mA |
| new board's longest path (20 nH on one half), 9 | 26.9 / 19.4 mA | 65 mA |
| cut, 60 nH on one half, 9 / 11 | 24.5 / 17.4, 17.4 / 9.3 mA | 79 / 65 mA |
| cut, 150 nH on one half, 9 / 11 | 12.8 / 5.9, 9.0 / 1.6 mA | 132 / 82 mA |

- Having to run at 11 instead of 9 costs about a quarter of the charge into an empty piece and 40 % near full.
- The new board's remaining detour costs about 3 %.
- No level is hard-coded: `calibrate` finds each square's own and saves it on that board.

## The test that would prove it

| Square | Wire, ground ends only | Expect at `d_res` 9 |
|---|---|---|
| d2 | C1218 to C1222, 4 mm | 24 of 30 becomes 30, no bad SPI reads |
| b1 | C1403 to C1404, 7 mm, and C1418 to C1422, 4 mm | 0 of 30 becomes 30, chip stays up |
