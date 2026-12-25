/* Редактор плана (templates/plan_editor.html): подземелье, пещера, дом, корабль. Каркас — тот же, что у карты мира и города.
   Этаж меняют функции ops.js, рисует draw.js целиком (это 0,03–0,25 с), поверх — .wm-over: сетка, названия, враги, ловушки, клад, потайные двери, ручки.
   Палец рисует, два пальца двигают и приближают; мышь: средняя и правая кнопки, колесо, пробел.
   Новый план живёт в этом окне, пока не нажали «Построить». Построенный сохраняется сам через две секунды после правки: стены, свет и комнаты на поле
   меняются сразу, а новые враги, ловушки и клад встают, когда Мастер уходит на поле. Начало («что построить») — start.js, он пользуется window.PM. */
(() => {
  'use strict';
  const root = document.querySelector('[data-pm]');
  if (!root) return;
  const P = window.PLAN, { clamp } = P, U = 32, H2 = Math.PI / 2, TAU = Math.PI * 2;                 // U — точек мира на клетку
  const cfg = JSON.parse(root.querySelector('[data-pm-cfg]').textContent), $ = s => root.querySelector(s);
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]), plural = (n, a, b, c) => ((n %= 100), n > 10 && n < 20 ? c : n % 10 === 1 ? a : n % 10 > 1 && n % 10 < 5 ? b : c);
  const svg = p => `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${p}"/></svg>`, dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]), r1 = v => Math.round(v * 10) / 10;

  /* ---------- разделы и инструменты ---------- */
  const GLYPH = { foe: 'M6 20 9 4M11.500 20l2-16M17 20l2-16'.replace('500', '5'), boss: 'M4 18h16l1-10-5 4-4-7-4 7-5-4z', trap: 'M12 4l9 15H3zM12 10v4M12 16.400v.200'.replace(/00/g, ''), cache: 'M4 11h16v8H4zM4 11l2-5h12l2 5M12 10v4' };
  const ICON = {
    pick: 'M6 3l12 9-6 1 4 7-3 1-3-7-4 4z', room: 'M4 4h9v7H4zM13 7h4v6M14 13h6v7h-9v-7z', door: 'M6 21V4h12v17M3 21h18M14.500 12.500v.500'.replace(/500/g, '5'), zone: 'M3 8c3-2.500 6-2.500 9 0s6 2.500 9 0M3 13c3-2.500 6-2.500 9 0s6 2.500 9 0M3 18c3-2.500 6-2.500 9 0s6 2.500 9 0'.replace(/500/g, '5'),
    thing: 'M4 10h16M6 10v9M18 10v9M4 10l2-4h12l2 4M10 14h4', light: 'M12 3c3 3.500 4.500 5.500 4.500 8a4.500 4.500 0 0 1-9 0c0-1.500.500-2.500 1.500-3.500.500 1.500 1.500 2 2 2 .500-2 0-4 1-6.500zM12 16v5'.replace(/500/g, '5'), land: 'M2 20l7-12 4 7 2-3 7 8zM17 4v4M15 6h4', stair: 'M3 20h5v-5h5v-5h5V5h3', spot: GLYPH.boss, plan: 'M4 5l5-2 6 2 5-2v16l-5 2-6-2-5 2zM9 3v16M15 5v16',
  };
  const LIGHTS = [['#ffb45e', 'Факел', 6], ['#7fc4e8', 'Синий огонь', 6], ['#6fe0b4', 'Светящиеся грибы', 5], ['#b48cff', 'Кристаллы', 5], ['#ff6a4e', 'Багровый огонь', 7]], DOORS = [['door', 'Дверь'], ['lock', 'Запертая'], ['secret', 'Потайная'], ['grate', 'Решётка'], ['arch', 'Проём']], WALLS = [['wall', 'Стена'], ['low', 'Низкая стена'], ['window', 'Окно'], ['grate', 'Прутья']];
  const ROADS = [['dirt', 'Дорога'], ['trail', 'Тропа'], ['stone', 'Мощёная'], ['logs', 'Гать']], SPOTS = [['foe', 'Враги'], ['boss', 'Главный враг'], ['trap', 'Ловушка'], ['cache', 'Клад']], PANE = ['window', 'Окно'], FORCE = { foe: ['Слабые', 'Обычные', 'Сильные'], trap: ['Слабая', 'Опасная', 'Смертельная'], cache: ['Кошелёк', 'Тайник', 'Сокровище'] };
  const GROUPS = [
    ['pick', 'Выбрать', []],
    ['room', 'Комнаты', [['room:rect', 'Комната'], ['room:round', 'Круглый зал'], ['way', 'Ход'], ['cave', 'Пещера'], ['fill', 'Засыпать']]],
    ['land', 'Земля', [...ROADS.map(([k, n]) => ['road:' + k, n]), ['wood', 'Лес'], ['cliff', 'Скалы'], ['bare', 'Расчистить']]],
    ['door', 'Двери', [...DOORS.map(([k, n]) => ['door:' + k, n]), ...WALLS.map(([k, n]) => ['wall:' + k, n])]],
    ['zone', 'Местность', [['zone:water', 'Вода'], ['zone:deep', 'Глубина'], ['zone:rough', 'Завал'], ['zone:pit', 'Провал'], ['zone:ice', 'Лёд'], ['zone:none', 'Убрать']]],
    ['thing', 'Обстановка', []],
    ['light', 'Свет', LIGHTS.map(([c, n]) => ['light:' + c, n])],
    ['stair', 'Лестницы', [['stair:down', 'Вниз'], ['stair:up', 'Вверх']]],
    ['spot', 'Обитатели', SPOTS.map(([k, n]) => ['spot:' + k, n])],
    ['plan', 'План', []],
  ];
  const HINT = {
    pick: 'Нажмите на комнату, дверь или вещь, чтобы открыть её. Потяните, чтобы передвинуть.', 'room:rect': 'Растяните комнату. Готовую можно потянуть или открыть нажатием.', 'room:round': 'Растяните круглый зал. Готовый можно потянуть или открыть нажатием.', way: 'Проведите ход от комнаты к комнате. Двери встанут сами.', cave: 'Рисуйте пол пещеры.', fill: 'Проведите по полу, который нужно засыпать.',
    road: 'Проведите дорогу. Готовую можно открыть нажатием.', wood: 'Проведите там, где вырастет лес.', cliff: 'Проведите скалу. Сквозь неё не пройти и не увидеть.', bare: 'Проведите: деревья, камни и скалы уйдут.',
    door: 'Нажмите на стену или в узком проходе. Готовую дверь можно открыть нажатием.', wall: 'Проведите стену по линиям сетки. Готовую можно открыть нажатием.', zone: 'Проведите по полу.', 'zone:none': 'Проведите там, где нужен обычный пол.', thing: 'Нажмите, где поставить. Готовую вещь можно потянуть или открыть нажатием.', light: 'Нажмите, где зажечь. Стены остановят свет.', stair: 'Нажмите на пол. Лестница занимает 2 на 2 клетки.',
    spot: 'Нажмите на пол. Кого именно поставить, сайт решит по уровню отряда.', 'spot:trap': 'Нажмите на пол. Ловушку по уровню отряда подберёт сайт.', 'spot:cache': 'Нажмите на пол. Что в сундуке, решит сайт.', plan: 'Этажи, вид и размер.',
  };

  /* ---------- состояние ---------- */
  let plan = null, n = 0, grp = 'room', tool = 'room:rect', cat = 0, hand = false, space = false, pen = false, ready = false, hist = [], redo = [], sel = null, act = null, cur = null, lifted = null, rev = cfg.rev, title = cfg.title || '';
  const lastTool = {}, size = { way: 1, cave: 2, fill: 1, zone: 1, road: 2, wood: 3, cliff: 2, bare: 2 }, SIZED = { way: ['Ширина', 1, 3], cave: ['Размер', 1, 5], fill: ['Размер', 1, 4], zone: ['Размер', 1, 4], road: ['Ширина', 1, 4], wood: ['Размер', 1, 6], cliff: ['Размер', 1, 5], bare: ['Размер', 1, 5] }, placed = Object.fromEntries(Object.entries(cfg.placed || {}).map(([k, v]) => [k, new Set(v)]));
  const stage = $('[data-wm-stage]'), world = $('.wm-world'), mapCv = $('.wm-map'), overCv = $('.wm-over'), oc = overCv.getContext('2d'), pop = $('[data-wm-pop]'), side = $('[data-wm-side]'), hint = $('[data-wm-hint]'), F = () => plan.floors[n], rock = () => F().base === 'rock', wild = () => F().ground === 'wild', home = () => ['house', 'ship', 'castle'].includes(plan?.kind), fresh = s => !placed[n]?.has(s.i);
  const dpr = () => Math.min(2.5, window.devicePixelRatio || 1), base = () => tool.split(':')[0];

  /* ---------- вид ---------- */
  let fitted = true;
  const IGNORE = '.wm-pop, .wm-side, .wm-zoom, .pm-floors', pz = PanZoom(stage, world, { w: 1600, h: 1000, maxZ: 5, minF: 0.6, loose: 0.1, ignore: IGNORE, keys: true, canDrag: e => hand || space || (pen && e.pointerType === 'touch'), onApply: () => { over(); sharpen(); }, onUser: () => { fitted = false; } });
  const X = x => x * U * pz.z + pz.tx, Y = y => y * U * pz.z + pz.ty, reach = px => px / pz.z / U;
  const fit = anim => {
    const o = !side.hidden && side, low = o && o.offsetWidth > stage.clientWidth * 0.6, W = stage.clientWidth - (o && !low ? o.offsetWidth + 8 : 0), H = stage.clientHeight - (low ? o.offsetHeight + 8 : 0), mw = F().W * U, mh = F().H * U, top = !$('[data-pm-floors]').hidden && H > 420 ? 52 : 0, foot = W > 640 && !low ? 44 : 0, z = Math.min((W - 16) / mw, (H - top - foot - 8) / mh);
    pz.set(z, (W - mw * z) / 2, top + (H - top - foot - mh * z) / 2, anim); fitted = true;
  };
  function resize() { world.style.width = F().W * U + 'px'; world.style.height = F().H * U + 'px'; pz.size(F().W * U, F().H * U); }
  let C0 = 0, paintT = 0, sharpT = 0;
  const wantC = () => clamp(Math.ceil(U * pz.z * dpr()), 14, Math.min(76, Math.floor(Math.sqrt(14e6 / (F().W * F().H)))));
  function paint(C = wantC()) {              // весь этаж на холст
    const f = F(), all = f.things; if (lifted?.type === 'thing') f.things = all.filter(q => q !== lifted.o); const p = P.paint(f, plan, { C }); f.things = all; C0 = C; if (mapCv.width !== p.width || mapCv.height !== p.height) { mapCv.width = p.width; mapCv.height = p.height; } mapCv.getContext('2d').drawImage(p, 0, 0);
  }
  const redraw = () => { if (!paintT) paintT = requestAnimationFrame(() => { paintT = 0; if (plan) { paint(); over(); } }); };
  function sharpen() { clearTimeout(sharpT); if (!ready) return; sharpT = setTimeout(() => { if (act || pz.busy()) return sharpen(); const c = wantC(); if (c > C0 * 1.2 || c < C0 * 0.45) paint(c); }, 180); }

  /* ---------- отмена ---------- */
  const buttons = () => { $('[data-wm-undo]').disabled = !hist.length; $('[data-wm-redo]').disabled = !redo.length; }, shot = () => JSON.stringify(plan);
  function keep() { hist.push(shot()); if (hist.length > 40) hist.shift(); redo = []; buttons(); }
  function back(s) { plan = JSON.parse(s); n = Math.min(n, plan.floors.length - 1); sel = null; pop.hidden = true; }
  function step(a, b) { if (!a.length || act) return; b.push(shot()); const W = F().W, H = F().H, k = plan.floors.length; back(a.pop()); buttons(); if (W !== F().W || H !== F().H || k !== plan.floors.length) { resize(); fit(); } floors(); panel(); redraw(); changed(); }
  const same = () => { hist.pop(); buttons(); };          // ничего не вышло: шаг отмены не нужен

  /* ---------- сохранение ---------- */
  const state = (t, bad) => { const s = $('[data-wm-state]'); s.textContent = t; s.classList.toggle('bad', !!bad); };
  let dirty = false, saving = null, saveT = 0, stuck = false, sigs = [];
  const sig = (f, p = plan) => JSON.stringify([p.look, p.dark, f.W, f.H, f.areas.map(a => [a.s, a.r, a.f]), f.cut, f.walls, f.doors, f.things, f.lights, f.zones, f.stairs, f.dim, f.land, f.turf, f.roads, f.solid, p.look === 'old' ? f.areas.length : 0]);
  function changed() { if (!ready || stuck) return; dirty = true; clearTimeout(saveT); if (!cfg.pid) return state('Пока только в этом окне'); state('Сохраняю…'); saveT = setTimeout(save, 2000); }
  const zip = async s => (window.CompressionStream ? new Response(new Blob([s]).stream().pipeThrough(new CompressionStream('gzip'))).blob() : new Blob([s]));
  const post = async (url, f) => { const r = await fetch(url, { method: 'POST', body: f, headers: { 'X-Requested-With': 'fetch' } }), j = await r.json().catch(() => ({ ok: false, error: 'Сайт не ответил. План остался в этом окне.' })); return Object.assign(j, { status: r.status }); };
  const picture = (f, C) => new Promise(r => P.paint(f, plan, { C: C || clamp(Math.floor(Math.sqrt(15e6 / (f.W * f.H))), 28, 70), dark: 0.4 }).toBlob(r, 'image/webp', 0.92));
  async function form(settle, tell) {
    const f = new FormData(), now = plan.floors.map(q => sig(q)); f.append('csrf_token', cfg.csrf); f.append('title', title.trim() || P.KINDS[plan.kind]?.t || 'План'); f.append('rev', rev); f.append('fields', JSON.stringify(plan.floors.map(q => P.field(q, plan)))); f.append('plan', await zip(shot()), 'plan.plan');
    for (let i = 0; i < plan.floors.length; i++) if (now[i] !== sigs[i]) { tell?.(i); await new Promise(r => setTimeout(r, 0)); f.append('pic' + i, await picture(plan.floors[i]), 'map.webp'); }
    if (settle) { const w = PM.want || { foes: 1, loot: 1, traps: 1 }; f.append('settle', 1); for (const k of ['foes', 'loot', 'traps']) if (w[k]) f.append(k, 1); if (w.heroes) { f.append('heroes', w.heroes); f.append('level', w.level); } } return [f, now];
  }
  async function save(settle) {
    if (saving) return saving; if (!cfg.pid || (!dirty && !settle)) return true; clearTimeout(saveT); dirty = false; state('Сохраняю…');
    saving = (async () => {
      let j, now; try { const [f, s] = await form(settle); now = s; j = await post(cfg.save, f); } catch (_) { j = { ok: false, error: 'Нет связи с сайтом. План остался в этом окне.' }; }
      if (!j.ok) { dirty = true; stuck = !!j.conflict; state(j.error || 'Не сохранилось', 1); if (!stuck) saveT = setTimeout(save, 8000); return false; }
      rev = j.rev; sigs = now; cfg.fields = j.fields; state('Сохранено'); return true;
    })();
    const good = await saving; saving = null; if (good && dirty) saveT = setTimeout(save, 700); return good;
  }
  window.addEventListener('beforeunload', e => { if (dirty || saving) e.preventDefault(); });
  const wait = (t, p) => { $('[data-wm-wait]').hidden = t == null; if (t != null) { $('[data-wm-wait-t]').textContent = t; $('[data-wm-wait-p]').value = p || 0; } };
  async function create() {                  // новый план → поля боя; возвращает, что пошло не так
    if (saving) return ''; close(); wait('Рисую картинки', 0.1); let bad = '';
    saving = (async () => { try { const k = plan.floors.length, [f] = await form(1, i => wait(k > 1 ? `Рисую этаж ${i + 1} из ${k}` : 'Рисую картинку', (i + 0.5) / (k + 1))); if (cfg.way) f.append('way', cfg.way); if (cfg.site) f.append('house', cfg.site.key.split(':')[0] + ':' + cfg.site.spot); else if (plan.kind === 'sewer' && plan.o?.town) f.append('house', plan.o.town + ':under'); wait('Ставлю стены, свет и обитателей', 0.9); const j = await post(cfg.create, f); if (!j.ok) bad = j.error || 'Не получилось. Попробуйте ещё раз.'; else { dirty = false; location.href = j.url; } } catch (_) { bad = 'Нет связи с сайтом. План остался в этом окне.'; } })();
    await saving; saving = null; if (bad) { wait(null); state(bad, 1); } return bad;
  }
  async function done() {                    // на поле: новые враги, ловушки и клад встают на места
    if (!cfg.pid) return create(); close(); const pend = plan.floors.some((f, i) => f.spots.some(s => !placed[i]?.has(s.i)));
    wait('Обновляю поле', 0.4); while (saving) await saving; if ((dirty || pend) && !(await save(1))) return wait(null); dirty = false; location.href = cfg.fields[n] || cfg.back;
  }

  /* ---------- раздел и инструмент ---------- */
  const rail = $('[data-wm-rail]'), opts = $('[data-wm-opts]'), say = t => { hint.textContent = t; }, tip = () => say(HINT[tool] ?? HINT[base()] ?? HINT[grp] ?? ''), groups = () => GROUPS.filter(g => (g[0] === 'room' ? rock() : g[0] !== 'land' || wild()));
  function railUp() { rail.innerHTML = groups().map(([k, t]) => `<button type="button" role="tab" data-g="${k}" aria-selected="${k === grp}">${svg(ICON[k])}<span>${t}</span></button>`).join(''); }
  function setGroup(k) {
    if (!groups().some(g => g[0] === k)) k = 'pick'; grp = k; const g = GROUPS.find(q => q[0] === k); tool = lastTool[k] || (k === 'thing' ? 'thing:' + PLANT.LIST[0][1][0][0] : g[2][0]?.[0] || k); close();
    rail.querySelectorAll('button').forEach(b => { const on = b.dataset.g === k; b.setAttribute('aria-selected', on); if (on) b.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }); panel(); tip(); over(); if (fitted && ready) fit();
  }
  function setTool(t) { tool = t; lastTool[grp] = t; close(); panel(); tip(); over(); }
  const slider = () => { const z = SIZED[base()]; return z && tool !== 'zone:x' ? `<div class="wm-sl"><label>${z[0]} <input type="range" data-pm-size min="${z[1]}" max="${z[2]}" value="${size[base()]}"></label></div>` : ''; };
  function panel() {
    let g = GROUPS.find(q => q[0] === grp); if (grp === 'door' && home()) g = [...g.slice(0, 2), g[2].filter(q => q[0] !== 'wall:window').toSpliced(DOORS.length, 0, ['door:window', 'Окно'])]; const radio = (k, t) => `<button type="button" role="radio" data-t="${k}" aria-checked="${k === tool}">${t}</button>`; opts.hidden = !g[2].length && grp !== 'thing';
    if (grp === 'thing') {
      opts.innerHTML = `<div class="wm-tools" role="group" aria-label="Обстановка">${PLANT.LIST.map(([t], i) => `<button type="button" data-cat="${i}" aria-pressed="${i === cat}">${t}</button>`).join('')}</div><div class="pm-shelf" role="radiogroup" aria-label="${PLANT.LIST[cat][0]}">${PLANT.LIST[cat][1].map(([k, t]) => `<button type="button" role="radio" data-t="thing:${k}" aria-checked="${'thing:' + k === tool}"><canvas width="88" height="88"></canvas><span>${t}</span></button>`).join('')}</div>`;
      opts.querySelectorAll('[data-t]').forEach(b => { const k = b.dataset.t.slice(6), c = b.querySelector('canvas').getContext('2d'), q = { k, x: 0, y: 0, a: 0, s: 1 }, z = 40 / Math.max(0.62, PLANT.size(q)); c.translate(44, 44); PLANT.draw(c, q, z, 0); });
    } else opts.innerHTML = g[2].length ? `<div class="wm-tools" role="radiogroup" aria-label="${g[1]}">${g[2].map(([k, t]) => (k.startsWith('light:') ? `<button type="button" role="radio" data-t="${k}" aria-checked="${k === tool}"><i style="background:${k.slice(6)}"></i>${t}</button>` : radio(k, t))).join('')}</div>${slider()}` : '';
    const on = opts.querySelector('[aria-checked=true]'), row = on?.parentElement; if (on) row.scrollLeft = on.offsetLeft - row.offsetLeft - 60; aside();
  }
  opts.addEventListener('click', e => { const b = e.target.closest('[data-t]'), c = e.target.closest('[data-cat]'); if (b) setTool(b.dataset.t); if (c) { cat = +c.dataset.cat; setTool('thing:' + PLANT.LIST[cat][1][0][0]); if (fitted) fit(); } });
  opts.addEventListener('input', e => { if (e.target.matches('[data-pm-size]')) { size[base()] = +e.target.value; over(); } }); rail.addEventListener('click', e => { const b = e.target.closest('[data-g]'); if (b) setGroup(b.dataset.g); });

  /* ---------- этажи и боковая панель ---------- */
  const fname = (f, i) => f.name || `Этаж ${i + 1}`;
  function floors() { const b = $('[data-pm-floors]'); b.hidden = plan.floors.length < 2; b.innerHTML = plan.floors.map((f, i) => `<button type="button" data-fl="${i}" aria-pressed="${i === n}">${esc(fname(f, i))}</button>`).join(''); }
  function go(i) { if (i === n || !plan.floors[i]) return; close(); n = i; resize(); floors(); railUp(); setGroup(grp); fit(); paint(); over(); }
  $('[data-pm-floors]').addEventListener('click', e => { const b = e.target.closest('[data-fl]'); if (b) go(+b.dataset.fl); });
  const segs = (key, L, v) => `<div class="wm-seg" role="group">${L.map(([k, t]) => `<button type="button" data-set="${key}:${k}" aria-pressed="${String(v) === String(k)}">${t}</button>`).join('')}</div>`, sw = (k, on, t) => `<label class="switch"><input type="checkbox" data-sw="${k}" ${on ? 'checked' : ''}><span class="slider"></span> ${t}</label>`;
  const least = f => { let x = 12, y = 10; f.areas.forEach(a => { const b = P.box(a.s); x = Math.max(x, Math.ceil(b[2]) + 1); y = Math.max(y, Math.ceil(b[3]) + 1); }); return [x, y]; };
  function aside() {
    side.hidden = grp !== 'plan'; if (side.hidden || !plan) return; const f = F(), rooms = f.areas.filter(a => a.k === 'room').length, many = plan.floors.length;
    side.innerHTML = `<h2>План</h2><p class="wm-num">${rooms ? `<b>${rooms}</b> ${plural(rooms, 'комната', 'комнаты', 'комнат')}, ` : ''}${f.W} на ${f.H} клеток</p>
      <div class="wm-acts"><button type="button" class="btn btn-ghost wide" data-do="start">Построить другое</button></div>
      <div class="tm-f"><span>Вид</span>${segs('look', [['color', 'Цветной'], ['old', 'Старинный']], plan.look === 'old' ? 'old' : 'color')}</div>${wild() || f.sky || f.yard ? `<div class="tm-f"><span>Время суток</span>${segs('time', [['day', 'День'], ['dusk', 'Сумерки'], ['night', 'Ночь']], P.timeOf(f))}</div>` : ''}${wild() && f.land.g === 'grass' ? `<div class="tm-f"><span>Время года</span>${segs('season', [['summer', 'Лето'], ['autumn', 'Осень'], ['winter', 'Зима']], f.land.s)}</div>` : ''}${plan.look === 'old' ? '' : sw('dark', plan.dark !== 0, 'Свет и тени на картинке')}
      <div class="tm-f"><span>Этажи</span><ul class="pm-list">${plan.floors.map((q, i) => `<li><input data-fname="${i}" maxlength="30" value="${esc(fname(q, i))}" aria-label="Название этажа ${i + 1}" autocomplete="off">${many > 1 && i === many - 1 ? '<button type="button" class="icon-btn" data-do="chop" aria-label="Убрать этаж" data-tip="Убрать этаж">✕</button>' : ''}</li>`).join('')}</ul></div>
      ${P.canGrow(plan) ? '<div class="wm-acts"><button type="button" class="btn btn-ghost wide" data-do="grow">Добавить этаж снизу</button></div>' : ''}
      ${rock() ? `<div class="pm-turn"><label class="pm-num">Ширина <input type="number" data-dim="W" min="${least(f)[0]}" max="140" value="${f.W}" inputmode="numeric"></label><label class="pm-num">Высота <input type="number" data-dim="H" min="${least(f)[1]}" max="140" value="${f.H}" inputmode="numeric"></label></div>` : ''}
      <h3>Забрать себе</h3><div class="wm-acts"><button type="button" class="btn btn-ghost" data-do="png">Картинка</button><button type="button" class="btn btn-ghost" data-do="file">Файл плана</button></div>`;
  }
  side.addEventListener('click', async e => {
    const s = e.target.closest('[data-set]'), b = e.target.closest('[data-do]'), k = b?.dataset.do; if (s) { const [q, v] = s.dataset.set.split(':'); keep(); if (q === 'time') (home() ? plan.floors.filter(z => z.yard || z.sky) : [F()]).forEach(z => P.setTime(z, v)); else if (q === 'season') P.setSeason(F(), v); else plan.look = v; aside(); redraw(); changed(); }
    if (k === 'start') hooks.start?.();
    if (k === 'grow') { keep(); const q = P.grow(plan, 1 + ((Math.random() * 1e6) | 0)); if (!q) { same(); return say('Для лестницы вниз не нашлось места. Поставьте её сами в разделе «Лестницы».'); } floors(); go(plan.floors.length - 1); aside(); changed(); }
    if (k === 'chop') { keep(); const was = n; P.chop(plan); if (was >= plan.floors.length) { n = plan.floors.length - 1; resize(); fit(); } floors(); aside(); redraw(); changed(); }
    if (k === 'png') { b.disabled = true; await new Promise(r => setTimeout(r, 30)); P.paint(F(), plan, { C: clamp(Math.floor(Math.sqrt(36e6 / (F().W * F().H))), 40, 100) }).toBlob(q => { give(q, 'png'); b.disabled = false; }, 'image/png'); }
    if (k === 'file') give(await zip(JSON.stringify(Object.assign({ title }, plan))), 'plan');
  });
  side.addEventListener('change', e => {
    const i = e.target; if (i.dataset.sw === 'dark') { keep(); if (i.checked) delete plan.dark; else plan.dark = 0; redraw(); changed(); }
    if (i.dataset.fname) { keep(); plan.floors[+i.dataset.fname].name = i.value.trim(); floors(); changed(); }
    if (i.dataset.dim) { const f = F(), k = i.dataset.dim, v = clamp(Math.round(+i.value) || f[k], least(f)[k === 'W' ? 0 : 1], 140); i.value = v; if (v === f[k]) return; keep(); f[k] = v; P.stale(f); resize(); fit(); paint(); changed(); aside(); }
  });
  function give(blob, ext) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = (title || 'План').replace(/[\\/:*?"<>|]+/g, ' ').trim() + (plan.floors.length > 1 && ext === 'png' ? ', ' + fname(F(), n) : '') + '.' + ext; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); }

  /* ---------- карточка выбранного ---------- */
  function close() { sel = null; if (!pop.hidden) { pop.hidden = true; over(); } }
  const TYPE = () => Object.entries(P.TYPES).filter(([k]) => k !== 'boss' && k !== 'cave').map(([k, v]) => [k, v[0]]).sort((a, b) => a[1].localeCompare(b[1], 'ru')), quarter = '<div class="pm-turn"><button type="button" class="btn btn-ghost" data-act="left">↺ 90°</button><button type="button" class="btn btn-ghost" data-act="right">↻ 90°</button></div>';
  const litBy = a => F().lights.filter(q => P.has(a.s, q.x, q.y));
  const PATCH = [['wood', 'Доски'], ['stone', 'Камень'], ['ruin', 'Старая кладка'], ['dirt', 'Земля'], ['hay', 'Сено'], ['crop', 'Хлеб'], ['green', 'Огород'], ['plough', 'Пашня'], ['snowy', 'Пашня под снегом']];
  const POP = {
    road: q => `<h2 class="sr-only">Дорога</h2><div class="tm-f"><span>Дорога</span>${segs('k', [['dirt', 'Грунтовая'], ['trail', 'Тропа'], ['stone', 'Мощёная'], ['logs', 'Гать']], q.k)}</div><label>Ширина <input type="range" data-f="w" min="1" max="5" step="0.5" value="${q.w}"></label>`,
    area: a => (a.k === 'patch' ? `<h2>${esc(a.n || 'Пол')}</h2><label>Чем покрыто <select data-floor>${PATCH.map(([k, t]) => `<option value="${k}"${k === a.f ? ' selected' : ''}>${t}</option>`).join('')}</select></label>` : a.k === 'way' ? '<h2>Ходы</h2>' : `<h2 class="sr-only">Комната</h2><label>Название <input data-f="n" maxlength="60" value="${esc(a.n)}" autocomplete="off"></label>${a.t === 'cave' ? '' : `<label>Чем занята <select data-type>${TYPE().map(([k, t]) => `<option value="${k}"${k === a.t ? ' selected' : ''}>${t}</option>`).join('')}</select></label><button type="button" class="btn btn-ghost" data-act="refit">Обставить заново</button>`}${sw('lit', litBy(a).length, 'Свет в комнате')}`),
    door: d => `<h2 class="sr-only">Дверь</h2><div class="tm-f"><span>${d.k === 'window' ? 'Окно' : 'Дверь'}</span>${segs('k', home() || d.k === 'window' ? [...DOORS, PANE] : DOORS, d.k)}</div><div class="tm-f"><span>Ширина, клеток</span>${segs('w', [[1, '1'], [2, '2'], [3, '3']], d.w || 1)}</div>`,
    wall: w => `<h2 class="sr-only">Стена</h2><div class="tm-f"><span>Стена</span>${segs('4', WALLS, w[4] || 'wall')}</div>`,
    thing: q => `<h2>${esc(PLANT.NAME[q.k] || 'Вещь')}</h2>${quarter}<label>Повернуть <input type="range" data-f="a" min="-3.14" max="3.14" step="0.05" value="${Math.atan2(Math.sin(q.a || 0), Math.cos(q.a || 0))}"></label><label>Размер <input type="range" data-f="s" min="0.4" max="${['pool', 'circle', 'rug'].includes(q.k) ? 6 : 2.5}" step="0.05" value="${q.s || 1}"></label>`,
    light: q => `<h2>Свет</h2>${segs('c', LIGHTS.map(l => l.slice(0, 2)), q.c)}<label>Светит на <b data-out>${Math.round(q.r * 5)}</b> футов <input type="range" data-f="r" min="1" max="16" step="0.5" value="${q.r}"></label>`,
    stair: q => `<h2>Лестница</h2><label>Куда <select data-to><option value="out">Наружу</option>${plan.floors.map((f, i) => (i === n ? '' : `<option value="${i}"${q.to === i ? ' selected' : ''}>${esc(fname(f, i))}</option>`)).join('')}</select></label>${segs('d', [['down', 'Вниз'], ['up', 'Вверх']], q.d)}`,
    spot: s => `<h2 class="sr-only">Обитатели</h2><div class="tm-f"><span>Что здесь</span>${segs('k', SPOTS, s.k)}</div>${FORCE[s.k] ? `<div class="tm-f"><span>Сила</span>${segs('v', FORCE[s.k].map((t, i) => [i + 1, t]), s.v || 1)}</div>` : ''}`,
  };
  const KILL = { road: 'Убрать дорогу', area: 'Убрать', door: 'Убрать дверь', wall: 'Убрать стену', thing: 'Убрать', light: 'Погасить', stair: 'Убрать', spot: 'Убрать' };
  function open(type, o, focus) { sel = { type, o, kept: false }; fill(); pop.hidden = false; pop.scrollTop = 0; putPop(); over(); if (focus) { const i = pop.querySelector('input'); i.focus(); i.select(); } }
  function fill() { pop.innerHTML = POP[sel.type](sel.o) + `<div class="wm-pop-f">${sel.type === 'area' && sel.o.k === 'way' ? '' : `<button type="button" class="linkbtn wm-kill" data-act="kill">${sel.o.k === 'window' ? 'Убрать окно' : KILL[sel.type]}</button>`}<button type="button" class="btn btn-small" data-act="ok">Готово</button></div>`; }
  const refill = () => { const y = pop.scrollTop; fill(); pop.scrollTop = y; putPop(); };
  const frame = (type, o) => (type === 'area' ? P.box(o.s) : type === 'wall' ? [Math.min(o[0], o[2]), Math.min(o[1], o[3]), Math.max(o[0], o[2]), Math.max(o[1], o[3])] : type === 'stair' ? [o.x, o.y, o.x + o.w, o.y + o.h] : (r => [o.x - r, o.y - r, o.x + r, o.y + r])(type === 'thing' ? PLANT.size(o) : type === 'door' ? (o.w || 1) / 2 : 0.6));
  function putPop() {
    if (!sel || innerWidth <= 640) return; const b = sel.type === 'road' || (sel.type === 'area' && sel.o.k === 'way') ? [sel.x, sel.y, sel.x, sel.y] : frame(sel.type, sel.o), W = pop.offsetWidth, H = pop.offsetHeight, sW = stage.clientWidth, sh = stage.clientHeight, l = X(b[0]), r = X(b[2]), y = (Y(b[1]) + Y(b[3])) / 2, x = r + 22 + W < sW - 8 ? r + 22 : l - 22 - W > 8 ? l - 22 - W : sW - W - 8;
    pop.style.left = clamp(x, 8, Math.max(8, sW - W - 8)) + 'px'; pop.style.top = clamp(y - H / 2, 8, Math.max(8, sh - H - 8)) + 'px';
  }
  const edit = () => { if (sel && !sel.kept) { keep(); sel.kept = true; } };          // одна отмена на всю карточку
  let soonT = 0; const soon = ms => { clearTimeout(soonT); soonT = setTimeout(() => { redraw(); changed(); }, ms); };
  pop.addEventListener('input', e => {
    const i = e.target, k = i.dataset.f; if (!sel || !k) return; edit(); sel.o[k] = i.type === 'range' ? +i.value : i.value; if (k === 'n') { over(); return changed(); } const out = pop.querySelector('[data-out]'); if (out) out.textContent = Math.round(sel.o.r * 5); over(); soon(40);
  });
  pop.addEventListener('change', e => {
    const i = e.target; if (!sel) return; const f = F(), o = sel.o;
    if (i.matches('[data-type]')) { edit(); P.refit(f, o, i.value, P.rand((Math.random() * 1e6) | 0)); refill(); redraw(); changed(); }
    if (i.matches('[data-floor]')) { edit(); o.f = i.value; delete o.f0; redraw(); changed(); }
    if (i.matches('[data-to]')) { edit(); o.to = i.value === 'out' ? -1 : +i.value; if (o.to >= 0) o.d = o.to > n ? 'down' : 'up'; refill(); redraw(); changed(); }
    if (i.dataset.sw === 'lit') { edit(); if (i.checked) P.lamps(f, o, P.TYPES[o.t]?.[1] || '#ffb45e'); else { const L = new Set(litBy(o)); f.lights = f.lights.filter(q => !L.has(q)); } redraw(); changed(); }
  });
  pop.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.tagName === 'INPUT') { e.preventDefault(); close(); } if (e.key === 'Escape') { e.stopPropagation(); close(); stage.focus(); } });
  pop.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b || !sel) return; const a = b.dataset.act, f = F(), { type, o } = sel; if (a === 'ok') return close();
    if (b.dataset.set) {
      const i = b.dataset.set.indexOf(':'), k = b.dataset.set.slice(0, i), v = b.dataset.set.slice(i + 1); edit(); o[k] = k === 'w' || k === 'v' ? +v : v; if (type === 'wall') { if (o[5]) o[5] = ''; } if (type === 'spot' && k === 'k') { o.v = v === 'boss' ? 3 : Math.min(o.v || 1, 3); delete o.c; } if (type === 'light') o.h = v === '#ffb45e' || v === '#ff6a4e' || v === '#7fc4e8' ? 0 : 1; if (type === 'door') P.stale(f); refill(); redraw(); return changed();
    }
    if (a === 'left' || a === 'right') { edit(); o.a = Math.round(((o.a || 0) + (a === 'left' ? -H2 : H2)) * 100) / 100; refill(); redraw(); return changed(); }
    if (a === 'refit') { edit(); P.refit(f, o, o.t, P.rand((Math.random() * 1e6) | 0)); refill(); redraw(); return changed(); }
    if (a === 'kill') { edit(); if (type === 'area' && o.k === 'patch') f.areas = f.areas.filter(q => q !== o); else if (type === 'area') P.dropArea(f, o); else if (type === 'door') P.dropDoor(f, o); else if (type === 'wall') P.dropWall(f, o); else { const k = type + 's'; f[k] = f[k].filter(q => q !== o); } close(); redraw(); changed(); }
  });

  /* ---------- что под пальцем ---------- */
  const near = (L, d, lim) => L.map(q => [d(q), q]).filter(q => q[0] < lim).sort((a, b) => a[0] - b[0])[0]?.[1];
  const HIT = {
    spot: (x, y) => near(F().spots.filter(fresh), q => dist([x, y], [q.x, q.y]), Math.max(0.5, reach(18))), light: (x, y) => near(F().lights, q => dist([x, y], [q.x, q.y]), Math.max(0.45, reach(16))), door: (x, y) => near(F().doors, q => { const e = P.ends(q); return P.seg(x, y, ...e)[0]; }, Math.max(0.35, reach(14))),
    thing: (x, y) => near(F().things.filter(q => !q.p), q => dist([x, y], [q.x, q.y]) / Math.max(0.5, PLANT.size(q)) + (PLANT.FLAT.has(q.k) ? 0.5 : 0), 1), stair: (x, y) => F().stairs.find(q => x >= q.x && x < q.x + q.w && y >= q.y && y < q.y + q.h), wall: (x, y) => near(F().walls, q => P.seg(x, y, q[0], q[1], q[2], q[3])[0], Math.max(0.25, reach(12))), road: (x, y) => P.roadAt?.(F(), x, y, 0.1), area: (x, y) => P.at(F(), x, y),
  };
  const ORDER = ['spot', 'light', 'door', 'thing', 'stair', 'wall', 'road', 'area'], under = (x, y, L = ORDER) => { for (const k of L) { const o = HIT[k](x, y); if (o) return [k, o]; } return null; };
  const pos = e => { const q = pz.toWorld(e.clientX, e.clientY); return [q.x / U, q.y / U]; }, inside = ([x, y]) => x >= 0 && y >= 0 && x < F().W && y < F().H, cellOf = p => [Math.floor(p[0]), Math.floor(p[1])], floorAt = (x, y) => (rock() ? !!P.at(F(), x, y) : !F().solid?.length || !P.solidAt(F(), x, y));
  const corners = a => (a.s.t === 'rect' ? [[a.s.x, a.s.y], [a.s.x + a.s.w, a.s.y], [a.s.x + a.s.w, a.s.y + a.s.h], [a.s.x, a.s.y + a.s.h]] : a.s.t === 'round' ? [[a.s.x + a.s.r * 0.71, a.s.y + a.s.r * 0.71]] : []), movable = a => a.k === 'room' && !a.r;
  /* свободно ли место под комнату: край карты и чужие комнаты не заняты */
  const free = (s, self) => { const f = F(), b = P.box(s); if (b[0] < 1 || b[1] < 1 || b[2] > f.W - 1 || b[3] > f.H - 1) return false; const g = P.grid(f); return P.cells(s).every(([x, y]) => { const k = g[y * f.W + x]; return k < 0 || f.areas[k] === self || f.areas[k].k === 'way'; }); };
  const boxShape = (a, b, round) => { const x = Math.min(a[0], b[0]), y = Math.min(a[1], b[1]), w = Math.abs(a[0] - b[0]) + 1, h = Math.abs(a[1] - b[1]) + 1; if (!round) return { t: 'rect', x, y, w, h }; const d = Math.max(w, h); return { t: 'round', x: (a[0] <= b[0] ? a[0] : a[0] - d + 1) + d / 2, y: (a[1] <= b[1] ? a[1] : a[1] - d + 1) + d / 2, r: d / 2 }; };
  const disc = (x, y, r) => { const out = []; if (r <= 1) return [cellOf([x, y])]; const k = r - 0.5; for (let j = Math.floor(y - k); j <= y + k; j++) for (let i = Math.floor(x - k); i <= x + k; i++) if (Math.hypot(i + 0.5 - x, j + 0.5 - y) < k) out.push([i, j]); return out; };
  /* мазок пальцем → ровный ход: лишние зигзаги прочь, повороты под прямым углом */
  function route(L) { const p = P.slim(L, 1.2).map(cellOf), out = [p[0]]; const to = (x, y) => { let [a, b] = out[out.length - 1]; const wide = Math.abs(x - a) >= Math.abs(y - b), run = h => { while (h ? a !== x : b !== y) { if (h) a += Math.sign(x - a); else b += Math.sign(y - b); out.push([a, b]); } }; run(wide); run(!wide); }; p.slice(1).forEach(q => to(q[0], q[1])); return out; }

  /* ---------- нажали, ведём, отпустили ---------- */
  const fingers = new Set(), BRUSH = new Set(['cave', 'fill', 'zone', 'wood', 'cliff', 'bare']), LINE = (type, o) => type === 'road' || (type === 'area' && o.k === 'way');
  function press(p, e) {
    const [x, y] = p, g = base(), r = stage.getBoundingClientRect(), ex = e.clientX - r.left, ey = e.clientY - r.top;
    if (sel?.type === 'area' && movable(sel.o)) { const i = corners(sel.o).findIndex(c => Math.hypot(X(c[0]) - ex, Y(c[1]) - ey) < 20); if (i >= 0) { edit(); act = { t: 'size', o: sel.o, i, was: JSON.stringify(sel.o.s), s: sel.o.s }; return; } }
    if (sel) close(); if (!inside(p)) return;
    if (BRUSH.has(g)) { keep(); act = { t: 'brush', last: p, c: new Map() }; return dab(p); }
    if (g === 'way' || g === 'road') { act = { t: g, p: [p] }; return; }
    if (g === 'wall') { act = { t: 'wall', a: [Math.round(x), Math.round(y)], b: [Math.round(x), Math.round(y)], p }; return; }
    const hit = grp === 'pick' || grp === 'plan' ? under(x, y) : g === 'room' ? under(x, y, ['area']) : under(x, y, [g]);
    if (g === 'room' && (!hit || hit[1].k === 'way')) { act = { t: 'draw', a: cellOf(p), b: cellOf(p) }; return; }
    act = hit ? { t: 'move', type: hit[0], o: hit[1], p, k: 0, was: JSON.stringify([hit[1].x, hit[1].y, hit[1].a]) } : { t: 'tap', p };
  }
  function dab(p) { const a = act, m = Math.max(1, Math.ceil(dist(a.last, p) * 2)); for (let i = 1; i <= m; i++) disc(a.last[0] + ((p[0] - a.last[0]) * i) / m, a.last[1] + ((p[1] - a.last[1]) * i) / m, size[base()]).forEach(q => { if (inside(q)) a.c.set(q[1] * 1000 + q[0], q); }); a.last = p; over(); }
  function drag(p) {
    const a = act, [x, y] = p, o = a.o;
    if (a.t === 'brush') dab(p);
    else if (a.t === 'way' || a.t === 'road') { if (dist(p, a.p[a.p.length - 1]) > 0.35 && inside(p)) a.p.push(p); over(); }
    else if (a.t === 'wall') { a.b = [clamp(Math.round(x), 0, F().W), clamp(Math.round(y), 0, F().H)]; over(); }
    else if (a.t === 'draw') { a.b = cellOf([clamp(x, 0, F().W - 0.01), clamp(y, 0, F().H - 0.01)]); over(); }
    else if (a.t === 'size') {
      const s = JSON.parse(a.was); if (s.t === 'round') { const d = Math.max(3, Math.round((Math.max(x - s.x, y - s.y) / 0.71) * 2)), x0 = s.x - s.r, y0 = s.y - s.r; a.s = { t: 'round', x: x0 + d / 2, y: y0 + d / 2, r: d / 2 }; } else { const l = a.i === 0 || a.i === 3, t = a.i < 2, x2 = s.x + s.w, y2 = s.y + s.h, nx = l ? Math.min(Math.round(x), x2 - 2) : s.x, ny = t ? Math.min(Math.round(y), y2 - 2) : s.y; a.s = { t: 'rect', x: nx, y: ny, w: l ? x2 - nx : Math.max(2, Math.round(x) - s.x), h: t ? y2 - ny : Math.max(2, Math.round(y) - s.y) }; }
      a.ok = free(a.s, o); over();
    } else if (a.t === 'move') {
      if (!a.k && dist(p, a.p) < reach(6)) return; if (a.type === 'wall' || a.type === 'road' || (a.type === 'area' && !movable(o))) { a.still = 1; return; } if (!a.k++) { keep(); if (a.type === 'thing') { lifted = a; redraw(); } }
      const dx = x - a.p[0], dy = y - a.p[1], [wx, wy, wa] = JSON.parse(a.was);
      if (a.type === 'area') { a.d = [Math.round(dx), Math.round(dy)]; a.s = P.move(JSON.parse(JSON.stringify(o.s)), ...a.d); a.ok = free(a.s, o); }
      else if (a.type === 'door') { const q = P.gate(F(), x, y, 1.6); if (q) { o.x = q.x; o.y = q.y; o.a = q.a; } else { o.x = wx; o.y = wy; o.a = wa; } }
      else if (a.type === 'stair') { o.x = Math.round(wx + dx); o.y = Math.round(wy + dy); a.ok = stairFits(o); }
      else if (a.type === 'spot') { [o.x, o.y] = cellOf([wx + dx, wy + dy]).map(v => v + 0.5); a.ok = floorAt(o.x, o.y); }
      else { o.x = r1(wx + dx); o.y = r1(wy + dy); a.ok = floorAt(o.x, o.y); }
      over();
    }
  }
  const stairFits = q => { for (let j = 0; j < q.h; j++) for (let i = 0; i < q.w; i++) if (!inside([q.x + i, q.y + j]) || !floorAt(q.x + i + 0.5, q.y + j + 0.5) || F().stairs.some(s => s !== q && q.x + i >= s.x && q.x + i < s.x + s.w && q.y + j >= s.y && q.y + j < s.y + s.h)) return false; return true; };
  function release(p) {
    const a = act, f = F(), o = a.o; act = null; lifted = null;
    if (a.t === 'brush') return brush([...a.c.values()]);
    if (a.t === 'road') { if (a.p.length < 5) { const q = HIT.road(...a.p[0]); if (q) { open('road', q); [sel.x, sel.y] = a.p[0]; return putPop(); } return tip(); } keep(); P.addRoad(f, a.p, tool.slice(5), size.road); redraw(); return changed(); }
    if (a.t === 'way') { const L = route(a.p); if (L.length < 2) { const q = P.at(f, ...a.p[0]); if (q) { open('area', q); [sel.x, sel.y] = a.p[0]; return putPop(); } return tip(); } keep(); P.addWay(f, L, size.way); redraw(); return changed(); }
    if (a.t === 'wall') { if (a.a[0] === a.b[0] && a.a[1] === a.b[1]) { const w = HIT.wall(...a.p); return w ? open('wall', w) : tip(); } keep(); f.walls.push([...a.a, ...a.b, tool.slice(5)]); P.stale(f); redraw(); return changed(); }
    if (a.t === 'draw') {
      const s = boxShape(a.a, a.b, tool === 'room:round'), b = P.box(s); if (b[2] - b[0] < 2 || b[3] - b[1] < 2) { const w = P.at(f, ...p); if (w) { open('area', w); [sel.x, sel.y] = p; return putPop(); } return say(HINT[tool]); }
      if (!free(s)) return say('Комнаты не накладываются. Поставьте рядом или вплотную.'); keep(); const q = P.addRoom(f, s, 'empty'); redraw(); changed(); open('area', q); sel.kept = true; return;
    }
    if (a.t === 'size') { if (a.ok) { P.reshape(f, o, a.s); redraw(); changed(); } else if (a.ok === false) say('Здесь тесно: рядом другая комната или край плана.'); refill(); return over(); }
    if (a.t === 'move') {
      if (!a.k) { if (a.still) return tip(); open(a.type, o); if (LINE(a.type, o)) { [sel.x, sel.y] = p; putPop(); } return; }
      if (a.ok === false) { back(hist.pop()); buttons(); redraw(); return say(a.type === 'area' ? 'Комнаты не накладываются. Поставьте рядом или вплотную.' : 'Здесь камень. Поставьте на пол.'); }
      if (a.type === 'area') { if (!a.d[0] && !a.d[1]) return same(); P.shiftArea(f, o, ...a.d, 1); } else if (a.type === 'door') P.stale(f); else if (a.type === 'spot') { delete o.c; o.a = P.at(f, o.x, o.y)?.i || 0; }
      redraw(); return changed();
    }
    if (a.t === 'tap') tap(a.p);
  }
  function brush(c) {
    const f = F(), g = tool; if (!c.length) return same();
    if (g === 'cave') { const a0 = c.map(q => P.at(f, q[0] + 0.5, q[1] + 0.5)).find(q => q?.r && q.k !== 'way'); P.addCave(f, c, a0); P.mend(f); }
    else if (g === 'fill') { P.fill(f, c); P.mend(f); }
    else if (g === 'wood') { if (!P.addWood(f, c, P.rand((Math.random() * 1e6) | 0), P.treeOf(f))) { same(); redraw(); return say('Здесь тесно: дорога, скала или уже лес.'); } }
    else if (g === 'cliff') P.addSolid(f, c);
    else if (g === 'bare') P.clearLand(f, c);
    else {
      const on = c.filter(q => floorAt(q[0] + 0.5, q[1] + 0.5)); if (!on.length) { same(); redraw(); return say('Проведите по полу.'); } const s = new Set(on.map(q => q[1] * 1000 + q[0])), k = g.slice(5), cut = z => { if (f.zones[z]) f.zones[z] = P.flat(P.pairs(f.zones[z]).filter(q => !s.has(q[1] * 1000 + q[0]))); };
      if (k === 'none') { ['water', 'deep', 'rough', 'pit', 'ice'].forEach(cut); f.things = f.things.filter(q => q.k !== 'rubble' || !s.has(Math.floor(q.y) * 1000 + Math.floor(q.x))); }
      else { for (const z of k === 'deep' ? ['deep', 'water', 'pit', 'ice'] : k === 'water' ? ['water', 'deep', 'pit', 'ice'] : k === 'pit' ? ['pit', 'water', 'deep', 'rough', 'ice'] : k === 'ice' ? ['ice', 'water', 'deep', 'pit'] : ['rough']) cut(z); f.zones[k] = (f.zones[k] || []).concat(P.flat(on)); if (k === 'deep') f.zones.water = (f.zones.water || []).concat(P.flat(on)); if (k === 'rough') on.forEach(q => { if (!f.things.some(t => t.k === 'rubble' && Math.floor(t.x) === q[0] && Math.floor(t.y) === q[1])) f.things.push({ k: 'rubble', x: r1(q[0] + 0.3 + Math.random() * 0.4), y: r1(q[1] + 0.3 + Math.random() * 0.4), a: r1(Math.random() * 6), s: 1.1 }); }); }
    }
    P.stale(f); redraw(); changed();
  }
  function tap([x, y]) {
    const f = F(), [g, k] = tool.split(':'), add = (type, o) => { f[type + 's'].push(o); redraw(); changed(); open(type, o); sel.kept = true; };
    if (grp === 'pick' || grp === 'plan') return; if (g !== 'door' && !floorAt(x, y)) return say('Здесь камень. Нажмите на пол.');
    if (g === 'door') { const q = P.gate(f, x, y, 1.1); if (!q) return say(rock() ? 'Дверь встаёт в стену между двумя комнатами или в узкий проход.' : 'Нажмите на стену.'); keep(); return add('door', { i: P.next(f), x: q.x, y: q.y, a: q.a, w: 1, k }); }
    if (g === 'thing') { keep(); const o = { k, x: r1(x), y: r1(y), a: 0, s: ['pool', 'circle'].includes(k) ? 1.5 : k === 'rug' ? 3 : 1 }; f.things.push(o); if (k === 'fire' || k === 'hearth' || k === 'forge') f.lights.push({ i: P.next(f), x: o.x, y: o.y, r: 6, c: '#ffb45e', h: 1 }); redraw(); return changed(); }      // вещи ставят подряд: карточка не мешает
    if (g === 'light') { keep(); const l = LIGHTS.find(q => q[0] === k); return add('light', Object.assign({ i: P.next(f), x: r1(x), y: r1(y), r: l[2], c: k }, k === '#6fe0b4' || k === '#b48cff' ? { h: 1 } : {})); }
    if (g === 'stair') { const o = { i: 0, x: Math.round(x - 1), y: Math.round(y - 1), w: 2, h: 2, to: k === 'down' ? (plan.floors[n + 1] ? n + 1 : -1) : n - 1, d: k }; if (!stairFits(o)) return say('Лестнице нужно 2 на 2 клетки свободного пола.'); keep(); o.i = P.next(f); return add('stair', o); }
    if (g === 'spot') { keep(); const [cx, cy] = cellOf([x, y]); return add('spot', { i: P.next(f), k, a: P.at(f, x, y)?.i || 0, v: k === 'boss' ? 3 : k === 'cache' ? 2 : 1, x: cx + 0.5, y: cy + 0.5 }); }
  }
  stage.addEventListener('pointerdown', e => {
    if (e.target.closest(IGNORE)) return; if (e.pointerType === 'pen') pen = true; fingers.add(e.pointerId); if (fingers.size > 1) return cancel(); if (!ready || e.button || hand || space || (pen && e.pointerType === 'touch')) return;
    if (document.activeElement && document.activeElement !== stage && root.contains(document.activeElement)) document.activeElement.blur(); stage.focus({ preventScroll: true }); cur = pos(e); press(cur, e); over();
  });
  stage.addEventListener('pointermove', e => { if (e.target.closest?.(IGNORE) && !act) return; cur = e.pointerType === 'touch' && !act ? null : pos(e); if (act && fingers.size === 1) drag(cur); over(); });
  const lift = e => { fingers.delete(e.pointerId); if (!act) return; if (e.type === 'pointercancel') return cancel(); release(pos(e)); if (e.pointerType === 'touch') cur = null; over(); };
  stage.addEventListener('pointerup', lift); stage.addEventListener('pointercancel', lift); window.addEventListener('pointerup', e => fingers.delete(e.pointerId)); stage.addEventListener('pointerleave', () => { if (!act) { cur = null; over(); } });
  function cancel() { if (!act) return; const a = act; act = null; lifted = null; if (a.t === 'brush' || a.k) { const s = hist.pop(); if (s) back(s); buttons(); redraw(); } over(); }          // лёг второй палец: это жест, а не мазок

  /* ---------- поверх картинки ---------- */
  let overT = 0; const over = () => { if (!overT) overT = requestAnimationFrame(paintOver); if (sel) putPop(); }, PATHS = Object.fromEntries(Object.entries(GLYPH).map(([k, v]) => [k, new Path2D(v)])), TINT = { foe: '#d8503c', boss: '#a3262b', trap: '#d98a1f', cache: '#c9a227' };
  function paintOver() {
    overT = 0; const d = dpr(), W = stage.clientWidth, H = stage.clientHeight, c = oc, m = U * pz.z; if (overCv.width !== Math.round(W * d) || overCv.height !== Math.round(H * d)) { overCv.width = Math.round(W * d); overCv.height = Math.round(H * d); } c.setTransform(d, 0, 0, d, 0, 0); c.clearRect(0, 0, W, H); if (!plan) return; const f = F(), old = plan.look === 'old'; c.lineCap = c.lineJoin = 'round';
    const two = (path, dash = [], col = '#fff') => { for (const [s, l] of [['rgba(0,0,0,.65)', 4], [col, 1.8]]) { c.strokeStyle = s; c.lineWidth = l; c.setLineDash(dash); c.beginPath(); path(); c.stroke(); } c.setLineDash([]); }, dot = (x, y, r = 8) => { c.fillStyle = '#fff'; c.strokeStyle = '#1a1209'; c.lineWidth = 2; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); c.stroke(); };
    const shape = s => { if (s.t === 'rect') c.rect(X(s.x), Y(s.y), s.w * m, s.h * m); else if (s.t === 'round') { c.moveTo(X(s.x + s.r), Y(s.y)); c.arc(X(s.x), Y(s.y), s.r * m, 0, TAU); } else if (s.t === 'poly') { s.p.forEach((q, i) => (i ? c.lineTo(X(q[0]), Y(q[1])) : c.moveTo(X(q[0]), Y(q[1])))); c.closePath(); } else edgeOf(P.pairs(s.c)); };
    const edgeOf = L => { const S = new Set(L.map(q => q[1] * 1000 + q[0])), has = (x, y) => S.has(y * 1000 + x), ln = (a, b, u, v) => { c.moveTo(X(a), Y(b)); c.lineTo(X(u), Y(v)); }; L.forEach(([x, y]) => { if (!has(x, y - 1)) ln(x, y, x + 1, y); if (!has(x + 1, y)) ln(x + 1, y, x + 1, y + 1); if (!has(x, y + 1)) ln(x, y + 1, x + 1, y + 1); if (!has(x - 1, y)) ln(x, y, x, y + 1); }); }, tint = (L, col) => { c.fillStyle = col; L.forEach(q => c.fillRect(X(q[0]), Y(q[1]), m + 0.5, m + 0.5)); };
    if (m > 9) { c.strokeStyle = old ? 'rgba(60,40,20,.1)' : 'rgba(255,240,215,.09)'; c.lineWidth = 1; c.beginPath(); for (let x = Math.max(0, Math.ceil(-pz.tx / m)); x <= f.W && X(x) < W; x++) { c.moveTo(X(x), Math.max(0, Y(0))); c.lineTo(X(x), Math.min(H, Y(f.H))); } for (let y = Math.max(0, Math.ceil(-pz.ty / m)); y <= f.H && Y(y) < H; y++) { c.moveTo(Math.max(0, X(0)), Y(y)); c.lineTo(Math.min(W, X(f.W)), Y(y)); } c.stroke(); }
    const em = parseFloat(getComputedStyle(root).fontSize), text = (t, x, y, k = 0.8, al = 'center') => { c.font = `600 ${em * k}px "Alegreya Sans", sans-serif`; c.textAlign = al; c.textBaseline = 'middle'; c.lineWidth = 3.5; c.strokeStyle = old ? 'rgba(251,246,232,.92)' : 'rgba(15,9,5,.85)'; c.strokeText(t, x, y); c.fillStyle = old ? '#2a1a0c' : '#fff3d8'; c.fillText(t, x, y); };
    if (m > 11) f.areas.forEach(a => { if (a.k !== 'room' || !a.n) return; const b = P.box(a.s), w = (b[2] - b[0]) * m; c.font = `600 ${em * 0.8}px "Alegreya Sans", sans-serif`; if (c.measureText(a.n).width < w + m) text(a.n, X((b[0] + b[2]) / 2), Y(b[1]) + em * 0.75); });
    f.doors.forEach(q => { if (q.k !== 'secret') return; const e = P.ends(q); two(() => { c.moveTo(X(e[0]), Y(e[1])); c.lineTo(X(e[2]), Y(e[3])); }, [4, 4], '#ffd27a'); if (m > 12) text('П', X(q.x), Y(q.y), 0.85); });
    if (grp === 'light' || grp === 'pick') f.lights.forEach(q => { c.fillStyle = q.c; c.strokeStyle = '#1a1209'; c.lineWidth = 1.6; c.beginPath(); c.arc(X(q.x), Y(q.y), clamp(m * 0.16, 3, 7), 0, TAU); c.fill(); c.stroke(); });
    f.stairs.forEach(q => { const t = q.to >= 0 && plan.floors[q.to] ? fname(plan.floors[q.to], q.to) : 'Наружу'; if (m > 12) text((q.d === 'down' ? '↓ ' : '↑ ') + t, X(q.x + q.w / 2), Y(q.y + q.h) + em * 0.6, 0.78); });
    f.spots.forEach(s => { if (!fresh(s)) return; const x = X(s.x), y = Y(s.y), r = clamp(m * 0.46, 8, 17) * (s.k === 'boss' ? 1.2 : 1); if (x < -30 || y < -30 || x > W + 30 || y > H + 30) return; c.fillStyle = TINT[s.k]; c.strokeStyle = '#fff3d8'; c.lineWidth = 1.8; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); c.stroke(); c.save(); c.translate(x - r * 0.62, y - r * 0.62); c.scale((r * 1.24) / 24, (r * 1.24) / 24); c.lineWidth = 2.6; c.stroke(PATHS[s.k]); c.restore(); });
    if (act?.t === 'brush') { const col = tool === 'fill' ? 'rgba(20,14,10,.6)' : tool === 'cave' ? 'rgba(255,220,160,.4)' : { 'zone:water': 'rgba(80,150,190,.55)', 'zone:deep': 'rgba(30,80,130,.65)', 'zone:rough': 'rgba(190,150,90,.55)', 'zone:pit': 'rgba(0,0,0,.7)', 'zone:ice': 'rgba(190,225,240,.6)', wood: 'rgba(70,120,60,.5)', cliff: 'rgba(60,54,48,.7)' }[tool] || 'rgba(255,255,255,.35)', L = [...act.c.values()]; tint(L, col); two(() => edgeOf(L)); }
    if (act?.t === 'way') { const L = route(act.p), w = size.way, S = new Map(); L.forEach(q => { for (let j = 0; j < w; j++) for (let i = 0; i < w; i++) S.set((q[1] + j) * 1000 + q[0] + i, [q[0] + i, q[1] + j]); }); const all = [...S.values()]; tint(all, 'rgba(255,220,160,.4)'); two(() => edgeOf(all)); }
    const track = (L, w) => { c.save(); c.globalAlpha = 0.55; c.strokeStyle = '#ffdca0'; c.lineWidth = w * m; c.beginPath(); L.forEach((q, i) => c[i ? 'lineTo' : 'moveTo'](X(q[0]), Y(q[1]))); c.stroke(); c.restore(); }; if (act?.t === 'road' && act.p.length > 1) track(act.p, size.road);
    if (act?.t === 'wall') { two(() => { c.moveTo(X(act.a[0]), Y(act.a[1])); c.lineTo(X(act.b[0]), Y(act.b[1])); }); dot(X(act.a[0]), Y(act.a[1]), 5); dot(X(act.b[0]), Y(act.b[1]), 5); }
    const ghost = (s, ok) => { c.fillStyle = ok ? 'rgba(255,220,160,.3)' : 'rgba(210,60,40,.35)'; c.beginPath(); shape(s); c.fill(); two(() => shape(s), [], ok ? '#fff' : '#ff9a86'); const b = P.box(s); text(`${Math.round(b[2] - b[0])} на ${Math.round(b[3] - b[1])}`, X((b[0] + b[2]) / 2), Y((b[1] + b[3]) / 2), 0.95); };
    if (act?.t === 'draw') { const s = boxShape(act.a, act.b, tool === 'room:round'); ghost(s, free(s)); } if ((act?.t === 'size' || (act?.t === 'move' && act.type === 'area')) && act.s) ghost(act.s, act.ok !== false);
    if (lifted?.type === 'thing') { c.save(); c.translate(pz.tx, pz.ty); PLANT.draw(c, lifted.o, m, 0); c.restore(); }
    const mark = act?.k && act.type !== 'area' ? act : sel && !(sel.type === 'area' && act) ? sel : null;
    if (mark) { const { type, o } = mark, bad = act?.ok === false; if (type === 'area') { two(() => shape(o.s)); if (movable(o)) corners(o).forEach(q => dot(X(q[0]), Y(q[1]))); } else if (type === 'road') two(() => P.dense(o.p).forEach((q, i) => c[i ? 'lineTo' : 'moveTo'](X(q[0]), Y(q[1]))), [7, 6]); else if (type === 'wall') two(() => { c.moveTo(X(o[0]), Y(o[1])); c.lineTo(X(o[2]), Y(o[3])); }); else if (type === 'door') { const e = P.ends(o); two(() => { c.moveTo(X(e[0]), Y(e[1])); c.lineTo(X(e[2]), Y(e[3])); }); } else { const b = frame(type, o); if (type === 'stair') two(() => c.rect(X(b[0]), Y(b[1]), (b[2] - b[0]) * m, (b[3] - b[1]) * m), [], bad ? '#ff9a86' : '#fff'); else two(() => c.arc(X(o.x), Y(o.y), Math.max(15, ((b[2] - b[0]) / 2) * m), 0, TAU), type === 'light' ? [] : [6, 5], bad ? '#ff9a86' : '#fff'); if (type === 'light') two(() => c.arc(X(o.x), Y(o.y), o.r * m, 0, TAU), [5, 6]); } }
    if (cur && !act && !hand && !space && ready) {
      const g = base(); if (BRUSH.has(g) && inside(cur)) two(() => edgeOf(disc(cur[0], cur[1], size[g]))); else if (g === 'way' && inside(cur)) { const q = cellOf(cur); two(() => c.rect(X(q[0]), Y(q[1]), size.way * m, size.way * m)); } else if (g === 'road' && inside(cur)) two(() => c.arc(X(cur[0]), Y(cur[1]), (size.road / 2) * m, 0, TAU)); else if (g === 'wall') dot(X(Math.round(cur[0])), Y(Math.round(cur[1])), 5);
      else if (g === 'door' && !sel) { const q = P.gate(f, cur[0], cur[1], 1.1); if (q && !HIT.door(...cur)) { const e = P.ends({ ...q, w: 1 }); two(() => { c.moveTo(X(e[0]), Y(e[1])); c.lineTo(X(e[2]), Y(e[3])); }); } }
    }
  }

  /* ---------- кнопки и клавиши ---------- */
  $('[data-wm-undo]').onclick = () => step(hist, redo); $('[data-wm-redo]').onclick = () => step(redo, hist); $('[data-wm-done]').onclick = () => done();
  $('[data-wm-back]').addEventListener('click', e => { if (cfg.pid && ready) { e.preventDefault(); done(); } });
  const name = $('[data-wm-name]'); name.addEventListener('input', () => { title = name.value; changed(); }); name.addEventListener('keydown', e => { if (e.key === 'Enter') name.blur(); });
  const setHand = on => { hand = on; stage.classList.toggle('hand', on || space); $('[data-wm-hand]').setAttribute('aria-pressed', on); over(); }; $('[data-wm-hand]').onclick = () => setHand(!hand);
  root.addEventListener('click', e => { const z = e.target.closest('[data-wm-z]')?.dataset.wmZ; if (!plan) return; if (z === 'fit') fit(true); else if (z) { fitted = false; pz.zoomAt(z === 'in' ? 1.5 : 1 / 1.5, null, null, 200); } });
  document.addEventListener('keydown', e => {
    if (document.querySelector('dialog[open]') || (/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) && e.target.type !== 'range')) return; const c = e.ctrlKey || e.metaKey;
    if (c && e.code === 'KeyZ') { e.preventDefault(); e.shiftKey ? step(redo, hist) : step(hist, redo); } else if (c && e.code === 'KeyY') { e.preventDefault(); step(redo, hist); } else if (c || e.altKey) return;
    else if (e.code === 'Space' && !e.target.closest('button')) { e.preventDefault(); if (!space) { space = true; stage.classList.add('hand'); } }
    else if (e.key === 'Escape') close(); else if ((e.key === 'Delete' || e.key === 'Backspace') && sel) pop.querySelector('[data-act=kill]')?.click();
  });
  document.addEventListener('keyup', e => { if (e.code === 'Space') { space = false; stage.classList.toggle('hand', hand); } });
  window.addEventListener('resize', () => { if (ready && fitted) fit(); }); new ResizeObserver(() => { if (ready && fitted) fit(); }).observe(side);

  /* ---------- начало ---------- */
  const hooks = {};
  function show(d, t, at = 0) { plan = d; n = clamp(at, 0, d.floors.length - 1); title = t || ''; name.value = title; hist = []; redo = []; sel = null; pop.hidden = true; ready = true; resize(); floors(); railUp(); setGroup(rock() ? grp : 'pick'); fit(); paint(); buttons(); over(); $('[data-wm-done]').textContent = cfg.pid ? 'На поле' : 'Построить'; }
  function load(d, t) { show(d, t); dirty = true; state('Пока только в этом окне'); }
  function swap(d, t) {                      // другой план на то же место: прежние номера не повторяются, иначе открытые комнаты и убитые враги перешли бы к новым
    if (!cfg.pid) return load(d, t); keep(); const h = hist; d.floors.forEach((f, i) => P.renum(f, Math.max(0, plan.floors[i] ? P.next(plan.floors[i]) : 0, ...(placed[i] || [])))); show(d, t || title, 0); hist = h; buttons(); changed();
  }
  async function begin() {
    wait('Открываю план', 0.3);
    try { const r = await fetch(cfg.data); if (!r.ok) throw new Error('План не открылся. Обновите страницу.'); rev = +r.headers.get('X-Plan-Rev') || rev; const d = await r.json(), t = d.title; delete d.title; P.open(d); show(d, t, cfg.floor); sigs = d.floors.map(q => sig(q, d)); wait(null); state(''); } catch (e) { wait(null); state(e.message, 1); }
  }
  window.PM = { cfg, esc, hooks, want: null, load, swap, create, title: () => title, get plan() { return plan; }, get n() { return n; }, get ready() { return ready; }, X, Y, pz, go, setGroup, setTool, open, save, done, state };
  if (cfg.pid) begin();
})();
