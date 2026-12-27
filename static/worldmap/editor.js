/* Редактор нарисованных карт (templates/world_editor.html): инструменты, холст, отмена, сохранение.
   Мир меняют функции из world.js, рисует draw.js. Здесь — что нажато и куда.

   Холста два: .wm-map — вся карта, .wm-near — резкий кусок поверх неё, когда карту приблизили. Кисть перерисовывает только
   верхний, второй догоняет после мазка. .wm-over — рамки, ручки и круг кисти в точках экрана.
   Палец рисует, два пальца двигают и приближают; если рисуют пером, один палец тоже двигает карту. Мышь: средняя и правая
   кнопки, колесо, пробел.
   Сохраняется само: через полторы секунды после правки — мир и места, в простое — картинка для игроков.
   Начало карты, обводка картинки и файлы — start.js, он пользуется window.WM. */
(() => {
  'use strict';
  const root = document.querySelector('[data-wm]');
  if (!root) return;
  const { MW, MH, clamp, BIOMES, WOODS, KINDS, NAMES, LANDS, TERR, terr } = MAP;
  const cfg = JSON.parse(root.querySelector('[data-wm-cfg]').textContent);
  const $ = s => root.querySelector(s);
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const plural = (n, a, b, c) => ((n %= 100), n > 10 && n < 20 ? c : n % 10 === 1 ? a : n % 10 > 1 && n % 10 < 5 ? b : c);
  const spaced = n => String(n).replace(/\B(?=(\d{3})+$)/g, ' ');
  const svg = p => `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`;

  /* ---------- разделы и инструменты ---------- */
  const ICON = {
    high: '<path d="M2.5 19 9 7l4 7 2.5-4 6 9z"/><path d="m7 10.7 2 1.8 1.7-1.4"/>',
    land: '<path d="M3 15c3-7 7-9 12-8 4 1 6 4 6 8"/><path d="M3 19c2-1.4 4-1.4 6 0s4 1.4 6 0 4-1.4 6 0"/>',
    wood: '<path d="M8 3 3.5 10H6l-3 6h10l-3-6h2.5z"/><path d="M8 16v5M17 9l-3 5h1.5l-1.7 4H21l-2-4h1.5z"/><path d="M17.500 18v3"/>'.replace('500', '5'),
    biome: '<path d="M12 3c4 5 6 7.5 6 11a6 6 0 0 1-12 0c0-3.500 2-6 6-11z"/><path d="M12 20v-7M12 16l2.500-2.500"/>'.replaceAll('500', '5'),
    place: '<path d="M4 20v-9l4-3.500 4 3.500v9M12 20V6l4-3 4 3v14zM4 20h16"/><path d="M16 10v1.500M16 14.500V16M8 14v2"/>'.replaceAll('500', '5'),
    way: '<circle cx="5.5" cy="18.5" r="2"/><circle cx="18.5" cy="5.5" r="2"/><path d="M7.5 18.5h7a3 3 0 0 0 0-6h-5a3 3 0 0 1 0-6h7"/>',
    name: '<path d="M4 19 10 5h1l6 14M6.200 14h8.600"/><path d="M19 8v11M17 8h4M17 19h4"/>'.replace('6.200', '6.2').replace('8.600', '8.6'),
    own: '<path d="M6 21V4"/><path d="M6 4.500c4-2 7 2 12 0v9c-5 2-8-2-12 0"/>'.replace('4.500', '4.5'),
    stamp: '<path d="M9.500 13c.5-3-1.500-3.500-1.500-6a4 4 0 0 1 8 0c0 2.500-2 3-1.500 6"/><path d="M5 17a2.500 2.500 0 0 1 2.500-4h9a2.500 2.500 0 0 1 2.500 4zM5 20.500h14"/>'.replaceAll('500', '5'),
    piece: '<path d="M4 8V5a1 1 0 0 1 1-1h3M12 4h2M18 4h1a1 1 0 0 1 1 1v3M20 11v2M4 12v2M4 18v1a1 1 0 0 0 1 1h3"/><path d="M17 12v10M12 17h10M15 14l2-2 2 2M15 20l2 2 2-2M14 15l-2 2 2 2M20 15l2 2-2 2"/>',
    world: '<circle cx="12" cy="12" r="8.5"/><path d="M3.500 12h17M12 3.500c3 2.500 3.500 5.500 3.500 8.500s-.5 6-3.500 8.500M12 3.500C9 6 8.500 9 8.500 12s.5 6 3.500 8.500"/>'.replaceAll('500', '5'),
  };
  const GROUPS = [
    ['high', 'Высота', [['mount', 'Горы'], ['hills', 'Холмы'], ['raise', 'Поднять'], ['lower', 'Опустить'], ['smooth', 'Сгладить'], ['level', 'Выровнять'], ['volc', 'Вулкан'], ['canyon', 'Каньон'], ['cliff', 'Скалы']]],
    ['land', 'Вода', [['land', 'Суша'], ['sea', 'Море'], ['lake', 'Озеро'], ['river', 'Река']]],
    ['wood', 'Леса', [...WOODS.map(([, n], i) => ['wood:' + i, n]), ['clear', 'Вырубить']]],
    ['biome', 'Биомы', BIOMES.map(([, n], i) => ['biome:' + i, n])],
    ['place', 'Места', KINDS.map(([k, n]) => ['place:' + k, n])],
    ['way', 'Дороги', [['road', 'Дорога'], ['lane', 'Морской путь'], ['cross', 'Мосты и броды']]],
    ['name', 'Подписи', [...NAMES.map(([k, n]) => ['name:' + k, n]), ['name:river', 'Река']]],
    ['own', 'Страны', []],
    ['stamp', 'Штампы', MAPS.STAMPS.map(([k, n]) => ['stamp:' + k, n])],
    ['piece', 'Кусок', []],
    ['world', 'Мир', []],
  ];
  const HINT = {
    mount: 'Ведите по суше или по морю: земля поднимается сама.', hills: 'Мягкие холмы и предгорья.', raise: 'Чем дольше держите, тем выше.', lower: 'Опустите ниже нуля, и сюда зайдёт море.',
    smooth: 'Сглаживает обрывы.', level: 'Плато: берёт высоту точки, с которой начали.', volc: 'Одно нажатие, и вулкан готов.',
    canyon: 'Проведите линию. Нажатие на готовый каньон открывает его.', cliff: 'Проведите линию обрыва. Нажмите на неё, чтобы сменить сторону.',
    land: 'Рисует берег с неровным краем.', sea: 'Стирает сушу.', lake: 'Озеро или залив.', river: 'Нажмите у истока, и река найдёт путь к морю. Готовую реку можно потянуть.',
    wood: 'Деревья не растут в воде и на вершинах.', clear: 'Убирает деревья.', biome: 'Краска земли. Лес и горы остаются.',
    place: 'Нажмите на карту. Нажатие на готовое место открывает его, потянуть — передвинуть.', road: 'Нажмите на одно место, потом на другое. Готовую дорогу можно потянуть.',
    lane: 'Нажмите на один порт, потом на другой. Путь сам обходит мысы, готовый можно потянуть.',
    cross: 'Мосты и броды встают сами. Нажмите на переправу, чтобы сменить её, или на реку, чтобы поставить новую.',
    name: 'Нажмите, где нужна подпись. За кружки её можно повернуть, растянуть и изогнуть.', 'name:river': 'Нажмите на реку и впишите имя: оно ляжет вдоль русла.',
    region: 'Обведите край, который хотите увеличить.', own: 'Выберите страну и закрасьте её землю.', stamp: 'Нажмите на карту. Рисунок останется, даже если изменить рельеф.', piece: 'Обведите кусок карты.', world: '', trace: 'Выберите, что снять, и нажмите на это место на картинке.',
  };
  const PAINT = 'high land wood biome own'.split(' '), NOT_PAINT = ['river', 'volc', 'canyon', 'cliff', 'trace'], NO_FORCE = ['land', 'sea', 'lake', 'clear'];
  /* под землёй (static/worldmap/under.js) те же кисти делают другое — и зовутся иначе */
  const UNDER = {
    land: 'Пещера', sea: 'Скала', mount: 'Сталагмиты', hills: 'Осыпи', 'wood:0': 'Грибы', 'wood:1': 'Кристаллы', 'wood:2': 'Светящийся мох', 'wood:3': 'Сухие корни', clear: 'Убрать', climate: 0,
    'biome:0': 'Мох', 'biome:1': 'Песчаник', 'biome:2': 'Пыль', 'biome:3': 'Слизь', 'biome:4': 'Камень', 'biome:5': 'Кристальный пол', 'biome:6': 'Базальт', high: 'Камень', wood: 'Грибы',
  };
  const UNDER_HINT = { land: 'Копает пещеры и ходы.', sea: 'Заваливает камнем.', lake: 'Подземное озеро.', mount: 'Каменные зубья на полу пещеры.', hills: 'Груды камней.', river: 'Нажмите в пещере, и река найдёт путь. Готовую реку можно потянуть.', wood: 'Растёт на полу пещер.', clear: 'Убирает грибы и кристаллы.', smooth: 'Сглаживает камень.' };
  const deep = () => !!w.look.deep || style === 'under';
  const called = (k, n) => (deep() && UNDER[k]) || n;

  /* ---------- состояние ---------- */
  let w = new MAP.World(), style = cfg.style, season = cfg.season || '', grp = 'high', tool = 'mount', size = 60, force = 80, hand = false, space = false, pen = false;
  let hist = [], redo = [], sel = null, from = null, cur = null, act = null, box = null, held = null, land = 0, known = [], rev = cfg.rev, ready = false;
  const lastTool = {};
  const stage = $('[data-wm-stage]'), mapCv = $('.wm-map'), nearCv = $('.wm-near'), overCv = $('.wm-over'), oc = overCv.getContext('2d'), pop = $('[data-wm-pop]'), side = $('[data-wm-side]'), hint = $('[data-wm-hint]');
  const dpr = () => Math.min(2.5, window.devicePixelRatio || 1);
  let base = null, near = null;

  /* ---------- вид ---------- */
  const pz = PanZoom(stage, $('.wm-world'), {
    w: MW, h: MH, maxZ: 6, minF: 0.6, loose: 0.1, ignore: '.wm-pop, .wm-side, .wm-zoom, .wm-draft', keys: true,
    canDrag: e => hand || space || (pen && e.pointerType === 'touch'),
    onApply: () => { over(); sharpen(); }, onUser: () => { fitted = false; },
  });
  let fitted = true;                         // карта целиком: открылась боковая панель — подвинуть карту, чтобы её не закрывало
  const fit = anim => {
    const open = stage.querySelector('.wm-side:not([hidden])'), low = open && open.offsetWidth > stage.clientWidth * 0.6, W = stage.clientWidth - (open && !low ? open.offsetWidth + 8 : 0), H = stage.clientHeight - (low ? open.offsetHeight + 8 : 0), z0 = Math.min(W / MW, H / MH) * 0.985, tight = !low && (H - MH * z0) / 2 < (open ? 60 : 210) && W > 640;
    const z = tight ? Math.min((W - 72) / MW, (H - 60) / MH) : z0;                       // подсказка и кнопки масштаба — рядом с картой, не поверх
    pz.set(z, tight ? Math.max(8, (W - 64 - MW * z) / 2) : (W - MW * z) / 2, tight ? Math.max(8, (H - 52 - MH * z) / 2) : (H - MH * z) / 2, anim); fitted = true;
  };
  const opt = { secret: 1 };
  const makeBase = () => {
    const S = clamp(Math.min(stage.clientWidth / MW, stage.clientHeight / MH) * dpr(), 0.8, 1.4);
    if (!base || Math.abs(base.S - S) > 0.15) base = new MAPS.View(mapCv, { S, season, opt });
    return base;
  };
  let sharpT = 0;
  function sharpen(wait = 160) {
    clearTimeout(sharpT);
    if (!ready) return;
    const need = pz.z * dpr() > base.S * 1.2;
    if (!need) { near = null; nearCv.hidden = true; return; }
    sharpT = setTimeout(() => {
      if (act || pz.busy()) return sharpen();
      const a = pz.toWorld(stage.getBoundingClientRect().left, stage.getBoundingClientRect().top), x0 = clamp(Math.floor(a.x - 12), 0, MW - 20), y0 = clamp(Math.floor(a.y - 12), 0, MH - 20);
      const x1 = clamp(Math.ceil(a.x + stage.clientWidth / pz.z + 12), x0 + 20, MW), y1 = clamp(Math.ceil(a.y + stage.clientHeight / pz.z + 12), y0 + 20, MH), W = x1 - x0, H = y1 - y0;
      const S = Math.min(pz.z * dpr(), 5, Math.sqrt(2.4e6 / (W * H)));
      if (S <= base.S * 1.1) { near = null; nearCv.hidden = true; return; }
      near = new MAPS.View(nearCv, { S, x0, y0, w: W, h: H, season, opt });
      near.set(w, style);
      Object.assign(nearCv.style, { left: x0 + 'px', top: y0 + 'px', width: near.W / S + 'px', height: near.Q / S + 'px' });
      nearCv.hidden = false;
    }, wait);
  }
  let fullT = 0;
  /* страны, народы, веры: одна кисть и одна панель, выбранное — kin; народы и веры видны цветным слоем поверх карты */
  const KIN = MAP.folks.KINDS, layCv = $('.wm-lay'); let kin = 'lands', layT = 0;
  function lay() {
    cancelAnimationFrame(layT);
    layT = requestAnimationFrame(() => { const on = ready && grp === 'own' && kin !== 'lands'; layCv.hidden = !on; if (on) MAP.folks.paint(layCv, w, kin, act?.t === 'paint'); });
  }
  function full() {                          // всё заново: сперва то, что на экране
    lay();
    cancelAnimationFrame(fullT);
    fullT = requestAnimationFrame(() => {
      if (near) { near.set(w, style); setTimeout(() => { base.set(w, style); over(); }, 30); } else base.set(w, style);
      over();
    });
  }
  const remake = () => { MAP.rivers(w); MAP.roads(w); full(); };
  let queue = null;
  function tick() {
    if (!queue) return;
    const q = queue; queue = null; (near || base).part(...q);
    if (act) requestAnimationFrame(tick);
  }
  function touchArea(x0, y0, x1, y1) {
    if (queue) queue = [Math.min(queue[0], x0), Math.min(queue[1], y0), Math.max(queue[2], x1), Math.max(queue[3], y1)];
    else { queue = [x0, y0, x1, y1]; requestAnimationFrame(tick); }
  }

  /* ---------- отмена ---------- */
  const buttons = () => { $('[data-wm-undo]').disabled = !hist.length; $('[data-wm-redo]').disabled = !redo.length; };
  function keep() { hist.push(w.snap()); if (hist.length > 30) hist.shift(); redo = []; buttons(); }
  function step(a, b) {
    if (!a.length || act) return;
    b.push(w.snap()); w.back(a.pop()); close(); from = null; box = held = null;
    if (!w[kin].some(l => l.id === land)) land = w[kin][0]?.id || 0;
    buttons(); $('[data-wm-name]').value = w.title; full(); panel(); changed();
  }

  /* ---------- сохранение ---------- */
  const state = (t, bad) => { const s = $('[data-wm-state]'); s.textContent = t; s.classList.toggle('bad', !!bad); };
  let dirty = false, saving = null, saveT = 0, picT = 0, sig = cfg.sig || '', drawn = cfg.fresh ? sig : '', stopPic = false, stuck = false;
  function changed() {
    if (!ready || stuck) return;
    dirty = true; stopPic = true; clearTimeout(saveT); clearTimeout(picT); state('Сохраняю…');
    saveT = setTimeout(save, 1500);
  }
  const zip = async buf => (window.CompressionStream ? new Response(new Blob([buf]).stream().pipeThrough(new CompressionStream('gzip'))).blob() : new Blob([buf]));
  async function form(extra = {}) {
    const f = new FormData(), bare = Object.assign(new MAP.World(), w, { places: [] });
    f.append('csrf_token', cfg.csrf); f.append('title', w.title || 'Новая карта'); f.append('style', style); f.append('miles', w.miles); f.append('rev', rev); f.append('known', JSON.stringify(known));
    f.append('seasons', cfg.seasons && !w.look.deep ? '1' : '0');
    f.append('places', JSON.stringify(w.places.map(p => ({ id: p.id, x: p.x / MW, y: p.y / MH, title: p.t, kind: p.k, cap: p.cap ? 1 : 0, hidden: p.hidden ? 1 : 0, article: p.article || '', note: p.note || '', secret: p.secret || '' }))));
    for (const k in extra) f.append(k, extra[k]);
    f.append('world', await zip(MAP.pack(bare)), 'world.tmap');
    return f;
  }
  const post = async (url, f) => {
    const r = await fetch(url, { method: 'POST', body: f, headers: { 'X-Requested-With': 'fetch' } }), j = await r.json().catch(() => ({ ok: false, error: 'Сайт не ответил. Карта осталась в этом окне.' }));
    return Object.assign(j, { status: r.status });
  };
  function renumber(ids) {                   // новые места получили настоящие номера
    const fix = o => {
      o.places.forEach(p => { if (ids[p.id]) p.id = ids[p.id]; });
      o.roads.forEach(r => { r.a = ids[r.a] || r.a; r.b = ids[r.b] || r.b; });
    };
    fix(w); hist.forEach(fix); redo.forEach(fix);
  }
  async function save() {
    if (saving) return saving;
    if (!dirty && cfg.mid) return true;
    clearTimeout(saveT); dirty = false; state('Сохраняю…');
    saving = (async () => {
      let j;
      try { j = await post(cfg.mid ? cfg.save : cfg.create, await form(cfg.mid ? {} : cfg.link || {})); } catch (_) { j = { ok: false, error: 'Нет связи с сайтом. Карта осталась в этом окне.' }; }
      if (!j.ok) {
        dirty = true; stuck = !!j.conflict; state(j.error || 'Не сохранилось', 1);
        if (!j.conflict) saveT = setTimeout(save, 8000);
        return false;
      }
      if (!cfg.mid) {
        Object.assign(cfg, { mid: j.mid, world: j.world, save: j.save, picture: j.picture, draw: j.draw, back: j.back, link: null });
        history.replaceState(null, '', j.draw); $('[data-wm-back]').href = j.back;
      }
      rev = j.rev; renumber(j.ids || {}); known = w.places.map(p => p.id).filter(k => k > 0);
      if (j.sig) { sig = j.sig; if (j.season !== undefined && j.season !== season) { season = j.season; reseason(); } }
      state('Сохранено');
      return true;
    })();
    const good = await saving; saving = null;
    if (good && !sig) { dirty = true; return save(); }                       // только что создана: второй ответ несёт подпись картинки
    if (good && dirty) saveT = setTimeout(save, 700); else if (good) { clearTimeout(picT); picT = setTimeout(() => picture(), 6000); }
    return good;
  }
  async function picture(onStep) {           // картинка для игроков, телевизора и экрана «Карта»
    if (!cfg.mid || !sig || drawn === sig) return true;
    const mine = sig; stopPic = false; await MAPS.fonts(style, w);
    const cv = await MAPS.picture(w, style, { S: 2, season, onStep, stop: () => stopPic && !onStep });
    if (!cv || mine !== sig) return false;
    const blob = await new Promise(r => cv.toBlob(r, 'image/webp', 0.93)), f = new FormData();
    f.append('csrf_token', cfg.csrf); f.append('sig', mine); f.append('season', season); f.append('lands', JSON.stringify(cv.lands || [])); f.append('file', blob, 'map');
    const j = await post(cfg.picture, f).catch(() => ({ ok: false }));
    if (j.ok) drawn = mine;
    return j.ok;
  }
  window.addEventListener('beforeunload', e => { if (dirty || saving) e.preventDefault(); });
  function reseason() { base = near = null; makeBase(); full(); sharpen(0); }

  /* ---------- окно ожидания ---------- */
  const wait = (t, p) => { $('[data-wm-wait]').hidden = t == null; if (t != null) { $('[data-wm-wait-t]').textContent = t; $('[data-wm-wait-p]').value = p || 0; } };
  async function done(href) {
    close(); wait('Сохраняю карту', 0);
    if (dirty || saving || !cfg.mid) { while (saving) await saving; if (dirty || !cfg.mid) { dirty = true; if (!(await save())) return wait(null); } }
    clearTimeout(picT);
    for (let k = 0; k < 3 && drawn !== sig; k++) { wait('Рисую картинку для игроков', 0.05); await picture(p => wait('Рисую картинку для игроков', p * 0.9)); }
    dirty = false; location.href = href || cfg.back;
  }

  /* ---------- раздел и инструмент ---------- */
  const rail = $('[data-wm-rail]'), opts = $('[data-wm-opts]');
  rail.innerHTML = GROUPS.map(([k, n]) => `<button type="button" role="tab" data-g="${k}" aria-selected="${k === grp}">${svg(ICON[k])}<span>${n}</span></button>`).join('');
  const paints = () => PAINT.includes(grp) && !NOT_PAINT.includes(tool) && !(grp === 'own' && !w[kin].length);
  function say(t) { hint.textContent = t; }
  const tip = () => say((deep() && (UNDER_HINT[tool] || UNDER_HINT[grp])) || ((grp === 'own' ? KIN[kin].tip : HINT[tool] ?? HINT[grp] ?? '')));
  function setGroup(k) {
    grp = k; const g = GROUPS.find(q => q[0] === k); tool = lastTool[k] || g[2][0]?.[0] || k;
    from = null; box = held = null; close();
    rail.querySelectorAll('button').forEach(b => { const on = b.dataset.g === k; b.setAttribute('aria-selected', on); if (on) b.scrollIntoView({ block: 'nearest', inline: 'nearest' }); });
    panel(); tip(); over(); if (fitted && ready) fit();
  }
  function setTool(t) { tool = t; if (t !== 'trace') lastTool[grp] = t; from = null; close(); panel(); tip(); over(); if (fitted && ready) fit(); }
  const chip = (attr, key, on, inner, more = '') => `<button type="button" role="radio" data-${attr}="${key}" aria-checked="${!!on}"${more}>${inner}</button>`;
  function panel() {
    rail.querySelectorAll('[data-g=high], [data-g=wood]').forEach(b => (b.lastChild.textContent = called(b.dataset.g, GROUPS.find(q => q[0] === b.dataset.g)[1])));
    const g = GROUPS.find(q => q[0] === grp), sized = paints() || tool === 'canyon' || tool === 'cliff', forced = paints() && !NO_FORCE.includes(tool) && grp !== 'biome' && grp !== 'own';
    let h = '';
    if (grp === 'own') h = [...w[kin].map(l => chip('land', l.id, l.id === land, `<i style="background:${esc(l.c)}"></i>${esc(l.t || 'Без имени')}`)), w[kin].length ? chip('land', 0, land === 0, KIN[kin].none) : ''].join('');
    else if (grp === 'piece') h = held || box ? [['copy', 'Копия'], ['flip', 'Отразить'], ['drop', 'Убрать кусок'], ['none', 'Снять рамку']].map(([k, n]) => `<button type="button" data-piece="${k}">${n}</button>`).join('') : '';
    else if (grp === 'world') h = [['start', 'Новый мир'], ['region', 'Карта региона'], ['trace', 'Обвести картинку'], ['climate', 'Климат сам']].filter(([k]) => k !== 'climate' || !deep()).map(([k, n]) => `<button type="button" data-do="${k}"${k === 'region' ? ` aria-pressed="${tool === 'region'}"` : ''}>${n}</button>`).join('');
    else h = g[2].map(([k, n]) => chip('t', k, k === tool, (grp === 'stamp' ? `<canvas width="68" height="68" data-st="${k.split(':')[1]}"></canvas>` : '') + called(k, n))).join('');
    opts.innerHTML = `<div class="wm-tools" role="${grp === 'world' || grp === 'piece' ? 'group' : 'radiogroup'}" aria-label="${g[1]}">${h}</div>` + (sized ? `<div class="wm-sl"><label>Размер <input type="range" data-wm-size min="14" max="190" value="${size}"></label>${forced ? `<label>Сила <input type="range" data-wm-force min="10" max="100" value="${force}"></label>` : ''}</div>` : '');
    opts.querySelectorAll('[data-st]').forEach(cv => { const c = cv.getContext('2d'), k = cv.dataset.st, big = k === 'compass' ? 0.6 : 'ship serpent whale dragon great whirl bones'.includes(k) ? 0.66 : 1; c.translate(34, 'whale serpent ship whirl'.includes(k) ? 46 : k === 'compass' ? 34 : 52); c.scale(big, big); MAPS.stamp(c, { k, x: 0, y: 0, s: 1, r: 7 }, base ? base.K : {}); });
    const on = opts.querySelector('[aria-checked=true]'), row = opts.querySelector('.wm-tools'); if (on) row.scrollLeft = on.offsetLeft - row.offsetLeft - 60;
    aside();
  }
  opts.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.t) setTool(b.dataset.t);
    if (b.dataset.land) { land = +b.dataset.land; panel(); }
    if (b.dataset.piece) pieceDo(b.dataset.piece);
    if (b.dataset.do) doIt(b.dataset.do);
  });
  opts.addEventListener('input', e => { if (e.target.matches('[data-wm-size]')) { size = +e.target.value; ring = 1; over(); clearTimeout(ringT); ringT = setTimeout(() => { ring = 0; over(); }, 700); } if (e.target.matches('[data-wm-force]')) force = +e.target.value; });
  let ring = 0, ringT = 0;
  rail.addEventListener('click', e => { const b = e.target.closest('[data-g]'); if (b) setGroup(b.dataset.g); });

  /* ---------- боковая панель: страны, мир ---------- */
  const sw = (k, on, t) => `<label class="switch"><input type="checkbox" data-look="${k}" ${on ? 'checked' : ''}><span class="slider"></span> ${t}</label>`;
  let crowd = 30;                            // сколько мест добавит «Заселить»
  const dice = (what, t) => `<button type="button" class="icon-btn" ${what} aria-label="${t}" data-tip="${t}"><svg class="ic" aria-hidden="true"><use href="${root.dataset.icons}#u-dice"/></svg></button>`;
  function aside() {
    lay();
    side.hidden = grp !== 'own' && grp !== 'world';
    hooks.panel?.();
    const Q = KIN[kin];
    if (grp === 'own') side.innerHTML = `<div class="wm-seg" role="group" aria-label="Что красить">${Object.entries(KIN).map(([k, q]) => `<button type="button" data-kin="${k}" aria-pressed="${k === kin}">${q.t}</button>`).join('')}</div>
      <ul class="wm-lands">${w[kin].map(l => `<li class="${l.id === land ? 'on' : ''}" data-id="${l.id}"><input type="color" value="${esc(l.c)}" aria-label="${Q.color}"><input type="text" value="${esc(l.t)}" maxlength="50" placeholder="${Q.ph}" aria-label="${Q.ph}">${kin === 'lands' ? hooks.crest?.(l) || '' : ''}<button type="button" class="icon-btn" data-kill aria-label="${Q.kill}">✕</button>${kin === 'lands' ? `<div class="wm-named"><select data-ps-fluid data-lang aria-label="Язык названий">${MAP.names.list.map(([k, n]) => `<option value="${k}"${k === MAP.names.lang(w, l) ? ' selected' : ''}>${n} названия</option>`).join('')}</select>${dice('data-renames', 'Новые названия местам страны')}</div>` : ''}</li>`).join('')}</ul>
      <div class="wm-acts"><button type="button" class="btn btn-ghost" data-do="land">${Q.add}</button><button type="button" class="btn btn-ghost" data-do="claim">${Q.go || 'От столиц'}</button>${kin === 'lands' && hooks.crest && w.lands.length ? '<button type="button" class="btn btn-ghost wide" data-do="allies">Сделать фракциями</button>' : ''}</div>${kin === 'lands' ? sw('borders', w.look.borders, 'Границы на карте') : ''}`;
    if (tool === 'region' && box) {
      const m = (box[2] - box[0]) / MW * w.miles, n = m < 10 ? Math.round(m * 10) / 10 : Math.round(m);
      side.innerHTML = `<h2>Карта региона</h2><p class="wm-num"><b>${String(n).replace('.', ',')}</b> ${plural(Math.round(m), 'миля', 'мили', 'миль')} в ширину</p>
        <p class="muted small">Кусок станет отдельной картой: берега, реки, дороги и места перейдут туда, останется дорисовать мелочи.</p>
        <div class="wm-acts"><button type="button" class="btn btn-ghost" data-do="unbox">Отмена</button><button type="button" class="btn" data-do="grow">Создать</button></div>`;
    } else if (grp === 'world') side.innerHTML = `<h2>Мир</h2><label>Ширина карты, миль <input inputmode="decimal" maxlength="7" value="${w.miles}" data-miles></label>
      <label>Уровень моря <input type="range" min="-15" max="25" value="${Math.round(w.sea * 100)}" data-sea></label>
      ${MapFontPick.whole(w.look.font)}
      <div class="wm-sws">${sw('labels', w.look.labels, 'Названия')}${sw('fields', w.look.fields, 'Поля вокруг деревень')}${sw('borders', w.look.borders, 'Границы стран')}${sw('decor', w.look.decor, deep() ? 'Рамка и название' : 'Рамка, компас и корабль')}${deep() ? '' : sw('seasons', cfg.seasons, 'Времена года по дате кампании')}</div>
      ${style === 'hex' ? '' : `<label>Сетка с номерами <select data-grid><option value="0">Нет</option>${MAPS.gridSizes(w).map(n => `<option value="${n}"${n === w.look.grid ? ' selected' : ''}>Гекс — ${MAPS.gridMiles(n)}</option>`).join('')}</select></label>`}
      ${deep() ? '' : `<h3>Заселить</h3><div class="wm-settle"><label>Новых мест: <b data-settle-n>${crowd}</b> <input type="range" min="5" max="80" step="5" value="${crowd}" data-settle></label><button type="button" class="btn btn-ghost" data-do="settle">Заселить</button></div><h3>Находки в глуши</h3><div class="wm-finds"><p>Тайные места вдали от дорог, у каждого своя зацепка</p><button type="button" class="btn btn-ghost" data-do="finds">Раскидать</button></div>`}
      <h3>Забрать себе</h3><div class="wm-acts"><button type="button" class="btn btn-ghost" data-do="png">Картинка</button><button type="button" class="btn btn-ghost" data-do="file">Файл карты</button><button type="button" class="btn btn-ghost wide" data-do="azgaar">Файл для Azgaar</button></div>`;
  }
  let sea0 = 0, nameT = 0;
  function settle() {
    keep(); const got = MAP.settle(w, crowd), ports = got.filter(p => p.k === 'port').length;
    if (!got.length) { hist.pop(); buttons(); return say('Селить некуда: нужна ровная земля у берега, у реки или просто без гор.'); }
    full(); changed(); say(`Новых мест: ${got.length}${got.length < crowd ? ' — больше не уместилось' : ''}, из них портов: ${ports}. Вернуть как было — «Отменить».`);
  }
  function finds() {
    keep(); const got = MAP.finds(w, MAP.finds.much(w));
    if (!got.length) { hist.pop(); buttons(); return say('Пустых мест вдали от дорог больше нет.'); }
    full(); changed(); say(`Находок: ${got.length}. Игроки их не видят; зацепка — в карточке места, поле «Тайна».`);
  }
  side.addEventListener('input', e => {
    const i = e.target, li = i.closest('[data-id]');
    if (i.matches('[data-settle]')) { crowd = +i.value; side.querySelector('[data-settle-n]').textContent = crowd; return; }
    if (i.matches('[data-sea]')) { if (!sea0) { keep(); sea0 = 1; } w.sea = i.value / 100; full(); }
    if (li && !i.matches('[data-lang]')) { const l = w[kin].find(q => q.id === +li.dataset.id); if (i.type === 'color') { l.c = i.value; clearTimeout(nameT); nameT = setTimeout(() => { full(); changed(); }, 200); } else l.t = i.value; }
  });
  side.addEventListener('change', e => {
    const i = e.target;
    if (i.matches('[data-sea]')) { sea0 = 0; remake(); changed(); const f = Math.round(Math.abs(w.sea) * 480) * 10; say(f ? `Море ${w.sea > 0 ? 'выше' : 'ниже'} обычного на ${spaced(f)} футов.` : 'Море на обычном уровне.'); }
    if (i.matches('[data-miles]')) { const v = parseFloat(i.value.replace(',', '.')); if (v >= 1 && v <= 100000) { keep(); const k = MAPS.gridSizes(w).indexOf(w.look.grid); w.miles = v; if (w.look.grid) w.look.grid = MAPS.gridSizes(w)[Math.max(0, k)] || MAPS.gridSizes(w)[0]; full(); panel(); changed(); } else i.value = w.miles; }
    if (i.matches('[data-grid]')) { keep(); w.look.grid = +i.value; full(); changed(); }
    if (i.dataset.look === 'seasons') { cfg.seasons = i.checked ? 1 : 0; changed(); }
    else if (i.dataset.look) { keep(); w.look[i.dataset.look] = i.checked ? 1 : 0; full(); changed(); }
    if (i.matches('[data-lang]')) { keep(); w.lands.find(q => q.id === +i.closest('[data-id]').dataset.id).n = i.value; changed(); return say('Новые места этой страны назовутся на выбранном языке. Кость рядом переименует и прежние.'); }
    if (i.closest('[data-id]')) { panel(); full(); changed(); }
  });
  side.addEventListener('click', e => {
    const li = e.target.closest('[data-id]'), to = e.target.closest('[data-kin]')?.dataset.kin;
    if (to) { kin = to; land = w[kin][0]?.id || 0; panel(); tip(); over(); return side.querySelector(`[data-kin=${kin}]`).focus(); }
    if (e.target.closest('[data-mf-font]')) return MapFontPick.open({ value: w.look.font || '', text: w.title, none: 'Как у стиля карты', done: async id => { await MapFonts.need([id]); keep(); if (id) w.look.font = id; else delete w.look.font; full(); changed(); aside(); } });
    if (li && e.target.closest('[data-renames]')) {        // места со статьёй в вики уже известны отряду — их не трогаем
      const l = w.lands.find(q => q.id === +li.dataset.id), own = w.places.filter(p => !p.article && MAP.names.landAt(w, p.x, p.y) === l); if (!own.length) return say('В этой стране пока нет мест без статьи вики.');
      keep(); own.forEach(p => (p.t = '')); own.forEach(p => (p.t = MAP.names.at(w, p.k, p.x, p.y))); full(); changed(); return say(`Новые названия: ${own.length}. Вернуть прежние — «Отменить».`);
    }
    if (li && e.target.closest('[data-kill]')) { keep(); const id = +li.dataset.id; w[kin] = w[kin].filter(l => l.id !== id); const own = w[KIN[kin].L]; for (let i = 0; i < own.length; i++) if (own[i] === id) own[i] = 0; land = w[kin][0]?.id || 0; panel(); full(); changed(); }
    else if (li && land !== +li.dataset.id && !e.target.matches('input')) { land = +li.dataset.id; panel(); }
    const b = e.target.closest('[data-do]'); if (b) doIt(b.dataset.do);
  });
  function doIt(b) {
    if (b === 'land') { keep(); const id = 1 + Math.max(0, ...w[kin].map(l => l.id)); if (id > 250) return; const l = { id, t: '', c: LANDS[(id - 1) % LANDS.length] }; if (kin === 'lands') { l.n = MAP.names.lang(w, l); l.t = MAP.names.fresh(w, l.n, 'land'); if (id === 1) w.look.borders = 1; } w[kin].push(l); land = id; panel(); side.querySelector(`[data-id="${id}"] input[type=text]`)?.select(); changed(); }
    if (b === 'claim' && kin !== 'lands') { keep(); if (MAP.folks.spread(w, kin)) { land = w[kin][0]?.id || 0; panel(); changed(); } else { hist.pop(); buttons(); say('Сначала нужна суша.'); } return; }
    if (b === 'claim') { keep(); if (MAP.claim(w)) { w.look.borders = 1; land = w.lands[0].id; panel(); full(); changed(); } else { hist.pop(); buttons(); say('Отметьте хотя бы у одного города «Столица»: от неё разойдётся страна.'); } }
    if (b === 'settle') settle();
    if (b === 'finds') finds();
    if (b === 'climate') { keep(); MAP.climate(w); full(); changed(); }
    if (b === 'region') { box = null; setTool(tool === 'region' ? 'world' : 'region'); }
    if (b === 'unbox') { box = null; panel(); tip(); over(); }
    if (b === 'grow' && box) { const q = box.map((v, i) => (v / (i % 2 ? MH : MW)).toFixed(5)).join(','); (async () => { if (!cfg.mid) await save(); if (cfg.mid) done(`${cfg.fresh_url}?region=${cfg.mid}&box=${q}`); })(); }
    hooks.act?.(b);
  }

  /* ---------- карточка выбранного ---------- */
  function close() { if (pop.hidden) { sel = null; return; } pop.hidden = true; sel = null; over(); }
  const POP = {
    place: p => `<h2>Место</h2><div class="wm-named"><label>Название <input data-f="t" maxlength="100" value="${esc(p.t)}" autocomplete="off"></label>${dice('data-other', 'Другое название')}</div>
      <label>Вид <select data-f="k">${KINDS.map(([k, n]) => `<option value="${k}"${k === p.k ? ' selected' : ''}>${n}</option>`).join('')}</select></label>
      <div class="wm-two"><label class="switch"><input type="checkbox" data-f="cap" ${p.cap ? 'checked' : ''}><span class="slider"></span> Столица</label><label class="switch"><input type="checkbox" data-f="hidden" ${p.hidden ? 'checked' : ''}><span class="slider"></span> Видно только мне</label></div>
      <label>Статья вики <input data-f="article" list="wm-articles" maxlength="240" value="${esc(p.article)}" autocomplete="off"></label><label>Заметка <textarea data-f="note" rows="2" maxlength="600">${esc(p.note)}</textarea></label><label>Тайна <span class="muted small">(видите только вы)</span><textarea data-f="secret" rows="2" maxlength="1200">${esc(p.secret)}</textarea></label>`,
    name: n => `<h2>Подпись</h2><div class="wm-named"><label>Текст <input data-f="t" maxlength="75" value="${esc(n.t)}" autocomplete="off"></label>${dice('data-other', 'Другое название')}</div><div class="wm-seg" role="group" aria-label="Чему подпись">${NAMES.map(([k, t]) => `<button type="button" data-set="k:${k}" aria-pressed="${n.k === k}">${t}</button>`).join('')}</div><label>Размер <input type="range" data-f="s" min="0.5" max="3" step="0.05" value="${n.s || 1}"></label>${MapFontPick.fields(n)}`,
    river: r => `<h2>Река</h2><div class="wm-named"><label>Название <input data-f="t" maxlength="50" value="${esc(r.t)}" autocomplete="off"></label>${dice('data-other', 'Другое название')}</div><p class="muted small">Потяните русло, чтобы поправить изгиб.</p>`,
    road: r => r.sea ? `<h2>Морской путь</h2><p class="wm-lane">${esc(w.place(r.a)?.t)} — ${esc(w.place(r.b)?.t)}</p><label>Судно <select data-f="ship">${cfg.ships.map(q => `<option value="${q[0]}"${q[0] === r.ship ? ' selected' : ''}>${q[1]}</option>`).join('')}</select></label><p class="wm-lane" data-lane><b>${sail(r)}</b></p>` : `<h2>${esc(w.place(r.a)?.t)} — ${esc(w.place(r.b)?.t)}</h2><p class="muted small">Потяните дорогу, чтобы поправить изгиб.</p>`,
    cut: q => `<h2>${q.k === 'cliff' ? 'Скалы' : 'Каньон'}</h2><label>Ширина <input type="range" data-f="w" min="8" max="60" value="${Math.round(q.w)}"></label>`,
    stamp: q => `<h2>${esc(MAPS.STAMPS.find(s => s[0] === q.k)?.[1])}</h2><label>Размер <input type="range" data-f="s" min="0.5" max="3.5" step="0.05" value="${q.s}"></label>`,
    cross: q => `<h2>Переправа</h2><div class="wm-seg" role="group" aria-label="Переправа">${[['bridge', 'Мост'], ['ford', 'Брод'], ['ferry', 'Паром'], ['none', 'Ничего']].map(([k, t]) => `<button type="button" data-set="k:${k}" aria-pressed="${q.k === k}">${t}</button>`).join('')}</div>`,
  };
  function sail(r) {                          // сколько плыть: мили по линии и дни выбранным судном
    const n = r.p.reduce((s, q, i) => s + (i ? Math.hypot(q[0] - r.p[i - 1][0], q[1] - r.p[i - 1][1]) : 0), 0) / MW * w.miles, s = cfg.ships.find(q => q[0] === r.ship) || cfg.ships[0], d = n / s[2], m = Math.max(1, Math.round(n)), q = Math.max(1, Math.round(d));
    return `${m} ${plural(m, 'миля', 'мили', 'миль')}, ` + (d < 0.8 ? `${Math.max(1, Math.round(d * s[3]))} ч.` : `${q} ${plural(q, 'день', 'дня', 'дней')}`);
  }
  const KILL = { place: 'Убрать место', name: 'Убрать', river: 'Убрать реку', road: 'Убрать дорогу', cut: 'Убрать', stamp: 'Убрать' };
  function open(type, o, x, y, focus) {
    sel = { type, o, x, y, kept: false };
    const extra = (type === 'river' || type === 'road') && o.m ? '<button type="button" class="btn btn-ghost btn-small" data-auto>Пусть ищет сама</button>' : type === 'cut' && o.k === 'cliff' ? '<button type="button" class="btn btn-ghost btn-small" data-turn>Другая сторона</button>' : type === 'stamp' ? '<button type="button" class="btn btn-ghost btn-small" data-turn>Отразить</button>' : '';
    pop.innerHTML = POP[type](o) + `<div class="wm-pop-f">${KILL[type] ? `<button type="button" class="linkbtn wm-kill" data-kill>${o.sea ? 'Убрать путь' : KILL[type]}</button>` : ''}${extra}<button type="button" class="btn btn-small" data-ok>Готово</button></div>`;
    pop.hidden = false; putPop(); over();
    if (focus) { const i = pop.querySelector('input'); i.focus(); i.select(); }
  }
  function putPop() {
    if (!sel) return; if (innerWidth <= 640) { pop.style.left = pop.style.top = ''; return; }
    const W = pop.offsetWidth, H = pop.offsetHeight, x = sel.x * pz.z + pz.tx, y = sel.y * pz.z + pz.ty, sw = stage.clientWidth, sh = stage.clientHeight, gap = sel.type === 'name' ? 24 + Math.abs(Math.cos(sel.o.ang || 0)) * (sel.o.len / 2) * pz.z : 34, right = x + gap + W < sw - 8 || (x - gap - W < 8 && x < sw / 2);      // карточка подписи встаёт рядом с ней, а не поверх
    pop.style.left = clamp(right ? x + gap : x - gap - W, 8, Math.max(8, sw - W - 8)) + 'px'; pop.style.top = clamp(y - H / 2, 8, Math.max(8, sh - H - 8)) + 'px';
    if (sel.o.sea) {                       // карточка морского пути встаёт в тот угол, где путь под неё не попадает
      const under = (l, t) => sel.o.p.filter(q => { const a = q[0] * pz.z + pz.tx, b = q[1] * pz.z + pz.ty; return a > l - 16 && a < l + W + 16 && b > t - 16 && b < t + H + 16; }).length, R = Math.max(8, sw - W - 72), D = Math.max(8, sh - H - 56);
      const [l, t] = [[R, 8], [8, 8], [R, D], [8, D], [R / 2, D], [R / 2, 8], [R / 2, D / 2]].sort((u, v) => under(...u) - under(...v))[0]; pop.style.left = l + 'px'; pop.style.top = t + 'px';
    }
  }
  const edit = () => { if (sel && !sel.kept) { keep(); sel.kept = true; } };          // одна отмена на всю карточку
  let popT = 0;
  const redrawSoon = ms => { clearTimeout(popT); popT = setTimeout(() => { sel?.type === 'place' || sel?.type === 'road' || sel?.type === 'river' ? remake() : full(); changed(); }, ms); };
  pop.addEventListener('input', e => {
    const f = e.target.dataset.f; if (!f || !sel) return; edit();
    const o = target(); o[f] = e.target.type === 'checkbox' ? (e.target.checked ? 1 : 0) : e.target.type === 'range' ? +e.target.value : e.target.value;
    if (f === 't' && sel.type === 'place' && !o.t.trim()) o.t = ''; if (f === 'ship') pop.querySelector('[data-lane] b').textContent = sail(o); redrawSoon(e.target.type === 'range' ? 40 : 350);
  });
  pop.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.tagName === 'INPUT') { e.preventDefault(); close(); } if (e.key === 'Escape') { e.stopPropagation(); close(); stage.focus(); } });
  pop.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b || !sel) return;
    if (b.matches('[data-ok]')) return close();
    const type = sel.type;
    if (b.matches('[data-kill]')) {
      edit(); const o = target(), L = { place: 'places', name: 'names', river: 'rivers', road: 'roads', cut: 'cuts', stamp: 'stamps' }[type]; w[L] = w[L].filter(q => q !== o); if (type === 'place') w.roads = w.roads.filter(r => r.a !== o.id && r.b !== o.id);
      close(); remake(); return changed();
    }
    if (b.matches('[data-other]')) { const o = target(), i = pop.querySelector('[data-f=t]'); (sel.shown ||= []).push(i.value); i.value = MAP.names.at(w, type === 'river' ? 'river' : o.k, o.x, o.y, Math.random, sel.shown); return i.dispatchEvent(new Event('input', { bubbles: true })); }
    if (b.matches('[data-auto]')) { edit(); const o = target(); o.m = 0; close(); remake(); return changed(); }
    if (b.matches('[data-turn]')) { edit(); const o = target(); if (type === 'cut') o.side = -(o.side || 1); else o.f = o.f ? 0 : 1; full(); return changed(); }
    if (b.dataset.set) { edit(); const [k, v] = b.dataset.set.split(':'), o = target(); o[k] = v; pop.querySelectorAll('[data-set]').forEach(q => q.setAttribute('aria-pressed', q === b)); full(); changed(); }
  });
  MapFontPick.wire(pop, { get: () => (sel && sel.type === 'name' ? target() : null), edit, done: ms => redrawSoon(ms) });
  const target = () => sel.o;                // объект в мире; после keep() массивы те же, копии ушли в историю

  /* ---------- что под пальцем ---------- */
  const reach = px => px / pz.z;             // точки экрана → единицы карты
  const hitPlace = (x, y) => w.places.map(p => [Math.hypot(p.x - x, p.y - 7 - y), p]).filter(q => q[0] < Math.max(20, reach(20))).sort((a, b) => a[0] - b[0])[0]?.[1];
  const hitStamp = (x, y) => w.stamps.map(p => [Math.hypot(p.x - x, p.y - 14 * p.s - y) / p.s, p]).filter(q => q[0] < Math.max(24, reach(18))).sort((a, b) => a[0] - b[0])[0]?.[1];
  const hitCut = (x, y) => MAP.nearest(w.cuts, x, y, Math.max(11, reach(16)));
  const ends = n => { const c = Math.cos(n.ang || 0), s = Math.sin(n.ang || 0), h = n.len / 2, b = n.bend || 0; return [[n.x - c * h, n.y - s * h], [n.x + c * h, n.y + s * h], [n.x + s * b, n.y - c * b]]; };
  const hitName = (x, y) => w.names.map(n => { const c = Math.cos(n.ang || 0), s = Math.sin(n.ang || 0), dx = x - n.x, dy = y - n.y, u = dx * c + dy * s, v = -dx * s + dy * c, t = u / (n.len / 2 || 1); return [Math.abs(t) < 1.06 ? Math.abs(v + (n.bend || 0) * (1 - t * t)) : 1e9, n]; }).filter(q => q[0] < Math.max(18, reach(16))).sort((a, b) => a[0] - b[0])[0]?.[1];
  const roomy = p => [clamp(p[0], 14, MW - 14), clamp(p[1], 14, MH - 14)];

  /* ---------- кисть ---------- */
  function dab(a, b) {
    const op = tool === 'own' || grp === 'own' ? [KIN[kin].op, land] : tool.split(':'), n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / (size * 0.28)));
    for (let k = 1; k <= n; k++) MAP.brush(w, op[0], a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n, size, NO_FORCE.includes(tool) ? 1 : force / 100, { k: +op[1] || 0, h0: act.h0 });
    const r = size * 1.35;
    if (grp === 'own' && kin !== 'lands') return lay();
    touchArea(Math.min(a[0], b[0]) - r, Math.min(a[1], b[1]) - r, Math.max(a[0], b[0]) + r, Math.max(a[1], b[1]) + r);
  }

  /* ---------- нажали, ведём, отпустили ---------- */
  const pos = e => { const q = pz.toWorld(e.clientX, e.clientY); return [q.x, q.y]; };
  const fingers = new Set();
  const inMap = p => p[0] >= 0 && p[1] >= 0 && p[0] <= MW && p[1] <= MH;
  function press(p, e) {
    const [x, y] = p;
    if (tool === 'trace') { hooks.trace?.(p); return; }
    if (sel && !(sel.type === 'name' && grabName(p))) close(); else if (sel) return;
    if (grp === 'piece') return pressPiece(p);
    if (!inMap(p)) return;
    if (tool === 'region') { act = box && x > box[0] && y > box[1] && x < box[2] && y < box[3] ? { t: 'slide', p, b: box } : { t: 'box', p, fix: 1 }; return; }
    if (paints()) { keep(); act = { t: 'paint', last: p, at: Date.now(), h0: w.h(x, y) + w.sea }; if (grp === 'own' && kin === 'lands' && !w.look.borders) { w.look.borders = 1; } dab(p, p); if (tool === 'raise' || tool === 'lower') act.timer = setInterval(() => dab(act.last, act.last), 90); return; }
    if (grp === 'place') { const q = hitPlace(x, y); act = q ? { t: 'place', o: q, dx: x - q.x, dy: y - q.y, n: 0 } : { t: 'tap', p }; return; }
    if (grp === 'stamp') { const q = hitStamp(x, y); act = q ? { t: 'stamp', o: q, dx: x - q.x, dy: y - q.y, n: 0 } : { t: 'tap', p }; return; }
    if (tool === 'canyon' || tool === 'cliff') { act = { t: 'line', p: [p], hit: hitCut(x, y)?.o }; return; }
    if (tool === 'river' || tool === 'road' || tool === 'lane') {
      if (tool !== 'river' && hitPlace(x, y)) { act = { t: 'tap', p }; return; }
      const q = MAP.nearest(tool === 'river' ? w.rivers : w.roads, x, y, Math.max(9, reach(15)));
      act = q ? { t: 'bend', type: tool === 'river' ? 'river' : 'road', o: q.o, i: q.i, p0: q.o.p, m0: q.o.m, x, y, n: 0 } : { t: 'tap', p }; return;
    }
    if (grp === 'name' && tool !== 'name:river') { const q = hitName(x, y); if (q) { act = { t: 'name', o: q, h: 3, dx: x - q.x, dy: y - q.y, n: 0 }; return; } }
    act = { t: 'tap', p };
  }
  function grabName(p) {                     // ручки открытой подписи
    const n = sel.o, k = ends(n).findIndex(q => Math.hypot(q[0] - p[0], q[1] - p[1]) < reach(24)); if (k < 0) return hitName(...p) === n && ((act = { t: 'name', o: n, h: 3, dx: p[0] - n.x, dy: p[1] - n.y, n: 0, open: 1 }), true);
    act = { t: 'name', o: n, h: k, n: 0, open: 1 }; return true;
  }
  const dragging = q => { if (act.n++ === 3) { sel ? edit() : keep(); } return act.n > 3 && q; };
  function drag(p, e) {
    const [x, y] = p, o = act.o;
    if (act.t === 'paint') { for (const q of (e.getCoalescedEvents?.() || [e]).slice(-8)) { const z = pos(q); if (Math.hypot(z[0] - act.last[0], z[1] - act.last[1]) > size * 0.12) { dab(act.last, z); act.last = z; } } }
    else if (act.t === 'line') { const l = act.p[act.p.length - 1]; if (Math.hypot(l[0] - x, l[1] - y) > 6) { act.p.push(roomy(p)); over(); } }
    else if (act.t === 'place' || act.t === 'stamp') { if (dragging(1)) { [o.x, o.y] = roomy([x - act.dx, y - act.dy]); full(); } }
    else if (act.t === 'bend') { if (dragging(1)) { o.p = MAP.pull(act.p0, act.i, x - act.x, y - act.y, 55, act.type === 'road'); o.m = 1; if (act.type === 'road') MAP.runs(w, o); full(); } }
    else if (act.t === 'name') { if (dragging(1)) { if (act.h === 3) [o.x, o.y] = roomy([x - act.dx, y - act.dy]); else if (act.h === 2) { const c = Math.cos(o.ang || 0), s = Math.sin(o.ang || 0); o.bend = clamp((x - o.x) * s - (y - o.y) * c, -o.len / 2, o.len / 2); } else { const E = ends(o), a = E[1 - act.h], q = act.h ? [a, p] : [p, a], L = Math.hypot(q[1][0] - q[0][0], q[1][1] - q[0][1]); if (L > 50) { o.x = (a[0] + x) / 2; o.y = (a[1] + y) / 2; o.len = L; o.ang = Math.atan2(q[1][1] - q[0][1], q[1][0] - q[0][0]); } } full(); if (sel) { sel.x = o.x; sel.y = o.y; } } }
    else if (act.t === 'box' && act.fix) { box = frame(act.p, x, y); over(); }
    else if (act.t === 'slide') { const b = act.b, W = b[2] - b[0], H = b[3] - b[1], X = clamp(b[0] + x - act.p[0], 0, MW - W), Y = clamp(b[1] + y - act.p[1], 0, MH - H); box = [X, Y, X + W, Y + H]; over(); }
    else if (act.t === 'box') { box = [Math.min(act.p[0], x), Math.min(act.p[1], y), Math.max(act.p[0], x), Math.max(act.p[1], y)].map((v, i) => clamp(v, 0, i % 2 ? MH : MW)); over(); }
    else if (act.t === 'lift') { act.d = [x - act.p[0], y - act.p[1]]; over(); }
  }
  function release(p) {
    const a = act; act = null; clearInterval(a.timer); const [x, y] = p, o = a.o;
    if (a.t === 'paint') { if (w.rivers.length || w.roads.length) { MAP.rivers(w); MAP.roads(w); } full(); changed(); return here(p); }
    if (a.t === 'line') {
      if (a.p.length < 3) { if (a.hit) open('cut', a.hit, x, y); else say('Проведите линию подлиннее.'); return over(); }
      keep(); const L = [a.p[0]]; for (const q of a.p) if (Math.hypot(q[0] - L[L.length - 1][0], q[1] - L[L.length - 1][1]) > 16) L.push(q); if (L.length < 2) L.push(a.p[a.p.length - 1]);
      const q = { k: tool, w: clamp(size * 0.42, 9, 60), side: 1, p: L }; w.cuts.push(q); if (tool === 'canyon') MAP.carve(w, q); remake(); return changed();
    }
    if (a.fix || a.t === 'slide') { if (a.fix && (!box || box[2] - box[0] < 80)) { const X = clamp(x - 200, 0, MW - 400), Y = clamp(y - 125, 0, MH - 250); box = [X, Y, X + 400, Y + 250]; } panel(); say('Рамку можно передвинуть или обвести заново.'); return over(); }
    if (a.t === 'box') { if (!box || box[2] - box[0] < 24 || box[3] - box[1] < 24) box = null; panel(); say(box ? 'Потяните кусок, чтобы перенести его.' : HINT.piece); return over(); }
    if (a.t === 'lift') { if (a.d) movePiece(a.d); return over(); }
    if (a.n > 3) { a.t === 'place' || a.t === 'bend' ? remake() : full(); if (sel) putPop(); return changed(); }
    if (a.t === 'place') return open('place', o, o.x, o.y);
    if (a.t === 'stamp') return open('stamp', o, o.x, o.y);
    if (a.t === 'name') return a.open ? 0 : open('name', o, o.x, o.y);
    if (a.t === 'bend') return open(a.type, o, x, y);
    if (a.t === 'tap') tap(roomy(p));
  }
  function frame(a, x, y) {                  // рамка региона: пропорции карты, от точки, где нажали, в сторону пальца
    const sx = x < a[0] ? -1 : 1, sy = y < a[1] ? -1 : 1, W = Math.min(Math.max(Math.abs(x - a[0]), Math.abs(y - a[1]) * 1.6), sx > 0 ? MW - a[0] : a[0], (sy > 0 ? MH - a[1] : a[1]) * 1.6), H = W / 1.6;
    return [sx > 0 ? a[0] : a[0] - W, sy > 0 ? a[1] : a[1] - H, sx > 0 ? a[0] + W : a[0], sy > 0 ? a[1] + H : a[1]];
  }
  function tap(p) {                          // короткое нажатие по пустому месту
    const [x, y] = p, [g, k] = tool.split(':');
    if (g === 'place') {
      if (w.h(x, y) < 0.004 && !'port danger treasure poi ruins tower'.includes(k)) return say('Здесь вода. Выберите место на суше.');
      keep(); const n = { id: Math.min(0, ...w.places.map(q => q.id)) - 1, k, x, y, t: MAP.names.at(w, k, x, y), cap: 0, hidden: 0, article: '', note: '' }; w.places.push(n); full(); changed(); open('place', n, x, y, 1); sel.kept = true;
    } else if (g === 'stamp') { keep(); const n = { k, x, y: y + 8, s: 1, f: 0, r: 1 + ((Math.random() * 999) | 0) }; w.stamps.push(n); full(); changed(); open('stamp', n, x, y); sel.kept = true; }
    else if (tool === 'river') { if (w.h(x, y) < 0) return say('Исток нужен на суше, лучше в горах.'); keep(); w.rivers.push({ x, y }); remake(); changed(); say(w.rivers[w.rivers.length - 1].p ? 'Река нашла путь. Измените рельеф, и она повернёт.' : 'Отсюда до моря слишком близко. Нажмите выше.'); }
    else if (tool === 'volc') { keep(); MAP.volcano(w, x, y, clamp(size * 0.8, 26, 90)); remake(); changed(); }
    else if (tool === 'road' || tool === 'lane') tapRoad(x, y);
    else if (tool === 'cross') {
      const L = MAP.crossings(w).concat(w.cross.filter(c => c.k === 'none')), c = L.filter(q => Math.hypot(q.x - x, q.y - y) < Math.max(18, reach(20)))[0], r = !c && MAP.nearest(w.rivers, x, y, Math.max(12, reach(16)));
      if (!c && !r) return say('Нажмите на переправу или на реку.');
      keep(); let q = c && w.cross.find(z => Math.hypot(z.x - c.x, z.y - c.y) < 30);
      if (!q) { const s = r && r.o.p, i = r && r.i, a = r ? Math.atan2(s[Math.min(s.length - 1, i + 2)][1] - s[Math.max(0, i - 2)][1], s[Math.min(s.length - 1, i + 2)][0] - s[Math.max(0, i - 2)][0]) + Math.PI / 2 : 0; q = c ? { x: c.x, y: c.y, k: c.k } : { x: s[i][0], y: s[i][1], k: 'bridge', own: 1, a }; w.cross.push(q); }
      full(); changed(); open('cross', q, q.x, q.y); sel.kept = true;
    } else if (tool === 'name:river') { const q = MAP.nearest(w.rivers, x, y, Math.max(12, reach(18))); if (q) open('river', q.o, x, y, 1); else say('Здесь реки нет.'); }
    else if (g === 'name') { keep(); const n = { t: { sea: 'Тихое море', mount: 'Серые горы', wood: 'Старый лес', land: 'Дальний край' }[k], x, y, len: k === 'sea' ? 300 : 210, bend: k === 'sea' ? 16 : 0, ang: 0, k }; w.names.push(n); full(); changed(); open('name', n, x, y, 1); sel.kept = true; }
    else if (grp === 'own' && !w.lands.length) say('Добавьте страну кнопкой «+ Страна» или раздайте земли от столиц.');
  }
  function tapRoad(x, y) {
    const q = hitPlace(x, y); const sea = tool === 'lane'; if (!q) { from = null; say(HINT[tool]); return over(); }
    if (!from || from === q) { from = from === q ? null : q; say(from ? `От «${q.t}» куда?` : HINT[tool]); return over(); }
    keep(); const k = w.roads.findIndex(r => !!r.sea === sea && ((r.a === from.id && r.b === q.id) || (r.a === q.id && r.b === from.id)));
    if (sea && k < 0) {
      const r = { a: from.id, b: q.id, sea: 1, ship: 'ship-sail' }, A = from; w.roads.push(r); MAP.roads(w); from = null;
      if (!r.p) { w.roads.pop(); hist.pop(); buttons(); say(`${A.t} — ${q.t}: морем не пройти. Место должно стоять у берега.`); return over(); }
      remake(); changed(); const m = r.p[r.p.length >> 1]; open('road', r, m[0], m[1]); sel.kept = true; say(`${A.t} — ${q.t}: морской путь проложен.`); return;
    }
    if (k >= 0) { w.roads.splice(k, 1); say(sea ? 'Морской путь убран.' : 'Дорога убрана.'); } else { w.roads.push({ a: from.id, b: q.id }); say(`${from.t} — ${q.t}: дорога проложена.`); }
    from = null; remake(); changed();
  }
  function here(p) {                         // что под мышью: местность и высота
    if (!inMap(p) || grp === 'world' && tool !== 'region' || act) return tip();
    if (tool === 'region') return box ? 0 : tip();
    if (deep()) { const v = w.h(...p); return say(v >= 0 ? 'Пещера.' : v > -MAP.ROCK ? 'Подземное озеро.' : 'Сплошная скала.'); }
    const h = w.h(...p), t = TERR[terr(w, ...p)], ft = spaced(Math.abs(Math.round(h * 480)) * 10);
    say(h < 0 ? `Море, глубина ${ft} ${plural(+ft.replace(/\D/g, ''), 'фут', 'фута', 'футов')}.` : `${t[0]}, ${ft} ${plural(+ft.replace(/\D/g, ''), 'фут', 'фута', 'футов')}.`);
  }

  /* ---------- кусок ---------- */
  function pressPiece(p) { if (box && p[0] > box[0] && p[1] > box[1] && p[0] < box[2] && p[1] < box[3]) { act = { t: 'lift', p, d: null, pic: ghost() }; return; } box = null; act = { t: 'box', p }; panel(); }
  function ghost() { const S = base.S, [a, b, c, d] = box, cv = document.createElement('canvas'); cv.width = Math.max(1, (c - a) * S); cv.height = Math.max(1, (d - b) * S); cv.getContext('2d').drawImage(mapCv, a * S, b * S, cv.width, cv.height, 0, 0, cv.width, cv.height); return cv; }
  const cellBox = () => box.map(v => Math.round(v / 4) * 4);
  function movePiece(d) { keep(); const b = cellBox(), pc = MAP.lift(w, b); MAP.drop(w, pc, b[0] + d[0], b[1] + d[1]); box = [b[0] + d[0], b[1] + d[1], b[2] + d[0], b[3] + d[1]]; remake(); changed(); }
  function pieceDo(k) {
    if (!box) return; const b = cellBox();
    if (k === 'none') box = null;
    else { keep(); if (k === 'drop') { MAP.lift(w, b); box = null; } else if (k === 'flip') MAP.drop(w, MAP.flip(MAP.lift(w, b)), b[0], b[1]); else { const W = b[2] - b[0], H = b[3] - b[1], x = b[2] + W + 10 < MW ? b[2] + 10 : Math.max(0, b[0] - W - 10); MAP.drop(w, MAP.lift(w, b, false), x, b[1], true); box = [x, b[1], x + W, b[1] + H]; say('Копия рядом. Перетащите её на место.'); } remake(); changed(); }
    panel(); over();
  }

  stage.addEventListener('pointerdown', e => {
    if (e.target.closest('.wm-pop, .wm-side, .wm-zoom, .wm-draft')) return;
    if (e.pointerType === 'pen') pen = true;
    fingers.add(e.pointerId);
    if (fingers.size > 1) return cancel();
    if (!ready || e.button || hand || space || (pen && e.pointerType === 'touch')) return;
    if (document.activeElement && document.activeElement !== stage && root.contains(document.activeElement)) document.activeElement.blur();
    stage.focus({ preventScroll: true }); cur = pos(e); press(cur, e); over();
  });
  stage.addEventListener('pointermove', e => {
    if (e.target.closest?.('.wm-pop, .wm-side, .wm-zoom, .wm-draft') && !act) return;
    cur = e.pointerType === 'touch' && !act ? null : pos(e);
    if (act && fingers.size === 1) drag(cur, e); else if (e.pointerType === 'mouse' && !fingers.size && !from && !box) here(cur);
    over();
  });
  const lift = e => { fingers.delete(e.pointerId); if (!act) return; if (e.type === 'pointercancel') return cancel(); release(pos(e)); if (e.pointerType === 'touch') cur = null; over(); };
  stage.addEventListener('pointerup', lift); stage.addEventListener('pointercancel', lift);
  window.addEventListener('pointerup', e => fingers.delete(e.pointerId));
  stage.addEventListener('pointerleave', () => { if (!act) { cur = null; tip(); over(); } });
  function cancel() {                        // лёг второй палец: это не мазок, а жест
    if (!act) return; const a = act; act = null; clearInterval(a.timer); queue = null;
    if (a.t === 'paint' || a.n > 3) { if (a.t !== 'paint' || Date.now() - a.at < 700) { const s = hist.pop(); if (s) w.back(s); buttons(); remake(); } else { remake(); changed(); } }
    if (a.t === 'box') { box = null; panel(); } over();
  }

  /* ---------- рамки и ручки ---------- */
  let overT = 0;
  function over() { if (!overT) overT = requestAnimationFrame(paintOver); if (sel) putPop(); }
  function paintOver() {
    overT = 0; const d = dpr(), W = stage.clientWidth, H = stage.clientHeight;
    if (overCv.width !== Math.round(W * d) || overCv.height !== Math.round(H * d)) { overCv.width = Math.round(W * d); overCv.height = Math.round(H * d); }
    const c = oc, X = x => x * pz.z + pz.tx, Y = y => y * pz.z + pz.ty; c.setTransform(d, 0, 0, d, 0, 0); c.clearRect(0, 0, W, H); c.lineCap = c.lineJoin = 'round';
    const two = (path, dash = []) => { for (const [s, l] of [['rgba(0,0,0,.6)', 4], ['#fff', 1.8]]) { c.strokeStyle = s; c.lineWidth = l; c.setLineDash(dash); c.beginPath(); path(); c.stroke(); } c.setLineDash([]); };
    const dot = (x, y, r = 7) => { c.fillStyle = '#fff'; c.strokeStyle = '#1a1209'; c.lineWidth = 2; c.beginPath(); c.arc(X(x), Y(y), r, 0, 7); c.fill(); c.stroke(); };
    if (paints() && (cur || ring) && !hand) { const q = ring && !cur ? [(W / 2 - pz.tx) / pz.z, (H / 2 - pz.ty) / pz.z] : cur; two(() => c.arc(X(q[0]), Y(q[1]), size * pz.z, 0, 7)); }
    if (from) two(() => c.arc(X(from.x), Y(from.y - 7), 24 * pz.z + 6, 0, 7));
    if (act?.t === 'line') two(() => act.p.forEach((q, i) => (i ? c.lineTo(X(q[0]), Y(q[1])) : c.moveTo(X(q[0]), Y(q[1])))));
    if (sel?.type === 'name') { const E = ends(sel.o), n = sel.o, co = Math.cos(n.ang || 0), si = Math.sin(n.ang || 0); two(() => { for (let k = 0; k <= 24; k++) { const u = (k / 24 - 0.5) * n.len, v = -(n.bend || 0) * (1 - ((2 * u) / n.len) ** 2); c.lineTo(X(n.x + co * u - si * v), Y(n.y + si * u + co * v)); } }, [5, 5]); E.forEach(q => dot(...q, 8)); }
    if (sel && (sel.type === 'river' || sel.type === 'road') && sel.o.p) two(() => sel.o.p.forEach(q => c.lineTo(X(q[0]), Y(q[1]))), [6, 6]);
    if (sel?.type === 'cut') two(() => sel.o.p.forEach(q => c.lineTo(X(q[0]), Y(q[1]))), [6, 6]);
    if (sel?.type === 'place' || sel?.type === 'stamp') two(() => c.arc(X(sel.o.x), Y(sel.o.y - (sel.type === 'stamp' ? 14 * sel.o.s : 7)), (sel.type === 'stamp' ? 30 * sel.o.s : 24) * pz.z + 5, 0, 7), [5, 5]);
    if (box) {
      const D = (act?.t === 'lift' && act.d) || [0, 0], x = X(box[0] + D[0]), y = Y(box[1] + D[1]), bw = (box[2] - box[0]) * pz.z, bh = (box[3] - box[1]) * pz.z;
      if (act?.t === 'lift' && act.d) { c.globalAlpha = 0.85; c.drawImage(act.pic, x, y, bw, bh); c.globalAlpha = 1; }
      two(() => c.rect(x, y, bw, bh), [8, 6]);
    }
    hooks.over?.(c, X, Y, two);
  }

  /* ---------- кнопки, клавиши, стиль ---------- */
  $('[data-wm-undo]').onclick = () => step(hist, redo); $('[data-wm-redo]').onclick = () => step(redo, hist);
  $('[data-wm-done]').onclick = () => done();
  $('[data-wm-back]').addEventListener('click', e => { if (cfg.mid && (dirty || saving || (sig && drawn !== sig))) { e.preventDefault(); done(); } });
  const name = $('[data-wm-name]');
  name.addEventListener('input', () => { w.title = name.value; clearTimeout(nameT); nameT = setTimeout(() => { full(); changed(); }, 400); });
  name.addEventListener('keydown', e => { if (e.key === 'Enter') name.blur(); });
  const setHand = on => { hand = on; stage.classList.toggle('hand', on || space); $('[data-wm-hand]').setAttribute('aria-pressed', on); over(); };
  $('[data-wm-hand]').onclick = () => setHand(!hand);
  root.addEventListener('click', e => { const z = e.target.closest('[data-wm-z]')?.dataset.wmZ; if (z === 'fit') fit(true); else if (z) pz.zoomAt(z === 'in' ? 1.4 : 1 / 1.4, null, null, 200); });
  document.addEventListener('keydown', e => {
    if (document.querySelector('dialog[open]') || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) && e.target.type !== 'range') return;
    if ((e.ctrlKey || e.metaKey) && e.code === 'KeyZ') { e.preventDefault(); e.shiftKey ? step(redo, hist) : step(hist, redo); }
    else if ((e.ctrlKey || e.metaKey) && e.code === 'KeyY') { e.preventDefault(); step(redo, hist); }
    else if (e.ctrlKey || e.metaKey || e.altKey) return;
    else if (e.code === 'Space' && !e.target.closest('button')) { e.preventDefault(); if (!space) { space = true; stage.classList.add('hand'); } }
    else if (e.code === 'BracketLeft' || e.code === 'BracketRight') { size = clamp(size * (e.code === 'BracketLeft' ? 0.87 : 1.15), 14, 190); const i = $('[data-wm-size]'); if (i) i.value = size; over(); }
    else if (e.key === 'Escape') { close(); from = null; box = null; if (tool === 'trace') setTool('land'); panel(); over(); }
    else if ((e.key === 'Delete' || e.key === 'Backspace') && sel) pop.querySelector('[data-kill]')?.click();
    else if ((e.key === 'Delete' || e.key === 'Backspace') && box) pieceDo('drop');
  });
  document.addEventListener('keyup', e => { if (e.code === 'Space') { space = false; stage.classList.toggle('hand', hand); } });
  const dlg = $('[data-wm-styles]'), styleName = () => { $('[data-wm-style-t]').textContent = dlg.querySelector(`[data-ms="${style}"] span`).textContent; dlg.querySelectorAll('[data-ms]').forEach(b => b.setAttribute('aria-checked', b.dataset.ms === style)); };
  async function setStyle(id) { style = id; styleName(); await MAPS.fonts(id, w); if (style !== id) return; base.set(w, id); if (near) near.set(w, id); panel(); tip(); changed(); }
  $('[data-wm-style]').onclick = async () => {
    styleName(); dlg.showModal();
    for (const b of dlg.querySelectorAll('[data-ms]')) { if (!dlg.open) return; const cv = b.querySelector('canvas'); await MAPS.fonts(b.dataset.ms, w); const v = new MAPS.View(cv, { S: 0.25, season, opt: { labels: 0, decor: 0 } }); v.set(w, b.dataset.ms); await new Promise(r => setTimeout(r, 0)); }
  };
  dlg.addEventListener('click', e => { const b = e.target.closest('[data-ms]'); if (b) setStyle(b.dataset.ms); });
  window.addEventListener('resize', () => { if (!ready) return; const s = base; makeBase(); if (s !== base) base.set(w, style); fit(); });
  new ResizeObserver(() => { if (ready && fitted) fit(); }).observe(side);      // панель выросла или сжалась — карта встаёт рядом

  /* ---------- начало ---------- */
  const hooks = {};
  async function start(world, o = {}) {      // показать мир; o.fresh — новый, его ещё нет на сайте
    w = world; hist = o.keep ? hist : []; redo = []; land = w[kin][0]?.id || 0; sel = from = box = null; known = o.fresh ? known : w.places.map(p => p.id).filter(k => k > 0);
    if (o.style) style = o.style;
    name.value = w.title; styleName(); await MAPS.fonts(style, w); makeBase(); ready = true; near = null; fit(); base.set(w, style); buttons(); setGroup(grp); sharpen(0);
    if (o.fresh) { dirty = true; await save(); } else { state(''); if (sig && drawn !== sig) picT = setTimeout(() => picture(), 6000); }
  }
  async function load() {
    wait('Открываю карту', 0.3);
    try {
      const r = await fetch(cfg.world); if (!r.ok) throw new Error('Карта не открылась. Обновите страницу.');
      rev = +r.headers.get('X-World-Rev') || rev; const world = MAP.unpack(await r.arrayBuffer());
      const lost = world.roads.some(q => { const a = world.place(q.a), b = world.place(q.b); return !a || !b || !q.p || Math.hypot(q.p[0][0] - b.x, q.p[0][1] - b.y) > 1 || Math.hypot(q.p[q.p.length - 1][0] - a.x, q.p[q.p.length - 1][1] - a.y) > 1; });
      world.roads = world.roads.filter(q => world.place(q.a) && world.place(q.b)); if (lost) MAP.roads(world);      // место двигали на экране «Карта»
      await start(world); wait(null);
    } catch (e) { wait(null); state(e.message, 1); }
  }
  window.WM = { cfg, hooks, start, load, wait, state, say, keep, full, remake, changed, setTool, setGroup, done, save, post, esc, get w() { return w; }, get style() { return style; }, get season() { return season; }, get base() { return base; }, get tool() { return tool; }, get group() { return grp; }, panel, over, close, pz };
})();
