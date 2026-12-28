# Changelog

Every push to main is a version. The app shows the same list under "What's new".

## v1.11.1 (2026-12-28)

From the user: "not a fan of the queen's crown", "make it like a normal queen crown".

- **The 8-bit queen has an ordinary crown:** a small flared ring of short points with a ball in the middle and a band under it, narrower than before, instead of tall spikes as wide as the square.

## v1.11.0 (2026-12-27)

Asked for by the user through the board layout chat, before any board with the new charging capacitors is powered.

- **The board limits how hard its piece readers are driven** (firmware). With the capacitors that charge the self-moving pieces, a reader at full power could draw more than its chip survives, so every square now stays at level 9 or weaker unless it is told otherwise. It covers calibration, saved calibrations and every test command.
- **New console command `limit`** shows and sets it per square, per tile or for the whole board. Tile 1 has the old capacitors: run `limit A1-D4 0` once after the update to keep it as it was.
- The app itself is unchanged.

## v1.10.0 (2026-12-26)

From the user: "or build a quick app to tune, let me select the voice, change the equalizer settings + volume, and let me play test words on it", then "can you add this to the board settings in the main app please?"

- **Settings, Board speaker.** Pick a voice to try, set the board's volume, and shape its sound: a bass cut, five bands (500 Hz to 6.2 kHz), a treble cut and three presets. Play moves or any voice's own lines on the board, compare with the sound before, or have every change play itself. The board keeps what you set.
- **The equaliser runs on the board** (firmware: new `eq` command; `/api/state` reports `volume`, `eq` and `eqOn`), with a limit on peaks and average power that no setting gets past. It starts on the softer treble the user picked by ear.
- **The voice pack is now flat:** it has no tone tuning built in, so the board's settings shape it. A board still holding an older pack says so and leaves the equaliser off. **Update both the firmware and the voice pack.**

## v1.9.0 (2026-12-26)

From the user: "make sure LEDs and voice tells you where to set up pieces for tutoring, (like black king to a1, white king to a3 etc) and also to make sure it repeats instructions after 20 seconds."

- **Tutoring sets a position up one piece at a time.** The voice says "Black king to a1." and that square is the bright one, on screen and on the board; the squares still to come glow faintly. Kings come first, then queens, rooks, bishops, knights and pawns. Placing another piece first is fine: the voice stays on its step until it is done.
- **It repeats after 20 seconds in which nothing on the board changes**, up to 15 times (5 minutes). "Say it again" repeats it at once. It goes quiet when the position is ready or the lesson is left.
- **Pieces already on the board are used.** "White king from e1 to a3." lights both squares; a piece the puzzle has no place for comes off first ("Take the white queen off d4."), and three or more of them in one go ("Take the pieces off the red squares."), as when a lesson starts from a full board. A piece slid across the board isn't called out for the squares it passes.
- The board: new `guide <square>... | 0x<mask> | off` command while a position is set up. Its own lights did not single a square out before. If the board restarts during a set-up, the app sends it the position and the step again.
- The board's own speaker says the instructions once its voice pack has the words "white", "black", "take the", "piece" and "off" and that line; until then the phone or laptop says them.
- **Fixed: the app never followed a real board's pieces** outside the first set-up. The code for it (`mirror.js`, written for v1.5.0) was never started, so lessons, the tutorial and games on a real board went by taps on the screen only. It runs now: the app shows what the readers see while setting up, follows moves, take-backs and the piece in the air, and has the board light the opponent's move once its pieces stand. Found by running a lesson on Tile 1. Moving pieces by tapping still works with a board connected.
- **A board with fewer than four tiles can set up a lesson**: pieces on tiles that aren't plugged in count as placed, and the app says how many. The moves themselves then go by tapping the screen, because the board only starts following a game once all its pieces stand.
- Tests: the order and wording of the steps, 200 random messes that all end set up, what the board is told and when, a lesson clicked through in the built app, and four runs against a simulated board that behaves like the firmware (a whole puzzle with a wrong move and its take-back, one tile only, tapping with a board connected, Bot Lover).

## v1.8.7 (2026-12-25)

From the user, with a tag on all 16 squares of Tile 1: "can you calibrate these tiles? make sure all pieces read cleanly, find their needed speed etc. here are their labels, I'll move them around later to test".

