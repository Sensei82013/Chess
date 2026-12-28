# Self-moving pawn, v1 (2026-12-27)

A pawn that drives itself between squares on two tiny stepper motors, charges from the board's own reader coils and
takes its commands through NFC. **Ready to order; nothing is built or measured yet.** What to buy: [ORDER.md](ORDER.md).

**Credit:** the motor and wheel layout follows [DDeGonge/MiniBot](https://github.com/DDeGonge/MiniBot) by DDeGonge
(MIT licence), a working set of small robots on 50 mm squares. No files or code were copied. Ours differs in charging from the board, the
supercapacitor and the NFC commands.

| | |
|---|---|
| Size | 31 mm across, 53.5 mm tall, about 21 g (motor and capacitor weights are guesses) |
| Tips over | past about 43° |
| Touches the board | **felt, a soft TPU ring and silicone tyres only**, at any tilt up to 45° (checked in the model) |
| Top | held by two M2 screws from below. Take them out and another top fits: king, queen and the rest use this same base |

**Why 31 mm:** a piece has to pass between two others whose squares touch. If both step aside inside their own
squares, 3.5 mm is left on each side. Above about 32 mm that stops working.

## Two coils and one tag chip

You were right that it needs a second coil and a chip. The board under the pawn (`PCBs/product/Piece Coil`) holds both:

- **Charging coil**, outer 6 turns: feeds the capacitor.
- **Tag coil**, inner 8 turns, with an NT3H2111 tag chip. The board reads it like the stickers in use today. The
  reader's field powers it, so by calculation the board still sees a completely empty pawn.

The same chip is the mailbox: the board writes "forward 50, turn 90, forward 100" into it, the pawn reads it, drives,
and writes back how it went. No Bluetooth, no pairing. A phone can write to it too, so a pawn can be tested alone
([firmware](../../../firmware/piece/README.md)).

## Power (calculated, not measured)

| | |
|---|---|
| Capacitor | 5 F, 2.7 V. Full at about 2.6 V, stops at 1.9 V |
| Charge | 3.7 mAh in all, **about 1 mAh usable** (8 J) |
| One move | about 2 J per 100 mm: roughly 4 moves on a full charge |
| Charging current | 28 mA empty, 20 mA near full, at the strongest reader drive allowed with the new board capacitors |
| Top up after a move | about 45 s |
| Low (1.9 V) to full | about 3 min |
| Flat to full | about 10 min; a whole flat set, one square at a time per tile, a bit over an hour |
| Sitting unplugged | loses up to 0.26 V a day while new (maker's maximum), about a third of that once settled |

**Games that last weeks:** leave the board plugged in and each piece is topped up where it stands, in turn. If the board is
unplugged overnight, each piece needs about a minute the next morning. If a piece does run flat, only moving stops:
its place is printed on the board and its identity is in the tag, so nothing is lost and it can be moved by hand.

| Capacitor instead of a lithium battery | |
|---|---|
| For | can't burn, may be posted anywhere, being flat does no harm, hundreds of thousands of cycles |
| Against | about 4 moves instead of hundreds, empty after some days in a drawer, needs the board powered in a game |

A taller piece has room for 7 F or 10 F at the same 10 mm width.

## Why steppers, and what replaces them if they're too weak

Compared 2026-12-27 when you asked about brushless motors. Calculated from makers' figures, nothing measured.

| | Stepper PM08-02 (now) | Small brushed motor with gears | Brushless |
|---|---|---|---|
| Example | Vic-Tech | [6 mm, 1:136, 240 rpm](https://www.robotshop.com/products/e-s-motor-tiny-6mm-dc-coreless-motor-w-planetary-gearbox-3v-240rpm) | [BetaFPV 0702](https://betafpv.com/products/0702-brushless-motors), 9 mm |
| Pull (needs about 0.6–2.3 gf·cm a wheel) | 5, or as little as 1: the maker's pages disagree | **140** | enough |
| Energy per 100 mm | 2.1 J; 0.5 J at half current, if that pulls enough | **0.3–0.6 J** | low |
| Knows how far it went | **yes, counts steps** | no: needs the gyro and the square edges, about ±2 mm | only with a position sensor on each motor |
| Fits the 31 mm base | **yes**, 9.2 mm long | 18.7 mm long: side by side, with 10 mm wheels and a new coil board | body yes, sensors no |
| Extra chips | none | none, the drive board can already run them | 3-phase driver and sensor per motor |
| Sound | quiet | gears whine | quiet |
| Each | $2–6.50 | $5.95, 2,656 in stock (from search results) | about $49 a set |

**Plan:** steppers first. If one can't pull the pawn over the felt or a tile seam, switch to the geared motors. The drive
board stays the same; the chassis, wheels, coil board and firmware change. Then the gyro is no longer optional.

## Files

| Printed | Material | Notes |
|---|---|---|
| `Pawn-Shell.step` | PLA, white or black | upright, no supports |
| `Pawn-Chassis.step` | PLA | upright, no supports; the motors drop in from above |
| `Pawn-Wheel.step`, 2× | PLA | for a bare 0.8 mm shaft; ream until it presses on |
| `Pawn-Wheel-for-gear.step`, 2× | PLA | the same wheel for motors that come with a small gear: presses over the gear |
| `Pawn-Wheel-for-1.8mm-gear.step`, 2× | PLA | the same for the smaller 10-tooth gear on some eBay motors |
| `Pawn-Bumper-TPU.step` | **TPU** | the soft ring round the foot |
| `Pawn-Felt-pattern.step` | 1 mm self-adhesive felt | print it as a cutting template |
| `Pawn-Assembly.step` | | everything together, to look at |

Boards: `PCBs/product/Piece Coil` (bare) and `PCBs/product/Piece Drive` (JLC fits 43 parts), both with order files in
`fab/`. Model: `tools/make_robot_pawn.py`, pictures `tools/render_robot_pawn.py`, boards `tools/piece/`.

## Putting one together

1. Drive board: solder the capacitor (long leg = square pad), then from below the two red LEDs and the two light
   sensors, **short leg in the square pad** on all four.
2. Solder four stiff wires (cut-off LED legs, 13 mm or longer) into J1 and J2. They carry the coil board.
3. Drop the motors into the chassis, bring their wires to J4 and J5, press on the wheels and tyres.
4. Slide the coil board onto the four wires, with one layer of ferrite stuck on its top side, and solder it.
5. Stick on the felt, push on the TPU ring, fit the top with the two M2 × 8 screws.
6. Charge it, then flash and test it: `firmware/piece/README.md`.

## Not known until one is built

- **Charging and reading at once.** In simulation a charging pawn answers the reader with 44 to 80 mV, against about
  100 mV for a sticker (it was 9 to 33 mV before the tuning capacitor C1 went from 82 to 47 pF on 2026-12-27). The
  simulation includes the ferrite but not the motors. Still the first thing to test: `ORDER.md` has capacitors to retune.
- **The motors.** Sellers disagree on size and resistance; measure one before printing.
- **Grip and pull** on the felt, and over the step where two tiles meet. The one-piece board has no step.
- **Straight driving.** It counts steps. The gyro is on the board, but the firmware doesn't use it yet. How the sensors
  were chosen: [SENSORS.md](SENSORS.md).
- **Tugs** from the magnets under the board (L1–L5) on the steel motors.
- **The board's side:** planning paths and writing the commands.
- **Captured pieces** need the base's rim level with the board, a change to the base.

## Charging test on Tile 1

1. **Set the drive limit before anything is soldered.** With the new capacitors, full drive can exceed the reader chip's
   maximum current. Update Tile 1 to firmware v1.11.0 or later, type `limit A1-D4 0` (the tile still has the old
   capacitors), then `limit <test square> 9`, and check with `limit`.
2. On one healthy square (a1, a4 or c1) change four 0402 capacitors: C`n`05 and C`n`06 to 100 pF, C`n`09 and C`n`10 to 47 pF.
3. Run `calibrate <test square>` with a sticker on it, then check that it still reads.
4. Put a pawn on it and time how long it takes to charge. The status block gives its voltage.
