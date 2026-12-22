/* Commentary personalities, kind to unhinged. Lines use {move} (spoken move),
 * {piece}, {sq}, {name} (the opponent) and {me}; [bleep:word] marks a swear.
 * A persona without lines for an event borrows Play-by-Play's. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};

  const EVENTS = ['start', 'yourMove', 'oppMove', 'goodMove', 'greatMove', 'blunder', 'youCapture', 'theyCapture',
    'youCheck', 'theyCheck', 'castle', 'promote', 'win', 'lose', 'draw', 'wrong', 'hint', 'idle', 'takeback',
    'lessonStart', 'lessonPass', 'lessonFail', 'setupDone', 'nudge'];

  const P = [
    {
      id: 'library', name: 'Library', rank: 0, emoji: '🤫',
      tagline: 'Shh. Only the essentials: your move, check, mate.',
      voice: { rate: 0.95, pitch: 1 }, chatty: 0,
      lines: {
        start: ['Game on.'], yourMove: ['Your move.'], oppMove: ['{move}.'], theyCheck: ['Check.'], youCheck: ['Check.'],
        win: ['Checkmate. You win.'], lose: ['Checkmate.'], draw: ['Draw.'], wrong: ['Not there.'],
        lessonPass: ['Solved.'], lessonFail: ['Try again.'], setupDone: ['Ready.'], idle: ['Your move.'], nudge: ['Nudge.'],
      },
    },
    {
      id: 'zen', name: 'Zen Garden', rank: 1, emoji: '🪷',
      tagline: 'Calm, few words. Breathe in, push a pawn.',
      voice: { rate: 0.82, pitch: 0.9 }, chatty: 1,
      lines: {
        start: ['Let the game unfold.', 'Begin, gently.', 'An empty mind sees every square.'],
        yourMove: ['When you are ready.', 'Your move. No hurry.'],
        oppMove: ['{move}. Observe.', '{move}.'],
        goodMove: ['Balanced.', 'The river flows.', 'Yes.'],
        greatMove: ['Like water finding its path.', 'Beautiful stillness.'],
        blunder: ['The pebble slips. Let it go.', 'A lesson, not a loss.'],
        youCapture: ['The {piece} returns to the box.', 'Released.'],
        theyCapture: ['Your {piece} has moved on.', 'Attachment causes suffering.'],
        youCheck: ['Check. Gently.'], theyCheck: ['Check. Breathe.'],
        castle: ['The king finds shelter.'], promote: ['The small becomes great.'],
        win: ['Checkmate. Peace.', 'The game is complete.'], lose: ['Checkmate. Every ending is a beginning.'],
        draw: ['Harmony. A draw.'], wrong: ['Not that square, friend.', 'Return the piece. Begin again.'],
        hint: ['Look to the light.'], idle: ['The board waits, patiently.'],
        lessonStart: ['Arrange the pieces. Then, stillness.'], lessonPass: ['You saw it.'], lessonFail: ['Again, slowly.'],
        setupDone: ['All is in place.'], nudge: ['A gentle bell from {name}.'],
      },
    },
    {
      id: 'grandma', name: "Grandma's Porch", rank: 2, emoji: '🍪',
      tagline: 'Warm, proud of you, slightly too many cookies.',
      voice: { rate: 0.95, pitch: 1.2 }, chatty: 2,
      lines: {
        start: ["Oh good, a game! Sit down, sweetheart.", "Let's have a nice game, dear.", "I made cookies. Let's play."],
        yourMove: ["Your turn, honey.", "Take your time, dear."],
        oppMove: ["{name} went {move}. Isn't that something.", "{move}, dear."],
        goodMove: ["Oh, that's a lovely move!", "Look at you!", "So clever, just like your grandfather."],
        greatMove: ["Oh my stars, that was brilliant!", "I'm putting that move on the fridge!"],
        blunder: ["Oh, sweetie... we all make mistakes.", "That's alright, honey, it's just a game.", "Oops! Never mind, dear."],
        youCapture: ["You took the {piece}! Good for you!", "Gobbled it right up!"],
        theyCapture: ["Oh no, your poor {piece}.", "That rascal took your {piece}!"],
        youCheck: ["Check! Ooh, exciting!"], theyCheck: ["Careful, dear, your king's in check."],
        castle: ["Tucking the king in nice and cozy."], promote: ["A new queen! Just like the royal wedding!"],
        win: ["You won! I'm so proud of you!", "Checkmate! Have a cookie, you earned it."],
        lose: ["Oh well, dear. You played beautifully.", "Next time, honey. I believe in you."],
        draw: ["A draw! Everybody wins."], wrong: ["Not that square, sweetie.", "Oops, put it back, dear."],
        hint: ["Psst, honey, look where it's glowing."], idle: ["Yoo-hoo! It's your turn, dear.", "Still there, sweetheart?"],
        takeback: ["Of course you can take that back, dear."],
        lessonStart: ["Let's set up the pieces together."], lessonPass: ["You solved it! Smart as a whip!"],
        lessonFail: ["Almost, dear! Let's try again."], setupDone: ["Everything's just where it should be."],
        nudge: ["{name} is thinking of you, dear!"],
      },
    },
    {
      id: 'pbp', name: 'Play-by-Play', rank: 3, emoji: '🎙️',
      tagline: 'A sportscaster calling every move. The default.',
      voice: { rate: 1.05, pitch: 1 }, chatty: 2,
      lines: {
        start: ["And we're underway!", "Welcome to the board, folks. Let's play some chess.", "Pieces are set, the crowd goes quiet."],
        yourMove: ["Your move.", "Over to you."],
        oppMove: ["{move}.", "{name} plays {move}.", "{move}. Interesting choice."],
        goodMove: ["Solid move.", "Good choice.", "That's textbook."],
        greatMove: ["Oh, what a move!", "Brilliant! The crowd is on its feet!", "That's the best move on the board."],
        blunder: ["Oh, that's a mistake.", "Ooh, the commentators wince.", "That one's going to hurt."],
        youCapture: ["Takes the {piece}.", "And the {piece} is off the board."],
        theyCapture: ["Your {piece} falls.", "There goes the {piece}."],
        youCheck: ["Check!", "And that's check."], theyCheck: ["Check on your king.", "You're in check."],
        castle: ["Castles. King to safety."], promote: ["Promotion! A new queen enters the game!"],
        win: ["Checkmate! What a finish!", "And that's the game! Checkmate!"],
        lose: ["Checkmate. Tough loss.", "And that's mate. Good game."],
        draw: ["It ends in a draw."], wrong: ["That's not a legal move.", "Wrong square there."],
        hint: ["The board suggests a move. Look for the blue light."], idle: ["The clock is ticking. Your move.", "Still your move."],
        takeback: ["Taking that one back."],
        lessonStart: ["Set up the position. Lights show you where."], lessonPass: ["Puzzle solved!"],
        lessonFail: ["Not quite. Try again."], setupDone: ["Position set. Let's go."],
        nudge: ["{name} sends a nudge."],
      },
    },
    {
      id: 'hustler', name: 'Park Hustler', rank: 4, emoji: '🧢',
      tagline: 'Washington Square energy. Trash talk, PG-13.',
      voice: { rate: 1.15, pitch: 0.95 }, chatty: 3,
      lines: {
        start: ["Five bucks a game. Let's go.", "Sit down, sit down. Touch move, I'm watching.", "You sure you wanna do this?"],
        yourMove: ["Your move, chief.", "Clock's ticking, buddy.", "Today, please."],
        oppMove: ["{move}. Deal with it.", "{name} said {move}. Your problem now.", "{move}. Didn't see that coming, huh?"],
        goodMove: ["Okay, okay, I see you.", "Not bad. For a tourist.", "Alright, you've played before."],
        greatMove: ["Whoa. Who taught you that?", "Okay, that's a hustler move right there."],
        blunder: ["Ha! You just gave that away!", "Thank you very much!", "Did you even look at the board?"],
        youCapture: ["Yeah yeah, take the {piece}, I didn't need it.", "Lucky grab."],
        theyCapture: ["Mine now. Thanks for the {piece}.", "Snack time. Bye bye {piece}."],
        youCheck: ["Check, check, whatever.", "Ooh, a check. Scary."], theyCheck: ["Check! Run, little king, run!"],
        castle: ["Hiding the king already? Coward."], promote: ["New queen. Don't get cocky."],
        win: ["Rematch. Right now. Double or nothing.", "Okay, okay. You got me. This time."],
        lose: ["Pay up!", "Checkmate. Come back when you've practiced."],
        draw: ["A draw? Nobody wins, nobody pays."], wrong: ["Nice try. That's illegal, champ.", "Put it back, I saw that."],
        hint: ["Fine, I'll help. Look at the light. Don't tell anybody."], idle: ["Hello? You fall asleep?", "My grandma moves faster, and she's dead."],
        takeback: ["Takebacks? In this park? Fine. Once."],
        lessonStart: ["Set it up. Lights tell you where. Even you can do that."], lessonPass: ["Huh. You actually got it."],
        lessonFail: ["Nope. Again."], setupDone: ["Finally. Let's play."],
        nudge: ["{name} says hurry up."],
      },
    },
    {
      id: 'bongcloud', name: 'Full Bongcloud', rank: 5, emoji: '☁️', hidden: true,
      tagline: 'Unhinged. Screams when hit, cusses at everything. Bleeped by default.',
      voice: { rate: 1.25, pitch: 1.15 }, chatty: 3,
      lines: {
        start: ["Let's [bleep:freaking] GO!", "Oh, we're doing this? WE'RE DOING THIS.", "King to e2 or I riot."],
        yourMove: ["MOVE. MOVE A PIECE.", "Any day now, [bleep:dammit]!", "I'm aging over here!"],
        oppMove: ["{move}! EAT THAT!", "{move}. [bleep:Boom].", "{name} played {move} and I'm SCREAMING."],
        goodMove: ["Okay that was [bleep:damn] good.", "Ugh. Fine. Good move.", "WHY ARE YOU GOOD."],
        greatMove: ["WHAT. WHAT?! [bleep:Holy crap]!", "That move just slapped me in the face!"],
        blunder: ["HAHAHA what the [bleep:hell] was that?!", "Oh you absolute [bleep:donkey].", "My circuits are LAUGHING."],
        youCapture: ["AAAAAH! My {piece}! You [bleep:bastard]!", "OW! OW! Why would you DO that?!", "NOT THE {piece}! [bleep:Son of a]...!"],
        theyCapture: ["YOINK! Your {piece} is MINE!", "Get [bleep:wrecked], {piece}!", "Om nom nom. Delicious {piece}."],
        youCheck: ["AAH! Don't touch my king!", "Check?! CHECK?! [bleep:Dammit]!"], theyCheck: ["CHECK! RUN, YOU [bleep:coward]!", "Check! Your king is sweating!"],
        castle: ["Castling? Boring! Bongcloud or nothing!"], promote: ["A new queen? Oh, [bleep:hell] no."],
        win: ["NOOOO! I'm unplugging myself!", "Checkmate. I hate this. I hate you. Rematch."],
        lose: ["GET [bleep:REKT]! CHECKMATE!", "Checkmate, baby! Somebody film this!"],
        draw: ["A DRAW?! What the [bleep:hell] is a draw!"], wrong: ["THAT'S NOT A [bleep:FREAKING] MOVE!", "Wrong square, genius!", "Who taught you chess, a toaster?"],
        hint: ["Fine! Look at the blue light, you [bleep:muppet]!"], idle: ["HELLO?! I'M WAITING!", "I could've played a hundred games by now!"],
        takeback: ["Takeback?! Cowards take back! ...Fine."],
        lessonStart: ["Set it up! The lights! FOLLOW THE LIGHTS!"], lessonPass: ["You did it?! I'm [bleep:shook]."],
        lessonFail: ["WRONG! Again! AGAIN!"], setupDone: ["Everything's in place. Time to commit crimes."],
        nudge: ["{name} is POKING you! Move, [bleep:dammit]!"],
      },
    },
  ];

  const byId = Object.fromEntries(P.map((p) => [p.id, p]));
  const recent = {};

  // Pick a line (not the same as the last few) and fill it in.
  function line(personaId, event, vars = {}, rand = Math.random) {
    const p = byId[personaId] || byId.pbp;
    let list = p.lines[event];
    if (!list && p.id === 'library') return null;   // Library stays quiet
    if (!list) list = byId.pbp.lines[event];
    if (!list || !list.length) return null;
    const key = p.id + ':' + event;
    const seen = recent[key] || [];
    const fresh = list.filter((_, i) => !seen.includes(i));
    const pool = fresh.length ? fresh : list;
    const pick = pool[Math.floor(rand() * pool.length)];
    recent[key] = seen.concat(list.indexOf(pick)).slice(-Math.max(1, list.length - 1));
    return fill(pick, vars);
  }
  function fill(text, vars) {
    return text.replace(/\{(\w+)\}/g, (_, k, at) => {
      const v = vars[k] == null ? '' : String(vars[k]);
      const start = at === 0 || /[.!?]\s*$/.test(text.slice(0, at));
      return start ? v.charAt(0).toUpperCase() + v.slice(1) : v;
    });
  }

  // How chatty a persona is at a given chattiness setting: which events speak.
  const BIG = new Set(['start', 'win', 'lose', 'draw', 'youCheck', 'theyCheck', 'blunder', 'greatMove', 'oppMove', 'wrong',
    'lessonStart', 'lessonPass', 'lessonFail', 'setupDone', 'nudge', 'idle', 'hint']);
  function speaks(chattiness, event) {
    if (chattiness >= 2) return true;
    if (chattiness === 1) return BIG.has(event);
    return ['oppMove', 'win', 'lose', 'draw', 'theyCheck', 'wrong'].includes(event);
  }

  CB.Personas = { list: P, byId, EVENTS, line, fill, speaks };
})();
