/* Правка плана рукой: комнаты, ходы, двери, перегородки. Только данные (plan.js), без холста, поэтому проверяется и через node.
   Правило одно: после любой правки этаж остаётся целым — двери стоят в проёмах, вещи и свет на полу, между своими комнатами есть стена. */
(() => {
  'use strict';
  const P = window.PLAN, H2 = Math.PI / 2, DIR = [[1, 0], [0, 1], [-1, 0], [0, -1]], r2 = v => Math.round(v * 100) / 100;
  const cellAt = (f, g, x, y) => (x < 0 || y < 0 || x >= f.W || y >= f.H ? -1 : g[Math.floor(y) * f.W + Math.floor(x)]);
  P.at = (f, x, y) => { const k = cellAt(f, P.grid(f), x, y); return k < 0 ? null : f.areas[k]; };
  const flat = L => L.flatMap(q => [q[0], q[1]]), pairs = P.pairs, key = (x, y) => y * 1000 + x;

  /* ---------- порядок на этаже ---------- */
  P.tidy = f => {
    const g = P.grid(f), rock = f.base === 'rock' || f.rim, on = q => cellAt(f, g, q.x, q.y) >= 0; if (!rock) return f;
    f.lights = f.lights.filter(on); f.things = f.things.filter(q => q.p || on(q)); f.spots = f.spots.filter(on); f.spots.forEach(s => { const k = cellAt(f, g, s.x, s.y); s.a = f.areas[k].i; });
    f.stairs = f.stairs.filter(q => { for (let y = 0; y < q.h; y++) for (let x = 0; x < q.w; x++) if (cellAt(f, g, q.x + x, q.y + y) < 0) return false; return true; });
    f.doors = f.doors.filter(d => { const [x1, y1, x2, y2] = P.ends(d), nx = -(y2 - y1) / (d.w || 1), ny = (x2 - x1) / (d.w || 1); return cellAt(f, g, d.x + nx * 0.4, d.y + ny * 0.4) >= 0 && cellAt(f, g, d.x - nx * 0.4, d.y - ny * 0.4) >= 0; });
    if (f.start) f.start = f.start.filter(([x, y]) => cellAt(f, g, x, y) >= 0); return f;
  };
  /* стены между комнатами, которые стоят вплотную: у тронутых рукой (e: 1) — обязательно, с дверью посередине, если её ещё нет */
  P.seams = f => {
    f.walls = f.walls.filter(w => w[5] !== 's'); const g = P.grid(f), at = (x, y) => (x < 0 || y < 0 || x >= f.W || y >= f.H ? -1 : g[y * f.W + x]), runs = new Map(), hard = a => a.k === 'room' && !a.r;
    const put = (x, y, v, a, b) => { const A = f.areas[a], B = f.areas[b]; if (f.joined?.includes(P.pair(A, B))) return; if (!(A.e || B.e) || !(hard(A) || hard(B)) || (A.r && B.r)) return; const k = `${v}:${v ? x : y}:${Math.min(a, b)}:${Math.max(a, b)}`; (runs.get(k) || runs.set(k, []).get(k)).push(v ? y : x); };
    for (let y = 0; y < f.H; y++) for (let x = 0; x < f.W; x++) { const a = at(x, y); if (a < 0) continue; const b = at(x + 1, y), c = at(x, y + 1); if (b >= 0 && b !== a) put(x + 1, y, 1, a, b); if (c >= 0 && c !== a) put(x, y + 1, 0, a, c); }
    const long = new Map();
    for (const [k, L] of runs) {
      const [v, p, a, b] = k.split(':').map(Number); L.sort((m, n) => m - n); let s = L[0], e = s;
      const mouth = f.areas[a].k === 'way' || f.areas[b].k === 'way', end = () => {
        const seg = v ? [p, s, p, e + 1] : [s, p, e + 1, p]; if (mouth && (e - s < 2 ? !P.minus(seg, f.doors).length || !f.doors.some(d => P.seg(d.x, d.y, ...seg)[0] < 0.1) : 0)) return;          // устье хода: проём, а не стена
        f.walls.push(v ? [p, s, p, e + 1, 'wall', 's'] : [s, p, e + 1, p, 'wall', 's']); const q = `${a}:${b}`, was = long.get(q); if (!was || was.n < e - s + 1) long.set(q, { n: e - s + 1, v, p, m: s + ((e - s) >> 1) }); };
      for (let i = 1; i < L.length; i++) { if (L[i] === e + 1) e = L[i]; else { end(); s = e = L[i]; } } end();
    }
    for (const [q, r] of long) {
      const [a, b] = q.split(':').map(Number); if (f.shut?.includes(P.pair(f.areas[a], f.areas[b])) || !(hard(f.areas[a]) && hard(f.areas[b])) && [f.areas[a], f.areas[b]].every(z => z.k === 'way' || !z.e)) continue;
      const has = f.doors.some(d => { const [x1, y1, x2, y2] = P.ends(d), nx = -(y2 - y1) / (d.w || 1), ny = (x2 - x1) / (d.w || 1), u = at(Math.floor(d.x + nx * 0.4), Math.floor(d.y + ny * 0.4)), w = at(Math.floor(d.x - nx * 0.4), Math.floor(d.y - ny * 0.4)); return (u === a && w === b) || (u === b && w === a); });
      if (!has) f.doors.push(r.v ? { i: P.next(f), x: r.p, y: r.m + 0.5, a: H2, w: 1, k: 'door' } : { i: P.next(f), x: r.m + 0.5, y: r.p, a: 0, w: 1, k: 'door' });
    }
    return f;
  };
  P.pair = (a, b) => `${Math.min(a.i, b.i)}:${Math.max(a.i, b.i)}`;
  /* дверь убрали рукой: между комнатами остаётся глухая стена, сама дверь туда не вернётся */
  P.dropDoor = (f, d) => { const [x1, y1, x2, y2] = P.ends(d), nx = -(y2 - y1) / (d.w || 1), ny = (x2 - x1) / (d.w || 1), a = P.at(f, d.x + nx * 0.4, d.y + ny * 0.4), b = P.at(f, d.x - nx * 0.4, d.y - ny * 0.4); f.doors = f.doors.filter(q => q !== d); if (a && b && a !== b) (f.shut = f.shut || []).push(P.pair(a, b)); return P.mend(f); };
  /* перегородку между комнатами убрали рукой: комнаты стали одной */
  P.dropWall = (f, w) => { f.walls = f.walls.filter(q => q !== w); if (w[5] === 's') { const v = w[0] === w[2], x = (w[0] + w[2]) / 2, y = (w[1] + w[3]) / 2, m = Math.floor(v ? y : x) + 0.5, a = v ? P.at(f, x - 0.4, m) : P.at(f, m, y - 0.4), b = v ? P.at(f, x + 0.4, m) : P.at(f, m, y + 0.4); if (a && b && a !== b) { (f.joined = f.joined || []).push(P.pair(a, b)); f.doors = f.doors.filter(d => P.seg(d.x, d.y, w[0], w[1], w[2], w[3])[0] > 0.1); } } return P.mend(f); };
  P.mend = f => { P.tidy(f); P.seams(f); P.stale(f); return f; };
  const open = (f, c) => { if (!f.cut.length) return; const s = new Set(c.map(q => key(q[0], q[1]))); f.cut = flat(pairs(f.cut).filter(q => !s.has(key(q[0], q[1])))); };          // по засыпанному снова прошли

  /* ---------- комнаты, ходы, гроты ---------- */
  P.addRoom = (f, s, t = 'empty', n) => { const a = { i: P.next(f), k: 'room', s, n: n || P.TYPES?.[t]?.[0] || 'Комната', t, e: 1 }; const w = f.areas.findIndex(q => q.k === 'way'); f.areas.splice(w < 0 ? f.areas.length : w, 0, a); open(f, P.cells(s)); P.mend(f); return a; };
  /* ход: клетки пути; где он входит в комнату — дверь (в неровный зал и сбоку в круглый — просто проём) */
  P.addWay = (f, path, w = 1) => {
    const g = P.grid(f), at = (x, y) => (x < 0 || y < 0 || x >= f.W || y >= f.H ? -1 : g[y * f.W + x]), c = new Map(), room = k => k >= 0 && f.areas[k].k === 'room';
    path.forEach(([x, y]) => { for (let j = 0; j < w; j++) for (let i = 0; i < w; i++) { const X = x + i, Y = y + j; if (X > 0 && Y > 0 && X < f.W - 1 && Y < f.H - 1 && (at(X, Y) < 0 || !room(at(X, Y)))) c.set(key(X, Y), [X, Y]); } });
    let a = f.areas.find(q => q.k === 'way'); if (!c.size) return a || null; const rough = a ? a.r : P.THEMES?.[f.theme]?.way;
    if (!a) f.areas.push((a = Object.assign({ i: P.next(f), k: 'way', s: { t: 'cells', c: [] }, n: 'Ход', t: '' }, rough ? { r: 1 } : {})));
    const own = new Map(pairs(a.s.c).map(q => [key(q[0], q[1]), q])); c.forEach((q, k) => own.set(k, q)); a.s = { t: 'cells', c: flat([...own.values()]) }; a.e = 1; open(f, [...c.values()]);
    for (let i = 1; i < path.length; i++) {
      const [px, py] = path[i - 1], [x, y] = path[i], u = at(px, py), v = at(x, y), R = room(u) ? u : room(v) ? v : -1; if (R < 0 || u === v || (room(u) && room(v))) continue;
      const m = w / 2, d = px !== x ? { x: Math.max(px, x), y: y + m, a: H2 } : { x: x + m, y: Math.max(py, y), a: 0 }, A = f.areas[R], s = A.s, side = s.t === 'round' && (px !== x ? Math.abs(d.y - s.y) > 0.6 : Math.abs(d.x - s.x) > 0.6);
      if (!f.doors.some(q => Math.hypot(q.x - d.x, q.y - d.y) < 1)) f.doors.push(Object.assign({ i: P.next(f), w, k: A.r || side ? 'arch' : 'door' }, d));
    }
    P.mend(f); return a;
  };
  /* кисть пещеры: дорисовывает грот, с которого начали, или начинает новый */
  P.addCave = (f, c, a) => {
    const g = P.grid(f), free = c.filter(([x, y]) => x > 0 && y > 0 && x < f.W - 1 && y < f.H - 1 && (g[y * f.W + x] < 0 || f.areas[g[y * f.W + x]] === a)); if (!free.length) return a;
    if (!a) { a = { i: P.next(f), k: 'room', s: { t: 'cells', c: [] }, n: 'Грот', t: 'cave', r: 1, e: 1 }; const w = f.areas.findIndex(q => q.k === 'way'); f.areas.splice(w < 0 ? f.areas.length : w, 0, a); }
    const own = new Map(pairs(a.s.c).map(q => [key(q[0], q[1]), q])); free.forEach(q => own.set(key(q[0], q[1]), q)); a.s = { t: 'cells', c: flat([...own.values()]) }; open(f, free); P.stale(f); return a;
  };
  P.fill = (f, c) => {                       // засыпать: у ходов и гротов клетки пропадают, у комнат — обвал
    const g = P.grid(f), gone = new Set(), cut = []; c.forEach(([x, y]) => { const k = cellAt(f, g, x, y); if (k < 0) return; if (f.areas[k].s.t === 'cells') gone.add(key(x, y)); else cut.push(x, y); });
    f.areas.forEach(a => { if (a.s.t === 'cells') a.s = { t: 'cells', c: flat(pairs(a.s.c).filter(q => !gone.has(key(q[0], q[1])))) }; }); f.areas = f.areas.filter(a => a.s.t !== 'cells' || a.s.c.length); f.cut.push(...cut); P.stale(f); return f;
  };
  const inside = (a, q) => P.has(a.s, q.x, q.y);
  const goods = (f, a) => ({ things: f.things.filter(q => !q.p && inside(a, q)), lights: f.lights.filter(q => inside(a, q)), spots: f.spots.filter(q => inside(a, q)), stairs: f.stairs.filter(q => P.has(a.s, q.x + q.w / 2, q.y + q.h / 2)) });
  P.goods = goods;
  P.dropArea = (f, a) => { const G = goods(f, a), out = new Set([...G.things, ...G.lights, ...G.spots, ...G.stairs]); f.areas = f.areas.filter(q => q !== a); for (const k of ['things', 'lights', 'spots', 'stairs']) f[k] = f[k].filter(q => !out.has(q)); P.wetTidy(f, a); P.mend(f); return f; };
  P.wetTidy = (f, a) => { const s = new Set(P.cells(a.s).map(q => key(q[0], q[1]))); for (const k in f.zones) f.zones[k] = flat(pairs(f.zones[k]).filter(q => !s.has(key(q[0], q[1])))); f.cut = flat(pairs(f.cut).filter(q => !s.has(key(q[0], q[1])))); };
  const gatesOf = (f, a) => f.doors.flatMap(d => { const [x1, y1, x2, y2] = P.ends(d), nx = -(y2 - y1) / (d.w || 1), ny = (x2 - x1) / (d.w || 1), u = [Math.floor(d.x + nx * 0.4), Math.floor(d.y + ny * 0.4)], v = [Math.floor(d.x - nx * 0.4), Math.floor(d.y - ny * 0.4)], A = P.at(f, ...u), B = P.at(f, ...v); return A === a && B?.k === 'way' ? [{ c: v, k: d.k }] : B === a && A?.k === 'way' ? [{ c: u, k: d.k }] : []; });
  /* комната уехала или сжалась: ходы, которые в неё вели, прокапываются до неё заново, вид двери прежний */
  function relink(f, a, outs) {
    for (const o of outs) {
      const now = P.at(f, ...o.c); if (now === a || gatesOf(f, a).some(q => q.c[0] === o.c[0] && q.c[1] === o.c[1])) continue;
      const g = P.grid(f), W = f.W, i0 = f.areas.indexOf(a), from = new Int32Array(g.length).fill(-1), q = [o.c[1] * W + o.c[0]]; from[q[0]] = q[0]; let end = -1;
      for (let h = 0; h < q.length && end < 0; h++) { const m = q[h], x = m % W, y = (m / W) | 0; for (const [i, j] of DIR) { const X = x + i, Y = y + j, k = Y * W + X; if (X < 1 || Y < 1 || X > W - 2 || Y > f.H - 2 || from[k] >= 0) continue; const v = g[k]; if (v >= 0 && v !== i0 && f.areas[v].k !== 'way') continue; if (v === i0 && a.s.t === 'round' && Math.abs(i ? Y + 0.5 - a.s.y : X + 0.5 - a.s.x) > 0.6) continue; from[k] = m; if (v === i0) { end = k; break; } q.push(k); } }
      if (end < 0) continue; const path = []; for (let k = end; ; k = from[k]) { path.push([k % W, (k / W) | 0]); if (from[k] === k) break; } const had = new Set(f.doors); P.addWay(f, path.reverse(), 1); f.doors.forEach(d => { if (!had.has(d) && d.k === 'door') d.k = o.k; });
    }
  }
  /* новый размер комнаты: что не поместилось, уходит */
  P.reshape = (f, a, s) => { const outs = gatesOf(f, a), G = goods(f, a); a.s = s; a.e = 1; const out = new Set([...G.things, ...G.lights, ...G.spots].filter(q => !inside(a, q))); for (const k of ['things', 'lights', 'spots']) f[k] = f[k].filter(q => !out.has(q)); P.mend(f); relink(f, a, outs); return f; };
  P.shiftArea = (f, a, dx, dy, link) => {    // комната едет со всем, что в ней
    if (!dx && !dy) return f; const outs = link ? gatesOf(f, a) : [], G = goods(f, a), s = new Set(P.cells(a.s).map(q => key(q[0], q[1]))), z = {};
    for (const k in f.zones) { const L = pairs(f.zones[k]), mine = L.filter(q => s.has(key(q[0], q[1]))); z[k] = L.filter(q => !s.has(key(q[0], q[1]))).concat(mine.map(q => [q[0] + dx, q[1] + dy])); f.zones[k] = flat(z[k]); }
    f.cut = flat(pairs(f.cut).map(q => (s.has(key(q[0], q[1])) ? [q[0] + dx, q[1] + dy] : q))); if (f.start) f.start = f.start.map(q => (s.has(key(q[0], q[1])) ? [q[0] + dx, q[1] + dy] : q));
    P.move(a.s, dx, dy); for (const k of ['things', 'lights', 'spots', 'stairs']) G[k].forEach(q => { q.x = r2(q.x + dx); q.y = r2(q.y + dy); if (Array.isArray(q.c)) q.c = q.c.map(c => [c[0] + dx, c[1] + dy]); }); a.e = 1; P.mend(f); relink(f, a, outs); return f;
  };
  /* обставить заново: прежние вещи и свет комнаты уходят */
  P.refit = (f, a, t, R) => {
    const G = goods(f, a), out = new Set([...G.things, ...G.lights]); f.things = f.things.filter(q => !out.has(q)); f.lights = f.lights.filter(q => !out.has(q)); const s = new Set(P.cells(a.s).map(q => key(q[0], q[1]))); for (const k of ['water', 'deep', 'pit']) if (f.zones[k]) f.zones[k] = flat(pairs(f.zones[k]).filter(q => !s.has(key(q[0], q[1]))));
    const old = P.TYPES[a.t]?.[0]; if (!a.n || a.n.replace(/ \d+$/, '') === old || a.n === 'Комната') a.n = P.TYPES[t]?.[0] || a.n; a.t = t; P.furnish(f, a, R); const c = P.TYPES[t]?.[1]; if (c && !f.lights.some(q => inside(a, q))) P.lamps(f, a, c);
    if (t === 'flood') { const L = P.cells(a.s); f.zones.water = (f.zones.water || []).concat(flat(L)); } P.mend(f); return f;
  };

  /* ---------- где может стоять дверь: ближайшая к точке граница клеток, у которой пол с обеих сторон или стена ---------- */
  P.gate = (f, x, y, far = 0.8) => {
    const g = P.grid(f), yard = f.base !== 'rock', on = (a, b) => (yard ? a >= 0 && b >= 0 && a < f.W && b < f.H : cellAt(f, g, a, b) >= 0), X = Math.floor(x), Y = Math.floor(y); let best = null;
    const inner = (x1, y1, x2, y2) => f.walls.some(w => { const mx = (x1 + x2) / 2, my = (y1 + y2) / 2; return P.seg(mx, my, w[0], w[1], w[2], w[3])[0] < 0.12; });
    for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) for (const v of [0, 1]) {
      const a = X + i, b = Y + j, mx = v ? a : a + 0.5, my = v ? b + 0.5 : b, d = Math.hypot(mx - x, my - y); if (d > far) continue; const both = v ? on(a - 0.5, b + 0.5) && on(a + 0.5, b + 0.5) : on(a + 0.5, b - 0.5) && on(a + 0.5, b + 0.5); if (!both) continue;
      const wall = v ? inner(a, b, a, b + 1) : inner(a, b, a + 1, b), neck = v ? !on(a - 0.5, b - 0.5) || !on(a + 0.5, b - 0.5) || !on(a - 0.5, b + 1.5) || !on(a + 0.5, b + 1.5) : !on(a - 0.5, b - 0.5) || !on(a - 0.5, b + 0.5) || !on(a + 1.5, b - 0.5) || !on(a + 1.5, b + 0.5);
      const cost = d - (wall ? 0.6 : 0) - (neck ? 0.25 : 0); if (!best || cost < best.cost) best = { x: mx, y: my, a: v ? H2 : 0, cost, wall: wall || neck };
    }
    if (!yard) return best;
    /* дом: дверь и окно встают только в стену, и в косую тоже */
    if (best && !best.wall) best = null;
    f.walls.forEach(w => { const l = Math.hypot(w[2] - w[0], w[3] - w[1]), [d, t] = P.seg(x, y, w[0], w[1], w[2], w[3]); if (l < 1.2 || d > far || Math.abs(w[0] - w[2]) < 0.01 || Math.abs(w[1] - w[3]) < 0.01 || (best && d - 0.6 > best.cost)) return; const k = Math.min(1 - 0.6 / l, Math.max(0.6 / l, t)); best = { x: Math.round((w[0] + (w[2] - w[0]) * k) * 100) / 100, y: Math.round((w[1] + (w[3] - w[1]) * k) * 100) / 100, a: Math.atan2(w[3] - w[1], w[2] - w[0]), cost: d - 0.6, wall: true }; });
    return best;
  };

  /* ---------- этажи ---------- */
  /* сдвинуть все номера этажа: план поставили на место другого */
  P.renum = (f, by) => { for (const k of ['areas', 'doors', 'lights', 'stairs', 'spots', 'roads']) f[k]?.forEach(q => { q.i += by; if (k === 'spots' && q.a) q.a += by; if (q.a0) q.a0 += by; }); f.things.forEach(q => { if (q.a0) q.a0 += by; }); f.top = P.next(f); return f; };
  P.canGrow = plan => (plan.kind === 'dungeon' || plan.kind === 'cave') && plan.floors.length < 6;
  P.grow = (plan, seed) => {                 // ещё один этаж снизу: лестница в дальней комнате последнего этажа, под ней — новый
    const n = plan.floors.length, f = plan.floors[n - 1]; let s = f.stairs.find(q => q.to === n);
    if (!s) {
      const up = f.stairs[0] || { x: P.mid(f.areas[0].s)[0], y: P.mid(f.areas[0].s)[1] }, d = P.steps(f, Math.floor(up.x), Math.floor(up.y)), g = P.grid(f), busy = new Set(f.stairs.flatMap(q => P.cells({ t: 'rect', x: q.x, y: q.y, w: q.w, h: q.h })).map(q => key(q[0], q[1]))); let best = null;
      for (let y = 1; y < f.H - 2; y++) for (let x = 1; x < f.W - 2; x++) { const L = [[0, 0], [1, 0], [0, 1], [1, 1]]; if (!L.every(([i, j]) => g[(y + j) * f.W + x + i] >= 0 && f.areas[g[(y + j) * f.W + x + i]].k !== 'way' && !busy.has(key(x + i, y + j)))) continue; if (f.doors.some(q => Math.hypot(q.x - x - 1, q.y - y - 1) < 1.8) || f.spots.some(q => q.k !== 'foe' && Math.hypot(q.x - x - 1, q.y - y - 1) < 3)) continue; const v = d[y * f.W + x]; if (v >= 0 && (!best || v > best[0])) best = [v, x, y]; }
      if (!best) return null; s = { i: P.next(f), x: best[1], y: best[2], w: 2, h: 2, to: n, d: 'down' }; f.stairs.push(s); f.things = f.things.filter(q => q.p || !(q.x > s.x - 0.4 && q.x < s.x + 2.4 && q.y > s.y - 0.4 && q.y < s.y + 2.4));
    }
    const o = Object.assign({}, plan.o, { floors: 1 }), L = P.below(plan.kind, o, seed, n, [s.x + 1, s.y + 1]); if (!L) return null; L.name = `${plan.kind === 'cave' ? 'Уровень' : 'Этаж'} ${n + 1}`; if (!f.name) f.name = `${plan.kind === 'cave' ? 'Уровень' : 'Этаж'} ${n}`; plan.floors.push(L); return L;
  };
  P.chop = plan => { const n = plan.floors.length - 1; if (n < 1) return; plan.floors.pop(); plan.floors.forEach(f => (f.stairs = f.stairs.filter(q => q.to !== n))); };
  /* пустое место: одна комната со входом */
  P.blank = (kind = 'dungeon', W = 50, H = 32) => { const f = P.floor({ W, H, seed: 1 }), r = { i: 1, k: 'room', s: { t: 'rect', x: 4, y: (H >> 1) - 3, w: 7, h: 6 }, n: 'Вход', t: 'enter', e: 1 }; f.areas.push(r); f.stairs.push({ i: 2, x: 5, y: (H >> 1) - 1, w: 2, h: 2, to: -1, d: 'up' }); f.start = P.cells(r.s).filter(q => q[0] > 6); P.lamps(f, r, '#ffb45e'); return { v: 1, kind, theme: kind === 'cave' ? 'cave' : 'mix', look: 'color', seed: 1, o: {}, floors: [f] }; };
})();
