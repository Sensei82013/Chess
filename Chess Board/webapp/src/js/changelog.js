/* Shown under "What's new"; keep in step with CHANGELOG.md. Newest first. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  CB.CHANGELOG = [
    ['1.11.1', [
      'The 8-bit queen wears an ordinary crown: a small ring of short points with a ball in the middle.',
    ]],
    ['1.11.0', [
      'The board limits how hard its piece readers are driven, so boards made to charge self-moving pieces stay safe.',
      'The Board tab\u2019s console has a new "limit" command that shows and sets it.',
    ]],
    ['1.10.0', [
      'Settings has a Board speaker section: try any voice, set the volume and shape the sound with the equaliser.',
      'Play moves or a voice\u2019s own lines on the board to hear each change. The board remembers your setting.',
      'It needs the new board firmware and voice pack.',
    ]],
    ['1.9.0', [
      'Tutoring tells you where each piece goes, one at a time: the voice says "Black king to a1", and that square lights up brighter than the rest.',
      'It says it again after 20 seconds if nothing has moved. "Say it again" repeats it right away.',
      'A piece already on the board is moved to its new square, and pieces the puzzle does not use come off first.',
      'Fixed: with a real board the app now follows the pieces you move on it, in lessons, the tutorial and games. Before, it only did so in the first set-up.',
      'You can set up a lesson with only some tiles plugged in: pieces on missing tiles count as placed.',
    ]],
    ['1.8.7', [
      'Every square\'s reader now has its own settings, found and saved by the board. All 16 squares of Tile 1 read their piece every time.',
      'The board starts up more gently: no reader starts at full power any more.',
    ]],
    ['1.8.6', [
      'Your board now answers at http://chessboard.local, even after your router hands it a new address.',
      'Fixed: after a restart one square (d1 on Tile 1) could stop seeing its piece.',
    ]],
    ['1.8.5', [
      'The board now remembers why it last restarted and when it lost your Wi-Fi, so a dropout can be explained afterwards.',
      'While your router is away, the board\'s own CHESSBOARD network stays usable.',
    ]],
    ['1.8.4', [
      'Fixed: a square\'s lights could turn on with nothing on it (a3 on Tile 1). The board now tells a tag\'s answer from noise on every square.',
      'A lifted piece is noticed sooner on squares whose readers are noisy.',
    ]],
    ['1.8.3', [
      'Fixed: d1 on Tile 1 could lose its piece after a while. Its reader now stays at the power where it hears the tag.',
    ]],
    ['1.8.2', [
      'Fixed: some squares (d1 on Tile 1) didn\'t see their piece. Their readers now run at a lower power where they can hear the tag.',
    ]],
    ['1.8.1', [
      'The board\'s readers answer: their chip select now arrives before the clock starts. Pieces can be seen.',
    ]],
    ['1.8.0', [
      'Stockfish now picks the bot\'s moves, the hints and Claude\'s choices. It downloads once (1.9 MB); with no internet the built-in engine plays.',
      'Two new strength levels: Grandmaster and Full Stockfish.',
      'Settings → Chess engine: Stockfish or the built-in engine.',
      'Fixed: the eye button on the Claude API key field sat below the field.',
    ]],
    ['1.7.6', [
      'More wiring checks on the board (diag), and a hold mode for measuring with a meter.',
    ]],
    ['1.7.5', [
      'Bigger, more detailed 8-bit icons for the game modes.',
      'The board can check its own wiring (diag on the Board tab console).',
    ]],
    ['1.7.4', [
      'Fixed: picking up a piece you can capture made it vanish from the screen. It now shows in your hand until you take it or put it back.',
      'Every update is now checked by tests that click through the app like a person.',
    ]],
    ['1.7.3', [
      'After the light check (and the power-on ripple) the lights fade in from dark, then start breathing.',
      'Eye button on the Wi-Fi password and the API key: tap to see what you typed.',
    ]],
    ['1.7.2', [
      'After the board gets new firmware, an open app reloads itself, so its buttons always match the board.',
      'Board tab: shows which app the board carries and a build number.',
      'The LED map check skips tiles that aren\'t there.',
    ]],
    ['1.7.1', [
      'Check the lights: the board sweeps its lights across every square in under 4 seconds, like the app, and then hands them back.',
      'Set up the pieces: every square that needs a piece glows on the board, even when it starts empty.',
      'The board\'s speaker is a lot louder.',
      'Tapping a voice plays it and picks it; its play button does both too.',
    ]],
    ['1.7.0', [
      'Power-on ripple: when the board gets power, red rings ripple out from the USB-C socket across all four tiles. If they stop short or keep starting over, the plug isn\'t fully in.',
      'The board on screen shows the same ripple: at start-up in the demo, while you connect, in the tutorial, and under Board, Lights.',
    ]],
    ['1.6.0', [
      'Natural voices: switch them on in Settings and each personality speaks with its own free, open-source voice (Kokoro), right in your browser. The first time it downloads the voices; after that it works offline.',
      'The board talks: it says the moves ("Knight takes g4, check") and its personality\'s lines on its own speaker, in the same voices. Anything it has no recording for, this device says.',
      'Settings: choose who speaks, the board or this device.',
      'With no phone around, the board calls out the moves by itself.',
    ]],
    ['1.5.0', [
      'No more emoji: every icon and piece is a simple 8-bit drawing, and the pieces are flat and plain.',
      'The board on screen has the real tiles\' outline: chamfered corners, the notches, the silver mounting holes and the slits.',
      'Setup: "Connect your device", and the board\'s network is simply called CHESSBOARD. QR codes have no background.',
      'Setup checks the four tiles by itself: a missing one flashes red, with how to fix it. No checkboxes.',
      'The board stays bright and tappable while you check the lights and set up the pieces.',
      'The tutorial is about how the board works, not chess rules ("I\'ll figure it out" skips it). A finished step shows "Next step"; on a real board you set each position up yourself, with a checklist.',
      'Bot Lover: pick your colour before the game starts. The bot comments from its own side: it cheers its pieces and teases yours.',
      'Voices: the app picks the most natural voice your browser has and matches one to each personality, with gentler pitch and speed.',
      'Long Distance reactions and the Tutoring path use the new drawings too.',
      'No scrollbars anywhere.',
    ]],
    ['1.4.0', [
      'The board serves this app itself: open its address (or join its ChessBoard network) and the app is there, no internet needed.',
      'Joining the board\'s own network opens the app by itself, as a "sign in to network" page.',
      'Setup can now list the Wi-Fi networks the board sees, strongest first, so you pick yours instead of typing it.',
      'The first bring-up dashboard moved to /dash.',
    ]],
    ['1.3.1', [
      'A copy of the app hosted as a Claude artifact says plainly that it is a demo: it can\'t reach the Claude API or a real board from there.',
      'The page describes itself for search.',
      'The setup and dialog cards no longer show stray scrollbars from a 1-pixel rounding overflow.',
    ]],
    ['1.3.0', [
      'Bot Lover can now be played against Claude (Sonnet 5.5 by default; Opus 5.5 or Haiku 5.5 in Settings).',
      'The engine lists candidate moves, Claude picks one at the strength you set and talks in your commentary voice; the board lights and says its move.',
      'If Claude can\'t answer (no key, no internet, an error), the built-in engine moves for it and the game goes on.',
      'Tutoring: "Ask Claude" gives a coaching hint without giving the move away, and "Why it works" explains a mate you solved.',
      'Settings → Claude: paste your own API key (kept in this browser only), pick the model, check the key.',
    ]],
    ['1.2.0', [
      'Tutoring, built like Duolingo: a path of 11 short lessons in 3 units (first mates, famous patterns, mate in two).',
      'Each puzzle starts with the lights guiding the set-up: pieces go on the glowing squares, red ones come off.',
      'Find the mate: any move that keeps the forced mate going counts. In mate-in-two the defence answers in cyan.',
      'Hints in two steps (the piece, then the move); after three misses the coach shows the answer.',
      'Hearts (one back every 20 minutes), XP, stars per lesson, a daily streak, and a review of missed puzzles.',
      'Your own position: set up anything and the coach looks for a mate in up to three, or you play it out against the bot.',
    ]],
    ['1.1.0', [
      'Long Distance Relationship: invite a friend with a code like ROOK-4821 (or a link and QR), or join with one.',
      'Their moves light up pink on your board and the speaker calls them out; you make them, and yours go back.',
      'Try it now with a pretend friend (the engine at a human pace) or a second tab. Lichess, for friends anywhere, is next.',
      'Nudge your friend (their board chimes and ripples pink) and send emoji that ripple across their lights.',
      'Reminders when it is your move, from every minute to daily, with quiet hours that keep it to the lights.',
      'A game survives a reload or a sleeping phone; a move your friend made that you had not played yet stays lit.',
      'With a real board connected, the opponent’s move shows on its LEDs.',
    ]],
    ['1.0.1', [
      'Tests run in Node on CI as they do in the browser; a new test compiles every script in the built page.',
    ]],
    ['1.0.0', [
      'First version: the board drawn like the real PCB, with 4 LEDs glowing round every square.',
      'Setup: assemble, power, connect by the Wi-Fi sticker QR, home Wi-Fi, names, set up the pieces with the lights.',
      'A two-minute tour of the lights and the game modes, skippable, replayable from Settings.',
      'Bot Lover with the built-in engine (8 strengths): it tells you its move with cyan lights and a voice.',
      'Face to Face for two players on one board.',
      'Commentary personalities: Library, Zen Garden, Grandma’s Porch, Play-by-Play, Park Hustler.',
      'Board tab: hardware status, console, lights test, Wi-Fi and firmware update for a real board.',
    ]],
  ];
})();
