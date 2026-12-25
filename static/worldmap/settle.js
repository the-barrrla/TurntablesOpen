/* Заселить карту: порты у берега, деревни у рек и на равнинах, изредка город; дороги внутри одной суши, на острова — паром.
   Места Мастера остаются как были. Подключается в редакторе после names.js. */
(() => {
  const { MW, MH, GW, GH, clamp } = MAP,
    TOWN = 'city village castle port'.split(' '),
    far = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

  // номер суши у каждой клетки: 0 — вода
  function shores(w) {
    const id = new Uint16Array(GW * GH), size = [0], st = [];
    for (let s = 0; s < id.length; s++) {
      if (id[s] || w.H[s] <= w.sea) continue;
      const k = size.length;
      size.push(0);
      id[s] = k;
      st.push(s);
      while (st.length) {
        const i = st.pop(), x = i % GW;
        size[k]++;
        for (const m of [x ? i - 1 : -1, x < GW - 1 ? i + 1 : -1, i - GW, i + GW]) if (m >= 0 && m < id.length && !id[m] && w.H[m] > w.sea) (id[m] = k), st.push(m);
      }
    }
    return { size, at: p => w.at(id, p.x, p.y) };
  }

  function settle(w, want, r = Math.random) {
    const land = shores(w), added = [], rivers = w.rivers.flatMap(q => q.p || []);
    const area = land.size.reduce((a, b) => a + b, 0) * 16;                          // суша в единицах карты
    let gap = clamp(Math.sqrt(area / (want + w.places.length)) * 0.8, 26, 110), id = Math.min(0, ...w.places.map(p => p.id));
    const spot = () => {
      const x = 40 + r() * (MW - 80), y = 40 + r() * (MH - 80), h = w.h(x, y);
      if (h < 0.02 || h > 0.28 || w.at(w.B, x, y) === 5 || w.volcs.some(q => Math.hypot(q.x - x, q.y - y) < q.r * 1.3)) return null;
      const coast = [[14, 0], [-14, 0], [0, 14], [0, -14]].some(([a, b]) => w.h(x + a, y + b) < 0),
        river = rivers.some(q => Math.hypot(q[0] - x, q[1] - y) < 14);
      if (r() > 0.14 + coast * 0.45 + river * 0.55 - (w.at(w.F, x, y) > 0.4 ? 0.09 : 0) - (h > 0.2 ? 0.08 : 0)) return null;
      return w.places.every(q => Math.hypot(q.x - x, q.y - y) > gap) ? { x, y, coast, river } : null;
    };
    const cities = Math.round(want / 14);
    for (let g = 0; added.length < want && g < 60000; g++) {
      if (g % 1500 === 1499) gap = Math.max(24, gap * 0.86);                         // тесно — селимся ближе
      const s = spot();
      if (!s) continue;
      const big = (s.coast || s.river) && added.filter(p => p.k === 'city').length < cities && w.places.every(q => q.k !== 'city' || far(q, s) > 230),
        k = big ? 'city' : s.coast && r() < 0.6 ? 'port' : 'village';
      const p = { id: --id, x: s.x, y: s.y, k, t: '', cap: 0, hidden: 0, article: '', note: '' };
      p.t = MAP.names.at(w, k, p.x, p.y, r);
      w.places.push(p);
      added.push(p);
    }

    /* дороги: каждое новое селение тянется к ближайшему, которое уже в сети; иногда вторая дорога, чтобы были петли */
    const towns = w.places.filter(p => TOWN.includes(p.k)), fresh = new Set(added.map(p => p.id)), net = towns.filter(p => !fresh.has(p.id)), key = (a, b) => [a.id, b.id].sort().join(),
      has = new Set(w.roads.map(q => [q.a, q.b].sort().join()));
    const link = (a, b) => !has.has(key(a, b)) && (has.add(key(a, b)), w.roads.push({ a: a.id, b: b.id }));
    const left = new Set(towns.filter(p => fresh.has(p.id)));
    while (left.size) {
      let best = null;
      for (const p of left) for (const q of net) if (land.at(p) === land.at(q) && (!best || far(p, q) < best[2])) best = [p, q, far(p, q)];
      const p = best ? best[0] : left.values().next().value;                         // на этой суше сети ещё нет: начинаем с него
      if (best && best[2] < 420) link(p, best[1]);
      const more = net.filter(q => q !== best?.[1] && land.at(q) === land.at(p)).sort((a, b) => far(a, p) - far(b, p))[0];
      if (more && r() < 0.35 && far(more, p) < (best?.[2] || 0) * 1.5) link(p, more);
      left.delete(p);
      net.push(p);
    }
    /* острова: один паром к ближайшей другой суше, лучше от порта к порту */
    const groups = {};
    for (const p of towns) (groups[land.at(p)] ||= []).push(p);
    const byId = new Map(towns.map(p => [p.id, p]));
    const order = Object.keys(groups).filter(k => +k).sort((a, b) => land.size[b] - land.size[a]);
    order.slice(1).forEach(k => {
      if (!groups[k].some(p => fresh.has(p.id)) || w.roads.some(q => byId.get(q.a) && byId.get(q.b) && (land.at(byId.get(q.a)) === +k) !== (land.at(byId.get(q.b)) === +k))) return;
      let best = null;
      for (const p of groups[k]) for (const o of order) if (o !== k) for (const q of groups[o]) { const d = far(p, q) + (p.k !== 'port') * 70 + (q.k !== 'port') * 70; if (far(p, q) < 420 && (!best || d < best[2])) best = [p, q, d]; }
      if (best) link(best[0], best[1]);
    });
    MAP.roads(w);
    w.roads = w.roads.filter(q => q.p);
    return added;
  }
  MAP.settle = settle;
})();
