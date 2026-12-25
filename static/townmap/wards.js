/* Районы города для экрана «Карта»: какой район в точке, чем он живёт (рынок, порт, трущобы…) и где его граница. Город хранит
   кварталы (w.blocks: вид k и номер района d) и подписи районов (w.wards) — остальное считается здесь. Рисования нет.

   TOWNWARD.list(w, title) → [{id, t — название, k — вид}]; у деревни один район — она сама.
   TOWNWARD.at(w, list, x, y) → номер района в точке (шаги карты). TOWNWARD.ring(w, id) → контур района: точки в долях карты. */
(() => {
  'use strict';
  const KIND = { market: 'рынок', port: 'порт', craft: 'мастерские', poor: 'трущобы', rich: 'богатый квартал', temple: 'храмы', castle: 'замок', village: 'деревня' };
  const AS = { trade: 'market', guard: 'castle', park: 'rich', grave: 'temple', suburb: 'craft', gate: 'craft' }, G = 4, REACH = 5;      // G — шаг сетки, REACH — на сколько клеток район заходит на улицу
  /* вид района — по его кварталам: площадь, замок и порт решают сразу, иначе чего больше */
  function kindOf(L) {
    for (const k of ['market', 'castle', 'port']) if (L.some(q => q.k === k)) return k; const by = {};
    for (const q of L) { const k = AS[q.k] || q.k; if (KIND[k]) by[k] = (by[k] || 0) + TOWN.area(q.p); }
    return Object.entries(by).sort((a, b) => b[1] - a[1]).map(q => q[0])[0] || 'craft';
  }
  function list(w, title) {
    const S = TOWN.SIZES[w.size]; if ((S && S.homes) || !w.blocks.length) return [{ id: 0, t: title, k: 'village' }];
    const L = w.wards.map(q => ({ id: q.id, t: q.t, L: w.blocks.filter(b => b.d === q.id) })).filter(q => q.L.length).map(q => ({ id: q.id, t: q.t, k: kindOf(q.L) }));
    return L.length ? L : [{ id: 0, t: title, k: kindOf(w.blocks) }];
  }
  function at(w, L, x, y) {
    let best = null; for (const b of w.blocks) if (b.d !== undefined) { let d = 0; if (!TOWN.inside(b.p, x, y)) d = TOWN.near(b.p, x, y, 1)[0]; if (!best || d < best[0]) best = [d, b.d]; if (!d) break; }
    return best && L.some(q => q.id === best[1]) ? best[1] : L[0].id;
  }
  /* сетка «чей это район»: кварталы красим, потом они разрастаются на улицы, пока не встретятся */
  const memo = new WeakMap();
  function grid(w) {
    if (memo.has(w)) return memo.get(w); const W = Math.ceil(w.W / G), H = Math.ceil(w.H / G), own = new Int32Array(W * H).fill(-1); let front = [];
    for (const b of w.blocks) { if (b.d === undefined) continue; const B = TOWN.box(b.p); for (let j = Math.max(0, Math.floor(B[1] / G)); j <= Math.min(H - 1, B[3] / G); j++) for (let i = Math.max(0, Math.floor(B[0] / G)); i <= Math.min(W - 1, B[2] / G); i++) if (own[j * W + i] < 0 && TOWN.inside(b.p, (i + 0.5) * G, (j + 0.5) * G)) { own[j * W + i] = b.d; front.push(j * W + i); } }
    for (let n = 0; n < REACH; n++) { const next = []; for (const c of front) { const x = c % W; for (const q of [x ? c - 1 : -1, x < W - 1 ? c + 1 : -1, c - W, c + W]) if (q >= 0 && q < own.length && own[q] < 0) { own[q] = own[c]; next.push(q); } } front = next; }
    const g = { W, H, own }; memo.set(w, g); return g;
  }
  /* упростить ломаную: выкинуть точки, которые и так лежат на прямой */
  function thin(p, eps) {
    const far = (a, b, q) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]); return l ? Math.abs((b[0] - a[0]) * (a[1] - q[1]) - (a[0] - q[0]) * (b[1] - a[1])) / l : Math.hypot(q[0] - a[0], q[1] - a[1]); };
    const cut = (i, j) => { let k = 0, m = eps; for (let n = i + 1; n < j; n++) { const d = far(p[i], p[j], p[n]); if (d > m) { m = d; k = n; } } return k ? [...cut(i, k), ...cut(k, j)] : [p[i]]; };
    return cut(0, p.length - 1);
  }
  function ring(w, id) {
    const { W, H, own } = grid(w), on = (i, j) => i >= 0 && j >= 0 && i < W && j < H && own[j * W + i] === id, go = new Map();
    const edge = (a, b) => { const k = a[1] * (W + 1) + a[0]; if (!go.has(k)) go.set(k, []); go.get(k).push(b); };      // край клетки так, чтобы район был справа
    for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) if (on(i, j)) { if (!on(i, j - 1)) edge([i, j], [i + 1, j]); if (!on(i + 1, j)) edge([i + 1, j], [i + 1, j + 1]); if (!on(i, j + 1)) edge([i + 1, j + 1], [i, j + 1]); if (!on(i - 1, j)) edge([i, j + 1], [i, j]); }
    let best = [];
    for (const [k, L] of go) while (L.length) { const a = [k % (W + 1), Math.floor(k / (W + 1))], loop = [a]; let c = L.pop(); while (c && (c[0] !== a[0] || c[1] !== a[1])) { loop.push(c); const n = go.get(c[1] * (W + 1) + c[0]); c = n && n.length ? n.pop() : null; } if (loop.length > 3 && (!best.length || TOWN.area(loop) > TOWN.area(best))) best = loop; }
    if (!best.length) return []; const h = best.length >> 1; let p = [], eps = 1;
    do { p = [...thin(best.slice(0, h + 1), eps), ...thin([...best.slice(h), best[0]], eps)]; eps *= 1.4; } while (p.length > 95);
    return TOWN.soft(p, 1, 1).map(q => [+((q[0] * G) / w.W).toFixed(4), +((q[1] * G) / w.H).toFixed(4)]).slice(0, 200);
  }
  window.TOWNWARD = { KIND, list, at, ring };
})();
