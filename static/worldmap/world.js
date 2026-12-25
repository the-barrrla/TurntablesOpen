/* Нарисованная карта: мир как данные. Высоты, биомы, леса, страны — слоями на сетке 400×250; реки, дороги, каньоны,
   места, подписи и штампы — списками. Рисует его static/worldmap/draw.js и styles.js: стиль мир не меняет, поэтому одну
   карту можно показать в любом виде. Кисти, поиск пути рек и дорог, случайный мир, вырезать и передвинуть кусок — здесь.

   Единицы — 1600×1000 на всю карту, клетка сетки — 4. Высота H: 0 — берег, меньше — море, 1 ≈ 4800 футов.
   Местность по точке (terr) считает и сервер: turntables/world_map.py, terrain_at — правила менять в обоих местах.
   Хранение: pack() → двоичный файл (заголовок JSON + слои), unpack() обратно. */
(() => {
  'use strict';
  const MW = 1600,
    MH = 1000,
    CELL = 4,
    GW = MW / CELL,
    GH = MH / CELL,
    N = GW * GH,
    RW = GW / 2,
    RH = GH / 2,
    FEET = 4800;

  /* ---------- числа и шум ---------- */
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v),
    mix = (a, b, t) => a + (b - a) * t;
  const ss = (a, b, v) => {
    const t = clamp((v - a) / (b - a));
    return t * t * (3 - 2 * t);
  };
  const hash = (x, y, s = 0) => {
    let h = Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263) + Math.imul(s | 0, 1274126177);
    h = Math.imul(h ^ (h >>> 13), 1274126177);
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  };
  const rng = s => {
    let a = (s * 2654435761) >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };
  function vn(x, y, s) {
    // плавный шум, −1…1
    const xi = Math.floor(x),
      yi = Math.floor(y),
      u = x - xi,
      v = y - yi,
      a = u * u * (3 - 2 * u),
      b = v * v * (3 - 2 * v);
    return mix(mix(hash(xi, yi, s), hash(xi + 1, yi, s), a), mix(hash(xi, yi + 1, s), hash(xi + 1, yi + 1, s), a), b) * 2 - 1;
  }
  function fbm(x, y, o, s) {
    // облака: несколько слоёв шума
    let r = 0,
      a = 0.5,
      n = 0;
    for (let k = 0; k < o; k++) {
      r += vn(x, y, s + k * 17) * a;
      n += a;
      a *= 0.5;
      const t = x * 1.6 + y * 1.2;
      y = y * 1.6 - x * 1.2;
      x = t;
    }
    return r / n;
  }
  function ridged(x, y, o, s) {
    // хребты: острые гребни
    let r = 0,
      a = 0.5,
      n = 0,
      p = 1;
    for (let k = 0; k < o; k++) {
      const v = 1 - Math.abs(vn(x, y, s + k * 13));
      r += v * v * a * p;
      n += a;
      p = clamp(v * v * 1.3);
      a *= 0.5;
      const t = x * 1.6 + y * 1.2;
      y = y * 1.6 - x * 1.2;
      x = t;
    }
    return r / n;
  }

  const BIOMES = [
    ['meadow', 'Луга'],
    ['steppe', 'Степь'],
    ['desert', 'Пустыня'],
    ['swamp', 'Болото'],
    ['tundra', 'Тундра'],
    ['snow', 'Снега'],
    ['waste', 'Пустоши'],
    ['blight', 'Проклятая земля'],
  ];
  const WOODS = [
    ['leaf', 'Лиственный'],
    ['pine', 'Хвойный'],
    ['jungle', 'Джунгли'],
    ['dead', 'Мёртвый'],
  ];
  /* места: те же виды, что в app.py, MAP_KINDS */
  const KINDS = [
    ['city', 'Город'],
    ['village', 'Деревня'],
    ['port', 'Порт'],
    ['castle', 'Крепость'],
    ['tower', 'Башня'],
    ['temple', 'Храм'],
    ['ruins', 'Руины'],
    ['dungeon', 'Подземелье'],
    ['camp', 'Лагерь'],
    ['danger', 'Опасность'],
    ['treasure', 'Сокровище'],
    ['poi', 'Место'],
  ];
  const NAMES = [
    ['sea', 'Море'],
    ['mount', 'Горы'],
    ['wood', 'Лес'],
    ['land', 'Край'],
  ];
  const LANDS = ['#c9584a', '#4f86b8', '#7fa650', '#d6a23e', '#8d6bb0', '#4fa394', '#b5713c', '#c76b98', '#6c7a89', '#a3a33e'];
  const LISTS = ['places', 'names', 'rivers', 'roads', 'cuts', 'cross', 'stamps', 'volcs', 'lands', 'folks', 'faiths'];
  const LOOK = { decor: 1, fields: 1, borders: 0, labels: 1 }; // что показывать на карте

  class World {
    constructor() {
      this.H = new Float32Array(N).fill(-0.45);
      this.B = new Uint8Array(N);
      this.F = new Float32Array(N);
      this.K = new Uint8Array(N);
      this.O = new Uint8Array(N); // чья земля: 0 — ничья, иначе id страны из lands
      this.P = new Uint8Array(N); // кто живёт: id народа из folks
      this.R = new Uint8Array(N); // во что верят: id веры из faiths (оба слоя — folks.js)
      for (const k of LISTS) this[k] = [];
      this.title = '';
      this.sea = 0;
      this.miles = 640;
      this.seed = 1;
      this.look = { ...LOOK };
    }
    h(x, y) {
      const i = clamp(Math.round(x / CELL - 0.5), 0, GW - 1),
        j = clamp(Math.round(y / CELL - 0.5), 0, GH - 1);
      return this.H[j * GW + i] - this.sea;
    }
    at(a, x, y) {
      const i = clamp(Math.floor(x / CELL), 0, GW - 1),
        j = clamp(Math.floor(y / CELL), 0, GH - 1);
      return a[j * GW + i];
    }
    snap() {
      const s = {
        H: this.H.slice(),
        B: this.B.slice(),
        F: this.F.slice(),
        K: this.K.slice(),
        O: this.O.slice(),
        P: this.P.slice(),
        R: this.R.slice(),
        sea: this.sea,
        title: this.title,
        miles: this.miles,
        look: { ...this.look },
      };
      for (const k of LISTS) s[k] = this[k].map(q => ({ ...q }));
      return s;
    }
    back(s) {
      Object.assign(this, s, { H: s.H.slice(), B: s.B.slice(), F: s.F.slice(), K: s.K.slice(), O: s.O.slice(), P: s.P.slice(), R: s.R.slice(), look: { ...s.look } });
      for (const k of LISTS) this[k] = s[k].map(q => ({ ...q }));
    }
    place(id) {
      return this.places.find(p => p.id === id);
    }
  }

  /* ---------- файл мира ---------- */
  const MAGIC = 'TMAP1\n',
    HK = 20000;
  const round = v =>
    Array.isArray(v)
      ? v.map(round)
      : typeof v === 'number'
        ? Math.round(v * 100) / 100
        : v && typeof v === 'object'
          ? Object.fromEntries(
              Object.entries(v)
                .filter(q => q[1] != null)
                .map(([k, q]) => [k, round(q)]),
            )
          : v;
  function pack(w) {
    const kin = w.folks.length || w.faiths.length ? 8 : 6; // байт на клетку: народы и веры пишутся, только когда они есть
    const head = {
      v: 1,
      gw: GW,
      gh: GH,
      layers: ['H:i16', 'B:u8', 'F:u8', 'K:u8', 'O:u8', ...(kin > 6 ? ['P:u8', 'R:u8'] : [])],
      title: w.title,
      sea: round(w.sea),
      miles: w.miles,
      seed: w.seed,
      look: w.look,
    };
    for (const k of LISTS) head[k] = round(w[k].map(({ runs, ...q }) => q));
    const js = new TextEncoder().encode(JSON.stringify(head)),
      pad = (2 - ((MAGIC.length + 4 + js.length) % 2)) % 2,
      off = MAGIC.length + 4 + js.length + pad;
    const buf = new ArrayBuffer(off + N * kin),
      u = new Uint8Array(buf),
      dv = new DataView(buf);
    for (let i = 0; i < MAGIC.length; i++) u[i] = MAGIC.charCodeAt(i);
    dv.setUint32(MAGIC.length, js.length + pad, true);
    u.set(js, MAGIC.length + 4);
    if (pad) u[off - 1] = 32;
    for (let i = 0; i < N; i++) dv.setInt16(off + i * 2, Math.round(clamp(w.H[i], -1.5, 1.5) * HK), true);
    u.set(w.B, off + N * 2);
    for (let i = 0; i < N; i++) u[off + N * 3 + i] = Math.round(clamp(w.F[i]) * 255);
    u.set(w.K, off + N * 4);
    u.set(w.O, off + N * 5);
    if (kin > 6) {
      u.set(w.P, off + N * 6);
      u.set(w.R, off + N * 7);
    }
    return buf;
  }
  function unpack(buf) {
    const u = new Uint8Array(buf),
      dv = new DataView(buf);
    if (String.fromCharCode(...u.slice(0, MAGIC.length)) !== MAGIC) throw new Error('Это не файл карты.');
    const len = dv.getUint32(MAGIC.length, true),
      off = MAGIC.length + 4 + len,
      d = JSON.parse(new TextDecoder().decode(u.subarray(MAGIC.length + 4, off))),
      w = new World();
    if (d.gw !== GW || d.gh !== GH || u.length < off + N * 6) throw new Error('Файл карты повреждён.');
    for (let i = 0; i < N; i++) {
      w.H[i] = dv.getInt16(off + i * 2, true) / HK;
      w.F[i] = u[off + N * 3 + i] / 255;
    }
    w.B.set(u.subarray(off + N * 2, off + N * 3));
    w.K.set(u.subarray(off + N * 4, off + N * 5));
    w.O.set(u.subarray(off + N * 5, off + N * 6));
    if (d.layers?.includes('P:u8') && u.length >= off + N * 8) {
      w.P.set(u.subarray(off + N * 6, off + N * 7));
      w.R.set(u.subarray(off + N * 7, off + N * 8));
    }
    for (const k of LISTS) w[k] = Array.isArray(d[k]) ? d[k] : [];
    w.title = d.title || '';
    w.veil = !!d.veil; // название скрыто от игроков: на картинке его нет
    w.sea = +d.sea || 0;
    w.miles = +d.miles || 640;
    w.seed = d.seed || 1;
    w.look = { ...LOOK, ...d.look };
    w.roads.forEach(r => runs(w, r));
    return w;
  }

  /* ---------- кисти: каждая меняет только данные ----------
   t — сила в середине (0…1), e — с рваным краем, s — нажим, o — выбор кисти (вид леса, биом, страна, высота начала) */
  const OPS = {
    land: (w, i, t, e, s) => {
      if (e > 0) {
        const v = 0.09 + 0.05 * vn((i % GW) / 9, ((i / GW) | 0) / 9, 5);
        if (w.H[i] - w.sea < v) w.H[i] = mix(w.H[i], v + w.sea, e * s);
      }
    },
    sea: (w, i, t, e, s) => {
      if (e > 0) w.H[i] = mix(w.H[i], Math.min(w.H[i], -0.3 + w.sea), e * s);
    },
    lake: (w, i, t, e, s) => {
      if (e > 0) w.H[i] = mix(w.H[i], Math.min(w.H[i], -0.07 + w.sea), e * s);
    },
    raise: (w, i, t, e, s) => {
      w.H[i] = Math.min(1.1, w.H[i] + t * s * 0.05);
    },
    lower: (w, i, t, e, s) => {
      w.H[i] = Math.max(-1, w.H[i] - t * s * 0.05);
    },
    smooth: (w, i, t, e, s, o) => {
      const x = i % GW,
        y = (i / GW) | 0;
      let a = 0,
        n = 0;
      for (let v = -2; v <= 2; v++)
        for (let u = -2; u <= 2; u++) {
          const X = x + u,
            Y = y + v;
          if (X >= 0 && Y >= 0 && X < GW && Y < GH) {
            a += o.src[Y * GW + X];
            n++;
          }
        }
      w.H[i] = mix(w.H[i], a / n, t * s * 0.8);
    },
    level: (w, i, t, e, s, o) => {
      w.H[i] = mix(w.H[i], o.h0, t * s * 0.5);
    },
    mount: (w, i, t, e, s) => {
      const x = i % GW,
        y = (i / GW) | 0,
        R = ridged(x / 13, y / 13, 4, 91),
        g = ss(0, 0.8, t + fbm(x / 15, y / 15, 3, 61) * 0.3),
        v = (0.34 + 0.7 * R) * g * (0.55 + 0.45 * s) + w.sea;
      if (g > 0.02 && v > w.H[i]) w.H[i] = mix(w.H[i], v, clamp(g * 3));
    },
    hills: (w, i, t, e, s) => {
      const x = i % GW,
        y = (i / GW) | 0,
        g = ss(0, 0.9, t + fbm(x / 18, y / 18, 3, 62) * 0.42),
        v = (0.15 + 0.22 * (fbm(x / 9, y / 9, 3, 31) * 0.5 + 0.5)) * g + w.sea;
      if (g > 0.02 && v > w.H[i]) w.H[i] = mix(w.H[i], v, clamp(g * 3));
    },
    wood: (w, i, t, e, s, o) => {
      if (e > 0 && w.H[i] > w.sea) {
        w.F[i] = Math.max(w.F[i], clamp(e * (0.4 + 0.6 * s)));
        w.K[i] = o.k;
      }
    },
    clear: (w, i, t, e) => {
      w.F[i] *= 1 - clamp(e * 1.5);
    },
    biome: (w, i, t, e, s, o) => {
      if (e > 0.35) w.B[i] = o.k;
    },
    own: (w, i, t, e, s, o) => {
      if (e > 0.3) w.O[i] = o.k;
    },
    folk: (w, i, t, e, s, o) => {
      if (e > 0.3) w.P[i] = o.k;
    },
    faith: (w, i, t, e, s, o) => {
      if (e > 0.3) w.R[i] = o.k;
    },
  };
  function brush(w, op, x, y, r, s = 1, o = {}) {
    const f = OPS[op],
      x0 = Math.max(0, Math.floor((x - r * 1.3) / CELL)),
      x1 = Math.min(GW - 1, Math.ceil((x + r * 1.3) / CELL)),
      y0 = Math.max(0, Math.floor((y - r * 1.3) / CELL)),
      y1 = Math.min(GH - 1, Math.ceil((y + r * 1.3) / CELL));
    if (op === 'smooth') o.src = w.H.slice();
    for (let j = y0; j <= y1; j++)
      for (let i = x0; i <= x1; i++) {
        const d = Math.hypot((i + 0.5) * CELL - x, (j + 0.5) * CELL - y) / r,
          t = clamp(1 - d),
          q = t * t * (3 - 2 * t);
        const e = d > 1.3 ? 0 : ss(0, 0.32, 1 - d + fbm(i / 11, j / 11, 3, 7) * 0.38 - 0.02);
        if (q > 0 || e > 0) f(w, j * GW + i, q, e, s, o);
      }
  }
  function stroke(w, op, pts, r, s, o) {
    for (let k = 0; k < pts.length; k++) {
      const a = pts[k],
        b = pts[k + 1] || a,
        n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / (r * 0.3)));
      for (let q = 0; q < n; q++) brush(w, op, mix(a[0], b[0], q / n), mix(a[1], b[1], q / n), r, s, { ...o });
    }
  }
  function volcano(w, x, y, r = 46) {
    const x0 = Math.max(0, ((x - r * 1.6) / CELL) | 0),
      x1 = Math.min(GW - 1, ((x + r * 1.6) / CELL) | 0),
      y0 = Math.max(0, ((y - r * 1.6) / CELL) | 0),
      y1 = Math.min(GH - 1, ((y + r * 1.6) / CELL) | 0);
    for (let j = y0; j <= y1; j++)
      for (let i = x0; i <= x1; i++) {
        const d = Math.hypot((i + 0.5) * CELL - x, (j + 0.5) * CELL - y) / r + vn(i / 4, j / 4, 3) * 0.08,
          k = j * GW + i;
        if (d > 1.5) continue;
        let v = 1.3 * Math.pow(clamp(1 - d / 1.5), 1.2) - 0.3;
        if (d < 0.2) v -= (0.2 - d) * 2.4;
        v += w.sea;
        if (v > w.H[k]) w.H[k] = v;
        if (d < 0.9) {
          w.F[k] *= 0.1;
          w.B[k] = 6;
        }
      }
    w.volcs.push({ x, y, r });
  }
  /* каньон прорезает землю, скала обрывает её по одну сторону: линия рисуется отдельно, рельеф меняется под ней */
  function carve(w, c) {
    for (const p of c.p)
      for (let j = -4; j <= 4; j++)
        for (let i = -4; i <= 4; i++) {
          const X = ((p[0] / CELL) | 0) + i,
            Y = ((p[1] / CELL) | 0) + j;
          if (X < 0 || Y < 0 || X >= GW || Y >= GH) continue;
          const k = Y * GW + X,
            d = Math.hypot(i, j) * CELL,
            h = w.H[k] - w.sea;
          if (h < 0.03 || d > c.w * 0.6 + 4) continue;
          w.H[k] = Math.max(w.sea + 0.03, Math.min(w.H[k], w.sea + Math.max(0.03, h * 0.55)));
          w.F[k] *= 0.2;
        }
  }

  /* ---------- вода течёт вниз: заливка впадин и спуск к морю ---------- */
  class Heap {
    constructor() {
      this.a = [];
    }
    push(k, v) {
      const a = this.a;
      a.push([k, v]);
      let i = a.length - 1;
      while (i) {
        const p = (i - 1) >> 1;
        if (a[p][0] <= a[i][0]) break;
        [a[p], a[i]] = [a[i], a[p]];
        i = p;
      }
    }
    pop() {
      const a = this.a,
        r = a[0],
        l = a.pop();
      if (a.length) {
        a[0] = l;
        let i = 0;
        for (;;) {
          let c = 2 * i + 1;
          if (c >= a.length) break;
          if (c + 1 < a.length && a[c + 1][0] < a[c][0]) c++;
          if (a[i][0] <= a[c][0]) break;
          [a[i], a[c]] = [a[c], a[i]];
          i = c;
        }
      }
      return r;
    }
    get n() {
      return this.a.length;
    }
  }
  const D8 = [
    [1, 0],
    [-1, 0],
    [0, 1],
    [0, -1],
    [1, 1],
    [-1, 1],
    [1, -1],
    [-1, -1],
  ];
  function coarse(w) {
    const a = new Float32Array(RW * RH);
    for (let j = 0; j < RH; j++)
      for (let i = 0; i < RW; i++) {
        let s = 0;
        for (let v = 0; v < 2; v++) for (let u = 0; u < 2; u++) s += w.H[(j * 2 + v) * GW + i * 2 + u];
        a[j * RW + i] = s / 4 - w.sea;
      }
    return a;
  }
  function wet(w) {
    // клетки, где уже течёт река
    const m = new Uint8Array(RW * RH);
    w.rivers.forEach(
      r =>
        r.p &&
        r.p.forEach(p => {
          const i = (p[0] / 8) | 0,
            j = (p[1] / 8) | 0;
          if (i >= 0 && j >= 0 && i < RW && j < RH) m[j * RW + i] = 1;
        }),
    );
    return m;
  }
  function flow(w) {
    const h = coarse(w),
      dir = new Int32Array(RW * RH).fill(-1),
      done = new Uint8Array(RW * RH),
      q = new Heap();
    for (let j = 0; j < RH; j++)
      for (let i = 0; i < RW; i++) {
        const k = j * RW + i;
        if (h[k] < -0.01 || !i || !j || i === RW - 1 || j === RH - 1) {
          done[k] = 1;
          q.push(h[k], k);
        }
      }
    while (q.n) {
      const [v, k] = q.pop(),
        x = k % RW,
        y = (k / RW) | 0;
      for (const [a, b] of D8) {
        const X = x + a,
          Y = y + b;
        if (X < 0 || Y < 0 || X >= RW || Y >= RH) continue;
        const m = Y * RW + X;
        if (done[m]) continue;
        done[m] = 1;
        dir[m] = k;
        q.push(Math.max(v + 0.0004 + hash(X, Y, 4) * 0.012, h[m]), m);
      }
    }
    return { h, dir };
  }
  function chaikin(p, n = 2) {
    // скруглить ломаную
    for (; n--;) {
      const q = [p[0]];
      for (let i = 0; i < p.length - 1; i++) {
        const a = p[i],
          b = p[i + 1];
        q.push([a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25], [a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75]);
      }
      q.push(p[p.length - 1]);
      p = q;
    }
    return p;
  }
  /* река с m (изгиб поправлен рукой) свой путь держит, остальные ищут его заново */
  function rivers(w) {
    if (!w.rivers.some(r => !r.m)) return;
    const { h, dir } = flow(w),
      used = new Set();
    w.rivers.forEach(r => r.m && r.p.forEach(p => used.add(((p[1] / 8) | 0) * RW + ((p[0] / 8) | 0))));
    for (const r of w.rivers) {
      if (r.m) continue;
      let k = clamp((r.y / 8) | 0, 0, RH - 1) * RW + clamp((r.x / 8) | 0, 0, RW - 1),
        p = [],
        guard = 900,
        join = 0;
      while (k >= 0 && guard--) {
        const x = k % RW,
          y = (k / RW) | 0;
        p.push([(x + 0.5) * 8 + (hash(x, y, 8) - 0.5) * 7, (y + 0.5) * 8 + (hash(x, y, 9) - 0.5) * 7]);
        if (h[k] < -0.03) break;
        if (used.has(k)) {
          join = 1;
          break;
        }
        used.add(k);
        k = dir[k];
      }
      if (p.length < 4) {
        r.p = null;
        continue;
      }
      const len = p.length;
      p = p.filter((_, i) => i % 2 === 0 || i > len - 3);
      r.p = chaikin(p, 3);
      r.w = clamp(1.8 + p.length / 14, 2, 5.6) * (join ? 0.72 : 1);
    }
  }
  /* дорога сама ищет удобный путь: обходит горы, избегает болот, не лезет в море */
  function runs(w, r) {
    // куски пути: 0 — сушей, 1 — морем (рисуется точками)
    r.runs = [];
    if (!r.p) return;
    if (r.sea) return void (r.runs = [[1, r.p]]); // морской путь от порта до порта — весь точками
    r.p.forEach((q, i) => {
      const s = w.h(q[0], q[1]) < -0.004 ? 1 : 0,
        L = r.runs[r.runs.length - 1];
      if (L && L[0] === s) L[1].push(q);
      else r.runs.push([s, i ? [r.p[i - 1], q] : [q]]);
    });
    r.runs = r.runs.filter(q => q[1].length > 1);
  }
  /* во сколько обходится клетка судну: суша — почти никак, у самого берега дороже, чем в открытом море */
  function shoals(w, h) {
    const rock = w.look.deep ? -(MAP.ROCK || 0.16) : -9,
      dry = h.map(v => (v >= 0 || v <= rock ? 1 : 0));
    return Float32Array.from(dry, (d, k) => {
      if (d) return 45;
      const x = k % RW,
        y = (k / RW) | 0;
      for (let v = -2; v < 3; v++) for (let u = -2; u < 3; u++) if (x + u >= 0 && y + v >= 0 && x + u < RW && y + v < RH && dry[(y + v) * RW + x + u]) return Math.max(Math.abs(u), Math.abs(v)) < 2 ? 5 : 3;
      return 1;
    });
  }
  function roads(w) {
    if (!w.roads.length) return;
    const h = coarse(w),
      riv = wet(w),
      paved = new Uint8Array(RW * RH),
      sailed = new Uint8Array(RW * RH),
      shoal = w.roads.some(r => r.sea) && shoals(w, h);
    for (const r of w.roads) {
      const old = r.sea ? sailed : paved;
      const a = w.place(r.a),
        b = w.place(r.b);
      if (!a || !b) {
        r.p = null;
        continue;
      }
      if (r.m && r.p) {
        fit(r, a, b);
        runs(w, r);
        continue;
      }
      r.p = null;
      const S = clamp((a.y / 8) | 0, 0, RH - 1) * RW + clamp((a.x / 8) | 0, 0, RW - 1),
        T = clamp((b.y / 8) | 0, 0, RH - 1) * RW + clamp((b.x / 8) | 0, 0, RW - 1),
        g = new Float64Array(RW * RH).fill(1e9),
        from = new Int32Array(RW * RH).fill(-1),
        q = new Heap(),
        tx = T % RW,
        ty = (T / RW) | 0;
      g[S] = 0;
      q.push(0, S);
      while (q.n) {
        const [, k] = q.pop();
        if (k === T) break;
        const x = k % RW,
          y = (k / RW) | 0;
        for (const [u, v] of D8) {
          const X = x + u,
            Y = y + v;
          if (X < 0 || Y < 0 || X >= RW || Y >= RH) continue;
          const m = Y * RW + X,
            i4 = Y * 2 * GW + X * 2;
          const c =
              (r.sea ? shoal[m] : h[m] < 0 ? 60 : 1 + Math.abs(h[m] - h[k]) * 55 + h[m] * 9 + w.F[i4] * 0.8 + (w.B[i4] === 3 ? 3 : 0) + (riv[m] ? 4 : 0)) *
              (old[m] ? 0.45 : 1) *
              (u && v ? 1.414 : 1),
            n = g[k] + c;
          if (n < g[m]) {
            g[m] = n;
            from[m] = k;
            q.push(n + Math.hypot(X - tx, Y - ty) * 0.5, m);
          }
        }
      }
      let k = T,
        p = [[b.x, b.y]],
        guard = 900;
      while (k !== S && k >= 0 && guard--) {
        old[k] = 1;
        k = from[k];
        if (k >= 0 && k !== S) p.push([((k % RW) + 0.5) * 8, (((k / RW) | 0) + 0.5) * 8]);
      }
      p.push([a.x, a.y]);
      if (r.sea && p.filter(q => shoal[((q[1] / 8) | 0) * RW + ((q[0] / 8) | 0)] > 40).length > 9) continue; // между ними суша: морем не пройти
      p = p.filter((_, i) => i % 3 === 0 || i === p.length - 1);
      r.p = chaikin(p, 3);
      runs(w, r);
    }
  }
  /* место передвинули — поправленная рукой дорога тянется за ним концами, изгиб остаётся */
  function fit(r, a, b) {
    const p = r.p,
      n = p.length - 1,
      d0 = [b.x - p[0][0], b.y - p[0][1]],
      d1 = [a.x - p[n][0], a.y - p[n][1]];
    if (Math.abs(d0[0]) + Math.abs(d0[1]) + Math.abs(d1[0]) + Math.abs(d1[1]) < 0.5) return;
    r.p = p.map((q, i) => {
      const t = i / n;
      return [q[0] + d0[0] * (1 - t) + d1[0] * t, q[1] + d0[1] * (1 - t) + d1[1] * t];
    });
  }
  /* потянуть реку или дорогу за точку: соседние точки идут следом, дальние остаются. ends — концы дороги держатся за места */
  function pull(p, i, dx, dy, r = 60, ends = false) {
    const L = [0];
    for (let k = 1; k < p.length; k++) L.push(L[k - 1] + Math.hypot(p[k][0] - p[k - 1][0], p[k][1] - p[k - 1][1]));
    const all = L[p.length - 1];
    return p.map((q, k) => {
      const d = (L[k] - L[i]) / r,
        f = Math.exp((-d * d) / 2) * (ends ? ss(0, 30, L[k]) * ss(0, 30, all - L[k]) : 1);
      return [q[0] + dx * f, q[1] + dy * f];
    });
  }
  function nearest(lines, x, y, lim = 18) {
    // ближайшая река или дорога к точке → {o, i}
    let best = null,
      bd = lim;
    for (const o of lines)
      if (o.p)
        o.p.forEach((q, i) => {
          const d = Math.hypot(q[0] - x, q[1] - y);
          if (d < bd) {
            bd = d;
            best = { o, i };
          }
        });
    return best;
  }

  /* ---------- мосты и броды: там, где дорога переходит реку; вид можно выбрать (w.cross) ---------- */
  function crossings(w) {
    const cells = new Map(),
      out = [];
    w.rivers.forEach(r => {
      if (r.p)
        for (let i = 0; i < r.p.length - 1; i++) {
          const a = r.p[i],
            b = r.p[i + 1],
            k = ((a[0] / 16) | 0) + ',' + ((a[1] / 16) | 0);
          if (!cells.has(k)) cells.set(k, []);
          cells.get(k).push([a, b, r, i / r.p.length]);
        }
    });
    w.roads.forEach(rd =>
      (rd.runs || []).forEach(([sea, p]) => {
        if (sea) return;
        for (let i = 0; i < p.length - 1; i++) {
          const a = p[i],
            b = p[i + 1],
            cx = (a[0] / 16) | 0,
            cy = (a[1] / 16) | 0;
          for (let v = -1; v <= 1; v++)
            for (let u = -1; u <= 1; u++)
              for (const [c, d, r, t] of cells.get(cx + u + ',' + (cy + v)) || []) {
                const den = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0]);
                if (Math.abs(den) < 1e-6) continue;
                const s = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / den,
                  q = ((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / den;
                if (s < 0 || s > 1 || q < 0 || q > 1) continue;
                const x = a[0] + (b[0] - a[0]) * s,
                  y = a[1] + (b[1] - a[1]) * s;
                if (out.some(o => Math.hypot(o.x - x, o.y - y) < 26)) continue;
                const wd = r.w * (0.3 + 0.7 * t);
                out.push({ x, y, a: Math.atan2(b[1] - a[1], b[0] - a[0]), w: wd, k: wd > 2.6 ? 'bridge' : 'ford' });
              }
        }
      }),
    );
    for (const c of w.cross) {
      const o = out.find(q => Math.hypot(q.x - c.x, q.y - c.y) < 30);
      if (o) o.k = c.k;
      else if (c.own) out.push({ x: c.x, y: c.y, a: c.a || 0, w: 3, k: c.k });
    }
    return out;
  }

  /* ---------- страны ----------
   Пока Мастер не раскрасил сам, от каждой столицы расходится «владение»: горы и реки держат границу. */
  function realms(w) {
    if (w.lands.length) {
      const own = new Int8Array(N).fill(-1),
        ix = {};
      w.lands.forEach((l, n) => {
        ix[l.id] = n;
      });
      for (let i = 0; i < N; i++) if (w.O[i] && ix[w.O[i]] !== undefined) own[i] = ix[w.O[i]];
      return { own, lands: w.lands, mine: 1 };
    }
    const caps = w.places.filter(p => p.cap && !p.hidden).slice(0, 20);
    if (!caps.length) return null;
    const h = coarse(w),
      g = new Float64Array(RW * RH).fill(1e9),
      got = new Int8Array(RW * RH).fill(-1),
      q = new Heap(),
      riv = wet(w);
    caps.forEach((c, n) => {
      const k = clamp((c.y / 8) | 0, 0, RH - 1) * RW + clamp((c.x / 8) | 0, 0, RW - 1);
      g[k] = 0;
      got[k] = n;
      q.push(0, k);
    });
    while (q.n) {
      const [d, k] = q.pop();
      if (d > g[k]) continue;
      const x = k % RW,
        y = (k / RW) | 0;
      for (const [u, v] of D8) {
        const X = x + u,
          Y = y + v;
        if (X < 0 || Y < 0 || X >= RW || Y >= RH) continue;
        const m = Y * RW + X,
          n = d + (h[m] < 0 ? 3.2 : 1 + Math.max(0, h[m] - 0.2) * 16 + (riv[m] ? 7 : 0)) * (u && v ? 1.414 : 1);
        if (n < g[m]) {
          g[m] = n;
          got[m] = got[k];
          q.push(n, m);
        }
      }
    }
    const own = new Int8Array(N);
    for (let j = 0; j < GH; j++) for (let i = 0; i < GW; i++) own[j * GW + i] = got[(j >> 1) * RW + (i >> 1)];
    return { own, lands: caps.map((p, n) => ({ id: n + 1, t: 'Земли: ' + p.t, c: LANDS[n % LANDS.length], x: p.x, y: p.y })) };
  }
  function claim(w) {
    // «Раздать от столиц»: владения становятся странами, дальше их правит кисть
    const keep = w.lands;
    w.lands = [];
    const r = realms(w);
    w.lands = keep;
    if (!r) return false;
    const used = new Set();
    w.lands = r.lands.map(l => {
      const was = keep.find(q => q.id === w.at(w.O, l.x, l.y) && !used.has(q)); // столица уже в чьей-то стране — страна остаётся собой: название, цвет, язык, фракция
      used.add(was);
      return was ? { ...was, id: l.id } : { id: l.id, t: l.t.replace('Земли: ', ''), c: l.c };
    });
    const now = w.lands.map((l, i) => [r.lands[i], l]), id = was => now.find(([q]) => w.at(w.O, q.x, q.y) === was)?.[1].id; // отношения из файла Azgaar — к новым номерам
    for (const l of w.lands) if (l.r) l.r = l.r.map(([n, k]) => [id(n), k]).filter(q => q[0]);
    for (let i = 0; i < N; i++) w.O[i] = r.own[i] + 1;
    return true;
  }

  /* климат: север холодный, юг жаркий, за горами сухо */
  function climate(w) {
    for (let j = 0; j < GH; j++)
      for (let i = 0; i < GW; i++) {
        const k = j * GW + i,
          h = w.H[k] - w.sea;
        if (h < 0) {
          w.F[k] = 0;
          continue;
        }
        const t = j / GH + fbm(i / 60, j / 60, 3, w.seed + 5) * 0.22 - Math.max(0, h - 0.3) * 0.6,
          m = fbm(i / 48, j / 48, 4, w.seed + 40) * 0.5 + 0.5;
        w.B[k] = t < 0.1 ? 5 : t < 0.22 ? 4 : t > 0.72 && m < 0.5 ? 2 : t > 0.5 && m < 0.42 ? 1 : m > 0.72 && h < 0.13 ? 3 : 0;
        w.F[k] = ss(0.5, 0.62, fbm(i / 34, j / 34, 4, w.seed + 77) * 0.5 + 0.5) * (w.B[k] === 2 || w.B[k] === 5 ? 0 : 1) * (h > 0.5 ? 0.2 : 1);
        w.K[k] = t < 0.42 ? 1 : t > 0.74 ? 2 : 0;
      }
  }

  /* ---------- кусок карты: вырезать, передвинуть, отразить ---------- */
  const LINES = ['rivers', 'roads', 'cuts'],
    SPOTS = ['places', 'names', 'stamps', 'volcs', 'cross'];
  /* дыра затягивается от краёв: в море останется море, посреди материка — ровная земля */
  function heal(w, m, x0, y0, x1, y1) {
    const g = [];
    for (let j = y0; j <= y1; j++) for (let i = x0; i <= x1; i++) if (m[j * GW + i]) g.push(j * GW + i);
    let edge = 0,
      n = 0;
    for (const k of g) {
      const x = k % GW,
        y = (k / GW) | 0;
      for (const [u, v] of D8) {
        const X = x + u,
          Y = y + v;
        if (X >= 0 && Y >= 0 && X < GW && Y < GH && !m[Y * GW + X]) {
          edge += w.H[Y * GW + X];
          n++;
        }
      }
    }
    for (const k of g) {
      w.H[k] = n ? edge / n : -0.45 + w.sea;
      w.F[k] = 0;
      w.O[k] = w.P[k] = w.R[k] = 0;
      w.B[k] = 0;
    }
    for (let q = 0; q < 160; q++)
      for (const k of q % 2 ? g.slice().reverse() : g) {
        const x = k % GW,
          y = (k / GW) | 0;
        w.H[k] =
          (w.H[y * GW + Math.max(0, x - 1)] + w.H[y * GW + Math.min(GW - 1, x + 1)] + w.H[Math.max(0, y - 1) * GW + x] + w.H[Math.min(GH - 1, y + 1) * GW + x]) / 4;
      }
  }
  const inside = (b, x, y) => x >= b[0] && y >= b[1] && x <= b[2] && y <= b[3];
  function lift(w, box, cut = true) {
    // box — [x0, y0, x1, y1] в единицах карты
    const x0 = clamp(Math.round(box[0] / CELL), 0, GW - 1),
      y0 = clamp(Math.round(box[1] / CELL), 0, GH - 1),
      x1 = clamp(Math.round(box[2] / CELL), x0 + 1, GW),
      y1 = clamp(Math.round(box[3] / CELL), y0 + 1, GH),
      pw = x1 - x0,
      ph = y1 - y0;
    const pc = { w: pw, h: ph, x: x0, y: y0, sea: w.sea };
    for (const L of ['H', 'B', 'F', 'K', 'O', 'P', 'R']) {
      pc[L] = new w[L].constructor(pw * ph);
      for (let j = 0; j < ph; j++) pc[L].set(w[L].subarray((y0 + j) * GW + x0, (y0 + j) * GW + x1), j * pw);
    }
    const B = [x0 * CELL, y0 * CELL, x1 * CELL, y1 * CELL],
      rel = (x, y) => [x - B[0], y - B[1]];
    for (const L of SPOTS)
      pc[L] = w[L].filter(q => inside(B, q.x, q.y)).map(q => {
        const [x, y] = rel(q.x, q.y);
        return { ...q, x, y };
      });
    for (const L of LINES)
      pc[L] = w[L].filter(q => q.p && q.p.every(p => inside(B, p[0], p[1]))).map(q => ({
        ...q,
        p: q.p.map(p => rel(p[0], p[1])),
        ...(q.x != null ? { x: q.x - B[0], y: q.y - B[1] } : {}),
      }));
    if (cut) {
      for (const L of SPOTS) w[L] = w[L].filter(q => !inside(B, q.x, q.y));
      for (const L of LINES) w[L] = w[L].filter(q => !(q.p && q.p.every(p => inside(B, p[0], p[1]))));
      const m = new Uint8Array(N);
      for (let j = y0; j < y1; j++) for (let i = x0; i < x1; i++) m[j * GW + i] = 1;
      heal(w, m, x0, y0, x1 - 1, y1 - 1);
    }
    return pc;
  }
  function flip(pc) {
    // отразить слева направо
    const q = { ...pc },
      W = pc.w * CELL;
    for (const L of ['H', 'B', 'F', 'K', 'O', 'P', 'R']) {
      q[L] = pc[L].slice();
      for (let j = 0; j < pc.h; j++) for (let i = 0; i < pc.w; i++) q[L][j * pc.w + i] = pc[L][j * pc.w + pc.w - 1 - i];
    }
    for (const L of SPOTS) q[L] = pc[L].map(p => ({ ...p, x: W - p.x, ...(p.ang ? { ang: -p.ang } : {}) }));
    for (const L of LINES) q[L] = pc[L].map(r => ({ ...r, p: r.p.map(p => [W - p[0], p[1]]), ...(r.x != null ? { x: W - r.x } : {}) }));
    return q;
  }
  /* положить кусок левым верхним углом в (x, y): суша ложится поверх, море куска чужую сушу не топит, край сходит на нет */
  function drop(w, pc, x, y, copy = false) {
    const X0 = Math.round(x / CELL),
      Y0 = Math.round(y / CELL),
      F = 5;
    for (let j = 0; j < pc.h; j++)
      for (let i = 0; i < pc.w; i++) {
        const X = X0 + i,
          Y = Y0 + j;
        if (X < 0 || Y < 0 || X >= GW || Y >= GH) continue;
        const s = j * pc.w + i,
          k = Y * GW + X,
          e = ss(0, 1, Math.min(i + 1, j + 1, pc.w - i, pc.h - j) / F),
          h = pc.H[s] - pc.sea;
        if (h < 0 && w.H[k] - w.sea > 0) continue;
        w.H[k] = mix(w.H[k], h + w.sea, e);
        if (e > 0.5 && h >= 0) {
          w.B[k] = pc.B[s];
          w.F[k] = pc.F[s];
          w.K[k] = pc.K[s];
          for (const L of ['O', 'P', 'R']) if (pc[L][s]) w[L][k] = pc[L][s];
        }
      }
    const ox = X0 * CELL,
      oy = Y0 * CELL,
      ids = {};
    let next = Math.min(0, ...w.places.map(p => p.id)) - 1;
    for (const p of pc.places) {
      const n = { ...p, x: clamp(p.x + ox, 8, MW - 8), y: clamp(p.y + oy, 8, MH - 8) };
      if (copy) {
        ids[p.id] = n.id = next--;
      }
      w.places.push(n);
    }
    for (const L of SPOTS) if (L !== 'places') w[L].push(...pc[L].map(p => ({ ...p, x: p.x + ox, y: p.y + oy })));
    for (const L of LINES)
      w[L].push(
        ...pc[L].filter(r => !copy || r.a == null || (ids[r.a] && ids[r.b])).map(r => ({
          ...r,
          p: r.p.map(p => [p[0] + ox, p[1] + oy]),
          ...(r.x != null ? { x: r.x + ox, y: r.y + oy } : {}),
          ...(copy && r.a != null ? { a: ids[r.a], b: ids[r.b] } : {}),
        })),
      );
  }

  /* ---------- регион: кусок мира во всю карту, с мелкими бухтами и холмами, которых на большой карте не видно ---------- */
  function region(w, box) {
    const r = new World(),
      kx = (box[2] - box[0]) / MW,
      ky = (box[3] - box[1]) / MH,
      z = 1 / kx,
      put = (x, y) => [(x - box[0]) / kx, (y - box[1]) / ky];
    const bs = (x, y) => {
      const u = clamp(x / CELL - 0.5, 0, GW - 1.001),
        v = clamp(y / CELL - 0.5, 0, GH - 1.001),
        i = u | 0,
        j = v | 0,
        a = ss(0, 1, u - i) * 0.35 + (u - i) * 0.65,
        b = ss(0, 1, v - j) * 0.35 + (v - j) * 0.65,
        k = j * GW + i;
      return mix(mix(w.H[k], w.H[k + 1], a), mix(w.H[k + GW], w.H[k + GW + 1], a), b);
    };
    /* под землёй мелкая вода — озеро, но такая же полоска тянется вдоль каждой стены: вблизи она не должна стать водой */
    const lake = w.look.deep && Float32Array.from(w.H, (v, k) => {
      const h = v - w.sea, i = k % GW, j = (k / GW) | 0;
      if (h >= 0 || h < -0.16) return 0;
      let floor = 0,
        rock = 0;
      for (let b = Math.max(0, j - 2); b <= Math.min(GH - 1, j + 2); b++)
        for (let a = Math.max(0, i - 2); a <= Math.min(GW - 1, i + 2); a++) {
          const q = w.H[b * GW + a] - w.sea;
          if (q >= 0) floor = 1;
          else if (q < -0.16) rock = 1;
        }
      return floor && rock ? 0 : 1;
    });
    const soft = (g, x, y) => {
      const u = clamp(x / CELL - 0.5, 0, GW - 1.001), v = clamp(y / CELL - 0.5, 0, GH - 1.001), i = u | 0, j = v | 0, k = j * GW + i;
      return mix(mix(g[k], g[k + 1], u - i), mix(g[k + GW], g[k + GW + 1], u - i), v - j);
    };
    for (let j = 0; j < GH; j++)
      for (let i = 0; i < GW; i++) {
        const x = box[0] + (i + 0.5) * CELL * kx,
          y = box[1] + (j + 0.5) * CELL * ky,
          k = j * GW + i,
          n = fbm(i / 26, j / 26, 5, w.seed + 300),
          wob = 3.5;
        let h = bs(x + n * wob, y + fbm(i / 26, j / 26, 4, w.seed + 340) * wob) - w.sea;
        const a = Math.abs(h);
        h += n * 0.05 * (1 - ss(0.1, 0.4, a));
        if (lake && h < 0) {
          const L = soft(lake, x + n * wob * 2, y + fbm(i / 26, j / 26, 4, w.seed + 340) * wob * 2);
          h = L > 0.45 ? clamp(h, -0.12, -0.02) : Math.min(h, -0.3);
        }
        if (h > 0.2) h += (ridged(i / 15, j / 15, 4, w.seed + 91) - 0.5) * 0.22 * ss(0.2, 0.55, h);
        r.H[k] = clamp(h, -1, 1.2);
        const X = x + n * 6,
          Y = y + fbm(i / 20, j / 20, 3, w.seed + 380) * 6;
        r.B[k] = w.at(w.B, X, Y);
        r.K[k] = w.at(w.K, X, Y);
        for (const L of ['O', 'P', 'R']) r[L][k] = w.at(w[L], X, Y);
        r.F[k] = h < 0 ? 0 : clamp(w.at(w.F, X, Y) * (1.1 + fbm(i / 12, j / 12, 3, w.seed + 420) * 0.9));
      }
    const near = (x, y, m = 0) => x > box[0] - m && y > box[1] - m && x < box[2] + m && y < box[3] + m;
    w.places.forEach(p => {
      if (near(p.x, p.y)) {
        const [x, y] = put(p.x, p.y);
        r.places.push({ ...p, x: clamp(x, 14, MW - 14), y: clamp(y, 14, MH - 14) });
      }
    });
    w.rivers.forEach(q => {
      if (!q.p) return;
      const P = q.p.filter(p => near(p[0], p[1], 30));
      if (P.length < 4) return;
      const a = P.map(p => put(p[0], p[1]));
      r.rivers.push({
        x: a[0][0],
        y: a[0][1],
        p: a.map((p, i) => [p[0] + fbm(i / 3, 1, 3, 71) * 9, p[1] + fbm(i / 3, 9, 3, 72) * 9]),
        w: clamp(q.w * Math.sqrt(z), 2.4, 13),
        m: 1,
        t: q.t,
      });
    });
    w.roads.forEach(q => {
      if (!q.p) return;
      if (r.place(q.a) && r.place(q.b)) return r.roads.push({ a: q.a, b: q.b, m: 1, ...(q.sea ? { sea: 1, ship: q.ship } : {}), p: q.p.map(p => put(p[0], p[1])) });
      /* дорога уходит за край: у края встаёт указатель «→ город», к нему она и ведёт */
      const L = q.p, at = p => near(p[0], p[1]);
      const rim = (inn, out, id) => {
        let a = 0,
          b = 1;
        for (let k = 0; k < 12; k++) {
          const m = (a + b) / 2;
          if (at([mix(inn[0], out[0], m), mix(inn[1], out[1], m)])) a = m;
          else b = m;
        }
        const c = put(mix(inn[0], out[0], a), mix(inn[1], out[1], a)), x = clamp(c[0], 26, MW - 26), y = clamp(c[1], 26, MH - 26), t = '→ ' + (w.place(id)?.t || 'дорога'), had = r.places.find(p => p.t === t && Math.hypot(p.x - x, p.y - y) < 60);
        if (had) return had;
        const n = { id: -1e6 - r.places.length, k: 'poi', t, x, y, cap: 0, hidden: w.place(id)?.hidden ? 1 : 0, article: '', note: '' };
        r.places.push(n);
        return n;
      };
      for (let i = 0; i < L.length; ) {
        if (!at(L[i])) {
          i++;
          continue;
        }
        let e = i;
        while (e + 1 < L.length && at(L[e + 1])) e++;
        const start = i ? rim(L[i], L[i - 1], q.b) : r.place(q.b), end = e < L.length - 1 ? rim(L[e], L[e + 1], q.a) : r.place(q.a), P = L.slice(i, e + 1).map(p => put(p[0], p[1]));
        if (P.length > 2 && start && end && start !== end) r.roads.push({ a: end.id, b: start.id, m: 1, ...(q.sea ? { sea: 1, ship: q.ship } : {}), p: [[start.x, start.y], ...P, [end.x, end.y]] });
        i = e + 1;
      }
    });
    w.cuts.forEach(q => {
      if (q.p.some(p => near(p[0], p[1]))) r.cuts.push({ ...q, w: clamp(q.w * Math.sqrt(z), 8, 44), p: q.p.map(p => put(p[0], p[1])) });
    });
    w.volcs.forEach(q => {
      if (near(q.x, q.y)) {
        const [x, y] = put(q.x, q.y);
        r.volcs.push({ x, y, r: q.r * Math.min(z, 2.2) });
      }
    });
    w.names.forEach(q => {
      if (near(q.x, q.y)) {
        const [x, y] = put(q.x, q.y);
        const len = Math.min(q.len * Math.min(z, 1.6), 620), dx = Math.min(MW * 0.45, (Math.abs(Math.cos(q.ang || 0)) * len) / 2 + 30), dy = Math.min(MH * 0.45, (Math.abs(Math.sin(q.ang || 0)) * len) / 2 + 40);
        r.names.push({ ...q, x: clamp(x, dx, MW - dx), y: clamp(y, dy, MH - dy), len });      // подпись у края отодвигается внутрь целиком
      }
    });
    r.lands = w.lands.map(l => (MAP.names ? { ...l, n: MAP.names.lang(w, l) } : { ...l }));   // язык названий страна берёт с собой
    for (const L of ['folks', 'faiths']) r[L] = w[L].map(l => ({ ...l }));
    r.look = { ...w.look, grid: 0 };      // у куска свой масштаб: номера гексов с большой картой не совпали бы
    r.seed = w.seed + 7;
    r.miles = Math.max(1, Math.round(w.miles * kx));
    r.roads.forEach(q => runs(r, q));
    return r;
  }

  /* ---------- суша по маске: обвести свою картинку, карта из другой программы ---------- */
  function edt(mask, inv) {
    // расстояние до ближайшей клетки другого рода, в единицах карты
    const D = new Float32Array(N),
      M = Math.max(GW, GH),
      z = new Float32Array(M + 1),
      v = new Int32Array(M),
      f = new Float32Array(M),
      INF = 1e6;
    for (let i = 0; i < N; i++) D[i] = (mask[i] ? 1 : 0) === inv ? INF : 0;
    const pass = (n, get, set) => {
      for (let q = 0; q < n; q++) f[q] = get(q);
      let k = 0;
      v[0] = 0;
      z[0] = -INF;
      z[1] = INF;
      for (let q = 1; q < n; q++) {
        let s;
        do {
          const r = v[k];
          s = (f[q] + q * q - f[r] - r * r) / (2 * q - 2 * r);
        } while (s <= z[k] && --k > -1);
        k++;
        v[k] = q;
        z[k] = s;
        z[k + 1] = INF;
      }
      k = 0;
      for (let q = 0; q < n; q++) {
        while (z[k + 1] < q) k++;
        set(q, (q - v[k]) ** 2 + f[v[k]]);
      }
    };
    for (let x = 0; x < GW; x++)
      pass(
        GH,
        q => D[q * GW + x],
        (q, d) => {
          D[q * GW + x] = d;
        },
      );
    for (let y = 0; y < GH; y++)
      pass(
        GW,
        q => D[y * GW + q],
        (q, d) => {
          D[y * GW + q] = d;
        },
      );
    for (let i = 0; i < N; i++) D[i] = Math.sqrt(D[i]) * CELL;
    return D;
  }
  function shape(w, land) {
    // берег встаёт по маске (доля суши в клетке, 0…1), внутри — пологая земля
    const mask = Uint8Array.from(land, v => (v > 0.5 ? 1 : 0)),
      a = edt(mask, 1),
      b = edt(mask, 0);
    for (let i = 0; i < N; i++) {
      const x = i % GW,
        y = (i / GW) | 0;
      w.H[i] = mask[i] ? 0.02 + 0.1 * ss(0, 60, a[i]) + 0.05 * (fbm(x / 20, y / 20, 4, w.seed + 44) + 0.3) * ss(6, 40, a[i]) : -0.03 - 0.5 * ss(0, 160, b[i]);
      if (land[i] > 0.02 && land[i] < 0.98) w.H[i] = clamp(w.H[i], -0.05, 0.05) * 0.3 + (land[i] - 0.5) * 0.05; // клетка на берегу: линия проходит там, где на картинке
      if (!mask[i]) w.F[i] = 0;
    }
    w.sea = 0;
  }

  /* ---------- местность в дороге: ключи — turntables/journey_rules.py, TERRAINS ---------- */
  const TERR = {
    sea: ['Море', 1, 0],
    high: ['Высокогорье', 4, 15],
    mountains: ['Горы', 2, 15],
    hills: ['Холмы', 1, 10],
    jungle: ['Джунгли', 2, 15],
    forest: ['Лес', 2, 15],
    swamp: ['Болото', 2, 15],
    desert: ['Пустыня', 1, 10],
    arctic: ['Снега и льды', 2, 10],
    waste: ['Пустоши', 1, 10],
    fields: ['Поля и луга', 1, 5],
    under: ['Подземье', 1, 15],
  };
  function terr(w, x, y) {
    const h = w.h(x, y),
      b = w.at(w.B, x, y),
      f = w.at(w.F, x, y),
      k = w.at(w.K, x, y);
    if (w.look.deep) return h < 0 && h > -0.16 ? 'sea' : 'under'; // пещеры: мелко — озеро, глубже — скала (under.js)
    return h < 0
      ? 'sea'
      : h > 0.8
        ? 'high'
        : h > 0.4
          ? 'mountains'
          : f > 0.35 && k !== 3
            ? k === 2
              ? 'jungle'
              : 'forest'
            : h > 0.22
              ? 'hills'
              : b === 3
                ? 'swamp'
                : b === 2
                  ? 'desert'
                  : b === 4 || b === 5
                    ? 'arctic'
                    : b > 5
                      ? 'waste'
                      : 'fields';
  }

  const plaque = w => (w.veil ? '' : w.title); // что писать на табличке карты

  window.MAP = {
    plaque,
    MW,
    MH,
    CELL,
    GW,
    GH,
    N,
    RW,
    RH,
    FEET,
    clamp,
    mix,
    ss,
    hash,
    rng,
    vn,
    fbm,
    ridged,
    edt,
    World,
    pack,
    unpack,
    brush,
    stroke,
    volcano,
    carve,
    rivers,
    roads,
    runs,
    pull,
    nearest,
    crossings,
    realms,
    claim,
    climate,
    lift,
    drop,
    flip,
    region,
    shape,
    terr,
    TERR,
    BIOMES,
    WOODS,
    KINDS,
    NAMES,
    LANDS,
    LISTS,
  };
})();
