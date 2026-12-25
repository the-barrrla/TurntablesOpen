/* План места: подземелье, пещера, дом, корабль, замок. Данные и геометрия, без холста и без страницы.
   Строят его gen.js и соседи, рисует draw.js, правит editor.js, а сервер (turntables/plan_map.py) делает из него поле боя.

   План — обычный объект, все размеры в клетках поля (1 клетка = 5 футов):
     kind, theme, look, seed, o  — что это, чем обставлено, каким видом нарисовано, из какого числа и с какими настройками построено
     floors: [{
       name, W, H, base           — название этажа, размер, что вокруг: rock (камень), ground (земля), water (вода)
       areas: [{i, k, s, n, t, r, l}] — куски пола: номер, вид (room | way | cave), форма s, название, чем занята (TYPES), r — неровный край, l — свет
       cut:   [x, y, …]           — клетки, которые засыпали обратно
       walls: [[x1, y1, x2, y2, вид]]  — стены внутри (у дома — все): wall | low | window | grate
       doors: [{i, x, y, a, w, k}]     — двери: середина, поворот (0 — в горизонтальной стене), ширина, вид door | lock | secret | arch | grate | window
       things: [{k, x, y, a, s}]  — обстановка             lights: [{i, x, y, r, c}] — свет: радиус в клетках и цвет
       zones: {water, deep, rough, pit: [x, y, …]}         — клетки воды, глубины, завалов и провалов
       stairs: [{i, x, y, w, h, to, d}] — лестницы: угол, размер, на какой этаж, d — вниз или вверх
       spots: [{i, k, x, y, a, v}]  — что ждёт героев: foe, boss, trap, cache (номер комнаты a, сила v)
       ground, land, turf, roads, solid, light — открытая местность, см. land.js; кусок пола с k: 'patch' — просто покрытие, не комната
       roofs, pave, yards, yard, thin — дом среди улиц, см. house.js; hull, sea, low, ropes — корабль, см. ship.js
     }]
   Форма: {t: 'rect', x, y, w, h} | {t: 'round', x, y, r} | {t: 'poly', p} | {t: 'cells', c: [x, y, …]}. */
