# Chess board firmware (ESP32-S3, master tile A1-D4)

ESP-IDF 5.5. One ESP32-S3-WROOM-1-N16R8 drives the 64 NFC readers, the LEDs and
the speaker over the shared SPI bus. **Not yet run on a board** (the first A1-D4 has
been built and is waiting for bring-up).

## What it does now

- Finds the tiles (MCP23S17 at addresses 0, 1, 6, 7), tests and starts every
  reader, and polls the squares: one field per tile at a time.
- Turns reads into a steady picture of the board and names each piece by its
  tag's UID (`learn` records all 32 from the starting position).
- Follows a game with full chess rules: moves, captures in either order,
  castling (king or rook first), en passant, promotion, take-back, correcting a
  slide that paused on the way, check, mate, stalemate, 50-move draw, restart by
  setting the pieces up again.
- LEDs: legal moves of a lifted piece, pieces in danger, check, wrong or missing
  pieces, a suggested move (`hint`), within a current budget per tile.
- Speaker: tones for move, capture, check, mate, take-back and illegal move.
  Volume is capped for the 0.7 W speaker.
- A text console on the master's USB-C.
- Wi-Fi: its own network `CHESSBOARD` (password `chessboard`, address
  192.168.4.1) always, plus the home network once given one (`wifi` command or
  the app). On its own network a tiny DNS answers every name with the board,
  so a phone that joins it opens the app by itself (captive portal).
- Web server (both networks):
  - `/` the web app (`webapp/`, embedded gzipped from
    `main/web/app.html.gz`, which `python webapp/build.py` writes)
  - `/dash` the plain bring-up dashboard
  - `GET /api/state`, `POST /api/cmd` (any console command),
    `GET /api/wifi/scan` (networks in reach, strongest first),
    `POST /api/wifi` ("ssid\npassword"), `POST /api/ota` (new firmware; it rolls
    back if it doesn't stay up 20 s); unknown paths redirect to the app
- Over-the-air updates: `ota.ps1` sends a build over Wi-Fi.

Not done yet: remote play, an engine opponent, voice clips, mDNS
(`chessboard.local`; the home router may already resolve `chessboard`),
threefold repetition and insufficient-material draws.

## Build, flash, test

```powershell
.\build.ps1                    # build
.\build.ps1 -Flash -Monitor    # program over USB-C and open the console
python tests\run.py            # chess, move detection, tracker, LED bytes on the PC
```

ESP-IDF is looked for in `%USERPROFILE%\esp\esp-idf` (or `IDF_PATH`). The script
builds through a junction `%USERPROFILE%\esp\chessboard` because ESP-IDF does not
handle the space in `Chess Board`. The tests need gcc, clang or
`pip install ziglang`.

If a firmware ever stops the USB port: bridge JP1 (GPIO0 to GND) while plugging
in. Never burn the eFuses that disable USB-Serial/JTAG or USB download.

## First tile bring-up (type `help` for all commands)

**Unplug USB before lifting or placing a tile.** +5V is beside MOSI on the link pads. The first
built A1-D4 has R31 = 33 Ω (the files now say 220 Ω), so a bridge there can kill its ESP32.

1. `status`: tile A1-D4 present? If not, check +5V, +3V3 at U3 and the link lines.
2. `selftest`: all 16 readers `ok`. `NO ANSWER` = chip select, power or MISO;
   `d_res` above 0 = that reader resets at full drive (as B2 on the test board).
3. `scan off`, then `poll a1 20` with a tag on a1. Repeat per square; this also
   proves the decoder table. `field a1 on` leaves a field up for measurements.
4. `scan on`: squares print as tags come and go. `board`, `stats`.
5. `led walk`: lights one LED at a time and names it; check square and corner.
   `led fill 40 40 40` for all; `budget` sets the current limit per tile.
6. `volume 30`, `beep 4`. Raise the volume cap (`FULL_SCALE_MAX`, `main/audio.c`)
   only after checking by ear and with the amp's supply current.
7. With the full board: set up the pieces, `learn`, and play.

## Checks with the web app, once the board works

Run these when the readers answer. Each one is something the app relies on that
only real hardware can show.

- **Tile sensing:** with USB unplugged, take one tile out, plug USB back in and open the
  app's setup. The assemble step must show that tile missing (red, blinking) within a few
  seconds, and clear it within ~5 s of the tile going back in (unplug USB again first).
  Repeat for E1-H4, E5-H8 and A5-D8. `status` should agree.
- **Network name:** the board shows up as `CHESSBOARD`; the box QR (`WIFI:T:WPA;S:CHESSBOARD;P:chessboard;;`)
  joins it from a phone camera; the captive portal opens the app.
- **Wi-Fi scan:** the home network list in setup has no `CHESSBOARD` entries.
- **Pieces in setup:** the pieces step fills in as pieces go down, then `learn` runs.
- **Tutorial on the board:** each tour position is asked for as a checklist; the board's
  moves come back to the app (lift e2: the app shows it lifted; e2-e4: the step completes).
- **Red flash:** a piece put on a square it can't reach flashes red in the app too.

## Unproven until there is hardware

- Waking readers from power-down for each poll (the 2x2 test board never powered
  them down). `stats` counts `lost-settings`.
- Timing: guard time, quiet wait while a reader listens, scan speed.
- Four fields at once, one per tile (`fields 1` to turn that off).
- 3.2 MHz LED data on the long bus; the LED idle current assumed in `ledfx.h`.
- Settle times and the 3-miss removal rule (`game.h`, `tracker.h`) with real play.

## Hardware facts the code depends on

| | |
|---|---|
| ESP32 pins | SCLK 12, MOSI 11, MISO 13, expander CS 10, reader CS 9, I2S BCLK/LRCLK/DIN 4/5/6, amp on 7 |
| Expander (SPI **mode 0**) | GPA0-3 decoder code, GPA4 TILE_EN_N, GPB0 RD_RESET, GPB1 LED_EN |
| Readers (SPI **mode 1**) | framed by RD_CS_N; the expander is only written while it is high |
| Expander start-up | IOCON.HAEN is written to addresses 0 **and 4**: with HAEN off, a chip with A2 high only answers with A2 = 1 (Microchip errata DS80311A) |
| MISO | only the enabled tile drives it, so an expander can only be read while its tile is enabled |
| LEDs | data = MOSI AND LED_EN AND EXP_CS; SK6812 as 4 SPI bits per bit at 3.2 MHz, GRB |

`components/core/tile_map_gen.c` (decoder outputs, expander addresses, LED chain)
is **generated from the tile schematics**:

```powershell
python tools\gen_tile_map.py
```

Rerun it after the LED chain changes and when the other three tiles get LEDs
(today only A1-D4 has them).

## Layout

| Path | What |
|---|---|
| `components/core/` | Hardware-independent C: chess rules, move detection, tag tracker, LED effects and encoding, tile map. Tested on the PC |
| `main/bus.c` | SPI bus, expanders, reader selection, LED gate |
| `main/st25r100.c`, `scanner.c` | Reader driver and the scan |
| `main/app.c` | The board task: scan, follow the game, draw |
| `main/audio.c`, `store.c`, `console.c` | Sound, saved settings and pieces (NVS), USB console |
| `main/net.c`, `dns.c`, `web.c`, `web/` | Wi-Fi (access point + home network, scan), captive-portal DNS, web server, the dashboard page and the app's gzipped copy |
| `tests/`, `tools/` | Host tests, tile map generator |
