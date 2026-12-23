# Secrets (for the designers only)

Hidden unlockables, like the characters and karts of a racing game. **Nothing in the app
hints at them**: locked ones aren't listed anywhere (the Settings collection shows only a
count and "???" tiles), so players learn about them by word of mouth or by stumbling on
them. Keep it that way: no tooltips, no "locked" voices in the pickers, no tutorial line.

When one is found, the app shows "Secret found: <name>" and, for a voice, says one line in
it. Found secrets are kept in the browser (`Store.data.secrets`). Code: `src/js/secrets.js`
(triggers), `src/js/personas.js` (the voices), `app.js` (`onSecret`, the light shows).

Note: this repository is public, so anyone reading the source can find these. That's fine
for a gift; it would only matter if they were ever meant to be truly secret.

| Secret | Kind | How to unlock |
|---|---|---|
| **Full Bongcloud** | commentary voice (unhinged, cusses, bleeped unless Bleep is off) | Play the Bongcloud: 1.e4 e5 2.Ke2 as White, or 1.e4 e5 2.(any) Ke7 as Black |
| **Holy Hell** | voice (meme commentator) | Capture en passant (your own move, or either side face to face) |
| **Speedrunner** | voice (counts splits and world records) | Deliver checkmate in 4 or fewer of the winner's moves (Scholar's mate counts, so does being fool's-mated face to face) |
| **Stable Hand** | voice (horse-obsessed) | Promote a pawn to a knight |
| **Opera Box** | voice (posh 1858 opera-goer) | Solve one of the Opera Game puzzles in Tutoring, unit 3, "Sacrifice first" |
| **Night Owl** | voice (sleepy, whispers) | Finish a game between midnight and 4 am |
| **Ghost pieces** | piece set (see-through) | Reach a stalemate |
| **Stampede** | win light show (knights gallop round the board) | Have knights on d4, e4, d5 and e5 at the same time (any colours) |
| **Rainbow Run** | win light show (a rainbow runs round the edge) | Beat the bot at level 8 or higher |

Once found: voices appear under Commentary; Ghost under Settings, Board, Pieces on screen;
light shows under Settings, Board, "When you win, the lights".

**Workshop (testing):** tap the version label in Settings 7 times for a menu that unlocks
or locks everything. Also undocumented in the app.

Ideas for more (not built): a voice for castling queenside three games running, a
"Stockfish's evil twin" voice for beating level 8 without an undo, a board-only easter egg
(lift both kings at once: the LEDs do something silly).
