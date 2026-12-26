# Chess Board web app

The app for the chess board: setup (Wi-Fi), a tour, the game modes and the
commentary personalities. It builds into **one HTML file**,
`dist/chessboard.html`, which the board serves from its own Wi-Fi and which also
opens straight from disk. With no board around it runs a **demo board**:
tap a piece to lift it, tap a square to put it down, as the NFC readers would see it.

Open `dist/chessboard.html` in a browser to play. Add `?demo` to skip the setup,
or `?board=http://192.168.1.37` to talk to a board on your network.

## Layout

| Path | What |
|---|---|
| `src/index.html`, `src/app.css` | the page and its style (black and white, Roboto Mono) |
| `src/js/chess.js` | rules: moves, SAN, FEN, mate, draws, PGN |
| `src/js/engine.js` | the offline bot: alpha-beta, 8 strengths, forced-mate search |
| `src/js/table.js` | the physical board and the game it should match: lifts, placements, captures, the opponent's pending move, what the LEDs show |
| `src/js/board-view.js` | the board drawn like the PCB, with the 4 LEDs per square |
| `src/js/personas.js` | commentary personalities and their lines |
| `src/js/speech.js` | "Knight to g4", the board speaker's word list, the phone's voice and bleeps |
| `src/js/speaker.js` | Settings, Board speaker: try a voice, set the board's volume and equaliser |
| `src/js/onboarding.js`, `tour.js` | first-run setup and the tour |
| `src/js/link.js` | the real board's HTTP API, or the demo board |
| `src/js/qr.js` | QR codes (Wi-Fi join sticker, links) |
| `tests/` | tests: `node tests/run.js --full`, or open `tests/index.html` in a browser |

## Working on it

1. Edit `src/`, bump `VERSION` (every push is a version) and add it to
   `CHANGELOG.md` and `src/js/changelog.js`.
2. `python build.py` (CI runs `build.py --check`, so commit `dist/` too).
3. Run the tests: open `tests/index.html?full` (no Node on this PC) or
   `node tests/run.js --full`. CI runs them on every push.
4. Branch `webapp-vX.Y.Z`, pull request, merge to main once the tests pass, tag
   `webapp-vX.Y.Z`.

A local server for the preview: `python -m http.server 8790 --directory "Chess Board/webapp"`
(the `webapp` entry in `.claude/launch.json`).
