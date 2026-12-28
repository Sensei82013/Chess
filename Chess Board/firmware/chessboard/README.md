# Chess board firmware (ESP32-S3, master tile A1-D4)

ESP-IDF 5.5. One ESP32-S3-WROOM-1-N16R8 drives the 64 NFC readers, the LEDs and
the speaker over the shared SPI bus. **Running on Tile 1**, the first A1-D4, since
2026-12-23 (bring-up notes below); the other three tiles have no processor and
are read through it.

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
  pieces, a suggested move (`hint`), within a current budget per tile. While a
  position is set up, `guide <square>...` lights those squares brighter than the
  rest: the app's lessons use it to ask for one piece at a time.
- Speaker: tones for move, capture, check, mate, take-back and illegal move,
  and a **voice** (below). Volume is capped for the 0.7 W speaker.
- Voice: clips rendered with Kokoro-82M (Apache 2.0) on a PC, one voice per
  personality, in the flash partition `storage`. The board says moves ("Knight
  takes g4, check"), check, mate and each personality's lines that have no
  blanks to fill. With no app open it calls the moves itself; with the app open
  the app decides (`POST /api/say`, below) and speaks anything the board has no
  clips for on the phone. Swears are always bleeped on the board.
- A text console on the master's USB-C.
- Wi-Fi: its own network `CHESSBOARD` (password `chessboard`, address
  192.168.4.1) always, plus the home network once given one (`wifi` command or
  the app). On both it answers to `http://chessboard.local/` (multicast DNS: the
  `espressif/mdns` component, which ESP-IDF's component manager fetches into
  `managed_components/` on the first build; `dependencies.lock` pins it), so it can
  be found whatever address the router hands out. A second board on the same
  network becomes `chessboard-2.local`. On its own network a tiny DNS answers
  every name with the board, so a phone that joins it opens the app by itself
  (captive portal).
- Web server (both networks):
  - `/` the web app (`webapp/`, embedded gzipped from
    `main/web/app.html.gz`, which `python webapp/build.py` writes)
  - `/dash` the plain bring-up dashboard
  - `GET /api/state`, `POST /api/cmd` (any console command),
    `GET /api/wifi/scan` (networks in reach, strongest first),
    `POST /api/wifi` ("ssid\npassword"), `POST /api/ota` (new firmware; it rolls
    back if it doesn't stay up 20 s), `POST /api/say` ("voice\ntext": answers
    `{"said":true}` if the board had every clip), `POST /api/voice` (a new voice
    pack); unknown paths redirect to the app. `GET /api/state?app=1` tells the
    board the app is open, so it leaves the talking to the app
- Over-the-air updates: `ota.ps1` sends a build over Wi-Fi; `voice.ps1` the
  voice pack. With no `-Board`, or when that address doesn't answer, `ota.ps1`
  asks the board over USB where it is (opening the port doesn't restart it), then
  tries 192.168.4.1; `ota.ps1 -Find` only prints the address. The home router
  hands out the address, and after a router restart the board can come back at a
  new one (Tile 1, 2026-12-24: .28 became .10, and the laptop's own .23 was
  refused too).
- What happened while nobody watched: `status` (first line) and `restarts` say
  why the board last started (power on, a restart, a crash or watchdog, a
  brownout, a USB reset) and how long the run before lasted (RTC memory, so not
  after a loss of power), the last 8 kept in NVS; `wifi` counts the times the home
  network was lost and why. The same is in `/api/state` (`start`, `startWhy`,
  `prevUp` (-1 if not known), `wifiJoins`, `wifiDrops`, `wifiLost`). While the
  home network is gone the board retries with growing gaps (up to 30 s), because
  each try scans every channel and its own network drops its clients meanwhile.
- **Powered from a laptop:** Windows resets the ESP32's USB when the laptop goes
  idle (event log "USB device draining system power when system is idle", then a
  platform-level reset; five times on the night of 2026-12-23), which may cut the
  board's power. For long runs, power it from a charger, and if the laptop has the
  CHESSBOARD network saved it may switch to it when the home network drops (it did
  at 8:17 on 2026-12-24), where only 192.168.4.1 answers.

Not done yet: remote play, an engine opponent, threefold repetition and
insufficient-material draws.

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

## The voice pack

**The partition table changed on 2026-12-23** (app slots 4 MB to 2 MB, `storage`
8 MB at 0x820000 to 11.9 MB at 0x420000, so all 11 voices fit at 16 kHz). A board
flashed before that needs one USB flash (`.\build.ps1 -Flash`); OTA can't change
the table. On the old table, pack with `--size 0x7E0000` (it picks a lower rate).

Making it (once, or after the personalities' lines change):

1. `python tools\voice\voice_server.py` (saves clips to `tools\voice\out\`)
2. Serve `webapp\` (the app's preview server, port 8790) and open
   `http://localhost:8790/tools/voice-pack.html`, press *Render all* (Kokoro in the
   browser, ~30 minutes with a graphics chip for ~1,900 clips; keep the page in
   view).
   To add single words later, add them to the page's word list, start the server on
   a new folder (`voice_server.py newclips`), open the page with
   `?words=white,black` and append its manifest to the full one.
3. `python tools\voice\make_voice_pack.py` writes `voice\voice.bin` (IMA ADPCM,
   flat: no tone tuning baked in) and `voice\voice.json`. It needs numpy and
   scipy. Each voice is levelled so the board's default sound is as loud as the
   version picked by ear (`tools/voice/speaker_eq.py`; another speaker needs its
   own curve there).
4. `.\voice.ps1` sends it over Wi-Fi, or USB:
   `python -m esptool --chip esp32s3 write_flash 0x420000 voice\voice.bin`

Console: `voice` (status), `voice zen` (switch), `say Knight to g4. Check!`.

## The speaker's sound

The board equalises the speech as it plays it (`components/core/eq.c`): a bass
cut, bands at 500, 900, 2000, 3900 and 6200 Hz, and a treble cut. The web app's
Settings, Board speaker section sets it and plays test words; on the console it
is `eq` (show), `eq default`, `eq flat`, or `eq <bass cut Hz> <5 dB values>
<treble cut Hz, 8000 = none>`. The board saves it. Peaks are held at 90 % of
full scale and the average over 0.2 s at about 0.5 W, whatever is set. It applies
only to a flat voice pack (header flag `VP_FLAG_FLAT`); an older pack plays as
it always did. `GET /api/state` reports `volume`, `eq` and `eqOn`.

## First tile bring-up (type `help` for all commands)

**Unplug USB before lifting or placing a tile.** +5V is beside MOSI on the link pads. The first
built A1-D4 has R31 = 33 Ω (the files now say 220 Ω), so a bridge there can kill its ESP32.

1. `status`: tile A1-D4 present? If not, check +5V, +3V3 at U3 and the link lines.
2. `selftest`: all 16 readers `ok`. `NO ANSWER` = chip select, power or MISO;
   `d_res` above its calibration (or 11) = its chip resets there (as B2 on the test board).
   `diag [square]` narrows a `NO ANSWER` down without a meter: (1) how fast each chip
   select comes back up after being held low (R13/R14 pull them up in ~10 us; an open
   joint stays low), (2) the expander's real pin levels for all 16 decoder codes,
   (3) the reader's identity register in SPI modes 0-3 at 1 MHz and 100 kHz, before and
   after a reset, (4) the tile's MISO line left high or low by the expander, then read
   with nothing selected (the control) and with the reader selected, (5) the same with
   every reader held in reset, (6) with `diag <square> timing`, the reader's identity
   read with the chip select 16 clocks early, with IO9 driven by hand 50 us before and
   after, and with the whole transfer done by hand (MOSI never changing near a clock
   edge). `diag <square> hold` keeps one reader selected, with every level on its select
   path steady, and prints what a meter should read on U5, U4 and that reader's supply
   capacitors; `diag off` lets go (needs `scan off`; LEDs pause).
   **Tile 1, 2026-12-23: all 16 readers silent, found and fixed.** A reader's select
   (BSS) is RD_CS_N passed through U5 and the decoder U4, so it falls ~50 ns after IO9.
   With no setup phase the SPI hardware clocked right after IO9 fell, before BSS had,
   and the ST25R100 never answered (00 in every mode and speed). The user's meter showed
   everything else right first: the select path under `diag a1 hold`, each reader alive
   and out of reset (VDD_D 0.87-0.89 V, VDD_DR and VDD_AM 3.3 V), continuity of SCLK,
   MOSI, MISO and BSS from U3/U4 to the readers' pads, MISO to ground 1 Mohm. With any
   of the timings in (6) all 16 answer `A9`, so every chip select now leads and trails
   the clock by 2 clocks (`CS_LEAD_CLOCKS`, `main/bus.c`). The test (4) note that MISO is "pulled low by something
   static" was wrong: with nothing selected the line simply reads 0, which the test
   could not tell apart from a silent reader.
   **Tile 1, 2026-12-23: six squares can't run at full drive** (b1, d1, d2, d3, a3, c4,
   plus d4 now and then). At full drive b1 resets, d1 hits the current limit and loses
   ~30 % of its SPI reads, and the others reset or decode noise as frames. `iq <square>`
   prints the reader's own field (I/Q, DS14139 5.14.10) at every `d_res`: the healthy
   squares fall smoothly from ~21 at `d_res` 0 to ~3 at 11; d1's readings are junk below
   9; b1's field drops out below 10 and at 10 reads 32, more than a1's at full drive. So
   those antennas draw far more current than the others: the matching network was never
   retuned for the tile coils (the 2x2 board's demo values, see the sim's prediction that
   it resonates at ~17 MHz), and the coils' surroundings differ by square. With 8 tags
   on ranks 1-2 and 10 polls per level: the healthy squares read at `d_res` 0-11 and not
   from 12; d1 only at 10-11, b1 only at 11-12, d2 at 8-11. Between 0 and 9 d1 and b1 can
   pass the field-on check yet never hear the tag. Until v1.8.7 every reader started at
   full drive and one with any trouble there went to `d_res` 11; now see *Calibration*. After that
   all 8 tags read: the healthy squares 100 %, b1 and d2 93-98 %, d1 75-97 % (the board
   holds the piece through the misses); a3 (no tag) still decodes noise on ~16 % of polls.
   That noise made ghost pieces (two garbled answers in a row counted as an unknown
   piece, and a3's LEDs lit) and could keep a lifted piece on a square (a garbled answer
   reset the silence count). Since v1.8.4, on every square: a reply to WUPA that isn't a
   well-formed ATQA (ISO 14443-3: 16 bits, one anticollision bit, reserved bits zero; our
   tags send `44 00`), or that came back as a bad frame or a collision, is `READ_NOISE`
   (`stats` column `noise`) and neither adds, keeps nor removes a piece; an empty square
   needs 8 unidentified answers in a row to count as taken (`TRACKER_UNIDENT_TO_ADD`);
   and a known piece stays only while its own ID reads: 3 silent reads since the last
   good one remove it (`tracker.c`, host test `test_tracker_noise`). Not yet checked on
   the board: that every healthy square still reads 100 % (the ATQA length check is
   exact) and how a3's noise splits between `noise` and `errors`. The real fix is the rev B matching network
   (measure the tile coils, recompute with ST's tool). `dres <square> [n]` sets a
   reader's drive by hand until the next start (it goes weaker if the chip resets there).
3. `scan off`, then `poll a1 20` with a tag on a1. Repeat per square; this also
   proves the decoder table. `field a1 on` leaves a field up for measurements.
4. `scan on`: squares print as tags come and go. `board`, `stats`.
5. At power-on, red rings ripple out from the USB-C socket across every tile
   (`ledfx_ripple()`, 2.4 s; `led ripple` replays it). A ripple that stops short or
   keeps starting over means the plug or J2 loses contact; a tile it skips has no
   LED data or power. `led walk`: lights one LED at a time and names it; check
   square and corner. `led fill 40 40 40` for all; `budget` sets the current limit
   per tile.
6. `volume 30`, `beep 4`. Raise the volume caps (`TONE_FULL_SCALE`, `SPEECH_FULL_SCALE`, `main/audio.c`)
   only after checking by ear and with the amp's supply current.
7. Check `limit` against the board's capacitors, then `calibrate` with a tag on every square (next
   sections).
8. With the full board: set up the pieces, `learn`, and play. `assign <square> <piece>`
   names a single tag (`p n b r q k` black, `P N B R Q K` white).

## Drive limit (v1.11.0)

**A reader with the charging capacitors (C5/C6 100p, C9/C10 47p) must never run stronger than
`d_res` 9** (a lower number is stronger). Simulated, not measured (`tools/nfc_sim/piece_link.py`): on
an empty square full drive draws about 160 mA, up to 280 mA if the coil's inductance is 10-15 %
lower than modelled. The ST25R100's absolute maximum is 180 mA, and its own limiter only acts at
250 mA. At `d_res` 9 it stays under 150 mA.

The board can't see which capacitors it has, so **every square is limited to 9 until told otherwise**:

- `limit` shows the limit of every square; `limit <square>|<tile>|all <0..14>` sets it, at once and
  for good (NVS). 0 = no limit.
- **Tile 1 as built has the old capacitors (47p, 10p): its limit is off** (`limit A1-D4 0`, set
  2026-12-27). A square that gets the new capacitors goes back with `limit <square> 9` **before** it
  is powered with them.
- A limit can also hold a square at a level it starts well at. **d1 on Tile 1 has `limit d1 11`**: at its
  calibrated 10 it missed about 1 poll in 8 after some starts, at 11 none (12 is too weak for its tag).
- The limit holds in `st_write()` (`main/st25r100.c`), which every register write goes through,
  so it covers calibration, a saved calibration, `dres`, `trial`, `iq` and `reg`. The field only goes
  on once the chip's driver register reads back within the limit: a chip that has just reset is at full drive.
- A calibration stronger than the limit is kept, not used, and comes back if the limit goes.
- `python tests/run.py` checks all this against simulated chips (`tests/test_reader.c`). Run on
  Tile 1 on 2026-12-27: a1 went from its calibrated 7 to 9 with the limit on and back with it off,
  the limits survived a restart, and all 16 squares read every poll. **Not run with the charging
  capacitors yet.**

## Calibration (v1.8.7)

`calibrate <square>` (about 5 s; without a square: every square that shows a tag) finds the
settings a reader reads its tag best with and saves them in NVS; the reader starts there from then
on. Send it a square at a time over Wi-Fi (`POST /api/cmd`), since the board answers nothing else
meanwhile. `calibrate forget <square>|all` goes back to the default. `stats` shows each reader's
`d_res` and `gain`, and whether it is calibrated.

- **Drive** (`d_res`, 0 = full, 14 = weakest): 8 reads at each level from the weakest up, with no
  bad SPI read and no current limit, stopping at the first level that fails after one worked and
  never past 4, or the square's drive limit. It takes the middle of the levels that work.
- **Start gain** (`afe_gain_rw`, 46 dB less 3 dB a step): the same at that drive, all 16 steps.
- Then 60 reads to confirm; below 95 % nothing is saved. `ready` is the shortest field-on time that
  still read every time (the scanner waits 6 ms; ISO 14443-3 gives a tag 5).
- **From weak to strong, never the other way.** Mapping d1 at strong drive pulled the whole board's
  supply down (a power-on restart, 2026-12-25). For the same reason a reader that isn't calibrated
  starts at `d_res` 11 and 34 dB (`TUNE_DEFAULT`), where all 16 squares read 37 or 38 of 38, and no
  reader is driven at full power at start-up any more.
- `trial <square> <reads> <d_res> <gain> <settle ms>` counts reads at one setting by hand (needs
  `scan off`; it goes as strong as told, up to the drive limit).

**Tile 1, 2026-12-25**, tile face down, tags on its underside (so through the board, 1.6 mm further
from the coils than in play), the user's 16 black tags, two of them in printed pieces:

| Squares | Levels that read (4 to 14 tried) | Chosen | Gain that read | Chosen |
|---|---|---|---|---|
| a1 c1 a2 b2 c2 b3 c3 d3 a4 b4 c4 d4 | 4-11 | 7 | 10-16 to 46 dB | 28 or 31 dB |
| d1 | 9-11 | 10 | 10 to 28 dB | 19 dB |
| b1 | 11-12 | 11 | 13 to 34 dB | 25 dB |
| d2, a3 | 11 only | 11 | 13-16 to 46 dB | 31 dB |

- Every square then read every poll: 16 squares, 139 or 140 polls each in 45 s, no error, no noise.
  Before, b1 read 62 % (144 of 233): its own field swamped the receiver at the 46 dB start gain.
- Every tag answered with the field on for only 1 ms, so the wait isn't what limits the scan (one
  round of the board takes ~0.32 s).
- At full drive a1's driver supply was already at the bottom of its range (2.62 V), so even the
  healthy squares had little left there. Setting the supply by hand (`reg_s`) widened no window.
- **b1 and a3 do not read every tag**: rook 2's tag is silent on both, though it reads 100 % on d4.
  The likely cause is the board, not a setting: under b1, a3, d1 and d2 (the four squares that need a
  weaker drive) traces cut the ground in two, so capacitors reach the chip's ground only over 130 to
  308 mm of copper. The repair is one or two short wires a square, not tried yet:
  `lab/2026-12-25/tile1-positions-and-b1.md`.
- d2 and a3 work at a single level, and every other square stops one step weaker than 11: that is
  the matching network again (rev B). **Calibrate again** with the tile face up and the real pieces.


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

- Waking readers from power-down for each poll. Seen on Tile 1: the settings in the
  RD domain (`R_DRIVER`, `R_CORR5`, ...) are gone after every power-down and are written
  again (`stats`: `lost-settings` = polls).
- Timing: guard time, quiet wait while a reader listens, scan speed.
- Four fields at once, one per tile (`fields 1` to turn that off).
- 3.2 MHz LED data on the long bus; the LED idle current assumed in `ledfx.h`.
- Settle times and the 3-miss removal rule (`game.h`, `tracker.h`) with real play.

## Hardware facts the code depends on

| | |
|---|---|
| ESP32 pins | SCLK 12, MOSI 11, MISO 13, expander CS 10, reader CS 9, I2S BCLK/LRCLK/DIN 4/5/6, amp on 7 |
| Expander (SPI **mode 0**) | GPA0-3 decoder code, GPA4 TILE_EN_N, GPB0 RD_RESET, GPB1 LED_EN |
| Readers (SPI **mode 1**) | framed by RD_CS_N, which must lead the first clock (it reaches BSS through U5 and U4, ~50 ns late): 2 clocks of setup and hold; the expander is only written while it is high |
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
| `main/voice.c`, `components/core/voicepack.c` | The voice pack: index, matching text to clips, ADPCM, moves in words |
| `components/core/eq.c` | The speaker's equaliser and the limits that protect it |
| `tools/voice/` | Voice pack tools: clip server, packer (the renderer is `webapp/tools/voice-pack.html`) |
| `main/net.c`, `dns.c`, `web.c`, `web/` | Wi-Fi (access point + home network, scan), captive-portal DNS, web server, the dashboard page and the app's gzipped copy |
| `tests/`, `tools/` | Host tests, tile map generator |
