/* Страна и фракция в редакторе карт: герб у страны, отношения с соседями, «Сделать фракциями» — всем странам сразу.
   Метка фракции лежит у страны в l.f, отношения — у фракций на сайте (turntables/faction_realms.py), поэтому «Отменить» возвращает
   связь страны с фракцией, а отношения меняются сразу. Подключается после editor.js и start.js. */
(() => {
  'use strict';
  const { cfg, hooks, esc } = window.WM || {}, R = cfg && cfg.realm, dlg = document.querySelector('[data-wm-ally]');
  const { GW, GH, CELL } = MAP;
  /* у каких стран общая граница: {номер: Set(номеров)} */
  MAP.touching = w => {
    const out = {}, n = {}, dry = i => w.H[i] > w.sea;
    const meet = (i, j) => {
      const a = w.O[i], b = w.O[j];
      if (a === b || !a || !b || !dry(i) || !dry(j)) return;
      const k = Math.min(a, b) + '-' + Math.max(a, b);
      if ((n[k] = (n[k] || 0) + 1) === 3) (out[a] ||= new Set()).add(b), (out[b] ||= new Set()).add(a);
    };
    for (let j = 0; j < GH; j++) for (let i = 0; i < GW; i++) { const k = j * GW + i; if (i + 1 < GW) meet(k, k + 1); if (j + 1 < GH) meet(k, k + GW); }
    return out;
  };
  if (!R || !dlg) return;
  const root = document.querySelector('[data-wm]'), side = root.querySelector('[data-wm-side]'), who = dlg.querySelector('[data-ally-who]'), near = dlg.querySelector('[data-ally-near]'), go = dlg.querySelector('[data-ally-open]');
  const of = l => l && l.f && R.list.find(f => f.tag === l.f), land = id => WM.w.lands.find(l => l.id === id);
  const tie = (a, b) => R.ties.find(t => (t[0] === a && t[1] === b) || (t[0] === b && t[1] === a))?.[2] || '';
  let cur = null, at = 0;
  async function send(action, items) {
    const f = new FormData(); f.append('csrf_token', cfg.csrf); f.append('action', action); f.append('items', JSON.stringify(items));
    const j = await WM.post(R.post, f).catch(() => ({ ok: false, error: 'Нет связи с сайтом.' }));
    if (!j.ok) { WM.say(j.error || 'Не получилось. Попробуйте ещё раз.'); return null; }
    R.list = j.list; R.ties = j.ties;
    return j;
  }
  const redraw = () => { WM.panel(); at = 0; WM.over(); };
  function show(l) {
    cur = l.id;
    const f = of(l), t = l.t || 'Страна без названия', by = MAP.touching(WM.w)[l.id] || new Set(), list = WM.w.lands.filter(q => by.has(q.id));
    dlg.querySelector('h2').textContent = t;
    who.innerHTML = `<option value="">Без фракции</option>${l.t && !R.list.some(q => q.name.toLowerCase() === l.t.toLowerCase()) ? `<option value="new">Новая: ${esc(l.t)}</option>` : ''}${R.list.map(q => `<option value="${esc(q.tag)}">${esc(q.name)}</option>`).join('')}`;
    who.value = f ? f.tag : ''; who.dispatchEvent(new Event('change', { bubbles: true, cancelable: true }));
    go.hidden = !f; if (f) go.href = f.url;
    near.hidden = !f || !list.length;
    near.querySelector('ul').innerHTML = !f ? '' : list.map(q => { const o = of(q); return `<li>${o ? `<img src="${esc(o.crest)}" alt="">` : `<i style="background:${esc(q.c)}"></i>`}<span>${esc(q.t || 'Страна без названия')}</span>${!o ? '<em>без фракции</em>' : o.id === f.id ? '<em>та же фракция</em>' : `<select data-ps-fluid data-with="${o.id}" aria-label="Отношения: ${esc(q.t)}"><option value="">Связи нет</option>${Object.entries(R.words).map(([k, n]) => `<option value="${k}"${tie(f.id, o.id) === k ? ' selected' : ''}>${n}</option>`).join('')}</select>`}</li>`; }).join('');
  }
  let mute = false, named = '';
  function open(l) { mute = true; show(l); mute = false; dlg.showModal(); }
  dlg.addEventListener('change', async e => {
    if (mute) return;
    const l = land(cur), f = of(l); if (!l) return;
    if (e.target === who) {
      if (who.value === (l.f || '')) return;
      let tag = who.value, color = '';
      if (tag === 'new') { const j = await send('add', [{ t: l.t, c: l.c }]); if (!j) { who.value = l.f || ''; return; } tag = j.got[0]; }
      WM.keep(); if (tag) l.f = tag; else delete l.f; WM.changed(); redraw(); mute = true; show(l); mute = false;
    } else if (e.target.dataset.with && f) { if (await send('tie', [[f.id, +e.target.dataset.with, e.target.value || 'none']])) redraw(); }
  });
  side.addEventListener('click', e => { const b = e.target.closest('[data-crest]'), l = b && land(+b.closest('[data-id]').dataset.id); if (l) open(l); });

  /* «Сделать фракциями»: у кого фракции нет — завести, соседям без отношений — раздать: из файла Azgaar, где они известны (l.r), иначе случайные */
  async function all() {
    const w = WM.w, bare = w.lands.filter(l => l.t && !of(l)), by = MAP.touching(w);
    if (!w.lands.some(l => l.t)) return WM.say('Сначала нужны страны с названиями.');
    if (bare.length) {
      const j = await send('add', bare.map(l => ({ t: l.t, c: l.c }))); if (!j) return;
      WM.keep(); bare.forEach((l, k) => (l.f = j.got[k])); WM.changed();
    }
    const items = [], done = new Set();
    const told = w.lands.some(l => l.r);
    for (const l of w.lands) for (const id of told ? (l.r || []).map(q => q[0]) : by[l.id] || []) {
      const a = of(l), q = land(id), b = of(q), k = a && b && [a.id, b.id].sort((x, y) => x - y).join('-');
      if (!k || a.id === b.id || done.has(k) || tie(a.id, b.id)) continue;
      done.add(k); const r = Math.random(), kind = told ? l.r.find(q => q[0] === id)[1] : r < 0.3 ? 'ally' : r < 0.6 ? 'rival' : r < 0.82 ? 'war' : ''; if (kind) items.push([a.id, b.id, kind]);
    }
    if (items.length && !(await send('tie', items))) return;
    redraw();
    WM.say(bare.length || items.length ? `Новых фракций: ${bare.length}, отношений с соседями: ${items.length}. Игроки их пока не видят.` : 'У всех стран уже есть фракции и отношения.');
  }
  const act = hooks.act; hooks.act = k => (k === 'allies' ? all() : act?.(k));

  /* что нарисовать у страны в списке: герб или место под него */
  hooks.crest = l => { const f = of(l); return `<button type="button" class="icon-btn wm-crest" data-crest aria-label="Фракция страны${f ? ': ' + esc(f.name) : ''}" data-tip="${f ? esc(f.name) : 'Фракция страны'}">${f ? `<img src="${esc(f.crest)}" alt="">` : `<svg class="ic" aria-hidden="true"><use href="${root.dataset.icons}#u-crest"/></svg>`}</button>`; };

  /* поверх карты, пока открыты «Страны»: гербы и спорные границы */
  const pics = {}; let pins = [], fronts = [];
  const pic = url => { if (!pics[url]) { pics[url] = new Image(); pics[url].onload = () => WM.over(); pics[url].src = url; } return pics[url]; };
  function measure() {
    const w = WM.w, ids = w.lands.filter(of), O = w.O, dry = i => w.H[i] > w.sea; pins = []; fronts = [];
    if (!ids.length) return;
    /* герб: закрывает меньше всего подписей и чужих гербов, не вылезает за границу, держится середины страны; то же на сайте считает hearts в turntables/faction_realms.py */
    const RW = GW + 1, ink = new Int32Array(GW * GH), cell = v => (v / CELL) | 0, lim = MAP.clamp;
    const put = (x0, y0, x1, y1, n) => { for (let j = Math.max(0, y0); j < Math.min(GH, y1); j++) for (let i = Math.max(0, x0); i < Math.min(GW, x1); i++) ink[j * GW + i] += n; };
    for (const [x, y, len] of WM.base?.landAt || []) put(cell(x) - cell(len / 2), cell(y) - 5, cell(x) + cell(len / 2) + 1, cell(y) + 6, 4);
    for (const q of w.names) for (let t = -0.5; t <= 0.5; t += 0.125) { const x = cell(q.x + Math.cos(q.ang || 0) * q.len * t), y = cell(q.y + Math.sin(q.ang || 0) * q.len * t); put(x - 2, y - 5, x + 3, y + 6, 4); }
    for (const p of w.places) { const x = cell(p.x), y = cell(p.y), half = (p.t.length * 1.4) | 0; put(x - 6, y - 7, x + 7, y + 3, 2); put(x - half, y + 3, x + half + 1, y + 11, 2); }
    const M = Uint8Array.from(O, (o, k) => (dry(k) ? o : 0)), D = new Uint8Array(GW * GH), mid = {}, at = {};
    const near = (k, a, b, c, d) => { const o = M[k]; return 1 + Math.min(M[a] === o ? D[a] : 0, M[b] === o ? D[b] : 0, M[c] === o ? D[c] : 0, M[d] === o ? D[d] : 0); };
    for (let j = 1; j < GH - 1; j++) for (let i = 1; i < GW - 1; i++) { const k = j * GW + i; if (M[k]) D[k] = Math.min(250, near(k, k - 1, k - GW - 1, k - GW, k - GW + 1)); }
    for (let j = GH - 2; j; j--) for (let i = GW - 2; i; i--) { const k = j * GW + i; if (M[k]) D[k] = Math.min(D[k], near(k, k + 1, k + GW - 1, k + GW, k + GW + 1)); }
    const edge = i => { const x = i % GW, y = (i / GW) | 0; return Math.min(x + 1, y + 1, GW - x, GH - y); };
    for (let k = 0; k < M.length; k++) if (M[k]) { const m = (mid[M[k]] ||= { n: 0, x: 0, y: 0, top: 0, own: [] }); D[k] = Math.min(12, D[k] || 1, edge(k)); m.n++; m.x += k % GW; m.y += (k / GW) | 0; m.top = Math.max(m.top, D[k]); m.own.push(k); }
    const S = new Int32Array(RW * (GH + 1));
    for (const [o, m] of Object.entries(mid).sort((a, b) => b[1].n - a[1].n || a[0] - b[0])) {          // первыми выбирают большие страны
      for (let j = 1; j <= GH; j++) for (let i = 1; i <= GW; i++) S[j * RW + i] = ink[(j - 1) * GW + i - 1] + S[j * RW + i - 1] + S[(j - 1) * RW + i] - S[(j - 1) * RW + i - 1];
      let best = Infinity;
      for (const k of m.own) {
        if (D[k] < Math.min(7, m.top)) continue;
        const x = k % GW, y = (k / GW) | 0, x0 = lim(x - 12, 0, GW), x1 = lim(x + 13, 0, GW), y0 = lim(y - 13, 0, GH) * RW, y1 = lim(y + 15, 0, GH) * RW;
        const v = S[y1 + x1] - S[y0 + x1] - S[y1 + x0] + S[y0 + x0] + (12 - D[k]) * 25 + Math.hypot(y - m.y / m.n, x - m.x / m.n);
        if (v < best) (best = v), (at[o] = k);
      }
      put((at[o] % GW) - 12, ((at[o] / GW) | 0) - 13, (at[o] % GW) + 13, ((at[o] / GW) | 0) + 15, 4);
    }
    for (const l of ids) if (at[l.id] !== undefined) pins.push([(at[l.id] % GW + 0.5) * CELL, (((at[l.id] / GW) | 0) + 0.5) * CELL, of(l).crest]);
    const kind = {}; for (const a of ids) for (const b of ids) if (a.id < b.id) kind[a.id * 256 + b.id] = tie(of(a).id, of(b).id);
    const side = (p, q) => { const a = O[p], b = O[q], t = a !== b && a && b && dry(p) && dry(q) ? kind[Math.min(a, b) * 256 + Math.max(a, b)] : ''; return t === 'war' || t === 'rival' ? t : ''; }, H = CELL / 2;
    for (let j = 0; j < GH - 1; j++) for (let i = 0; i < GW - 1; i++) {      // четыре соседние клетки: граница идёт через середины их сторон, без ступенек
      const k = j * GW + i, x = (i + 1) * CELL, y = (j + 1) * CELL, P = [[side(k, k + 1), x, y - H], [side(k + 1, k + GW + 1), x + H, y], [side(k + GW, k + GW + 1), x, y + H], [side(k, k + GW), x - H, y]].filter(q => q[0]);
      if (P.length === 2 && P[0][0] === P[1][0]) fronts.push([P[0][0], P[0][1], P[0][2], P[1][1], P[1][2]]); else for (const q of P) fronts.push([q[0], q[1], q[2], x, y]);
    }
  }
  hooks.over = (c, X, Y) => {
    if (WM.group !== 'own' || !side.querySelector('[data-crest]')) return;
    const now = Date.now(); const names = String(WM.base?.landAt); if (now - at > 500 || names !== named) { at = now; named = names; measure(); }
    for (const [t, color, wide] of [['war', '#b01e16', 5], ['rival', '#d68022', 3.5]]) {
      const F = fronts.filter(f => f[0] === t); if (!F.length) continue;
      for (const [s, l] of [['rgba(255,244,214,.85)', wide + 3], [color, wide]]) { c.strokeStyle = s; c.lineWidth = l; c.beginPath(); for (const [, a, b, d, e] of F) { c.moveTo(X(a), Y(b)); c.lineTo(X(d), Y(e)); } c.stroke(); }
    }
    const size = Math.max(22, Math.min(40, (X(MAP.MW) - X(0)) * 0.05));
    for (const [x, y, url] of pins) { const im = pic(url); if (im.complete && im.naturalWidth) c.drawImage(im, X(x) - size / 2, Y(y) - size * 0.58, size, size * 1.16); }
  };
})();