- **Every reader has its own settings, found by the board itself.** The new `calibrate` command steps a reader's drive up from the weakest level, then tries every receiver gain, takes the middle of what works, confirms it with 60 reads and saves it. On Tile 1 all 16 squares then read every poll for 45 s (139 or 140 each, no error, no noise). b1 read 62 % before: its own field was swamping its receiver, and a lower starting gain fixed it.
- **No reader starts at full drive any more.** An uncalibrated one starts at level 11 with 34 dB gain, where every square of Tile 1 read. Driving d1 hard during the tests cut the power to the whole board, and the old start-up did that to every reader at each power-on.
- The tags answered within 1 ms of the field coming on, on every square; the scan already waits 6 ms, so its timing stays as it is.
- `stats` shows each reader's gain and whether it is calibrated. `iq` goes from weak to strong and stops where the chip resets. New `trial` command: count reads at one setting.
- `build.ps1` and `ota.ps1` build and send the checkout they are run from, also in a git worktree.

## v1.8.6 (2026-12-24)

From the user: "Add chessboard.local", and, after the board restarted, "looks like d1 didn't read well after the reboot, its the only white tile rn".

- **The board answers at http://chessboard.local/** on the home network and on its own, whatever address the router hands out (multicast DNS: Espressif's `mdns` component 1.16.1, fetched by ESP-IDF's component manager, Apache-2.0). It also announces its web server, so network browsers list it as "Chess board". A second board on the same network becomes `chessboard-2.local`. From this laptop the name resolves to the board and the page loads in ~25 ms once Windows has it cached (the first lookup ~3 s). `ota.ps1` tries the name before asking over USB. The set-up's last screen also shows the board's address, for phones that can't open `.local` names.
- **Fixed: d1 could start the session deaf.** At start-up a troubled reader whose check at level 11 failed three times in a row was turned down to 12, where d1 heard its tag on none of 226 polls. Those failures were a lost read or the current limit, not a reset: at the console d1 then passed 6 of 6 checks at 11 and read 20 of 20. A reader now only goes weaker than 11 if the chip actually resets.

## v1.8.5 (2026-12-24)

From the user: the board had dropped off Wi-Fi for me although it was "plugged in this whole time"; "root cause why that may be through the USB to laptop connection if you can".