(() => {
  'use strict';
  const P = (window.PLAN = {}), Q = 16;                    // Q — точек маски на клетку
  P.Q = Q; P.FT = 5;

  /* ---------- случай ---------- */
  P.rand = seed => { let a = seed >>> 0 || 1; const f = () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; f.int = (x, y) => x + Math.floor(f() * (y - x + 1)); f.pick = L => L[Math.min(L.length - 1, (f() * L.length) | 0)]; f.mix = L => { L = L.slice(); for (let i = L.length - 1; i > 0; i--) { const j = (f() * (i + 1)) | 0; [L[i], L[j]] = [L[j], L[i]]; } return L; }; return f; };
  P.clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  P.noise = seed => { const h = (x, y) => { let n = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263) ^ Math.imul(seed | 0, 1274126177); n = Math.imul(n ^ (n >>> 13), 1274126177); return ((n ^ (n >>> 16)) >>> 0) / 4294967296; }, s = t => t * t * (3 - 2 * t); return (x, y) => { const X = Math.floor(x), Y = Math.floor(y), u = s(x - X), v = s(y - Y); return (h(X, Y) * (1 - u) + h(X + 1, Y) * u) * (1 - v) + (h(X, Y + 1) * (1 - u) + h(X + 1, Y + 1) * u) * v; }; };

  /* ---------- формы ---------- */
  const inPoly = (p, x, y) => { let on = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const a = p[i], b = p[j]; if (a[1] > y !== b[1] > y && x < ((b[0] - a[0]) * (y - a[1])) / (b[1] - a[1]) + a[0]) on = !on; } return on; };
  P.inPoly = inPoly;
  P.box = s => {
    if (s.t === 'rect') return [s.x, s.y, s.x + s.w, s.y + s.h];
    if (s.t === 'round') return [s.x - s.r, s.y - s.r, s.x + s.r, s.y + s.r];
    let a = 1e9, b = 1e9, c = -1e9, d = -1e9; const put = (x, y) => { a = Math.min(a, x); b = Math.min(b, y); c = Math.max(c, x); d = Math.max(d, y); };
    if (s.t === 'poly') s.p.forEach(q => put(q[0], q[1])); else for (let i = 0; i < s.c.length; i += 2) { put(s.c[i], s.c[i + 1]); put(s.c[i] + 1, s.c[i + 1] + 1); }
    return a > c ? [0, 0, 0, 0] : [a, b, c, d];
  };
  P.has = (s, x, y) => {
    if (s.t === 'rect') return x >= s.x && y >= s.y && x < s.x + s.w && y < s.y + s.h;
    if (s.t === 'round') return Math.hypot(x - s.x, y - s.y) < s.r;
    if (s.t === 'poly') return inPoly(s.p, x, y);
    const X = Math.floor(x), Y = Math.floor(y); for (let i = 0; i < s.c.length; i += 2) if (s.c[i] === X && s.c[i + 1] === Y) return true; return false;
  };
  P.move = (s, dx, dy) => { if (s.t === 'poly') s.p = s.p.map(q => [q[0] + dx, q[1] + dy]); else if (s.t === 'cells') s.c = s.c.map((v, i) => v + (i % 2 ? dy : dx)); else { s.x += dx; s.y += dy; } return s; };
  P.mid = s => { const b = P.box(s); if (s.t !== 'cells' && s.t !== 'poly') return [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]; const c = P.cells(s); if (!c.length) return [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]; let x = 0, y = 0; c.forEach(q => { x += q[0] + 0.5; y += q[1] + 0.5; }); x /= c.length; y /= c.length; const n = c.reduce((m, q) => { const d = Math.hypot(q[0] + 0.5 - x, q[1] + 0.5 - y); return d < m[0] ? [d, q] : m; }, [1e9, c[0]])[1]; return [n[0] + 0.5, n[1] + 0.5]; };
  /* клетки, у которых середина внутри */
  P.cells = s => { const out = []; if (s.t === 'cells') { for (let i = 0; i < s.c.length; i += 2) out.push([s.c[i], s.c[i + 1]]); return out; } const b = P.box(s); for (let y = Math.floor(b[1]); y < Math.ceil(b[3]); y++) for (let x = Math.floor(b[0]); x < Math.ceil(b[2]); x++) if (P.has(s, x + 0.5, y + 0.5)) out.push([x, y]); return out; };
  P.flat = L => L.flatMap(q => [q[0], q[1]]);
  P.pairs = c => { const out = []; for (let i = 0; i < c.length; i += 2) out.push([c[i], c[i + 1]]); return out; };

  /* ---------- этаж ---------- */
  P.floor = (o = {}) => Object.assign({ name: '', W: 58, H: 36, base: 'rock', areas: [], cut: [], walls: [], doors: [], things: [], lights: [], zones: {}, stairs: [], spots: [] }, o);
  P.next = f => (f.top = 1 + ['areas', 'doors', 'lights', 'stairs', 'spots', 'roads'].reduce((n, k) => (f[k] || []).reduce((m, q) => Math.max(m, q.i || 0), n), f.top || 0));          // номер не повторяется, даже если вещь убрали
  /* сетка пола: номер куска в каждой клетке, -1 — камень */
  P.grid = f => {
    const g = new Int32Array(f.W * f.H).fill(-1); f.areas.forEach((a, i) => { for (const [x, y] of P.cells(a.s)) if (x >= 0 && y >= 0 && x < f.W && y < f.H && (g[y * f.W + x] < 0 || (a.k !== 'way' && a.k !== 'patch'))) g[y * f.W + x] = i; });
    for (let i = 0; i < f.cut.length; i += 2) if (f.cut[i] >= 0 && f.cut[i] < f.W && f.cut[i + 1] >= 0 && f.cut[i + 1] < f.H) g[f.cut[i + 1] * f.W + f.cut[i]] = -1;
    return g;
  };

  /* ---------- маска пола и её край ---------- */
  function blur(m, W, H, r) { const t = new Float32Array(m.length), n = 2 * r + 1; for (let k = 0; k < 2; k++) { for (let y = 0; y < H; y++) { let s = 0; const o = y * W; for (let x = -r; x <= r; x++) s += m[o + P.clamp(x, 0, W - 1)]; for (let x = 0; x < W; x++) { t[o + x] = s / n; s += m[o + Math.min(W - 1, x + r + 1)] - m[o + Math.max(0, x - r)]; } } for (let x = 0; x < W; x++) { let s = 0; for (let y = -r; y <= r; y++) s += t[P.clamp(y, 0, H - 1) * W + x]; for (let y = 0; y < H; y++) { m[y * W + x] = s / n; s += t[Math.min(H - 1, y + r + 1) * W + x] - t[Math.max(0, y - r) * W + x]; } } } return m; }
  P.mask = f => {
    const W = f.W * Q, H = f.H * Q, m = new Uint8Array(W * H), some = f.areas.some(a => a.r), rough = some ? new Float32Array(W * H) : null, all = some ? new Float32Array(W * H) : null;
    const fill = (dst, s, v) => {
      if (s.t === 'cells') { for (let i = 0; i < s.c.length; i += 2) { const X = s.c[i], Y = s.c[i + 1]; if (X < 0 || Y < 0 || X >= f.W || Y >= f.H) continue; for (let y = Y * Q; y < (Y + 1) * Q; y++) dst.fill(v, y * W + X * Q, y * W + (X + 1) * Q); } return; }
      const b = P.box(s), x0 = P.clamp(Math.floor(b[0] * Q), 0, W), x1 = P.clamp(Math.ceil(b[2] * Q), 0, W), y0 = P.clamp(Math.floor(b[1] * Q), 0, H), y1 = P.clamp(Math.ceil(b[3] * Q), 0, H);
      for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) if (P.has(s, (x + 0.5) / Q, (y + 0.5) / Q)) dst[y * W + x] = v;
    };
    if (rough) {
      /* неровный край — только там, где рядом сам неровный кусок; стык с ровной комнатой остаётся сплошным */
      f.areas.forEach(a => { fill(all, a.s, 1); if (a.r) fill(rough, a.s, 1); }); const br = Math.round(Q * 0.42); blur(rough, W, H, br); blur(all, W, H, br); const n = P.noise(f.seed || 7), n2 = P.noise((f.seed || 7) + 31);
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const v = all[y * W + x]; if (rough[y * W + x] > 0.05 && v + (n(x / Q / 0.9, y / Q / 0.9) - 0.5) * 0.34 + (n2(x / Q / 0.35, y / Q / 0.35) - 0.5) * 0.14 > 0.42) m[y * W + x] = 1; }
    }
    f.areas.forEach(a => { if (!a.r) fill(m, a.s, 1); });
    if (f.cut.length) fill(m, { t: 'cells', c: f.cut }, 0);
    return { m, W, H };
  };
  /* ближайшая к отрезку точка: расстояние */
  P.seg = (x, y, ax, ay, bx, by) => { const ux = bx - ax, uy = by - ay, t = P.clamp(((x - ax) * ux + (y - ay) * uy) / (ux * ux + uy * uy || 1), 0, 1); return [Math.hypot(x - ax - ux * t, y - ay - uy * t), t]; };
  function slim(p, e) {                      // лишние точки ломаной — прочь (Дуглас — Пекер)
    if (p.length < 3) return p; const keep = new Uint8Array(p.length); keep[0] = keep[p.length - 1] = 1; const st = [[0, p.length - 1]];
    while (st.length) { const [a, b] = st.pop(); let d = e, k = -1; for (let i = a + 1; i < b; i++) { const q = P.seg(p[i][0], p[i][1], p[a][0], p[a][1], p[b][0], p[b][1])[0]; if (q > d) { d = q; k = i; } } if (k > 0) { keep[k] = 1; st.push([a, k], [k, b]); } }
    return p.filter((_, i) => keep[i]);
  }
  P.slim = slim;
  /* край маски: замкнутые ломаные в клетках, пол слева */
  P.trace = ({ m, W, H }, e = 0.8) => {
    const at = (x, y) => (x < 0 || y < 0 || x >= W || y >= H ? 0 : m[y * W + x]), E = new Map(), key = (x, y) => y * (W + 1) + x, add = (x, y, X, Y) => { const k = key(x, y); E.has(k) ? E.get(k).push([X, Y]) : E.set(k, [[X, Y]]); }, out = [];
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (m[y * W + x]) { if (!at(x, y - 1)) add(x, y, x + 1, y); if (!at(x + 1, y)) add(x + 1, y, x + 1, y + 1); if (!at(x, y + 1)) add(x + 1, y + 1, x, y + 1); if (!at(x - 1, y)) add(x, y + 1, x, y); }
    for (const [k0] of E) {
      while (E.get(k0)?.length) {
        const p = []; let x = k0 % (W + 1), y = (k0 / (W + 1)) | 0, px = 0, py = 0;
        for (;;) { const L = E.get(key(x, y)); if (!L || !L.length) break; let j = 0; if (L.length > 1) j = L.findIndex(([X, Y]) => (px * (Y - y) - py * (X - x)) > 0); const [X, Y] = L.splice(Math.max(0, j), 1)[0]; const dx = X - x, dy = Y - y; if (dx !== px || dy !== py) p.push([x, y]); px = dx; py = dy; x = X; y = Y; }
        if (p.length < 3) continue;
        /* начать с самой дальней от середины точки: угол, а не случайное место ровного края */
        let cx = 0, cy = 0; p.forEach(q => { cx += q[0]; cy += q[1]; }); cx /= p.length; cy /= p.length; let s = 0, d = -1; p.forEach((q, i) => { const v = Math.hypot(q[0] - cx, q[1] - cy); if (v > d) { d = v; s = i; } });
        const r = p.slice(s).concat(p.slice(0, s)); r.push(r[0]); const t = slim(r, e); t.pop(); if (t.length > 2) out.push(t.map(q => [q[0] / Q, q[1] / Q]));
      }
    }
    return out;
  };
  const memo = new WeakMap();
  P.stale = f => memo.delete(f);
  /* край пола; считается один раз, после правки — P.stale(этаж) */
  P.edge = f => { let v = memo.get(f); if (!v) { const m = P.mask(f); v = { mask: m, fine: P.trace(m, 0.6) }; memo.set(f, v); } return v; };

  /* ---------- стены поля: край пола и внутренние стены, из которых вырезаны двери ---------- */
  P.ends = d => { const c = Math.cos(d.a || 0) * (d.w || 1) / 2, s = Math.sin(d.a || 0) * (d.w || 1) / 2; return [d.x - c, d.y - s, d.x + c, d.y + s]; };
  function minus(s, doors) {                 // отрезок без проёмов
    let L = [[0, 1]]; const [ax, ay, bx, by] = s, len = Math.hypot(bx - ax, by - ay); if (len < 0.05) return [];
    for (const d of doors) { const e = P.ends(d), a = P.seg(e[0], e[1], ax, ay, bx, by), b = P.seg(e[2], e[3], ax, ay, bx, by), m = P.seg(d.x, d.y, ax, ay, bx, by); if (m[0] > 0.2 || Math.abs((e[2] - e[0]) * (bx - ax) + (e[3] - e[1]) * (by - ay)) < 0.9 * (d.w || 1) * len) continue; const u = Math.min(a[1], b[1]), v = Math.max(a[1], b[1]); L = L.flatMap(([p, q]) => (v <= p || u >= q ? [[p, q]] : [[p, u], [v, q]].filter(z => z[1] - z[0] > 0.02 / len))); }
    return L.map(([p, q]) => [ax + (bx - ax) * p, ay + (by - ay) * p, ax + (bx - ax) * q, ay + (by - ay) * q]);
  }
  P.minus = minus;
  P.walls = f => {
    const out = [], real = f.doors.filter(d => d.k !== 'arch');
    if (f.base === 'rock' || f.rim) { const e = f.areas.some(a => a.r) ? 1.7 : 0.9; for (const p of P.trace(P.edge(f).mask, e)) p.forEach((q, i) => { const r = p[(i + 1) % p.length]; for (const s of minus([q[0], q[1], r[0], r[1]], real)) out.push([...s, f.rim || 'wall']); }); }
    for (const w of f.walls) for (const s of minus(w, f.doors)) out.push([...s, w[4] || 'wall']);
    for (const d of f.doors) if (d.k === 'window') out.push([...P.ends(d), 'window']);
    if (f.solid) out.push(...P.cliffWalls(f)); if (f.roofs) out.push(...P.roofWalls(f));
    return out;
  };

  /* ---------- куски тумана: комната целиком, ход — по прямым отрезкам, пещера — по гротам ---------- */
  P.fogs = f => {
    const g = P.grid(f), W = f.W, H = f.H, out = [], at = (x, y) => (x < 0 || y < 0 || x >= W || y >= H ? -1 : g[y * W + x]);
    let no = 0; const free = f.areas.map(() => []); for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (at(x, y) >= 0) free[at(x, y)].push([x, y]);
    const wide = c => { const s = new Set(); for (const [x, y] of c) for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) if ((i || j) && at(x + i, y + j) < 0) s.add((y + j) * 1000 + x + i + 1); c.forEach(([x, y]) => s.add(y * 1000 + x + 1)); return [...s].map(k => [(k % 1000) - 1, Math.floor(k / 1000)]); };
    f.areas.forEach((a, i) => {
      const c = free[i], name = a.k === 'room' ? `${++no}. ${a.n || 'Комната'}` : a.n || 'Ход'; if (!c.length || a.k === 'patch') return;
      if (a.k === 'room' && !a.r && a.s.t !== 'cells') { const e = f.thin ? 0.17 : 0.34, s = a.s; out.push({ a: a.i, n: name, s: s.t === 'rect' ? { t: 'rect', x: s.x - e, y: s.y - e, w: s.w + 2 * e, h: s.h + 2 * e } : s.t === 'round' ? { t: 'round', x: s.x, y: s.y, r: s.r + e } : { t: 'poly', p: s.p }, c }); return; }
      if (a.k === 'way' && !a.r && a.s.t === 'poly') { out.push({ a: a.i, n: name, s: { t: 'cells', c: P.flat(wide(c)) }, c }); return; }          // отрезок канала — уже готовый кусок
      if (a.k === 'way' && !a.r) {           // ход: прямые отрезки между поворотами и развилками
        const own = new Set(c.map(q => q[1] * W + q[0])), on = (x, y) => own.has(y * W + x), used = new Set(), runs = [];
        const line = (x, y, dx, dy) => { const L = []; while (on(x, y)) { L.push([x, y]); x += dx; y += dy; } return L; };
        const all = []; for (const [x, y] of c) { if (!on(x - 1, y)) all.push(line(x, y, 1, 0)); if (!on(x, y - 1)) all.push(line(x, y, 0, 1)); }
        all.sort((p, q) => q.length - p.length).forEach(L => { const n = L.filter(q => !used.has(q[1] * W + q[0])); if (!n.length) return; n.forEach(q => used.add(q[1] * W + q[0])); runs.push(L.length === n.length ? L : L.filter(q => n.includes(q) || n.some(z => Math.abs(z[0] - q[0]) + Math.abs(z[1] - q[1]) === 1))); });
        runs.forEach(L => out.push({ a: a.i, n: name, s: { t: 'cells', c: P.flat(wide(L)) }, c: L })); return;
      }
      /* неровный пол: делим на гроты по 50 клеток */
      const N = a.k === 'room' && !a.r ? 1 : Math.max(1, Math.round(c.length / 52)), own = new Map(c.map((q, k) => [q[1] * W + q[0], k])), who = new Int32Array(c.length).fill(-1), R = P.rand((f.seed || 1) * 7 + i), seeds = [c[(R() * c.length) | 0]];
      while (seeds.length < N) { let best = null, d = -1; for (const q of c) { const v = Math.min(...seeds.map(s => Math.hypot(s[0] - q[0], s[1] - q[1]))); if (v > d) { d = v; best = q; } } seeds.push(best); }
      const que = seeds.map((s, k) => { who[own.get(s[1] * W + s[0])] = k; return s; }); for (let h = 0; h < que.length; h++) { const [x, y] = que[h], k = who[own.get(y * W + x)]; for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const j = own.get((y + dy) * W + x + dx); if (j !== undefined && who[j] < 0) { who[j] = k; que.push([x + dx, y + dy]); } } }
      c.forEach((q, k) => { if (who[k] < 0) who[k] = seeds.reduce((m, s, j) => { const v = Math.hypot(s[0] - q[0], s[1] - q[1]); return v < m[0] ? [v, j] : m; }, [1e9, 0])[1]; });
      seeds.forEach((_, k) => { const L = c.filter((_, j) => who[j] === k); if (L.length) out.push({ a: a.i, n: N > 1 ? `${name}, часть ${k + 1}` : name, s: { t: 'cells', c: P.flat(wide(L)) }, c: L }); });
    });
    if (f.yard) out.unshift({ a: 0, n: 'Снаружи', s: { t: 'poly', p: P.outside(f) }, c: [], open: 1 });
    return out;
  };
  /* всё вокруг дома одной фигурой: край карты, щель к дому, обход дома в обратную сторону */
  P.outside = f => {
    const p = [[-1, -1], [f.W + 1, -1], [f.W + 1, f.H + 1], [-1, f.H + 1]], way = q => q.reduce((s, a, i) => { const b = q[(i + 1) % q.length]; return s + a[0] * b[1] - b[0] * a[1]; }, 0), out = p.slice(); out.push(p[0]);
    for (let L of P.trace(P.mask({ W: f.W, H: f.H, seed: 1, areas: f.areas.filter(a => a.k === 'room'), cut: [] }), 0.9)) { if (way(L) > 0) L = L.slice().reverse(); const k = L.reduce((m, q, i) => (q[0] + q[1] < L[m][0] + L[m][1] ? i : m), 0); L = L.slice(k).concat(L.slice(0, k)); out.push(...L, L[0], p[0]); }
    return out.map(q => q.map(v => Math.round(v * 100) / 100));
  };

  /* куда можно дойти от клетки, если открыть все двери: настоящие стены поля, а не только пол. pass(k) — своя помеха */
  P.reach = (f, x0, y0, pass = () => true) => {
    const W = f.W, H = f.H, g = P.grid(f), open = f.base !== 'rock', B = new Map(), o = (ax, ay, bx, by, x, y) => (bx - ax) * (y - ay) - (by - ay) * (x - ax);
    for (const w0 of P.walls(f)) if (w0[4] !== 'low') for (let w = w0.map((v, i) => (i < 4 ? Math.round(v * 100) / 100 : v)), y = Math.floor(Math.min(w[1], w[3]) - 0.6); y <= Math.max(w[1], w[3]) + 0.6; y++) for (let x = Math.floor(Math.min(w[0], w[2]) - 0.6); x <= Math.max(w[0], w[2]) + 0.6; x++) { const k = y * W + x; (B.get(k) || B.set(k, []).get(k)).push(w); }
    const shut = (x, y, X, Y) => (B.get(y * W + x) || []).some(w => { const a = x + 0.5, b = y + 0.5, c = X + 0.5, d = Y + 0.5; return o(a, b, c, d, w[0], w[1]) * o(a, b, c, d, w[2], w[3]) < 1e-9 && o(w[0], w[1], w[2], w[3], a, b) * o(w[0], w[1], w[2], w[3], c, d) < 1e-9; });
    const seen = new Uint8Array(W * H), q = [[x0, y0]]; seen[y0 * W + x0] = 1; for (let i = 0; i < q.length; i++) { const [x, y] = q[i]; for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const X = x + dx, Y = y + dy, k = Y * W + X; if (X < 0 || Y < 0 || X >= W || Y >= H || seen[k] || (!open && g[k] < 0) || !pass(k) || shut(x, y, X, Y)) continue; seen[k] = 1; q.push([X, Y]); } }
    return seen;
  };

  /* ---------- этаж → поле боя: всё, что серверу нужно, чтобы поставить стены, свет, комнаты и обитателей ---------- */
  const BULKY = new Set(['pillar', 'coffin', 'crate', 'barrel', 'table', 'shelf', 'altar', 'throne', 'pool', 'well', 'cage', 'rack', 'chest', 'bed', 'counter', 'stove', 'statue', 'cart', 'mast', 'wheel', 'tree', 'rock', 'tomb', 'forge', 'vat', 'bench', 'loom', 'desk', 'cannon', 'boat', 'wagon', 'tent', 'fire', 'hearth', 'piano', 'organ', 'manger', 'idol', 'nest', 'crystal', 'winch', 'bunk', 'hay', 'log', 'stump', 'cactus', 'ribs', 'sign', 'lantern', 'spikes', 'scarecrow', 'net', 'wardrobe', 'tub', 'keg', 'millstone', 'sofa', 'lectern', 'plant', 'ballista', 'hammock', 'anchor', 'bollard', 'coil']);
  P.BULKY = BULKY;
  P.field = (f, plan) => {
    const g = P.grid(f), W = f.W, busy = new Set(), r2 = v => Math.round(v * 100) / 100, open = f.base !== 'rock';
    f.things.forEach(q => { if (BULKY.has(q.k)) { const R = q.k === 'pool' ? q.s : 0.45; for (let y = Math.floor(q.y - R); y <= Math.floor(q.y + R); y++) for (let x = Math.floor(q.x - R); x <= Math.floor(q.x + R); x++) busy.add(y * W + x); } });
    f.stairs.forEach(q => { for (let y = 0; y < q.h; y++) for (let x = 0; x < q.w; x++) busy.add((q.y + y) * W + q.x + x); });
    const fogs = open && !f.areas.length ? [] : P.fogs(f), free = c => c.filter(([x, y]) => !busy.has(y * W + x));
    const byArea = {}; fogs.forEach(q => { const c = free(q.c); (byArea[q.a] = byArea[q.a] || []).push(...(c.length ? c : q.c)); });
    const over = new Set(), solid = new Set(), hole = new Set(), key = (x, y) => y * W + x; for (const q of f.things) if (q.k === 'bridge') { const c = Math.cos(q.a || 0), s = Math.sin(q.a || 0), w = (q.w || 2) / 2, l = (q.l || 4) / 2; for (let y = Math.floor(q.y - l - w); y <= q.y + l + w; y++) for (let x = Math.floor(q.x - l - w); x <= q.x + l + w; x++) { const u = x + 0.5 - q.x, v = y + 0.5 - q.y; if (Math.abs(u * c + v * s) < l && Math.abs(v * c - u * s) < w + 0.25) over.add(key(x, y)); } }
    P.pairs(f.solid || []).forEach(q => solid.add(key(...q))); for (const k of ['pit', 'deep', 'water']) P.pairs(f.zones[k] || []).forEach(q => { if (!over.has(key(...q))) hole.add(key(...q)); });
    /* под открытым небом комнат нет: место врагам — вокруг знака, где можно стоять */
    const around = s => { const L = []; for (let y = Math.floor(s.y) - 4; y <= s.y + 4; y++) for (let x = Math.floor(s.x) - 4; x <= s.x + 4; x++) if (x >= 0 && y >= 0 && x < W && y < f.H && Math.hypot(x + 0.5 - s.x, y + 0.5 - s.y) < 4.2 && !busy.has(key(x, y)) && !solid.has(key(x, y)) && !hole.has(key(x, y))) L.push([x, y]); return L; };
    const zones = {}; for (const k in f.zones) { const c = f.zones[k], s = []; for (let i = 0; i < c.length; i += 2) if (c[i] >= 0 && c[i + 1] >= 0 && c[i] < W && c[i + 1] < f.H && (open || g[c[i + 1] * W + c[i]] >= 0) && !over.has(c[i + 1] * W + c[i])) s.push([c[i], c[i + 1]]); if (s.length) zones[k] = s; }
    const room = i => f.areas.find(a => a.i === i);
    return {
      name: f.name, W: f.W, H: f.H, walls: P.walls(f).map(w => [r2(w[0]), r2(w[1]), r2(w[2]), r2(w[3]), w[4]]),
      doors: f.doors.filter(d => d.k !== 'arch' && d.k !== 'window').map(d => ({ i: d.i, s: P.ends(d).map(r2), k: d.k })),
      lights: f.lights.map(q => ({ i: q.i, x: r2(q.x), y: r2(q.y), r: q.r, c: q.c || '' })),
      rooms: fogs.map((q, k) => ({ k: `${q.a}.${k}`, n: q.n, s: q.s, ...(q.open ? { open: 1 } : {}) })), zones,
      light: f.light || '', start: f.start || [], stairs: f.stairs.map(q => ({ i: q.i, c: P.cells({ t: 'rect', x: q.x, y: q.y, w: q.w, h: q.h }), to: q.to })),
      spots: f.spots.map(s => { const a = room(s.a); return { i: s.i, k: s.k, x: r2(s.x), y: r2(s.y), v: s.v || 0, n: a ? a.n : '', t: a ? a.t : '', c: s.k === 'trap' ? s.c || [[Math.floor(s.x), Math.floor(s.y)]] : s.k === 'cache' ? [] : (byArea[s.a] || (open ? around(s) : [])).map(q => [q, Math.hypot(q[0] + 0.5 - s.x, q[1] + 0.5 - s.y)]).sort((p, q) => p[1] - q[1]).slice(0, 40).map(q => q[0]) }; }),
      roam: f.areas.filter(a => a.k !== 'room' && a.k !== 'patch').flatMap(a => (byArea[a.i] || []).filter((_, k) => !(k % 5))).slice(0, 60),
    };
  };

  /* ---------- файл ---------- */
  P.open = d => { if (!d || !Array.isArray(d.floors) || !d.floors.length || !d.floors.every(f => f && f.W > 3 && f.H > 3 && f.W <= 140 && f.H <= 140 && Array.isArray(f.areas))) throw new Error('не план'); d.floors = d.floors.map(f => P.floor(f)); return d; };
})();
