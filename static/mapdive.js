/* Вход в место прямо с карты мира: приблизили до предела — вокруг места кольцо «Ещё ближе — войти»; та же кнопка есть на карточке.
   Место, которое уже нарисовано, открывается своей картой или полем. Остальные строятся тут же, случайные, но всегда одинаковые:
   что строить, говорит сервер (turntables/map_dive.py), рисуют те же файлы, что и редакторы (static/townmap, static/plan).
   «Оставить» и «Изменить» записывают место в кампанию. Работает поверх window.CampMap; выход отдалением — static/mapup.js. */
(() => {
  'use strict';
  const CM = window.CampMap;
  if (!CM || !window.MapUp) return;
  const wrap = CM.wrap, stage = wrap.querySelector('.cm-stage'), pz = CM.pz, esc = CM.esc, ic = CM.ic, cfg = JSON.parse(wrap.dataset.dive || 'null');
  const NEAR = 0.55;                          // с какой доли предельного приближения видно кольцо
  const calm = () => PanZoom.reduced(), sleep = ms => new Promise(r => setTimeout(r, ms)), byId = id => CM.data().places.find(p => p.id === id);
  const leads = p => !!p.goto && /^(map|field):/.test(p.goto.to), can = p => (cfg && p.dive) || leads(p);
  let view = null, busy = false, mouse = null;

  /* ---------- кольцо ---------- */
  const ring = Object.assign(document.createElement('div'), { className: 'dip-ring', hidden: true });
  ring.innerHTML = '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46"/><circle class="go" cx="50" cy="50" r="46" pathLength="100"/></svg><button type="button"></button>';
  stage.append(ring);
  const say = ring.querySelector('button'); let cur = null, pushed = 0;
  const put = p => { ring.style.left = p.x * CM.W * pz.z + pz.tx + 'px'; ring.style.top = p.y * CM.H * pz.z + pz.ty + 'px'; };
  function aim() {
    if (busy) { if (cur) put(cur); return; }
    const top = pz.maxZ(), free = !view && CM.mode() === 'view' && !stage.matches('.picking, .cmp'); let best = null;
    if (free && pz.z >= top * NEAR) {
      const w = stage.clientWidth, h = stage.clientHeight, c = mouse || [w / 2, h / 2]; let lim = Math.min(w, h) * 0.32;
      for (const p of CM.data().places) if (can(p)) { const d = Math.hypot(p.x * CM.W * pz.z + pz.tx - c[0], p.y * CM.H * pz.z + pz.ty - c[1]); if (d < lim) { lim = d; best = p; } }
    }
    if ((best && best.id) !== (cur && cur.id)) pushed = 0;
    cur = best; ring.hidden = !best; if (!best) return;
    put(best); say.textContent = 'Ещё ближе — войти'; say.setAttribute('aria-label', 'Войти: ' + best.title);
    ring.style.setProperty('--k', Math.max(0.03, 0.6 * Math.min(1, Math.log(pz.z / (top * NEAR)) / -Math.log(NEAR)) + 0.4 * pushed));
  }
  stage.addEventListener('pointermove', e => { const r = stage.getBoundingClientRect(); mouse = e.pointerType === 'mouse' ? [e.clientX - r.left, e.clientY - r.top] : null; });
  stage.addEventListener('pointerleave', () => { mouse = null; });
  const closer = MapUp.push({ pz, done: () => cur && enter(cur.id), show(k) { pushed = k; if (!busy) aim(); } });
  CM.pasts.push((f, x, y, held) => { if (f > 1 && cur && !busy) closer.add(f, held); });
  CM.moves.push(aim); CM.draws.push(aim);
  say.addEventListener('click', () => cur && enter(cur.id));
  wrap.addEventListener('click', e => { const b = e.target.closest('[data-dip-in]'); if (b) enter(+b.dataset.dipIn); });

  /* ---------- построить ---------- */
  const got = {}, js = src => (got[src] = got[src] || new Promise((ok, no) => document.head.append(Object.assign(document.createElement('script'), { src, onload: ok, onerror: () => { delete got[src]; no(new Error(src)); } }))));
  async function need(kind) {
    if (kind === 'town') cfg.css.forEach(href => { if (!document.querySelector(`link[href="${href}"]`)) document.head.append(Object.assign(document.createElement('link'), { rel: 'stylesheet', href })); });
    for (const src of cfg[kind]) if (!(src.includes('townmap/town.js') && window.TOWN) && !(src.includes('townmap/draw.js') && window.TOWNS)) await js(src);
  }
  function build(s) {                         // редкое число не складывается в план — берём следующее, тоже всегда одно и то же
    let bad = null;
    for (let k = 0; k < 12; k++) try { const seed = s.seed + k * 7919, d = s.as === 'town' ? TOWN.make({ ...s.o, seed }) : PLAN.KINDS[s.kind].make({ ...PLAN.KINDS[s.kind].def, ...s.o, seed }); if (d) { d.title = s.title; return d; } } catch (e) { bad = e; }
    throw bad || new Error('план не сложился');
  }
  const sizeOf = f => Math.min(56, Math.max(20, Math.floor(Math.sqrt(9e6 / (f.W * f.H)))));
  const draw = (v, n) => (v.s.as === 'town' ? TOWNS.picture(v.d, v.s.style, 2560) : PLAN.paint(v.d.floors[n], v.d, { C: sizeOf(v.d.floors[n]), dark: 0.4 }));

  async function enter(id) {
    const p = byId(id); if (!p || !can(p) || busy || view) return;
    busy = true; closer.off(); CM.close(); cur = p; ring.hidden = false; ring.classList.add('wait'); say.textContent = leads(p) ? 'Открываю' : 'Строю место'; CM.fly(p.x, p.y, pz.maxZ());
    try {
      if (leads(p)) { await sleep(calm() ? 0 : 380); location.href = p.goto.url; return; }
      const r = await fetch(cfg.url + id, { credentials: 'same-origin' }); if (!r.ok) throw new Error('нет ответа');
      const s = await r.json(); await need(s.as); await sleep(calm() ? 0 : 320); const d = build(s), v = { p, s, d, n: d.o?.front || 0, kept: null }, cv = await draw(v, v.n);
      open(v, cv);
    } catch (e) { console.warn(e); if (window.Toast) Toast.error('Место не построилось. Попробуйте ещё раз.'); }
    busy = false; ring.classList.remove('wait'); aim();
  }

  /* ---------- место поверх карты ---------- */
  function open(v, cv) {
    const { p, s, d } = v, world = CM.data().title, floors = s.as === 'plan' && d.floors.length > 1 ? d.floors : [], el = document.createElement('section');
    el.className = 'dip k-' + p.kind; el.tabIndex = -1; el.setAttribute('aria-label', p.title);
    el.innerHTML = `<div class="dip-world"></div>
      <header class="dip-bar"><button type="button" class="btn btn-ghost btn-small" data-dip-out aria-label="Вернуться: ${esc(world)}">← <span>${esc(world)}</span></button><div><b>${esc(p.title)}</b><small data-dip-sub></small></div></header>
      ${floors.length ? `<nav class="dip-floors" aria-label="Этажи">${floors.map((f, i) => `<button type="button" data-dip-n="${i}" aria-pressed="${i === v.n}">${esc(f.name || 'Этаж ' + (i + 1))}</button>`).join('')}</nav>` : ''}
      <div class="dip-act"></div>
      <div class="cm-zoom"><button type="button" class="icon-btn" data-dip-z="1.4" aria-label="Приблизить">+</button><button type="button" class="icon-btn" data-dip-z="0.714" aria-label="Отдалить">−</button><button type="button" class="icon-btn" data-dip-z="0" aria-label="Место целиком" title="Место целиком">⤢</button></div>`;
    const inner = el.querySelector('.dip-world'); inner.append(cv); stage.append(el); v.el = el; view = v; ring.hidden = true;
    v.pz = PanZoom(el, inner, { w: cv.width, h: cv.height, maxZ: 2, ignore: '.dip-bar, .dip-act, .dip-floors, .cm-zoom', onPast: (f, x, y, held) => v.out(f, x, y, held) });
    v.out = MapUp.out(el, v.pz, world, leave);
    for (const k of ['wheel', 'pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'keydown', 'contextmenu', 'mousedown']) el.addEventListener(k, e => { if (k === 'keydown' && e.key === 'Escape') leave(); e.stopPropagation(); });          // карта мира под местом не двигается
    el.addEventListener('click', e => {
      const b = e.target.closest('button'); if (!b) return; const a = b.dataset;
      if ('dipOut' in a) leave(); else if (a.dipZ) { if (+a.dipZ) v.pz.zoomAt(+a.dipZ, null, null, true); else v.pz.fit(true); }
      else if (a.dipN) floor(v, +a.dipN); else if ('dipKeep' in a) keep(v, b); else if ('dipEdit' in a) edit(v, b);
    });
    shape(v, cv); acts(v); v.pz.fit(); el.focus({ preventScroll: true });
    const r = stage.getBoundingClientRect(); if (r.top < 0 || r.bottom > innerHeight - 70) stage.scrollIntoView({ block: 'center', behavior: calm() ? 'auto' : 'smooth' });          // кнопки места — внизу, они должны быть видны
    if (!calm()) el.animate([{ clipPath: 'circle(3.6rem at 50% 50%)' }, { clipPath: 'circle(75% at 50% 50%)' }], { duration: 620, easing: 'cubic-bezier(.3, 0, .2, 1)' });
    if (!calm()) cv.animate([{ transform: 'scale(1.5)' }, { transform: 'none' }], { duration: 760, easing: 'cubic-bezier(.2, .7, .2, 1)' });
    history.pushState({ dip: p.id }, '', '#in=' + p.id);
  }
  const shape = (v, cv) => { const w = v.el.querySelector('.dip-world'); w.style.width = cv.width + 'px'; w.style.height = cv.height + 'px'; };
  async function floor(v, n) {
    if (n === v.n) return; v.n = n; v.el.querySelectorAll('[data-dip-n]').forEach(b => b.setAttribute('aria-pressed', +b.dataset.dipN === n));
    const cv = await draw(v, n); if (v.n !== n) return; v.el.querySelector('.dip-world').replaceChildren(cv); shape(v, cv); v.pz.size(cv.width, cv.height); v.pz.fit();
  }
  function acts(v) {
    const k = v.kept, where = v.s.as === 'town' ? 'карту' : 'поле';
    v.el.querySelector('[data-dip-sub]').textContent = v.p.kind_name + (k ? '. В кампании, игрокам закрыто' : '. Построено на пробу');
    v.el.querySelector('.dip-act').innerHTML = (k ? `<a class="btn" href="${esc(k.open)}">${ic(v.s.as === 'town' ? 'u-map' : 'u-grid')} Открыть ${where}</a>` : `<button type="button" class="btn" data-dip-keep>${ic('u-plus')} <span>Оставить<span class="dip-wide"> в кампании</span></span></button>`) +
      `<button type="button" class="btn btn-ghost" data-dip-edit>${ic('u-edit')} Изменить</button>`;
  }

  /* назад в мир: место сжимается туда, где стоит, карта чуть отъезжает — иначе кольцо сразу предложило бы войти снова */
  function shut() {
    const v = view; if (!v) return; view = null;
    const end = () => { v.el.remove(); aim(); }; CM.fly(v.p.x, v.p.y, pz.maxZ() * NEAR * 0.8);
    if (calm()) return end(); v.el.style.pointerEvents = 'none';
    v.el.animate([{ clipPath: 'circle(75% at 50% 50%)', opacity: 1 }, { clipPath: 'circle(2rem at 50% 50%)', opacity: 0.9 }], { duration: 420, easing: 'cubic-bezier(.4, 0, .7, .4)', fill: 'forwards' }).onfinish = end;
  }
  const leave = () => { if (view) history.back(); };
  addEventListener('pageshow', e => { if (e.persisted && busy) { busy = false; ring.classList.remove('wait'); aim(); } });          // вернулись «Назад» из города: страница из памяти браузера, кольцо больше не занято
  addEventListener('popstate', () => { if (view && !(history.state && history.state.dip)) shut(); });

  /* ---------- записать в кампанию ---------- */
  const zip = s => new Response(new Blob([s]).stream().pipeThrough(new CompressionStream('gzip'))).blob(), blob = cv => new Promise(r => cv.toBlob(r, 'image/webp', 0.93));
  async function post(url, fields) {
    const f = new FormData(); f.append('csrf_token', wrap.dataset.csrf); for (const [k, x, name] of fields) name ? f.append(k, x, name) : f.append(k, x);
    const j = await (await fetch(url, { method: 'POST', body: f, credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } })).json(); if (!j.ok) throw new Error(j.error || ''); return j;
  }
  async function town(v) {                    // вывески и жильцы — как у нового города из редактора
    const { s, d } = v, own = new Set(['house', 'barn', 'ruin']), L = d.b.filter(b => !own.has(b.k)), ward = b => { const m = TOWN.mid(b.p); return d.blocks.find(q => TOWN.inside(q.p, ...m))?.k || ''; };
    const folk = L.length ? (await post(s.folk, [['items', JSON.stringify(L.map(b => ({ k: b.k, d: ward(b) })))], ['used', '[]'], ['folk', 'mix'], ['land', TOWN.SIZES[d.size]?.homes ? 1 : 0]])).houses : []; let uid = 0;
    const places = L.map((b, i) => { const c = TOWN.center(b.p); return { id: --uid, spot: b.i, house: b.k, kind: 'poi', title: folk[i].title, x: c[0] / d.W, y: c[1] / d.H, hidden: 0, people: folk[i].people.map(q => ({ id: --uid, name: q.name, who: q.who, hidden: 1 })) }; });
    TOWNS.clearNames(d, places.map(q => [q.x * d.W, q.y * d.H])); const { places: _, ties: __, ...bare } = d;
    const j = await post(s.create, [['title', s.title], ['style', s.style], ['known', '[]'], ['ties', '[]'], ['place', s.id], ['places', JSON.stringify(places)], ['town', await zip(JSON.stringify(bare)), 'town.town']]);
    post(j.picture, [['sig', j.sig], ['file', await blob(await TOWNS.picture(d, s.style, 3200)), 'map']]).catch(() => {});          // не дошла — экран «Карта» нарисует её сам
    return { open: j.back, edit: j.draw };
  }
  async function plan(v) {
    const { s, d } = v, pics = [], fields = d.floors.map(f => PLAN.field(f, d)), whole = f => Math.min(70, Math.max(28, Math.floor(Math.sqrt(15e6 / (f.W * f.H)))));
    for (const [i, f] of d.floors.entries()) { await sleep(0); pics.push(['pic' + i, await blob(PLAN.paint(f, d, { C: whole(f), dark: 0.4 })), 'map.webp']); }
    const j = await post(s.create, [['title', s.title], ['rev', 0], ['fields', JSON.stringify(fields)], ['plan', await zip(JSON.stringify(d)), 'plan.plan'], ['settle', 1], ['place', s.id], ...s.want.map(k => [k, 1]), ...pics]);
    return { open: j.url, edit: j.edit };
  }
  async function keep(v, b) {
    if (v.kept) return v.kept; if (v.busy) return null; v.busy = true; const was = b.innerHTML; b.disabled = true; b.textContent = 'Записываю';
    try {
      v.kept = await (v.s.as === 'town' ? town(v) : plan(v)); acts(v);
      const r = await fetch(JSON.parse(wrap.dataset.urls).data, { credentials: 'same-origin', cache: 'no-store' }); if (r.ok) CM.set(await r.json());
      if (window.Toast) Toast.ok('Место в кампании. Игроки увидят его, когда вы откроете.');
    } catch (e) { b.disabled = false; b.innerHTML = was; if (window.Toast) Toast.error(e.message || 'Не записалось. Попробуйте ещё раз.'); }
    v.busy = false; return v.kept;
  }
  async function edit(v, b) { const k = await keep(v, b); if (k) location.href = k.edit; }

  /* ---------- пришли по ссылке: из места в мир (#at=) или сразу внутрь (#in=) ---------- */
  const img = wrap.querySelector('.cm-img'), [, how, num] = /^#(at|in)=(\d+)$/.exec(location.hash) || [];
  function arrive() {
    const p = byId(+num); history.replaceState(null, '', location.pathname + location.search); if (!p) return;
    if (how === 'in' && p.dive) { enter(p.id); return; }
    pz.flyTo(p.x * CM.W, p.y * CM.H, pz.maxZ(), false); requestAnimationFrame(() => requestAnimationFrame(() => CM.fly(p.x, p.y, pz.maxZ() * NEAR * 0.8)));
  }
  if (how) { if (img.complete) arrive(); else img.addEventListener('load', arrive, { once: true }); }
})();
