# Changelog

Every push to main is a version. The app shows the same list under "What's new".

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
