# NFC coil simulator (`tools/nfc_sim/`)

Predicts what a VNA shows on the reader coils, so the 2×2 test board's lab
results can calibrate it before it is used on the 224 mm tiles.

## Run it

```powershell
# 1. geometry from the board (KiCad's Python; zones must be filled in the saved file)
& "C:\Program Files\KiCad\9.0\bin\python.exe" "Chess Board\tools\nfc_sim\extract.py" "<board>.kicad_pcb" "<sim folder>"
# 2. simulate (plain Python: numpy, Pillow, matplotlib)
python "Chess Board\tools\nfc_sim\run_sim.py" "<sim folder>"
python "Chess Board\tools\nfc_sim\plot_sim.py" "<sim folder>"
# 3. after a lab sweep (Touchstone from the VNA)
python "Chess Board\tools\nfc_sim\compare.py" "<sim folder>" a2_probeA.s1p A2
python "Chess Board\tools\nfc_sim\compare.py" "<sim folder>" a2_b2.s2p A2-B2
python "Chess Board\tools\nfc_sim\compare.py" "<sim folder>" a2_probeB.s1p rfo:A2
```

The test board's folder is `PCBs/test boards/NFC Test 2x2/sim/`. Coils are found by
net name `/<square>/ANT` (both the test board and the tiles use it).

## What it models

| Part | Method |
|---|---|
| Coil R and L | The spiral as one ring per turn at the measured mean radii; each turn's copper cut into graded filaments, so skin and proximity effects come out of the solve. A Neumann-integral correction adds the real path (leads, bridge, partial last turn). Copper roughness by Hammerstad (`rq_um`) |
| Ground pours | Thin copper sheets from the board's fill, meshed as stream-function cells that lie wholly in copper (so the 1 mm slots stay open); eddy currents give each coil's ΔL and ΔR and the pour-carried coupling between coils. One generalized eigen-decomposition per window covers every frequency |
| Self-resonance | Turn-to-turn capacitance from a 2D field solve of the cross-section (FR4, solder mask, pours as floating conductors), weighted by the spiral's linear voltage; plus `c_extra_pF` for pads, leads and bridge. FR4 loss tangent adds dielectric loss |
| Coupling | Coil-to-coil mutual inductance in free space plus through the pours |
| Networks | Nodal analysis of the ST25R100 antenna path (values in `run_sim.py` `DEFAULTS`); during probe A every other coil keeps its network, as in the test plan |

Self-moving pieces have their own scripts: `piece_link.py` (charging and tag answer) and `piece_ferrite.py` (the same
with the ferrite sheet; run it to compare sheets and tuning capacitors).

Not modelled (yet) here: a piece on the square (tag, ferrite, metal middle), the chip's
own pin impedance when unpowered (taken as open), component parasitics beyond a
capacitor Q and the EMC inductor's DCR (`L_emc_dcr`, the fitted part is unknown).

## Calibration

`compare.py` prints sim against lab and writes `calibration_suggested.json`:
`l_scale` (L at 1 MHz), `r_scale` (R at 13.56 MHz) and `c_extra_pF` (from the
self-resonance). Check that the four coils agree with each other, then `--apply` (or
copy it to `calibration.json`); `run_sim.py` reads that file on every run, so the tile
simulation uses the measured corrections.

## Limits worth knowing

- The pour mesh is a square grid (`h_self_mm`, default 1 mm): the first full cell can sit
  up to one cell further from the coil than the real copper edge, which slightly
  understates the pour's effect. The convergence check is in the run log.
- The coil-pair windows use a coarser grid (`h_pair_mm`).
- Memory: a window's matrices are about 4 × cells² × 8 bytes; keep cells under ~5000
  on a 16 GB machine.
