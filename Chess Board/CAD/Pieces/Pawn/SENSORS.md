# How a piece knows where it is (2026-12-27)

**Decision: motor steps + a gyro for heading + the light sensors on the edges between squares.** The gyro is now on
the drive board and JLC fits it. Everything here is calculated, nothing is measured. The numbers come from
`tools/nfc_sim/piece_position.py`.

## What actually goes wrong

| Problem | Size |
|---|---|
| Heading error | the big one: **1° off is 1.7 mm sideways after two squares** |
| Heading at the start | unknown after a person puts the piece down, and no sensor on its own fixes that |
| Errors adding up | each move starts where the last one ended, so something on the board has to correct it now and then |

The room for error is about 3.5 mm a side when a piece passes between two others.

## The options

| Sensor | Gives | Problem | Verdict |
|---|---|---|---|
| **Motor steps** | distance and turns | blind to slipping | yes, the base of it |
| **Gyro** | heading during a move; also notices slipping, tipping, being picked up | not where it is, nor which way it was put down. Up to about 1° off per 90° turn until calibrated once, then about 0.2° | **yes, added** |
| **Light sensors on the printed lines** | position | you were right: a 0.8 mm line changes the signal by only 25–35 % | no |
| **Light sensors on the square edges** | position and true heading, every 50 mm | full black to white, but the board's LEDs shine up through the slits | **yes**, with the LEDs dark along the route |
| **Board's reader coil** | which square the piece is on | the signal is nearly flat within 6 mm of the centre, so it can't centre a piece | yes, for the square only |
| **Compass or Hall sensor, using the Earth's field** | heading | a base magnet 35 mm away is still about 6× stronger than the Earth | no |
| **Hall sensor, using the base's magnets** | heading and rough position, no light needed | see below | **worth a test** |
| **Mouse-type camera sensor** | movement | too big, and poor on glossy black | no |

## The LEDs

The board decides both the route and the lights, so it can keep the LEDs dark on the squares a piece crosses. The
piece also reads each sensor with its own light on and off and uses the difference, which removes steady light. The
board's side of this isn't written.

## Your Hall sensor idea is better than I first thought

The base already has a magnet at one corner of every square, holding the tiles down. At the drive board's height
they give 140–1260 µT at the 64 square centres, against 20–25 µT for the Earth. That arrow points at a known place, so
a $1–2 chip could tell a piece which way it faces, with no light at all.

Two things could spoil it: the motors' steel bends the field, and every magnet must sit the same way up. **Test it
first:** put a phone with a magnetometer app on the finished base and see whether the reading is strong and
repeatable from square to square. If it is, the chip goes on the next version of the board (TI TMAG5273, JLC fits it
at the cheap rate) and could replace the light sensors, which are most of the hand soldering.

## The gyro chip

| | |
|---|---|
| Fitted | **Silan SC7U22** (LCSC C55110051, $1.13, 988 in stock). Of twelve gyros that run at 1.8 V, the only one JLC fits at its cheap rate |
| Weak point | Silan's public datasheet gives no accuracy figures and no register list |
| Fallback | **ST LSM6DS3TR-C** (C967633, $1.32, 24,600 in stock): same pins, fits the same pads, fully documented. JLC only fits it at the "Standard" rate, roughly $45–60 more on an order of five and about $2 a piece on forty |
| Firmware | not written: the piece ignores the gyro for now |