- **What happened (from the laptop's own logs):** at 8:17 the home router restarted. The laptop lost the home network for two minutes, and when it came back the router refused its old address (192.168.1.23) and gave it a new one. The board was handed a new address the same way, 192.168.1.10 instead of .28, and was on Wi-Fi the whole time while the tools kept asking .28. Separately, the board restarted at 8:45 (its USB dropped off the laptop); the firmware kept no record of why, so this version starts keeping one.
- **The board says why it last started**: power on, a restart (an update or a command), a crash, a watchdog, a brownout or a USB reset, and how long the run before lasted (kept in RTC memory, which survives every restart but a loss of power). In `status`, a new `restarts` command (the last 8, kept in NVS) and `/api/state` (`start`, `startWhy`, `prevUp`).
- **It counts the times it lost the home network** and why (the router stopped answering, not found, password refused...): `wifi` and `/api/state` (`wifiJoins`, `wifiDrops`, `wifiLost`).
- **Its own network stays usable while the home network is gone.** Each try to rejoin scans every channel, and CHESSBOARD shares the radio, so while the router was away a laptop on CHESSBOARD kept being dropped. Tries now wait longer and longer between them (up to 30 s).
- Fixed: if the home network dropped during a Wi-Fi scan (the app's set-up), the board never tried to rejoin.
- **`ota.ps1` finds the board**: when the address it was given doesn't answer, it asks the board over USB where it is, then tries its own network; `-Find` only prints the address. Opening the port doesn't restart the board.
- v1.8.4 ran on Tile 1: every tagged square reads (a1, c1, a2, b2, c2 354 of 354; b1, d1, d2 98-99 %), and a3's junk goes to the noise column (46 of 353 reads) with no piece shown and no square change in 90 s of watching.

## v1.8.4 (2026-12-24)

From the user: a3's LEDs turn on every now and then with nothing on it; "we should be careful" that the board doesn't keep a piece that was lifted or fell over; and "add this fix for every tile, not just a3 - i.e, make sure noise is not a reply (if possible)".

- **Noise is not a reply**, on every square of every tile. A tag's first answer (its ATQA) has a fixed form (ISO 14443-3: 16 bits, one anticollision bit set, the reserved bits zero; our tags send `44 00`). Anything else that comes back, a bad frame, a collision on that answer, or a frame no tag sends, is now counted as noise (new `noise` column in `stats`): it can't put a piece on a square, keep one there or take one away. Random noise passes the check about 1 time in 270. Built and host-tested; **not yet run on the board** (it was offline).
- **No ghost pieces on noisy squares.** A troubled reader decoded its own noise as a garbled answer (a3, empty, on ~16 % of polls), and two of those in a row made an empty square count as holding an unknown piece, so its LEDs lit. As a second guard behind the noise check, an empty square now needs 8 unidentified answers in a row (about 2 s) before it counts as taken; a real piece that can't be identified answers every poll and still shows.
- **A lifted piece goes as soon as the square is silent.** A garbled answer used to count as proof the piece was still there, so on a noisy square a lifted piece could linger. Now only the piece's own ID keeps it: three silent reads since the last good one remove it (about 0.75 s), whatever garbled answers come between. A piece that is still there keeps reading its ID (d1: 76 % of polls), so it stays.
- Firmware host tests for all three, with the noise measured on Tile 1 (an empty square at a3's noise level for 200,000 polls, a lifted piece, d1's piece, every two-byte frame through the check).

## v1.8.3 (2026-12-24)

- **d1 keeps its piece while scanning.** A troubled reader that hiccupped once at level 11 was turned down to 12, where d1 reads only half its polls. Now a reader at level 11 or weaker gets three tries before it goes a step weaker, and a reset while scanning only ever brings it back to 11. On Tile 1 d1 then shows its piece in every check (it reads 75-97 % of polls; the board holds the piece through the misses).
- A unit test (the pretend friend's game) could compare the move lists a tick before the friend's last move arrived; it flaked once on CI. It waits for it now.

## v1.8.2 (2026-12-23)

From the user, setting up pieces on Tile 1: "got pretty far setting up pieces! tho seems like d1 isn't working?"

- **d1 sees its piece.** Six squares on Tile 1 (b1, d1, d2, d3, a3, c4) can't run their reader at full drive: their antennas draw far more current than the others (new firmware command `iq <square>` shows each reader's own field at every drive level). The firmware turned them down one step at a time and stopped too early: d1 kept running but couldn't hear the tag anywhere below level 10, b1 below 11. Every tagged square reads at level 11, so a reader that shows any trouble at full drive now goes straight there. On Tile 1 all 8 tags read: the healthy squares every time, b1, d1 and d2 96-98 % of the time; c4 no longer reports errors.
- Firmware `dres <square> [n]` shows or sets a reader's drive level by hand.

## v1.8.1 (2026-12-23)

From the user, after metering Tile 1: "is it possible the NFC tag is not getting read or is the chip literally not responding?" and "keep trying :)".

- **The readers answer.** A reader's chip select reaches it through the bus buffer U5 and the decoder U4, about 50 ns after the ESP32 sets it, and the ESP32's SPI hardware started clocking right after setting it, before the select had arrived. The ST25R100 never answered. Every chip select now leads and trails the clock by 2 clocks. On Tile 1 all 16 readers answer and start, 14 scan steadily, and a1 reads a tag. Three (b1, d1, d3) reset at full drive and run at reduced drive; two (a3, c4) fail every poll with no tag on them, still to look into.
- **Firmware `diag <square> timing`** reads a reader's identity with the select held early, with the select driven by hand, and with the whole transfer done by hand. It is how this was found.
- `ota.ps1` (firmware over Wi-Fi) didn't start: a PowerShell parse error. Fixed; Tile 1 is now updated over Wi-Fi.

## v1.8.0 (2026-12-23)

From the user: "Can you add stockfish as the chess engine to decide where to move pieces?"

- **Stockfish 19 picks the moves**: the bot's in Bot Lover, the pretend friend's in Long Distance, the hints, and the candidate moves Claude chooses from (scored by Stockfish, six at a time). It is the "lite, single-threaded" WebAssembly build (stockfish.js by Nathan Rugg, `stockfish@19.0.2`): 1.9 MB, downloaded from unpkg.com the first time and loaded from the browser's cache after that. Single-threaded because the board serves the app over plain http, where the threaded builds can't run. It runs in a Web Worker and talks UCI (`src/js/stockfish.js`).
- **The built-in engine stays**, and plays whenever Stockfish can't: no internet (the board's own network), the claude.ai copy (it blocks downloads), a browser without WebAssembly workers, or an engine that stops answering. The player is told once. Tutoring keeps the built-in engine, whose mate prover is exact.
- **Ten strength levels** (were 8). Levels 1-8 with Stockfish score the moves with a search that gets deeper level by level and add noise that shrinks level by level, so a beginner level still makes a beginner's mistakes; level 9 **Grandmaster** (about 2500, 0.4 s a move) and level 10 **Full Stockfish** (about 3000, 2 s a move) are Stockfish with only a time limit. Without Stockfish, 9 and 10 play like level 8, and the screen says so. Stockfish's own rating limit is not used: at the board's pace its 1400 lost every game to level 5.
- **Settings → Chess engine**: Stockfish or the built-in engine, how Stockfish is doing (loading, ready, or why it couldn't load, with Try again), and credit with links to Stockfish's source (it is free software, GPL-3.0; the app loads it at run time and never bundles it). Bot Lover names the engine on its Opponent button and the game label ("Stockfish · Park shark").
- **Fixed** (found while checking this version): the eye button on the Claude API key field sat in a tall empty box under the field (v1.7.3). The box is now as tall as its field everywhere; a UI test checks every eye button.
- **Tests:** `tests/browser.py` now runs headless Chrome on real time, and the test pages post their results back to its server. The old `--virtual-time-budget` jumped the page's clocks ahead while a worker computed, so Stockfish timed out. A new UI test downloads the real engine and plays Bot Lover with it (a mate it must find, Claude's candidates, a hint, every level); with no internet it checks that the built-in engine takes over. New unit tests cover the UCI parsing, mate scores, the levels and the fallback.
## v1.7.6 (2026-12-23)

From the user: no bad joints by eye, nothing warm; "did we miss any capacitors, resistors that are not included in this version?" (the expander, decoder and buffer were never on the 2x2 test board).

- Checked against the ST25R100, MCP23S17, 74HC154 and 74LVC125A datasheets and every LCSC part in Tile 1's order: nothing the chips need is missing, the parts fitted are the right ones, and each reader cell matches the test board's value for value. The one thing missing is a pull resistor on the tile's MISO line (rev B).
- **Firmware `diag`** now leaves the tile's MISO high or low with the expander and reads it back with nothing selected and with the reader selected, also with every reader held in reset. On Tile 1 the line is pulled low within microseconds by something static. This corrects v1.7.5's note that no reader drives MISO: that test pulled up the far side of the buffer, so it could not tell.
- **`diag <square> hold`** keeps one reader selected with every level steady, and prints what a meter should read on U5, U4 and that reader's supply; `diag off` lets go.

## v1.7.5 (2026-12-23)

From the user: the pieces and tags on Tile 1 aren't seen ("Not sure if the ESP32 is even able to register them"), and the game-mode icons are "a little too compact ... just a couple more (like 2-3) vertical and horizontal".

- **Bigger 8-bit game-mode icons**: Bot Lover's robot 13 x 14 (was 11 x 11, now with ears, eyes and teeth), Long Distance's envelope 15 x 13 with the heart as the seal at the flap's tip (was 11 x 10), Tutoring's cap 15 x 10 as a flat board over its band with the tassel hanging off the corner (was 11 x 9), Face to Face's pawn 11 x 12 (was 8 x 9). Drawn at 30 px on the cards (was 26).
- **Firmware: `diag [square]`**, wiring checks without a meter: how fast each chip select comes back up after being held low (an open solder joint stays low), the expander's real pin levels for all 16 decoder codes, one reader's identity register in all four SPI modes at 1 MHz and 100 kHz before and after a reset, and the same read with MISO pulled up. On Tile 1 it shows that the ESP32, its chip select, the expander, the reset line and the bus buffer all work, and that the readers never drive MISO: see the firmware README.

## v1.7.4 (2026-12-23)

The user's bug: "when its whites turn and you grab a black piece, the black piece disappears"; and "Can you have an automated regression check for the web app every time you make an update?"

- **A piece picked up to be captured stays on screen.** On White's turn, tapping a black piece that White can take lifts it off the board (the real board's capture-first way: take the victim off, then move your piece onto its square). The screen drew it as gone. It is now drawn lifted and faded on its square, its square glows orange, and the prompt says "You picked up Black's pawn from d5. To take it, move your piece onto d5 (orange). Or tap d5 to put it back."
- **UI regression tests** (`tests/ui.test.js`, page `tests/ui.html`): the built `dist/chessboard.html` runs in a frame and is clicked like a person, on the board's squares and the buttons. After every click the screen is checked against the game (every piece drawn once on its square, none extra, the board equal to the game), with any error in the app failing the run. Nine tests: open and skip the setup, every tab, the version label; a black piece tapped on White's turn; this bug; lifting, targets and an illegal drop; 400 seeded random taps; Bot Lover; the whole demo setup with the Wi-Fi eye button; the voice picker; the fade-in after the light check. With the old behaviour put back, the bug test and the random-tap test both fail at the tap.
- **`python tests/browser.py`** runs those and the unit tests in headless Chrome (or Edge) with a throwaway profile; **CI runs it on every push**, after the Node tests.

