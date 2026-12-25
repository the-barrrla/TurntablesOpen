/* Народы и веры — два слоя карты рядом со странами: у клетки есть номер народа (P) и веры (R), списки — w.folks и w.faiths.
   Здесь «Расселить», «Распространить» и цветной слой поверх карты. Красит их та же кисть, что и страны (editor.js). */
(() => {
  const { MW, MH, GW, GH, CELL } = MAP, RW = GW >> 1, RH = GH >> 1;
  const KINDS = {
    lands: { L: 'O', op: 'own', t: 'Страны', add: '+ Страна', none: 'Ничья земля', ph: 'Название страны', color: 'Цвет страны', kill: 'Убрать страну', tip: 'Выберите страну и закрасьте её землю.' },
    folks: { L: 'P', op: 'folk', t: 'Народы', add: '+ Народ', none: 'Никто не живёт', ph: 'Название народа', color: 'Цвет народа', kill: 'Убрать народ', go: 'Расселить', tip: 'Выберите народ и закрасьте земли, где он живёт.' },
    faiths: { L: 'R', op: 'faith', t: 'Веры', add: '+ Вера', none: 'Без веры', ph: 'Название веры', color: 'Цвет веры', kill: 'Убрать веру', go: 'Распространить', tip: 'Выберите веру и закрасьте земли, где ей молятся.' },
  };
  /* кто где любит жить: чем меньше число, тем охотнее; чего нет в списке — 1,6 */
  const FOLKS = [
    ['Люди', '#c98a4b', { fields: 0.8, hills: 1, forest: 1.3, desert: 1.2 }],
    ['Эльфы', '#4f9a5b', { forest: 0.35, jungle: 0.35 }],
    ['Дварфы', '#7d8796', { mountains: 0.3, high: 0.3, hills: 0.6 }],
    ['Орки', '#a5483c', { waste: 0.35, desert: 0.5, swamp: 0.5, arctic: 0.8 }],
    ['Полурослики', '#d8b13c', { fields: 0.7, hills: 0.7 }],
  ];
  const FAITHS = [['Солнечный храм', '#e0a83a'], ['Старые боги', '#5d8f57'], ['Лунный круг', '#7c86c9'], ['Молот и пламя', '#c05a3c'], ['Морской отец', '#3f93a3']];
  const dry = (w, i) => w.H[i] > w.sea;

  /* каждой клетке — ближайший очаг: расстояние умножается на то, насколько там хорошо живётся, край неровный */
  function grow(w, seeds, cost, L, r) {
    const g = new Uint8Array(RW * RH), s = (r() * 1e6) | 0;
    for (let j = 0; j < RH; j++)
      for (let i = 0; i < RW; i++) {
        const x = (i + 0.5) * 8 + MAP.fbm(i / 9, j / 9, 3, s) * 90, y = (j + 0.5) * 8 + MAP.fbm(i / 9, j / 9, 3, s + 7) * 90, t = MAP.terr(w, (i + 0.5) * 8, (j + 0.5) * 8);
        let best = 1e9;
        for (const q of seeds) {
          const d = (Math.hypot(q.x - x, q.y - y) + 40) * cost(q, t);
          if (d < best) (best = d), (g[j * RW + i] = q.id);
        }
      }
    for (let n = 0; n < 4; n++) {                          // клочки в две-три клетки сливаются с соседями
      const o = g.slice();
      for (let j = 1; j < RH - 1; j++)
        for (let i = 1; i < RW - 1; i++) {
          const c = {};
          let top = o[j * RW + i], m = 0;
          for (let v = -1; v < 2; v++) for (let u = -1; u < 2; u++) { const k = o[(j + v) * RW + i + u]; if ((c[k] = (c[k] || 0) + 1) > m) (m = c[k]), (top = k); }
          g[j * RW + i] = top;
        }
    }
    for (let j = 0; j < GH; j++)
      for (let i = 0; i < GW; i++) {                       // край без ступенек: точка берётся чуть в стороне
        const X = MAP.clamp((i + MAP.fbm(i / 7, j / 7, 3, s + 21) * 9) >> 1, 0, RW - 1), Y = MAP.clamp((j + MAP.fbm(i / 7, j / 7, 3, s + 22) * 9) >> 1, 0, RH - 1);
        w[L][j * GW + i] = dry(w, j * GW + i) ? g[Y * RW + X] : 0;
      }
  }
  function spread(w, kind, r = Math.random) {
    const spots = [];
    for (let g = 0; g < 4000 && spots.length < 500; g++) { const x = 30 + r() * (MW - 60), y = 30 + r() * (MH - 60); if (w.h(x, y) > 0.01) spots.push({ x, y, t: MAP.terr(w, x, y) }); }
    if (!spots.length) return false;
    const seeds = [], apart = (q, d) => seeds.every(s => Math.hypot(s.x - q.x, s.y - q.y) > d);
    const mine = w[kind].length ? w[kind].map((l, i) => [l.t, l.c, (FOLKS.find(f => f[0] === l.t) || FOLKS[i % FOLKS.length])[2]]) : kind === 'folks' ? FOLKS : FAITHS;      // список Мастера остаётся, меняется только расселение
    if (!w[kind].length) w[kind] = mine.map(([t, c], i) => ({ id: i + 1, t, c }));
    if (kind === 'folks') {
      w.folks.forEach((l, i) => {
        const likes = mine[i][2], home = spots.filter(q => (likes[q.t] || 1.6) < 0.75 || i === 0);
        for (const q of home) if (seeds.filter(s => s.id === l.id).length < (i ? 3 : 4) && apart(q, 130)) seeds.push({ ...q, id: l.id, likes });
      });
      if (!seeds.length) seeds.push({ ...spots[0], id: w.folks[0].id, likes: mine[0][2] });
      grow(w, seeds, (q, t) => q.likes[t] || 1.6, 'P', r);
    } else {
      const holy = [...w.places.filter(p => p.k === 'temple'), ...w.places.filter(p => p.cap), ...w.places.filter(p => p.k === 'city' && !p.cap), ...spots];      // вера идёт от храмов и столиц
      for (const l of w.faiths) { const q = holy.find(p => apart(p, 170)) || holy.find(p => apart(p, 60)); if (q) seeds.push({ x: q.x, y: q.y, id: l.id, w: 0.8 + r() * 0.5 }); }
      grow(w, seeds, q => q.w, 'R', r);
    }
    const left = new Set(w[KINDS[kind].L]);
    if (mine === FOLKS || mine === FAITHS) w[kind] = w[kind].filter(l => left.has(l.id));      // кому земли не нашлось, того в списке нет
    return true;
  }

  /* ---------- цветной слой ---------- */
  const small = Object.assign(document.createElement('canvas'), { width: GW, height: GH });
  const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
  function paint(cv, w, kind, quick) {                    // quick — пока ведут кистью: без подписей
    const c = cv.getContext('2d'), A = w[KINDS[kind].L], im = new ImageData(GW, GH), at = {}, S = cv.width / MW;
    w[kind].forEach(l => (at[l.id] = { l, c: /^#[0-9a-f]{6}$/i.test(l.c) ? rgb(l.c) : [150, 150, 150] }));
    for (let i = 0; i < A.length; i++) {
      const q = dry(w, i) && at[A[i]];
      if (!q) continue;
      const edge = (i % GW < GW - 1 && A[i + 1] !== A[i] && dry(w, i + 1)) || (i + GW < A.length && A[i + GW] !== A[i] && dry(w, i + GW));
      im.data.set([...q.c, edge ? 235 : 150], i * 4);
    }
    small.getContext('2d').putImageData(im, 0, 0);
    c.clearRect(0, 0, cv.width, cv.height);
    c.imageSmoothingQuality = 'high';
    c.drawImage(small, 0, 0, cv.width, cv.height);
    c.save();
    c.scale(S, S);
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    c.lineJoin = 'round';
    for (const q of quick ? [] : blobs(A, w, at)) {
      c.font = `700 ${q.f}px "Alegreya Sans", sans-serif`;
      c.lineWidth = q.f / 4;
      c.strokeStyle = 'rgba(20,14,8,.8)';
      c.strokeText(q.t, q.x, q.y);
      c.fillStyle = '#fff';
      c.fillText(q.t, q.x, q.y);
    }
    c.restore();
  }
  // подпись у каждого большого куска земли — в клетке, которая дальше всего от его края
  function blobs(A, w, at) {
    const seen = new Uint8Array(A.length), out = [];
    for (let s = 0; s < A.length; s++) {
      if (seen[s] || !at[A[s]]?.l.t || !dry(w, s)) continue;
      const st = [s], g = [], id = A[s];
      seen[s] = 1;
      while (st.length) {
        const i = st.pop(), x = i % GW;
        g.push(i);
        for (const m of [x ? i - 1 : -1, x < GW - 1 ? i + 1 : -1, i - GW, i + GW]) if (m >= 0 && m < A.length && !seen[m] && A[m] === id && dry(w, m)) (seen[m] = 1), st.push(m);
      }
      if (g.length < 500) continue;
      let cx = 0, cy = 0;
      for (const i of g) (cx += i % GW), (cy += (i / GW) | 0);
      cx /= g.length;
      cy /= g.length;
      const set = new Set(g), deep = i => { let n = 1; while (n < 14 && [n, -n, n * GW, -n * GW].every(d => set.has(i + d))) n++; return n; };
      let best = g[0], top = -1e9;
      for (let k = 0; k < g.length; k += 7) { const i = g[k], v = deep(i) * 4 - Math.hypot((i % GW) - cx, ((i / GW) | 0) - cy); if (v > top) (top = v), (best = i); }
      out.push({ t: at[id].l.t, x: ((best % GW) + 0.5) * CELL, y: (((best / GW) | 0) + 0.5) * CELL, f: Math.max(22, Math.min(40, Math.sqrt(g.length) * 0.5)) });
    }
    return out;
  }

  MAP.folks = { KINDS, spread, paint, at: (w, kind, x, y) => w[kind].find(l => l.id === w.at(w[KINDS[kind].L], x, y)) };
})();
