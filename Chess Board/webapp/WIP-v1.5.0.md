# v1.5.0 work in progress (delete before merging)

Branch `webapp/v1.5.0`, from main at 7e6bb5d. The user's notes of 2026-12-22, in order:

Done so far (written, NOT yet run or tested: open tests/index.html?full and the app, fix errors first)
- `src/js/pixel.js`: 8-bit sprites (icons + pieces K Q R B N P with 'o' outline), `CB.Pix.svg/icon/piece/bars`.
  Checked visually with `_pixcheck.html` (scratch, delete).
- `src/js/secrets.js`: unlockables registry + triggers (afterMove, afterGame, afterPuzzle), unlockAll/lockAll.
- items 1, 2, 3, 4, 5, 6, 7 below, the store/link/qr/index.html parts of 9-10, and app.css. The tutor
  still has to call `CB.Secrets.afterPuzzle(puzzle)` when a puzzle is solved (Opera Box).
- Still emoji in: ldr-core.js, ldr.js, lessons.js, tutor.js (item 8), tests not updated (item 13).

To do
1. personas.js: `emoji` -> `icon` (library book, zen stones, grandma cookie, pbp mic, hustler hat,
   bongcloud cloud); rival events for Bot Lover (rStart rMove rTake rLost rCheck rInCheck rBlunder rGreat
   rWin rLose rDraw rIdle rHint rTakeback, vars {side} = bot colour, {you}, {me}); new secret personas
   holyhell, speedrun, stable, opera, nightowl (`secret: '<id>'`, never listed until found, no hints).
2. app.js: MODES icons; personaPicker hides locked secrets; bot setup needs a colour pick (no default,
   Start disabled until picked; Random shows the colour); say() maps events to rival ones in bot mode;
   opponent move line = move words + rTake/rCheck/rMove or Claude's comment; onSecret toast; Settings
   Collection (found x of 9, ??? tiles, no hints); win light show select; version tapped 7x = Workshop
   (unlock all / lock all); pieceSet 'pixel' default ('glyph' -> 'pixel'), 'ghost' when found; text-only
   buttons; conn dot via CSS.
3. claude.js system prompt: speak for your own side, tease the player.
4. onboarding.js: order welcome, connect ("Connect your device", "1 · QR code", CHESSBOARD, plug-in text),
   tiles (no checkboxes; live from /api/state tiles, missing ones flash red, fix = unplug USB, reseat, plug
   in; demo toggle to fake a missing tile), lights ("Check the lights", keep "I saw the lights"), home
   Wi-Fi (pixel lock and bars), names, pieces (real: occupancy then `learn`), done (QR no background;
   "Show me how the board works" / "I'll figure it out"). Tile diagram from the edge cuts.
5. tour.js: offer text says it's about the board, not chess rules; fix duplicated lights text ->
   "Each square has LEDs hidden under the board, shining through the slits. Brightness flows around the
   ring; the faster it spins, the more it wants your attention."; on completion show "Next step" (no
   auto-advance); check step accepts any legal escape; on a real board each position is set up by the
   user (diff list + LEDs, `fen` command), moves followed from the board (mirror.js).
6. mirror.js (new): poll /api/state ~400 ms on a real board; fen diff -> legal move -> table; lifted ->
   held; wrong mask -> 'wrong'; setup matching from sq[].p.
7. board-view.js: outline = edge cuts (chamfer 10, 7 notches 44 x 5.3 at N 124/324, E 124/324,
   S 124/324, W 124; rotate 180 when flipped), 16 holes (9 mm silver pad, 4.5 hole) at 74/174/274/374,
   9.5 mm in; labels centred on 9.5 mm; seams at 224; static slit dashes; pieces 'pixel'/'ghost'/
   'components'.
8. ldr-core.js / ldr.js: reactions as ids (heart trophy laugh shock fire angry) with pixel icons; accept
   old emoji on receive. lessons.js / tutor.js: icons, pixel hearts/stars/flame/bolt, palette pieces.
9. qr.js: no background, modules in currentColor. app.css: hide all scrollbars, .pix/.ico styles,
   tile check styles, .qr no white box.
10. link.js DemoLink ssid CHESSBOARD + setTilePresent; store.js boardName 'CHESSBOARD', pieceSet 'pixel',
    secrets {}, winShow 'classic'.
11. Firmware net.c: AP "CHESSBOARD" (NET_AP_NAME), scan filter case-insensitive; README; AGENTS.md
    (name, web app notes, hardware check: unplug each tile and see the app flag it).
12. Voices research (web search): open-source TTS for board clips + browser (Piper, Kokoro, ...).
13. SECRETS.md for the user; tests (qr, personas, build manifest, pixel, secrets); VERSION 1.5.0,
    CHANGELOG, changelog.js; build; PR, CI, merge, tag; update the artifact.
