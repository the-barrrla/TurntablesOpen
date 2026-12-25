/* Подземье: стиль карты и случайные пещеры. Мир тот же (static/worldmap/world.js), но моря в нём нет: глубже ROCK — сплошная скала,
   мельче — озеро. Поэтому кисти работают как обычно: «Суша» копает пещеру, «Море» заваливает её камнем, «Озеро» наливает воду.
   MAP.under(seed, up, title) — новые пещеры; up — карта поверхности: ходы наверх встают под её подземельями и руинами. */
(() => {
  'use strict';
  const { World, MW, MH, CELL, GW, GH, N, clamp, mix, ss, hash, rng, fbm, vn, plaque } = MAP,
    { STYLES } = MAPS;
  const { H, P, river, road, tree, place, text, labels, spots, scale, under, mixc, mul, TAU } = MAPS.tools;
  const ROCK = 0.16;

  /* ---------- пещеры ---------- */
  const SYL = [
    ['Мен', 'Чед', 'Грак', 'Бли', 'Слу', 'Ара', 'Зур', 'Кхел', 'Шаэ', 'Урд', 'Вил', 'Йат'],
    ['зо', 'на', 'ру', 'ден', 'ла', 'ри', 'та', 'ги'],
    ['сар', 'стаг', 'дрин', 'хаз', 'гун', 'нир', 'лин', 'мор', 'зад', 'тул'],
  ];
  const word = r => SYL[0][(r() * SYL[0].length) | 0] + SYL[1][(r() * SYL[1].length) | 0] + SYL[2][(r() * SYL[2].length) | 0];
  /* какой бывает пещера: биом, лес (вид и густота), сколько камня, подписи */
  const THEMES = [
    { b: 0, k: 0, f: 0.75, t: ['Грибной лес', 'Шляпный бор', 'Споровая чаща'], n: 'wood' },
    { b: 5, k: 1, f: 0.6, t: ['Звенящий свод', 'Кристальный грот', 'Ледяные зубы'], n: 'land' },
    { b: 3, k: 2, f: 0.7, t: ['Светлая топь', 'Сияющий мох', 'Живые огни'], n: 'wood' },
    { b: 6, k: 3, f: 0.35, t: ['Костяной зал', 'Пепельный грот', 'Старая бойня'], n: 'land' },
    { b: 7, k: 0, f: 0.3, t: ['Паучьи ямы', 'Шепчущая тьма', 'Проклятый зал'], n: 'land' },
    { b: 4, k: 0, f: 0, up: 1, t: ['Каменные клыки', 'Лес сталагмитов', 'Зубья великана'], n: 'mount' },
    { b: 1, k: 0, f: 0, up: 0.6, t: ['Сухие ходы', 'Песчаный зал'], n: 'land' },
    { b: 4, k: 0, f: 0.12, t: ['Гулкий зал', 'Пустая чаша'], n: 'land' },
  ];
  function caves(seed, up, title) {
    const w = new World(),
      r = rng(seed),
      V = new Float32Array(N).fill(-60),
      halls = [];
    w.seed = seed;
    w.title = title || 'Подземье';
    w.miles = up ? up.miles : 640;
    w.look = { ...w.look, deep: 1, fields: 0, borders: 0 };
    w.B.fill(4);
    const far = (x, y, R) => halls.every(h => Math.hypot(h.x - x, h.y - y) > h.R + R + 26);
    const add = (x, y, R, o = {}) => halls.push({ x: clamp(x, R * 0.7 + 40, MW - R * 0.7 - 40), y: clamp(y, R * 0.6 + 40, MH - R * 0.6 - 40), R, ...o });
    /* ходы наверх: под подземельями и руинами карты поверхности; мало их — под крепостями и городами */
    const near = [];
    for (const k of up ? ['dungeon', 'ruins', 'tower', 'castle', 'city'] : [])
      for (const p of up.places) if (p.k === k && near.length < (k === 'dungeon' || k === 'ruins' ? 7 : 3) && near.every(q => Math.hypot(q.x - p.x, q.y - p.y) > 110)) near.push(p);
    near.forEach(p => add(p.x, p.y, 34 + r() * 14, { exit: p, th: THEMES[7] }));
    /* большое озеро, залы поменьше, всё — с промежутками */
    for (const [n, a, b, o] of [[1, 165, 195, { sea: 1, lake: 1 }], [2, 78, 96, { lake: 1 }], [7, 74, 104, {}], [14, 34, 58, {}]])
      for (let k = 0, g = 500; k < n && g--;) {
        const R = a + (b - a) * r(), x = 60 + R * 0.8 + r() * (MW - 120 - R * 1.6), y = 60 + R * 0.7 + r() * (MH - 120 - R * 1.4);
        if (!far(x, y, R * 0.9)) continue;
        add(x, y, R, { ...o });
        k++;
      }
    const deck = THEMES.slice(0, 6).sort(() => r() - 0.5);
    halls.filter(h => !h.th).forEach((h, i) => (h.th = h.sea ? THEMES[7] : i < deck.length + 1 ? deck[(i + deck.length - 1) % deck.length] : THEMES[(r() * THEMES.length) | 0]));
    halls.forEach((h, n) => {
      const q = h.R * 1.7;
      for (let j = Math.max(0, ((h.y - q) / CELL) | 0); j < Math.min(GH, (h.y + q) / CELL); j++)
        for (let i = Math.max(0, ((h.x - q) / CELL) | 0); i < Math.min(GW, (h.x + q) / CELL); i++) {
          const d = Math.hypot((i * CELL - h.x) / 1.15, (j * CELL - h.y) * 1.08) / h.R + fbm(i / 13, j / 13, 4, seed + n * 7) * 0.55;
          V[j * GW + i] = Math.max(V[j * GW + i], (1 - d) * h.R);
        }
    });
    /* ходы между залами: самые короткие связи и несколько лишних, чтобы были обходы */
    const links = [],
      inn = [0],
      len = (a, b) => Math.hypot(halls[a].x - halls[b].x, halls[a].y - halls[b].y) - (halls[a].R + halls[b].R) * 0.6;
    while (inn.length < halls.length) {
      let best = null;
      for (const a of inn) for (let b = 0; b < halls.length; b++) if (!inn.includes(b) && (!best || len(a, b) < best[2])) best = [a, b, len(a, b)];
      inn.push(best[1]);
      links.push(best);
    }
    const base = links.length;
    for (let a = 0; a < halls.length; a++)
      for (let b = a + 1; b < halls.length; b++) if (len(a, b) < 230 && r() < 0.42 && !links.some(q => (q[0] === a && q[1] === b) || (q[0] === b && q[1] === a))) links.push([a, b, len(a, b)]);
    links.forEach((q, n) => {
      const A = halls[q[0]], B = halls[q[1]], L = Math.hypot(B.x - A.x, B.y - A.y), m = Math.max(4, Math.round(L / 14)), nx = -(B.y - A.y) / L, ny = (B.x - A.x) / L, rad = n < base ? 13 + r() * 6 : 10 + r() * 5;
      q.rad = rad;
      q.p = Array.from({ length: m + 1 }, (_, k) => {
        const t = k / m, s = fbm(t * L / 90, n * 3.7, 3, seed + 60) * Math.min(70, L * 0.34) * Math.sin(Math.PI * t) * 1.5;
        return [clamp(A.x + (B.x - A.x) * t + nx * s, 34, MW - 34), clamp(A.y + (B.y - A.y) * t + ny * s, 34, MH - 34)];
      });
      for (let k = 0; k < m; k++)
        for (let s = 0; s < 4; s++) {
          const x = mix(q.p[k][0], q.p[k + 1][0], s / 4), y = mix(q.p[k][1], q.p[k + 1][1], s / 4), R = rad * (1 + vn(x / 34, y / 34, seed + 5) * 0.45), c = 7 + (R / CELL) | 0;
          for (let j = -c; j <= c; j++)
            for (let i = -c; i <= c; i++) {
              const X = ((x / CELL) | 0) + i, Y = ((y / CELL) | 0) + j;
              if (X < 0 || Y < 0 || X >= GW || Y >= GH) continue;
              const v = R + vn(X / 3.4, Y / 3.4, seed + 9) * 3 - Math.hypot(X * CELL - x, Y * CELL - y);
              if (v > V[Y * GW + X]) V[Y * GW + X] = v;
            }
        }
    });
    /* высота, краска, грибы и кристаллы */
    for (let j = 0, i = 0; j < GH; j++)
      for (let k = 0; k < GW; k++, i++) {
        const v = V[i], x = (k + 0.5) * CELL, y = (j + 0.5) * CELL;
        w.H[i] = v > 0 ? 0.035 + Math.min(0.07, v / 420) + (fbm(k / 10, j / 10, 3, seed + 21) + 0.2) * 0.03 : Math.max(-0.9, -0.03 + v * 0.06);
        if (v < -24) continue;
        let h = null, bd = 1e9;
        for (const q of halls) {
          const d = Math.hypot(q.x - x, q.y - y) - q.R + fbm(k / 9, j / 9, 3, seed + 33) * 22;
          if (d < bd) (bd = d), (h = q);
        }
        const T = bd < 26 ? h.th : THEMES[7], z = fbm(k / 8, j / 8, 3, seed + 47);
        w.B[i] = T.b;
        w.K[i] = T.k;
        if (v > 5 && T.f) w.F[i] = clamp(T.f * ss(-0.25, 0.2, z) * ss(4, 16, v));
        if (v > 9 && T.up && bd < 10) w.H[i] += Math.max(0, z * 1.5 + 0.05) * T.up * ss(9, 22, v);
        if (h.lake && v > 0) {
          const d = Math.hypot((x - h.x) / 1.15, (y - h.y) * 1.08) / (h.R * (h.sea ? 0.86 : 0.66)) + fbm(k / 11, j / 11, 4, seed + 71) * 0.5, isle = h.sea && fbm(k / 9, j / 9, 3, seed + 90) > 0.34;
          if (d < 1 && !isle) {
            w.H[i] = -0.035 - 0.075 * ss(0, 0.5, 1 - d);
            w.F[i] = 0;
          } else if (d < 1.12) w.F[i] = 0;
        }
      }
    /* реки: из дальнего зала в озеро, у стены хода */
    links.filter(q => halls[q[0]].lake !== halls[q[1]].lake && !halls[q[0]].exit && !halls[q[1]].exit).slice(0, 4).forEach(q => {
      const p = halls[q[1]].lake ? q.p.slice() : q.p.slice().reverse(), a = p.map((c, i) => {
        const u = p[Math.max(0, i - 1)], v = p[Math.min(p.length - 1, i + 1)], L = Math.hypot(v[0] - u[0], v[1] - u[1]) || 1;
        return [c[0] - ((v[1] - u[1]) / L) * q.rad * 0.5, c[1] + ((v[0] - u[0]) / L) * q.rad * 0.5];
      });
      const end = a.findIndex((c, i) => i > 2 && w.h(c[0], c[1]) < 0 && w.h(c[0], c[1]) > -ROCK);
      const line = end > 0 ? a.slice(0, end + 1) : a;
      if (line.length > 5) w.rivers.push({ x: line[0][0], y: line[0][1], p: line.flatMap((c, i) => (i ? [1, 2, 3].map(k => [mix(line[i - 1][0], c[0], k / 3), mix(line[i - 1][1], c[1], k / 3)]) : [c])), w: 4.5 + r() * 3, m: 1 });
    });
    /* места */
    let id = 0;
    const put = (h, k, t, o = {}) => w.places.push({ id: --id, k, t, x: h.x, y: h.y, cap: 0, hidden: 0, article: '', note: '', ...o });
    halls.filter(h => h.exit).forEach(h => put(h, 'dungeon', 'Выход: ' + h.exit.t, { hidden: h.exit.hidden ? 1 : 0, note: 'Ход на поверхность' }));
    const free = halls.filter(h => !h.exit && !h.lake).sort((a, b) => b.R - a.R),
      kinds = ['city', '', 'city', 'village', '', 'danger', 'temple', 'village', 'camp', 'ruins', 'treasure', 'danger', 'camp'];
    const OWN = { danger: ['Гнездо', 'Логово', 'Паучий чертог'], treasure: ['Старый клад', 'Забытая сокровищница'], temple: ['Чёрный алтарь', 'Храм пауков'], ruins: ['Мёртвый город', 'Затопленные залы'], camp: ['Привал', 'Стоянка торговцев'] };
    const used = {};
    free.forEach((h, i) => {
      const k = kinds[i];
      if (k) put(h, k, OWN[k] ? OWN[k][(used[k] = (used[k] || 0) + 1) - 1] || word(r) : word(r));
      h.busy = k;
    });
    const calm = w.places.filter(p => 'city village camp temple dungeon'.includes(p.k));
    calm.slice(1).forEach((p, n) => {
      const q = calm.slice(0, n + 1).sort((a, b) => Math.hypot(a.x - p.x, a.y - p.y) - Math.hypot(b.x - p.x, b.y - p.y))[0];
      if (!p.hidden && !q.hidden && Math.hypot(q.x - p.x, q.y - p.y) < 520) w.roads.push({ a: q.id, b: p.id });
    });
    MAP.roads(w);
    /* подписи: большому озеру и залам, где нет мест */
    const sea = halls.find(h => h.sea), said = {};
    if (sea) w.names.push({ t: ['Бессолнечное море', 'Чёрное зеркало', 'Тихая вода', 'Море без звёзд'][(r() * 4) | 0], x: sea.x, y: sea.y, len: sea.R * 1.5, bend: 12, ang: 0, k: 'sea' });
    halls.filter(h => !h.exit && !h.sea && h.R > 56).forEach(h => {
      const T = h.th, t = T.t[(r() * T.t.length) | 0];
      const y = h.busy ? h.y + h.R * 0.62 : h.y;
      if (said[T.n + T.b] || h.lake || w.names.some(q => Math.abs(q.x - h.x) < 190 && Math.abs(q.y - y) < 46) || w.places.some(q => q.x !== h.x && Math.abs(q.x - h.x) < 120 && Math.abs(q.y + 24 - y) < 40)) return;
      said[T.n + T.b] = 1;
      w.names.push({ t, x: h.x, y, len: 60 + t.length * 11, bend: 6, ang: 0, k: T.n });
    });
    return w;
  }
  MAP.under = caves;
  MAP.ROCK = ROCK;
  MAP.FORMS?.push(['under', 'Подземье', 'Другое']); // список видов есть только в редакторе (gen.js)

  /* ---------- рисунки ---------- */
  const CAP = ['#b0705a', '#c2925c', '#8f6d9c', '#a65f6e'],
    ICE = ['#a9d4e8', '#c3b4ec', '#9fe0d4'],
    MOSS = ['#7fe3c0', '#9fe08a', '#7fc6f0'];
  function mushroom(c, t, K) {
    const s = (8.6 + t.r * 5) * 0.9, { x, y } = t;
    c.strokeStyle = K.ink;
    c.lineWidth = 0.95;
    c.fillStyle = '#d8ccb4';
    P(c, [[x - s * 0.17, y], [x - s * 0.12, y - s * 0.75], [x + s * 0.12, y - s * 0.75], [x + s * 0.17, y]], 1);
    c.fill();
    c.stroke();
    c.fillStyle = CAP[(t.r * 97) % CAP.length | 0];
    c.beginPath();
    c.moveTo(x - s * 0.62, y - s * 0.62);
    c.quadraticCurveTo(x - s * 0.5, y - s * 1.42, x, y - s * 1.44);
    c.quadraticCurveTo(x + s * 0.5, y - s * 1.42, x + s * 0.62, y - s * 0.62);
    c.quadraticCurveTo(x, y - s * 0.86, x - s * 0.62, y - s * 0.62);
    c.fill();
    c.stroke();
    c.fillStyle = 'rgba(255,244,220,.75)';
    for (const [a, b, q] of [[-0.24, 1.02, 0.09], [0.12, 1.2, 0.07], [0.3, 0.92, 0.06]]) {
      c.beginPath();
      c.arc(x + a * s, y - b * s, q * s, 0, TAU);
      c.fill();
    }
  }
  function crystal(c, t, K) {
    const s = 9.5 + t.r * 6, { x, y } = t, col = ICE[(t.r * 71) % ICE.length | 0];
    c.strokeStyle = K.ink;
    c.lineWidth = 0.9;
    for (const [a, h, k] of [[-0.42, 0.7, 0.2], [0.4, 0.82, 0.22], [0, 1.35, 0.27]]) {
      const X = x + a * s * 0.8, W = k * s, L = a * s * 0.5;
      c.fillStyle = col;
      P(c, [[X - W, y], [X - W * 0.8 + L, y - h * s * 0.72], [X + L, y - h * s], [X + W * 0.8 + L, y - h * s * 0.72], [X + W, y]], 1);
      c.fill();
      c.stroke();
      c.fillStyle = 'rgba(255,255,255,.55)';
      P(c, [[X - W * 0.72, y - 1], [X - W * 0.55 + L, y - h * s * 0.7], [X + L, y - h * s * 0.94], [X + L * 0.6, y - 1]], 1);
      c.fill();
    }
  }
  function moss(c, t) {
    const { x, y } = t, col = MOSS[(t.r * 53) % MOSS.length | 0], R = 8 + t.r * 6, g = c.createRadialGradient(x, y - 3, 0, x, y - 3, R);
    g.addColorStop(0, col + '88');
    g.addColorStop(1, col + '00');
    c.fillStyle = g;
    c.fillRect(x - R, y - 3 - R, R * 2, R * 2);
    c.fillStyle = col;
    for (let k = 0; k < 4; k++) {
      c.beginPath();
      c.arc(x + (hash(x | 0, k, 3) - 0.5) * 13, y - 3 + (hash(y | 0, k, 4) - 0.5) * 9, 1.1 + hash(x | 0, k, 5) * 1.3, 0, TAU);
      c.fill();
    }
  }
  function spikes(c, m, K) {                 // сталагмиты вместо гор, камни вместо холмов
    const s = m.big ? 1 : 0.5, r = rng(((m.x * 7 + m.y * 13) | 0) + 1), n = m.big ? 5 : 3;
    c.strokeStyle = K.ink;
    c.lineWidth = 1.1;
    const L = Array.from({ length: n }, (_, k) => [m.x + ((k + 0.5) / n - 0.5) * 34 * s + (r() - 0.5) * 6, m.y - r() * 5, (15 + r() * 17 + (k === (n >> 1) ? 9 : 0)) * s, (4.6 + r() * 2.4) * (0.6 + s * 0.4)]).sort((a, b) => a[1] - b[1]);
    for (const [x, y, h, b] of L) {
      const t = (r() - 0.5) * 3;
      c.fillStyle = K.lit;
      c.beginPath();
      c.moveTo(x - b, y);
      c.quadraticCurveTo(x - b * 0.3, y - h * 0.45, x + t, y - h);
      c.quadraticCurveTo(x + b * 0.4, y - h * 0.4, x + b, y);
      c.quadraticCurveTo(x, y + 2.4, x - b, y);
      c.fill();
      c.fillStyle = K.shade;
      c.beginPath();
      c.moveTo(x + t, y - h);
      c.quadraticCurveTo(x + b * 0.4, y - h * 0.4, x + b, y);
      c.lineTo(x + b * 0.15, y + 1);
      c.quadraticCurveTo(x + b * 0.05, y - h * 0.4, x + t, y - h);
      c.fill();
      c.beginPath();
      c.moveTo(x - b, y);
      c.quadraticCurveTo(x - b * 0.3, y - h * 0.45, x + t, y - h);
      c.quadraticCurveTo(x + b * 0.4, y - h * 0.4, x + b, y);
      c.stroke();
    }
  }
  /* штриховка скалы у стен: пучки коротких линий, как на картах подземелий от руки */
  function hatch(v, c) {
    c.strokeStyle = 'rgba(176,160,190,.42)';
    c.lineWidth = 1.15;
    c.beginPath();
    for (let j = 0; j < MH / 9; j++)
      for (let i = 0; i < MW / 9; i++) {
        const x = (i + hash(i, j, 41)) * 9, y = (j + hash(i, j, 42)) * 9;
        if (!v.inb(x, y)) continue;
        const d = -v.bil(v.sd, x, y);
        if (d < 5 || d > 19 + hash(i, j, 43) * 9 || v.w.h(x, y) > -ROCK) continue;
        const a = hash(i, j, 44) * Math.PI, co = Math.cos(a), si = Math.sin(a), l = 4.6;
        for (let k = -1; k < 2; k++) {
          const X = x - si * k * 3.1, Y = y + co * k * 3.1;
          c.moveTo(X - co * l, Y - si * l);
          c.lineTo(X + co * l, Y + si * l);
        }
      }
    c.stroke();
  }

  STYLES.under = {
    name: 'Подземье',
    net: ['#e9def2', 'rgba(20,14,28,.8)'],
    z: 34,
    warp: 10,
    still: 1, // времён года под землёй нет
    pal: H(['#6d7a58', '#8f7b60', '#a18b64', '#5c7055', '#77727f', '#8399b4', '#645a58', '#75527e']),
    px(o) {
      const d = -o.sd;
      if (o.h < 0) {
        const k = Math.max(ss(0.12, 0.2, -o.h), 1 - ss(5, 9, d));
        o.r = 34 + o.a2 * 9;
        o.g = 30 + o.a2 * 8;
        o.b = 41 + o.a2 * 10;
        mul(o, 0.86 + o.a * 0.34 + (o.n - 0.5) * 0.36 + o.e * 0.07);
        mixc(o, 92, 82, 104, 0.6 * (1 - ss(1, 13, d)));
        mul(o, 0.62 + 0.38 * (1 - ss(20, 110, d)));
        if (k < 1) {
          const D = clamp(-o.h / ROCK), q = Math.abs(((d + o.a * 5) % 15) - 7.5);
          mixc(o, mix(58, 18, D), mix(140, 62, D), mix(150, 92, D), 1 - k);
          if (q < 0.9 && d < 44) mixc(o, 168, 226, 220, (1 - k) * 0.3 * (0.9 - q) * (1 - d / 44));
        }
        const e = Math.abs(o.h + ROCK) / (o.gm + 4e-4);
        if (d > 8 && e < 1.7) mixc(o, 12, 10, 16, clamp(1.7 - e) * 0.8);
      } else {
        o.r = o.br;
        o.g = o.bg;
        o.b = o.bb;
        mul(o, 0.98 + o.a * 0.34 + o.a2 * 0.2 + o.e * 0.1);
        mul(o, 1 + (clamp(o.sh, 0.4, 1.7) - 1) * 0.6);
        mul(o, 0.56 + 0.44 * ss(0, 24, o.sd));
      }
      const q = Math.abs(o.cd);
      if (q < 2.1) mixc(o, 14, 11, 18, clamp(2.1 - q) * 0.95);
      const ed = Math.min(o.x, o.y, MW - o.x, MH - o.y);
      if (ed < 110) mul(o, 0.6 + 0.4 * ss(0, 110, ed));
    },
    ink: {
      deep: '#08070b',
      plot: ['#6a6248', '#5b6146', '#6d5d48'],
      riv: '#bfeee6',
      halo: 'rgba(16,13,20,.92)',
      edge: '#d8a0e8',
      ink: '#17131c',
      lit: '#a79fae',
      shade: 'rgba(34,26,44,.55)',
      hill: '#8d8694',
      lw: 1.25,
      wall: '#c9bfb2',
      roof: '#7a4a86',
      flag: '#c98adf',
      tree: [['#7a5a6a'], ['#7fa8c0'], ['#5f9f86'], ['#c9bfa8']],
      tsh: 'rgba(0,0,0,.4)',
      tuft: 'rgba(20,16,24,.4)',
    },
    over(v, c, w) {
      const K = v.K;
      hatch(v, c);
      w.rivers.forEach(r => river(c, r, '#3f8f98', 1, 'rgba(16,13,20,.75)'));
      w.roads.forEach(r => road(c, r, '#e8cf94', 2, [7, 6]));
      under(v, c);
      v.tufts(34).forEach(t => {
        c.fillStyle = 'rgba(20,16,24,.34)';
        c.beginPath();
        c.ellipse(t.x, t.y, 2.4 + t.r * 2.6, 1.5 + t.r * 1.3, 0, 0, TAU);
        c.fill();
      });
      const L = [...v.peaks().filter(m => v.inb(m.x, m.y)), ...v.trees(16), ...v.towns.map(p => ({ ...p, town: 1 }))].sort((a, b) => a.y - b.y);
      for (const g of L) g.town ? place(c, g, K, 1.05) : g.t ? (g.k === 1 ? crystal : g.k === 2 ? moss : g.k === 3 ? (a, b, k) => tree(a, b, k) : mushroom)(c, g, K) : spikes(c, g, K);
      const f = 'Kurale,Georgia,serif', h = K.halo;
      labels(v, c, {
        city: { font: `27px ${f}`, fill: '#ffe9bd', halo: h, hw: 6, z: 12 },
        town: { font: `21px ${f}`, fill: '#f3e2c4', halo: h, hw: 5, z: 10 },
        sea: { font: `33px ${f}`, fill: '#c9f2ec', halo: 'rgba(10,34,44,.65)', hw: 5 },
        land: { font: `24px ${f}`, fill: '#e6d3f0', halo: h, hw: 5 },
        mount: { font: `25px ${f}`, fill: '#eee6f2', halo: h, hw: 5 },
        wood: { font: `24px ${f}`, fill: '#d3efb8', halo: h, hw: 5 },
      });
      if (!v.show.decor) return;
      c.strokeStyle = '#8d7a9a';
      c.lineWidth = 2;
      c.strokeRect(14, 14, MW - 28, MH - 28);
      c.lineWidth = 0.8;
      c.strokeRect(20, 20, MW - 40, MH - 40);
      for (const [x, y] of [[20, 20], [MW - 20, 20], [20, MH - 20], [MW - 20, MH - 20]]) crystal(c, { x, y: y + 9, r: 0.55 }, K);
      const S = spots(v);
      c.font = `40px ${f}`;
      const tw = c.measureText(plaque(w)).width, a = plaque(w) && S(tw + 60, 74, [[800, 66], [260, 76], [1330, 76], [800, 930]]);
      if (a) {
        c.fillStyle = 'rgba(20,16,26,.86)';
        c.strokeStyle = '#8d7a9a';
        c.lineWidth = 1.6;
        const X = tw / 2 + 26, Y = 31;
        P(c, [[a[0] - X - 14, a[1]], [a[0] - X, a[1] - Y], [a[0] + X, a[1] - Y], [a[0] + X + 14, a[1]], [a[0] + X, a[1] + Y], [a[0] - X, a[1] + Y]], 1);
        c.fill();
        c.stroke();
        text(c, plaque(w), a[0], a[1], { font: `40px ${f}`, fill: '#f6e6c8' });
      }
      const e = S(230, 40, [[1400, 940], [220, 940], [800, 950]]);
      if (e) scale(c, v, e[0], e[1] + 6, { ink: '#cdbfd8', a: '#221c2a', b: '#cdbfd8', font: `17px ${f}` });
    },
  };
})();
