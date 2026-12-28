# Self-moving piece firmware

Runs on the piece's drive board (`PCBs/product/Piece Drive`, STM32G031G8). **Never run on hardware yet.** Checked so
far: it builds without warnings (7.6 KB of 64), its logic passes the PC tests, and every register address and pin
function comes from, or is checked against, ST's own files.

## What it does

1. Sleeps. It wakes when a reader's field appears: the board scanning its square, or a phone.
2. Looks in its NFC tag for a new command.
3. Drives the whole path from that one command, because it loses the field between squares.
4. Writes back what happened: done or not, voltage, light-sensor readings.

It won't start a move below 2.15 V and stops where it stands below 1.9 V. It writes "moving" into the tag before it
moves, so a reset half way never repeats a move.

## Try it with a phone (no board needed)

Charge the piece, then write a plain **text** record to it with any NFC app and take the phone away. It waits 3
seconds (blinking), then goes.

| Text | |
|---|---|
| `test` | 5 mm forward and back, 15° left and right |
| `go 50 turn 90 go 100` | mm and degrees; minus = back / right; up to 12 steps |
| `speed 40 go 50` | mm/s, 80 if left out |
| `blink` | only the light |

The text is erased when it runs. Text it doesn't understand is left alone.

## Commands from the board

The board's reader writes ordinary Type 2 tag pages, the same way any NFC writer does.

| Pages | What |
|---|---|
| 40h–47h | command, 32 bytes: number, kind, up to 12 legs, checksum. Write page 40h last |
| 48h–4Bh | the piece's answer, 16 bytes |
| 4Ch–4Fh | settings: tyre circumference, wheel spacing, speed, power, motor directions, voltage limits |

A command runs once; its number must differ from the last one. `python piece_cmd.py path 7 "go 50 turn 90 go 100"`
prints the exact frames, `piece_cmd.py status …` decodes an answer. The byte layout is in `src/cmd.h`.
**The board's firmware can't send these yet.**

## Build, test, flash

```powershell
.\build.ps1
python tests\run.py
.\flash.ps1
```

`build.ps1` uses the compiler inside STM32CubeIDE. Flash with an ST-Link on J3 (pads V, IO, G, CK, RST; 1.27 mm): hold a
1 x 5 header in its holes, don't solder it in (a wheel is right below).
**V is only sensed: never feed 3.3 V into it**, the capacitor is a 2.7 V part. Charge the piece first, or put 2.5 V
on the capacitor.

ST-Link V2 wires: IO = SWDIO, CK = SWCLK, G = GND, RST = NRST (the script connects under reset), and V only to a genuine
ST-Link's voltage-sense pin. On the small USB sticks, leave V off: theirs puts out 3.3 V.

The light: one short blink = started. 3 blinks = self-test begins, then one long = passed, six quick = ran empty.
Two slow = too empty to move.

## First run, in order

1. `test` with the wheels off the ground. Both wheels should turn the same way for forward. If one is reversed,
   set `--left-back 1` or `--right-back 1` in the settings; no rewiring.
2. `go 200` on the board and measure it: new circumference = 37.70 × measured ÷ 200.
3. `turn 360 turn 360`: new wheel spacing = 23.4 × 720 ÷ measured degrees.

## Not done

- **Steering.** The gyro (U9, on the tag's I2C bus, powered by the same pin) isn't read yet, and the light sensors are only
  reported. Until that works, errors add up from move to move. The plan: `CAD/Pieces/Pawn/SENSORS.md`.
- **The board's side:** planning paths, writing commands, reading answers.
- **Charging pause:** the over-voltage chip on the board stops charging by itself; the firmware leaves it alone.

| File | |
|---|---|
| `src/main.c` | what the piece does |
| `src/cmd.c` | commands, answers, settings, phone text |
| `src/motion.c` | ramps and steps |
| `src/board.c` | pins, sleep, voltage, sensors, motor currents |
| `src/nfc.c` | the tag over I2C |
| `src/regs.h` | made by `tools/gen_regs.py` from ST's register file |
