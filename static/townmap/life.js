/* Город за столом: то, чем он живёт, на экране «Карта» у Мастера. Город уже загружен (live.js), здесь — путь по улицам
   (walk.js): откуда и куда, сколько минут, показать игрокам, отряд пошёл. Хранит и считает часы turntables/town_life.py. */
(() => {
  'use strict';
  const wrap = document.querySelector('[data-cm][data-town]'); if (!wrap || !window.CampMap || !window.CMTown) return;
  const CM = CampMap, FILES = JSON.parse(wrap.dataset.town).js, esc = CM.esc, ic = CM.ic, stage = wrap.querySelector('.cm-stage'), card = wrap.querySelector('[data-tw-card]');
  const url = () => CM.data().town.life, post = (act, f = {}) => CM.post(url(), { act, ...f }), spaced = n => String(n).replace(/\B(?=(\d{3})+$)/g, ' '), plural = (n, a, b, c) => (n % 10 === 1 && n % 100 !== 11 ? a : [2, 3, 4].includes(n % 10) && ![12, 13, 14].includes(n % 100) ? b : c);

  /* ---------- как пройти ---------- */
  let way = null, need = null;                // way — открытая панель: {a, b — концы {title, spot, at}, pick — какой конец сейчас выбирают, pace, r — найденный путь, shown}
  const box = document.createElement('section'); box.className = 'tw-way card'; box.hidden = true; box.setAttribute('aria-label', 'Как пройти'); stage.append(box);
  const partyEnd = () => { const p = CM.data().path.at(-1); return p ? { title: 'Отряд', spot: 0, at: [p.x, p.y] } : null; };
  const endOf = (w, p) => { const b = p.spot && w.b.find(q => q.i === p.spot); return b ? { title: p.title, spot: b.i, b } : { title: p.title, spot: 0, at: [p.x, p.y] }; };
  async function open(p) {
    const w = await CMTown.town(); if (!w) return; if (!window.TOWNWAY) await (need = need || CMTown.js(FILES[2]));
    const b = p ? endOf(w, p) : null, a = partyEnd(); way = { w, a, b, pick: !a ? 'a' : !b ? 'b' : null, pace: 'normal', r: null, shown: false }; count();
  }
  function count() {
    const v = way; if (!v) return; v.r = null;
    if (v.a && v.b) { const pt = q => q.b || [q.at[0] * v.w.W, q.at[1] * v.w.H]; v.r = TOWNWAY.find(v.w, pt(v.a), pt(v.b)); v.pts = v.r.p.map(q => [+(q[0] / v.w.W).toFixed(5), +(q[1] / v.w.H).toFixed(5)]); }
    draw(); if (v.r) look(); if (v.shown) (v.r ? show() : hide());
  }
  function look() {                          // показать весь путь рядом с панелью: справа от неё или над ней, где крупнее
    const xs = way.pts.map(q => q[0] * CM.W), ys = way.pts.map(q => q[1] * CM.H), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), sw = stage.clientWidth, sh = stage.clientHeight, P = box.getBoundingClientRect(), S = stage.getBoundingClientRect(), right = P.right - S.left, top = P.top - S.top;
    const best = [[right + 20, 70, sw - 80, sh - 30], [30, 70, sw - 80, top - 20]].map(([a, b, c, d]) => ({ x: (a + c) / 2, y: (b + d) / 2, z: Math.min((c - a - 90) / Math.max(1, x1 - x0), (d - b - 70) / Math.max(1, y1 - y0)) })).sort((a, b) => b.z - a.z)[0], z = Math.max(CM.pz.minZ(), Math.min(1.3, best.z));
    CM.pz.set(z, best.x - ((x0 + x1) / 2) * z, best.y + 20 - ((y0 + y1) / 2) * z, matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 450);
  }
  const shut = q => { const p = q.spot && CM.data().places.find(x => x.spot === q.spot); return p && p.open && !p.open.on ? p.open.text.toLowerCase() : ''; };
  const mins = k => TOWNWAY.mins(way.r.ft, k), word = n => `${n} ${plural(n, 'минута', 'минуты', 'минут')}`;
  function draw() {
    box.hidden = !way; if (!way) { CM.way(CM.data().walk); hint(); return; }
    const v = way, r = v.r, end = (k, t) => `<button type="button" class="tw-end" data-tw-end="${k}" aria-pressed="${v.pick === k}"><small>${t}</small><b>${v.pick === k ? 'Нажмите на дом' : v[k] ? esc(v[k].title) : 'Дом не выбран'}</b></button>`;
    const L = r ? [...r.roads, ...(r.roads.length ? [] : r.wards), r.bridge ? 'мост' : '', r.gate ? 'ворота' : ''].filter(Boolean) : [], home = v.a && !v.a.spot && v.a.title === 'Отряд';
    box.innerHTML = `<button type="button" class="cm-pop-x" data-tw-x aria-label="Закрыть">×</button><div class="tw-ends">${end('a', 'Откуда')}<span aria-hidden="true">→</span>${end('b', 'Куда')}</div>` + (r ? `<p class="tw-num"><b>${word(mins(v.pace))}</b> ${spaced(r.ft)} футов</p>${L.length ? `<p class="tw-by">По дороге: ${L.map(esc).join(', ')}</p>` : ''}${r.wet ? '<p class="tw-by">Моста нет: часть пути по воде.</p>' : r.wall ? '<p class="tw-by">Ворот рядом нет: путь идёт через стену.</p>' : ''}${r.gate && !CM.data().town.now.gates ? `<p class="tw-by tw-no">Ворота закрыты до ${CM.data().town.now.till}.</p>` : ''}${shut(v.b) ? `<p class="tw-by tw-no">${esc(v.b.title)}: ${esc(shut(v.b))}</p>` : ''}
      <div class="seg tw-pace" role="group" aria-label="Темп">${Object.entries(TOWNWAY.PACE).map(([k, q]) => `<button type="button" data-tw-pace="${k}" aria-pressed="${k === v.pace}">${q[0]} <small>${mins(k)}</small></button>`).join('')}</div>
      <div class="tw-acts">${home || !CM.data().path.length ? `<button type="button" class="btn btn-small" data-tw-go>${ic('u-footprints')} Отряд идёт</button>` : ''}<button type="button" class="btn btn-ghost btn-small" data-tw-show aria-pressed="${v.shown}">${ic(v.shown ? 'u-eye' : 'u-eye-off')} ${v.shown ? 'Игроки видят' : 'Показать игрокам'}</button></div>` : '');
    CM.way(r ? { pts: v.pts, text: word(mins(v.pace)), a: v.a.title, b: v.b.title } : null); hint();
  }
  function hint() { const on = !!(way && way.pick); stage.classList.toggle('picking', on || CM.mode() !== 'view'); if (on || CM.mode() === 'view') CM.hint('', false); }      // что нажимать, сказано в самой панели
  const body = () => ({ pts: JSON.stringify(way.pts), ft: way.r.ft, pace: way.pace, a: way.a.spot || 0, b: way.b.spot || 0 });
  const show = () => post('walk', body()), hide = () => post('unwalk');
  box.addEventListener('click', async e => {
    const b = e.target.closest('button'); if (!b || !way) return; const d = b.dataset;
    if ('twX' in d) { way = null; draw(); }
    if (d.twEnd) { way.pick = way.pick === d.twEnd ? null : d.twEnd; draw(); }
    if (d.twPace) { way.pace = d.twPace; draw(); if (way.shown) show(); }
    if ('twShow' in d) { way.shown = !way.shown; draw(); (way.shown ? show : hide)(); }
    if ('twGo' in d) { b.disabled = true; const to = way.b.title, j = await post('go', body()); if (!j) { b.disabled = false; return; } way = null; draw(); if (window.FX && FX.sig) FX.sig('steps'); if (window.Toast) Toast.ok(`Отряд на месте: ${to}. ${j.clock ? 'Прошло: ' : 'В пути: '}${word(j.min)}.`); }
  });
  for (const k of ['pointerdown', 'wheel', 'dblclick']) box.addEventListener(k, e => e.stopPropagation());
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && way && !document.querySelector('dialog[open]')) { if (way.pick && way.a && way.b) way.pick = null; else way = null; draw(); } });

  const quarter = id => { const q = wards.find(v => v.id === id); return { t: q.t, ring: TOWNWARD.ring(w, id), land: CM.data().lands ? CM.data().lands.list.find(l => wardAt(l.x * w.W, l.y * w.H) === id) : null }; };
  window.CMLife = {
    quarter: f => (w && wards && wards.length > 1 ? quarter(wardAt(f.x * w.W, f.y * w.H)) : null), split: () => !!wards && wards.length > 1, wardCenter: id => { const b = w.blocks.filter(q => q.d === id).sort((x, y) => TOWN.area(y.p) - TOWN.area(x.p))[0], c = TOWN.center(b.p); return [c[0] / w.W, c[1] / w.H]; },      // район целиком — для режима «Владения»
    busy: () => !!way, walk: open,
    tap(f, p) {                               // выбираем конец пути: дом, метка или место на улице
      if (window.CMTalk && CMTalk.tap(f, p)) return true;      // выбирают второй дом для связи
      if (!way || !way.pick) return false; const v = way, w = v.w, b = p ? null : TOWN.houseAt(w, f.x * w.W, f.y * w.H, matchMedia('(pointer: coarse)').matches ? 7 : 2);
      v[v.pick] = p ? endOf(w, p) : b ? { title: CMTown.name(b), spot: b.i, b } : { title: 'Место на карте', spot: 0, at: [f.x, f.y] }; v.pick = !v.a ? 'a' : !v.b ? 'b' : null; count(); return true;
    },
  };

  /* ---------- случай на улице: районы города и их вид, таблица под него (turntables/street_tables_data.py) ---------- */
  let wards = null, ward = 0, near = null;
  const wardAt = (x, y) => TOWNWARD.at(w, wards, x, y);
  const mine = () => { const l = CM.data().lands; return l ? l.list.filter(q => wards.length > 1 && wardAt(q.x * w.W, q.y * w.H) === ward) : []; };      // чьи земли в этом районе
  function person() {                        // кто-то из здешних: свидетель, пострадавший или виновник
    const L = w.places.filter(p => p.spot && p.people.length && (wards.length < 2 || wardAt(p.x * w.W, p.y * w.H) === ward)).flatMap(p => p.people.map(q => [p, q])); near = L.length ? L[Math.random() * L.length | 0] : null;
  }
  function owner() {                         // чей район: герб хозяина или «Отдать фракции»; окно земли — static/faction-lands.js
    if (!window.CMLands || !CMLands.whole || wards.length < 2) return ''; const L = mine();
    return `<div class="tw-own">${L.map(q => `<button type="button" data-tw-land="${q.id}"><img src="${esc(q.own.crest)}" alt=""><span><small>Здесь хозяйничает</small><b>${esc(q.own.name)}</b></span></button>`).join('') || `<button type="button" class="linkbtn" data-tw-give>${ic('u-flag')} Отдать район фракции</button>`}</div>`;
  }
  function gossip(id) {                      // у встречного есть слух — вот он (static/townmap/talk.js)
    const r = CM.data().town.talk && CM.data().town.talk.rumors.find(q => q.id === id); if (!r) return '';
    return `<div class="tk-r"><p class="tk-say">${esc(r.text)}</p><div class="tk-do"><span class="tk-truth${r.truth ? '' : ' no'}">${r.truth ? 'Правда' : 'Ложь'}</span><button type="button" class="btn btn-small btn-ghost" data-tk-tell="${id}" aria-pressed="${!!r.told}">${ic(r.told ? 'u-eye' : 'u-chat')} ${r.told ? 'Игроки знают' : 'Отдать игрокам'}</button></div></div>`;
  }
  function street() {
    if (!w) return ''; if (!wards) { wards = TOWNWARD.list(w, CM.data().title); const p = CM.data().path.at(-1); ward = p ? wardAt(p.x * w.W, p.y * w.H) : wards[0].id; person(); }
    const q = wards.find(v => v.id === ward) || wards[0], t = CM.data().town, key = `street-${q.k}${t.now.dark ? '-night' : ''}`, own = k => t.streets[k] || k, keys = (t.ev && (!t.ev.d || t.ev.d - 1 === q.id || wards.length < 2) ? own(`street-${t.ev.k}`) + ',' : '') + own(key);      // беда или праздник — сперва её таблица
    return `<div class="tw-f"><span class="lbl">Случай на улице <small>${TOWNWARD.KIND[q.k]}</small></span><div class="tw-row">${wards.length > 1 ? `<select data-tw-ward aria-label="Район">${wards.map(v => `<option value="${v.id}"${v.id === ward ? ' selected' : ''}>${esc(v.t)}</option>`).join('')}</select>` : ''}<button type="button" class="btn btn-small" data-rtable="${esc(keys)}" data-cid="${t.cid}">${ic('u-dice')} Случай</button></div>
      ${near ? `<div class="tw-near"><button type="button" data-tw-near="${near[0].spot}"><small>Рядом</small><b>${esc(near[1].name)}</b><span>${esc([near[1].who, near[0].title].filter(Boolean).join(', '))}</span></button><button type="button" class="icon-btn" data-tw-other aria-label="Кто-то другой" data-tip="Кто-то другой">${ic('u-restart')}</button></div>${gossip(near[1].id)}` : ''}${owner()}</div>`;
  }

  /* ---------- карточка «Город сейчас» ---------- */
  let w = null;                              // сам город: правили в редакторе — берём новый
  function side() {
    if (!CM.data().town) return; CMTown.town().then(q => { if (q && q !== w) { w = q; wards = null; side(); } }, () => {}); card.hidden = false; const t = CM.data();
    const now = t.town.now, lamp = now.by === 'hand' ? now.stage : 'auto', gate = w && TOWN.crossings(w).some(g => g.wall);
    card.innerHTML = `<h2>${ic('u-home')} Город сейчас</h2><p class="tw-now s-${now.stage}">${ic(now.stage === 'day' ? 'u-sun' : 'u-moon')}<b>${now.time || now.name}</b>${now.time ? `<span>${now.name}</span>` : ''}</p>${gate ? `<p class="tw-gate">${ic('u-lock')} ${now.siege ? 'Ворота закрыты: осада' : now.gates ? 'Ворота открыты' : `Ворота закрыты до ${now.till}, стоит стража`}</p>` : ''}
      <div class="tw-f"><span class="lbl">Свет на карте</span><div class="seg tw-lamp" role="group" aria-label="Свет на карте">${[['auto', 'По часам'], ['day', 'День'], ['dusk', 'Вечер'], ['night', 'Ночь']].map(([k, n]) => `<button type="button" data-tw-lamp="${k}" aria-pressed="${k === lamp}">${n}</button>`).join('')}</div>${now.by === 'none' ? `<small>Часы мира не идут: на карте день. <a href="${esc(t.town.calendar)}">Поставить время</a></small>` : ''}</div>${street()}<div class="tw-do"><button type="button" class="btn btn-ghost btn-small" data-tw-walk>${ic('u-footprints')} Как пройти</button>${t.ev ? '' : `<button type="button" class="btn btn-ghost btn-small" data-tw-ev>${ic('u-flame')} Беда или праздник</button>`}</div>${t.ev ? `<div class="tw-tv">${ic(t.ev.ic)}<span><small>${esc(t.ev.t)}</small><b>${esc(t.ev.where || 'Весь город')}</b></span><button type="button" class="btn btn-ghost btn-small" data-tw-ev>Изменить</button></div>` : ''}${t.walk ? `<p class="tw-shown">Игроки видят путь: ${esc(t.walk.a)} → ${esc(t.walk.b)} <button type="button" class="linkbtn" data-tw-off>Убрать</button></p>` : ''}${t.town.focus ? `<div class="tw-tv">${ic('u-tv')}<span><small>На телевизоре</small><b>${esc(t.town.focus.title || 'Место на карте')}</b></span><button type="button" class="btn btn-ghost btn-small" data-tw-full>Вся карта</button></div>` : ''}`;
  }
  card.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; if ('twEv' in b.dataset && w) CMTrouble.open(TOWNWARD.list(w, CM.data().title)); if ('twFull' in b.dataset) { b.disabled = true; CMTown.tv(null); } if (b.dataset.twNear) { const q = w.b.find(v => v.i === +b.dataset.twNear), c = q && TOWN.center(q.p); if (c) CMTown.show(c[0] / w.W, c[1] / w.H); } if (b.dataset.twLand) CMLands.edit(CM.data().lands.list.find(q => String(q.id) === b.dataset.twLand)); if ('twGive' in b.dataset) CMLands.whole(quarter(ward)); if ('twOther' in b.dataset) { person(); side(); } if (b.dataset.twLamp) post('lamp', { v: b.dataset.twLamp }); if ('twWalk' in b.dataset) { CM.close(); open(null); } if ('twOff' in b.dataset) { if (way) { way.shown = false; draw(); } hide(); } });
  card.addEventListener('change', e => { if (e.target.matches('[data-tw-ward]')) { ward = +e.target.value; person(); side(); } });
  CM.draws.push(side); side();
})();
