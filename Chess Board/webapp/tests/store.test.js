(function () {
  const { test, eq, ok } = CB.T, Store = CB.Store;
  test('defaults, saving and new keys survive a reload', () => {
    const realKey = Store.key; Store.key = 'chessboard.test';
    Store.reset();
    Store.load();
    eq(Store.s.persona, 'pbp');
    Store.set('persona', 'zen');
    Store.data.progress.lessons.l1 = { stars: 2 };
    Store.save();
    Store.load();
    eq(Store.s.persona, 'zen');
    eq(Store.data.progress.lessons.l1.stars, 2);
    ok('botLevel' in Store.s, 'defaults merged');
    Store.reset();
    Store.key = realKey;
  });
})();
