# AD2 test bench for the NFC 2x2 board (`tools/ad2/`)

Runs the [test plan](https://claude.ai/artifact/ShjVnb6CUx7p9cyoFkWMhs) on an Analog
Discovery 2 and logs every number. Tested on a simulated bench and the WaveForms demo
device; **not yet on real hardware**.

## Run

```powershell
cd "C:\Users\15129\Desktop\Projects\Chess\Chess Board\tools\ad2"
python ad2_test.py selftest     # no hardware: checks the maths
python ad2_test.py --sim        # no hardware: rehearse the menu
python ad2_test.py              # the real thing (close the WaveForms app first)
```

Results go to `PCBs/test boards/NFC Test 2x2/lab/<date>/`: `log.csv` (every value),
`report.md` (command `report`), `results.json`, Touchstone files, `raw/` sweeps.
Simulated runs go to `lab/_sim/` and are marked. `--session NAME` picks another folder,
e.g. to carry on yesterday's run.

## Wiring

Pictures: [wiring/ad2-wiring.png](wiring/ad2-wiring.png) and
[wiring/board-points.png](wiring/board-points.png).

| AD2 wire | Colour | A: cal, coil, rfo | B: q, shift | C: couple | D: power, field |
|---|---|---|---|---|---|
| W1 | yellow | node A | node W | node A | **unplugged** |
| 1+ | orange | node A | node W | node B (DUT+) | +5V / RFO1 / RFI1 |
| 1- | orange/white | DUT- | DUT- | DUT- | GND |
| 2+ | blue | node B (DUT+) | via 5.6 pF to node T | coil 2 pad 1 | +3V3 / RFO2 / RFI2 |
| 2- | blue/white | DUT- | DUT- | coil 2 pad 2 | GND |
| ground | black (next to 2+) | DUT- | DUT- | DUT- | not needed |

Leave every other wire unconnected. **V+ (red) is a supply output.**

## Build before testing

| Part | Qty | For |
|---|---|---|
| 49.9 ohm resistor (47 to 51 is fine for R ref) | 2 | R ref, load tail |
| C0G capacitors 150 pF, 15 pF | 1 each | fixture B |
| C0G capacitors 5.6 pF | 2 | fixture B |
| 2-pin 2.54 mm headers: sockets for the fixtures, pins for the tails | | |
| Small perfboard | 2 | fixtures A and B |
| Thick wire (about 0.8 mm), 2 cm pairs, twisted | | tails |

- **Fixtures A and B** are two small boards: wire as in the picture. No breadboard.
- **Tails** are identical 2 cm twisted pairs ending in a 2-pin plug:
  - open: far ends apart and insulated
  - short: far ends joined by a bridge as wide as the coil pads (4.6 mm)
  - load: 49.9 ohm across the far ends. Measure it with a multimeter; `cal` asks
  - coil: far ends soldered to a square's two coil pads (one per square is handy)
  - rfo: far ends soldered to pad 1 of the two EMC inductors
- Measure with the board **10 cm or more from metal, including the laptop**. For q and
  shift, stand it components-down on 20 mm plastic spacers so objects sit on top.

## Order of work

| # | Command | State of the board |
|---|---|---|
| 1 | `check` | no board; wires joined |
| 2 | `cal` | fixture A, standards only |
| 3 | `coil A2`, `coil A1`, `coil B2`, `coil B1` | unpowered, that square's damping R lifted |
| 4 | `q A2` ... then `match A2` ... | lifted, fixture B |
| 5 | `shift A2 <object>` (`shifts` lists them) | lifted, fixture B |
| 6 | `couple A2 B2`, `couple A2 A1`, `couple A2 B1` | lifted on both |
| 7 | Compute and fit the matching values (plan Steps 3 and 4) | resistors back |
| 8 | `cal` again, then `rfo A2 ...` | unpowered, fitted, coil tails removed |
| 9 | `power`, then `field A2` ... | powered, **W1 unplugged** |
| 10 | `reads A2`, `reads B2` | powered, firmware needed |
| 11 | `report` | |

`coil A2 piece` and `coil A2 base` repeat step 3 with a piece on, and on the PLA base.
Step 9's MCU checks and step 10 are typed in: the AD2 does not read tags.

Compare a result with the simulation:

```powershell
python ..\nfc_sim\compare.py "..\..\PCBs\test boards\NFC Test 2x2\sim" "<session folder>\coil_A2.s1p" A2
```

## What the AD2 can and cannot do here

- **Calibration** is open / short / load at the tail ends, so R ref and the flywires drop
  out. Move a wire and `cal` again (the script asks).
- **Q** comes from the width of a resonance (fixture B), not from the one-port sweep. It
  assumes the capacitor's Q is 1000 (`--cap-q`).
- **Self-resonance (about 183 MHz) is out of reach.** `match` uses the simulated value and
  works R_P@fres backwards from the measured Q, ready for ST's tool.
- **Coupling** assumes the blue wires put 20 pF across the second coil (`--c-probe-pf`).
  That barely matters at 2 MHz and is worth several percent of k at 13.56 MHz.
- **Short and load bridges** are taken as 3 nH (`--l-short-nh`, `--l-load-nh`). An error
  there moves L by the same few nH.
- **Field levels** read low through flywires. Use a real scope for the 6.0 V peak and
  3 Vpp limits.
