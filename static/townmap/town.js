/* Город и деревня: данные, геометрия и правки. Без холста и без страницы: рисует draw.js, строит gen.js, правит editor.js.

   Поселение — обычный объект (его и хранит сервер, turntables/town_map.py), размеры в шагах: 1 шаг = FT футов.
     W, H            — размер карты (всегда 8 : 5)
     size, seed, o   — с чего построено: размер, число и настройки генератора
     ground: [poly]  — мощёная земля города: улицы — это то, что осталось между кварталами
     blocks: [{p, k, d}]  — кварталы: контур, вид (WARDS), номер района
     wards:  [{id, t, x, y}]  — районы: название и где его писать
     water:  [{k: river|lake|sea, p, w}]     roads: [{k: main|road|lane|path, p, w, t}]
     walls:  [{k: stone|wood, p, loop, w}]   — ворота и башни не хранятся: ворота там, где стену пересекает дорога
     b:      [{i, p, k, x}]  — здания: номер, контур, вид (KINDS), x — пристройки (ещё контуры)
     fields: [{p, a, k}]  trees: [x, y, r, …]  props: [{k, x, y, a, s}]  names: [{t, x, y, a, s, k}]
   Мосты тоже не хранятся: мост там, где дорога пересекает реку. */
(() => {
  'use strict';
  const T = (window.TOWN = {});
  T.FT = 3;
  T.KINDS = {                                // вид здания: название, значок сайта
    house: ['Жилой дом', 'u-home'], tavern: ['Таверна', 'u-food'], inn: ['Постоялый двор', 'u-rest-long'], shop: ['Лавка', 'u-coins'], smith: ['Кузница', 'u-flame'],
    craft: ['Мастерская', 'u-wrench'], temple: ['Храм', 'u-magic'], hall: ['Ратуша', 'u-scroll'], castle: ['Замок', 'u-shield'], guard: ['Стража', 'u-shield'],
    guild: ['Гильдия', 'u-users'], heal: ['Лекарь', 'u-potion'], mage: ['Башня мага', 'u-tower'], book: ['Книги и школа', 'u-book'], bank: ['Банк', 'u-chest'],
    bath: ['Баня', 'u-water'], stable: ['Конюшня', 'u-mount'], store: ['Склад', 'u-backpack'], mill: ['Мельница', 'u-weather'], barn: ['Сарай', 'u-leaf'],
    manor: ['Особняк', 'u-crown'], jail: ['Тюрьма', 'u-lock'], stage: ['Театр', 'u-sound'], ruin: ['Развалины', 'u-ruins'],
  };
  T.WARDS = { market: 'Рынок', craft: 'Ремесленники', trade: 'Торговцы', rich: 'Богатый', poor: 'Бедный', temple: 'Храмовый', castle: 'Замок', port: 'Порт', park: 'Сад', grave: 'Кладбище', guard: 'Казармы', suburb: 'Предместье', yard: 'Двор' };

  /* ---------- случай ---------- */
  T.rand = seed => { let a = seed >>> 0 || 1; return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };
  T.pick = (L, r) => L[Math.min(L.length - 1, (r() * L.length) | 0)];
  T.mix = (L, r) => { L = L.slice(); for (let i = L.length - 1; i > 0; i--) { const j = (r() * (i + 1)) | 0; [L[i], L[j]] = [L[j], L[i]]; } return L; };
  T.noise = seed => {                        // гладкий шум 0…1
    const h = (x, y) => { let n = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263) ^ Math.imul(seed | 0, 2147483647 & 1274126177); n = Math.imul(n ^ (n >>> 13), 1274126177); return ((n ^ (n >>> 16)) >>> 0) / 4294967296; };
    return (x, y) => { const X = Math.floor(x), Y = Math.floor(y), s = t => t * t * (3 - 2 * t), u = s(x - X), v = s(y - Y); return (h(X, Y) * (1 - u) + h(X + 1, Y) * u) * (1 - v) + (h(X, Y + 1) * (1 - u) + h(X + 1, Y + 1) * u) * v; };
  };

  /* ---------- геометрия ---------- */
  const hypot = Math.hypot, dist = (a, b) => hypot(a[0] - b[0], a[1] - b[1]), lerp = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
  T.dist = dist; T.lerp = lerp; T.clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const signed = p => { let s = 0; for (let i = 0, n = p.length; i < n; i++) { const a = p[i], b = p[(i + 1) % n]; s += a[0] * b[1] - b[0] * a[1]; } return s / 2; };
  T.area = p => Math.abs(signed(p));
  T.ccw = p => (signed(p) < 0 ? p.slice().reverse() : p);
  T.mid = p => { let x = 0, y = 0; for (const q of p) { x += q[0]; y += q[1]; } return [x / p.length, y / p.length]; };
  T.center = p => { let x = 0, y = 0, s = 0; for (let i = 0, n = p.length; i < n; i++) { const a = p[i], b = p[(i + 1) % n], c = a[0] * b[1] - b[0] * a[1]; s += c; x += (a[0] + b[0]) * c; y += (a[1] + b[1]) * c; } return Math.abs(s) < 1e-6 ? T.mid(p) : [x / (3 * s), y / (3 * s)]; };
  T.len = (p, loop) => { let s = 0; for (let i = 1; i < p.length; i++) s += dist(p[i - 1], p[i]); return s + (loop ? dist(p[p.length - 1], p[0]) : 0); };
  T.inside = (p, x, y) => { let on = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) { const a = p[i], b = p[j]; if (a[1] > y !== b[1] > y && x < ((b[0] - a[0]) * (y - a[1])) / (b[1] - a[1]) + a[0]) on = !on; } return on; };
  T.box = p => { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (const [x, y] of p) { if (x < a) a = x; if (x > c) c = x; if (y < b) b = y; if (y > d) d = y; } return [a, b, c, d]; };
  /* точка → ближайшая на отрезке: [расстояние, доля] */
  T.seg = (x, y, a, b) => { const ux = b[0] - a[0], uy = b[1] - a[1], t = T.clamp(((x - a[0]) * ux + (y - a[1]) * uy) / (ux * ux + uy * uy || 1), 0, 1); return [hypot(x - a[0] - ux * t, y - a[1] - uy * t), t]; };
  T.near = (p, x, y, loop) => { let best = [1e9, 0, 0]; for (let i = 0; i < p.length - (loop ? 0 : 1); i++) { const q = T.seg(x, y, p[i], p[(i + 1) % p.length]); if (q[0] < best[0]) best = [q[0], i, q[1]]; } return best; };
  /* оставить то, что слева от прямой a → b, сдвинутой влево на d */
  T.cut = (p, a, b, d = 0) => {
    const L = dist(a, b) || 1, nx = -(b[1] - a[1]) / L, ny = (b[0] - a[0]) / L, c = nx * a[0] + ny * a[1] + d, out = [];
    for (let i = 0, n = p.length; i < n; i++) {
      const u = p[i], v = p[(i + 1) % n], s = nx * u[0] + ny * u[1] - c, t = nx * v[0] + ny * v[1] - c;
      if (s >= 0) out.push(u);
      if (s >= 0 !== t >= 0) out.push(lerp(u, v, s / (s - t)));
    }
    return out;
  };
  /* контур внутрь: у каждой стороны свой отступ */
  T.inset = (p, d) => { p = T.ccw(p); let q = p; for (let i = 0; i < p.length && q.length > 2; i++) { const a = p[i], b = p[(i + 1) % p.length]; if (dist(a, b) > 0.01) q = T.cut(q, a, b, typeof d === 'number' ? d : d[i]); } return q.length > 2 ? q : null; };
  T.rect = (x, y, w, h, ang) => { const c = Math.cos(ang), s = Math.sin(ang); return [[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]].map(([u, v]) => [x + u * c - v * s, y + u * s + v * c]); };
  /* пересекаются ли выпуклые контуры (с зазором) */
  T.hits = (p, q, gap = 0) => {
    for (const [a, b] of [[p, q], [q, p]]) for (let i = 0; i < a.length; i++) {
      const u = a[i], v = a[(i + 1) % a.length], L = dist(u, v); if (L < 0.01) continue;
      const nx = (v[1] - u[1]) / L, ny = -(v[0] - u[0]) / L; let a0 = 1e9, a1 = -1e9, b0 = 1e9, b1 = -1e9;
      for (const r of a) { const k = r[0] * nx + r[1] * ny; if (k < a0) a0 = k; if (k > a1) a1 = k; }
      for (const r of b) { const k = r[0] * nx + r[1] * ny; if (k < b0) b0 = k; if (k > b1) b1 = k; }
      if (a1 + gap <= b0 || b1 + gap <= a0) return false;
    }
    return true;
  };
  /* где пересекаются отрезки: [доля первого, доля второго] или null */
  T.cross2 = (a, b, c, d) => { const r0 = b[0] - a[0], r1 = b[1] - a[1], s0 = d[0] - c[0], s1 = d[1] - c[1], k = r0 * s1 - r1 * s0; if (Math.abs(k) < 1e-9) return null; const t = ((c[0] - a[0]) * s1 - (c[1] - a[1]) * s0) / k, u = ((c[0] - a[0]) * r1 - (c[1] - a[1]) * r0) / k; return t >= -0.001 && t <= 1.001 && u >= -0.001 && u <= 1.001 ? [t, u] : null; };
  /* ломаная → гладкая кривая (Чайкин): концы остаются */
  T.soft = (p, loop, n = 2) => {
    for (let k = 0; k < n && p.length > 2; k++) {
      const q = loop ? [] : [p[0]], N = p.length;
      for (let i = 0; i < (loop ? N : N - 1); i++) { const a = p[i], b = p[(i + 1) % N]; if (loop || i) q.push(lerp(a, b, 0.25)); if (loop || i < N - 2) q.push(lerp(a, b, 0.75)); }
      if (!loop) q.push(p[N - 1]);
      p = q;
    }
    return p;
  };
  /* мазок руки → редкие точки */
  T.thin = (p, step) => { const q = [p[0]]; for (const v of p) if (dist(v, q[q.length - 1]) >= step) q.push(v); const l = p[p.length - 1]; if (dist(l, q[q.length - 1]) > step * 0.35 || q.length < 2) q.push(l); return q; };
  T.at = (p, s) => { for (let i = 1; i < p.length; i++) { const L = dist(p[i - 1], p[i]); if (s <= L || i === p.length - 1) { const t = L ? T.clamp(s / L, 0, 1) : 0, q = lerp(p[i - 1], p[i], t); return [q[0], q[1], Math.atan2(p[i][1] - p[i - 1][1], p[i][0] - p[i - 1][0])]; } s -= L; } return [p[0][0], p[0][1], 0]; };
  const r1 = v => Math.round(v * 10) / 10;
  T.round = p => p.map(q => [r1(q[0]), r1(q[1])]);

  /* ---------- поселение ---------- */
  T.blank = (W = 1200, H = 750) => ({ v: 1, W, H, size: 'blank', seed: 1, o: {}, ground: [], blocks: [], wards: [], water: [], roads: [], walls: [], b: [], fields: [], trees: [], props: [], names: [] });
  /* файл с диска или с сервера: лишнее отбросить, недостающее дать */
  T.open = d => {
    if (!d || typeof d !== 'object' || !(d.W > 100) || !Array.isArray(d.b)) throw new Error('Это не карта города.');
    const w = Object.assign(T.blank(d.W, d.H), d); for (const k of ['ground', 'blocks', 'wards', 'water', 'roads', 'walls', 'b', 'fields', 'trees', 'props', 'names']) if (!Array.isArray(w[k])) w[k] = [];
    return w;
  };
  /* размеры: их знает и рисование, и экран «Карта», где генератора нет */
  T.SIZES = {
    hamlet: { t: 'Хутор', cells: 3, step: 120, ends: 2, homes: 9 }, village: { t: 'Деревня', cells: 7, step: 125, ends: 3, homes: 28 }, large: { t: 'Село', cells: 14, step: 125, ends: 4, homes: 62 },
    town: { t: 'Городок', cells: 13, step: 88, ends: 3 }, city: { t: 'Город', cells: 32, step: 88, ends: 4 }, big: { t: 'Большой город', cells: 62, step: 90, ends: 5 }, mega: { t: 'Мегаполис', cells: 125, step: 92, ends: 6 },
  };
  T.nextId = w => w.b.reduce((m, b) => Math.max(m, b.i), T.top || 0) + 1;          // T.top — дальше номеров, занятых планами домов
  T.lineOf = r => T.soft(r.p, r.loop, 2);
  T.wide = { main: 13, road: 9, lane: 6.5, path: 3.2 };

  /* где дорога пересекает реку (мосты) и стену (ворота): [{x, y, a — куда идёт дорога, w — ширина дороги, l — длина моста, wall}] */
  T.crossings = w => {
    const out = [], boxes = L => L.map(p => T.box(p)), roads = w.roads.map(T.lineOf), rb = boxes(roads);
    const scan = (line, loop, half, add) => {
      const n = line.length - (loop ? 0 : 1);
      roads.forEach((r, k) => {
        const B = T.box(line), A = rb[k]; if (A[0] > B[2] || A[2] < B[0] || A[1] > B[3] || A[3] < B[1]) return;
        for (let i = 1; i < r.length; i++) for (let j = 0; j < n; j++) {
          const c = line[j], d = line[(j + 1) % line.length], q = T.cross2(r[i - 1], r[i], c, d); if (!q) continue;
          const [x, y] = lerp(r[i - 1], r[i], q[0]), u = r[Math.max(0, i - 2)], v = r[Math.min(r.length - 1, i + 1)];
          add(x, y, Math.atan2(v[1] - u[1], v[0] - u[0]), Math.atan2(d[1] - c[1], d[0] - c[0]), w.roads[k], half);
        }
      });
    };
    for (const v of w.water) if (v.k === 'river') scan(T.lineOf(v), false, v.w / 2, (x, y, a, b, r) => {
      if (out.some(q => !q.wall && dist([q.x, q.y], [x, y]) < Math.max(14, v.w))) return;
      const s = Math.max(0.5, Math.abs(Math.sin(a - b))); out.push({ x, y, a, w: r.w, l: v.w / s + 9, k: r.k });
    });
    for (const v of w.walls) scan(v.p, v.loop, v.w / 2, (x, y, a, b, r) => { if (!out.some(q => q.wall && dist([q.x, q.y], [x, y]) < 22)) out.push({ x, y, a, b, w: r.w, wall: v }); });
    return out;
  };

  /* ---------- правки ---------- */
  const eachPart = b => (b.x ? [b.p, ...b.x] : [b.p]);
  T.parts = eachPart;
  /* убрать всё, что задевает линию шириной w: дома, деревья, поля расступаются перед новой улицей, рекой, стеной */
  T.clear = (w, line, wide, what = 'btp') => {
    const half = wide / 2, B = T.box(line), far = (x, y, m) => x < B[0] - m || x > B[2] + m || y < B[1] - m || y > B[3] + m, gone = [];
    const near = (x, y, m) => !far(x, y, m) && T.near(line, x, y)[0] < m;
    const crossed = p => { const q = T.box(p); if (q[0] > B[2] + half || q[2] < B[0] - half || q[1] > B[3] + half || q[3] < B[1] - half) return false; if (p.some(v => near(v[0], v[1], half))) return true; for (let i = 1; i < line.length; i++) if (T.inside(p, line[i][0], line[i][1])) return true; else for (let j = 0; j < p.length; j++) if (T.cross2(line[i - 1], line[i], p[j], p[(j + 1) % p.length])) return true; return false; };
    if (what.includes('b')) w.b = w.b.filter(b => !eachPart(b).some(crossed) || (gone.push(b), false));
    if (what.includes('t')) { const t = []; for (let i = 0; i < w.trees.length; i += 3) if (!near(w.trees[i], w.trees[i + 1], half + w.trees[i + 2] * 0.7)) t.push(w.trees[i], w.trees[i + 1], w.trees[i + 2]); w.trees = t; }
    if (what.includes('p')) w.props = w.props.filter(q => !near(q.x, q.y, half + 4) || q.k === 'pier' || q.k === 'boat');
    return gone;
  };
  /* то же для контура */
  T.clearIn = (w, p, what = 'btpf', keep) => {
    const B = T.box(p), gone = [], inn = (x, y) => x > B[0] && x < B[2] && y > B[1] && y < B[3] && T.inside(p, x, y);
    if (what.includes('b')) w.b = w.b.filter(b => { if (keep && keep(b)) return true; const hit = inn(...T.mid(b.p)) || b.p.some(q => inn(q[0], q[1])); if (hit) gone.push(b); return !hit; });
    if (what.includes('t')) { const t = []; for (let i = 0; i < w.trees.length; i += 3) if (!inn(w.trees[i], w.trees[i + 1])) t.push(w.trees[i], w.trees[i + 1], w.trees[i + 2]); w.trees = t; }
    if (what.includes('p')) w.props = w.props.filter(q => !inn(q.x, q.y));
    if (what.includes('f')) w.fields = w.fields.filter(f => !inn(...T.mid(f.p)));
    return gone;
  };
  T.move = (b, dx, dy) => { const s = p => p.map(q => [r1(q[0] + dx), r1(q[1] + dy)]); b.p = s(b.p); if (b.x) b.x = b.x.map(s); };
  T.spin = (b, ang, k = 1) => { const [x, y] = T.mid(b.p), c = Math.cos(ang) * k, s = Math.sin(ang) * k, f = p => p.map(q => [r1(x + (q[0] - x) * c - (q[1] - y) * s), r1(y + (q[0] - x) * s + (q[1] - y) * c)]); b.p = f(b.p); if (b.x) b.x = b.x.map(f); };
  T.angle = b => { let best = 0, a = 0; for (let i = 0; i < b.p.length; i++) { const u = b.p[i], v = b.p[(i + 1) % b.p.length], L = dist(u, v); if (L > best) { best = L; a = Math.atan2(v[1] - u[1], v[0] - u[0]); } } return a; };
  /* свободно ли место под контур: не в воде, не на улице, не на стене, не на другом доме */
  T.free = (w, p, skip, gap = 0.6) => {
    const B = T.box(p), [cx, cy] = T.mid(p), r = hypot(B[2] - B[0], B[3] - B[1]) / 2;
    for (const b of w.b) { if (b === skip) continue; const q = b.p[0]; if (Math.abs(q[0] - cx) > r + 60 || Math.abs(q[1] - cy) > r + 60) continue; if (eachPart(b).some(e => T.hits(p, e, gap))) return false; }
    const deep = Math.min(dist(p[0], p[1]), dist(p[1], p[2] || p[0])) / 2;
    for (const v of w.roads) if (T.near(T.lineOf(v), cx, cy)[0] < v.w / 2 + deep) return false;
    for (const v of w.walls) if (T.near(v.p, cx, cy, v.loop)[0] < v.w / 2 + deep) return false;
    return !T.wet(w, cx, cy, deep);
  };
  T.wet = (w, x, y, m = 0) => w.water.some(v => (v.k === 'river' ? T.near(T.lineOf(v), x, y)[0] < v.w / 2 + m : T.inside(v.p, x, y) || (m && T.near(v.p, x, y, true)[0] < m)));
  T.houseAt = (w, x, y, reach = 0) => {
    let best = null, d = reach;
    for (let i = w.b.length - 1; i >= 0; i--) { const b = w.b[i], q = b.p[0]; if (Math.abs(q[0] - x) > 160 || Math.abs(q[1] - y) > 160) continue; for (const p of eachPart(b)) { if (T.inside(p, x, y)) return b; if (reach) { const e = T.near(p, x, y, true)[0]; if (e < d) { d = e; best = b; } } } }
    return best;
  };
})();
