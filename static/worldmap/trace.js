/* Обводка картинки в редакторе карт. Картинка лежит поверх карты полупрозрачной; нажали на цвет — и сайт закрасил его сам: море, лес,
   горы, холмы, пустыню, снег. Картинку кладёт start.js: WM.trace.open({px — точки картинки 1600 × 1000, img}).
   Море разливается от нажатия до берега. Остальное сайт ищет по сглаженной картинке: лес из мелких деревьев и горы штрихами вблизи пёстрые,
   а издали одного тона. Граница проходит там, где место становится больше похоже на соседний вид, чем на нажатый; ползунок её двигает. */
(() => {
  'use strict';
  const WM = window.WM;
  if (!WM) return;
  const { MW, MH, GW, GH, N, CELL, clamp, mix, ss, fbm, ridged } = MAP, PX = MW, PY = MH, M = PX * PY, QX = PX / 2, QY = PY / 2, Q = QX * QY;
  const KINDS = [['sea', 'Море', 'море'], ['wood', 'Лес', 'лес'], ['mount', 'Горы', 'горы'], ['hills', 'Холмы', 'холмы'], ['b:0', 'Луга', 'луга'], ['b:1', 'Степь', 'степь'], ['b:2', 'Пустыня', 'пустыню'], ['b:3', 'Болото', 'болото'], ['b:4', 'Тундра', 'тундру'], ['b:5', 'Снега', 'снега'], ['b:6', 'Пустоши', 'пустоши'], ['b:7', 'Проклятая земля', 'проклятую землю']];
  const LAYERS = ['H', 'F', 'K', 'B'], clash = (a, b) => a === b || (a[0] === 'b' && b[0] === 'b');
  const stage = document.querySelector('[data-wm-stage]'), box = document.createElement('section');
  box.className = 'wm-side wm-trace-side'; box.hidden = true; stage.append(box);
  const TONE = 34;
  let T = null, img = null, kind = 'sea', all = 1, seen = new Map();      // T: px, alpha, marks — нажатия, base — карта до них, before — до последнего, sea — снятая вода, kinds — виды суши
  const w = () => WM.w, save = () => LAYERS.map(k => w()[k].slice()), load = s => LAYERS.forEach((k, i) => w()[k].set(s[i])), called = k => KINDS.find(q => q[0] === k);

  const lum = (r, g, b) => [r * 0.3 + g * 0.59 + b * 0.11, (r - g) * 0.75, (b - (r + g) / 2) * 0.75]; // яркость и оттенок: море темнеет к глубине, но остаётся морем
  const run = (src, W, H, r, step, jump) => {                            // размытие вдоль строк или столбцов
    const out = new Float32Array(src.length);
    for (let j = 0; j < H; j++) {
      let s = 0;
      const at = i => src[j * jump + clamp(i, 0, W - 1) * step];
      for (let i = -r; i <= r; i++) s += at(i);
      for (let i = 0; i < W; i++) { out[j * jump + i * step] = s / (2 * r + 1); s += at(i + r + 1) - at(i - r); }
    }
    return out;
  };
  const blur = (m, W, H, r, n = 2) => { for (let k = 0; k < n; k++) m = run(run(m, W, H, r, 1, W), H, W, r, W, 1); return m; };
  /* связные пятна маски: call(клетки) на каждое */
  function spots(on, W, H, call) {
    const been = new Uint8Array(W * H), line = new Int32Array(W * H);
    for (let i = 0; i < W * H; i++) {
      if (!on(i) || been[i]) continue;
      let n = 0;
      line[n++] = i; been[i] = 1;
      for (let k = 0; k < n; k++) {
        const p = line[k], x = p % W;
        for (const q of [x ? p - 1 : -1, x < W - 1 ? p + 1 : -1, p - W, p + W]) if (q >= 0 && q < W * H && !been[q] && on(q)) { been[q] = 1; line[n++] = q; }
      }
      call(line.subarray(0, n));
    }
  }

  /* ---------- море: разливается от нажатия по похожему цвету до линии берега — так читаются и карты, где суша и вода одного цвета ----------
     Цветное море узнаётся по оттенку: глубина и мели — одна вода, белые волны у берега её не держат, а озёра и дальние моря берутся тем же нажатием. */
  function water(s) {
    if (s.mask) return s.mask;
    const { px } = T, c = s.c, blue = ss(12, 34, Math.hypot(c[1], c[2])) * ss(2, 14, c[2]), wl = mix(0.45, 0.13, blue), lim = s.tone ** 2, near = new Uint8Array(M), sea = new Uint8Array(M), queue = new Int32Array(M);
    for (let i = 0; i < M; i++) {
      const q = lum(px[i * 4], px[i * 4 + 1], px[i * 4 + 2]);
      if (px[i * 4 + 3] < 128 || (q[0] - c[0]) ** 2 * wl + (q[1] - c[1]) ** 2 * 1.6 + (q[2] - c[2]) ** 2 * 1.6 < lim) near[i] = 1;
    }
    if (blue > 0.5) { const f = blur(Float32Array.from(near), PX, PY, 3, 1); for (let i = 0; i < M; i++) if (f[i] > 0.52) near[i] = 1; }
    /* суша того же цвета, что и вода: разливаем широким мазком, он не пролезает в устья рек и разрывы берега */
    const wide = blue > 0.5 ? null : blur(Float32Array.from(near), PX, PY, 3, 1), x0 = i => i % PX, open = i => (wide ? wide[i] > 0.9 : near[i]) && x0(i) > 0 && x0(i) < PX - 1 && i >= PX && i < M - PX && (wide || (near[i - 1] && near[i + 1] && near[i - PX] && near[i + PX]));
    let n = 0;
    const put = i => { if (!sea[i] && open(i)) { sea[i] = 1; queue[n++] = i; } };
    if (s.all && blue > 0.5) { const f = blur(Float32Array.from(near), PX, PY, 4, 1); spots(i => f[i] > 0.985, PX, PY, L => { if (L.length > 500) for (const i of L) put(i); }); }
    for (let j = -3; j <= 3; j++) for (let i = -3; i <= 3; i++) put(clamp(s.y + j, 1, PY - 2) * PX + clamp(s.x + i, 1, PX - 2));
    for (let k = 0; k < n; k++) { put(queue[k] - 1); put(queue[k] + 1); put(queue[k] - PX); put(queue[k] + PX); }
    for (let t = 0, from = 0; t < (wide ? 4 : 1); t++) {                   // и дотягиваем до самой линии
      const to = n;
      for (let k = from; k < to; k++) for (const d of [-1, 1, -PX, PX]) { const q = queue[k] + d; if (q >= 0 && q < M && near[q] && !sea[q]) { sea[q] = 1; queue[n++] = q; } }
      from = to;
    }
    return (s.mask = sea);
  }
  const isle = (sea, x, y) => { let mine = null; spots(i => !sea[i], PX, PY, L => { if (!mine && L.length < M * 0.012 && L.includes(y * PX + x)) mine = L.slice(); }); return mine; };
  function shore(seas) {                     // доля суши в каждой клетке карты
    const sea = new Uint8Array(M);
    for (const s of seas) {
      if (s.fill) for (const i of isle(sea, s.x, s.y) || []) sea[i] = 1;                          // компас, корабль, табличка: не остров
      else { const m = water(s); for (let i = 0; i < M; i++) if (m[i]) sea[i] = 1; }
      spots(i => !sea[i], PX, PY, L => { if (L.length < 320) for (const i of L) sea[i] = 1; });   // буквы, волны и прочая мелочь — тоже
    }
    /* рамка картинки: узкая полоса по краю — не суша */
    const strip = (from, step, len, lim) => { let k = 0; while (k < len && !sea[from + k * step]) k++; if (k && k < lim) for (let q = 0; q < k; q++) sea[from + q * step] = 1; };
    for (let j = 0; j < PY; j++) strip(j * PX, 1, PX, PX * 0.045), strip(j * PX + PX - 1, -1, PX, PX * 0.045);
    for (let i = 0; i < PX; i++) strip(i, PX, PY, PY * 0.06), strip((PY - 1) * PX + i, -PX, PY, PY * 0.06);
    T.sea = sea;
    const m = blur(Float32Array.from(sea), PX, PY, 3), land = new Float32Array(N), Z = PX / GW;
    for (let j = 0; j < GH; j++) for (let i = 0; i < GW; i++) {
      let v = 0;
      for (let b = 0; b < Z; b++) for (let a = 0; a < Z; a++) v += m[(j * Z + b) * PX + i * Z + a];
      land[j * GW + i] = clamp((0.5 - v / (Z * Z)) * 3 + 0.5);
    }
    return land;
  }
  const coast = seas => { MAP.shape(w(), shore(seas)); MAP.climate(w()); };
  /* карту после обводки правили кистью: новая вода только добавляется, остальное не трогаем */
  function pour(seas) {
    const old = shore(seas.slice(0, -1)), land = shore(seas), W = w(), wet = Uint8Array.from(land, (v, k) => (v < 0.5 && old[k] >= 0.5 ? 1 : 0)), d = MAP.edt(wet, 1);
    for (let k = 0; k < N; k++) if (wet[k] && LAND(k)) { W.H[k] = W.sea - 0.03 - 0.3 * ss(0, 60, d[k]); W.F[k] = 0; }
  }

  /* ---------- остальное: похожее место на сглаженной картинке ----------
     Сайт сам делит сушу на несколько видов по оттенку, яркости и ряби. Место относится к нажатому виду, если до него ближе,
     чем до соседних. Делений три, случайных по-своему, решает большинство: одно могло бы разрезать лес пополам. */
  const LAND = k => w().H[k] >= w().sea, WEIGHT = [0.45, 1.6, 1.6, 0.7].map(Math.sqrt), KIND_N = 7, dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2], a[3] - b[3]);
  const nearest = (C, p) => { let b = 0, v = 1e9; for (let i = 0; i < C.length; i++) { const d = dist(p, C[i]); if (d < v) (v = d), (b = i); } return b; };
  function split(P, r) {                     // образцы видов: первые — далёкие друг от друга, потом уточняются по своим
    if (!P.length) return [];
    let C = [P[(r() * P.length) | 0]];
    const near = P.map(p => dist(p, C[0]) ** 2);
    while (C.length < KIND_N) {
      let q = r() * near.reduce((a, b) => a + b, 0), j = 0;
      while (j < P.length - 1 && (q -= near[j]) > 0) j++;
      C.push(P[j]);
      P.forEach((p, i) => (near[i] = Math.min(near[i], dist(p, P[j]) ** 2)));
    }
    for (let it = 0; it < 10; it++) {
      const Z = C.map(() => [0, 0, 0, 0, 0]);
      for (const p of P) { const b = nearest(C, p); for (let q = 0; q < 4; q++) Z[b][q] += p[q]; Z[b][4]++; }
      C = C.map((c, i) => (Z[i][4] ? Z[i].slice(0, 4).map(v => v / Z[i][4]) : c));
    }
    return C;
  }
  function kinds() {
    let key = 7;
    for (let k = 0; k < N; k++) key = (Math.imul(key, 31) + LAND(k)) | 0;
    if (T.kinds?.key === key) return T.kinds;
    const { px } = T, [L, A, B, S, G] = [0, 0, 0, 0, 0].map(() => new Float32Array(Q)), on = k => LAND(((((k / QX) | 0) >> 1) * GW) + ((k % QX) >> 1));
    for (let j = 0; j < QY; j++) for (let i = 0; i < QX; i++) {
      const k = j * QX + i, p = (j * 2 * PX + i * 2) * 4;
      if (!on(k)) continue;                  // вода в сглаживание не попадает: у берега цвет остаётся своим
      G[k] = 1;
      for (const o of [0, 4, PX * 4, PX * 4 + 4]) { const q = lum(px[p + o], px[p + o + 1], px[p + o + 2]); L[k] += q[0] / 4; A[k] += q[1] / 4; B[k] += q[2] / 4; S[k] += (q[0] * q[0]) / 4; }
    }
    const g = blur(G, QX, QY, 6), F = [L, A, B, S].map(f => blur(f, QX, QY, 6).map((v, k) => (g[k] > 1e-3 ? v / g[k] : 0)));
    for (let k = 0; k < Q; k++) F[3][k] = Math.sqrt(Math.max(0, F[3][k] - F[0][k] ** 2)) * WEIGHT[3];
    for (let q = 0; q < 3; q++) for (let k = 0; k < Q; k++) F[q][k] *= WEIGHT[q];
    const P = [], at = k => [F[0][k], F[1][k], F[2][k], F[3][k]];
    for (let j = 1; j < QY; j += 4) for (let i = 1; i < QX; i += 4) if (on(j * QX + i)) P.push(at(j * QX + i));
    return (T.kinds = { key, sets: [7, 108, 209].map(seed => split(P, MAP.rng(seed))), at });
  }
  function region(m) {
    const { sets, at } = kinds(), wide = (m.tone / TONE) * 1.2, spot = [], near = new Float32Array(N), land = new Float32Array(N), least = (L, p) => { let v = 1e9; for (const q of L) v = Math.min(v, dist(q, p)); return v; };
    /* образец — не одна точка, а то, чего вокруг нажатия больше: рядом могла оказаться подпись или дорога */
    for (let v = -2; v <= 2; v++) for (let u = -2; u <= 2; u++) {
      const X = clamp((m.x >> 1) + u * 7, 1, QX - 2), Y = clamp((m.y >> 1) + v * 7, 1, QY - 2);
      if (LAND((Y >> 1) * GW + (X >> 1))) spot.push([at(Y * QX + X), u || v ? 1 : 3]);
    }
    if (!spot.length || !sets[0].length) return new Uint8Array(N);
    const like = sets.map(C => {
      const vote = C.map(() => 0);
      for (const [p, n] of spot) vote[nearest(C, p)] += n;
      const own = vote.indexOf(Math.max(...vote)), same = spot.filter(([p]) => nearest(C, p) === own);
      return [[[0, 1, 2, 3].map(q => same.reduce((a, [p]) => a + p[q], 0) / same.length), C[own]], C.filter((q, i) => i !== own)];
    });
    for (let j = 0; j < GH; j++) for (let i = 0; i < GW; i++) {
      const k = j * GW + i, q = j * 2 * QX + i * 2;
      if (!LAND(k)) continue;
      land[k] = 1;
      for (const o of [0, 1, QX, QX + 1]) { const p = at(q + o); for (const [mine, rival] of like) if (least(mine, p) < least(rival, p) * wide) near[k] += 0.25 / like.length; }
    }
    const a = blur(near, GW, GH, 1), b = blur(land, GW, GH, 1), on = new Uint8Array(N), here = ((m.y / PY) * GH | 0) * GW + ((m.x / PX) * GW | 0);
    for (let k = 0; k < N; k++) on[k] = land[k] && a[k] / b[k] > 0.5 ? 1 : 0;
    spots(k => land[k] && !on[k], GW, GH, L => { if (L.length < 45) for (const k of L) on[k] = 1; });           // буквы и метки поверх леса — не поляны
    let mine = null, big = 0;
    spots(k => on[k], GW, GH, L => (big = Math.max(big, L.length)));
    const crumb = m.k === 'mount' || m.k === 'hills' ? clamp(big * 0.07, 14, 220) : 14;                         // подпись города — не гора
    spots(k => on[k], GW, GH, L => { const own = L.includes(here); if (own) mine = L.slice(); if (!own && (!m.all || L.length < crumb)) for (const k of L) on[k] = 0; });
    if (!m.all && !mine) on.fill(0);
    return on;
  }
  function paint(m) {
    const on = (m.on ||= region(m)), W = w(), inside = MAP.edt(on, 1), out = MAP.edt(on, 0);
    let n = 0;
    for (let k = 0; k < N; k++) {
      if (!LAND(k)) continue;
      const x = k % GW, y = (k / GW) | 0, d = inside[k] / CELL;
      if (on[k]) n++;
      if (m.k === 'wood') {
        const e = on[k] ? ss(-0.5, 2.5, d + fbm(x / 7, y / 7, 3, 19) * 1.6) : ss(1.6, 0.2, out[k] / CELL + fbm(x / 7, y / 7, 3, 19));
        W.F[k] = Math.max(W.F[k], 0.92 * e);
      } else if (!on[k]) continue;
      else if (m.k === 'mount' || m.k === 'hills') {
        const g = ss(0, 1, 0.4 + d / 6), v = m.k === 'mount' ? (0.42 + 0.66 * ridged(x / 13, y / 13, 4, 91)) * g : (0.17 + 0.2 * (fbm(x / 9, y / 9, 3, 31) * 0.5 + 0.5)) * g;
        W.H[k] = Math.max(W.H[k], v + W.sea);
        if (m.k === 'mount') W.F[k] *= 0.25;
      } else { W.B[k] = +m.k.slice(2); if (/[257]$/.test(m.k) && !T.marks.some(q => q.k === 'wood')) W.F[k] = 0; }
    }
    m.n = n;
  }
  /* лес и краска земли, которые сайт придумал сам, уступают снятым с картинки */
  function clear(k, before) {
    if (before.some(q => clash(q.k, k))) return;
    if (k === 'wood') w().F.fill(0);
    if (k[0] === 'b') for (let i = 0; i < N; i++) if (LAND(i)) w().B[i] = 0;
  }
  function rebuild(marks) {                  // всё заново: море, потом остальное по порядку
    const seas = marks.filter(m => m.k === 'sea');
    if (seas.some(m => !m.fill)) { coast(seas); T.base = save(); } else if (T.base) load(T.base);
    marks.filter(m => m.k !== 'sea').forEach((m, i, L) => { if (i === L.length - 1) T.before = save(); clear(m.k, L.slice(0, i)); paint(m); });
  }

  /* ---------- нажатие ---------- */
  const sum = () => { let s = 0; const W = w(); for (let k = 0; k < N; k++) s = (Math.imul(s, 31) + W.H[k] * 9973 + W.F[k] * 7919 + W.B[k] * 127) | 0; return s; };
  const note = () => (seen.size > 40 && seen.delete(seen.keys().next().value), seen.set(sum(), { marks: T.marks.slice(), base: T.base, before: T.before, sea: T.sea }));      // после «Отменить» нажатия вернутся вместе с картой
  const share = m => { let l = 0; for (let k = 0; k < N; k++) l += LAND(k); return l ? Math.round((m.n / l) * 100) : 0; };
  function tell(m) {
    if (m.fill) return WM.say('Убрано: здесь море.');
    if (m.k === 'sea') return WM.say('Берег встал. Осталось другое море или остров вместо компаса? Нажмите и туда.');
    const p = share(m), [, name, acc] = called(m.k);
    if (!m.n) return WM.say(`Здесь не получилось. Нажмите в середину и подвиньте «Насколько похож цвет».`);
    WM.say(p > 65 ? `${name}: ${p} % суши. Слишком много? Сдвиньте «Насколько похож цвет» влево.` : `${name}: ${p || 'меньше 1'} % суши. Есть и другой цвет? Нажмите на ${acc} ещё раз.`);
  }
  WM.hooks.trace = p => {
    if (!T) return;
    const x = clamp(Math.round((p[0] / MW) * PX), 1, PX - 2), y = clamp(Math.round((p[1] / MH) * PY), 1, PY - 2), W = w(), m = { k: kind, x, y, all, tone: TONE }, dry = W.H.some(h => h >= W.sea);
    if (kind !== 'sea' && dry && W.h(...p) < W.sea) return WM.say('Здесь на вашей карте море. Нажмите на сушу.');
    const drawn = T.marks.length && !seen.has(sum());
    WM.keep(); if (!drawn) note();
    if (kind === 'sea') {
      const s = [0, 0, 0], seas = T.marks.filter(q => q.k === 'sea' && !q.fill);
      for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) for (let k = 0; k < 3; k++) s[k] += T.px[((y + j) * PX + x + i) * 4 + k] / 9;
      m.c = lum(...s);
      const alike = seas.some(q => Math.hypot(q.c[1] - m.c[1], q.c[2] - m.c[2]) < 14 && Math.abs(q.c[0] - m.c[0]) < 70);
      if (seas.length && T.sea && !T.sea[y * PX + x] && !alike && isle(T.sea, x, y)) m.fill = 1;
      T.marks = [...T.marks, m]; if (drawn && seas.length) pour(T.marks.filter(q => q.k === 'sea')); else rebuild(T.marks);
    } else {
      if (!dry) { MAP.shape(W, new Float32Array(N).fill(1)); MAP.climate(W); }                    // моря на картинке не показали: вся она — суша
      if (!T.marks.length) T.base = save();
      T.before = save(); clear(kind, T.marks); T.marks = [...T.marks, m]; paint(m);
    }
    done(); panel(); tell(m);
  };
  function done() { note(); WM.remake(); WM.changed(); }
  function retone(v) {
    const m = T.marks[T.marks.length - 1]; if (!m) return;
    if (m.k === 'sea') { T.marks = [...T.marks.slice(0, -1).map(q => ({ ...q, on: null })), { ...m, tone: v, all, mask: null }]; rebuild(T.marks); }
    else { const one = { ...m, tone: v, all, on: null }; T.marks = [...T.marks.slice(0, -1), one]; load(T.before); clear(m.k, T.marks.slice(0, -1)); paint(one); tell(one); }
    done();
  }

  /* ---------- панель ---------- */
  function panel() {
    box.hidden = !T || WM.tool !== 'trace';
    if (box.hidden) return;
    const was = seen.get(sum()); if (was) Object.assign(T, was);
    const last = T.marks[T.marks.length - 1], mine = was && last && last.k === kind && !last.fill, deep = w().look.deep, y = box.scrollTop;
    if (deep) kind = 'sea';
    box.innerHTML = `<h2>Обводка</h2><label>Картинка поверх карты <input type="range" min="0" max="100" value="${T.alpha * 100}" data-alpha></label>
      ${deep ? '' : `<div class="wm-trace-k"><span>Что снять с картинки</span><div class="wm-seg" role="group" aria-label="Что снять с картинки">${KINDS.map(([k, n]) => `<button type="button" data-k="${k}" aria-pressed="${k === kind}">${n}</button>`).join('')}</div></div>
      <div class="wm-seg" role="group" aria-label="Где закрасить">${[[1, 'Всюду такое'], [0, 'Только здесь']].map(([v, n]) => `<button type="button" data-all="${v}" aria-pressed="${v === all}">${n}</button>`).join('')}</div>`}
      <label>Насколько похож цвет <input type="range" min="8" max="90" value="${mine ? last.tone : TONE}" data-tone ${mine ? '' : 'disabled'}></label>
      <div class="wm-acts"><button type="button" class="btn btn-ghost" data-again ${T.marks.some(q => q.k === kind) ? '' : 'disabled'}>Снять заново</button><button type="button" class="btn btn-ghost" data-off>Убрать</button><button type="button" class="btn wide" data-brush>Дальше кистью</button></div>`;
    box.scrollTop = y;
  }
  let toneT = 0;
  box.addEventListener('input', e => {
    if (e.target.matches('[data-alpha]')) img.style.opacity = T.alpha = e.target.value / 100;
    if (e.target.matches('[data-tone]')) { const v = +e.target.value; clearTimeout(toneT); toneT = setTimeout(() => retone(v), 120); }
  });
  box.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.k) { kind = b.dataset.k; panel(); WM.say(`Нажмите на ${called(kind)[2]} на картинке.`); }
    if (b.dataset.all) { all = +b.dataset.all; const m = T.marks[T.marks.length - 1]; if (m && m.k === kind && !m.fill && m.all !== all && seen.has(sum())) { WM.keep(); retone(m.tone); } panel(); }
    if (b.matches('[data-again]')) {
      const rest = T.marks.filter(q => q.k !== kind);
      if (kind === 'sea') { T.marks = rest.map(q => ({ ...q, on: null })); T.sea = null; note(); } else { WM.keep(); note(); rebuild((T.marks = rest)); done(); }          // берег стоит, пока не покажут новое море
      panel(); WM.say(`Нажмите на ${called(kind)[2]} на картинке.`);
    }
    if (b.matches('[data-off]')) { T = null; img.hidden = true; WM.setTool('land'); }
    if (b.matches('[data-brush]')) WM.setTool('land');
  });
  WM.hooks.panel = panel;

  WM.trace = {
    get on() { return !!T; },
    open(o) { img = o.img; T = { px: o.px, alpha: 0.55, marks: [], base: null, before: null, sea: null, kinds: null }; kind = 'sea'; all = 1; seen = new Map(); img.style.opacity = T.alpha; img.hidden = false; },
  };
})();
