/* Названия мест на своём языке у каждой страны. Корни, окончания и говорящие слова — те же, что в генераторе «Название места»
   (turntables/gen_place.py): сервер кладёт их в страницу, второго списка нет.
   Язык страны — поле n в lands; у старых карт его нет, тогда язык считается из номера карты и всегда один и тот же. */
(() => {
  const box = document.querySelector('[data-place-names]'),
    D = box && JSON.parse(box.textContent);
  if (!D) return;
  const pick = (a, r) => a[(r() * a.length) | 0];
  const TONGUES = Object.keys(D.tongues),
    LIST = [...Object.entries(D.tongues), ...Object.entries(D.wordy)].map(([k, v]) => [k, v.name]);

  /* ---------- одно название ---------- */
  const agree = (adj, type, g) => (g === 'm' ? adj : adj.slice(0, -2) + D.ends[type][g]);
  function gender(t, slavic) {
    const e = t.at(-1).toLowerCase();
    return 'ая'.includes(e) ? 'f' : !slavic ? 'm' : 'ое'.includes(e) ? 'n' : 'иы'.includes(e) ? 'p' : 'm';
  }
  function tongue(style, kind, r) {
    const t = D.tongues[style];
    let p, root;
    for (let g = 0; g < 30; g++) {
      p = pick(t[kind], r);
      root = pick(p[0] === '~' ? t.short : t.roots, r);
      if (!p.toLowerCase().includes(root.toLowerCase().slice(0, 3))) break; // «Штайнштайн» не нужен
    }
    return p.replace('~', '').replace('{}', root);
  }
  function ruins(style, r) {
    let t = tongue(style, pick(['settle', 'castle'], r), r);
    if (/^(Старое|Новые) /.test(t)) t = tongue(style, 'castle', r);
    return agree(pick(D.ruin, r), 'h', gender(t, style === 'slavic')) + ' ' + t;
  }
  function wordy(style, kind, r) {
    const [noun, g] = pick(D.nouns[kind], r),
      other = t => t.slice(0, 4).toLowerCase() !== noun.slice(0, 4).toLowerCase(); // «Змеиная Змейка» не нужна
    if (r() * 100 < D.of) return noun + ' ' + pick(D.wordy[style].of.filter(other), r);
    const [adj, type] = pick(D.wordy[style].adj.filter(q => other(q[0])), r);
    return agree(adj, type, g) + ' ' + noun;
  }
  const one = (style, kind, r = Math.random) => (D.wordy[style] ? wordy : kind === 'ruins' ? (s, _, q) => ruins(s, q) : tongue)(style, kind, r);

  /* ---------- название на карте ---------- */
  const KIND = { castle: 'castle', tower: 'castle', ruins: 'ruins', dungeon: 'ruins', danger: 'region', river: 'river', sea: 'sea', mount: 'mount', wood: 'forest', land: 'region' }; // остальные места — селения
  const lang = (w, l) => (l?.n && (D.tongues[l.n] || D.wordy[l.n]) ? l.n : TONGUES[((w.seed || 0) + (l?.id || 0) * 5) % TONGUES.length]);
  const landAt = (w, x, y) => w.lands.find(l => l.id === w.at(w.O, x, y));
  const stems = t => t.toLowerCase().split(/[\s-]/).filter(q => q.length > 3).map(q => q.slice(0, 4));
  // новое название вида k: такого на карте ещё нет, а пока хватает корней — и похожего тоже
  // shown — что карточка уже предлагала: повторять это незачем
  function fresh(w, style, k, r = Math.random, shown = []) {
    const busy = [...[...w.places, ...w.names, ...w.rivers, ...w.lands].map(q => q.t || ''), ...shown].filter(Boolean),
      same = new Set(busy.map(t => t.toLowerCase())),
      near = new Set(busy.flatMap(stems));
    let t = '';
    for (let g = 0; g < 120; g++) {
      t = one(style, KIND[k] || 'settle', r);
      if (!same.has(t.toLowerCase()) && (g > 60 || !stems(t).some(q => near.has(q)))) break;
    }
    return t;
  }
  const name = (w, k, x, y, r, shown) => fresh(w, lang(w, landAt(w, x, y)), k, r, shown);

  MAP.names = { list: LIST, data: D, one, lang, landAt, fresh, at: name };
})();
