/* Экран «Карта» у Мастера, когда открыт город (turntables/town_map.py): нажатие на любой дом открывает его карточку, а если
   в доме ещё никого нет — сайт придумывает жильцов и запоминает. Поиск мест находит и жителей. Устаревшую картинку
   (переименовали город) перерисовываем здесь же. Дома и рисование — те же файлы, что у редактора. */
(() => {
  'use strict';
  const wrap = document.querySelector('[data-cm][data-town]');
  if (!wrap || !window.CampMap) return;
  const P = JSON.parse(wrap.dataset.town), CM = CampMap, W = CM.W, H = CM.H, esc = CM.esc;
  const js = src => new Promise((ok, no) => document.head.append(Object.assign(document.createElement('script'), { src, onload: ok, onerror: no })));
  let w = null, rev = 0, busy = false, tried = '', drawer = null, waiting = false;
  let going = null; const load = () => going || (going = fetchTown().finally(() => { going = null; }));
  async function fetchTown() {
    if (!window.TOWN) await js(P.js[0]);
    const t = CM.data().town, r = await fetch(t.data, { credentials: 'same-origin', cache: 'no-store' }); if (!r.ok) return null;
    rev = +r.headers.get('X-Town-Rev'); w = TOWN.open(await r.json()); return w;
  }
  const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg'), mark = document.createElementNS(ns, 'path');
  svg.setAttribute('class', 'cm-svg cm-house'); svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('aria-hidden', 'true'); svg.append(mark); CM.pins.before(svg);
  const shape = b => mark.setAttribute('d', b ? TOWN.parts(b).map(p => 'M' + p.map(q => (q[0] / w.W * W).toFixed(1) + ' ' + (q[1] / w.H * H).toFixed(1)).join('L') + 'Z').join('') : '');
  const at = f => w && TOWN.houseAt(w, f.x * w.W, f.y * w.H, matchMedia('(pointer: coarse)').matches ? 7 : 2);
  window.CMTown = {
    town: async () => w || load(), pen: async () => { if (!w) await load(); await pen(); return w; }, js, name: b => w.places.find(q => q.spot === b.i)?.title || TOWN.KINDS[b.k][0],
    tap(f) {                                 // нажали мимо меток: дом ли это
      if (!w) { if (!waiting) { waiting = true; load().then(() => { waiting = false; if (w) CMTown.tap(f); }, () => { waiting = false; }); } return true; }      // нажали раньше, чем город загрузился
      const b = at(f); if (!b) { shape(null); return false; }
      const p = CM.data().places.find(q => q.spot === b.i); shape(b); if (p) { CM.open(p); return true; }
      if (waiting) return true; waiting = true;
      CM.post(CM.data().town.house, { act: 'fill', spot: b.i }).then(j => { waiting = false; if (j && j.card) { note(j.card); CM.open(j.card); } }, () => { waiting = false; }); return true;
    },
  };
  /* «На ТВ»: показать дом на телевизоре; p — карточка места, пусто — вернуть всю карту */
  CMTown.tv = async p => {
    const url = CM.data().town.fly; if (!p) return CM.post(url, { act: 'off' }); const q = w || await load(), b = q && p.spot ? q.b.find(v => v.i === p.spot) : null, L = b ? TOWN.parts(b) : [], c = b ? TOWN.center(b.p) : [p.x * q.W, p.y * q.H], B = b ? TOWN.box(b.p) : [0, 0, 20, 20];
    const j = await CM.post(url, { act: 'on', x: c[0] / q.W, y: c[1] / q.H, z: q.W / Math.max(260, (B[2] - B[0]) * 5, (B[3] - B[1]) * 9), spot: p.spot || 0, id: p.id || 0, shape: JSON.stringify(L.map(r => r.map(v => [+(v[0] / q.W).toFixed(5), +(v[1] / q.H).toFixed(5)]))) }); if (j) run(); return j;
  };
  CMTown.show = (x, y) => { CM.fly(x, y, Math.max(CM.pz.z, 1)); setTimeout(() => CMTown.tap({ x, y }), 380); };      // подлететь к дому и открыть его карточку
  function note(card) {                      // новых жильцов видит и поиск
    if (!w || !w.places) return; const old = w.places.find(q => q.id === card.id), n = { id: card.id, x: card.x, y: card.y, title: card.title, spot: card.spot, house: card.house, people: card.people || [] }; if (old) Object.assign(old, n); else w.places.push(n);
  }
  CMTown.note = note;
  let last = null;
  wrap.querySelector('.cm-stage').addEventListener('pointermove', e => {
    if (e.pointerType !== 'mouse' || CM.mode() !== 'view' || wrap.querySelector('.cm-pop')) return;
    const r = CM.world.getBoundingClientRect(), b = e.target.closest('.cm-pin, .cm-zoom, .cm-tools') ? null : at({ x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height }); if (b === last) return; last = b; shape(b); wrap.querySelector('.cm-stage').style.cursor = b ? 'pointer' : '';
  });
  /* жители в поиске мест */
  wrap.addEventListener('input', e => {
    if (!e.target.matches('[data-cm-q]') || !w || !w.places) return; const q = e.target.value.trim().toLowerCase(); if (q.length < 2) return;
    const shown = new Set(CM.data().places.map(p => p.id)), ul = wrap.querySelector('[data-cm-plist]'), L = [];
    for (const p of w.places) { if (shown.has(p.id)) continue; for (const h of p.people) if ((h.name + ' ' + h.who).toLowerCase().includes(q)) { L.push([p, h]); break; } if (L.length > 30) break; }
    if (!L.length) return; if (!ul.querySelector('button')) ul.innerHTML = '';
    ul.insertAdjacentHTML('beforeend', L.map(([p, h]) => `<li><button type="button" class="cm-li k-house" data-town-go="${p.spot}"><span class="cm-li-ic">${CM.ic('u-user')}</span><span><b>${esc(h.name)}</b><small>${esc(h.who || p.title)}</small></span></button></li>`).join(''));
  });
  wrap.addEventListener('click', e => {
    const g = e.target.closest('[data-town-go]'); if (!g) return; const b = w.b.find(q => q.i === +g.dataset.townGo); if (!b) return; const c = TOWN.center(b.p); CMTown.show(c[0] / w.W, c[1] / w.H);
  });
  const pen = async () => { if (!drawer) { P.css.forEach(h => document.head.append(Object.assign(document.createElement('link'), { rel: 'stylesheet', href: h }))); drawer = js(P.js[1]).then(() => js(P.js[3])); } await drawer; w.title = CM.data().title; };
  /* нарисовать город и отослать картинку; look — день, вечер или ночь («+ev» — с бедой или праздником), rect — только этот кусок, крупно (подлёт на телевизоре) */
  async function send(url, sig, look, rect) {
    await pen(); const id = CM.data().town.style, [part, e] = look.split('+'), ev = e ? CM.data().town.ev : null, cv = rect ? await TOWNS.closeup(w, id, rect, 2560, part, ev) : await TOWNS.picture(w, id, W, part, ev), f = new FormData(); if (rect) f.append('act', 'pic'); f.append('csrf_token', wrap.dataset.csrf); f.append('sig', sig); f.append('k', look); f.append('file', await new Promise(ok => cv.toBlob(ok, 'image/webp', 0.93)), 'map');
    const j = await (await fetch(url, { method: 'POST', body: f, headers: { 'X-Requested-With': 'fetch' } })).json(); if (j.ok) CM.set(await (await fetch(JSON.parse(wrap.dataset.urls).data, { credentials: 'same-origin', cache: 'no-store' })).json());
  }
  const drawn = new Set();                   // вечерние и ночные картинки, которые уже пробовали нарисовать
  async function run() {
    const t = CM.data().town; if (busy || !t || document.hidden) return; const more = t.now.need.find(q => !drawn.has(q.sig)), near = t.focus && t.focus.need && !drawn.has(t.focus.need) ? t.focus : null;
    if (w && rev === t.rev && (!t.stale || tried === t.sig) && !more && !near) return; busy = true;
    try {
      if (!w || rev !== t.rev) await load();
      if (w && near && rev === t.rev) { drawn.add(near.need); await send(t.fly, near.need, t.now.stage + (t.ev ? '+ev' : ''), near.rect); }
      else if (w && t.stale && tried !== t.sig) {
        tried = t.sig; await send(t.picture, t.sig, 'day');
      } else if (w && more && rev === t.rev) { drawn.add(more.sig); await send(t.now.picture, more.sig, more.k); }
    } catch (_) { /* нет связи: попробуем в следующий раз */ } finally { busy = false; }
  }
  run(); setInterval(run, 1500);
})();