## v1.7.3 (2026-12-23)

From the user, after the setup's light check: "make sure after the sweep, the lights emerge from nothing to dim to bright then into the breathing motion rather than from nothing to bright immediately"; and "include an option to see the wifi password like the normal eye thing".

- **Lights fade in after a light show** (the light check, the power-on ripple, and `led game` after `led off`/`fill`/`walk`): the board scales its frame up from dark over 1 s (`ledfx_fade`, an S-curve) and restarts the lights' clock, so a breathing square starts at its dimmest and swells into its breathing. The app's board does the same, and its breathing now starts at its dimmest too.
- **Eye button on password fields**: the setup's Wi-Fi password, the Board tab's and the Claude API key; tap to show what you typed, tap again to hide it (`CB.UI.secret`, 8-bit eye and slashed eye).

## v1.7.2 (2026-12-23)

The user's "Boot sweep did nothing, only the power-on ripple turned the LEDs on": the page was still v1.7.0. It had stayed open while the board was flashed with v1.7.1, and v1.7.0's button sent `led walk` (one LED every 0.7 s, mostly on the missing tiles).

- **The app reloads itself after the board is updated**: `/api/state` now says which app version the board carries (`app`, from `main/web/app_version.h`, written by `build.py`) and a build id (`build`, the first 8 digits of the firmware's SHA-256). A page served by the board that finds a newer app there reloads once. The Board tab shows both.
- **The firmware label stays current**: `build.ps1` re-runs CMake's configure step when `git describe` has moved, so the version and build time on the Board tab change with every release (both still said v1.7.0 16:37 after the v1.7.1 flash).
- **`led walk` skips missing tiles**, so it no longer looks dead with one tile in.
- Console shortcuts: `led sweep` and `led ripple`.

## v1.7.1 (2026-12-23)

From the user's first run of setup on Tile 1:

- **Light check as fast as the app**: the board's "Check the lights" was `led walk`, one LED every 0.7 s (3 minutes for a tile) that never stopped. New `ledfx_sweep()`: a white band over every square, a1-h1, h2-a2 ..., 20 squares a second, 3.6 s, then the game's lights come back. The app sends `led sweep` and draws the same band (`CB.Sweep` in `light-shows.js`, was `ripple.js`). `led walk` stays as the LED map check.
- **Set-up lights on an empty board**: the firmware kept an empty board dark on purpose, and the endless walk covered the rest, so "Set up the pieces" showed nothing. Now every square still waiting for its piece glows from the start (32 squares on an empty board, ~160 mA on a tile at the default brightness), and the step sends `led game` first.
- **Louder speaker**: speech peaks were held to 0.46 of full scale (tones too), about 5 mW of speech at volume 50 on a 0.7 W speaker. Speech may now peak at 0.9 (just under the amp's 5 V rail), tones at 0.62 (0.61 W as a sine); the voice pack is high-passed at 300 Hz (was 140; a 13 mm speaker plays no bass) and levelled to about -12 dBFS RMS behind a soft limiter (was ~-14.5); samples are clamped, and new boards start at volume 80 (was 50). At volume 100 speech averages about 0.2 W: roughly 25 times the power it had at volume 50, which sounds about 2.5 to 3 times as loud.
- **Voices**: tapping a voice plays it, and its play button picks it too; on a board with the voice pack the board switches to that voice and says the line.
- Tests: firmware sweep and empty-board setup lights; app sweep (86 web tests).

## v1.7.0 (2026-12-23)

The power-on ripple (the user: "an LED Power On sequence to help verify the USB cable is inserted properly ... a ripple of red LEDs emerging from the USB port outwards"):

- **Firmware**: `ledfx_ripple()` in `components/core/ledfx.c` plays three red rings out from J2's mouth (A1-D4's west edge, 207.8 mm up from the south edge) at 0.3 m/s, a sharp front and a softer tail, a little dimmer far away; the last ring leaves h8 after 2.4 s. It starts when the board task starts at power-on, goes over whatever the LEDs show, then hands them back. `led ripple` replays it (console and `/api/cmd`). A shaky plug shows as a ripple that stops short or keeps starting over.
- Host test: red only, nearer LEDs always light first, every LED lights, dark at the end, at most 39 LEDs over a quarter brightness at once, 114 mA per tile at the default brightness (193 mA at full), so the 250 mA budget never dims it.
- **App**: `ripple.js` has the same numbers; the on-screen board plays it when the demo board "powers on", in setup's "Connect your device" step (with what to do if it stops short), as the first tutorial step, and under Board → Lights ("Power-on ripple", which also plays it on a real board).
- Tests: 85 web (the ripple's geometry, order, darkness at the end, one point checked against the firmware).

## v1.6.0 (2026-12-23)

Natural voices, in the app and on the board (the user: "try all"):

- **Natural voices in the app** (Settings → Natural voices): Kokoro-82M (Apache 2.0) runs in the browser through `kokoro-js@1.2.1` (jsDelivr) and the model from Hugging Face, downloaded on demand and then cached. With WebGPU the full-precision model (326 MB) makes a line about 3x faster than it plays (measured on an Intel laptop: 3.4 s of speech in 1.1 s); without a GPU the 8-bit model (92 MB) runs on the CPU, about 2x slower than real time. Half precision gave NaN audio on WebGPU, so it isn't used. Long lines are rendered a sentence ahead of playback. The desktop app's browser refuses one cache entry over ~300 MB, so big model files are cached in parts (`chunkedCaches()` in `speech.js`). Each personality has its own Kokoro voice (`voice.kokoro` in `personas.js`). Audio unlocks on the first tap, so the bot's later lines still play. Any failure falls back to the browser's voices.
- **The board's voice**: `webapp/tools/voice-pack.html` renders, in each personality's voice, the board's words (pieces, every square, "Knight to", "e pawn takes", castles, check, mate...) and every line with no blanks to fill: 1,780 clips. `firmware/chessboard/tools/voice/` saves and packs them (trimmed, high-passed, levelled, IMA ADPCM at 16 kHz). The firmware (`voice.c`, `voicepack.c`) matches text to clips: each sentence must be one of the voice's lines or a run of its words, otherwise the board stays silent and the app speaks. `POST /api/say`, `POST /api/voice`, console `voice` / `say`. With no app polling, the board announces moves and the game start itself.
- **The app routes speech to the board** when it has a voice pack (Settings → Who speaks: the board / this device), and can upload a new pack (Board tab).
- **Partition table**: app slots 4 MB to 2 MB, voice storage 8 MB to 11.9 MB at 0x420000, so all 11 voices fit at 16 kHz. Needs one USB flash.
- Tests: 84 web (natural-voice settings, sentence split, the board speaker link), 4 new host test groups in the firmware (text matching, move wording against the app's, ADPCM against the packer's, the pack reader).

## v1.5.0 (2026-12-22)

From the user's notes on v1.4:

- **No emoji anywhere.** `pixel.js` draws every icon and the pieces as 8-bit sprites (rows of characters, rendered as crisp SVG in the text colour): modes, personalities, lock and Wi-Fi bars, hearts, stars, streak, XP, lesson badges, Long Distance reactions (sent as ids now; an older app's emoji are still understood). The default piece set is "8-bit": flat white with a black outline, or the reverse. A build test fails if an emoji gets back in.
- **Board outline from the PCB edge cuts**: 10 mm chamfers on the outer corners, the 7 border notches, the 16 silver M4 pads, labels on the 9.5 mm row, the tile joins, and the slit dashes on every square. It turns with the board.
- **Setup**: "Connect your device" with "1 · QR code" (no background: modules in the text colour, white on black here). The board's network is one plain name, **CHESSBOARD** (firmware too: `NET_AP_NAME`; two unconfigured boards in one room look like one network, so set them up one at a time). The tile step reads `/api/state` every 1.5 s, draws the four tiles from the edge cuts and flashes a missing one red with the fix (unplug USB, reseat, plug in); the demo can fake a missing tile. The pieces step on a real board follows the readers and runs `learn`. The lights and pieces steps no longer dim or block the board.
- **Tutorial** ("How the board works"): offered as a tutorial on the board itself; "I'll figure it out" skips it. The lights text is the user's wording. A completed step shows "Next step" (no more auto-advance); the check step accepts any legal escape; the box sits beside the board on wide screens. On a real board each position is set up by the player from a checklist, and the board's moves come back through **`mirror.js`** (polls `/api/state`, turns a changed position into the legal move, mirrors the lifted piece and red flashes, sends set-ups to the board as `fen`).
- **Bot Lover sides**: the colour must be picked before Start (Random says what it landed on); every personality has rival lines, so the bot cheers for its own colour and needles the player's; Claude is told the same.
- **Voices**: `chooseVoice` ranks the browser's voices (neural/"Online (Natural)", Premium/Enhanced and Google voices first, novelty voices last) and matches each personality's wish (gender, accent); pitch and speed are kept gentle because big shifts sound robotic. Settings says when the browser only has basic voices.
- Hidden extras for players to find (listed only in `SECRETS.md`, never in the app).
- Scrollbars hidden everywhere.
- Tests: sprites, secrets, mirror, voice choice, QR background, the no-emoji build check (82 in all).

## v1.4.0 (2026-12-22)

Board side (firmware, built and host-tested; not yet run on the board, whose USB-C is being reflowed):

- **The board serves the app** at `/` on both networks. `build.py` now also writes a gzipped copy (69 KB) into `firmware/chessboard/main/web/app.html.gz`, which the firmware embeds; `--check` (CI) fails if either copy is stale. The first dashboard moved to `/dash`.
- **`GET /api/wifi/scan`**: networks in reach, strongest first, one per name, hidden networks and other boards left out, as `[{ssid, rssi, auth}]` (what the setup's network list already asks for). A board still trying to join a network pauses that while it scans.
- **Captive portal**: on the board's own network a small DNS answers every name with 192.168.4.1 and unknown paths redirect to the app, so a phone that joins `ChessBoard-XXXX` shows the app as its "sign in to network" page. The DNS reply builder is in the host tests (11 new checks, 372 in all).
- Rebuild and flash (or `ota.ps1`) the firmware after each app version so the board serves the latest app.

## v1.3.1 (2026-12-22)

- A copy hosted as a Claude artifact (a sandboxed page that blocks calls to other sites) now says it is a demo: Settings → Claude shows a notice, and a failed Claude call says the hosted copy can't reach the Claude API instead of "no internet connection".
- `claude:search` meta tag describing the page.
- The setup and dialog cards no longer show scrollbars when their content rounds one pixel over (seen in the artifact view on Windows).

## v1.3.0 (2026-12-22)

- **Bot Lover against Claude.** Claude Sonnet 5.5 by default (Opus 5.5 and Haiku 5.5 in Settings). The built-in engine lists up to six candidate moves with scores and its own pick at the chosen strength; Claude chooses one and writes a short spoken line in the game's commentary voice (Full Bongcloud swears inside `[bleep:…]`, so the bleep setting still works). The board lights the move in cyan and says it.
- Each move is one stateless request through the official SDK (`@anthropic-ai/sdk` 1.25.0, loaded from jsDelivr the first time Claude plays): JSON output with a schema, low effort (medium at the top two strengths), and the server-side refusal fallback on Sonnet and Opus.
- Anything that goes wrong (no key, no internet, a 401, a refusal, an illegal move) falls back to the engine's move with one notice, so the game never stalls.
- **Tutoring with Claude:** "💬 Ask Claude" during a puzzle gives a leading hint without naming the move (counts as a hint), and "💬 Why it works" after solving explains the mate. Claude gets the engine's proven mating line, so it explains rather than calculates.
- **Settings → Claude:** paste your own API key (stays in this browser, sent only to the Claude API), pick the model, "Check key" (lists models, free), "Forget key".
- Tests use a fake client (nothing billed): request shape, fallbacks per model, voices, reply parsing, every fallback path, the coach.

## v1.2.0 (2026-12-22)

- **Tutoring**, built like Duolingo's chess course: a path of 11 lessons in 3 units (first mates, famous patterns, mate in two), 4–5 puzzles each, 49 in all. A lesson opens when the one before it has a star.
- Every puzzle starts with the lights guiding the set-up: the squares to fill glow, the pieces to take off pulse red.
- Any move that keeps the forced mate going counts, checked by the engine's mate prover (no single fixed answer). In mate-in-two the defence answers with the longest resistance, in cyan, and you make its move on the board.
- Hints in two steps (the piece, then the move); after three misses the coach shows the answer and the puzzle goes to the review list.
- Hearts (a wrong move costs one; one comes back every 20 minutes), XP, 1–3 stars per lesson, a daily streak; review puzzles cost no hearts and give one back when solved first try.
- **Your own position**: set up anything; the coach looks for a mate in up to three and walks you through it, or you play it out against the bot.
- Endgame puzzles were found by a seeded search with the engine (exact mate depth); the patterns are the classics (smothered, Arabian, Boden's, Philidor, Morphy's Opera Game), some with colours swapped so you play Black.
- Tests: every puzzle is a legal position with a forced mate of exactly its depth; judging, hearts, stars, XP, the streak and the path.

## v1.1.0 (2026-12-22)

- **Long Distance Relationship.** Invite a friend with a code like `ROOK-4821` (or a link and a QR), or join with one.
- The friend's moves light up pink on your board and the speaker calls them out; you make them on the board, and your moves go back.
- Two ways to try it now: a **pretend friend** (the engine, at a human pace) or a **second tab** on the same device. Lichess, for a friend anywhere, comes next.
- Nudges (the friend's board chimes and ripples pink) and emoji reactions that ripple across the lights.
- Reminders when it is your move (off, 1 min for demos, 15 min, 1 h, 4 h, daily) with quiet hours that keep it to the lights.
- Games survive a reload or a sleeping phone: the session protocol resyncs the move lists, and a friend's move you had not played yet stays pending.
- With a real board connected, the opponent's move is sent to its LEDs (`hint <move>`).
- Tests for the session protocol (join, both directions, duplicates, gaps, resume after a reload), the pretend friend, reminders and ripples.

## v1.0.1 (2026-12-22)

- Tests run in Node on CI as they do in the browser (the build tests read the files through Node, not fetch).
- A new test compiles every script in the built page, so a syntax error in a UI module fails CI.

## v1.0.0 (2026-12-22)

- First version: the board drawn like the real PCB, with 4 LEDs glowing round every square (brightness flows round the ring).
- Setup: assemble, power, connect by the Wi-Fi sticker QR, home Wi-Fi, names, set up the pieces with the lights.
- A two-minute tour of the lights and the game modes, skippable, replayable from Settings.
- Bot Lover with the built-in engine (8 strengths): it tells you its move with cyan lights and a voice.
- Face to Face for two players on one board.
- Commentary personalities: Library, Zen Garden, Grandma's Porch, Play-by-Play, Park Hustler, and one hidden.
- Board tab: hardware status, console, lights test, Wi-Fi and firmware update for a real board.
- Tests (rules, engine, voice, personalities, QR, table, build) run by CI on every push, with the firmware's host tests.
