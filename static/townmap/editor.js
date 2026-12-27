/* Редактор города и деревни (templates/town_editor.html): инструменты, холст, отмена, сохранение, жильцы.
   Поселение меняют функции из town.js и gen.js, рисует draw.js. Каркас тот же, что у карты мира (static/worldmap/editor.js):
   холст .wm-map — весь город, .wm-near — резкий кусок поверх, когда приблизили, .wm-over — рамки и ручки в точках экрана.
   Палец рисует, два пальца двигают и приближают; мышь: средняя и правая кнопки, колесо, пробел.
   Сохраняется само: через полторы секунды после правки — город, места и жильцы, в простое — картинка для игроков.
   Начало («размер, вода, стены») — start.js, он пользуется window.TM. */
(() => {
  'use strict';
  const root = document.querySelector('[data-tm]');
  if (!root) return;
  const T = window.TOWN, D = window.TOWNS, { clamp, dist, lerp, mid, KINDS } = T, MW = 1600, MH = 1000;
  const cfg = JSON.parse(root.querySelector('[data-tm-cfg]').textContent), $ = s => root.querySelector(s);
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const plural = (n, a, b, c) => ((n %= 100), n > 10 && n < 20 ? c : n % 10 === 1 ? a : n % 10 > 1 && n % 10 < 5 ? b : c), spaced = n => String(n).replace(/\B(?=(\d{3})+$)/g, ' ');
  const svg = p => `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`, ic = k => `<svg class="ic" aria-hidden="true"><use href="${cfg.icons}#${k}"/></svg>`;
  const PRIVATE = new Set(['house', 'barn', 'ruin']);                       // дом видит только Мастер, у остальных вывеска на виду

  /* ---------- разделы и инструменты ---------- */
  const ICON = {
    town: '<path d="M3 20V9l4-3 4 3v11M11 20V6l5-3 5 3v14zM3 20h18"/><path d="M7 12v1.500M15 9v1.500M18 9v1.500M15 14v1.500M18 14v1.500"/>'.replaceAll('500', '5'),
    b: '<path d="M4 11 12 4l8 7"/><path d="M6 9.500V20h12V9.500M10 20v-5h4v5"/>'.replaceAll('500', '5'),
    road: '<path d="M8 3 4 21M16 3l4 18"/><path d="M12 4v2.500M12 10v3M12 16.500V20"/>'.replaceAll('500', '5'),
    ward: '<path d="M4 7 11 3l9 4-1 10-8 4-7-5z"/><path d="M8.500 9.500h3v3h-3zM13.500 12h2.500v2.500h-2.500z"/>'.replaceAll('500', '5'),
    wall: '<path d="M4 20V7h3v2h3V7h4v2h3V7h3v13z"/><path d="M10 20v-4a2 2 0 0 1 4 0v4"/>',
    water: '<path d="M3 8c3-2.500 6-2.500 9 0s6 2.500 9 0M3 13c3-2.500 6-2.500 9 0s6 2.500 9 0M3 18c3-2.500 6-2.500 9 0s6 2.500 9 0"/>'.replaceAll('500', '5'),
    green: '<path d="M12 21v-7"/><circle cx="12" cy="9" r="6"/><path d="M9.500 9.500 12 12l2.500-3.500"/>'.replaceAll('500', '5'),
    prop: '<ellipse cx="12" cy="13" rx="7" ry="3"/><path d="M5 13v4c0 1.700 3 3 7 3s7-1.300 7-3v-4M7 11V5h10v6M12 5v7"/>'.replaceAll('00 ', ' ').replaceAll('00-', '-'),
    name: '<path d="M4 19 10 5h1l6 14M6.2 14h8.6"/><path d="M19 8v11M17 8h4M17 19h4"/>',
    mark: '<path d="M12 21s-6.500-6-6.500-11a6.500 6.500 0 0 1 13 0c0 5-6.500 11-6.500 11z"/><circle cx="12" cy="10" r="2.300"/>'.replaceAll('500', '5').replace('300', '3'),
    folk: '<circle cx="9" cy="8" r="3.200"/><path d="M3 20c0-3.800 2.600-6 6-6s6 2.200 6 6"/><circle cx="17" cy="9" r="2.400"/><path d="M17 14c2.500 0 4 1.700 4 4.500"/>'.replace(/(\d)00/g, '$1'),
  };
  const GROUPS = [
    ['town', 'Город', []],
    ['b', 'Дома', [['pick', 'Выбрать'], ...Object.entries(T.SHAPES).map(([k, v]) => ['b:' + k, v[0]]), ['row', 'Ряд домов'], ['raze', 'Снести']]],
    ['road', 'Улицы', [['road:main', 'Главная'], ['road:road', 'Дорога'], ['road:lane', 'Переулок'], ['road:path', 'Тропа']]],
    ['ward', 'Кварталы', [['ward:craft', 'Обычный'], ['ward:trade', 'Торговый'], ['ward:rich', 'Богатый'], ['ward:poor', 'Бедный'], ['ward:market', 'Площадь'], ['ward:park', 'Сад'], ['ward:grave', 'Кладбище'], ['ward:none', 'Пустырь']]],
    ['wall', 'Стены', [['wall:stone', 'Каменная стена'], ['wall:wood', 'Частокол']]],
    ['water', 'Вода', [['river', 'Река'], ['lake', 'Озеро'], ['prop:pier', 'Причал'], ['prop:boat', 'Лодка']]],
    ['green', 'Зелень', [['tree', 'Деревья'], ['clear', 'Вырубить'], ['field:wheat', 'Поле'], ['field:plow', 'Пашня'], ['field:pasture', 'Луг'], ['field:orchard', 'Фруктовый сад'], ['field:garden', 'Огород']]],
    ['prop', 'Предметы', [['prop:well', 'Колодец'], ['prop:fountain', 'Фонтан'], ['prop:stall', 'Лоток'], ['prop:statue', 'Статуя'], ['prop:fire', 'Костёр'], ['prop:cart', 'Телега'], ['prop:hay', 'Стог'], ['prop:pond', 'Пруд'], ['prop:tomb', 'Могила']]],
    ['name', 'Подписи', [['name:ward', 'Район'], ['name:place', 'Место'], ['name:water', 'Вода'], ['street', 'Улица']]],
    ['mark', 'Метки', Object.entries(cfg.kinds).filter(([k]) => !['city', 'village'].includes(k)).map(([k, v]) => ['mark:' + k, v[0]])],
    ['folk', 'Жители', []],
  ];
  const HINT = {
    town: 'Нажмите на дом, чтобы узнать, кто в нём живёт.', folk: 'Нажмите на дом, чтобы узнать, кто в нём живёт.', pick: 'Нажмите на дом, чтобы открыть его. Потяните, чтобы передвинуть.', b: 'Нажмите на свободное место. Готовый дом открывается нажатием.',
    row: 'Проведите линию, и вдоль неё встанут дома.', raze: 'Проведите по домам, которые нужно убрать.', road: 'Проведите улицу. Дома расступятся сами. Нажмите на готовую, чтобы изменить её.', ward: 'Обведите место, и сайт застроит его.', 'ward:none': 'Обведите место: дома и деревья с него исчезнут.',
    'ward:market': 'Обведите место: получится площадь с лотками.', wall: 'Проведите стену. Замкните её, и город будет окружён. Ворота встанут там, где её пересекает улица.', river: 'Проведите русло. Мосты встанут там, где его пересекает улица.', lake: 'Обведите озеро.', 'prop:pier': 'Нажмите у берега.', tree: 'Деревья не растут на домах, улицах и воде.', clear: 'Убирает деревья.', field: 'Обведите поле.', prop: 'Нажмите на карту. Готовое можно потянуть или открыть нажатием.',
    name: 'Нажмите, где нужна подпись. Готовую можно потянуть или открыть нажатием.', street: 'Нажмите на улицу и впишите её название.', mark: 'Нажмите на карту. Готовую метку можно потянуть или открыть нажатием.',
  };

  /* ---------- состояние ---------- */
  let w = Object.assign(T.blank(), { places: [] }), K = MW / w.W, style = cfg.style, grp = 'b', tool = 'pick', hand = false, space = false, pen = false, ready = false;
  let hist = [], redo = [], sel = null, cur = null, act = null, lifted = null, known = [], rev = cfg.rev, uid = -1, open1 = -1;
  const lastTool = {}, size = { tree: 34, clear: 34, raze: 12, river: 26 }, real = { place: {}, folk: {} };        // real — какие номера сайт дал новым местам и жильцам
  const stage = $('[data-wm-stage]'), mapCv = $('.wm-map'), nearCv = $('.wm-near'), overCv = $('.wm-over'), oc = overCv.getContext('2d'), pop = $('[data-wm-pop]'), side = $('[data-wm-side]'), hint = $('[data-wm-hint]'), pins = $('.tm-pins');
  const dpr = () => Math.min(2.5, window.devicePixelRatio || 1);
  let S = 1, near = null, fitted = true;     // S — точек холста на шаг карты; near — {S, x0, y0, x1, y1}

  /* ---------- вид ---------- */
  let thin = null;
  const pz = PanZoom(stage, $('.wm-world'), { w: MW, h: MH, maxZ: 14, minF: 0.6, loose: 0.1, ignore: '.wm-pop, .wm-side, .wm-zoom', keys: true, canDrag: e => hand || space || (pen && e.pointerType === 'touch'), onApply: () => { stage.classList.toggle('tm-close', pz.z * K > 1.2); thin?.(); over(); sharpen(); }, onUser: () => { fitted = false; } });
  const X = x => x * K * pz.z + pz.tx, Y = y => y * K * pz.z + pz.ty, reach = px => px / pz.z / K;
  const fit = anim => {
    const o = stage.querySelector('.wm-side:not([hidden])'), low = o && o.offsetWidth > stage.clientWidth * 0.6, W = stage.clientWidth - (o && !low ? o.offsetWidth + 8 : 0), H = stage.clientHeight - (low ? o.offsetHeight + 8 : 0), z0 = Math.min(W / MW, H / MH) * 0.985, tight = !low && (H - MH * z0) / 2 < (o ? 60 : 210) && W > 640;
    const z = tight ? Math.min((W - 72) / MW, (H - 60) / MH) : z0;                      // подсказка и кнопки масштаба — рядом с картой, не поверх
    pz.set(z, tight ? Math.max(8, (W - 64 - MW * z) / 2) : (W - MW * z) / 2, tight ? Math.max(8, (H - 52 - MH * z) / 2) : (H - MH * z) / 2, anim); fitted = true;
  };
  function makeBase() { const s = clamp(Math.min(stage.clientWidth / MW, stage.clientHeight / MH) * dpr(), 0.8, 1.5), W = Math.round(MW * s); if (Math.abs(mapCv.width - W) > 160) { mapCv.width = W; mapCv.height = Math.round(MH * s); } S = mapCv.width / w.W; }
  function draw(cv, s, ox, oy, box) {        // кусок города на холст: box в шагах карты, ox, oy — что в углу холста
    const c = cv.getContext('2d'), all = w.b, snap = (v, o, f) => f((v - o) * s) / s + o, x0 = Math.max(ox, snap(box[0], ox, Math.floor)), y0 = Math.max(oy, snap(box[1], oy, Math.floor)), x1 = Math.min(ox + cv.width / s, snap(box[2], ox, Math.ceil)), y1 = Math.min(oy + cv.height / s, snap(box[3], oy, Math.ceil)); if (x1 <= x0 || y1 <= y0) return;
    if (lifted) w.b = all.filter(b => b !== lifted);
    c.setTransform(1, 0, 0, 1, 0, 0); D.paint(c, w, style, { S: s, x0, y0, x1, y1, ox, oy }); w.b = all;
    if (w.o.decor !== 0) { c.save(); c.beginPath(); c.rect((x0 - ox) * s, (y0 - oy) * s, (x1 - x0) * s, (y1 - y0) * s); c.clip(); D.decor(c, w, style, Math.round(w.W * s), Math.round(w.H * s), [ox * s, oy * s]); c.restore(); }
  }
  const ALL = () => [0, 0, w.W, w.H], paintBase = b => draw(mapCv, S, 0, 0, b || ALL()), paintNear = b => near && draw(nearCv, near.S, near.x0, near.y0, b || ALL());
  let sharpT = 0;
  function sharpen(wait = 160) {
    clearTimeout(sharpT); if (!ready) return;
    if (pz.z * K * dpr() <= S * 1.2) { near = null; nearCv.hidden = true; return; }
    sharpT = setTimeout(() => {
      if (act || pz.busy()) return sharpen();
      const z = pz.z * K, m = 10 / z, x0 = clamp(-pz.tx / z - m, 0, w.W - 10), y0 = clamp(-pz.ty / z - m, 0, w.H - 10), x1 = clamp((stage.clientWidth - pz.tx) / z + m, x0 + 10, w.W), y1 = clamp((stage.clientHeight - pz.ty) / z + m, y0 + 10, w.H), s = Math.min(z * dpr(), Math.sqrt(3.2e6 / ((x1 - x0) * (y1 - y0))));
      if (s <= S * 1.1) { near = null; nearCv.hidden = true; return; }
      near = { S: s, x0, y0, x1, y1 }; nearCv.width = Math.max(1, Math.floor((x1 - x0) * s)); nearCv.height = Math.max(1, Math.floor((y1 - y0) * s)); paintNear();
      Object.assign(nearCv.style, { left: x0 * K + 'px', top: y0 * K + 'px', width: (nearCv.width / s) * K + 'px', height: (nearCv.height / s) * K + 'px' }); nearCv.hidden = false;
    }, wait);
  }
  /* перерисовать: без рамки — всё. Сперва то, что на экране, остальное следом */
  let want = null, wantT = 0;
  function redraw(box) {
    D.fresh(w); box = box || ALL(); want = want ? [Math.min(want[0], box[0]), Math.min(want[1], box[1]), Math.max(want[2], box[2]), Math.max(want[3], box[3])] : box;
    if (!wantT) wantT = requestAnimationFrame(() => { const b = want; want = null; wantT = 0; if (near) { paintNear(b); if (act) lag = lag ? [Math.min(lag[0], b[0]), Math.min(lag[1], b[1]), Math.max(lag[2], b[2]), Math.max(lag[3], b[3])] : b; else setTimeout(() => paintBase(b), 30); } else paintBase(b); over(); });
  }
  let lag = null;                            // что догнать на большом холсте после мазка
  const settle = () => { if (lag) { const b = lag; lag = null; setTimeout(() => paintBase(b), 30); } };
  const around = (L, m = 30) => { const b = T.box(L); return [b[0] - m, b[1] - m, b[2] + m, b[3] + m]; }, houseBox = b => around([b.p, ...(b.x || [])].flat(), 14);

  /* ---------- отмена ---------- */
  const buttons = () => { $('[data-wm-undo]').disabled = !hist.length; $('[data-wm-redo]').disabled = !redo.length; };
  const fresh = (map, id) => { while (map[id]) id = map[id]; return id; };
  const back = s => { w = JSON.parse(s); w.places.forEach(p => { p.id = fresh(real.place, p.id); p.people.forEach(q => (q.id = fresh(real.folk, q.id))); }); byHouse = null; K = MW / w.W; };
  function keep() { hist.push(JSON.stringify(w)); if (hist.length > 30) hist.shift(); redo = []; buttons(); }
  function step(a, b) {
    if (!a.length || act) return;
    b.push(JSON.stringify(w)); const W = w.W; back(a.pop()); close(); buttons(); name.value = w.title || ''; if (W !== w.W) { near = null; nearCv.hidden = true; makeBase(); fit(); }
    redraw(); pinsUp(); panel(); changed();
  }

  /* ---------- дома и места ---------- */
  let byHouse = null;
  const placeOf = b => { if (!byHouse) byHouse = new Map(w.places.filter(p => p.spot).map(p => [p.spot, p])); return byHouse.get(b.i); };
  function own(b) {                          // дом становится местом: появились вывеска, жильцы или заметка
    let p = placeOf(b); if (p) return p;
    p = { id: uid--, spot: b.i, house: b.k, title: KINDS[b.k][0], kind: 'poi', hidden: PRIVATE.has(b.k) ? 1 : 0, article: '', note: '', secret: '', goto: '', hours: '', people: [] }; w.places.push(p); byHouse.set(b.i, p); return p;
  }
  const homeOf = p => (p.spot ? w.b.find(b => b.i === p.spot) : null), at = p => { const b = homeOf(p); return b ? T.center(b.p) : [p.x, p.y]; };
  function bury(gone) { if (!gone.length) return gone; const ids = new Set(gone.map(b => b.i)), had = w.places.length; w.places = w.places.filter(p => !ids.has(p.spot)); byHouse = null; if (had !== w.places.length) pinsUp(); gone.forEach(b => rig(b, 1)); return gone; }
  function rig(b, off) {                     // крылья мельницы и водяное колесо ходят вместе с домом
    const m = mid(b.p), mine = q => (q.k === 'sails' || q.k === 'wheel') && dist([q.x, q.y], m) < 14; if (off || b.k !== 'mill') w.props = w.props.filter(q => !mine(q)); else if (!w.props.some(mine)) w.props.push({ k: 'sails', x: m[0], y: m[1], a: 0.4, s: 1 });
  }
  const wardOf = b => { const m = mid(b.p); return w.blocks.find(q => T.inside(q.p, ...m))?.k || ''; }, land = () => (T.SIZES[w.size]?.homes ? 1 : 0);
  async function invent(list, o = {}) {      // вывески и жильцы для домов: спрашиваем у сайта, он знает имена
    const f = new FormData(); f.append('csrf_token', cfg.csrf); f.append('items', JSON.stringify(list.map(b => ({ k: b.k, d: wardOf(b) })))); f.append('used', JSON.stringify(w.places.map(p => p.title).filter(Boolean).slice(0, 600))); f.append('folk', w.o.folk || 'mix'); f.append('land', land());
    const j = await post(cfg.folk, f).catch(() => ({ ok: false })); if (!j.ok) { say('Сайт не ответил. Попробуйте ещё раз.'); return false; }
    if (!o.kept) keep();
    list.forEach((b, i) => { const g = j.houses[i], p = own(b); if (o.title !== 0 && !PRIVATE.has(b.k) && (o.title || p.title === KINDS[b.k][0] || !p.title)) p.title = g.title; if (o.people !== 0 && (o.again || !p.people.length)) p.people = g.people.map(q => ({ id: uid--, name: q.name, who: q.who, hidden: 1 })); });
    pinsUp(); changed(); return true;
  }

  /* ---------- метки поверх карты: вывески, свои места, точки у заселённых домов ---------- */
  let pinT = 0;
  const plain = p => p.spot && PRIVATE.has(p.house) && p.title === KINDS[p.house][0];          // обычный дом без вывески
  function pinsUp() {
    cancelAnimationFrame(pinT); pinT = requestAnimationFrame(() => {
      pins.innerHTML = w.places.filter(p => !plain(p)).slice(0, 600).map(p => { const [x, y] = at(p); return `<span class="tm-pin k-${p.spot ? 'house' : esc(p.kind)}${p.hidden ? ' off' : ''}" data-p="${p.id}" style="left:${(x / w.W) * 100}%;top:${(y / w.H) * 100}%"><i>${ic(p.spot ? KINDS[p.house][1] : cfg.kinds[p.kind]?.[1] || 'u-pin')}</i><b>${esc(p.title)}</b></span>`; }).join('');
      (thin = thin || PanZoom.thin($('.wm-world'), '.tm-pin', 'b', 'i', () => over()))(true); over();
    });
  }

  /* ---------- сохранение ---------- */
  const state = (t, bad) => { const s = $('[data-wm-state]'); s.textContent = t; s.classList.toggle('bad', !!bad); };
  let dirty = false, saving = null, saveT = 0, picT = 0, sig = cfg.sig || '', drawn = cfg.fresh ? sig : '', stuck = false;
  function changed() { if (!ready || stuck) return; dirty = true; clearTimeout(saveT); clearTimeout(picT); state('Сохраняю…'); saveT = setTimeout(save, 1500); }
  const zip = async s => (window.CompressionStream ? new Response(new Blob([s]).stream().pipeThrough(new CompressionStream('gzip'))).blob() : new Blob([s]));
  const post = async (url, f) => { const r = await fetch(url, { method: 'POST', body: f, headers: { 'X-Requested-With': 'fetch' } }), j = await r.json().catch(() => ({ ok: false, error: 'Сайт не ответил. Карта осталась в этом окне.' })); return Object.assign(j, { status: r.status }); };
  const bare = () => { const { places, ties, ...q } = w; return q; };
  async function form() {
    const f = new FormData(), sent = {}; w.places = w.places.filter(p => !p.spot || homeOf(p));
    f.append('csrf_token', cfg.csrf); f.append('title', w.title || 'Новый город'); f.append('style', style); f.append('rev', rev); f.append('known', JSON.stringify(known)); if (cfg.place) f.append('place', cfg.place);
    f.append('places', JSON.stringify(w.places.map(p => { const [x, y] = at(p); sent[p.id] = p.people.filter(q => q.name.trim()); sent[p.id].forEach(q => { if (q.re) q.re = 2; }); return { id: p.id, x: x / w.W, y: y / w.H, title: p.title, kind: p.kind, hidden: p.hidden ? 1 : 0, article: p.article, note: p.note, secret: p.secret, goto: p.goto, hours: p.hours || '', spot: p.spot || 0, house: p.house || '', people: sent[p.id].map(q => ({ id: q.id, name: q.name, who: q.who, hidden: q.hidden ? 1 : 0, npc: q.npc || 0, rumor: q.rumor, truth: q.truth, re: q.re })) }; })));
    if (!cfg.mid) f.append('ties', JSON.stringify(w.ties || [])); f.append('town', await zip(JSON.stringify(bare())), 'town.town'); return [f, sent];
  }
  async function save() {
    if (saving) return saving; if (!dirty && cfg.mid) return true;
    clearTimeout(saveT); dirty = false; state('Сохраняю…');
    saving = (async () => {
      let j, sent;
      try { const [f, s] = await form(); sent = s; j = await post(cfg.mid ? cfg.save : cfg.create, f); } catch (_) { j = { ok: false, error: 'Нет связи с сайтом. Карта осталась в этом окне.' }; }
      if (!j.ok) { dirty = true; stuck = !!j.conflict; state(j.error || 'Не сохранилось', 1); if (!j.conflict) saveT = setTimeout(save, 8000); return false; }
      if (!cfg.mid) { for (const k of ['mid', 'data', 'save', 'picture', 'draw', 'npc', 'inside', 'back']) cfg[k] = j[k]; cfg.place = null; history.replaceState(null, '', j.draw); $('[data-wm-back]').href = j.back; }
      const was = {}; for (const k in j.ids) { real.place[k] = j.ids[k]; was[j.ids[k]] = k; }
      w.places.forEach(p => { p.id = fresh(real.place, p.id); });
      for (const pid in j.folk) (sent[was[pid] ?? pid] || []).forEach((q, i) => { const n = j.folk[pid][i]; if (n && n !== q.id) { real.folk[q.id] = n; q.id = n; } });
      for (const p of w.places) for (const q of p.people) { if (q.re === 2) delete q.re; if (j.rumors && j.rumors[q.id] && !q.re) [q.rumor, q.truth] = j.rumors[q.id]; } w.ties = j.ties || [];
      known = w.places.map(p => p.id).filter(k => k > 0); rev = j.rev; if (j.sig) sig = j.sig; state('Сохранено'); if (Object.keys(j.ids).length) pinsUp(); return true;
    })();
    const good = await saving; saving = null;
    if (good && dirty) saveT = setTimeout(save, 700); else if (good) { clearTimeout(picT); picT = setTimeout(picture, 6000); }
    return good;
  }
  async function picture() {                 // картинка для игроков, телевизора и экрана «Карта»
    if (!cfg.mid || !sig || drawn === sig) return true;
    const mine = sig, cv = await D.picture(w, style, cfg.size[0]), blob = await new Promise(r => cv.toBlob(r, 'image/webp', 0.93)), f = new FormData();
    f.append('csrf_token', cfg.csrf); f.append('sig', mine); f.append('file', blob, 'map'); const j = await post(cfg.picture, f).catch(() => ({ ok: false })); if (j.ok) drawn = mine; return j.ok;
  }
  window.addEventListener('beforeunload', e => { if (dirty || saving) e.preventDefault(); });
  const wait = (t, p) => { $('[data-wm-wait]').hidden = t == null; if (t != null) { $('[data-wm-wait-t]').textContent = t; $('[data-wm-wait-p]').value = p || 0; } };
  async function done(href) {
    close(); wait('Сохраняю карту', 0.2); while (saving) await saving;
    if (dirty || !cfg.mid) { dirty = true; if (!(await save())) return wait(null); }
    clearTimeout(picT); for (let k = 0; k < 3 && drawn !== sig; k++) { wait('Рисую картинку для игроков', 0.6); await new Promise(r => setTimeout(r, 40)); await picture(); }
    dirty = false; location.href = href?.() || cfg.back;
  }

  /* ---------- раздел и инструмент ---------- */
  const rail = $('[data-wm-rail]'), opts = $('[data-wm-opts]');
  rail.innerHTML = GROUPS.map(([k, n]) => `<button type="button" role="tab" data-g="${k}" aria-selected="${k === grp}">${svg(ICON[k])}<span>${n}</span></button>`).join('');
  const say = t => { hint.textContent = t; }, tip = () => say(HINT[tool] ?? HINT[tool.split(':')[0]] ?? HINT[grp] ?? '');
  function setGroup(k) {
    grp = k; const g = GROUPS.find(q => q[0] === k); tool = lastTool[k] || g[2][0]?.[0] || k; close();
    rail.querySelectorAll('button').forEach(b => { const on = b.dataset.g === k; b.setAttribute('aria-selected', on); if (on) b.scrollIntoView({ block: 'nearest', inline: 'nearest' }); });
    panel(); tip(); over(); if (fitted && ready) fit();
  }
  function setTool(t) { tool = t; lastTool[grp] = t; close(); panel(); tip(); over(); }
  const SIZED = { tree: ['Размер', 8, 120], clear: ['Размер', 8, 120], raze: ['Размер', 4, 80], river: ['Ширина', 8, 80] };
  function panel() {
    const g = GROUPS.find(q => q[0] === grp), z = SIZED[tool]; opts.hidden = !g[2].length;
    opts.innerHTML = g[2].length ? `<div class="wm-tools" role="radiogroup" aria-label="${g[1]}">${g[2].map(([k, n]) => `<button type="button" role="radio" data-t="${k}" aria-checked="${k === tool}">${n}</button>`).join('')}</div>` + (z ? `<div class="wm-sl"><label>${z[0]} <input type="range" data-wm-size min="${z[1]}" max="${z[2]}" value="${size[tool]}"></label></div>` : '') : '';
    const on = opts.querySelector('[aria-checked=true]'), row = opts.querySelector('.wm-tools'); if (on) row.scrollLeft = on.offsetLeft - row.offsetLeft - 60; aside();
  }
  opts.addEventListener('click', e => { const b = e.target.closest('[data-t]'); if (b) setTool(b.dataset.t); });
  let ring = 0, ringT = 0;
  opts.addEventListener('input', e => { if (e.target.matches('[data-wm-size]')) { size[tool] = +e.target.value; ring = 1; over(); clearTimeout(ringT); ringT = setTimeout(() => { ring = 0; over(); }, 700); } });
  rail.addEventListener('click', e => { const b = e.target.closest('[data-g]'); if (b) setGroup(b.dataset.g); });

  /* ---------- боковая панель: город, жители ---------- */
  const sw = (k, on, t) => `<label class="switch"><input type="checkbox" data-look="${k}" ${on ? 'checked' : ''}><span class="slider"></span> ${t}</label>`, many = () => w.places.reduce((n, p) => n + p.people.length, 0), races = () => `<label>Кто здесь живёт <select data-folk>${cfg.races.map(([k, n]) => `<option value="${k}"${(w.o.folk || 'mix') === k ? ' selected' : ''}>${n}</option>`).join('')}</select></label>`;
  let query = '';
  function aside() {
    side.hidden = grp !== 'town' && grp !== 'folk';
    const n = w.b.length, m = many();
    if (grp === 'town') side.innerHTML = `<h2>Город</h2><p class="wm-num"><b>${spaced(n)}</b> ${plural(n, 'дом', 'дома', 'домов')}, ширина карты ${spaced(Math.round((w.W * T.FT) / 50) * 50)} футов</p>
      <div class="wm-acts"><button type="button" class="btn wide" data-do="start">${ic('u-dice')} Построить другой</button></div>
      <div class="wm-sws">${sw('wards', w.wards.some(q => !q.off), 'Названия районов')}${sw('decor', w.o.decor !== 0, 'Рамка и название')}</div>
      ${MapFontPick.whole(w.o.font)}
      <h3>Забрать себе</h3><div class="wm-acts"><button type="button" class="btn btn-ghost" data-do="png">Картинка</button><button type="button" class="btn btn-ghost" data-do="file">Файл карты</button></div>`;
    if (grp === 'folk') {
      const empty = w.b.filter(b => b.k !== 'barn' && b.k !== 'ruin' && !placeOf(b)?.people.length), big = w.b.length > 1500;
      side.innerHTML = `<h2>Жители</h2><p class="wm-num"><b>${spaced(m)}</b> ${plural(m, 'житель', 'жителя', 'жителей')} с именами</p>${races()}
        ${empty.length ? `<div class="wm-acts"><button type="button" class="btn wide" data-do="settle">${ic('u-dice')} ${big ? 'Заселить заведения' : 'Заселить пустые дома'}</button></div>` : ''}
        <label>Найти <input type="search" data-q value="${esc(query)}" placeholder="Имя, занятие или вывеска" autocomplete="off"></label><ul class="tm-list" data-list></ul>`;
      list();
    }
  }
  function list() {
    const ul = side.querySelector('[data-list]'); if (!ul) return; const q = query.trim().toLowerCase(), L = [];
    for (const p of w.places) { if (!p.spot) continue; const hit = p.people.filter(h => q && (h.name + ' ' + h.who).toLowerCase().includes(q)); if (q ? hit.length || p.title.toLowerCase().includes(q) : !PRIVATE.has(p.house)) L.push([p, hit]); if (L.length > 80) break; }
    ul.innerHTML = L.map(([p, h]) => `<li><button type="button" data-go="${p.id}">${ic(KINDS[p.house][1])}<span><b>${esc(p.title)}</b><small>${esc((h.length ? h : p.people.slice(0, 1)).map(x => x.name + (x.who ? ', ' + x.who : '')).join('; ') || KINDS[p.house][0])}</small></span></button></li>`).join('') || `<li class="muted small">${q ? 'Никого не нашлось.' : 'Пока никого.'}</li>`;
  }
  side.addEventListener('input', e => { if (e.target.matches('[data-q]')) { query = e.target.value; list(); } });
  side.addEventListener('change', e => {
    const i = e.target; if (i.matches('[data-folk]')) { keep(); w.o.folk = i.value; changed(); }
    if (i.dataset.look) { keep(); if (i.dataset.look === 'decor') w.o.decor = i.checked ? 1 : 0; else w.wards.forEach(q => { if (i.checked) delete q.off; else q.off = 1; }); redraw(); changed(); }
  });
  side.addEventListener('click', e => { if (e.target.closest('[data-mf-font]')) return MapFontPick.open({ value: w.o.font || '', text: w.title, none: 'Как у стиля карты', done: async id => { await MapFonts.need([id]); keep(); if (id) w.o.font = id; else delete w.o.font; redraw(); changed(); aside(); } }); const g = e.target.closest('[data-go]'), b = e.target.closest('[data-do]'); if (g) { const p = w.places.find(q => q.id === +g.dataset.go), h = p && homeOf(p); if (h) visit(h); } if (b) doIt(b.dataset.do, b); });
  function visit(b) { const [x, y] = T.center(b.p), z = Math.max(pz.z, Math.min(14, 2.6 / K)), low = side.offsetWidth > stage.clientWidth * 0.6; fitted = false; pz.set(z, (stage.clientWidth - (low || side.hidden ? 0 : side.offsetWidth)) / 2 - x * K * z, stage.clientHeight / 2 - y * K * z, 350); open('house', b, x, y); }
  async function doIt(k, btn) {
    if (k === 'start') hooks.start?.();
    if (k === 'settle') { btn.disabled = true; const L = w.b.filter(b => b.k !== 'barn' && b.k !== 'ruin' && !placeOf(b)?.people.length && (w.b.length <= 1500 || !PRIVATE.has(b.k))); if (await invent(L)) { panel(); const m = many(); say(`Готово: ${spaced(m)} ${plural(m, 'житель', 'жителя', 'жителей')} с именами.`); } else btn.disabled = false; }
    if (k === 'png') { btn.disabled = true; const cv = await D.picture(w, style, 4800); give(await new Promise(r => cv.toBlob(r, 'image/png')), 'png'); btn.disabled = false; }
    if (k === 'file') give(await zip(JSON.stringify(Object.assign(bare(), { ties: w.ties || [], places: w.places.map(p => { const [x, y] = at(p); return { ...p, x, y, goto: '', people: p.people.map(({ npc, ...q }) => q) }; }) }))), 'town');
  }
  function give(blob, ext) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = (w.title || 'Город').replace(/[\\/:*?"<>|]+/g, ' ').trim() + '.' + ext; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); }

  /* ---------- карточка выбранного ---------- */
  function close() { if (sel) tidy(); sel = null; open1 = -1; if (!pop.hidden) { pop.hidden = true; over(); } }
  function tidy() {                          // пустых жильцов и пустые места не храним
    const p = sel.type === 'house' ? placeOf(sel.o) : null; if (!p) return; p.people = p.people.filter(q => q.name.trim()); if (!p.title.trim()) p.title = KINDS[p.house][0];
  }
  const kindOpts = k => Object.entries(KINDS).map(([q, v]) => `<option value="${q}"${q === k ? ' selected' : ''}>${v[0]}</option>`).join(''), segs = (key, L, v) => `<div class="wm-seg" role="group">${L.map(([k, n]) => `<button type="button" data-set="${key}:${k}" aria-pressed="${String(v) === String(k)}">${n}</button>`).join('')}</div>`;
  const row = (q, i) => i === open1 ? `<li class="on" data-i="${i}"><label>Имя <input data-w="name" maxlength="100" value="${esc(q.name)}" autocomplete="off"></label><label>Кто это <input data-w="who" maxlength="150" value="${esc(q.who)}" autocomplete="off"></label><label>Слух <textarea data-w="rumor" rows="3" maxlength="360">${esc(q.rumor || '')}</textarea></label><label class="switch"><input type="checkbox" data-w="truth" ${q.truth === 0 ? '' : 'checked'}><span class="slider"></span> Слух правдивый</label><div class="tm-row"><button type="button" class="linkbtn wm-kill" data-act="gone">Убрать</button>${q.npc ? `<a class="btn btn-ghost btn-small" href="/npc/${q.npc}" target="_blank" rel="noopener">Карточка НПС</a>` : '<button type="button" class="btn btn-ghost btn-small" data-act="npc">Завести НПС</button>'}</div></li>`
    : `<li data-i="${i}"><button type="button" class="tm-who" data-act="open"><b>${esc(q.name || 'Без имени')}</b><small>${esc(q.who)}</small></button>${q.rumor ? `<span class="tm-says" data-tip="${esc(q.rumor)}">${ic('u-chat')}</span>` : ''}<button type="button" class="icon-btn" data-act="eye" aria-pressed="${!q.hidden}" aria-label="Игроки знают" data-tip="${q.hidden ? 'Знаете только вы' : 'Игроки знают'}">${ic(q.hidden ? 'u-eye-off' : 'u-eye')}</button></li>`;
  const more = p => `<details class="tm-more"${p.note || p.secret || p.article || p.goto ? ' open' : ''}><summary>Заметки и ссылки</summary><label>Что видят игроки <textarea data-p="note" rows="2" maxlength="600">${esc(p.note)}</textarea></label><label>Тайна, только мне <textarea data-p="secret" rows="2" maxlength="1200">${esc(p.secret)}</textarea></label>
    <label>Открывает <select data-p="goto"><option value="">Ничего</option>${cfg.aims.filter(g => g[1].length).map(([n, L]) => `<optgroup label="${n}">${L.map(([k, t]) => `<option value="${k}"${p.goto === k ? ' selected' : ''}>${esc(t)}</option>`).join('')}</optgroup>`).join('')}</select></label><label>Статья вики <input data-p="article" list="wm-articles" maxlength="240" value="${esc(p.article)}" autocomplete="off"></label></details>`;
  /* часы работы дома: как обычно у такого вида, круглосуточно, закрыто или свои */
  const clock = v => (v === 'all' ? 'круглосуточно' : v ? v.split('-').map(h => `${h % 24}:00`).join('–') : 'не указаны'), hourSel = (i, v) => `<select data-hr="${i}" aria-label="${i ? 'До' : 'С'}">${Array.from({ length: 24 }, (_, h) => h + i).map(h => `<option value="${h}"${h === v ? ' selected' : ''}>${h % 24}:00</option>`).join('')}</select>`;
  const hours = (b, p) => { const v = p.hours || '', own = v.includes('-'), [x, y] = own ? v.split('-').map(Number) : []; return `<label>Часы работы <select data-hours>${[['', `Как обычно: ${clock(cfg.hours[b.k] || '')}`], ['all', 'Круглосуточно'], ['shut', 'Закрыто'], ['own', 'Свои']].map(([k, t]) => `<option value="${k}"${(own ? 'own' : v) === k ? ' selected' : ''}>${t}</option>`).join('')}</select></label>${own ? `<div class="tm-hours">${hourSel(0, x)}<span>–</span>${hourSel(1, y)}</div>` : ''}`; };
  const POP = {
    house: b => { const p = placeOf(b) || { title: KINDS[b.k][0], people: [], hidden: PRIVATE.has(b.k) ? 1 : 0, note: '', secret: '', article: '', goto: '' };
      return `<h2 class="sr-only">Дом</h2><label>Название <span class="tm-with"><input data-p="title" maxlength="100" value="${esc(p.title)}" autocomplete="off">${PRIVATE.has(b.k) ? '' : `<button type="button" class="icon-btn" data-act="title" aria-label="Придумать название" data-tip="Придумать название">${ic('u-dice')}</button>`}</span></label><label>Вид <select data-k>${kindOpts(b.k)}</select></label>
        <div class="tm-folk"><div class="tm-folk-h"><b>Люди</b><button type="button" class="btn btn-ghost btn-small" data-act="fill">${ic('u-dice')} ${p.people.length ? 'Другие' : 'Придумать'}</button><button type="button" class="btn btn-ghost btn-small" data-act="add">+ Свой</button></div>${p.people.length ? `<ul>${p.people.map(row).join('')}</ul>` : ''}</div>${hours(b, p)}
        <label class="switch"><input type="checkbox" data-p="hidden" ${p.hidden ? 'checked' : ''}><span class="slider"></span> Дом виден только мне</label><button type="button" class="btn btn-ghost btn-small" data-act="inside">${ic('u-door')} Изнутри</button>${more(p)}`; },
    mark: p => `<h2 class="sr-only">Метка</h2><label>Название <input data-p="title" maxlength="100" value="${esc(p.title)}" autocomplete="off"></label><label>Вид <select data-p="kind">${Object.entries(cfg.kinds).map(([k, v]) => `<option value="${k}"${k === p.kind ? ' selected' : ''}>${v[0]}</option>`).join('')}</select></label><label class="switch"><input type="checkbox" data-p="hidden" ${p.hidden ? 'checked' : ''}><span class="slider"></span> Видно только мне</label>${more(p)}`,
    road: r => `<h2>Улица</h2><label>Название <input data-f="t" maxlength="75" value="${esc(r.t)}" list="tm-streets" autocomplete="off"></label>${segs('k', [['main', 'Главная'], ['road', 'Дорога'], ['lane', 'Переулок'], ['path', 'Тропа']], r.k)}<label>Ширина <input type="range" data-f="w" min="2" max="26" step="0.5" value="${r.w}"></label>`,
    wall: v => `<h2>${v.k === 'wood' ? 'Частокол' : 'Стена'}</h2>${segs('k', [['stone', 'Камень'], ['wood', 'Частокол']], v.k)}${v.k === 'wood' ? '' : `<label>Толщина <input type="range" data-f="w" min="3" max="16" step="0.5" value="${v.w}"></label>`}`,
    water: v => (v.k === 'river' ? `<h2>Река</h2><label>Ширина <input type="range" data-f="w" min="6" max="90" value="${v.w}"></label>` : `<h2>${v.k === 'sea' ? 'Море' : 'Озеро'}</h2>`),
    field: () => '<h2>Поле</h2>',
    prop: q => `<h2>${esc(GROUPS.flatMap(g => g[2]).find(t => t[0] === 'prop:' + q.k)?.[1] || 'Предмет')}</h2><label>Повернуть <input type="range" data-f="a" min="-3.14" max="3.14" step="0.05" value="${q.a || 0}"></label>${'fountain boat pond pier'.includes(q.k) ? `<label>Размер <input type="range" data-f="s" ${q.k === 'pier' ? 'min="8" max="70" step="1"' : 'min="0.4" max="2.5" step="0.05"'} value="${q.s || 1}"></label>` : ''}`,
    name: n => `<h2>Подпись</h2><label>Текст <input data-f="t" maxlength="75" value="${esc(n.t)}" autocomplete="off"></label><label>Размер <input type="range" data-f="s" min="0.5" max="2.4" step="0.05" value="${n.s || 1}"></label>${w.names.includes(n) ? `<label>Повернуть <input type="range" data-f="a" min="-1.57" max="1.57" step="0.03" value="${n.a || 0}"></label>` : ''}${MapFontPick.fields(n)}`,
  };
  const KILL = { house: 'Снести', mark: 'Убрать', road: 'Убрать улицу', wall: 'Убрать', water: 'Засыпать', field: 'Убрать', prop: 'Убрать', name: 'Убрать' };
  function open(type, o, x, y, focus) {
    sel = { type, o, x, y, kept: false }; fill(); pop.hidden = false; pop.scrollTop = 0; putPop(); over();
    if (focus) { const i = pop.querySelector('input'); i.focus(); i.select(); }
  }
  function fill() { pop.innerHTML = POP[sel.type](sel.o) + `<div class="wm-pop-f"><button type="button" class="linkbtn wm-kill" data-act="kill">${KILL[sel.type]}</button><button type="button" class="btn btn-small" data-act="ok">Готово</button></div>`; }
  const refill = () => { const y = pop.scrollTop; fill(); pop.scrollTop = y; putPop(); };
  function putPop() {
    if (!sel || innerWidth <= 640) return;
    const W = pop.offsetWidth, H = pop.offsetHeight, x = X(sel.x), y = Y(sel.y), sW = stage.clientWidth - (side.hidden ? 0 : side.offsetWidth + 12), sh = stage.clientHeight, gap = sel.type === 'house' ? 46 + (dist(sel.o.p[0], sel.o.p[2] || sel.o.p[1]) / 2) * K * pz.z : sel.type === 'name' ? 24 + Math.abs(Math.cos(sel.o.a || 0)) * D.labelSize(w) * (sel.o.s || 1) * (sel.o.t || '').length * 0.29 * K * pz.z : 34, right = x + gap + W < sW - 8 || (x - gap - W < 8 && x < sW / 2);
    pop.style.left = clamp(right ? x + gap : x - gap - W, 8, Math.max(8, stage.clientWidth - W - 8)) + 'px'; pop.style.top = clamp(y - H / 2, 8, Math.max(8, sh - H - 8)) + 'px';
  }
  const edit = () => { if (sel && !sel.kept) { keep(); sel.kept = true; } };          // одна отмена на всю карточку
  const boxOf = (type, o) => (type === 'house' ? houseBox(o) : type === 'road' || type === 'wall' || type === 'water' || type === 'field' ? around(o.p, 60) : type === 'prop' ? around([[o.x, o.y]], 26 + (o.k === 'pier' ? o.s : 20 * (o.s || 1))) : null);
  let popT = 0; const redrawSoon = ms => { clearTimeout(popT); const b = sel && boxOf(sel.type, sel.o); popT = setTimeout(() => { redraw(b); changed(); }, ms); };
  pop.addEventListener('input', e => {
    const i = e.target; if (!sel) return; const v = i.type === 'checkbox' ? (i.checked ? 1 : 0) : i.type === 'range' ? +i.value : i.value;
    if (i.dataset.f) { edit(); sel.o[i.dataset.f] = v; redrawSoon(i.type === 'range' ? 30 : 350); }
    if (i.dataset.p) { edit(); (sel.type === 'house' ? own(sel.o) : sel.o)[i.dataset.p] = v; pinsUp(); changed(); }
    if (i.dataset.w) { edit(); const q = own(sel.o).people[open1]; q[i.dataset.w] = v; if ('rumor truth'.includes(i.dataset.w)) q.re = 1; changed(); }
  });
  pop.addEventListener('change', e => {
    if (sel && sel.type === 'house' && e.target.matches('[data-hours], [data-hr]')) {
      edit(); const p = own(sel.o), v = e.target.value; if (e.target.matches('[data-hours]')) { p.hours = v === 'own' ? ((cfg.hours[sel.o.k] || '').includes('-') ? cfg.hours[sel.o.k] : '9-18') : v; refill(); }
      else { const q = [...e.target.closest('.tm-hours').querySelectorAll('select')].map(s => +s.value), same = q[0] === q[1] % 24; if (same) q[1] = (q[0] + 1) % 24 || 24; p.hours = q.join('-'); if (same) refill(); } changed(); return;
    }
    if (!sel || !e.target.matches('[data-k]')) return; edit(); const b = sel.o, p = own(b), was = KINDS[b.k][0], set = PRIVATE.has(b.k) !== PRIVATE.has(e.target.value); b.k = e.target.value; p.house = b.k; if (p.title === was) p.title = KINDS[b.k][0]; if (set) p.hidden = PRIVATE.has(b.k) ? 1 : 0; rig(b); refill(); redraw(houseBox(b)); pinsUp(); changed();
  });
  pop.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.tagName === 'INPUT') { e.preventDefault(); if (e.target.dataset.w) { open1 = -1; refill(); } else close(); } if (e.key === 'Escape') { e.stopPropagation(); close(); stage.focus(); } });
  pop.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b || !sel) return; const s = sel, o = sel.o, a = b.dataset.act, li = b.closest('[data-i]'), i = li ? +li.dataset.i : -1;
    if (a === 'ok') return close();
    if (a === 'kill') { edit(); const box = boxOf(s.type, o); if (s.type === 'house') { w.b = w.b.filter(q => q !== o); sel = null; bury([o]); } else for (const L of ['places', 'roads', 'walls', 'water', 'fields', 'props', 'names', 'wards']) w[L] = w[L].filter(q => q !== o); sel = null; close(); pop.hidden = true; redraw(box); pinsUp(); return changed(); }
    if (b.dataset.set) { edit(); const [k, v] = b.dataset.set.split(':'); o[k] = v; if (s.type === 'road') o.w = T.wide[v]; if (s.type === 'wall') o.w = v === 'wood' ? 4 : 8; refill(); redraw(boxOf(s.type, o)); return changed(); }
    if (a === 'inside') return done(() => cfg.inside + o.i);
    if (a === 'open') { open1 = i; refill(); return pop.querySelector('[data-w=name]').focus(); }
    if (a === 'eye') { edit(); const q = own(o).people[i]; q.hidden = q.hidden ? 0 : 1; refill(); return changed(); }
    if (a === 'gone') { edit(); own(o).people.splice(i, 1); open1 = -1; refill(); return changed(); }
    if (a === 'add') { edit(); const p = own(o); p.people.push({ id: uid--, name: '', who: '', hidden: 1 }); open1 = p.people.length - 1; refill(); return pop.querySelector('[data-w=name]').focus(); }
    if (a === 'title' || a === 'fill') { b.disabled = true; edit(); open1 = -1; await invent([o], a === 'title' ? { title: 1, people: 0, kept: 1 } : { again: 1, kept: 1 }); if (sel === s) refill(); return; }
    if (a === 'npc') {                       // карточка НПС заводится на сайте, поэтому сперва сохраняем дом
      const q = own(o).people[i]; if (!q.name.trim()) return pop.querySelector('[data-w=name]').focus(); b.disabled = true; dirty = true; while (saving) await saving; if (dirty) await save();
      const f = new FormData(); f.append('csrf_token', cfg.csrf); f.append('act', 'npc'); f.append('id', q.id); const j = q.id > 0 ? await post(cfg.npc, f).catch(() => ({})) : {}; if (j.ok) { q.npc = j.npc; say(`${q.name}: карточка НПС готова, игроки её пока не видят.`); } else say(j.error || 'Не получилось. Попробуйте ещё раз.'); if (sel === s) refill();
    }
  });

  MapFontPick.wire(pop, { get: () => (sel && sel.type === 'name' ? sel.o : null), edit, done: ms => redrawSoon(ms) });

  /* ---------- что под пальцем ---------- */
  const by = (L, d, lim) => L.map(q => [d(q), q]).filter(q => q[0] < lim).sort((a, b) => a[0] - b[0])[0]?.[1];
  const hitHouse = (x, y) => T.houseAt(w, x, y, Math.min(6, reach(12))), hitProp = (x, y) => by(w.props.filter(q => q.k !== 'sails' && q.k !== 'wheel'), q => (q.k === 'pier' ? T.seg(x, y, [q.x, q.y], [q.x + Math.cos(q.a) * q.s, q.y + Math.sin(q.a) * q.s])[0] : dist([x, y], [q.x, q.y]) / Math.max(1, q.s || 1)), Math.max(7, reach(18)));
  const hitMark = (x, y) => by(w.places.filter(p => !p.spot), p => Math.hypot(p.x - x, p.y - y - reach(12)), reach(26)), hitLine = (L, x, y, f = q => q.p) => { const m = q => T.near(f(q), x, y, q.loop)[0] - (q.w || 0) / 2; return by(L, m, Math.max(3, reach(13))); };
  const hitName = (x, y) => by([...w.names, ...w.wards.filter(q => !q.off && q.t)], n => { const z = D.labelSize(w) * (n.s || 1), c = Math.cos(n.a || 0), s = Math.sin(n.a || 0), u = (x - n.x) * c + (y - n.y) * s, v = -(x - n.x) * s + (y - n.y) * c; return Math.abs(u) < n.t.length * z * 0.3 + 4 ? Math.abs(v) : 1e9; }, Math.max(D.labelSize(w) * 0.8, reach(16)));
  const inMap = p => p[0] >= 0 && p[1] >= 0 && p[0] <= w.W && p[1] <= w.H, roomy = p => [clamp(p[0], 3, w.W - 3), clamp(p[1], 3, w.H - 3)];
  const knob = b => { const m = T.center(b.p), R = Math.max(...T.parts(b).flat().map(q => dist(q, m))) * K * pz.z; return { m, turn: [X(m[0]), Y(m[1]) - R - 26], big: [X(m[0]) + R * 0.71 + 18, Y(m[1]) + R * 0.71 + 18] }; };

  /* ---------- кисти ---------- */
  function dab(a, b) {
    const R = size[tool], n = Math.max(1, Math.ceil(dist(a, b) / (R * 0.4))), box = [Math.min(a[0], b[0]) - R - 16, Math.min(a[1], b[1]) - R - 16, Math.max(a[0], b[0]) + R + 16, Math.max(a[1], b[1]) + R + 16];
    for (let k = 1; k <= n; k++) {
      const [x, y] = lerp(a, b, k / n);
      if (tool === 'raze') { const gone = []; w.b = w.b.filter(q => { const c = mid(q.p), hit = dist(c, [x, y]) < R || T.parts(q).some(p => T.inside(p, x, y)); if (hit) gone.push(q); return !hit; }); if (gone.length) { act.n += gone.length; bury(gone); } }
      else if (tool === 'clear') { const t = []; for (let i = 0; i < w.trees.length; i += 3) if (dist([w.trees[i], w.trees[i + 1]], [x, y]) > R) t.push(w.trees[i], w.trees[i + 1], w.trees[i + 2]); w.trees = t; }
      else for (let i = 0; i < Math.ceil((R * R) / 260); i++) { const q = Math.random() * 6.283, d = Math.sqrt(Math.random()) * R, tx = Math.round((x + Math.cos(q) * d) * 10) / 10, ty = Math.round((y + Math.sin(q) * d) * 10) / 10, r = Math.round((4 + Math.random() * 3.5) * 10) / 10; if (tx > 2 && ty > 2 && tx < w.W - 2 && ty < w.H - 2 && room(tx, ty, r)) w.trees.push(tx, ty, r); }
    }
    redraw(box);
  }
  function room(x, y, r) { for (let i = 0; i < w.trees.length; i += 3) if (Math.abs(w.trees[i] - x) < 14 && Math.hypot(w.trees[i] - x, w.trees[i + 1] - y) < (w.trees[i + 2] + r) * 0.72) return false; return !T.houseAt(w, x, y, r) && !w.roads.some(v => T.near(v.p, x, y)[0] < v.w / 2 + r * 0.6) && !T.wet(w, x, y, r * 0.5) && !w.walls.some(v => T.near(v.p, x, y, v.loop)[0] < v.w / 2 + r * 0.6); }

  /* ---------- нажали, ведём, отпустили ---------- */
  const pos = e => { const q = pz.toWorld(e.clientX, e.clientY); return [q.x / K, q.y / K]; }, fingers = new Set(), LINE = ['road', 'wall'], LASSO = ['ward', 'field'];
  function press(p, e) {
    const [x, y] = p, g = tool.split(':')[0], r = stage.getBoundingClientRect(), ex = e.clientX - r.left, ey = e.clientY - r.top;
    if (sel?.type === 'house' && grp === 'b') { const k = knob(sel.o), b = sel.o; for (const h of ['turn', 'big']) if (Math.hypot(ex - k[h][0], ey - k[h][1]) < 24) { edit(); act = { t: h, o: b, m: k.m, was: JSON.stringify([b.p, b.x]), a: Math.atan2(y - k.m[1], x - k.m[0]), d: dist(p, k.m) || 1 }; return lift1(b); } }
    if (sel && sel.o.p && 'road wall water'.includes(sel.type) && sel.o.k !== 'sea') { const i = sel.o.p.findIndex(q => Math.hypot(X(q[0]) - ex, Y(q[1]) - ey) < 22); if (i >= 0) { edit(); act = { t: 'bend', o: sel.o, i, n: 0, type: sel.type }; return; } }
    if (sel) close(); if (!inMap(p)) return;
    if (tool in size && tool !== 'river') { keep(); act = { t: 'paint', last: p, n: 0 }; return dab(p, p); }
    if (g === 'road' || g === 'wall' || tool === 'river' || tool === 'row') { act = { t: 'line', p: [p] }; return; }
    if (LASSO.includes(g) || tool === 'lake') { act = { t: 'lasso', p: [p] }; return; }
    let o = null, type = '';
    if (grp === 'b') { o = hitHouse(x, y); type = 'house'; } else if (g === 'prop') { o = hitProp(x, y); type = 'prop'; } else if (g === 'name') { o = hitName(x, y); type = 'name'; } else if (g === 'mark') { o = hitMark(x, y); type = 'mark'; }
    act = o ? { t: 'move', type, o, p, n: 0, was: type === 'house' ? JSON.stringify([o.p, o.x]) : [o.x, o.y] } : { t: 'tap', p };
  }
  function lift1(b) { lifted = b; redraw(houseBox(b)); }
  const put = (b, s) => { const [p, x] = JSON.parse(s); b.p = p; if (x) b.x = x; };
  function drag(p) {
    const a = act, [x, y] = p, o = a.o;
    if (a.t === 'paint') { dab(a.last, p); a.last = p; }
    else if (a.t === 'line' || a.t === 'lasso') { if (dist(p, a.p[a.p.length - 1]) > reach(4)) a.p.push(p); over(); }
    else if (a.t === 'bend') { if (!a.n++) a.box = around(o.p, 70); o.p[a.i] = [Math.round(x * 10) / 10, Math.round(y * 10) / 10]; over(); }
    else if (a.t === 'turn' || a.t === 'big') { put(o, a.was); if (a.t === 'turn') T.spin(o, Math.atan2(y - a.m[1], x - a.m[0]) - a.a); else T.spin(o, 0, clamp(dist(p, a.m) / a.d, 0.35, 4)); over(); }
    else if (a.t === 'move') {
      if (!a.n && dist(p, a.p) < reach(5)) return; if (!a.n++) { keep(); if (a.type === 'house') { a.rig = w.props.filter(q => (q.k === 'sails' || q.k === 'wheel') && dist([q.x, q.y], mid(o.p)) < 14).map(q => [q, q.x, q.y]); a.box = houseBox(o); lift1(o); } else a.box = boxOf(a.type, o); }
      const dx = x - a.p[0], dy = y - a.p[1];
      if (a.type === 'house') { put(o, a.was); T.move(o, dx, dy); a.rig.forEach(([q, u, v]) => { q.x = u + dx; q.y = v + dy; }); over(); }
      else { [o.x, o.y] = roomy([a.was[0] + dx, a.was[1] + dy]).map(v => Math.round(v * 10) / 10); if (a.type === 'mark') pinsUp(); else if (a.type === 'prop') { const b = boxOf('prop', o); redraw([Math.min(a.box[0], b[0]), Math.min(a.box[1], b[1]), Math.max(a.box[2], b[2]), Math.max(a.box[3], b[3])]); a.box = b; } else redraw(); }
    }
  }
  function release(p) {
    const a = act, [x, y] = p, o = a.o; act = null;
    if (a.t === 'paint') { settle(); if (tool === 'raze') { if (!a.n) { hist.pop(); buttons(); return; } say(`Снесено: ${a.n} ${plural(a.n, 'дом', 'дома', 'домов')}.`); } return changed(); }
    if (a.t === 'turn' || a.t === 'big') { lifted = null; redraw(merge(houseBox(o), JSON.parse(a.was)[0])); pinsUp(); return changed(); }
    if (a.t === 'bend') { if (a.n && a.type === 'road') o.u = 1; if (a.n) { const line = T.lineOf(o); if (a.type !== 'water' || o.k === 'river') bury(T.clear(w, o.loop ? [...line, line[0]] : line, (o.w || 6) + 1, 'bt')); redraw(merge(around(o.p, 70), [[a.box[0], a.box[1]], [a.box[2], a.box[3]]])); changed(); } return; }
    if (a.t === 'move') {
      if (!a.n) { const c = a.type === 'house' ? T.center(o.p) : [o.x, o.y]; return open(a.type, o, ...c); }
      settle(); if (a.type === 'house') { lifted = null; redraw(merge(houseBox(o), [[a.box[0], a.box[1]], [a.box[2], a.box[3]]])); if (T.wet(w, ...mid(o.p))) say('Дом теперь стоит в воде.'); } pinsUp(); return changed();
    }
    if (a.t === 'line') return a.p.length < 3 || T.len(a.p) < 14 ? tapLine(a.p[0]) : newLine(a.p);
    if (a.t === 'lasso') return a.p.length < 5 || T.area(T.hull(a.p)) < 260 ? tapLasso(a.p[0]) : newLasso(a.p);
    if (a.t === 'tap') tap(roomy(p));
  }
  const merge = (b, L) => { const c = T.box(L); return [Math.min(b[0], c[0] - 14), Math.min(b[1], c[1] - 14), Math.max(b[2], c[2] + 14), Math.max(b[3], c[3] + 14)]; };
  const goneSay = n => (n ? say(`Дома расступились: убрано ${n}.`) : tip());
  function newLine(L) {
    const g = tool.split(':')[0]; keep(); let p = T.thin(L, tool === 'river' ? 34 : 24);
    if (tool === 'row') { let n = 0; for (let d = 9; d < T.len(L); d += 18) { const q = T.at(L, d), s = Math.random() * 5 + 13, h = T.rect(q[0], q[1], s, 10 + Math.random() * 2, q[2]); if (T.free(w, h)) { w.b.push({ i: T.nextId(w), p: T.round(h), k: 'house' }); n++; } } if (!n) { hist.pop(); buttons(); return say('Здесь нет свободного места.'); } T.clear(w, L, 12, 't'); redraw(around(L)); return changed(); }
    const ends = [0, p.length - 1];
    if (g === 'wall') { if (p.length > 3 && dist(p[0], p[p.length - 1]) < 45) { p.pop(); const v = { k: tool.split(':')[1], loop: 1, w: tool === 'wall:wood' ? 4 : 8, p: T.round(p) }; w.walls.push(v); goneSay(bury(T.clear(w, [...v.p, v.p[0]], v.w + 3)).length); } else { const v = { k: tool.split(':')[1], w: tool === 'wall:wood' ? 4 : 8, p: T.round(p) }; w.walls.push(v); goneSay(bury(T.clear(w, v.p, v.w + 3)).length); } redraw(around(p, 80)); return changed(); }
    for (const i of ends) {                  // конец у края уходит за край, конец у улицы входит в улицу
      const q = p[i], o = p[i ? i - 1 : 1], out = q[0] < 14 || q[1] < 14 || q[0] > w.W - 14 || q[1] > w.H - 14; if (out) { const l = dist(o, q) || 1; p[i] = [q[0] + ((q[0] - o[0]) / l) * 60, q[1] + ((q[1] - o[1]) / l) * 60]; continue; }
      if (g === 'road') { const r = hitLine(w.roads, q[0], q[1], T.lineOf); if (r) { const l = T.lineOf(r), n = T.near(l, q[0], q[1]); p[i] = lerp(l[n[1]], l[n[1] + 1], n[2]); } }
    }
    p = T.round(p);
    if (tool === 'river') { const v = { k: 'river', w: size.river, p }; w.water.push(v); goneSay(bury(T.clear(w, T.lineOf(v), v.w + 4)).length); } else { const k = tool.split(':')[1], v = { k, w: T.wide[k], p, u: 1 }; w.roads.push(v); goneSay(bury(T.clear(w, T.lineOf(v), v.w + 1)).length); }
    redraw(around(p, 80)); changed();
  }
  function tapLine([x, y]) {
    const g = tool.split(':')[0], o = tool === 'river' ? hitLine(w.water.filter(q => q.k === 'river'), x, y, T.lineOf) : g === 'wall' ? hitLine(w.walls, x, y) : g === 'road' ? hitLine(w.roads, x, y, T.lineOf) : null;
    if (o) open(g === 'river' ? 'water' : g, o, x, y); else say(tool === 'row' ? HINT.row : 'Проведите линию подлиннее.');
  }
  function newLasso(L) {
    keep(); const p = T.thin(L, 16), [g, k] = tool.split(':');
    if (tool === 'lake') { const v = { k: 'lake', p: T.round(T.soft(p, 1, 2)) }; w.water.push(v); goneSay(bury(T.clearIn(w, v.p)).length); }
    else if (g === 'field') { const q = T.hull(p); T.clearIn(w, q, 't'); w.fields.push({ p: T.round(q), a: Math.round(T.angle({ p: q }) * 100) / 100, k }); }
    else { const n = w.b.length, gone = bury(T.plot(w, p, k, T.rand((Math.random() * 1e9) | 0))); const add = w.b.length - n + gone.length; say(add ? `Построено: ${add} ${plural(add, 'дом', 'дома', 'домов')}.` : HINT[tool] || ''); }
    redraw(around(p, 60)); changed();
  }
  function tapLasso([x, y]) {
    const g = tool.split(':')[0], o = tool === 'lake' ? w.water.find(q => q.k !== 'river' && T.inside(q.p, x, y)) : g === 'field' ? w.fields.slice().reverse().find(q => T.inside(q.p, x, y)) : null;
    if (o) open(g === 'lake' ? 'water' : 'field', o, x, y); else say(HINT[tool] || HINT[g]);
  }
  function tap([x, y]) {
    const [g, k] = tool.split(':');
    if (grp === 'town' || grp === 'folk') { const b = hitHouse(x, y); if (b) open('house', b, ...T.center(b.p)); return; }
    if (g === 'b') {
      let best = null; for (const r of w.roads) { const l = T.lineOf(r), n = T.near(l, x, y); if (!best || n[0] < best[0]) best = [n[0], Math.atan2(l[n[1] + 1][1] - l[n[1]][1], l[n[1] + 1][0] - l[n[1]][0])]; }
      keep(); const b = T.build(w, k, x, y, best && best[0] < 60 ? best[1] : 0); T.clear(w, [mid(b.p), b.p[0]], 14, 't'); rig(b); redraw(houseBox(b)); changed(); open('house', b, x, y); sel.kept = true;
    } else if (g === 'prop') {
      let a = 0, s = 1; if (k === 'pier' || k === 'boat') { let n = null; for (const v of w.water) { const l = v.k === 'river' ? T.lineOf(v) : v.p, q = T.near(l, x, y, v.k !== 'river'); if (!n || q[0] < n[0]) n = [q[0], lerp(l[q[1]], l[(q[1] + 1) % l.length], q[2]), v]; } if (!n || (n[0] > 60 && !T.wet(w, x, y))) return say('Рядом нет воды.'); a = k === 'boat' ? Math.random() * 6.28 - 3.14 : n[2].k === 'river' ? Math.atan2(n[1][1] - y, n[1][0] - x) : T.wet(w, x, y) ? Math.atan2(y - n[1][1], x - n[1][0]) : Math.atan2(n[1][1] - y, n[1][0] - x); s = k === 'pier' ? 24 : 0.8; }
      keep(); const q = { k, x: Math.round(x * 10) / 10, y: Math.round(y * 10) / 10, a: Math.round(a * 100) / 100, s }; w.props.push(q); redraw(boxOf('prop', q)); changed();
    } else if (tool === 'street') { const r = hitLine(w.roads, x, y, T.lineOf); if (r) open('road', r, x, y, 1); else say('Здесь улицы нет.'); }
    else if (g === 'name') { keep(); const n = k === 'ward' ? { id: 1 + Math.max(0, ...w.wards.map(q => q.id || 0)), t: 'Новый район', x, y } : { t: k === 'water' ? 'Тихая вода' : 'Название', x, y, a: 0, s: k === 'water' ? 0.9 : 0.8, k }; w[k === 'ward' ? 'wards' : 'names'].push(n); redraw(); changed(); open('name', n, x, y, 1); sel.kept = true; }
    else if (g === 'mark') { keep(); const p = { id: uid--, x, y, kind: k, title: cfg.kinds[k][0], hidden: 0, article: '', note: '', secret: '', goto: '', people: [] }; w.places.push(p); pinsUp(); changed(); open('mark', p, x, y, 1); sel.kept = true; }
  }
  stage.addEventListener('pointerdown', e => {
    if (e.target.closest('.wm-pop, .wm-side, .wm-zoom')) return; if (e.pointerType === 'pen') pen = true;
    fingers.add(e.pointerId); if (fingers.size > 1) return cancel(); if (!ready || e.button || hand || space || (pen && e.pointerType === 'touch')) return;
    if (document.activeElement && document.activeElement !== stage && root.contains(document.activeElement)) document.activeElement.blur();
    stage.focus({ preventScroll: true }); cur = pos(e); press(cur, e); over();
  });
  stage.addEventListener('pointermove', e => {
    if (e.target.closest?.('.wm-pop, .wm-side, .wm-zoom') && !act) return; cur = e.pointerType === 'touch' && !act ? null : pos(e);
    if (act && fingers.size === 1) drag(cur, e); else if (e.pointerType === 'mouse' && !fingers.size) here(cur); over();
  });
  const lift = e => { fingers.delete(e.pointerId); if (!act) return; if (e.type === 'pointercancel') return cancel(); release(pos(e)); if (e.pointerType === 'touch') cur = null; over(); };
  stage.addEventListener('pointerup', lift); stage.addEventListener('pointercancel', lift); window.addEventListener('pointerup', e => fingers.delete(e.pointerId));
  stage.addEventListener('pointerleave', () => { if (!act) { cur = null; hot = null; over(); } });
  function cancel() {                        // лёг второй палец: это не мазок, а жест
    if (!act) return; const a = act; act = null; lifted = null; lag = null; if (a.t === 'paint' || a.n || a.t === 'turn' || a.t === 'big') { const s = hist.pop(); if (s) { const o = sel; back(s); if (o) { sel = null; pop.hidden = true; } } buttons(); redraw(); pinsUp(); } over();
  }
  let hot = null;                            // дом под мышью
  function here(p) { const b = (grp === 'b' && tool !== 'row' && tool !== 'raze') || grp === 'town' || grp === 'folk' ? T.houseAt(w, p[0], p[1]) : null; if (b === hot) return; hot = b; if (!sel) { const q = b && placeOf(b); if (b) say(q ? q.title + (q.people[0] ? ': ' + q.people[0].name : '') : KINDS[b.k][0] + '.'); else tip(); } }

  /* ---------- рамки и ручки ---------- */
  let overT = 0;
  function over() { if (!overT) overT = requestAnimationFrame(paintOver); if (sel) putPop(); }
  function paintOver() {
    overT = 0; const mineP = sel?.type === 'house' || lifted ? placeOf(sel?.type === 'house' ? sel.o : lifted) : null, oldP = pins.querySelector('.sel'), newP = mineP && pins.querySelector(`[data-p="${mineP.id}"]`); if (oldP !== newP) { oldP?.classList.remove('sel'); newP?.classList.add('sel'); }      // значок не закрывает выбранный дом
    const d = dpr(), W = stage.clientWidth, H = stage.clientHeight, c = oc, m = K * pz.z; if (overCv.width !== Math.round(W * d) || overCv.height !== Math.round(H * d)) { overCv.width = Math.round(W * d); overCv.height = Math.round(H * d); }
    c.setTransform(d, 0, 0, d, 0, 0); c.clearRect(0, 0, W, H); c.lineCap = c.lineJoin = 'round';
    const two = (path, dash = []) => { for (const [s, l] of [['rgba(0,0,0,.6)', 4], ['#fff', 1.8]]) { c.strokeStyle = s; c.lineWidth = l; c.setLineDash(dash); c.beginPath(); path(); c.stroke(); } c.setLineDash([]); }, run = (L, shut) => { L.forEach((q, i) => (i ? c.lineTo(X(q[0]), Y(q[1])) : c.moveTo(X(q[0]), Y(q[1])))); if (shut) c.closePath(); }, dot = (x, y, r = 7, f = '#fff') => { c.fillStyle = f; c.strokeStyle = '#1a1209'; c.lineWidth = 2; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); c.stroke(); };
    const tags = []; if (m > 0.55 && stage.classList.contains('tm-close')) { c.font = `600 ${parseFloat(getComputedStyle(root).fontSize) * 0.8}px "Alegreya Sans", sans-serif`; const off = new Set([...pins.querySelectorAll('.mute')].map(e => +e.dataset.p)); for (const p of w.places) if (!plain(p) && !off.has(p.id)) { const q = at(p), x = X(q[0]), y = Y(q[1]); if (x > -90 && y > -40 && x < W + 90 && y < H) tags.push([x - c.measureText(p.title).width / 2 - 9, y - 14, x + c.measureText(p.title).width / 2 + 9, y + 38]); } }      // точки жильцов не ложатся на вывески
    if (m > 0.55) for (const p of w.places) { if (!p.spot || !p.people.length || !PRIVATE.has(p.house) || p.title !== KINDS[p.house][0]) continue; const b = homeOf2(p); if (!b) continue; const q = mid(b.p), x = X(q[0]), y = Y(q[1]); if (x > 0 && y > 0 && x < W && y < H && !tags.some(t => x > t[0] && x < t[2] && y > t[1] && y < t[3])) { c.fillStyle = '#fff3d0'; c.strokeStyle = 'rgba(40,24,8,.85)'; c.lineWidth = 1.4; c.beginPath(); c.arc(x, y, clamp(m * 1.8, 2, 5), 0, 7); c.fill(); c.stroke(); } }
    if (tool in size && !hand && (cur || ring) && ready) { const q = ring && !cur ? [(W / 2 - pz.tx) / m, (H / 2 - pz.ty) / m] : cur; two(() => c.arc(X(q[0]), Y(q[1]), (tool === 'river' ? size.river / 2 : size[tool]) * m, 0, 7)); }
    if (act?.t === 'line' || act?.t === 'lasso') { if (act.t === 'line' && tool !== 'row') { c.strokeStyle = 'rgba(255,214,120,.55)'; c.lineWidth = (tool === 'river' ? size.river : tool.startsWith('wall') ? 8 : T.wide[tool.split(':')[1]] || 6) * m; c.beginPath(); run(act.p); c.stroke(); } two(() => run(act.p, act.t === 'lasso')); if (act.t === 'line' && tool.startsWith('wall') && act.p.length > 6 && dist(act.p[0], act.p[act.p.length - 1]) < 45) dot(X(act.p[0][0]), Y(act.p[0][1]), 9); }
    if (lifted) { c.fillStyle = '#d98b4f'; for (const p of T.parts(lifted)) { c.beginPath(); run(p, 1); c.fill(); } }
    const mark = lifted || (sel?.type === 'house' ? sel.o : hot); if (mark && !hand) two(() => T.parts(mark).forEach(p => { c.moveTo(X(p[0][0]), Y(p[0][1])); run(p, 1); }));
    if (sel?.type === 'house' && grp === 'b' && !act) { const k = knob(sel.o); c.strokeStyle = '#fff'; c.lineWidth = 1.6; c.beginPath(); c.moveTo(X(k.m[0]), Y(k.m[1])); c.lineTo(...k.turn); c.stroke(); dot(...k.turn, 10); c.beginPath(); c.arc(...k.turn, 4.5, -2.4, 2); c.strokeStyle = '#1a1209'; c.lineWidth = 1.8; c.stroke(); dot(...k.big, 10); c.beginPath(); c.moveTo(k.big[0] - 4, k.big[1] - 4); c.lineTo(k.big[0] + 4, k.big[1] + 4); c.stroke(); }
    if (sel && 'road wall water'.includes(sel.type) && sel.o.k !== 'sea') { const l = T.lineOf(sel.o); two(() => run(sel.o.k === 'lake' || sel.type === 'wall' ? sel.o.p : l, sel.o.loop || sel.o.k === 'lake'), [6, 6]); if (sel.o.k !== 'lake') sel.o.p.forEach(q => dot(X(q[0]), Y(q[1]), 8)); }
    if (sel?.type === 'field') two(() => run(sel.o.p, 1), [6, 6]);
    if (sel && 'prop name'.includes(sel.type)) { const r = sel.type === 'prop' ? 14 * Math.min(2, sel.o.s || 1) * m : sel.o.t.length * D.labelSize(w) * (sel.o.s || 1) * 0.3 * m; two(() => c.ellipse(X(sel.o.x), Y(sel.o.y), Math.max(16, r), sel.type === 'prop' ? Math.max(16, r) : Math.max(16, D.labelSize(w) * m), sel.o.a && sel.type === 'name' ? sel.o.a : 0, 0, 7), [5, 5]); }
  }
  let homes = null, homesOf = null; const homeOf2 = p => { if (homesOf !== w.b) { homesOf = w.b; homes = new Map(w.b.map(b => [b.i, b])); } return homes.get(p.spot) || homeOf(p); };

  /* ---------- кнопки, клавиши, стиль ---------- */
  $('[data-wm-undo]').onclick = () => step(hist, redo); $('[data-wm-redo]').onclick = () => step(redo, hist); $('[data-wm-done]').onclick = () => done();
  $('[data-wm-back]').addEventListener('click', e => { if (cfg.mid && (dirty || saving || (sig && drawn !== sig))) { e.preventDefault(); done(); } });
  const name = $('[data-wm-name]'); let nameT = 0;
  name.addEventListener('input', () => { w.title = name.value; clearTimeout(nameT); nameT = setTimeout(() => { redraw(); changed(); }, 400); }); name.addEventListener('keydown', e => { if (e.key === 'Enter') name.blur(); });
  const setHand = on => { hand = on; stage.classList.toggle('hand', on || space); $('[data-wm-hand]').setAttribute('aria-pressed', on); over(); }; $('[data-wm-hand]').onclick = () => setHand(!hand);
  root.addEventListener('click', e => { const z = e.target.closest('[data-wm-z]')?.dataset.wmZ; if (z === 'fit') fit(true); else if (z) { fitted = false; pz.zoomAt(z === 'in' ? 1.5 : 1 / 1.5, null, null, 200); } });
  document.addEventListener('keydown', e => {
    if (document.querySelector('dialog[open]') || (/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) && e.target.type !== 'range')) return; const c = e.ctrlKey || e.metaKey;
    if (c && e.code === 'KeyZ') { e.preventDefault(); e.shiftKey ? step(redo, hist) : step(hist, redo); } else if (c && e.code === 'KeyY') { e.preventDefault(); step(redo, hist); } else if (c || e.altKey) return;
    else if (e.code === 'Space' && !e.target.closest('button')) { e.preventDefault(); if (!space) { space = true; stage.classList.add('hand'); } }
    else if ((e.code === 'BracketLeft' || e.code === 'BracketRight') && SIZED[tool]) { size[tool] = clamp(size[tool] * (e.code === 'BracketLeft' ? 0.87 : 1.15), SIZED[tool][1], SIZED[tool][2]); const i = $('[data-wm-size]'); if (i) i.value = size[tool]; over(); }
    else if (e.key === 'Escape') close(); else if ((e.key === 'Delete' || e.key === 'Backspace') && sel) pop.querySelector('[data-act=kill]')?.click();
  });
  document.addEventListener('keyup', e => { if (e.code === 'Space') { space = false; stage.classList.toggle('hand', hand); } });
  const dlg = $('[data-wm-styles]'), styleName = () => { $('[data-wm-style-t]').textContent = dlg.querySelector(`[data-ms="${style}"] span`).textContent; dlg.querySelectorAll('[data-ms]').forEach(b => b.setAttribute('aria-checked', b.dataset.ms === style)); };
  async function setStyle(id) { style = id; styleName(); await D.fonts(id, w); if (style !== id) return; redraw(); changed(); }
  $('[data-wm-style]').onclick = async () => {
    styleName(); dlg.showModal(); const s = 400 / Math.min(w.W, 700), x0 = clamp(w.W / 2 - 200 / s, 0, w.W), y0 = clamp(w.H / 2 - 125 / s, 0, w.H);      // плитка — середина города: на целом городе стиль не разглядеть
    for (const b of dlg.querySelectorAll('[data-ms]')) { if (!dlg.open) return; const cv = b.querySelector('canvas'); await D.fonts(b.dataset.ms); D.paint(cv.getContext('2d'), w, b.dataset.ms, { S: s, x0, y0, x1: x0 + 400 / s, y1: y0 + 250 / s, labels: 0 }); await new Promise(r => setTimeout(r, 0)); }
  };
  dlg.addEventListener('click', e => { const b = e.target.closest('[data-ms]'); if (b) setStyle(b.dataset.ms); });
  window.addEventListener('resize', () => { if (!ready) return; const W = mapCv.width; makeBase(); if (W !== mapCv.width) paintBase(); fit(); }); new ResizeObserver(() => { if (ready && fitted) fit(); }).observe(side);

  /* ---------- начало ---------- */
  const hooks = {};
  T.top = cfg.top || 0;
  async function start(town, o = {}) {       // показать город; o.fresh — новый или построенный заново
    const moved = {}; w = town; w.places = w.places || []; w.places.forEach(p => { p.people = p.people || []; p.secret = p.secret || ''; p.goto = p.goto || ''; if (o.fresh) { p.id = uid--; p.people.forEach(q => { const k = q.id; q.id = moved[k] = uid--; delete q.npc; }); } }); if (o.fresh) w.ties = (w.ties || []).map(t => ({ ...t, a: moved[t.a], b: moved[t.b] })).filter(t => t.a && t.b); byHouse = null; K = MW / w.W;
    if (!o.fresh) { hist = []; known = w.places.map(p => p.id).filter(k => k > 0); } redo = []; sel = null; pop.hidden = true; name.value = w.title || ''; styleName(); await D.fonts(style, w); near = null; nearCv.hidden = true; makeBase(); ready = true; panel(); fit(); D.fresh(w); paintBase(); buttons(); setGroup(grp); pinsUp();
    if (o.fresh) { if (o.names) { const L = w.b.filter(b => !PRIVATE.has(b.k)); if (L.length) await invent(L, { kept: 1 }); D.clearNames(w, w.places.filter(p => !plain(p)).map(at)); redraw(); panel(); } dirty = true; await save(); } else { state(''); if (sig && drawn !== sig) picT = setTimeout(picture, 6000); }
  }
  async function load() {
    wait('Открываю карту', 0.3);
    try {
      const r = await fetch(cfg.data); if (!r.ok) throw new Error('Карта не открылась. Обновите страницу.'); rev = +r.headers.get('X-Town-Rev') || rev; const d = T.open(await r.json()), ids = new Set(d.b.map(b => b.i));
      d.places = (d.places || []).filter(p => !p.spot || ids.has(p.spot)).map(p => (p.spot ? p : { ...p, x: p.x * d.W, y: p.y * d.H })); await start(d); wait(null); const b = cfg.house && w.b.find(q => q.i === cfg.house); if (b) visit(b);
    } catch (e) { wait(null); state(e.message, 1); }
  }
  window.TM = { cfg, hooks, start, load, wait, state, say, keep, close, post, esc, plural, spaced, segs, invent, get w() { return w; }, get style() { return style; }, get ready() { return ready; }, pz, X, Y, houses: () => w.b, open, save, done };
  if (cfg.mid) load();
})();
