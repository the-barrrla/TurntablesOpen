/* Нарисованная карта: рисование. Мир (static/worldmap/world.js) не меняется — один и тот же показывается в любом стиле.
   Два слоя: точки (вода, суша, свет и тень рельефа) и рисунки поверх (горы, деревья, города, подписи). Стили — styles.js.

   var v = new MAPS.View(canvas, {S, x0, y0, w, h, season, opt});   окно карты: S точек холста на единицу, угол и размер окна
   v.set(world, 'color') — нарисовать; v.full() — заново; v.part(x0, y0, x1, y1) — только задетый кистью кусок;
   MAPS.picture(world, style, {S, season, onStep}) → Promise<canvas> — вся карта крупно, полосами, чтобы страница не застыла;
   MAPS.fonts(style, мир) → Promise — шрифты стиля и выбранные Мастером загружены, можно рисовать подписи.
   opt.secret — показать и скрытые места (их видит только Мастер), opt.labels и opt.decor — подписи и украшения. */
(() => {
  'use strict';
  const { MW, MH, CELL, GW, GH, N, clamp, mix, ss, hash, rng, vn, fbm, ridged, edt } = MAP,
    TAU = Math.PI * 2;
  const hex = s => [1, 3, 5].map(k => parseInt(s.slice(k, k + 2), 16)),
    H = a => a.map(hex);
  const STYLES = {};

  /* ---------- шум окна и сетки ---------- */
  function noise(W, Q, S, x0, y0) {
    const A = new Float32Array(W * Q),
      A2 = new Float32Array(W * Q),
      R = new Float32Array(W * Q),
      G = new Float32Array(W * Q);
    for (let y = 0, i = 0; y < Q; y++)
      for (let x = 0; x < W; x++, i++) {
        const u = x0 + x / S,
          v = y0 + y / S;
        A[i] = fbm(u / 42, v / 42, 5, 201);
        A2[i] = fbm(u / 42 + 7.3, v / 42 + 3.1, 4, 707);
        R[i] = ridged(u / 38, v / 38, 5, 91);
        G[i] = vn(u / 2.1, v / 2.1, 9) * 0.6 + vn(u / 5.3, v / 5.3, 10) * 0.4;
      }
    return { A, A2, R, G };
  }
  let CN = null; // шум в серединах клеток сетки — один на всё время
  function cells() {
    if (CN) return CN;
    const A = new Float32Array(N),
      R = new Float32Array(N);
    for (let j = 0, i = 0; j < GH; j++)
      for (let k = 0; k < GW; k++, i++) {
        const u = (k + 0.5) * CELL,
          v = (j + 0.5) * CELL;
        A[i] = fbm(u / 42, v / 42, 5, 201);
        R[i] = ridged(u / 38, v / 38, 5, 91);
      }
    return (CN = { A, R });
  }
  /* берег неровный, на высоте — гребни: мелочь, которой нет в сетке, добавляет шум */
  const rough = (h, a, r) => {
    const b = h < 0 ? -h : h;
    h += a * 0.085 * (1 - ss(0.08, 0.34, b));
    return h > 0.22 ? h + (r - 0.5) * 0.34 * ss(0.24, 0.62, h) : h;
  };
  function taps(n, S, off, lim) {
    // сглаженная выборка сетки
    const I = new Int32Array(n * 3),
      Wt = new Float32Array(n * 3);
    for (let k = 0; k < n; k++) {
      const p = (off + (k + 0.5) / S) / CELL - 0.5,
        i = Math.round(p),
        f = p - i,
        w = [0.5 * (0.5 - f) ** 2, 0.75 - f * f, 0.5 * (0.5 + f) ** 2];
      for (let q = 0; q < 3; q++) {
        I[k * 3 + q] = clamp(i - 1 + q, 0, lim - 1);
        Wt[k * 3 + q] = w[q];
      }
    }
    return { I, Wt };
  }
  const blur = (a, ch = 1) => {
    // среднее по соседям 3×3: сперва вдоль строк, потом вдоль столбцов
    const t = new Float32Array(a.length),
      o = new Float32Array(a.length),
      L = GW * ch;
    for (let y = 0, r = 0; y < GH; y++, r += L) {
      for (let i = r + ch; i < r + L - ch; i++) t[i] = (a[i - ch] + a[i] + a[i + ch]) / 3;
      for (let c = 0; c < ch; c++) {
        t[r + c] = (a[r + c] + a[r + c + ch]) / 2;
        t[r + L - ch + c] = (a[r + L - ch + c] + a[r + L - 2 * ch + c]) / 2;
      }
    }
    for (let y = 1; y < GH - 1; y++) for (let i = y * L; i < y * L + L; i++) o[i] = (t[i - L] + t[i] + t[i + L]) / 3;
    for (let i = 0, e = (GH - 1) * L; i < L; i++) {
      o[i] = (t[i] + t[i + L]) / 2;
      o[e + i] = (t[e + i] + t[e + i - L]) / 2;
    }
    return o;
  };

  /* ---------- времена года ---------- */
  const SEASONS = [
    ['spring', 'Весна'],
    ['summer', 'Лето'],
    ['autumn', 'Осень'],
    ['winter', 'Зима'],
  ];
  const RGB = {};
  function rgb(s) {
    // цвет из записи стиля → [r, g, b]
    if (RGB[s]) return RGB[s];
    const m = /^rgba?\(([^)]+)\)/.exec(s);
    if (m) return (RGB[s] = m[1].split(',').slice(0, 3).map(Number));
    const q = s.length === 4 ? '#' + s[1] + s[1] + s[2] + s[2] + s[3] + s[3] : s;
    return (RGB[s] = hex(q));
  }
  const tint = (s, c, t) => {
    const a = rgb(s);
    return `rgb(${a.map((q, i) => Math.round(q + (c[i] - q) * t))})`;
  };
  const FALL = [196, 116, 44],
    SNOW = [240, 245, 250],
    BLOOM = [150, 206, 92];

  const BASE = {
    lit: '#efe6d3',
    shade: 'rgba(84,70,58,.42)',
    hill: '#d9d0a8',
    hatch: 0,
    snow: '#fff',
    lava: '#f0592a',
    smoke: 'rgba(90,80,76,.6)',
    flag: '#c0452f',
    tree: [['#7fae5c'], ['#4d8460'], ['#4b9a5f'], ['#85796b']],
    tsh: 'rgba(30,44,24,.25)',
    tuft: 'rgba(70,62,40,.6)',
  };
  class View {
    constructor(canvas, o = {}) {
      this.S = o.S || 1;
      this.x0 = o.x0 || 0;
      this.y0 = o.y0 || 0;
      this.W = Math.max(1, Math.round((o.w || MW) * this.S));
      this.Q = Math.max(1, Math.round((o.h || MH) * this.S));
      this.cv = canvas;
      if (canvas) {
        canvas.width = this.W;
        canvas.height = this.Q;
        this.c = canvas.getContext('2d');
      }
      this.se0 = this.season = o.season || '';
      this.opt = { labels: 1, decor: 1, secret: 0, ...o.opt };
      this.stale = 1;
      this.HP = new Float32Array(this.W * this.Q);
      this.nz = noise(this.W, this.Q, this.S, this.x0, this.y0);
      this.tx = taps(this.W, this.S, this.x0, GW);
      this.ty = taps(this.Q, this.S, this.y0, GH);
    }
    geo(x0, y0, x1, y1) {
      // высота каждой точки холста
      const { W, HP, tx, ty } = this,
        w = this.w,
        G = w.H,
        { A, R } = this.nz;
      for (let y = y0; y < y1; y++)
        for (let x = x0, i = y * W + x0; x < x1; x++, i++) {
          let h = 0;
          for (let b = 0; b < 3; b++) {
            const r = ty.I[y * 3 + b] * GW,
              q = ty.Wt[y * 3 + b];
            h += q * (G[r + tx.I[x * 3]] * tx.Wt[x * 3] + G[r + tx.I[x * 3 + 1]] * tx.Wt[x * 3 + 1] + G[r + tx.I[x * 3 + 2]] * tx.Wt[x * 3 + 2]);
          }
          HP[i] = rough(h - w.sea, A[i], R[i]);
        }
    }
    grids(st) {
      // сетки для цвета: биом с временем года, лес, расстояние до берега, страны
      const w = this.w,
        { A, R } = cells(),
        m = new Uint8Array(N),
        hc = (this.hc = new Float32Array(N)),
        H = w.H,
        row = new Float32Array(N);
      for (let j = 0, i = 0; j < GH; j++) for (let k = 0; k < GW; k++, i++) row[i] = 0.75 * H[i] + 0.125 * (H[k ? i - 1 : i] + H[k < GW - 1 ? i + 1 : i]);
      for (let i = 0; i < N; i++) {
        hc[i] = rough(0.75 * row[i] + 0.125 * (row[i < GW ? i : i - GW] + row[i >= N - GW ? i : i + GW]) - w.sea, A[i], R[i]);
        m[i] = hc[i] > 0 ? 1 : 0;
      }
      const a = edt(m, 1),
        b = edt(m, 0);
      for (let i = 0; i < N; i++) a[i] = m[i] ? a[i] - 2 : 2 - b[i];
      this.sd = blur(blur(a));
      const same = this.of && this.of.st === st && this.of.miles === w.miles && this.of.se === this.season && w.B.every((v, i) => v === this.of.B[i]) && w.K.every((v, i) => v === this.of.K[i]) && (this.season !== 'winter' || w.F.every((v, i) => v === this.of.F[i]));
      if (st.pal && !same) {
        // краски земли: пока меняют высоту, они прежние
        this.of = { st, miles: w.miles, se: this.season, B: w.B.slice(), K: w.K.slice(), F: this.season === 'winter' && w.F.slice() };
        const g = new Float32Array(N * 3),
          se = this.season,
          cold = st.pal[5],
          grass = st.pal[0],
          far = w.miles > 400;
        for (let i = 0; i < N; i++) {
          const q = w.B[i],
            p = st.pal[q];
          let t = 0,
            c = cold;
          if (se === 'winter') t = q === 2 || (w.K[i] === 2 && w.F[i] > 0.3) ? 0.08 : 0.84 * (far ? 1 - ss(0.5, 0.92, i / N + A[i] * 0.1) : 1);
          else if (se === 'autumn') {
            c = FALL;
            t = [0.3, 0.16, 0.1, 0.2, 0.12][q] || 0;
          } else if (se === 'spring') {
            c = BLOOM;
            t = [0.26, 0.2, 0, 0.14, 0.1][q] || 0;
          }
          if (c !== cold) t *= 0.35 + 0.65 * Math.min(1, Math.abs(grass[1] - grass[2]) / 70); // у блёклых стилей и осень блёклая
          g[i * 3] = p[0] + (c[0] - p[0]) * t;
          g[i * 3 + 1] = p[1] + (c[1] - p[1]) * t;
          g[i * 3 + 2] = p[2] + (c[2] - p[2]) * t;
        }
        this.cg = st.hard ? g : blur(blur(g, 3), 3);
      }
      this.fg = blur(w.F);
      if ((st.realms || w.look.borders) && this.stale) this.setRealms(st);
    }
    setRealms(st) {
      const r = (this.rm = MAP.realms(this.w));
      this.stale = 0;
      this.rk = [];
      this.bl = null;
      if (!r) return;
      if (st.realms)
        for (let k = 0; k < r.lands.length; k++) {
          const g = new Float32Array(N);
          for (let i = 0; i < N; i++) g[i] = r.own[i] === k ? 1 : 0;
          this.rk.push(blur(blur(blur(g))));
        }
    }
    bil(g, x, y) {
      const u = clamp(x / CELL - 0.5, 0, GW - 1.001),
        v = clamp(y / CELL - 0.5, 0, GH - 1.001),
        i = u | 0,
        j = v | 0,
        a = u - i,
        b = v - j,
        k = j * GW + i;
      return (g[k] * (1 - a) + g[k + 1] * a) * (1 - b) + (g[k + GW] * (1 - a) + g[k + GW + 1] * a) * b;
    }
    set(w, id) {
      this.w = w;
      this.st = STYLES[id] || STYLES.color;
      this.season = this.st.still ? '' : this.se0;
      this.stale = 1;
      this.full();
    }
    full() {
      this.geo(0, 0, this.W, this.Q);
      this.draw(0, 0, this.W, this.Q);
    }
    part(x0, y0, x1, y1) {
      // правка кистью: пересчёт только задетого куска (в единицах карты)
      const S = this.S,
        p = 26,
        X = x => (x - this.x0) * S,
        Y = y => (y - this.y0) * S,
        r = [Math.max(0, X(x0 - p) | 0), Math.max(0, Y(y0 - p) | 0), Math.min(this.W, Math.ceil(X(x1 + p))), Math.min(this.Q, Math.ceil(Y(y1 + p)))];
      if (r[2] <= r[0] || r[3] <= r[1]) return;
      this.geo(...r);
      if (this.st.custom) return this.draw(0, 0, this.W, this.Q);
      const q = 60 * S;
      this.draw(Math.max(0, (r[0] - q) | 0), Math.max(0, (r[1] - q) | 0), Math.min(this.W, (r[2] + q) | 0), Math.min(this.Q, (r[3] + q) | 0));
    }
    draw(x0, y0, x1, y1) {
      const st = this.st,
        c = this.c;
      this.grids(st);
      this.towns = this.opt.secret ? this.w.places : this.w.places.filter(p => !p.hidden);
      c.setTransform(1, 0, 0, 1, 0, 0);
      if (!st.custom) this.pixels(x0, y0, x1, y1);
      this.over(x0, y0, x1, y1);
    }
    over(x0, y0, x1, y1) {
      // рисунки поверх точек — только внутри куска
      const st = this.st,
        c = this.c,
        S = this.S;
      this.landAt = []; // где встанут названия стран (landNames)
      c.save();
      c.beginPath();
      c.rect(x0, y0, x1 - x0, y1 - y0);
      c.clip();
      c.scale(S, S);
      c.translate(-this.x0, -this.y0);
      c.lineCap = c.lineJoin = 'round';
      this.box = [this.x0 + x0 / S - 70, this.y0 + y0 / S - 70, this.x0 + x1 / S + 70, this.y0 + y1 / S + 90];
      this.show = { decor: this.opt.decor && this.w.look.decor, labels: this.opt.labels && this.w.look.labels, fields: this.w.look.fields, borders: this.w.look.borders };
      this.K = this.ink({ ...BASE, ...st.ink });
      if (window.MapFonts) MapFonts.dress(c, this.w.look.font); // «Шрифт названий» — вместо шрифта стиля
      this.scaled = 0;
      this.tags = []; // где подписи и украшения: сетка их обходит
      if (st.custom) st.custom(this, c);
      else st.over(this, c, this.w);
      if (this.w.look.grid && !st.hexes) grid(this, c);
      if (this.opt.secret) this.w.places.forEach(p => p.hidden && this.inb(p.x, p.y) && lock(c, p.x + 15, p.y - 20));
      c.restore();
    }
    pixels(x0, y0, x1, y1, to, skip = 0) {
      const st = this.st,
        { W, Q, S, HP, cg, fg, sd, w } = this,
        { A, A2, R, G } = this.nz,
        img = this.c.createImageData(x1 - x0, y1 - y0),
        d = img.data,
        o = { v: this, r: 0, g: 0, b: 0 },
        z = ((st.z || 30) * S) / 2,
        wp = st.warp ?? 12,
        px = st.px,
        B = w.B;
      for (let y = y0, t = 0; y < y1; y++)
        for (let x = x0, i = y * W + x0; x < x1; x++, i++, t += 4) {
          const h = HP[i],
            gx = (x < W - 1 ? HP[i + 1] : h) - (x ? HP[i - 1] : h),
            gy = (y < Q - 1 ? HP[i + W] : h) - (y ? HP[i - W] : h),
            X = this.x0 + x / S,
            Y = this.y0 + y / S,
            a = A[i],
            a2 = A2[i],
            gm = (Math.sqrt(gx * gx + gy * gy) * S) / 2;
          o.x = X;
          o.y = Y;
          o.h = h;
          o.a = a;
          o.a2 = a2;
          o.n = R[i];
          o.e = G[i];
          o.gm = gm;
          o.cd = h / (gm + 2e-4);
          const nx = -gx * z,
            ny = -gy * z;
          o.sh = (-0.55 * nx - 0.55 * ny + 0.63) / Math.sqrt(nx * nx + ny * ny + 1) / 0.63;
          const u = clamp((X + a * wp) / CELL - 0.5, 0, GW - 1.001),
            v = clamp((Y + a2 * wp) / CELL - 0.5, 0, GH - 1.001),
            ui = u | 0,
            vi = v | 0,
            p = u - ui,
            q = v - vi,
            k = vi * GW + ui,
            w0 = (1 - p) * (1 - q),
            w1 = p * (1 - q),
            w2 = (1 - p) * q,
            w3 = p * q;
          if (cg && st.hard) {
            // простой стиль: биомы без переходов, побеждает самый близкий
            const b0 = B[k],
              b1 = B[k + 1],
              b2 = B[k + GW],
              b3 = B[k + GW + 1],
              S0 = w0 + (b1 === b0 ? w1 : 0) + (b2 === b0 ? w2 : 0) + (b3 === b0 ? w3 : 0),
              S1 = w1 + (b2 === b1 ? w2 : 0) + (b3 === b1 ? w3 : 0),
              S2 = w2 + (b3 === b2 ? w3 : 0);
            const m = (S0 >= S1 && S0 >= S2 && S0 >= w3 ? k : S1 >= S2 && S1 >= w3 ? k + 1 : S2 >= w3 ? k + GW : k + GW + 1) * 3;
            o.br = cg[m];
            o.bg = cg[m + 1];
            o.bb = cg[m + 2];
          } else if (cg) {
            const m = k * 3,
              n = m + GW * 3;
            o.br = cg[m] * w0 + cg[m + 3] * w1 + cg[n] * w2 + cg[n + 3] * w3;
            o.bg = cg[m + 1] * w0 + cg[m + 4] * w1 + cg[n + 1] * w2 + cg[n + 4] * w3;
            o.bb = cg[m + 2] * w0 + cg[m + 5] * w1 + cg[n + 2] * w2 + cg[n + 5] * w3;
          }
          o.f = fg[k] * w0 + fg[k + 1] * w1 + fg[k + GW] * w2 + fg[k + GW + 1] * w3;
          o.sd = this.bil(sd, X, Y);
          px(o);
          d[t] = o.r;
          d[t + 1] = o.g;
          d[t + 2] = o.b;
          d[t + 3] = 255;
        }
      if (to) to.putImageData(img, 0, y0 + skip);
      else this.c.putImageData(img, x0, y0);
    }
    hh(x, y) {
      // высота в точке — такая же, как на холсте, но в любом месте карты
      const w = this.w,
        u = x / CELL - 0.5,
        v = y / CELL - 0.5,
        i = Math.round(u),
        j = Math.round(v),
        f = u - i,
        g = v - j,
        a = [0.5 * (0.5 - f) ** 2, 0.75 - f * f, 0.5 * (0.5 + f) ** 2],
        b = [0.5 * (0.5 - g) ** 2, 0.75 - g * g, 0.5 * (0.5 + g) ** 2];
      let h = 0;
      for (let q = 0; q < 3; q++) for (let p = 0; p < 3; p++) h += a[p] * b[q] * w.H[clamp(j + q - 1, 0, GH - 1) * GW + clamp(i + p - 1, 0, GW - 1)];
      h -= w.sea;
      return rough(h, Math.abs(h) < 0.34 ? fbm(x / 42, y / 42, 5, 201) : 0, h > 0.15 ? ridged(x / 38, y / 38, 5, 91) : 0.5);
    }
    inb(x, y) {
      const b = this.box;
      return !b || (x > b[0] && y > b[1] && x < b[2] && y < b[3]);
    }
    ink(K) {
      // краски стиля с поправкой на время года
      if (!this.season || this.season === 'summer' || !K.tree) return K;
      const se = this.season,
        t = K.tree.map((L, k) =>
          L.map(q => (se === 'winter' ? (k === 1 ? tint(q, SNOW, 0.42) : q) : k === 0 ? tint(q, se === 'autumn' ? FALL : BLOOM, se === 'autumn' ? 0.72 : 0.3) : q)),
        );
      return { ...K, tree: t, winter: se === 'winter' };
    }
    wet(s) {
      return this.season === 'winter' ? tint(s, SNOW, 0.5) : s;
    } // лёд на реках

    /* где нельзя рисовать деревья: реки, дороги, города */
    block() {
      const w = this.w,
        m = new Uint8Array(N),
        put = (x, y, r) => {
          for (let j = Math.max(0, ((y - r) / CELL) | 0); j <= Math.min(GH - 1, ((y + r) / CELL) | 0); j++)
            for (let i = Math.max(0, ((x - r) / CELL) | 0); i <= Math.min(GW - 1, ((x + r) / CELL) | 0); i++) m[j * GW + i] = 1;
        };
      w.rivers.forEach(r => r.p && r.p.forEach(p => put(p[0], p[1] + 2, 6)));
      w.roads.forEach(r => r.p && r.p.forEach(p => put(p[0], p[1] + 2, 5)));
      w.cuts.forEach(r => r.p.forEach(p => put(p[0], p[1] + 2, r.w * 0.5 + 3)));
      this.towns.forEach(p => put(p.x, p.y - 4, 22));
      w.stamps.forEach(p => put(p.x, p.y - 8 * p.s, 15 * p.s));
      return m;
    }
    peaks(step = 28) {
      // горы и холмы встают там, где высоко: рисунок следует за рельефом
      const w = this.w,
        out = [],
        cand = [];
      for (let j = 1; j < MH / step; j++)
        for (let i = 1; i < MW / step; i++) {
          let x = (i + hash(i, j, 1) - 0.5) * step,
            y = (j + hash(i, j, 2) - 0.5) * step,
            h = w.h(x, y);
          if (h < 0.17) continue;
          for (let k = 0; k < 4; k++) {
            let bx = x,
              by = y;
            for (const [a, b] of [
              [7, 0],
              [-7, 0],
              [0, 7],
              [0, -7],
            ]) {
              const q = w.h(x + a, y + b);
              if (q > h) {
                h = q;
                bx = x + a;
                by = y + b;
              }
            }
            if (bx === x && by === y) break;
            x = bx;
            y = by;
          }
          cand.push({ x, y, h, r: (i * 71 + j * 977) % 9999 });
        }
      cand.sort((a, b) => b.h - a.h);
      for (const m of cand) {
        if (w.volcs.some(v => Math.hypot(v.x - m.x, v.y - m.y) < v.r * 1.05 && w.h(v.x + v.r * 0.3, v.y) > 0.3)) continue;
        m.big = m.h > 0.4;
        m.s = m.big ? 24 + 40 * ss(0.4, 1.02, m.h) : 11 + 9 * ss(0.17, 0.4, m.h);
        if (out.every(q => Math.hypot(q.x - m.x, (q.y - m.y) * 1.45) > (q.s + m.s) * (m.big ? 0.4 : 0.62))) out.push(m);
      }
      const off = (x, y, a, b) => {
        for (let k = out.length; k--;) {
          const m = out[k];
          if (Math.abs(m.x - x) < m.s * 0.62 + a && m.y - m.s < y + b && m.y > y - b - 6) out.splice(k, 1);
        }
      };
      this.towns.forEach(p => off(p.x, p.y, 16, 8));
      w.stamps.forEach(p => off(p.x, p.y - 6 * p.s, 9 * p.s, 10 * p.s));
      w.cuts.forEach(q => q.p.forEach((p, i) => i % 3 || off(p[0], p[1], q.w * 0.3, 3)));
      w.volcs.forEach(v => {
        if (w.h(v.x + v.r * 0.3, v.y) > 0.3) out.push({ x: v.x, y: v.y + v.r * 0.42, s: v.r * 1.35, h: 1, big: 1, vol: 1, r: 5 });
      });
      return out;
    }
    scatter(step, sx, sy, f) {
      // точки по сетке со случайным сдвигом, только внутри куска
      const b = this.box || [0, 0, MW, MH],
        out = [],
        i0 = Math.max(0, Math.floor(b[0] / step) - 1),
        i1 = Math.min(MW / step, Math.ceil(b[2] / step) + 1),
        j0 = Math.max(0, Math.floor(b[1] / step) - 1),
        j1 = Math.min(MH / step, Math.ceil(b[3] / step) + 1);
      for (let j = j0; j < j1; j++)
        for (let i = i0; i < i1; i++) {
          const x = (i + hash(i, j, sx)) * step,
            y = (j + hash(i, j, sy)) * step;
          if (x < MW && y < MH && this.inb(x, y)) {
            const q = f(x, y, i, j);
            if (q) out.push(q);
          }
        }
      return out;
    }
    trees(step = 13, bl = this.block()) {
      const w = this.w;
      return this.scatter(step, 3, 4, (x, y, i, j) => {
        const f = w.at(w.F, x, y);
        if (f < 0.12 || f < hash(i, j, 5) * 0.85 || w.at(bl, x, y)) return null;
        const h = this.hh(x, y);
        return h < 0.018 || h > 0.56 ? null : { x, y, k: w.at(w.K, x, y), r: hash(i, j, 6), t: 1 };
      });
    }
    tufts(step, bl = this.block()) {
      const w = this.w;
      return this.scatter(step, 13, 14, (x, y, i, j) => {
        if (w.at(bl, x, y) || w.at(w.F, x, y) > 0.2) return null;
        const h = this.hh(x, y);
        return h < 0.03 || h > 0.3 ? null : { x, y, b: w.at(w.B, x, y), r: hash(i, j, 15) };
      });
    }
    plots() {
      // поля вокруг городов и деревень: клочья пашни на ровной земле
      const w = this.w,
        out = [];
      if (!this.show.fields) return out;
      const wet = new Set();
      w.rivers.concat(w.roads).forEach(r => r.p && r.p.forEach(p => wet.add(((p[0] / 9) | 0) + ',' + ((p[1] / 9) | 0))));
      this.towns.forEach(p => {
        const n = { village: 9, city: 12, port: 7 }[p.k];
        if (!n || !this.inb(p.x, p.y)) return;
        const r = rng(Math.round(p.x * 13 + p.y * 7) + 3),
          got = [];
        for (let k = 0, g = 90; k < n && g--;) {
          const a = r() * TAU,
            d = 27 + r() * (n * 3.4),
            x = p.x + Math.cos(a) * d * 1.25,
            y = p.y + Math.sin(a) * d * 0.8,
            W = 11 + r() * 9,
            Q = 7 + r() * 5,
            h = w.h(x, y),
            b = w.at(w.B, x, y),
            t = r(),
            v = r();
          if (
            h < 0.035 ||
            h > 0.2 ||
            (b > 1 && b !== 3) ||
            w.at(w.F, x, y) > 0.25 ||
            got.some(q => Math.abs(q.x - x) < (q.w + W) * 0.56 && Math.abs(q.y - y) < (q.h + Q) * 0.62) ||
            (Math.abs(x - p.x) < 27 && y > p.y - 34 && y < p.y + 26)
          )
            continue;
          let bad = 0;
          for (const [u, s] of [
            [0, 0],
            [-W / 2, 0],
            [W / 2, 0],
            [0, -Q / 2],
            [0, Q / 2],
          ])
            if (wet.has((((x + u) / 9) | 0) + ',' + (((y + s) / 9) | 0))) bad = 1;
          if (bad) continue;
          got.push({ x, y, w: W, h: Q, a: Math.atan2(y - p.y, x - p.x) * 0.16 + (t - 0.5) * 0.3, c: v, n: 3 + ((t * 3) | 0) });
          k++;
        }
        out.push(...got);
      });
      return out;
    }
    edges() {
      // границы стран линиями: обход клеток, где соседи чужие
      if (this.bl) return this.bl;
      const r = this.rm,
        w = this.w,
        seg = new Map(),
        out = [];
      if (!r) return (this.bl = []);
      const add = (a, b) => {
          const p = a.join(),
            q = b.join();
          if (!seg.has(p)) seg.set(p, []);
          if (!seg.has(q)) seg.set(q, []);
          seg.get(p).push(b);
          seg.get(q).push(a);
        },
        dry = i => w.H[i] - w.sea > 0.005;
      for (let j = 0; j < GH - 1; j++)
        for (let i = 0; i < GW - 1; i++) {
          const k = j * GW + i;
          if (!dry(k)) continue;
          if (r.own[k] !== r.own[k + 1] && dry(k + 1)) add([i + 1, j], [i + 1, j + 1]);
          if (r.own[k] !== r.own[k + GW] && dry(k + GW)) add([i, j + 1], [i + 1, j + 1]);
        }
      const walk = s => {
        const L = [s];
        let at = s;
        for (;;) {
          const q = seg.get(at.join());
          if (!q || !q.length) break;
          const n = q.pop(),
            back = seg.get(n.join()),
            ix = back.findIndex(z => z[0] === at[0] && z[1] === at[1]);
          if (ix >= 0) back.splice(ix, 1);
          L.push(n);
          at = n;
        }
        return L;
      };
      for (const pass of [1, 0])
        for (const [k, q] of seg)
          while (q.length && (!pass || q.length % 2)) {
            const L = walk(k.split(',').map(Number));
            if (L.length > 5) out.push(smooth(L.filter((_, i) => i % 3 === 0 || i === L.length - 1).map(p => [p[0] * CELL, p[1] * CELL])));
          }
      return (this.bl = out);
    }
  }
  const smooth = p => {
    for (let n = 2; n--;) {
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
  };

  /* вся карта крупно: точки — полосами с передышкой, рисунки — одним разом */
  async function picture(w, style, o = {}) {
    const S = o.S || 2,
      st = STYLES[style] || STYLES.color,
      cv = o.canvas || document.createElement('canvas'),
      W = (cv.width = Math.round(MW * S)),
      Q = (cv.height = Math.round(MH * S)),
      c = cv.getContext('2d'),
      nap = () => new Promise(r => setTimeout(r, 0));
    const v = Object.create(View.prototype);
    Object.assign(v, { S, x0: 0, y0: 0, W, Q, cv, c, w, st, season: st.still ? '' : o.season || '', stale: 1, opt: { labels: 1, decor: 1, secret: 0, ...o.opt } });
    v.towns = v.opt.secret ? w.places : w.places.filter(p => !p.hidden);
    v.grids(st);
    if (!st.custom) {
      const step = o.onStep ? 128 : 48; // пока рисуют, — короткими кусками: кисть не должна спотыкаться
      for (let y = 0; y < Q; y += step) {
        const n = Math.min(step, Q - y),
          top = y ? 1 : 0,
          bot = y + n < Q ? 1 : 0,
          b = new View(null, { S, y0: (y - top) / S, h: (n + top + bot) / S, season: v.season });
        Object.assign(b, { c, w, st, cg: v.cg, fg: v.fg, sd: v.sd, rm: v.rm, rk: v.rk });
        b.geo(0, 0, b.W, b.Q);
        b.pixels(0, top, b.W, top + n, c, y - top);
        if (o.onStep) o.onStep((y + n) / Q);
        await nap();
        if (o.stop && o.stop()) return null;
      }
    }
    v.over(0, 0, W, Q);
    cv.lands = v.landAt; // где встали названия стран: рядом сайт поставит герб
    return cv;
  }
  /* шрифты лежат на сайте (static/fonts/fam-*.css); холст сам их не ждёт — рисуем подписи, когда загружены */
  const FONTS = {
    parchment: ['Kurale'],
    color: ['700 Alegreya', 'italic 700 Alegreya'],
    simple: ['700 Nunito', '800 Nunito'],
    atlas: ['"PT Sans"', '700 "PT Sans"', 'italic "PT Serif"'],
    political: ['"PT Sans"', '700 "PT Sans"', 'italic "PT Serif"'],
    relief: ['500 "Alegreya Sans"', '700 "Alegreya Sans"', 'italic 500 "Alegreya Sans"'],
    topo: ['"PT Sans"', '700 "PT Sans"', 'italic "PT Serif"'],
    dark: ['600 "Cormorant SC"', '700 "Cormorant SC"'],
    old: ['"Old Standard TT"', 'italic "Old Standard TT"', '700 "Old Standard TT"'],
    sketch: ['700 Caveat'],
    hex: ['700 "Alegreya Sans"', 'italic 700 "Alegreya Sans"'],
    pixel: ['Tiny5'],
    under: ['Kurale'],
  };
  const fonts = (id, w) =>
    Promise.race([
      Promise.allSettled([
        ...(FONTS[id] || FONTS.color).map(f => {
          const m = /^((?:italic |\d+ )*)(.+)$/.exec(f);
          return document.fonts.load(m[1] + '30px ' + m[2], 'ЯжfgЁ09');
        }),
        window.MapFonts && w ? MapFonts.need([w.look.font, ...w.names.map(n => n.f)]) : 0,
      ]),
      new Promise(r => setTimeout(r, 4000)),
    ]);

  /* замочек у места, которое видит только Мастер */
  function lock(c, x, y) {
    c.save();
    c.lineWidth = 1.6;
    c.strokeStyle = '#fff';
    c.fillStyle = '#a3261c';
    c.beginPath();
    c.arc(x, y, 9, 0, TAU);
    c.fill();
    c.stroke();
    c.fillStyle = '#fff';
    c.fillRect(x - 3.6, y - 1, 7.2, 5.2);
    c.lineWidth = 1.5;
    c.beginPath();
    c.arc(x, y - 1.2, 2.3, Math.PI, 0);
    c.stroke();
    c.restore();
  }

  /* ---------- рисунки ---------- */
  const P = (c, p, z) => {
    c.beginPath();
    p.forEach((q, i) => (i ? c.lineTo(q[0], q[1]) : c.moveTo(q[0], q[1])));
    if (z) c.closePath();
  };
  const pol = (c, p) => {
    c.beginPath();
    c.moveTo(p[0][0], p[0][1]);
    for (let i = 1; i < p.length - 1; i++) c.quadraticCurveTo(p[i][0], p[i][1], (p[i][0] + p[i + 1][0]) / 2, (p[i][1] + p[i + 1][1]) / 2);
    c.lineTo(p[p.length - 1][0], p[p.length - 1][1]);
  };
  function river(c, r, col, k = 1, edge) {
    if (!r.p) return;
    const n = r.p.length,
      w = r.w * k;
    for (const [cl, ad] of edge
      ? [
          [edge, 2.4],
          [col, 0],
        ]
      : [[col, 0]]) {
      c.strokeStyle = cl;
      for (let a = 0; a < 6; a++) {
        const i0 = ((a * n) / 6) | 0,
          i1 = Math.min(n, ((((a + 1) * n) / 6) | 0) + 2);
        c.lineWidth = w * (0.3 + (0.7 * (a + 1)) / 6) + ad;
        pol(c, r.p.slice(i0, i1).length > 2 ? r.p.slice(i0, i1) : r.p);
        c.stroke();
      }
    }
  }
  function road(c, r, col, w, dash, edge) {
    // по воде дорога превращается в морской путь: редкие точки
    if (!r.p) return;
    for (const [sea, p] of r.runs || [[0, r.p]]) {
      c.setLineDash([]);
      if (sea) {
        c.strokeStyle = col;
        c.lineWidth = Math.max(1.6, w * 0.8);
        c.setLineDash([1, w * 3 + 4]);
        c.lineCap = 'round';
        pol(c, p);
        c.stroke();
        c.setLineDash([]);
        continue;
      }
      if (edge) {
        c.strokeStyle = edge;
        c.lineWidth = w + 2;
        pol(c, p);
        c.stroke();
      }
      c.strokeStyle = col;
      c.lineWidth = w;
      if (dash) c.setLineDash(dash);
      pol(c, p);
      c.stroke();
      c.setLineDash([]);
    }
  }
  function mountain(c, m, st) {
    const r = rng(m.r + 11),
      s = m.s,
      w = s * (0.98 + r() * 0.24),
      px = m.x + (r() - 0.5) * s * 0.3,
      py = m.y - s,
      lx = m.x - w * 0.62,
      rx = m.x + w * 0.66,
      by = m.y + s * 0.06,
      L = [[lx, by]],
      R = [],
      j = () => (r() - 0.5) * s * 0.11;
    for (let k = 1; k < 4; k++) {
      const t = k / 4;
      L.push([mix(lx, px, t) + s * 0.07 * Math.sin(t * 3) + j(), mix(by, py, Math.pow(t, 0.86)) + j() * 0.6]);
    }
    L.push([px, py]);
    for (let k = 1; k < 4; k++) {
      const t = k / 4;
      R.push([mix(px, rx, t) - s * 0.06 * Math.sin(t * 3) + j(), mix(py, by, Math.pow(t, 1.16)) + j() * 0.6]);
    }
    R.push([rx, by]);
    const G = [[px, py]];
    for (let k = 1; k < 5; k++) {
      const t = k / 5;
      G.push([px + (k % 2 ? 1 : -1) * s * 0.07 + (m.x + s * 0.06 - px) * t + j() * 0.6, mix(py, by, t * 0.96)]);
    }
    c.fillStyle = st.lit;
    P(c, [...L, ...R], 1);
    c.fill();
    if (st.shade) {
      c.fillStyle = st.shade;
      P(c, [...R.slice().reverse(), ...G], 1);
      c.fill();
    }
    if (st.snow && m.h > (st.winter ? 0.3 : 0.66) && !m.vol) {
      const q = 0.2 + (st.winter ? 0.16 : 0) + 0.22 * ss(0.66, 1, m.h),
        l = k => [mix(px, L[2][0], q * k), mix(py, L[2][1], q * k)],
        a = [mix(px, lx, q), mix(py, by, q)],
        b = [mix(px, rx, q * 0.9), mix(py, by, q * 0.9)];
      c.fillStyle = st.snow;
      P(c, [a, [px, py], b, [mix(px, rx, q * 0.6), mix(py, by, q * 0.74)], [px + s * 0.05, py + s * q * 1.15], [px - s * 0.06, py + s * q * 0.74]], 1);
      c.fill();
    }
    if (m.vol) {
      c.fillStyle = st.lava || st.ink;
      const a = s * 0.16;
      P(
        c,
        [
          [px - a, py + a * 0.55],
          [px - a * 0.3, py + a * 0.9],
          [px + a * 0.4, py + a * 0.6],
          [px + a, py + a * 0.75],
          [px + a * 0.6, py - a * 0.25],
          [px - a * 0.7, py - a * 0.2],
        ],
        1,
      );
      c.fill();
    }
    c.strokeStyle = st.ink;
    c.lineWidth = st.lw * (0.75 + s / 90);
    P(c, [...L, ...R]);
    c.stroke();
    c.lineWidth = st.lw * 0.62;
    P(c, G);
    c.stroke();
    if (st.hatch) {
      c.lineWidth = st.lw * 0.5;
      c.beginPath();
      const n = Math.round(s / 5.4);
      for (let k = 1; k < n; k++) {
        const t = k / n,
          gx = mix(px, m.x + s * 0.06, t) + s * 0.04,
          gy = mix(py, by, t),
          ex = mix(px, rx, Math.min(1, t + 0.16)) - s * 0.05,
          len = 0.5 + r() * 0.42;
        c.moveTo(gx + (ex - gx) * 0.12, gy + 1);
        c.lineTo(gx + (ex - gx) * len, gy + s * 0.13 * len);
      }
      c.stroke();
    }
    if (m.vol && st.smoke) {
      c.strokeStyle = st.smoke;
      c.lineWidth = st.lw * 1.1;
      let X = px,
        Y = py - 3;
      c.beginPath();
      c.moveTo(X, Y);
      for (let k = 0; k < 5; k++) {
        c.quadraticCurveTo(X + (k % 2 ? -13 : 13), Y - 6, X + 5, Y - 12);
        X += 5;
        Y -= 12;
      }
      c.stroke();
    }
  }
  function hill(c, m, st) {
    const s = m.s;
    c.fillStyle = st.winter && st.snow ? st.snow : st.hill || st.lit;
    c.beginPath();
    c.moveTo(m.x - s, m.y);
    c.quadraticCurveTo(m.x - s * 0.35, m.y - s * 1.05, m.x + s * 0.15, m.y - s * 0.72);
    c.quadraticCurveTo(m.x + s * 0.7, m.y - s * 0.5, m.x + s, m.y + 1);
    c.fill();
    c.strokeStyle = st.ink;
    c.lineWidth = st.lw * 0.72;
    c.stroke();
    if (st.hatch) {
      c.lineWidth = st.lw * 0.45;
      c.beginPath();
      for (let k = 0; k < 3; k++) {
        const x = m.x + s * (0.2 + k * 0.22);
        c.moveTo(x, m.y - s * (0.55 - k * 0.14));
        c.lineTo(x + s * 0.12, m.y - s * (0.22 - k * 0.05));
      }
      c.stroke();
    }
  }
  function tree(c, t, st, S = 1) {
    const { x, y } = t,
      s = (8.2 + t.r * 3.4) * S,
      k = st.winter && t.k === 0 ? 3 : t.k,
      col = st.tree ? st.tree[k][(t.r * st.tree[k].length) | 0] : st.lit;
    c.strokeStyle = st.ink;
    c.lineWidth = st.lw * 0.62;
    if (k === 1) {
      c.beginPath();
      c.moveTo(x, y);
      c.lineTo(x, y + 2.4 * S);
      c.stroke();
      c.fillStyle = col;
      c.beginPath();
      c.moveTo(x, y - s * 1.55);
      c.lineTo(x + s * 0.3, y - s * 0.8);
      c.lineTo(x + s * 0.18, y - s * 0.8);
      c.lineTo(x + s * 0.52, y);
      c.lineTo(x - s * 0.52, y);
      c.lineTo(x - s * 0.18, y - s * 0.8);
      c.lineTo(x - s * 0.3, y - s * 0.8);
      c.closePath();
      c.fill();
      c.stroke();
      if (st.tsh) {
        c.fillStyle = st.tsh;
        c.beginPath();
        c.moveTo(x, y - s * 1.5);
        c.lineTo(x + s * 0.5, y);
        c.lineTo(x + s * 0.04, y);
        c.fill();
      }
      return;
    }
    if (k === 3) {
      c.lineWidth = st.lw * 0.8;
      c.beginPath();
      c.moveTo(x, y + 2);
      c.lineTo(x, y - s * 0.7);
      c.lineTo(x - s * 0.42, y - s * 1.25);
      c.moveTo(x, y - s * 0.7);
      c.lineTo(x + s * 0.4, y - s * 1.2);
      c.moveTo(x, y - s * 0.45);
      c.lineTo(x + s * 0.42, y - s * 0.72);
      c.moveTo(x - s * 0.2, y - s * 0.96);
      c.lineTo(x - s * 0.05, y - s * 1.35);
      c.stroke();
      return;
    }
    if (k === 2) {
      c.beginPath();
      c.moveTo(x, y + 2);
      c.quadraticCurveTo(x - s * 0.16, y - s * 0.5, x + s * 0.08, y - s * 0.95);
      c.stroke();
      c.fillStyle = col;
      const T = [x + s * 0.08, y - s];
      for (const a of [-2.9, -2.2, -1.2, -0.35, 0.3]) {
        const ex = T[0] + Math.cos(a) * s * 0.8,
          ey = T[1] + Math.sin(a) * s * 0.42 + s * 0.16;
        c.beginPath();
        c.moveTo(T[0], T[1]);
        c.quadraticCurveTo((T[0] + ex) / 2, Math.min(T[1], ey) - s * 0.34, ex, ey);
        c.quadraticCurveTo((T[0] + ex) / 2, Math.min(T[1], ey) + s * 0.02, T[0], T[1]);
        c.fill();
        c.stroke();
      }
      return;
    }
    c.beginPath();
    c.moveTo(x, y - s * 0.2);
    c.lineTo(x, y + 2.6 * S);
    c.stroke();
    c.fillStyle = col;
    c.beginPath();
    c.arc(x - s * 0.32, y - s * 0.42, s * 0.36, 1.9, 4.6);
    c.arc(x, y - s * 0.82, s * 0.4, 3.5, 5.95);
    c.arc(x + s * 0.34, y - s * 0.42, s * 0.36, 4.9, 1.4);
    c.closePath();
    c.fill();
    c.stroke();
    if (st.tsh) {
      c.fillStyle = st.tsh;
      c.beginPath();
      c.arc(x + s * 0.26, y - s * 0.4, s * 0.38, -0.9, 2);
      c.fill();
    }
  }
  function tuft(c, t, st) {
    const { x, y, r, b } = t,
      i = st.tuft || st.ink;
    c.strokeStyle = i;
    c.lineWidth = st.lw * 0.5;
    c.beginPath();
    if (b === 3) {
      for (const d of [-3, 0, 3]) {
        c.moveTo(x + d, y);
        c.lineTo(x + d * 1.5, y - 6 - (d ? 0 : 2));
      }
      c.moveTo(x - 8, y + 1.6);
      c.lineTo(x + 8, y + 1.6);
      c.moveTo(x - 4, y + 4);
      c.lineTo(x + 5, y + 4);
    } else if (b === 2) {
      c.moveTo(x - 12, y);
      c.quadraticCurveTo(x - 4, y - 7, x + 1, y - 3);
      c.quadraticCurveTo(x + 7, y - 6, x + 13, y);
    } else if (b === 6 || b === 7) {
      c.moveTo(x - 6, y);
      c.lineTo(x - 2, y - 3);
      c.lineTo(x + 1, y + 1);
      c.lineTo(x + 6, y - 2);
      c.moveTo(x - 2, y - 3);
      c.lineTo(x - 1, y - 7);
    } else if (b === 5 || b === 4) {
      c.moveTo(x - 6, y);
      c.quadraticCurveTo(x, y - 3.4, x + 6, y);
    } else {
      for (const d of [-2, 0, 2]) {
        c.moveTo(x + d, y);
        c.lineTo(x + d * 1.7, y - 3.6);
      }
    }
    c.stroke();
  }
  /* города */
  function house(c, x, y, w, h, st) {
    c.fillStyle = st.wall;
    c.beginPath();
    c.rect(x, y - h, w, h);
    c.fill();
    c.stroke();
    c.fillStyle = st.roof;
    P(
      c,
      [
        [x - 1.2, y - h],
        [x + w / 2, y - h - w * 0.75],
        [x + w + 1.2, y - h],
      ],
      1,
    );
    c.fill();
    c.stroke();
  }
  function towerG(c, x, y, w, h, st, cone) {
    c.fillStyle = st.wall;
    c.beginPath();
    c.rect(x, y - h, w, h);
    c.fill();
    c.stroke();
    if (cone) {
      c.fillStyle = st.roof;
      P(
        c,
        [
          [x - 1.5, y - h],
          [x + w / 2, y - h - w * 1.5],
          [x + w + 1.5, y - h],
        ],
        1,
      );
      c.fill();
      c.stroke();
    } else {
      c.fillStyle = st.wall;
      for (let k = 0; k < 3; k++) {
        c.beginPath();
        c.rect(x - 1 + (k * (w + 2)) / 3, y - h - 3, (w + 2) / 3 - 0.9, 3);
        c.fill();
        c.stroke();
      }
    }
  }
  function place(c, p, st, k = 1) {
    c.save();
    c.translate(p.x, p.y);
    c.scale(k, k);
    c.strokeStyle = st.ink;
    c.lineWidth = ((st.lw * 0.72) / k) * 1.05;
    const t = p.k;
    if (t === 'city') {
      towerG(c, -16, 2, 7, 22, st, 1);
      house(c, 5, 0, 10, 9, st);
      house(c, -9, 0, 9, 11, st);
      towerG(c, 0, 3, 7, 28, st, 1);
      house(c, -20, 7, 11, 8, st);
      house(c, 8, 7, 11, 8, st);
      house(c, -6, 9, 12, 8, st);
    } else if (t === 'port') {
      towerG(c, -15, 3, 7, 21, st, 1);
      house(c, -8, 5, 11, 9, st);
      house(c, 2, 2, 10, 9, st);
      house(c, 3, 9, 11, 7, st);
      c.beginPath();
      c.moveTo(-23, 10);
      c.quadraticCurveTo(-17, 15, -9, 10);
      c.closePath();
      c.fillStyle = st.roof;
      c.fill();
      c.stroke();
      c.beginPath();
      c.moveTo(-16, 10);
      c.lineTo(-16, -1);
      c.stroke();
      c.fillStyle = st.wall;
      P(
        c,
        [
          [-16, -1],
          [-16, 7],
          [-23, 7],
        ],
        1,
      );
      c.fill();
      c.stroke();
    } else if (t === 'village') {
      house(c, -13, 1, 9, 7, st);
      house(c, 2, 0, 10, 7, st);
      house(c, -6, 6, 10, 7, st);
    } else if (t === 'castle') {
      c.fillStyle = st.wall;
      c.beginPath();
      c.rect(-13, -10, 26, 14);
      c.fill();
      c.stroke();
      towerG(c, -18, 5, 9, 24, st);
      towerG(c, 9, 5, 9, 24, st);
      c.fillStyle = st.ink;
      c.beginPath();
      c.arc(0, 0, 4, Math.PI, 0);
      c.lineTo(4, 5);
      c.lineTo(-4, 5);
      c.fill();
      c.beginPath();
      c.moveTo(0, -10);
      c.lineTo(0, -24);
      c.stroke();
      c.fillStyle = st.flag || st.roof;
      P(
        c,
        [
          [0, -24],
          [10, -21],
          [0, -17],
        ],
        1,
      );
      c.fill();
      c.stroke();
    } else if (t === 'ruins') {
      c.fillStyle = st.wall;
      for (const [x, h] of [
        [-13, 16],
        [-5, 9],
        [3, 19],
        [11, 12],
      ]) {
        c.beginPath();
        c.rect(x - 2.4, 4 - h, 4.8, h);
        c.fill();
        c.stroke();
      }
      P(c, [
        [-17, -13],
        [-8, -15],
      ]);
      c.stroke();
      P(c, [
        [-18, 5],
        [16, 5],
      ]);
      c.stroke();
    } else if (t === 'tower') {
      towerG(c, -5, 5, 10, 30, st, 1);
      c.fillStyle = st.ink;
      c.beginPath();
      c.arc(0, -14, 1.7, 0, TAU);
      c.fill();
      P(c, [
        [-11, 5],
        [11, 5],
      ]);
      c.stroke();
    } else if (t === 'dungeon') {
      c.fillStyle = st.wall;
      c.beginPath();
      c.moveTo(-15, 5);
      c.quadraticCurveTo(-14, -16, 0, -17);
      c.quadraticCurveTo(14, -16, 15, 5);
      c.closePath();
      c.fill();
      c.stroke();
      c.fillStyle = st.ink;
      c.beginPath();
      c.moveTo(-7, 5);
      c.quadraticCurveTo(-7, -8, 0, -8);
      c.quadraticCurveTo(7, -8, 7, 5);
      c.fill();
    } else if (t === 'temple') {
      c.fillStyle = st.wall;
      c.beginPath();
      c.rect(-13, -9, 26, 13);
      c.fill();
      c.stroke();
      for (const x of [-8, -3, 3, 8])
        (P(c, [
          [x, -9],
          [x, 4],
        ]),
          c.stroke());
      c.fillStyle = st.roof;
      P(
        c,
        [
          [-16, -9],
          [0, -20],
          [16, -9],
        ],
        1,
      );
      c.fill();
      c.stroke();
    } else if (t === 'camp') {
      c.fillStyle = st.wall;
      P(
        c,
        [
          [-14, 5],
          [-1, -15],
          [12, 5],
        ],
        1,
      );
      c.fill();
      c.stroke();
      c.fillStyle = st.roof;
      P(
        c,
        [
          [-5, 5],
          [-1, -9],
          [4, 5],
        ],
        1,
      );
      c.fill();
      c.stroke();
      P(c, [
        [-4, -19],
        [-1, -15],
        [3, -20],
      ]);
      c.stroke();
    } else if (t === 'danger') {
      c.fillStyle = st.wall;
      c.beginPath();
      c.moveTo(-5, 4);
      c.lineTo(-5, 0);
      c.bezierCurveTo(-14, -4, -12, -19, 0, -19);
      c.bezierCurveTo(12, -19, 14, -4, 5, 0);
      c.lineTo(5, 4);
      c.closePath();
      c.fill();
      c.stroke();
      c.fillStyle = st.ink;
      for (const x of [-4.4, 4.4]) {
        c.beginPath();
        c.arc(x, -8, 2.7, 0, TAU);
        c.fill();
      }
      P(
        c,
        [
          [0, -4],
          [-1.6, -1],
          [1.6, -1],
        ],
        1,
      );
      c.fill();
      P(c, [
        [-1.8, 4],
        [-1.8, 1],
      ]);
      c.stroke();
      P(c, [
        [1.8, 4],
        [1.8, 1],
      ]);
      c.stroke();
    } else if (t === 'treasure') {
      c.strokeStyle = st.flag || st.roof;
      c.lineWidth = 4.4;
      P(c, [
        [-9, -13],
        [9, 3],
      ]);
      c.stroke();
      P(c, [
        [9, -14],
        [-8, 4],
      ]);
      c.stroke();
    } else {
      c.fillStyle = st.flag || st.roof;
      P(
        c,
        Array.from({ length: 10 }, (_, q) => [Math.sin((q * TAU) / 10) * (q % 2 ? 4.4 : 11), -5 - Math.cos((q * TAU) / 10) * (q % 2 ? 4.4 : 11)]),
        1,
      );
      c.fill();
      c.stroke();
    }
    c.restore();
  }
  /* ---------- подписи ---------- */
  function text(c, s, x, y, o) {
    c.font = o.font;
    c.textAlign = o.al || 'center';
    c.textBaseline = o.bl || 'middle';
    if (o.halo) {
      c.strokeStyle = o.halo;
      c.lineWidth = o.hw || 5;
      c.lineJoin = 'round';
      c.strokeText(s, x, y);
    }
    c.fillStyle = o.fill;
    c.fillText(s, x, y);
  }
  function arc(c, n, o) {
    // название вдоль дуги, буквы вразрядку
    c.save();
    c.translate(n.x, n.y);
    c.rotate(n.ang || 0);
    c.font = o.font;
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    const L = n.len,
      b = n.bend || 0,
      ch = [...(o.up ? n.t.toUpperCase() : n.t)],
      ws = ch.map(q => c.measureText(q).width),
      sum = ws.reduce((a, q) => a + q, 0),
      gap = Math.max(0.6, (L - sum) / Math.max(1, ch.length - 1));
    let x = -(sum + gap * (ch.length - 1)) / 2;
    const F = u => {
      const t = u / (L / 2);
      return [u, -b * (1 - t * t)];
    };
    const pos = ch.map((q, i) => {
      const m = x + ws[i] / 2;
      x += ws[i] + gap;
      const [a, d] = F(m),
        [e, g] = F(m + 1);
      return [q, a, d, Math.atan2(g - d, e - a)];
    });
    for (const pass of o.halo ? [0, 1] : [1])
      for (const [q, a, d, r] of pos) {
        c.save();
        c.translate(a, d);
        c.rotate(r);
        if (pass) {
          c.fillStyle = o.fill;
          c.fillText(q, 0, 0);
        } else {
          c.strokeStyle = o.halo;
          c.lineWidth = o.hw || 5;
          c.lineJoin = 'round';
          c.strokeText(q, 0, 0);
        }
        c.restore();
      }
    c.restore();
  }
  /* у подписи могут быть свои шрифт (f), размер (s), цвет (ink) и обводка (halo); остальное — от стиля */
  function mine(c, n, q, draw) {
    const s = n.s || 1,
      o = { ...q, fill: n.ink || q.fill, halo: n.halo ?? q.halo };
    if (s !== 1) Object.assign(o, { font: q.font.replace(/([\d.]+)px/, (_, k) => k * s + 'px'), hw: (q.hw || 5) * s });
    if (n.f && window.MapFonts) MapFonts.pen(c, n.f, () => draw(o));
    else draw(o);
  }
  function labels(v, c, o) {
    const w = v.w,
      K = v.K,
      box = [];
    v.tags.push(box);
    w.stamps
      .slice()
      .sort((a, b) => a.y - b.y)
      .forEach(q => {
        if (v.inb(q.x, q.y)) stamp(c, q, K);
        const r = 20 * q.s;
        box.push([q.x - r, q.y - r * 1.6, q.x + r, q.y + 6, 0.8]);
      });
    if (!v.show.labels) return [];
    const wf = (o.sea || o.city).font.replace(/\d+px/, '18px');
    w.rivers.forEach(r => r.t && r.p && along(c, r, { font: wf, fill: K.riv, halo: K.halo }));
    w.names.forEach(n => {
      const q = o[n.k] || o.land;
      if (q) mine(c, n, q, m => (o.flat ? text(c, n.t, n.x, n.y, m) : arc(c, n, m)));
      if (!q) return;
      const g = n.ang || 0,
        m = Math.max(2, Math.round(n.len / 34));
      for (let k = 0; k <= m; k++) {
        const u = (k / m - 0.5) * n.len,
          d = -(n.bend || 0) * (1 - ((2 * u) / n.len) ** 2),
          X = n.x + Math.cos(g) * u - Math.sin(g) * d,
          Y = n.y + Math.sin(g) * u + Math.cos(g) * d;
        box.push([X - 17, Y - 15, X + 17, Y + 15, 1.5]);
      }
    });
    v.towns.forEach(p => {
      const r = o.dot ? 9 : 24 * (o.k || 1);
      box.push([p.x - r, p.y - r, p.x + r, p.y + (o.dot ? 9 : 12), 1, p.id]);
    });
    v.towns
      .slice()
      .sort((a, b) => (b.cap || 0) - (a.cap || 0))
      .forEach(p => {
        const q = p.cap || p.k === 'city' ? o.city : o.town;
        c.font = q.font;
        const s = o.up && p.cap ? p.t.toUpperCase() : p.t,
          W = c.measureText(s).width / 2 + 3,
          z = q.z || 10,
          d = o.dot ? 0 : 1,
          k = o.k || 1,
          C = d
            ? [
                [0, 14 * k + z],
                [0, -31 * k - z * 0.6],
                [W + 24 * k, -2],
                [-W - 24 * k, -2],
                [W + 14, 17 * k + z],
                [-W - 14, 17 * k + z],
              ]
            : [
                [W + 9, -1],
                [-W - 9, -1],
                [0, -z - 6],
                [0, z + 7],
                [W + 5, z + 3],
                [W + 5, -z - 3],
              ];
        let best = null,
          bs = 1e9;
        C.forEach(([a, b], i) => {
          const x = p.x + a,
            y = p.y + b,
            B = [x - W, y - z, x + W, y + z];
          let sc = i * 0.16;
          if (B[0] < 34 || B[1] < 30 || B[2] > MW - 34 || B[3] > MH - 30) sc += 9;
          for (const q of box)
            if (q[5] !== p.id) {
              const ox = Math.min(B[2], q[2]) - Math.max(B[0], q[0]),
                oy = Math.min(B[3], q[3]) - Math.max(B[1], q[1]);
              if (ox > 0 && oy > 0) sc += (1 + ((ox * oy) / (4 * W * z)) * 3) * q[4];
            }
          if (sc < bs) {
            bs = sc;
            best = [x, y, B];
          }
        });
        box.push([...best[2], 1]);
        text(c, s, best[0], best[1], q);
      });
    if (v.show.borders && !v.st.realms) landNames(v, c, { ...(o.mount || o.city), fill: K.edge }, box);
    return box;
  }
  /* ---------- сетка с номерами поверх любого стиля: look.grid — миль в гексе ---------- */
  const ROUND = [0.25, 0.5, 1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 18, 24, 30, 36, 48, 60, 80, 100, 120, 150, 200, 300, 400, 500, 600, 800, 1000, 1500, 2000, 3000, 5000];
  const miles = n => String(n).replace('.', ',') + (n % 1 ? ' мили' : n % 10 === 1 && n % 100 !== 11 ? ' миля' : n % 10 > 1 && n % 10 < 5 && (n % 100 < 12 || n % 100 > 14) ? ' мили' : ' миль');
  // мелкий, средний и крупный гекс для ширины этой карты, мили круглые
  const gridSizes = w => [...new Set([29, 44, 62].map(u => ROUND.reduce((a, b) => (Math.abs(Math.log((b / w.miles) * MW / u)) < Math.abs(Math.log((a / w.miles) * MW / u)) ? b : a))))];
  // куски отрезка a—b вне прямоугольников L
  function outside(a, b, L) {
    let free = [[0, 1]];
    const dx = b[0] - a[0], dy = b[1] - a[1];
    for (const q of L) {
      let lo = 0, hi = 1;
      for (const [p, d, m, n] of [[a[0], dx, q[0], q[2]], [a[1], dy, q[1], q[3]]]) {
        if (Math.abs(d) < 1e-9) { if (p < m || p > n) hi = -1; continue; }
        const u = (m - p) / d, z = (n - p) / d;
        lo = Math.max(lo, Math.min(u, z));
        hi = Math.min(hi, Math.max(u, z));
      }
      if (hi <= lo) continue;
      free = free.flatMap(([s, e]) => (hi <= s || lo >= e ? [[s, e]] : [[s, lo], [hi, e]].filter(k => k[1] - k[0] > 0.02)));
    }
    return free.map(([s, e]) => [a[0] + dx * s, a[1] + dy * s, a[0] + dx * e, a[1] + dy * e]);
  }
  function grid(v, c) {
    const w = v.w, dy = (w.look.grid / w.miles) * MW, R = dy / Math.sqrt(3), dx = R * 1.5, m = v.show.decor ? 30 : 0;
    if (dy < 14) return;                                                             // карту сильно растянули: такие гексы не прочесть
    const L = v.tags.flat().filter(q => q[5] === undefined).concat(v.towns.map(p => [p.x - 13, p.y - 20, p.x + 13, p.y + 9])), z = clamp(dy * 0.25, 7.5, 14), cos = [1, 0.5, -0.5, -1], sin = [0, 1, 1, 0];
    const [ink, halo] = v.st.net || [v.K.ink, v.K.halo];                              // тёмным стилям — свои светлые номера
    c.save();
    c.beginPath();
    c.rect(m, m, MW - m * 2, MH - m * 2);
    c.clip();
    const land = new Path2D(), sea = new Path2D(), nums = [];
    for (let q = -1; q * dx < MW + R; q++)
      for (let r = -1; r * dy < MH + dy; r++) {
        const x = q * dx, y = r * dy + (q & 1 ? dy / 2 : 0), dry = w.h(clamp(x, 0, MW - 1), clamp(y, 0, MH - 1)) >= 0;
        if (!v.inb(x, y)) continue;
        const near = L.filter(b => b[0] < x + R && b[2] > x - R && b[1] < y + dy && b[3] > y - dy);
        for (let k = 0; k < 3; k++) {
          const a = [x + cos[k] * R, y + (sin[k] * dy) / 2], b = [x + cos[k + 1] * R, y + (sin[k + 1] * dy) / 2], wet = w.h(clamp((a[0] + b[0]) / 2, 0, MW - 1), clamp((a[1] + b[1]) / 2, 0, MH - 1)) < 0;
          for (const s of outside(a, b, near)) { const to = wet ? sea : land; to.moveTo(s[0], s[1]); to.lineTo(s[2], s[3]); }
        }
        if (!dry || q < 0 || r < 0) continue;
        const at = [y - dy / 2 + z * 0.8, y + dy / 2 - z * 0.7].find(Y => !near.some(b => b[0] < x + z * 1.2 && b[2] > x - z * 1.2 && b[1] < Y + z * 0.5 && b[3] > Y - z * 0.5));
        if (at !== undefined && x > m + z && y > m + z && x < MW - m - z && y < MH - m - z) nums.push([String(q).padStart(2, '0') + String(r).padStart(2, '0'), x, at]);
      }
    c.strokeStyle = ink;
    c.lineWidth = 0.9;
    c.globalAlpha = 0.22;
    c.stroke(sea);
    c.globalAlpha = 0.42;
    c.stroke(land);
    c.globalAlpha = 0.85;
    for (const [s, x, y] of nums) text(c, s, x, y, { font: `700 ${z.toFixed(1)}px Alegreya Sans,Arial,sans-serif`, fill: ink, halo, hw: 2.6 });
    if (v.show.decor && !v.scaled) text(c, 'гекс — ' + miles(w.look.grid), m + 16, MH - m - 16, { font: '700 17px Alegreya Sans,Arial,sans-serif', fill: ink, halo, hw: 4, al: 'left' });   // масштаба у стиля нет — размер гекса подписан в углу
    c.restore();
  }
  /* ---------- украшения ---------- */
  function spots(v) {
    const w = v.w,
      tk = w.names
        .map(n => [n.x - n.len / 2 - 12, n.y - 34, n.x + n.len / 2 + 12, n.y + 34])
        .concat(
          v.towns.map(p => [p.x - 70, p.y - 40, p.x + 70, p.y + 40]),
          w.stamps.map(p => [p.x - 34 * p.s, p.y - 50 * p.s, p.x + 34 * p.s, p.y + 16 * p.s]),
        );
    return (bw, bh, near) => {
      let best = null,
        bs = 1e9;
      for (let y = 46 + bh / 2; y <= MH - 46 - bh / 2; y += 18)
        for (let x = 46 + bw / 2; x <= MW - 46 - bw / 2; x += 18) {
          const B = [x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2];
          if (tk.some(q => q[0] < B[2] && q[2] > B[0] && q[1] < B[3] && q[3] > B[1])) continue;
          let bad = 0;
          for (let a = 0; a <= 6 && bad < 1; a++) for (let b = 0; b <= 4; b++) if (w.h(B[0] + (bw * a) / 6, B[1] + (bh * b) / 4) > -0.04) bad++;
          if (bad) continue;
          const s = Math.min(...near.map(([a, b, k]) => Math.hypot(x - a, y - b) + (k || 0)));
          if (s < bs) {
            bs = s;
            best = [x, y, B];
          }
        }
      if (best) {
        tk.push([best[2][0] - 14, best[2][1] - 14, best[2][2] + 14, best[2][3] + 14]);
        v.tags.push([[...best[2], 1]]);
        return best;
      }
      return null;
    };
  }
  function compass(c, x, y, r, o) {
    c.save();
    c.translate(x, y);
    c.lineWidth = o.lw || 1.2;
    c.strokeStyle = o.ink;
    for (const q of o.rings || [0.62, 0.7]) {
      c.beginPath();
      c.arc(0, 0, r * q, 0, TAU);
      c.stroke();
    }
    const ray = (a, l, w) => {
      c.save();
      c.rotate(a);
      c.fillStyle = o.a;
      P(
        c,
        [
          [0, -l],
          [-w, -w],
          [0, 0],
        ],
        1,
      );
      c.fill();
      c.stroke();
      c.fillStyle = o.b;
      P(
        c,
        [
          [0, -l],
          [w, -w],
          [0, 0],
        ],
        1,
      );
      c.fill();
      c.stroke();
      c.restore();
    };
    if (!o.few) for (let k = 0; k < 8; k++) ray((k * TAU) / 8 + TAU / 16, r * 0.56, r * 0.07);
    for (let k = 0; k < 4; k++) ray((k * TAU) / 4 + TAU / 8, r * 0.74, r * 0.11);
    for (let k = 0; k < 4; k++) ray((k * TAU) / 4, r, r * 0.15);
    c.restore();
    if (o.font)
      for (const [s, a, b] of [
        ['С', 0, -1],
        ['Ю', 0, 1],
        ['З', -1, 0],
        ['В', 1, 0],
      ])
        text(c, s, x + a * (r + 13), y + b * (r + 13), { font: o.font, fill: o.ink, halo: o.halo });
  }
  function scale(c, v, x, y, o) {
    const w = v.w,
      step = [0.5, 1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000].find(q => (q / w.miles) * MW > 58) || 10000,
      u = (step / w.miles) * MW;
    c.lineWidth = 1.3;
    c.strokeStyle = o.ink;
    for (let k = 0; k < 3; k++) {
      c.fillStyle = k % 2 ? o.b : o.a;
      c.beginPath();
      c.rect(x - u * 1.5 + k * u, y, u, 6);
      c.fill();
      c.stroke();
    }
    for (let k = 0; k < 4; k++) text(c, String(k * step).replace('.', ','), x - u * 1.5 + k * u, y - 10, { font: o.font, fill: o.ink, halo: o.halo, hw: 4 });
    text(c, 'миль', x + u * 1.5 + 8, y + 4, { font: o.font, fill: o.ink, halo: o.halo, hw: 4, al: 'left' });
    v.scaled = 1;
    if (w.look.grid) text(c, 'гекс — ' + miles(w.look.grid), x, y + 20, { font: o.font, fill: o.ink, halo: o.halo, hw: 4 });
  }
  function serpent(c, x, y, s, o) {
    c.save();
    c.translate(x, y);
    c.scale(s, s);
    c.strokeStyle = o.ink;
    c.lineWidth = o.lw / s;
    const hump = (a, r) => {
      c.fillStyle = o.fill;
      c.beginPath();
      c.moveTo(a - r, 0);
      c.bezierCurveTo(a - r, -r * 1.5, a + r, -r * 1.5, a + r, 0);
      c.lineTo(a + r * 0.52, 0);
      c.bezierCurveTo(a + r * 0.45, -r * 0.72, a - r * 0.45, -r * 0.72, a - r * 0.52, 0);
      c.closePath();
      c.fill();
      c.stroke();
      c.beginPath();
      for (let k = -2; k <= 2; k++) {
        c.moveTo(a + k * r * 0.3, -r * (1.1 - Math.abs(k) * 0.13));
        c.lineTo(a + k * r * 0.33 + 1, -r * (1.32 - Math.abs(k) * 0.16));
      }
      c.stroke();
    };
    hump(26, 11);
    hump(1, 14);
    c.fillStyle = o.fill;
    c.beginPath();
    c.moveTo(-32, 0);
    c.bezierCurveTo(-34, -16, -20, -20, -24, -32);
    c.bezierCurveTo(-27, -41, -40, -40, -47, -33);
    c.lineTo(-52, -31);
    c.lineTo(-45, -29);
    c.lineTo(-50, -26);
    c.bezierCurveTo(-42, -23, -36, -27, -34, -27);
    c.bezierCurveTo(-34, -18, -46, -12, -43, 0);
    c.closePath();
    c.fill();
    c.stroke();
    c.fillStyle = o.ink;
    c.beginPath();
    c.arc(-39, -33, 1.4, 0, TAU);
    c.fill();
    c.beginPath();
    c.moveTo(-29, -38);
    c.lineTo(-22, -44);
    c.lineTo(-24, -35);
    c.stroke();
    c.beginPath();
    c.moveTo(42, 0);
    c.quadraticCurveTo(48, -8, 44, -15);
    c.lineTo(50, -12);
    c.lineTo(55, -16);
    c.quadraticCurveTo(54, -4, 47, 0);
    c.stroke();
    for (const [a, b, l] of [
      [-50, 3, 16],
      [-14, 4, 26],
      [14, 3, 24],
      [38, 4, 20],
    ]) {
      c.beginPath();
      c.moveTo(a, b);
      c.quadraticCurveTo(a + l / 4, b - 3, a + l / 2, b);
      c.quadraticCurveTo(a + l * 0.75, b + 3, a + l, b);
      c.stroke();
    }
    c.restore();
  }
  function ship(c, x, y, s, o) {
    c.save();
    c.translate(x, y);
    c.scale(s, s);
    c.strokeStyle = o.ink;
    c.lineWidth = o.lw / s;
    c.beginPath();
    for (const [a, b, d] of [
      [-8, 0, -34],
      [8, 0, -38],
    ]) {
      c.moveTo(a, b);
      c.lineTo(a, d);
    }
    c.stroke();
    c.fillStyle = o.sail;
    for (const [a, t, w, h] of [
      [-8, -30, 9, 12],
      [-8, -16, 11, 13],
      [8, -35, 9, 13],
      [8, -20, 12, 16],
    ]) {
      c.beginPath();
      c.moveTo(a - w * 0.8, t);
      c.lineTo(a + w * 0.8, t);
      c.quadraticCurveTo(a + w * 1.35, t + h * 0.5, a + w * 0.9, t + h);
      c.quadraticCurveTo(a, t + h * 0.72, a - w * 0.9, t + h);
      c.quadraticCurveTo(a - w * 0.3, t + h * 0.5, a - w * 0.8, t);
      c.fill();
      c.stroke();
    }
    c.fillStyle = o.fill;
    c.beginPath();
    c.moveTo(-24, -7);
    c.lineTo(-17, -3);
    c.lineTo(17, -3);
    c.lineTo(27, -9);
    c.quadraticCurveTo(22, 6, 14, 8);
    c.lineTo(-14, 8);
    c.quadraticCurveTo(-22, 4, -24, -7);
    c.closePath();
    c.fill();
    c.stroke();
    c.beginPath();
    c.moveTo(-19, 1);
    c.lineTo(20, 1);
    c.moveTo(8, -38);
    c.lineTo(15, -41);
    c.lineTo(8, -43);
    c.moveTo(-30, 10);
    c.quadraticCurveTo(-22, 6, -14, 10);
    c.quadraticCurveTo(-5, 14, 4, 10);
    c.quadraticCurveTo(14, 6, 24, 10);
    c.stroke();
    c.restore();
  }
  function ribbon(c, x, y, w, h, o) {
    c.strokeStyle = o.ink;
    c.lineWidth = 1.6;
    c.fillStyle = o.b;
    for (const s of [-1, 1]) {
      P(
        c,
        [
          [x + s * (w / 2 - 16), y - h / 2 + 9],
          [x + s * (w / 2 + 26), y - h / 2 + 9],
          [x + s * (w / 2 + 13), y + 9],
          [x + s * (w / 2 + 26), y + h / 2 + 9],
          [x + s * (w / 2 - 16), y + h / 2 + 9],
        ],
        1,
      );
      c.fill();
      c.stroke();
      c.fillStyle = o.ink;
      P(
        c,
        [
          [x + s * (w / 2 - 16), y + h / 2],
          [x + (s * w) / 2, y + h / 2],
          [x + s * (w / 2 - 16), y + h / 2 + 9],
        ],
        1,
      );
      c.fill();
      c.fillStyle = o.b;
    }
    c.fillStyle = o.a;
    c.beginPath();
    c.rect(x - w / 2, y - h / 2, w, h);
    c.fill();
    c.stroke();
  }
  function frame(c, o) {
    c.strokeStyle = o.ink;
    c.lineWidth = 2.4;
    c.strokeRect(14, 14, MW - 28, MH - 28);
    c.lineWidth = 1;
    c.strokeRect(20, 20, MW - 40, MH - 40);
    c.strokeRect(31, 31, MW - 62, MH - 62);
    c.fillStyle = o.ink;
    const n = 40,
      m = 25;
    for (let k = 0; k < n; k += 2) {
      const a = (MW - 62) / n;
      c.fillRect(31 + k * a, 22.5, a, 6);
      c.fillRect(31 + k * a, MH - 28.5, a, 6);
    }
    for (let k = 0; k < m; k += 2) {
      const a = (MH - 62) / m;
      c.fillRect(22.5, 31 + k * a, 6, a);
      c.fillRect(MW - 28.5, 31 + k * a, 6, a);
    }
  }
  const ordered = (v, c, st, tr, o = {}) => {
    const L = [...v.peaks(o.pk).filter(m => v.inb(m.x, m.y)), ...(tr ? v.trees(o.step || 13) : [])];
    under(v, c);
    if (o.towns) v.towns.forEach(p => L.push({ ...p, town: 1 }));
    L.sort((a, b) => a.y + (a.town ? 6 : 0) - b.y - (b.town ? 6 : 0));
    for (const g of L) g.town ? place(c, g, st, o.tk || 1) : g.t ? tree(c, g, st, o.ts || 1) : g.big ? mountain(c, g, st) : hill(c, g, st);
  };
  const mixc = (o, r, g, b, t) => {
      o.r += (r - o.r) * t;
      o.g += (g - o.g) * t;
      o.b += (b - o.b) * t;
    },
    mul = (o, k) => {
      o.r *= k;
      o.g *= k;
      o.b *= k;
    };
  const WOODC = { autumn: [150, 92, 38, 0.7], winter: [176, 184, 182, 0.62], spring: [104, 158, 62, 0.4] };
  const mixw = (o, r, g, b, t) => {
    const q = WOODC[o.v.season];
    if (q) {
      r += (q[0] - r) * q[3];
      g += (q[1] - g) * q[3];
      b += (q[2] - b) * q[3];
    }
    mixc(o, r, g, b, t);
  }; // лес с высоты: осенью рыжий, зимой белёсый
  const ramp = (R, h) => {
    let k = 0;
    while (k < R.length - 2 && h > R[k + 1][0]) k++;
    const a = R[k],
      b = R[k + 1],
      t = clamp((h - a[0]) / (b[0] - a[0]));
    return [mix(a[1][0], b[1][0], t), mix(a[1][1], b[1][1], t), mix(a[1][2], b[1][2], t)];
  };
  const lut = R => {
    const n = 512,
      T = new Float32Array(n * 3),
      lo = R[0][0],
      hi = R[R.length - 1][0];
    for (let i = 0; i < n; i++) {
      const q = ramp(R, lo + ((hi - lo) * i) / (n - 1));
      T.set(q, i * 3);
    }
    return (o, h) => {
      const i = clamp((((h - lo) / (hi - lo)) * (n - 1)) | 0, 0, n - 1) * 3;
      o.r = T[i];
      o.g = T[i + 1];
      o.b = T[i + 2];
    };
  };
  /* ---------- то, что лежит под горами и деревьями: поля, каньоны, скалы, мосты и броды ---------- */
  function plot(c, q, K) {
    const P4 = [
        [-0.5, -0.5],
        [0.5, -0.42],
        [0.46, 0.5],
        [-0.54, 0.44],
      ].map(([a, b]) => [a * q.w, b * q.h]),
      C = K.plot;
    c.save();
    c.translate(q.x, q.y);
    c.rotate(q.a);
    c.fillStyle = C[(q.c * C.length) | 0];
    P(c, P4, 1);
    c.fill();
    c.strokeStyle = K.ink;
    c.globalAlpha = 0.55;
    c.lineWidth = K.lw * 0.42;
    c.stroke();
    c.beginPath();
    for (let k = 1; k < q.n; k++) {
      const t = k / q.n - 0.5;
      if (q.c > 0.5) {
        c.moveTo(t * q.w, -q.h * 0.44);
        c.lineTo(t * q.w - q.w * 0.03, q.h * 0.44);
      } else {
        c.moveTo(-q.w * 0.48, t * q.h);
        c.lineTo(q.w * 0.46, t * q.h + q.h * 0.05);
      }
    }
    c.stroke();
    c.restore();
  }
  function normals(p) {
    return p.map((q, i) => {
      const a = p[Math.max(0, i - 1)],
        b = p[Math.min(p.length - 1, i + 1)],
        l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      return [-(b[1] - a[1]) / l, (b[0] - a[0]) / l];
    });
  }
  function evenly(p, step) {
    // точки вдоль линии через равные промежутки
    const out = [p[0]];
    let left = step;
    for (let i = 1; i < p.length; i++) {
      let [x, y] = p[i - 1],
        d = Math.hypot(p[i][0] - x, p[i][1] - y);
      while (d >= left && d > 0) {
        const t = left / d;
        x += (p[i][0] - x) * t;
        y += (p[i][1] - y) * t;
        d -= left;
        out.push([x, y]);
        left = step;
      }
      left -= d;
    }
    if (out.length < 2) out.push(p[p.length - 1]);
    return out;
  }
  function cut(c, q, K) {
    // каньон: рваная щель со стенами; скала: обрыв с зубцами вниз
    const p = evenly(q.p, 7),
      n = normals(p),
      m = p.length - 1,
      j = (i, s) => 0.78 + hash(i, s, Math.round(p[0][0])) * 0.5;
    if (m < 1) return;
    c.strokeStyle = K.ink;
    if (q.k === 'cliff') {
      const s = q.side || 1;
      c.lineWidth = K.lw * 1.15;
      pol(c, p);
      c.stroke();
      c.lineWidth = K.lw * 0.62;
      c.beginPath();
      for (let i = 0; i <= m; i++) {
        const l = q.w * 0.5 * j(i, 3) * (0.45 + 0.55 * Math.sin(Math.PI * clamp(i / m, 0.06, 0.94)));
        c.moveTo(p[i][0], p[i][1]);
        c.lineTo(p[i][0] + n[i][0] * s * l + 1.2, p[i][1] + n[i][1] * s * l);
      }
      c.stroke();
      return;
    }
    const half = i => q.w * 0.5 * (0.16 + 0.84 * Math.sqrt(Math.sin(Math.PI * clamp(i / m, 0.012, 0.988)))),
      L = p.map((a, i) => [a[0] + n[i][0] * half(i) * j(i, 1), a[1] + n[i][1] * half(i) * j(i, 1)]),
      R = p.map((a, i) => [a[0] - n[i][0] * half(i) * j(i, 2), a[1] - n[i][1] * half(i) * j(i, 2)]);
    c.fillStyle = K.deep;
    P(c, [...L, ...R.slice().reverse()], 1);
    c.fill();
    c.lineWidth = K.lw * 0.95;
    P(c, L);
    c.stroke();
    P(c, R);
    c.stroke();
    c.lineWidth = K.lw * 0.5;
    c.beginPath();
    for (let i = 0; i <= m; i++)
      for (const [E, o] of [
        [L, 0.52],
        [R, 0.36],
      ]) {
        c.moveTo(E[i][0], E[i][1]);
        c.lineTo(mix(E[i][0], p[i][0], o * j(i, 5)) + 0.8, mix(E[i][1], p[i][1], o * j(i, 5)) + 1.4);
      }
    c.stroke();
  }
  function ford(c, q, K) {
    // мост — доски поперёк реки, брод — камни, паром — лодка; none — ничего
    if (q.k === 'none') return;
    c.save();
    c.translate(q.x, q.y);
    const l = q.w * 0.5 + 5.5;
    c.strokeStyle = K.ink;
    c.lineWidth = K.lw * 0.6;
    if (q.k === 'ferry') {
      c.fillStyle = K.roof;
      c.beginPath();
      c.moveTo(-8, -1);
      c.quadraticCurveTo(0, 8, 9, -2);
      c.closePath();
      c.fill();
      c.stroke();
      P(c, [
        [0, 1],
        [0, -11],
      ]);
      c.stroke();
      c.fillStyle = K.wall;
      P(
        c,
        [
          [0, -11],
          [7, -4],
          [0, -3],
        ],
        1,
      );
      c.fill();
      c.stroke();
      c.restore();
      return;
    }
    c.rotate(q.a);
    if (q.k === 'ford') {
      c.fillStyle = K.wall;
      for (let k = -1.5; k <= 1.5; k++) {
        c.beginPath();
        c.ellipse(k * l * 0.5, k % 1 ? hash(k * 2, 1, 4) * 2.4 - 1.2 : 0, 1.9, 1.5, 0, 0, TAU);
        c.fill();
        c.stroke();
      }
      c.restore();
      return;
    }
    c.fillStyle = K.wall;
    c.beginPath();
    c.rect(-l, -3.6, l * 2, 7.2);
    c.fill();
    c.beginPath();
    for (let k = -l + 3; k < l; k += 3) {
      c.moveTo(k, -3.2);
      c.lineTo(k, 3.2);
    }
    c.stroke();
    c.lineWidth = K.lw * 0.95;
    for (const s of [-1, 1]) {
      P(c, [
        [-l - 2.6, s * 6],
        [-l, s * 3.6],
        [l, s * 3.6],
        [l + 2.6, s * 6],
      ]);
      c.stroke();
    }
    c.restore();
  }
  function under(v, c) {
    const w = v.w,
      K = v.K;
    v.plots().forEach(q => plot(c, q, K));
    w.cuts.forEach(q => cut(c, q, K));
    MAP.crossings(w).forEach(q => v.inb(q.x, q.y) && ford(c, q, K));
    if (v.show.borders && !v.st.realms) {
      if (!v.rm) v.setRealms(v.st);
      for (const [s, l] of [
        [K.halo, K.lw * 3.6],
        [K.edge, K.lw * 1.5],
      ]) {
        c.strokeStyle = s;
        c.lineWidth = l;
        c.globalAlpha = l > 5 ? 0.5 : 1;
        c.setLineDash(l > 5 ? [] : [11, 5, 2, 5]);
        v.edges().forEach(p => {
          pol(c, p);
          c.stroke();
        });
      }
      c.setLineDash([]);
      c.globalAlpha = 1;
    }
  }
  /* ---------- штампы: рисунки, которые Мастер ставит сам; рельеф их не двигает ---------- */
  const STAMPS = [
    ['peak', 'Гора'],
    ['hill', 'Холм'],
    ['leaf', 'Дерево'],
    ['pine', 'Ель'],
    ['palm', 'Пальма'],
    ['great', 'Великое древо'],
    ['ship', 'Корабль'],
    ['serpent', 'Морской змей'],
    ['whale', 'Кит'],
    ['whirl', 'Водоворот'],
    ['dragon', 'Дракон'],
    ['stones', 'Каменный круг'],
    ['bones', 'Кости'],
    ['crystal', 'Кристаллы'],
    ['portal', 'Портал'],
    ['mill', 'Мельница'],
    ['light', 'Маяк'],
    ['compass', 'Роза ветров'],
  ];
  function stamp(c, q, K) {
    const s = q.s || 1,
      k = q.k;
    c.save();
    c.translate(q.x, q.y);
    if (q.f) c.scale(-1, 1);
    c.strokeStyle = K.ink;
    c.lineCap = c.lineJoin = 'round';
    if (k === 'peak') mountain(c, { x: 0, y: 0, s: 40 * s, h: 0.8, r: q.r || 7 }, K);
    else if (k === 'hill') hill(c, { x: 0, y: 0, s: 17 * s, r: q.r || 7 }, K);
    else if (k === 'leaf' || k === 'pine' || k === 'palm') tree(c, { x: 0, y: 0, k: k === 'leaf' ? 0 : k === 'pine' ? 1 : 2, r: 0.6 }, K, 1.7 * s);
    else {
      c.scale(s, s);
      c.lineWidth = K.lw * 0.8;
      if (k === 'ship') ship(c, 0, 0, 1.2, { ink: K.ink, fill: K.roof, sail: K.wall, lw: K.lw * 0.95 });
      else if (k === 'serpent') serpent(c, 0, 0, 1.2, { ink: K.ink, fill: K.hill, lw: K.lw * 0.95 });
      else if (k === 'compass') compass(c, 0, 0, 46, { ink: K.ink, a: K.wall, b: K.roof, lw: 1.1 });
      else if (k === 'whale') {
        c.fillStyle = K.lit;
        c.beginPath();
        c.moveTo(-30, 0);
        c.bezierCurveTo(-30, -24, 6, -24, 16, -5);
        c.quadraticCurveTo(24, 2, 27, -10);
        c.quadraticCurveTo(20, -14, 19, -20);
        c.quadraticCurveTo(27, -19, 29, -14);
        c.quadraticCurveTo(32, -20, 40, -19);
        c.quadraticCurveTo(38, -12, 31, -9);
        c.quadraticCurveTo(30, 5, 18, 6);
        c.lineTo(-24, 6);
        c.quadraticCurveTo(-30, 6, -30, 0);
        c.fill();
        c.stroke();
        c.fillStyle = K.ink;
        c.beginPath();
        c.arc(-21, -4, 1.5, 0, TAU);
        c.fill();
        c.beginPath();
        c.moveTo(-14, -18);
        c.quadraticCurveTo(-15, -29, -23, -29);
        c.moveTo(-14, -18);
        c.quadraticCurveTo(-13, -29, -5, -30);
        c.moveTo(-28, 2);
        c.quadraticCurveTo(-18, 1, -12, -2);
        for (const [a, b] of [
          [-40, 11],
          [-12, 12],
          [16, 11],
        ]) {
          c.moveTo(a, b);
          c.quadraticCurveTo(a + 6, b - 4, a + 12, b);
          c.quadraticCurveTo(a + 18, b + 4, a + 24, b);
        }
        c.stroke();
      } else if (k === 'whirl') {
        c.lineWidth = K.lw;
        for (let a = 0; a < 3; a++) {
          c.beginPath();
          for (let t = 0; t < 60; t++) {
            const g = (a * TAU) / 3 + t * 0.14,
              r = 4 + t * 0.5;
            c.lineTo(Math.cos(g) * r, Math.sin(g) * r * 0.5);
          }
          c.stroke();
        }
      } else if (k === 'dragon') {
        const wing = (pts, f) => {
          c.fillStyle = f;
          c.beginPath();
          c.moveTo(...pts[0]);
          pts.slice(1).forEach(q => (q.length > 2 ? c.quadraticCurveTo(...q) : c.lineTo(...q)));
          c.closePath();
          c.fill();
          c.stroke();
        };
        wing(
          [
            [2, -13],
            [8, -40, 30, -50],
            [29, -38, 38, -30],
            [28, -31, 25, -21],
            [18, -24, 11, -10],
          ],
          K.roof,
        );
        c.fillStyle = K.lit;
        c.beginPath();
        c.moveTo(-41, -25);
        c.quadraticCurveTo(-34, -33, -25, -28);
        c.quadraticCurveTo(-16, -24, -13, -16);
        c.quadraticCurveTo(0, -20, 12, -9);
        c.quadraticCurveTo(22, 1, 33, -4);
        c.quadraticCurveTo(40, -8, 37, -14);
        c.lineTo(49, -16);
        c.lineTo(43, -5);
        c.quadraticCurveTo(36, 7, 22, 6);
        c.quadraticCurveTo(8, 5, 0, 3);
        c.quadraticCurveTo(-16, 2, -19, -8);
        c.quadraticCurveTo(-21, -19, -28, -20);
        c.lineTo(-40, -19);
        c.lineTo(-34, -22.5);
        c.closePath();
        c.fill();
        c.stroke();
        P(c, [
          [-27, -28],
          [-19, -36],
          [-21, -27],
        ]);
        c.stroke();
        P(c, [
          [-9, 1],
          [-12, 9],
          [-17, 10],
        ]);
        c.stroke();
        P(c, [
          [9, 4],
          [8, 11],
          [3, 12],
        ]);
        c.stroke();
        c.fillStyle = K.ink;
        c.beginPath();
        c.arc(-32, -26, 1.3, 0, TAU);
        c.fill();
        wing(
          [
            [-7, -13],
            [-8, -44, -36, -54],
            [-31, -44, -36, -33],
            [-26, -38, -21, -27],
            [-14, -33, 1, -11],
          ],
          K.roof,
        );
        P(c, [
          [-7, -13],
          [-21, -27],
        ]);
        c.stroke();
        P(c, [
          [-6, -14],
          [-36, -54],
        ]);
        c.stroke();
      } else if (k === 'great') {
        c.fillStyle = K.wall;
        c.beginPath();
        c.moveTo(-12, 4);
        c.quadraticCurveTo(-4, -4, -5, -24);
        c.lineTo(6, -24);
        c.quadraticCurveTo(5, -5, 14, 4);
        c.quadraticCurveTo(5, 0, 1, 4);
        c.quadraticCurveTo(-4, 0, -12, 4);
        c.fill();
        c.stroke();
        c.fillStyle = K.tree ? K.tree[0][0] : K.hill;
        c.beginPath();
        for (const [a, b, r] of [
          [-20, -32, 13],
          [-9, -47, 14],
          [9, -48, 14],
          [21, -33, 13],
          [0, -30, 14],
        ]) {
          c.moveTo(a + r, b);
          c.arc(a, b, r, 0, TAU);
        }
        c.stroke();
        c.fill();
        if (K.tsh) {
          c.fillStyle = K.tsh;
          c.beginPath();
          c.arc(20, -31, 12, -0.6, 2.4);
          c.arc(2, -25, 10, 0.2, 2.8);
          c.fill();
        }
      } else if (k === 'stones') {
        c.fillStyle = K.lit;
        for (const [a, b, w, h] of [
          [-15, -8, 6, 15],
          [0, -13, 6, 14],
          [14, -8, 6, 15],
          [-22, 3, 7, 18],
          [21, 3, 7, 18],
          [-7, 8, 7, 17],
          [9, 8, 7, 17],
        ]) {
          c.beginPath();
          c.moveTo(a - w / 2, b);
          c.lineTo(a - w * 0.42, b - h);
          c.lineTo(a + w * 0.36, b - h + 1.6);
          c.lineTo(a + w / 2, b);
          c.closePath();
          c.fill();
          c.stroke();
        }
      } else if (k === 'bones') {
        c.fillStyle = K.wall;
        c.beginPath();
        c.moveTo(-32, 4);
        c.bezierCurveTo(-38, -12, -18, -16, -14, -6);
        c.lineTo(-15, 4);
        c.closePath();
        c.fill();
        c.stroke();
        c.fillStyle = K.ink;
        c.beginPath();
        c.arc(-25, -5, 2.3, 0, TAU);
        c.fill();
        c.beginPath();
        c.moveTo(-14, -2);
        c.quadraticCurveTo(8, -9, 34, 3);
        for (let a = 0; a < 5; a++) {
          const X = -6 + a * 8,
            Y = -4 + a * 0.8;
          c.moveTo(X, Y);
          c.quadraticCurveTo(X - 7 + a * 0.6, Y - 14 + a * 1.6, X + 4, Y - 19 + a * 2.6);
        }
        c.stroke();
      } else if (k === 'crystal') {
        for (const [a, w, h, t] of [
          [-10, 8, 22, -0.28],
          [9, 8, 24, 0.24],
          [0, 10, 36, 0],
        ]) {
          c.save();
          c.translate(a, 4);
          c.rotate(t);
          c.fillStyle = K.lit;
          P(
            c,
            [
              [-w / 2, 0],
              [-w / 2, -h * 0.72],
              [0, -h],
              [w / 2, -h * 0.72],
              [w / 2, 0],
            ],
            1,
          );
          c.fill();
          if (K.shade) {
            c.fillStyle = K.shade;
            P(
              c,
              [
                [0, 0],
                [0, -h],
                [w / 2, -h * 0.72],
                [w / 2, 0],
              ],
              1,
            );
            c.fill();
          }
          P(
            c,
            [
              [-w / 2, 0],
              [-w / 2, -h * 0.72],
              [0, -h],
              [w / 2, -h * 0.72],
              [w / 2, 0],
            ],
            1,
          );
          c.stroke();
          P(c, [
            [0, 0],
            [0, -h],
          ]);
          c.stroke();
          c.restore();
        }
      } else if (k === 'portal') {
        c.fillStyle = K.deep;
        c.beginPath();
        c.ellipse(0, -18, 11, 19, 0, 0, TAU);
        c.fill();
        c.lineWidth = K.lw * 2;
        c.strokeStyle = K.roof;
        c.stroke();
        c.lineWidth = K.lw * 0.7;
        c.strokeStyle = K.ink;
        c.beginPath();
        c.ellipse(0, -18, 14, 22.5, 0, 0, TAU);
        c.stroke();
        c.strokeStyle = K.wall;
        c.beginPath();
        for (let t = 0; t < 34; t++) {
          const r = t / 34;
          c.lineTo(Math.cos(t * 0.42) * 8 * r, -18 + Math.sin(t * 0.42) * 15 * r);
        }
        c.stroke();
      } else if (k === 'mill') {
        towerG(c, -6, 4, 12, 20, K, 1);
        c.lineWidth = K.lw * 0.8;
        for (let a = 0; a < 4; a++) {
          c.save();
          c.translate(0, -17);
          c.rotate((a * TAU) / 4 + 0.5);
          P(c, [
            [0, 0],
            [0, -19],
          ]);
          c.stroke();
          c.fillStyle = K.wall;
          c.beginPath();
          c.rect(0, -19, 5.4, 13);
          c.fill();
          c.stroke();
          c.restore();
        }
      } else if (k === 'light') {
        c.fillStyle = K.wall;
        P(
          c,
          [
            [-7, 5],
            [-4, -24],
            [4, -24],
            [7, 5],
          ],
          1,
        );
        c.fill();
        c.stroke();
        c.fillStyle = K.roof;
        P(
          c,
          [
            [-5.8, -6],
            [-5, -14],
            [5, -14],
            [5.8, -6],
          ],
          1,
        );
        c.fill();
        c.stroke();
        c.fillStyle = K.flag || K.roof;
        c.beginPath();
        c.rect(-4, -31, 8, 7);
        c.fill();
        c.stroke();
        c.fillStyle = K.roof;
        P(
          c,
          [
            [-6, -31],
            [0, -38],
            [6, -31],
          ],
          1,
        );
        c.fill();
        c.stroke();
        P(c, [
          [-9, -28],
          [-20, -32],
        ]);
        c.stroke();
        P(c, [
          [9, -28],
          [20, -32],
        ]);
        c.stroke();
      }
    }
    c.restore();
  }
  /* ---------- названия рек вдоль русла и стран внутри границ ---------- */
  function along(c, r, o) {
    const s = o.up ? r.t.toUpperCase() : r.t,
      ch = [...s];
    c.font = o.font;
    const W = ch.map(q => c.measureText(q).width + 1.6),
      need = W.reduce((a, b) => a + b, 0),
      p = evenly(r.p, 5);
    if (p.length * 5 < need + 30) return;
    let at = 0,
      bs = 1e9;
    const n = Math.ceil(need / 5);
    for (let i = 3; i < p.length - n - 2; i += 2) {
      let bend = 0;
      for (let k = i + 6; k < i + n; k += 6) {
        const a = Math.atan2(p[k][1] - p[k - 3][1], p[k][0] - p[k - 3][0]),
          b = Math.atan2(p[Math.min(p.length - 1, k + 3)][1] - p[k][1], p[Math.min(p.length - 1, k + 3)][0] - p[k][0]);
        bend += Math.abs(Math.atan2(Math.sin(b - a), Math.cos(b - a)));
      }
      bend += (Math.abs(i + n / 2 - p.length * 0.58) / p.length) * 1.4;
      if (bend < bs) {
        bs = bend;
        at = i;
      }
    }
    let L = p.slice(at, at + n + 2);
    if (L[L.length - 1][0] < L[0][0]) L = L.reverse();
    L = L.map((q, i) => {
      let x = 0,
        y = 0,
        m = 0;
      for (let k = -4; k <= 4; k++) {
        const z = L[clamp(i + k, 0, L.length - 1)];
        x += z[0];
        y += z[1];
        m++;
      }
      return [x / m, y / m];
    });
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    for (const pass of [0, 1]) {
      let d = 0;
      ch.forEach((q, i) => {
        const m = (d + W[i] / 2) / 5;
        d += W[i];
        const k = Math.min(L.length - 2, m | 0),
          f = m - k,
          X = mix(L[k][0], L[k + 1][0], f),
          Y = mix(L[k][1], L[k + 1][1], f),
          a0 = L[Math.max(0, k - 2)],
          b0 = L[Math.min(L.length - 1, k + 3)],
          a = Math.atan2(b0[1] - a0[1], b0[0] - a0[0]);
        c.save();
        c.translate(X, Y);
        c.rotate(a);
        if (pass) {
          c.fillStyle = o.fill;
          c.fillText(q, 0, -11);
        } else {
          c.strokeStyle = o.halo;
          c.lineWidth = 4;
          c.strokeText(q, 0, -11);
        }
        c.restore();
      });
    }
  }
  function landNames(v, c, o, box) {
    // имя страны встаёт туда, где для него больше всего её земли
    const w = v.w,
      r = v.rm;
    if (!r || !v.show.labels) return;
    r.lands.forEach((l, k) => {
      if (!l.t) return;
      let n = 0,
        sx = 0,
        sy = 0;
      for (let i = 0; i < N; i += 3)
        if (r.own[i] === k && w.H[i] - w.sea > 0.02) {
          n++;
          sx += (i % GW) * CELL;
          sy += ((i / GW) | 0) * CELL;
        }
      if (n < 120) return;
      sx /= n;
      sy /= n;
      const t = l.t.toUpperCase(),
        len = clamp(Math.sqrt(n) * 5.6, Math.min(210, 14 * t.length + 40), 420);
      let best = null,
        bs = -1e9;
      for (let y = 70; y < MH - 60; y += 14)
        for (let x = 60 + len / 2; x < MW - 60 - len / 2; x += 18) {
          let q = 0;
          for (let m = 0; m <= 8; m++)
            for (const d of [-15, 15]) {
              const X = x + (m / 8 - 0.5) * len,
                Y = y + d;
              q += w.h(X, Y) > 0.02 && r.own[((Y / CELL) | 0) * GW + ((X / CELL) | 0)] === k ? 1 : -1.6;
            }
          for (const e of box) {
            const ox = Math.min(x + len / 2, e[2]) - Math.max(x - len / 2, e[0]),
              oy = Math.min(y + 17, e[3]) - Math.max(y - 17, e[1]);
            if (ox > 0 && oy > 0) q -= 3 + ox / 20;
          }
          q -= Math.hypot(x - sx, y - sy) / 160;
          if (q > bs) {
            bs = q;
            best = [x, y];
          }
        }
      if (!best) return;
      v.landAt.push([Math.round(best[0]), Math.round(best[1]), Math.round(len)]);
      arc(c, { t, x: best[0], y: best[1], len, bend: 10 }, o);
    });
  }

  window.MAPS = {
    View,
    STYLES,
    STAMPS,
    SEASONS,
    picture,
    fonts,
    stamp,
    place,
    gridSizes,
    gridMiles: miles,
    tools: {
      TAU,
      H,
      P,
      pol,
      river,
      road,
      mountain,
      hill,
      tree,
      tuft,
      place,
      text,
      arc,
      labels,
      landNames,
      spots,
      compass,
      scale,
      serpent,
      ship,
      ribbon,
      frame,
      ordered,
      under,
      ford,
      mixc,
      mixw,
      mul,
      lut,
    },
  };
})();
