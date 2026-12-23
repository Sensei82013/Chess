(function () {
  const { test, eq, ok } = CB.T, X = CB.Secrets, C = CB.Chess;
  const fresh = () => { CB.Store.data.secrets = {}; CB.Store.s.bongUnlocked = false; };
  const play = (sans, fen) => {
    const g = new C.Game(fen);
    for (const s of sans) {
      const e = g.play(s); if (!e) throw new Error('bad move ' + s);
      for (const id of X.afterMove(g, e, 'user', 'face')) X.unlock(id);
    }
    return g;
  };
  test('nine secrets, each with an icon and a kind', () => {
    eq(X.LIST.length, 9);
    for (const x of X.LIST) ok(CB.Pix.S[x.icon] && X.KIND[x.kind], x.id);
  });
  test('the Bongcloud unlocks Full Bongcloud, once', () => {
    fresh();
    let n = 0;
    const app = { onSecret: () => n++ };
    ok(!X.has('bongcloud'));
    ok(X.unlock('bongcloud', app) && !X.unlock('bongcloud', app));
    eq(n, 1); ok(CB.Store.s.bongUnlocked);
    fresh();
    play(['e4', 'e5', 'Ke2']);
    ok(X.has('bongcloud'), 'played 1.e4 e5 2.Ke2');
  });
  test('en passant, an underpromotion to a knight and a stampede are noticed', () => {
    fresh();
    play(['e4', 'a6', 'e5', 'd5', 'exd6']);
    ok(X.has('holyhell'), 'en passant');
    fresh();
    play(['a8=N'], '7k/P7/8/8/8/8/8/K7 w - - 0 1');
    ok(X.has('stable'), 'promoted to a knight');
    fresh();
    play(['Nd4', 'Kg8', 'Ne4'], '7k/8/8/3NN3/8/2N2N2/8/K7 w - - 0 1');
    ok(X.has('stampede'), 'knights on the four centre squares');
  });
  test('game ends: a fast mate, a stalemate, a late night, beating level 8', () => {
    fresh();
    const g = play(['f3', 'e5', 'g4', 'Qh4#']);
    const end = (game, o) => { for (const id of X.afterGame(game, o)) X.unlock(id); };
    end(g, { mode: 'face', userWon: true, level: 3, now: new Date(2026, 11, 22, 14) });
    ok(X.has('speedrun'), "fool's mate is 2 moves");
    ok(!X.has('nightowl'));
    end(g, { mode: 'face', now: new Date(2026, 11, 22, 2, 30) });
    ok(X.has('nightowl'));
    fresh();
    const s = new C.Game('7k/5Q2/6K1/8/8/8/8/8 w - - 0 1');
    s.play('Qf6');
    end(s, { mode: 'face', now: new Date(2026, 11, 22, 12) });
    ok(!X.has('ghost'), 'Qf6 is not stalemate');
    fresh();
    const s2 = new C.Game('7k/8/5QK1/8/8/8/8/8 w - - 0 1');
    s2.play('Qf7');
    end(s2, { mode: 'face', now: new Date(2026, 11, 22, 12) });
    ok(X.has('ghost'), 'stalemate');
    fresh();
    end(g, { mode: 'bot', userWon: true, level: 8, now: new Date(2026, 11, 22, 12) });
    ok(X.has('rainbow'));
  });
  test('unlock all and lock all (the workshop)', () => {
    X.unlockAll(); eq(X.found().length, 9);
    X.lockAll(); eq(X.found().length, 0);
  });
})();
