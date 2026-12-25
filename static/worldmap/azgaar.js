/* Обмен картами с Azgaar's Fantasy Map Generator (azgaar.github.io): read(текст) → мир, write(мир) → текст .map.
   Их файл хранит точки сетки, а клетки суши строит заново при загрузке, поэтому здесь повторён тот же порядок
   построения: треугольники — по алгоритму Delaunator (Mapbox, лицензия ISC), соседи и углы клеток — из них,
   деление берега — как у них. Не сошлось число клеток — берём то, что от него не зависит: высоты, города, реки.
   Формат сверен с версией 1.163.2 в декабре 2026: строки через \r\n, номера строк — ниже, в read и write. */
(() => {
  'use strict';
  const { MW, MH, CELL, GW, GH, N, clamp, mix, ss, fbm, rng, World, LANDS } = MAP;
  const VERSION = '1.163.2',
    SEA = 20; // их уровень моря

  /* ---------- треугольники: порядок должен совпасть с их порядком, поэтому шаги повторены один в один ---------- */
  const EPS = 2 ** -52;
  const angle = (x, y) => {
    const p = x / (Math.abs(x) + Math.abs(y));
    return (y > 0 ? 3 - p : 1 + p) / 4;
  };
  const d2 = (ax, ay, bx, by) => (ax - bx) ** 2 + (ay - by) ** 2;
  const side = (ax, ay, bx, by, cx, cy) => {
    const v = (ay - cy) * (bx - cx) - (ax - cx) * (by - cy);
    return Math.abs(v) < 1e-7 ? 0 : v; // точки округлены до сотых: меньшее — ошибка счёта, а не наклон
  };
  const inCircle = (ax, ay, bx, by, cx, cy, px, py) => {
    const dx = ax - px,
      dy = ay - py,
      ex = bx - px,
      ey = by - py,
      fx = cx - px,
      fy = cy - py,
      ap = dx * dx + dy * dy,
      bp = ex * ex + ey * ey,
      cp = fx * fx + fy * fy;
    return dx * (ey * cp - bp * fy) - dy * (ex * cp - bp * fx) + ap * (ex * fy - ey * fx) < 0;
  };
  const around = (ax, ay, bx, by, cx, cy) => {
    const dx = bx - ax,
      dy = by - ay,
      ex = cx - ax,
      ey = cy - ay,
      bl = dx * dx + dy * dy,
      cl = ex * ex + ey * ey,
      d = 0.5 / (dx * ey - dy * ex);
    return [(ey * bl - dy * cl) * d, (dx * cl - ex * bl) * d];
  };
  function sort(ids, D, l, r) {
    if (r - l <= 20) {
      for (let i = l + 1; i <= r; i++) {
        const t = ids[i],
          d = D[t];
        let j = i - 1;
        while (j >= l && D[ids[j]] > d) ids[j + 1] = ids[j--];
        ids[j + 1] = t;
      }
      return;
    }
    const swap = (a, b) => {
      const t = ids[a];
      ids[a] = ids[b];
      ids[b] = t;
    };
    let i = l + 1,
      j = r;
    swap((l + r) >> 1, i);
    if (D[ids[l]] > D[ids[r]]) swap(l, r);
    if (D[ids[i]] > D[ids[r]]) swap(i, r);
    if (D[ids[l]] > D[ids[i]]) swap(l, i);
    const t = ids[i],
      d = D[t];
    for (;;) {
      do i++;
      while (D[ids[i]] < d);
      do j--;
      while (D[ids[j]] > d);
      if (j < i) break;
      swap(i, j);
    }
    ids[l + 1] = ids[j];
    ids[j] = t;
    if (r - i + 1 >= j - l) {
      sort(ids, D, i, r);
      sort(ids, D, l, j - 1);
    } else {
      sort(ids, D, l, j - 1);
      sort(ids, D, i, r);
    }
  }
  function delaunay(P) {
    const n = P.length,
      X = Float64Array.from(P, p => p[0]),
      Y = Float64Array.from(P, p => p[1]),
      T = new Uint32Array(Math.max(2 * n - 5, 0) * 3),
      E = new Int32Array(T.length),
      hs = Math.ceil(Math.sqrt(n)),
      prev = new Uint32Array(n),
      next = new Uint32Array(n),
      tri = new Uint32Array(n),
      hash = new Int32Array(hs).fill(-1),
      ids = Uint32Array.from(P, (_, i) => i),
      D = new Float64Array(n),
      stack = new Uint32Array(512);
    let x0 = Infinity,
      y0 = Infinity,
      x1 = -Infinity,
      y1 = -Infinity,
      len = 0;
    for (let i = 0; i < n; i++) {
      x0 = Math.min(x0, X[i]);
      y0 = Math.min(y0, Y[i]);
      x1 = Math.max(x1, X[i]);
      y1 = Math.max(y1, Y[i]);
    }
    const best = f => {
      let k = 0,
        m = Infinity;
      for (let i = 0; i < n; i++) {
        const v = f(i);
        if (v < m) {
          k = i;
          m = v;
        }
      }
      return k;
    };
    const mx = (x0 + x1) / 2,
      my = (y0 + y1) / 2,
      a = best(i => d2(mx, my, X[i], Y[i]));
    let b = best(i => (i === a ? Infinity : d2(X[a], Y[a], X[i], Y[i]) || Infinity)),
      c = best(i => {
        if (i === a || i === b) return Infinity;
        const [x, y] = around(X[a], Y[a], X[b], Y[b], X[i], Y[i]);
        return x * x + y * y;
      });
    if (side(X[a], Y[a], X[b], Y[b], X[c], Y[c]) < 0) [b, c] = [c, b];
    const o = around(X[a], Y[a], X[b], Y[b], X[c], Y[c]),
      cx = X[a] + o[0],
      cy = Y[a] + o[1],
      key = (x, y) => Math.floor(angle(x - cx, y - cy) * hs) % hs;
    for (let i = 0; i < n; i++) D[i] = d2(X[i], Y[i], cx, cy);
    sort(ids, D, 0, n - 1);
    let start = a;
    next[a] = prev[c] = b;
    next[b] = prev[a] = c;
    next[c] = prev[b] = a;
    tri[a] = 0;
    tri[b] = 1;
    tri[c] = 2;
    for (const i of [a, b, c]) hash[key(X[i], Y[i])] = i;
    const link = (p, q) => {
      E[p] = q;
      if (q !== -1) E[q] = p;
    };
    const add = (i, j, k, p, q, r) => {
      const t = len;
      T[t] = i;
      T[t + 1] = j;
      T[t + 2] = k;
      link(t, p);
      link(t + 1, q);
      link(t + 2, r);
      len += 3;
      return t;
    };
    const legal = p => {
      let i = 0,
        r = 0;
      for (;;) {
        const q = E[p],
          p0 = p - (p % 3);
        r = p0 + ((p + 2) % 3);
        if (q === -1) {
          if (!i) break;
          p = stack[--i];
          continue;
        }
        const q0 = q - (q % 3),
          l = p0 + ((p + 1) % 3),
          m = q0 + ((q + 2) % 3),
          u = T[r],
          v = T[p],
          w = T[l],
          z = T[m];
        if (inCircle(X[u], Y[u], X[v], Y[v], X[w], Y[w], X[z], Y[z])) {
          T[p] = z;
          T[q] = u;
          const h = E[m];
          if (h === -1) {
            let e = start;
            do {
              if (tri[e] === m) {
                tri[e] = p;
                break;
              }
              e = prev[e];
            } while (e !== start);
          }
          link(p, h);
          link(q, E[r]);
          link(r, m);
          if (i < stack.length) stack[i++] = q0 + ((q + 1) % 3);
        } else {
          if (!i) break;
          p = stack[--i];
        }
      }
      return r;
    };
    add(a, b, c, -1, -1, -1);
    for (let k = 0, xp = 0, yp = 0; k < n; k++) {
      const i = ids[k],
        x = X[i],
        y = Y[i];
      if (k > 0 && Math.abs(x - xp) <= EPS && Math.abs(y - yp) <= EPS) continue;
      xp = x;
      yp = y;
      if (i === a || i === b || i === c) continue;
      let s = 0;
      for (let j = 0, h = key(x, y); j < hs; j++) {
        s = hash[(h + j) % hs];
        if (s !== -1 && s !== next[s]) break;
      }
      s = prev[s];
      let e = s,
        q;
      while (((q = next[e]), side(x, y, X[e], Y[e], X[q], Y[q]) >= 0)) {
        e = q;
        if (e === s) {
          e = -1;
          break;
        }
      }
      if (e === -1) continue;
      let t = add(e, i, next[e], -1, -1, tri[e]);
      tri[i] = legal(t + 2);
      tri[e] = t;
      let m = next[e];
      while (((q = next[m]), side(x, y, X[m], Y[m], X[q], Y[q]) < 0)) {
        t = add(m, i, q, tri[i], -1, tri[m]);
        tri[i] = legal(t + 2);
        next[m] = m;
        m = q;
      }
      if (e === s)
        while (((q = prev[e]), side(x, y, X[q], Y[q], X[e], Y[e]) < 0)) {
          t = add(q, i, e, -1, tri[e], tri[q]);
          legal(t + 2);
          tri[q] = t;
          next[e] = e;
          e = q;
        }
      start = prev[i] = e;
      next[e] = prev[m] = i;
      next[i] = m;
      hash[key(x, y)] = i;
      hash[key(X[e], Y[e])] = e;
    }
    return { T: T.subarray(0, len), E: E.subarray(0, len) };
  }

  /* клетки: соседи c, углы v, край карты b; у угла — три клетки tp, три соседних угла tv, место at */
  function cells(points, edge) {
    const P = points.concat(edge),
      n = points.length,
      { T, E } = delaunay(P),
      c = new Array(n),
      v = new Array(n),
      b = new Uint8Array(n),
      step = e => (e % 3 === 2 ? e - 2 : e + 1);
    for (let e = 0; e < T.length; e++) {
      const p = T[step(e)];
      if (p >= n || c[p]) continue;
      const ring = [];
      let q = e;
      do {
        ring.push(q);
        q = E[step(q)];
      } while (q !== -1 && q !== e && ring.length < 20);
      v[p] = ring.map(k => (k / 3) | 0);
      c[p] = ring.map(k => T[k]).filter(k => k < n);
      b[p] = ring.length > c[p].length ? 1 : 0;
    }
    for (let i = 0; i < n; i++) if (!c[i]) ((c[i] = []), (v[i] = []));
    return {
      n,
      c,
      v,
      b,
      tp: t => [T[3 * t], T[3 * t + 1], T[3 * t + 2]],
      tv: t => [0, 1, 2].map(k => Math.floor(E[3 * t + k] / 3)),
      at: t => {
        const [i, j, k] = [T[3 * t], T[3 * t + 1], T[3 * t + 2]],
          o = around(P[i][0], P[i][1], P[j][0], P[j][1], P[k][0], P[k][1]);
        return [P[i][0] + o[0], P[i][1] + o[1]];
      },
    };
  }
  const r1 = v => Math.round(v * 10) / 10,
    r2 = v => Math.round(v * 100) / 100;
  /* клетки суши и берега: глубокое море выброшено, вдоль берега добавлены точки посередине */
  function coastal(g, C, near) {
    const p = [],
      of = [],
      base = new Int32Array(g.points.length).fill(-1),
      put = (i, x, y) => {
        p.push([x, y]);
        of.push(i);
      };
    for (let i = 0; i < g.points.length; i++) {
      const h = g.h[i],
        t = g.t[i];
      if ((h < SEA && t !== -1 && t !== -2) || (t === -2 && (i % 4 === 0 || g.features[g.f[i]]?.type === 'lake'))) continue;
      const [x, y] = g.points[i];
      base[i] = p.length;
      put(i, x, y);
      if ((t !== 1 && t !== -1) || C.b[i]) continue;
      for (const j of C.c[i]) {
        const q = g.points[j];
        if (i > j || g.t[j] !== t || (y - q[1]) ** 2 + (x - q[0]) ** 2 < near) continue;
        put(i, r1((x + q[0]) / 2), r1((y + q[1]) / 2));
      }
    }
    return { p, of, base };
  }

  /* ---------- высоты и биомы ---------- */
  const TOP = [ // их высота → наша
    [0, -0.8],
    [10, -0.36],
    [19.5, -0.02],
    [20, 0.02],
    [35, 0.13],
    [50, 0.25],
    [70, 0.47],
    [85, 0.8],
    [100, 1.1],
  ];
  const along = (v, a, b) => {
    let k = 1;
    while (k < TOP.length - 1 && TOP[k][a] < v) k++;
    const p = TOP[k - 1],
      q = TOP[k];
    return mix(p[b], q[b], clamp((v - p[a]) / (q[a] - p[a])));
  };
  const BIO = [ // их биом → наш биом, вид леса, густота
    [0, 0, 0],
    [2, 0, 0],
    [1, 0, 0],
    [1, 0, 0.1],
    [0, 0, 0],
    [0, 2, 0.55],
    [0, 0, 0.75],
    [0, 2, 1],
    [0, 0, 1],
    [0, 1, 0.8],
    [4, 0, 0],
    [5, 0, 0],
    [3, 0, 0.15],
  ];
  const theirs = (b, k, f) => (f > 0.35 ? [6, 9, f > 0.8 ? 7 : 5, 4][k] : [4, 3, 1, 12, 10, 11, 2, 2][b]);

  /* ---------- чтение ---------- */
  const MILE = { mi: 1, km: 0.621, lg: 3.45, vr: 0.663, nmi: 1.151, nlg: 3.452 };
  const MARK = { // их метка → наше место; остальные — «Место»
    ruins: 'ruins',
    dungeons: 'dungeon',
    caves: 'dungeon',
    necropolises: 'dungeon',
    'disturbed-burials': 'dungeon',
    lighthouses: 'tower',
    libraries: 'tower',
    battlefields: 'danger',
    brigands: 'danger',
    pirates: 'danger',
    'hill-monsters': 'danger',
    'lake-monsters': 'danger',
    'sea-monsters': 'danger',
    'sacred-mountains': 'temple',
    'sacred-forests': 'temple',
    'sacred-pineries': 'temple',
    'sacred-palm-groves': 'temple',
    encounters: 'camp',
    inns: 'camp',
  };
  const TONGUE = { // их «базы» названий → наши языки; у старых файлов вместо слова номер
    english: 'anglo', german: 'german', french: 'french', italian: 'italian', roman: 'italian', ruthenian: 'slavic', nordic: 'nordic', greek: 'greek', chinese: 'chinese', cantonese: 'chinese',
    japanese: 'japanese', arabic: 'arabic', levantine: 'arabic', elven: 'elf', 'dark-elven': 'elf', dwarven: 'dwarf', orc: 'orc', goblin: 'orc',
    0: 'german', 1: 'anglo', 2: 'french', 3: 'italian', 5: 'slavic', 6: 'nordic', 7: 'greek', 8: 'italian', 11: 'chinese', 12: 'japanese', 18: 'arabic', 30: 'chinese', 33: 'elf', 34: 'elf', 35: 'dwarf', 36: 'orc', 37: 'orc', 42: 'arabic',
  };
  const TIE = { Ally: 'ally', Vassal: 'ally', Suzerain: 'ally', Rival: 'rival', Enemy: 'war' }; // отношения стран; остальные — без связи
  const WOE = [['war', /^(Invasion|Crusade)/], ['revolt', /^Rebels/], ['plague', /^Disease/], ['flood', /^(Flood|Tsunami)/], ['famine', /famine|drought|blight|locust/i]];
  const plain = t => {
    const d = new DOMParser().parseFromString(String(t || ''), 'text/html');
    return (d.body.textContent || '')
      .replace(/[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g, '') // половинки значков
      .replace(/\s+/g, ' ')
      .trim();
  };
  const nums = s => (s ? s.split(',').map(Number) : []);

  function lines(text) {
    let t = text;
    if (!t.slice(0, 10).includes('|')) {
      try {
        t = new TextDecoder().decode(Uint8Array.from(atob(t.trim()), c => c.charCodeAt(0)));
        if (/^%[0-9A-F]{2}/i.test(t)) t = decodeURIComponent(t);
      } catch {
        return null;
      }
    }
    const L = t.split('\r\n');
    return L.length > 30 && /^\d+\.\d+/.test(L[0]) ? L : null;
  }
  /* .map → общий вид: размеры, точки, высоты, клетки, города, реки, дороги */
  function fromMap(L) {
    const js = (i, or) => {
      try {
        return JSON.parse(L[i]) || or;
      } catch {
        return or;
      }
    };
    const head = L[0].split('|'),
      set = js(1, null),
      old = L[1].split('|'),
      g = js(6, null);
    if (!g || !g.points) throw new Error('В файле Azgaar нет сетки карты.');
    const m = { W: +head[4] || 1024, H: +head[5] || 768, seed: +head[3] || 1 };
    m.scale = set ? +set.units?.distance?.scale || 3 : +old[1] || 3;
    m.unit = set ? set.units?.distance?.unit : old[0];
    m.title = set?.lore?.name || (old.length > 20 ? old[20] : '') || '';
    g.h = nums(L[7]);
    g.prec = nums(L[8]);
    g.f = nums(L[9]);
    g.t = nums(L[10]);
    g.temp = nums(L[11]);
    Object.assign(m, { g, features: js(12, []), cultures: js(13, []), states: js(14, []), burgs: js(15, []), faiths: js(29, []), provinces: js(30, []), zones: js(38, []), rivers: js(32, []), marks: js(35, []), links: js(36, null), routes: js(37, []) });
    const biome = nums(L[16]),
      state = nums(L[25]),
      culture = nums(L[19]),
      faith = nums(L[26]);
    const sp = g.spacing || Math.sqrt((m.W * m.H) / g.points.length),
      jit = set?.graph?.jitter ?? 0.9,
      hex = set?.graph?.sampling && set.graph.sampling !== 'square';
    const C = cells(g.points, g.boundary || []),
      q = coastal(g, C, (sp * (hex ? 1.075 : 1) * (1.9 - jit)) ** 2);
    if (q.p.length === biome.length) Object.assign(m, { p: q.p, ph: q.of.map(i => g.h[i]), biome, state, culture, faith });
    return m;
  }
  /* выгрузка JSON («Full», «Minimal», «Pack cells») → тот же вид */
  function fromJson(j) {
    const pk = j.pack || j,
      inf = j.info || {},
      list = pk.cells?.cells || pk.cells,
      gl = j.grid?.cells?.cells || j.grid?.cells;
    if (!Array.isArray(list) || !list[0]?.p) throw new Error('В этой выгрузке Azgaar нет клеток карты. Возьмите файл .map или JSON «Full».');
    const u = j.settings || {},
      pick = (a, k) => a.map(c => c[k] ?? 0),
      points = j.grid?.points || j.grid?.cells?.points,
      g = Array.isArray(gl) && points ? { points, h: pick(gl, 'h') } : { points: list.map(c => c.p), h: pick(list, 'h') };
    g.spacing = j.grid?.spacing || Math.sqrt(((+inf.width || 1024) * (+inf.height || 768)) / g.points.length);
    return {
      W: +inf.width || 1024,
      H: +inf.height || 768,
      seed: +inf.seed || 1,
      title: inf.mapName || u.lore?.name || '',
      scale: +(u.distanceScale ?? u.units?.distance?.scale) || 3,
      unit: u.distanceUnit || u.units?.distance?.unit,
      g,
      features: pk.features || [],
      states: pk.states || [],
      cultures: pk.cultures || [],
      faiths: pk.religions || [],
      provinces: pk.provinces || [],
      zones: pk.zones || [],
      burgs: pk.burgs || [],
      rivers: pk.rivers || [],
      marks: pk.markers || [],
      routes: pk.routes || [],
      links: Object.fromEntries(list.map((c, i) => [i, c.routes]).filter(q => q[1])),
      p: list.map(c => c.p),
      ph: pick(list, 'h'),
      biome: pick(list, 'biome'),
      state: pick(list, 'state'),
      culture: pick(list, 'culture'),
      faith: pick(list, 'religion'),
    };
  }
  /* точки по корзинам: всё ближе r к месту */
  function bins(P, r) {
    const m = new Map(),
      key = (x, y) => ((x / r) | 0) * 4096 + ((y / r) | 0);
    P.forEach((p, i) => {
      const k = key(Math.max(0, p[0]), Math.max(0, p[1]));
      if (!m.has(k)) m.set(k, []);
      m.get(k).push(i);
    });
    return (x, y, f) => {
      for (let v = -1; v <= 1; v++)
        for (let u = -1; u <= 1; u++)
          for (const i of m.get(key(x, y) + u * 4096 + v) || []) {
            const d = (P[i][0] - x) ** 2 + (P[i][1] - y) ** 2;
            if (d < r * r) f(i, d);
          }
    };
  }
  function read(text) {
    let m = null;
    const L = lines(text);
    if (L) m = fromMap(L);
    else {
      let j = null;
      try {
        j = JSON.parse(text);
      } catch {}
      if (!j) throw new Error('Это не карта Azgaar и не файл этого редактора.');
      m = fromJson(j);
    }
    const w = new World(),
      { W, H, g } = m,
      k = Math.min(MW / W, MH / H),
      ox = (MW - W * k) / 2,
      oy = (MH - H * k) / 2,
      out = (x, y) => [x * k + ox, y * k + oy],
      R = g.spacing * 1.9;
    w.seed = m.seed;
    w.title = m.title;
    w.miles = clamp(Math.round((MW / k) * m.scale * (MILE[m.unit] || 1)), 1, 100000);
    const P = m.p || g.points,
      ph = m.ph || g.h,
      near = bins(P, R),
      deep = bins(g.points, R);
    for (let j = 0; j < GH; j++)
      for (let i = 0; i < GW; i++) {
        const c = j * GW + i,
          x = ((i + 0.5) * CELL - ox) / k,
          y = ((j + 0.5) * CELL - oy) / k,
          X = clamp(x, 0, W - 0.01),
          Y = clamp(y, 0, H - 0.01),
          off = Math.hypot(x - X, y - Y) * k; // их лист уже нашего: за краем суша сходит в море
        let s = 0,
          n = 0,
          e = 0,
          en = 0,
          hit = -1,
          hd = 1e9;
        near(X, Y, (q, d) => {
          const t = (1 - d / (R * R)) ** 4;
          s += ph[q] >= SEA ? t : -t;
          n += t;
          if (ph[q] >= SEA && d < hd) {
            hd = d;
            hit = q;
          }
        });
        deep(X, Y, (q, d) => {
          const t = (1 - d / (R * R)) ** 2;
          e += g.h[q] * t;
          en += t;
        });
        const wob = fbm(i / 7, j / 7, 3, 21);
        s = (n ? s / n : -1) + wob * 0.16 - off / 70 - (off ? Math.max(0, fbm(i / 18, j / 18, 3, 33)) * 0.6 : 0);
        const h = along(en ? e / en : 0, 0, 1);
        w.H[c] = s > 0 ? Math.max(0.012 + 0.05 * Math.min(1, s), h) : Math.min(-0.012 + 0.05 * Math.max(-1, s), h) - off / 500;
        if (s > 0 && hit >= 0 && m.biome) {
          const b = BIO[m.biome[hit]] || BIO[4];
          w.B[c] = b[0];
          w.K[c] = b[1];
          w.F[c] = b[2] ? ss(0.75 - b[2] * 0.75, 0.95 - b[2] * 0.6, fbm(i / 14, j / 14, 4, 77) * 0.5 + 0.5) * Math.min(1, b[2] + 0.2) : 0;
          const o = m.state[hit];
          if (o && o < 256) w.O[c] = o;
          for (const [L, a] of [['P', m.culture], ['R', m.faith]]) if (a?.[hit] > 0 && a[hit] < 256) w[L][c] = a[hit];
        }
      }
    if (!m.biome) MAP.climate(w);
    /* страны, народы, веры: списки — только из тех, у кого есть земля */
    const color = (c, i) => (/^#[0-9a-f]{6}$/i.test(c) ? c : LANDS[i % LANDS.length]);
    const list = (from, L) => {
      const used = new Set(w[L]),
        out = from.filter(s => s && s.i && !s.removed && used.has(s.i)).map((s, i) => ({ id: s.i, t: String(s.name || '').slice(0, 60), c: color(s.color, i) })),
        ids = new Set(out.map(l => l.id));
      for (let i = 0; i < N; i++) if (w[L][i] && !ids.has(w[L][i])) w[L][i] = 0;
      return out;
    };
    w.lands = list(m.states, 'O');
    w.folks = list(m.cultures || [], 'P');
    w.faiths = list(m.faiths || [], 'R');
    if (w.folks.length === 1 && w.folks[0].t === 'Народ') w.folks = list([], 'P'); // наша же выгрузка без народов
    /* язык страны — по языку её народа; отношения ждут, пока страны станут фракциями (allies.js) */
    const has = new Set(w.lands.map(l => l.id));
    for (const l of w.lands) {
      const s = m.states.find(q => q && q.i === l.id),
        n = TONGUE[m.cultures?.find(q => q && q.i === s.culture)?.base];
      if (n && MAP.names?.list.some(q => q[0] === n)) l.n = n;
      const r = (s.diplomacy || []).map((d, i) => [i, TIE[d]]).filter(q => q[1] && q[0] !== l.id && has.has(q[0]));
      if (r.length) l.r = r;
    }
    if (w.lands.length) w.look.borders = 1;
    /* города: столицы и самые людные, не вплотную друг к другу */
    const all = m.burgs.filter(b => b && b.i && !b.removed && b.x != null).sort((a, b) => (b.capital ? 1e6 : 0) + (b.population || 0) - (a.capital ? 1e6 : 0) - (a.population || 0)),
      stop = new Map();
    const most = all.length ? all[Math.min(all.length - 1, 25)].population || 0 : 0,
      many = v => Number(String(Math.round(v * 1000)).replace(/^(\d\d)(\d*)$/, (_, a, b) => a + '0'.repeat(b.length))).toLocaleString('ru-RU'), // у них население в тысячах
      shire = new Map((m.provinces || []).filter(q => q && q.i && !q.removed).map(q => [q.burg, q.fullName || q.name])),
      ways = new Set((m.routes || []).filter(r => r && /sea/.test(r.group || '')).map(r => r.i)),
      ports = new Map();
    /* место вместе с подписью под ним: никто никого не закрывает */
    const boxes = [],
      room = (x, y, t, must) => {
        const h = 5 + t.length * 4.6,
          q = [x - h, y - 24, x + h, y + 38];
        if (!must && boxes.some(o => q[0] < o[2] && q[2] > o[0] && q[1] < o[3] && q[3] > o[1])) return false;
        return boxes.push(q);
      };
    const town = (b, small) => {
      const [x, y] = out(b.x, b.y),
        t = plain(b.name).slice(0, 80) || 'Город';
      if (w.places.some(p => Math.hypot(p.x - x, p.y - y) < (b.capital ? 14 : small ? 40 : 74)) || !room(x, y, t, b.capital)) return;
      const id = -1 - w.places.length,
        fort = b.group === 'fort' || (b.citadel && !b.plaza),
        k = b.capital ? 'city' : b.port ? 'port' : fort ? 'castle' : small || /village|hamlet/.test(b.group) || (b.population || 0) < most ? 'village' : 'city',
        note = [b.population > 0 ? `Жителей: ${many(b.population)}.` : '', shire.has(b.i) ? `Главный город провинции: ${plain(shire.get(b.i)).slice(0, 80)}.` : ''].filter(Boolean).join(' ');
      w.places.push({ id, x, y, k, cap: b.capital ? 1 : 0, t, hidden: 0, ...(note ? { note } : {}) });
      if (b.cell == null) return;
      stop.set(b.cell, id);
      if (b.port || Object.values(m.links?.[b.cell] || {}).some(r => ways.has(r))) ports.set(b.cell, id);
    };
    for (const b of all) if (w.places.length < 48) town(b);
    /* особые места: заметка у них для ведущего, поэтому сразу секретные */
    let spots = 0;
    for (const q of m.marks) {
      if (q.x == null || spots >= 40) continue;
      const [x, y] = out(q.x, q.y),
        t = plain(q.name).slice(0, 80) || 'Место';
      if (q.type === 'volcanoes') w.volcs.push({ x, y, r: 26 });
      if (x < 12 || y < 12 || x > MW - 12 || y > MH - 12 || w.places.some(p => Math.hypot(p.x - x, p.y - y) < 30) || !room(x, y, t)) continue;
      const note = plain(q.note || q.legend).slice(0, 498);
      w.places.push({ id: -1 - w.places.length, x, y, k: MARK[q.type] || 'poi', cap: 0, t, hidden: 1, ...(note ? { note } : {}) });
      spots++;
    }
    /* деревни — в просветах, где хватает места и для подписи */
    for (const b of all) if (w.places.length < 160 && !stop.has(b.cell)) town(b, 1);
    /* реки: от самых полных; притоки мельче не берём, на карте их не разглядеть */
    const spot = c => (m.p && c >= 0 ? m.p[c] : null);
    for (const r of m.rivers.slice().sort((a, b) => (b.discharge || 0) - (a.discharge || 0))) {
      if (w.rivers.length >= 60) break;
      const pts = (r.points?.length ? r.points : (r.cells || []).map(spot)).filter(Boolean).map(p => out(p[0], p[1]));
      if (pts.length < 4) continue;
      const p = pts.map((q, i) => (i && i < pts.length - 1 ? [q[0] + fbm(i / 2, 3, 2, r.i) * 6, q[1] + fbm(i / 2, 8, 2, r.i) * 6] : q));
      w.rivers.push({ x: p[0][0], y: p[0][1], p: smooth(p), w: clamp(1.7 + p.length / 9, 2, 5.6), m: 1, ...(r.name && r.name !== 'Река' && w.rivers.length < 9 ? { t: String(r.name).slice(0, 60) } : {}) });
    }
    /* дороги: по их сети от города к городу */
    if (m.p && m.links && stop.size > 1) net(w, m, stop, out);
    if (!w.roads.length) join(w);
    if (m.p && m.links && ports.size > 1) net(w, m, ports, out, true);
    MAP.roads(w);
    w.roads = w.roads.filter(r => !r.sea || r.p); // морем не дойти — пути нет
    w.woes = woes(m, out);
    /* подписи морей */
    for (const f of m.features) {
      if (!f || !f.name || f.type === 'island' || (f.cells || 0) < 60) continue;
      const at = middle(w, f, m, out);
      if (at) w.names.push({ t: sea(f).slice(0, 60), x: at[0], y: at[1], len: clamp(at[2] * 1.5, 120, 420), bend: 12, k: 'sea' });
    }
    return w;
  }
  /* у них имя моря без слова «море»: «Dragon’s» + вид */
  const sea = f => (/^[\x20-\x7e]+$/.test(f.name) && f.subtype ? f.name + ' ' + f.subtype[0].toUpperCase() + f.subtype.slice(1) : String(f.name));
  const smooth = p => {
    const q = [p[0]];
    for (let i = 0; i < p.length - 1; i++) q.push([mix(p[i][0], p[i + 1][0], 0.25), mix(p[i][1], p[i + 1][1], 0.25)], [mix(p[i][0], p[i + 1][0], 0.75), mix(p[i][1], p[i + 1][1], 0.75)]);
    q.push(p[p.length - 1]);
    return q;
  };
  function net(w, m, stop, out, lanes) {
    const sea = new Set(m.routes.filter(r => /sea/.test(r.group || '')).map(r => r.i)),
      trail = new Set(m.routes.filter(r => /trail/.test(r.group || '')).map(r => r.i)),
      done = new Set();
    for (const [from, a] of stop) {
      const cost = new Map([[from, 0]]),
        back = new Map(),
        open = [[0, from]];
      let left = lanes ? 2 : 3; // от города — к трём ближайшим по дороге, от порта — к двум по морю
      while (open.length && left) {
        let b = 0;
        for (let i = 1; i < open.length; i++) if (open[i][0] < open[b][0]) b = i;
        const [d, c] = open.splice(b, 1)[0];
        if (d > cost.get(c)) continue;
        const z = stop.get(c);
        if (z !== undefined && z !== a) {
          left--;
          const key = Math.min(a, z) + ':' + Math.max(a, z);
          if (!done.has(key) && done.size < (lanes ? 24 : 220)) {
            done.add(key);
            if (lanes) {
              if (!w.roads.some(r => (r.a === a && r.b === z) || (r.a === z && r.b === a))) w.roads.push({ a, b: z, sea: 1, ship: 'ship-sail' }); // путь проложит сайт: он обходит мысы
              continue;
            }
            const p = [];
            for (let q = c; q !== undefined; q = back.get(q)) p.push(out(m.p[q][0], m.p[q][1]));
            w.roads.push({ a, b: z, p: p.length > 2 ? smooth(p) : p, m: 1 });
          }
          continue;
        }
        for (const [t, id] of Object.entries(m.links[c] || {})) {
          const n = +t;
          if (sea.has(id) !== !!lanes || !m.p[n]) continue;
          const v = d + Math.hypot(m.p[n][0] - m.p[c][0], m.p[n][1] - m.p[c][1]) * (trail.has(id) ? 1.6 : 1);
          if (v < (cost.get(n) ?? Infinity)) {
            cost.set(n, v);
            back.set(n, c);
            open.push([v, n]);
          }
        }
      }
    }
  }
  /* их «zones» → наши беды: [{ k, n, pts — контур в долях листа }], самые большие первыми; остальные виды у нас не живут */
  function woes(m, out) {
    const res = [];
    for (const z of m.zones || []) {
      const k = WOE.find(q => q[1].test(`${z?.type} ${z?.name}`))?.[0],
        P = (k && m.p ? z.cells || [] : []).map(c => m.p[c]).filter(Boolean).map(p => out(p[0], p[1]));
      if (P.length < 4) continue;
      const cx = P.reduce((s, p) => s + p[0], 0) / P.length,
        cy = P.reduce((s, p) => s + p[1], 0) / P.length,
        turn = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]),
        half = list => list.reduce((h, p) => { while (h.length > 1 && turn(h[h.length - 2], h[h.length - 1], p) <= 0) h.pop(); h.push(p); return h; }, []).slice(0, -1);
      P.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
      const pts = [...half(P), ...half(P.reverse())].map(([x, y]) => { // клетка — не точка: контур на полклетки шире
        const d = Math.hypot(x - cx, y - cy) || 1;
        return [clamp((x + ((x - cx) / d) * 9) / MW), clamp((y + ((y - cy) / d) * 9) / MH)];
      });
      if (pts.length > 2) res.push({ k, n: plain(z.name).slice(0, 60), pts, size: P.length });
    }
    return res.sort((a, b) => b.size - a.size).slice(0, 12);
  }
  function join(w) {
    const P = w.places.filter(p => !p.hidden);
    P.slice(1).forEach((p, n) => {
      const q = P.slice(0, n + 1).sort((a, b) => Math.hypot(a.x - p.x, a.y - p.y) - Math.hypot(b.x - p.x, b.y - p.y))[0];
      if (Math.hypot(q.x - p.x, q.y - p.y) < 360) w.roads.push({ a: q.id, b: p.id });
    });
  }
  /* самое просторное место моря: [x, y, запас до берега] */
  function middle(w, f, m, out) {
    const land = Uint8Array.from(w.H, h => (h > 0 ? 1 : 0)),
      far = MAP.edt(land, 0);
    const id = f.i,
      at = m.g.f ? null : 1;
    let best = null;
    m.g.points.forEach((p, i) => {
      if (m.g.h[i] >= SEA) return;
      if (at === null && m.g.f[i] !== undefined && m.g.features && !same(m, i, id)) return;
      const [x, y] = out(p[0], p[1]);
      if (x < 250 || x > MW - 250 || y < 80 || y > MH - 90) return;
      const d = far[clamp((y / CELL) | 0, 0, GH - 1) * GW + clamp((x / CELL) | 0, 0, GW - 1)];
      if (!best || d > best[2]) best = [x, y, d];
    });
    return best && best[2] > 34 && w.names.every(n => Math.hypot(n.x - best[0], n.y - best[1]) > 150) ? best : null;
  }
  /* номера морей в двух их сетках разные: сверяем по первой клетке */
  function same(m, i, id) {
    if (!m.seaOf) {
      m.seaOf = new Map();
      if (m.p) {
        const find = new Map(m.g.points.map((p, n) => [p[0] + ',' + p[1], n]));
        for (const f of m.features) if (f && f.type !== 'island') m.seaOf.set(f.i, m.g.f[find.get(String(m.p[f.firstCell]))]);
      }
    }
    return m.seaOf.get(id) === m.g.f[i];
  }

  /* ---------- запись ---------- */
  function write(w) {
    const W = MW,
      H = MH,
      sp = r2(Math.sqrt((W * H) / 30000)),
      nx = Math.floor((W + 0.5 * sp - 1e-10) / sp),
      ny = Math.floor((H + 0.5 * sp - 1e-10) / sp),
      rnd = rng(w.seed || 1),
      jit = () => (rnd() * 2 - 1) * (sp / 2) * 0.9;
    const points = [],
      boundary = [];
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) points.push([Math.min(r2((i + 0.5) * sp + jit()), W), Math.min(r2((j + 0.5) * sp + jit()), H)]);
    {
      const o = Math.round(-sp),
        bw = W - o * 2,
        bh = H - o * 2,
        a = Math.ceil(bw / (sp * 2)) - 1,
        b = Math.ceil(bh / (sp * 2)) - 1;
      for (let i = 0.5; i < a; i++) {
        const x = Math.ceil((bw * i) / a + o);
        boundary.push([x, o], [x, bh + o]);
      }
      for (let i = 0.5; i < b; i++) {
        const y = Math.ceil((bh * i) / b + o);
        boundary.push([o, y], [bw + o, y]);
      }
    }
    const n = points.length,
      C = cells(points, boundary),
      g = { spacing: sp, cellsX: nx, cellsY: ny, boundary, points };
    g.h = points.map(p => {
      const h = w.h(p[0], p[1]),
        v = Math.round(along(h, 1, 0));
      return h < 0 ? Math.min(19, v) : Math.max(20, v);
    });
    /* моря, озёра, острова на их сетке */
    const spread = (c, b, h, total, coast) => {
      const f = new Int32Array(total),
        t = new Int8Array(total),
        list = [0];
      for (let from = 0; from < total; from++) {
        if (f[from]) continue;
        const id = list.length,
          land = h[from] >= SEA,
          q = [from];
        let border = false,
          size = 0;
        f[from] = id;
        while (q.length) {
          const i = q.pop();
          size++;
          if (b[i]) border = true;
          for (const j of c[i]) {
            const l = h[j] >= SEA;
            if (l === land) {
              if (!f[j]) {
                f[j] = id;
                q.push(j);
              }
            } else {
              t[i] = land ? 1 : -1;
              t[j] = land ? -1 : 1;
            }
          }
        }
        list.push({ i: id, land, border, type: land ? 'island' : border ? 'ocean' : 'lake', from, size });
      }
      const wave = (start, inc, lim) => {
        let ring = [];
        for (let i = 0; i < total; i++) if (t[i] === start - inc) ring.push(i);
        for (let v = start; ring.length && v !== lim; v += inc) {
          const nextRing = [];
          for (const i of ring)
            for (const j of c[i])
              if (!t[j]) {
                t[j] = v;
                nextRing.push(j);
              }
          ring = nextRing;
        }
      };
      if (coast) wave(2, 1, 127);
      wave(-2, -1, -10);
      return { f, t, list };
    };
    const G = spread(C.c, C.b, g.h, n, false);
    g.f = G.f;
    g.t = G.t;
    g.features = G.list;
    const D = coastal(g, C, sp * sp),
      pn = D.p.length,
      Q = cells(D.p, boundary),
      ph = D.of.map(i => g.h[i]),
      S = spread(Q.c, Q.b, ph, pn, true);
    const at = D.of.map(i => points[i]),
      fill = f => Array.from({ length: pn }, (_, i) => (ph[i] >= SEA ? f(at[i][0], at[i][1], i) : 0));
    const biome = fill((x, y) => theirs(w.at(w.B, x, y), w.at(w.K, x, y), w.at(w.F, x, y)));
    const realms = MAP.realms(w),
      state = realms ? fill((x, y) => w.at(realms.own, x, y) + 1) : new Array(pn).fill(0);
    /* ближайшая клетка — та же, что найдут они: рвётся только в глубоком море, где клеток нет */
    const look = bins(D.p, sp * 2);
    const cellAt = (x, y, ok) => {
      let b = -1,
        bd = 1e9;
      look(x, y, (i, d) => {
        if (d < bd && (!ok || ok(i))) {
          bd = d;
          b = i;
        }
      });
      return b;
    };
    /* города и деревни — их «burgs», остальные места — метки со значком */
    const PEOPLE = { city: [18, 'city'], port: [9, 'town'], castle: [3, 'fort'], village: [1.2, 'village'] },
      ICON = { tower: ['🗼', 'lighthouses'], temple: ['⛪', 'temples'], ruins: ['🏛️', 'ruins'], dungeon: ['🗝️', 'dungeons'], camp: ['⛺', 'camps'], danger: ['☠️', 'dangers'], treasure: ['💎', 'treasures'], poi: ['📍', 'places'] };
    const burgs = [0],
      taken = new Set(),
      burgAt = new Map(),
      marks = [],
      coa = () => ({ t1: 'azure', charges: [], shield: 'heater' });
    for (const p of w.places) {
      let x = r2(p.x),
        y = r2(p.y);
      const who = PEOPLE[p.k];
      if (!who) {
        marks.push({ icon: ICON[p.k]?.[0] || '📍', type: ICON[p.k]?.[1] || 'places', dx: 50, px: 12, x, y, cell: Math.max(0, cellAt(x, y)), i: marks.length, name: p.t || '', tags: [], note: p.note || '' });
        continue;
      }
      const c = cellAt(x, y, i => ph[i] >= SEA && !taken.has(i));
      if (c < 0) continue;
      if (c !== cellAt(x, y)) [x, y] = D.p[c]; // место у самой воды или в занятой клетке — на соседнюю
      taken.add(c);
      burgAt.set(p.id, burgs.length);
      const wet = Q.c[c].find(j => ph[j] < SEA);
      burgs.push({
        cell: c,
        x,
        y,
        i: burgs.length,
        state: state[c],
        culture: 1,
        feature: S.f[c],
        capital: 0,
        tags: [],
        ...(p.k === 'port' && wet !== undefined ? { port: S.f[wet] } : { port: 0 }),
        population: who[0] * (p.cap ? 1.8 : 1),
        type: p.k === 'port' ? 'Naval' : 'Generic',
        coa: coa(),
        citadel: p.k === 'castle' || p.cap ? 1 : 0,
        plaza: p.k === 'city' || p.k === 'port' ? 1 : 0,
        walls: p.k === 'city' || p.k === 'castle' ? 1 : 0,
        shanty: 0,
        temple: p.k === 'city' ? 1 : 0,
        group: who[1],
        name: p.t || 'Город',
        treasury: 0,
        product: 0,
        production: [],
        pollTaxPaid: 0,
      });
    }
    /* страны: у каждой — столица (самый большой город) и серединка для подписи */
    const economy = () => ({ salesTax: 0.05, pollTax: 0.05, marketFee: 0, adjustments: [], budget: { court: 20, administration: 25, infrastructure: 25, military: 30, corruption: 5 }, collected: 0, spent: { court: 0, administration: 0, infrastructure: 0, military: 0 }, pocketed: 0, treasury: 0, tariffs: [] });
    const states = [{ i: 0, name: 'Neutrals', economy: economy(), tags: [], neighbors: [], urban: 0, rural: 0, burgs: 0, area: 0, cells: 0, provinces: [], diplomacy: [], military: [] }];
    const lands = realms ? realms.lands : [],
      count = lands.length + 1;
    lands.forEach((l, k) => {
      const i = k + 1,
        mine = [];
      for (let c = 0; c < pn; c++) if (state[c] === i) mine.push(c);
      const own = burgs.filter(b => b && b.state === i).sort((a, b) => b.population - a.population),
        name = (l.t || 'Страна').replace(/^Земли: /, '');
      if (own[0]) {
        own[0].capital = 1;
        own[0].group = 'capital';
      }
      const c = mine.length ? core(mine, state, Q, D.p) : 0;
      states.push({
        i,
        name,
        expansionism: 1,
        capital: own[0] ? own[0].i : 0,
        type: 'Generic',
        center: own[0] ? own[0].cell : c,
        culture: 1,
        coa: coa(),
        economy: economy(),
        tags: [],
        pole: D.p[c].map(Math.round),
        neighbors: [...new Set(mine.flatMap(q => Q.c[q].map(z => state[z])).filter(z => z && z !== i))],
        color: l.c || LANDS[k % LANDS.length],
        diplomacy: Array.from({ length: count }, (_, z) => (!z || z === i ? 'x' : 'Neutral')),
        urban: 0,
        rural: mine.length,
        burgs: own.length,
        area: Math.round(mine.length * sp * sp),
        cells: mine.length,
        form: 'Monarchy',
        formName: 'Kingdom',
        fullName: name,
        alert: 1,
        provinces: [],
        military: [],
        ...(mine.length ? {} : { removed: true }),
      });
    });
    const burgOf = new Array(pn).fill(0);
    burgs.forEach(b => b && (burgOf[b.cell] = b.i));
    /* реки: по клеткам от истока к устью, путь — наш */
    const river = new Array(pn).fill(0),
      flux = new Array(pn).fill(0),
      conf = new Array(pn).fill(0),
      rivers = [];
    /* путь → клетки одна за другой, без пропусков, и по точке в каждой */
    const trace = (line, end) => {
      const cs = [],
        ps = [];
      let far = 1e9;
      for (let i = 0; i < line.length; i++) {
        const a = line[i],
          b = line[i + 1] || a,
          n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / (sp * 0.12)));
        for (let k = 0; k < n; k++) {
          const x = r2(mix(a[0], b[0], k / n)),
            y = r2(mix(a[1], b[1], k / n)),
            c = cellAt(x, y);
          if (c < 0) continue;
          const d = d2(x, y, D.p[c][0], D.p[c][1]);
          if (c === cs[cs.length - 1]) {
            if (d < far) {
              far = d;
              ps[ps.length - 1] = [x, y];
            }
            continue;
          }
          const was = cs.indexOf(c);
          if (was >= 0) {
            cs.length = ps.length = was + 1; // петля в одну клетку: срезать
            far = d2(...ps[was], D.p[c][0], D.p[c][1]);
            continue;
          }
          cs.push(c);
          ps.push([x, y]);
          far = d;
          if (end && end(c)) return [cs, ps];
        }
      }
      return [cs, ps];
    };
    w.rivers.forEach((r, k) => {
      if (!r.p) return;
      const id = k + 1,
        [cs, ps] = trace(r.p, c => ph[c] < SEA || river[c]);
      if (cs.length < 3) return;
      const last = cs[cs.length - 1],
        up = ph[last] >= SEA && river[last] ? river[last] : id;
      cs.forEach((c, i) => {
        if (ph[c] < SEA) return;
        if (river[c]) conf[c] = 1;
        else river[c] = id;
        flux[c] = Math.max(flux[c], Math.round(40 + (i * (r.w || 3) * 60) / Math.sqrt(cs.length)));
      });
      let len = 0;
      for (let i = 1; i < ps.length; i++) len += Math.hypot(ps[i][0] - ps[i - 1][0], ps[i][1] - ps[i - 1][1]);
      const mouth = cs[cs.length - 2];
      rivers.push({ i: id, source: cs[0], mouth, discharge: flux[mouth], length: r2(len), width: r2((r.w || 3) / 4), widthFactor: 1.2, sourceWidth: 0.2, parent: up, cells: cs, points: ps, group: 'regular', tags: [], basin: up === id ? id : rivers.find(q => q.i === up)?.basin || up, type: 'River', name: r.t || 'Река' });
    });
    /* дороги: суша — «roads», море — «searoutes» */
    const routes = [],
      links = {};
    const way = (group, line, ends) => {
      const full = [...(ends[0] ? [[ends[0].x, ends[0].y]] : []), ...line.slice(ends[0] ? 1 : 0, ends[1] ? -1 : undefined), ...(ends[1] ? [[ends[1].x, ends[1].y]] : [])],
        [cs, ps] = trace(full);
      for (const b of ends) {
        const q = b ? cs.indexOf(b.cell) : -1;
        if (q >= 0) ps[q] = [b.x, b.y];
      }
      if (cs.length < 2) return;
      const id = routes.length;
      routes.push({ i: id, group, feature: S.f[cs[cs.length >> 1]], points: ps.map((p, i) => [...p, cs[i]]), tags: [], name: '' });
      for (let i = 1; i < cs.length; i++) {
        (links[cs[i - 1]] ||= {})[cs[i]] = id;
        (links[cs[i]] ||= {})[cs[i - 1]] = id;
      }
    };
    for (const r of w.roads) {
      const from = burgs[burgAt.get(r.b)],
        to = burgs[burgAt.get(r.a)],
        parts = r.runs || [];
      parts.forEach(([sea, line], i) => way(sea ? 'searoutes' : 'roads', line, [i ? null : from, i === parts.length - 1 ? to : null]));
    }
    const features = [0, ...S.list.slice(1).map(f => outline(f, S, Q, pn))];
    for (const q of w.names) {
      const c = q.k === 'sea' ? cellAt(q.x, q.y) : -1,
        f = c >= 0 ? features[S.f[c]] : features.find(z => z && z.type === 'ocean');
      if (q.k === 'sea' && f && f.type !== 'island' && !f.own) ((f.name = q.t), (f.own = 1));
    }
    let isle = 0;
    for (const f of features) {
      if (!f) continue;
      delete f.own;
      if (!f.name) f.name = f.type === 'island' ? (isle++ ? 'Остров ' + isle : w.title || 'Земля') : f.type === 'lake' ? 'Озеро' : 'Море';
    }
    const added = w.names.map((q, i) => ({ i: i + 1, x: r2(q.x), y: r2(q.y), label: { text: q.t, group: 'added' } }));
    const temp = points.map((p, i) => Math.round(clamp(mix(-8, 27, p[1] / H) - Math.max(0, g.h[i] - 40) * 0.35, -60, 60))),
      wetness = points.map((p, i) => [12, 7, 2, 30, 8, 6, 4, 6][w.at(w.B, p[0], p[1])] + Math.round(w.at(w.F, p[0], p[1]) * 14)),
      zero = new Array(pn).fill(0).join(',');
    const L = new Array(57).fill(''),
      js = JSON.stringify,
      day = new Date().toISOString().slice(0, 10);
    L[0] = [VERSION, 'File can be loaded in azgaar.github.io/Fantasy-Map-Generator', day, w.seed, W, H, Date.now()].join('|');
    L[1] = js({ seed: String(w.seed), graph: { width: W, height: H, points: 30000, sampling: 'square', jitter: 0.9 }, lore: { name: w.title || 'Карта', description: '' }, units: { distance: { unit: 'mi', scale: Math.max(0.01, r2(w.miles / W)) } }, labels: { groups: LABELS.map(([name, type, , max]) => ({ name, type, ...(type === 'river' || type === 'route' ? { layerDependency: type + 's' } : {}), zoom: { min: /river|route|hamlet/.test(name) ? 4 : null, max }, ...(/river|route|province|added|state|town/.test(name) ? { isDefault: true } : {}) })) } });
    L[5] = `<svg id="map" xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}"></svg>`;
    L[6] = js({ spacing: sp, cellsX: nx, cellsY: ny, boundary, points, features: g.features.map(f => f && { i: f.i, land: f.land, border: f.border, type: f.type }) });
    L[7] = g.h.join(',');
    L[8] = wetness.join(',');
    L[9] = Array.from(g.f).join(',');
    L[10] = Array.from(g.t).join(',');
    L[11] = temp.join(',');
    L[12] = js(features);
    const home = burgs[1] ? burgs[1].cell : Math.max(0, ph.findIndex(h => h >= SEA)),
      folks = w.folks.length ? w.folks : [{ id: 0, t: 'Народ', c: '#fdb462' }],
      nth = (list, L) => fill((x, y) => list.findIndex(l => l.id === w.at(w[L], x, y)) + 1),
      culture = w.folks.length ? nth(w.folks, 'P') : fill(() => 1),
      faith = nth(w.faiths, 'R'),
      core1 = (a, i) => { const c = a.indexOf(i + 1); return c < 0 ? home : c; };
    L[13] = js([
      { name: 'Wildlands', i: 0, base: 'english', origins: [null], shield: 'round', type: 'Generic', tags: [] },
      ...folks.map((l, i) => ({ name: l.t || 'Народ', i: i + 1, base: 'ruthenian', shield: 'heater', center: core1(culture, i), color: l.c, type: 'Generic', expansionism: 1, origins: [0], code: (l.t || 'На').slice(0, 2), tags: [] })),
    ]);
    L[14] = js(states);
    L[15] = js(burgs);
    L[16] = biome.join(',');
    L[17] = burgOf.join(',');
    L[18] = conf.join(',');
    L[19] = culture.join(',');
    L[20] = flux.join(',');
    L[21] = fill(() => 1).join(',');
    L[22] = river.join(',');
    L[24] = fill((x, y, i) => (burgOf[i] ? 60 : 12)).join(',');
    L[25] = state.join(',');
    L[26] = faith.join(',');
    L[27] = L[40] = L[44] = L[54] = L[55] = zero;
    L[29] = js([{ name: 'No religion', i: 0, origins: null, tags: [] }, ...w.faiths.map((l, i) => ({ name: l.t || 'Вера', i: i + 1, type: 'Organized', form: 'Polytheism', culture: 1, center: core1(faith, i), deity: '', expansion: 'global', expansionism: 1, color: l.c, code: (l.t || 'Ве').slice(0, 2), origins: [0], tags: [] }))]);
    L[30] = '[0]';
    L[32] = js(rivers);
    L[34] = '[]';
    L[35] = js(marks);
    L[36] = js(links);
    L[37] = js(routes);
    L[47] = js(added);
    L[48] = js(styles());
    for (const i of [38, 39, 42, 43, 46, 49, 52, 53, 56]) L[i] = '[]';
    return L.join('\r\n');
  }
  /* вид подписей и значков у них: городов у нас мало, поэтому они крупнее обычного и видны сразу */
  const LABELS = [ // название, вид, размер букв, до какого приближения видно, размер значка
    ['river', 'river', 1.5, 40],
    ['route', 'route', 1.5, 40],
    ['hamlet', 'burg', 6, 60, 1],
    ['village', 'burg', 9, 40, 2],
    ['trading_post', 'burg', 8, 60, 1.6],
    ['caravanserai', 'burg', 8, 60, 1.6],
    ['monastery', 'burg', 8, 60, 1.6],
    ['fort', 'burg', 10, 60, 2.2],
    ['town', 'burg', 10, 30, 2.2],
    ['city', 'burg', 12, 25, 2.6],
    ['capital', 'burg', 14, 25, 3.2],
    ['province', 'province', 8, 15],
    ['added', 'added', 15, 5.5],
    ['state', 'state', 22, 4.5],
  ];
  function styles() {
    const none = { 'fill-opacity': null, 'stroke-opacity': null, 'stroke-dasharray': null, 'stroke-linecap': null, 'stroke-linejoin': null },
      pen = { opacity: 1, fill: '#ffffff', stroke: '#3e3e4b', 'stroke-width': 1.2, filter: null },
      icon = { fort: 'square', capital: 'square', monastery: 'cross', caravanserai: 'triangle', trading_post: 'triangle' },
      towns = LABELS.filter(q => q[1] === 'burg');
    return {
      burgIcons: {
        options: { zoomSize: 'natural' },
        groups: Object.fromEntries(
          towns.map(([n, , , , size]) => [
            n,
            { groups: { icons: { attrs: { ...none, ...pen, 'fill-opacity': 0.7 }, options: { size, icon: 'burgs-atlas-' + (icon[n] || 'circle') } }, anchors: { attrs: { ...none, ...pen }, options: { size, icon: 'ports-anchor' } } } },
          ]),
        ),
      },
      labels: {
        options: { zoomSize: 'arithmetic' },
        groups: Object.fromEntries(
          LABELS.map(([n, type, size]) => [
            n,
            { attrs: { ...none, opacity: 1, fill: '#3e3e4b', stroke: '#3a3a3a', 'stroke-width': 0, 'font-family': 'Georgia', 'font-size': size + '%', 'font-style': null, 'font-weight': null, 'text-decoration': null, 'letter-spacing': 0, style: 'text-shadow: white 0px 0px 4px' + (type === 'burg' ? '; transform: translate(0em, -0.5em)' : ''), filter: null } },
          ]),
        ),
      },
    };
  }
  /* серединка страны: клетка дальше всех от границы */
  function core(mine, state, Q, p) {
    const id = state[mine[0]],
      seen = new Map();
    let ring = mine.filter(c => Q.b[c] || Q.c[c].some(j => state[j] !== id)),
      last = mine[0];
    ring.forEach(c => seen.set(c, 1));
    while (ring.length) {
      const mx = ring.reduce((s, c) => s + p[c][0], 0) / ring.length,
        my = ring.reduce((s, c) => s + p[c][1], 0) / ring.length;
      last = ring.reduce((a, c) => (d2(p[c][0], p[c][1], mx, my) < d2(p[a][0], p[a][1], mx, my) ? c : a));
      const go = [];
      for (const c of ring)
        for (const j of Q.c[c])
          if (state[j] === id && !seen.has(j)) {
            seen.set(j, 1);
            go.push(j);
          }
      ring = go;
    }
    return last;
  }
  /* остров или озеро: кольцо углов по берегу, как его ждёт их загрузчик */
  function outline(f, S, Q, total) {
    const ocean = f.type === 'ocean',
      out = { i: f.i, type: f.type, land: f.land, border: f.border, cells: f.size, firstCell: f.from, vertices: [], area: 0, shoreline: [], height: 0, tags: [], name: '' };
    if (ocean) return { ...out, subtype: f.size > total / 25 ? 'ocean' : 'sea' };
    const mine = c => S.f[c] === f.i,
      other = c => S.f[c] !== f.i,
      edge = c => Q.b[c] || Q.c[c].some(other);
    let c = f.from;
    if (!edge(c)) for (c = 0; c < total && !(mine(c) && edge(c)); c++);
    out.firstCell = c;
    const from = Q.v[c].find(v => Q.tp(v).some(other));
    if (from !== undefined) {
      const ring = [];
      let v = from;
      for (let k = 0; (!k || v !== from) && k < 60000; k++) {
        const was = ring[ring.length - 1],
          now = v;
        ring.push(now);
        const [x, y, z] = Q.tp(now).map(mine),
          [p, q, r] = Q.tv(now);
        if (p !== was && x !== y) v = p;
        else if (q !== was && y !== z) v = q;
        else if (r !== was && x !== z) v = r;
        if (v < 0 || v === now) break;
      }
      let a = 0;
      ring.forEach((v0, i) => {
        const p = Q.at(ring[(i || ring.length) - 1]),
          q = Q.at(v0);
        a += p[1] * q[0] - p[0] * q[1];
      });
      if (f.type === 'lake' && a > 0) ring.reverse();
      out.vertices = ring;
      out.area = Math.round(Math.abs(a / 2));
    }
    if (f.type === 'lake') {
      out.shoreline = [...new Set(out.vertices.flatMap(v => Q.tp(v).filter(q => q < total && S.f[q] !== f.i)))];
      return { ...out, subtype: 'freshwater', group: 'freshwater', height: 20, flux: f.size * 3, temp: 12, evaporation: 1, outlet: 0 };
    }
    const inLake = Q.c[c].some(j => S.list[S.f[j]].type === 'lake');
    return { ...out, subtype: inLake ? 'lake_island' : f.size > total / 10 ? 'continent' : f.size > total / 1000 ? 'island' : 'isle', group: inLake ? 'lake_island' : 'sea_island' };
  }

  window.AZGAAR = { read, write, cells, coastal, version: VERSION };
})();
