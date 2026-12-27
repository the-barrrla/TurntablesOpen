/* Надписи поверх карты у Мастера: кнопка «Надпись» над картой (templates/campaign_map.html). Нажал на пустое место — новая, нажал
   на готовую — рамка с тремя кружками (повернуть, размер, изогнуть) и панель со шрифтом, цветом и обводкой. Правка сохраняется
   сама. Рисует static/maplabels.js, хранит turntables/map_labels.py. Работает поверх window.CampMap. */
(() => {
  'use strict';
  const CM = window.CampMap;
  if (!CM || !CM.admin || !window.MapLabels) return;
  const { wrap, world, W, H, esc, ic } = CM, stage = wrap.querySelector('.cm-stage'), url = JSON.parse(wrap.dataset.urls).labels, card = wrap.querySelector('[data-ml-card]');
  const LOOK = ['f', 's', 'c', 'h', 'hw', 'a', 'b', 'sp', 'w', 'i', 'o'], BASE = { f: MapFonts.FIRST, s: 22, c: '#2b1b0c', h: '#fff4d8', hw: 22, a: 0, b: 0, sp: 0, w: 1, i: 0, o: 100 };
  /* готовые виды: с них удобно начинать, дальше всё правится */
  const KINDS = [
    ['Город', { f: 'alegreya', s: 16, c: '#2b1b0c', h: '#fff4d8', hw: 24, sp: 0, w: 1, i: 0, o: 100 }],
    ['Страна', { f: 'forum', s: 46, c: '#7a1f14', h: '#fff1d6', hw: 14, sp: 34, w: 0, i: 0, o: 82 }],
    ['Море', { f: 'ptserif', s: 28, c: '#1f4f78', h: '#dcecf5', hw: 16, sp: 14, w: 0, i: 1, o: 100 }],
    ['Горы', { f: 'cormorantsc', s: 24, c: '#4a3320', h: '#f6ead0', hw: 20, sp: 18, w: 1, i: 0, o: 100 }],
    ['Лес', { f: 'kurale', s: 22, c: '#23522c', h: '#e4f0d2', hw: 20, sp: 8, w: 0, i: 0, o: 100 }],
    ['Пометка', { f: 'caveat', s: 20, c: '#9c1f1f', h: '#fff4d8', hw: 18, sp: 0, w: 1, i: 0, o: 100 }],
    ['Светлая', { f: 'alegreya', s: 20, c: '#fff1c9', h: '#1a1208', hw: 22, sp: 4, w: 1, i: 0, o: 100 }],
  ];
  const INKS = ['#2b1b0c', '#ffffff', '#fff1c9', '#9c1f1f', '#1f4f78', '#23522c', '#8a5a12', '#5a3273'], HALOS = ['', '#fff4d8', '#ffffff', '#1a1208', '#dcecf5', '#e4f0d2'];
  const NAMES = { '#2b1b0c': 'Чернила', '#ffffff': 'Белый', '#fff1c9': 'Кремовый', '#9c1f1f': 'Красный', '#1f4f78': 'Синий', '#23522c': 'Зелёный', '#8a5a12': 'Охра', '#5a3273': 'Фиолетовый', '': 'Без обводки', '#fff4d8': 'Кремовая', '#1a1208': 'Тёмная', '#dcecf5': 'Голубая', '#e4f0d2': 'Светло-зелёная' };
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), rad = d => (d * Math.PI) / 180, on = () => CM.mode() === 'label';
  let sel = null, was = '', act = null, timer = 0, chain = Promise.resolve(), look = { ...BASE };
  const live = new Set(), hist = [];                          // live — черновики, которых ещё нет в ответе сервера; hist — для «Отменить»
  try { look = { ...BASE, ...JSON.parse(localStorage.getItem('ml:look') || '{}'), a: 0, b: 0 }; } catch (e) { /* чужая запись */ }

  /* ---------- что нарисовано ---------- */
  function rows() {
    const list = CM.data().labels.rows.map(l => [...live].find(d => d.id === l.id) || l);
    for (const d of live) if (!d.id && d.t.trim()) list.push(d);
    return list;
  }
  const box = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  box.setAttribute('class', 'cm-svg ml-box'); box.setAttribute('viewBox', `0 0 ${W} ${H}`); box.setAttribute('aria-hidden', 'true');
  box.innerHTML = '<path class="ml-f0"/><path class="ml-f1"/>'; box.style.display = 'none';
  world.append(box);
  const HAND = [['turn', 'Повернуть', '<path d="M19 12a7 7 0 1 1-2.2-5.1M19 4v4h-4"/>'], ['size', 'Размер', '<path d="M8 16 16 8M10.5 8H16v5.5M13.5 16H8v-5.5"/>'], ['bend', 'Изогнуть', '<path d="M4 17C6 9 18 9 20 17"/><path d="M12 8V4M10 5.5 12 3.5l2 2"/>']]
    .map(([k, t, d]) => { const b = document.createElement('button'); b.type = 'button'; b.className = 'ml-h'; b.dataset.k = k; b.setAttribute('aria-label', t); b.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`; b.hidden = true; world.append(b); return b; });

  /* точка надписи (в её собственных осях) → точка карты */
  const out = (l, p) => { const a = rad(l.a); return [l.x * W + Math.cos(a) * p[0] - Math.sin(a) * p[1], l.y * H + Math.sin(a) * p[0] + Math.cos(a) * p[1]]; };
  const into = (l, x, y) => { const a = -rad(l.a), dx = x - l.x * W, dy = y - l.y * H; return [Math.cos(a) * dx - Math.sin(a) * dy, Math.sin(a) * dx + Math.cos(a) * dy]; };
  function frame(l) {                                         // рамка: прямоугольник или кусок кольца
    const m = MapLabels.box(l, W), q = m.arc, k = 1 / CM.pz.z, pad = 6 * k, hw = m.w / 2 + pad, hh = m.h / 2 + pad;
    if (!q) return { path: [[-hw, -hh], [hw, -hh], [hw, hh], [-hw, hh]], turn: [hw + 20 * k, 0], size: [-hw - 2 * k, hh + 2 * k], bend: [0, -hh - 20 * k] };
    const t = q.half + pad / q.mid, N = 24, far = q.mid + hh, near = Math.max(2, q.mid - hh), line = r => Array.from({ length: N + 1 }, (_, i) => MapLabels.on(q, -t + (2 * t * i) / N, r));
    const end = MapLabels.on(q, t + (20 * k) / q.mid, q.mid), edge = MapLabels.on(q, -t, q.up ? near : far);
    return { path: [...line(far), ...line(near).reverse()], turn: end, size: edge, bend: MapLabels.on(q, 0, q.up ? far + 20 * k : near - 20 * k) };
  }
  let raf = 0;
  const draw = () => { if (!raf) raf = requestAnimationFrame(paint); };
  function paint() {
    raf = 0;
    CM.letters(rows());
    const show = sel && sel.t.trim();
    box.style.display = show ? '' : 'none'; HAND.forEach(b => { b.hidden = !show; });
    if (show) {
      const f = frame(sel), d = 'M' + f.path.map(p => out(sel, p).map(v => v.toFixed(1)).join(' ')).join('L') + 'Z';
      [...box.children].forEach(q => q.setAttribute('d', d));
      HAND.forEach(b => { const p = out(sel, f[b.dataset.k]); b.style.left = (p[0] / W) * 100 + '%'; b.style.top = (p[1] / H) * 100 + '%'; });
    }
    list();
  }
  let listed = null;
  const line = (l, i) => `<li><button type="button" class="ml-go" data-i="${i}">${esc(l.t)}</button><button type="button" class="icon-btn" data-eye="${i}" aria-pressed="${!l.hidden}" aria-label="Игроки видят" data-tip="${l.hidden ? 'Видите только вы' : 'Игроки видят'}">${ic(l.hidden ? 'u-eye-off' : 'u-eye')}</button></li>`;
  function list() {                                           // карточка сбоку: найти надпись, скрыть или показать её игрокам. Надписей бывает тысяча, поэтому меняем только то, что изменилось
    const r = rows(), ul = card.querySelector('ul'), keys = r.map(l => [l.id, l.t, l.hidden ? 1 : 0]);
    if (!listed || listed.length !== keys.length) {
      card.hidden = !r.length;
      card.querySelector('.sec-n').textContent = r.length || '';
      ul.innerHTML = r.map(line).join('');
    } else keys.forEach((k, i) => {
      const o = listed[i], go = ul.children[i].firstChild;
      if (o[2] !== k[2]) ul.children[i].outerHTML = line(r[i], i);
      else if (o[1] !== k[1]) go.firstChild ? (go.firstChild.data = k[1]) : (go.textContent = k[1]);
    });
    listed = keys;
    const old = ul.querySelector('[aria-current]'), now = sel && ul.children[r.indexOf(sel)]?.firstChild;
    if (old && old !== now) old.removeAttribute('aria-current');
    if (now && old !== now) now.setAttribute('aria-current', 'true');
  }
  card.addEventListener('click', e => {
    const b = e.target.closest('[data-i], [data-eye]');
    if (!b) return;
    const l = rows()[+(b.dataset.i ?? b.dataset.eye)];
    if (!l) return;
    if (b.dataset.eye) { const d = sel && sel.id === l.id ? sel : { ...l }, a = pack(l); d.hidden = d.hidden ? 0 : 1; live.add(d); store(d, a); if (d === sel) fill(); return draw(); }
    if (!on()) CM.setMode('label');
    pick(l);
    if (innerWidth <= 900) stage.scrollIntoView({ block: 'center', behavior: 'instant' });
  });

  /* ---------- сохранение и отмена ---------- */
  const pack = l => { const o = { t: l.t.trim(), x: +l.x.toFixed(5), y: +l.y.toFixed(5), hidden: l.hidden ? 1 : 0 }; LOOK.forEach(k => { o[k] = l[k]; }); return o; };
  function send(f) {
    const fd = new FormData();
    fd.set('csrf_token', wrap.dataset.csrf);
    for (const k in f) fd.set(k, k === 'body' ? JSON.stringify(f[k]) : f[k]);
    return fetch(url, { method: 'POST', body: fd, credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } }).then(r => r.json());
  }
  const oops = j => { if (window.Toast) Toast.error((j && j.error) || 'Нет связи с сайтом. Последняя правка не сохранилась.'); };
  function store(d, before, mute) {                           // d — черновик, before — каким он был (null — новый)
    const body = pack(d);
    chain = chain.then(async () => {
      const j = await send(d.id ? { act: 'save', id: d.id, body } : { act: 'add', body: [body] }).catch(() => null);
      if (!j || !j.ok) { oops(j); live.delete(d); if (d === sel) close(true); return draw(); }
      if (!d.id) d.id = j.ids[0];
      if (!mute) hist.push({ id: d.id, a: before, b: body });
      if (d !== sel) live.delete(d);
      CM.set(j.data);
    });
    return chain;
  }
  function flush() {                                          // выбранная надпись изменилась — записать
    clearTimeout(timer);
    if (!sel || !sel.t.trim()) return;
    const now = JSON.stringify(pack(sel));
    if (now === was) return;
    const before = was ? JSON.parse(was) : null;
    was = now;
    store(sel, before);
  }
  const later = () => { clearTimeout(timer); timer = setTimeout(flush, 450); draw(); };
  function remove(d, mute) {
    const before = pack(d);
    live.delete(d);
    chain = chain.then(async () => {
      if (!d.id) return;
      const j = await send({ act: 'del', id: d.id }).catch(() => null);
      if (!j || !j.ok) return oops(j);
      if (!mute) hist.push({ id: d.id, a: before, b: null });
      CM.set(j.data);
    });
    return chain;
  }
  async function undo() {
    flush(); close(); await chain;
    const h = hist.pop();
    if (!h) return window.Toast && Toast.info('Отменять нечего.');
    if (!h.a) return remove({ id: h.id, ...h.b }, true);
    const d = { ...h.a, id: h.b ? h.id : 0 };
    live.add(d);
    await store(d, null, true);
    if (!h.b) hist.forEach(q => { if (q.id === h.id) q.id = d.id; });       // вернули стёртую: у неё теперь другой номер
  }

  /* ---------- панель ---------- */
  let panel = null;
  const range = (k, t, lo, hi, step = 1) => `<label class="ml-r"><span>${t}</span><input type="range" data-k="${k}" min="${lo}" max="${hi}" step="${step}"></label>`;
  const swatch = (k, c) => `<button type="button" class="ml-sw${c ? '' : ' none'}" data-c="${k}:${c}" style="--sw: ${c || 'transparent'}" aria-label="${NAMES[c]}" data-tip="${NAMES[c]}"></button>`;
  const colors = (k, t, list) => `<div class="ml-c"><span id="ml-${k}">${t}</span><div class="ml-sws" role="group" aria-labelledby="ml-${k}">${list.map(c => swatch(k, c)).join('')}<label class="ml-sw own" data-tip="Свой цвет">${ic('u-palette')}<input type="color" data-k="${k}" aria-label="Свой цвет"></label></div></div>`;
  function build() {
    panel = document.createElement('section');
    panel.className = 'ml-panel'; panel.setAttribute('aria-label', 'Надпись');
    panel.innerHTML = `<div class="ml-in"><div class="ml-col">
      <label class="ml-l">Текст <input maxlength="100" data-k="t" autocomplete="off" placeholder="Северные горы"></label>
      <div class="ml-kinds" role="group" aria-label="Готовый вид">${KINDS.map(([t, o], i) => `<button type="button" data-kind="${i}" style="font-family: ${esc(MapFonts.stack(o.f))}; color: ${o.c}; background: ${o.h}; font-weight: ${o.w ? 700 : 400};${o.i ? ' font-style: italic;' : ''}">${t}</button>`).join('')}</div>
      <div class="ml-l"><span id="ml-font">Шрифт</span><button type="button" class="ml-font" data-font aria-labelledby="ml-font ml-font-n"><b id="ml-font-n"></b>${ic('u-chev-r')}</button></div><p class="ml-lack" role="status" hidden></p>
      <div class="seg ml-bi" role="group" aria-label="Начертание"><button type="button" data-t="w"><b>Жирный</b></button><button type="button" data-t="i"><i>Курсив</i></button></div></div>
      <div class="ml-col">
      ${range('s', 'Размер', 0, 100, 0.5)}
      ${colors('c', 'Цвет', INKS)}
      ${colors('h', 'Обводка', HALOS)}
      ${range('hw', 'Толщина', 4, 60)}${range('a', 'Наклон', -180, 180)}${range('b', 'Изгиб', -180, 180)}${range('sp', 'Разрядка', -10, 150)}${range('o', 'Плотность', 15, 100)}
      <label class="switch sw-line"><input type="checkbox" data-k="hidden"><span class="slider"></span> Вижу только я</label></div></div>
      <div class="ml-foot"><button type="button" class="linkbtn cm-danger" data-act="del">${ic('u-trash')} Убрать</button><button type="button" class="icon-btn" data-act="copy" aria-label="Такая же рядом" data-tip="Такая же рядом">${ic('u-copy')}</button><button type="button" class="btn btn-small" data-act="ok">Готово</button></div>`;
    MapFontPick.list().then(() => MapFonts.load(KINDS.map(k => k[1].f))).then(() => { panel.querySelectorAll('[data-kind]').forEach((b, i) => { b.style.fontFamily = MapFonts.stack(KINDS[i][1].f); }); fill(); draw(); }).catch(() => { /* образцы останутся запасным шрифтом */ });
    panel.addEventListener('input', e => {
      const i = e.target, k = i.dataset.k;
      if (!k || !sel) return;
      sel[k] = k === 't' ? i.value : k === 'hidden' ? (i.checked ? 1 : 0) : k === 's' ? grow(+i.value) : i.type === 'color' ? i.value : +i.value;
      if ((k === 'a' && Math.abs(sel.a % 90) < 2) || (k === 'b' && Math.abs(sel.b) < 6)) sel[k] = k === 'a' ? Math.round(sel.a / 90) * 90 : 0;
      if (k === 'h' && !sel.hw) sel.hw = 20;
      if (i.type === 'color') marks();
      if (k === 't') fill();
      later();
    });
    panel.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.dataset.k === 't') { e.preventDefault(); close(); } });
    panel.addEventListener('click', e => {
      const b = e.target.closest('button');
      if (!b || !sel) return;
      if (b.dataset.c) { const [k, c] = b.dataset.c.split(':'); sel[k] = c; if (k === 'h' && c && !sel.hw) sel.hw = 20; fill(); later(); }
      if (b.dataset.t) { sel[b.dataset.t] = sel[b.dataset.t] ? 0 : 1; fill(); later(); }
      if (b.dataset.kind) { Object.assign(sel, KINDS[+b.dataset.kind][1]); fill(); MapFonts.load([sel.f]).then(draw); later(); }
      if ('font' in b.dataset) MapFontPick.open({ value: sel.f, text: sel.t, done: id => { if (!sel) return; sel.f = id; fill(); MapFonts.load([id]).then(draw); later(); } });
      if (b.dataset.act === 'ok') close();
      if (b.dataset.act === 'del') { const d = sel; close(true); remove(d); draw(); if (window.Toast) Toast.info('Надпись убрана. Вернуть её можно стрелкой над картой.'); }
      if (b.dataset.act === 'copy') { const d = { ...sel, id: 0, x: clamp(sel.x + 0.02, 0, 1), y: clamp(sel.y + (sel.s / 1000) * 1.6 * (W / H), 0, 1) }; pick(d, true); }
    });
  }
  /* ползунок размера идёт по кривой: мелкие надписи точнее, крупные быстрее */
  const grow = v => +(4 * Math.pow(200 / 4, v / 100)).toFixed(2), slide = s => (100 * Math.log(s / 4)) / Math.log(200 / 4);
  function marks() {
    panel.querySelectorAll('[data-c]').forEach(b => { const [k, c] = b.dataset.c.split(':'); b.setAttribute('aria-pressed', sel[k] === c); });
    for (const [k, l] of [['c', INKS], ['h', HALOS]]) { const own = !l.includes(sel[k]), i = panel.querySelector(`input[type=color][data-k=${k}]`); i.value = sel[k] || '#ffffff'; i.parentNode.classList.toggle('on', own); i.parentNode.style.setProperty('--sw', own ? sel[k] : 'transparent'); }
    panel.querySelector('[data-k=hw]').closest('label').hidden = !sel.h;
  }
  function fill() {
    if (!sel) return;
    panel.querySelectorAll('input[data-k]').forEach(i => {
      const k = i.dataset.k;
      if (i.type === 'checkbox') i.checked = !!sel[k]; else if (i.type === 'range') i.value = k === 's' ? slide(sel.s) : sel[k]; else if (k === 't' && i !== document.activeElement) i.value = sel.t;
    });
    panel.querySelectorAll('[data-t]').forEach(b => b.setAttribute('aria-pressed', !!sel[b.dataset.t]));
    const n = panel.querySelector('.ml-font b'); n.textContent = MapFonts.name(sel.f); n.style.fontFamily = MapFonts.stack(sel.f);
    const p = panel.querySelector('.ml-lack'), no = MapFonts.lacks(sel.f, sel.t);
    p.hidden = !no; if (no) p.innerHTML = ic('u-warning') + esc(no.length > 6 ? 'В этом шрифте нет русских букв, их место занял «Georgia».' : `Нет букв: ${[...no].join(' ')}. Их место занял «Georgia».`);
    marks();
  }
  /* панель стоит на месте правой колонки и карту не закрывает; где колонки нет, ложится снизу, а карта приподнимается, если надпись под ней */
  function dock() {
    if (!sel || !panel) return;
    const low = innerWidth <= 900, home = low ? stage : wrap;
    if (panel.parentNode !== home) home.append(panel);
    panel.style.maxHeight = low ? '' : stage.offsetHeight + 'px';
    if (!low) return;
    const y = CM.pz.ty + sel.y * H * CM.pz.z, bar = wrap.querySelector('.cm-tools').offsetHeight + 24, free = stage.clientHeight - panel.offsetHeight - 24;
    if (y > free - 30 || y < bar) lift = (bar + free) / 2 - y;
    if (lift) { CM.pz.free = true; CM.pz.ty += lift; CM.pz.apply(true); lift = 0; }
  }
  let lift = 0;
  function pick(l, isNew) {
    if (sel && (sel === l || (sel.id && sel.id === l.id && !isNew))) return;
    close();
    if (!panel) build();
    sel = isNew ? { ...l, id: 0 } : live.has(l) ? l : [...live].find(d => d.id === l.id) || { ...l };
    live.add(sel);
    was = sel.id ? JSON.stringify(pack(sel)) : '';
    panel.hidden = false; wrap.classList.add('labeling'); CM.hint('', false);
    fill(); panel.querySelector('.ml-in').scrollTop = 0; dock(); draw();
    if (isNew) { later(); const i = panel.querySelector('[data-k=t]'); i.focus({ preventScroll: true }); i.select(); }
  }
  function close(drop) {
    if (!sel) return;
    if (drop) clearTimeout(timer); else flush();
    const d = sel;
    sel = null;
    if (!drop && d.t.trim()) { look = {}; LOOK.forEach(k => { look[k] = d[k]; }); look.a = look.b = 0; try { localStorage.setItem('ml:look', JSON.stringify(look)); } catch (e) { /* без памяти */ } }
    if (d.id && !drop) chain = chain.then(() => { if (d !== sel) live.delete(d); draw(); }); else if (!d.t.trim() || drop) live.delete(d);
    panel.hidden = true; wrap.classList.remove('labeling'); if (CM.pz.free) { CM.pz.free = false; CM.pz.apply(true); }
    if (on()) CM.hint(TEXT, true);
    draw();
  }
  const TEXT = 'Нажмите туда, где нужна надпись. Готовую можно двигать и менять.';

  /* ---------- нажатия ---------- */
  function hit(e) {
    const r = world.getBoundingClientRect(), x = ((e.clientX - r.left) / r.width) * W, y = ((e.clientY - r.top) / r.height) * H, pad = (e.pointerType === 'mouse' ? 3 : 10) / CM.pz.z;
    const under = l => {
      const m = MapLabels.box(l, W), q = m.arc, p = into(l, x, y);
      if (!q) return Math.abs(p[0]) < m.w / 2 + pad && Math.abs(p[1]) < m.h / 2 + pad;
      const dy = q.up ? q.cy - p[1] : p[1] - q.cy, rr = Math.hypot(p[0], dy);
      return Math.abs(rr - q.mid) < m.h / 2 + pad && Math.abs(Math.atan2(p[0], dy)) < q.half + pad / q.mid;
    };
    return (sel && under(sel) && sel) || rows().reverse().find(under);
  }
  const at = e => { const r = world.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; };
  CM.grabs.push(() => !!act);
  const fingers = new Set();
  stage.addEventListener('pointerdown', e => {
    if (!on() || (e.pointerType === 'mouse' && e.button) || e.target.closest('.ml-panel, .ml-h, .cm-tools, .cm-zoom, .cm-hint, .cm-pop')) return;
    fingers.add(e.pointerId);
    if (fingers.size > 1) { act = null; return; }
    const l = hit(e);
    if (l) act = { k: 'move', l, from: at(e), x: l.x, y: l.y, moved: false };
  }, true);
  stage.addEventListener('pointermove', e => {
    if (!act || act.k !== 'move') return;
    const p = at(e), r = world.getBoundingClientRect();
    if (!act.moved && Math.hypot((p[0] - act.from[0]) * r.width, (p[1] - act.from[1]) * r.height) < 5) return;
    if (!act.moved) { act.moved = true; if (!sel || sel.id !== act.l.id) pick(act.l); stage.classList.add('dragging'); }
    sel.x = clamp(act.x + p[0] - act.from[0], 0, 1); sel.y = clamp(act.y + p[1] - act.from[1], 0, 1);
    draw();
  });
  const up = e => {
    fingers.delete(e.pointerId);
    if (!act || act.k !== 'move') return;
    const a = act;
    act = null; stage.classList.remove('dragging');
    if (a.moved) { flush(); dock(); } else if (e.type === 'pointerup') pick(a.l);
  };
  stage.addEventListener('pointerup', up); stage.addEventListener('pointercancel', up);
  HAND.forEach(b => {
    b.addEventListener('pointerdown', e => {
      e.stopPropagation();
      if (!sel || (e.pointerType === 'mouse' && e.button)) return;
      b.setPointerCapture(e.pointerId);
      const r = world.getBoundingClientRect(), c = [r.left + sel.x * r.width, r.top + sel.y * r.height];
      act = { k: b.dataset.k, c, x: e.clientX, y: e.clientY, a: sel.a, s: sel.s, b: sel.b };
    });
    b.addEventListener('pointermove', e => {
      if (!act || act.k !== b.dataset.k || !sel) return;
      const [cx, cy] = act.c, ang = (x, y) => (Math.atan2(y - cy, x - cx) * 180) / Math.PI;
      if (act.k === 'turn') {
        let a = act.a + ang(e.clientX, e.clientY) - ang(act.x, act.y);
        a = ((((a + 180) % 360) + 360) % 360) - 180;
        const near = Math.round(a / 15) * 15;
        sel.a = Math.abs(a - near) < 2.5 ? near : Math.round(a);
      } else if (act.k === 'size') sel.s = clamp(+((act.s * Math.hypot(e.clientX - cx, e.clientY - cy)) / Math.max(8, Math.hypot(act.x - cx, act.y - cy))).toFixed(2), 4, 200);
      else {
        const q = rad(-sel.a), dy = Math.sin(q) * (e.clientX - act.x) + Math.cos(q) * (e.clientY - act.y), v = act.b - dy * 0.9;
        sel.b = Math.abs(v) < 6 ? 0 : clamp(Math.round(v), -180, 180);
      }
      fill(); draw();
    });
    const end = () => { if (act && act.k === b.dataset.k) { act = null; flush(); } };
    b.addEventListener('pointerup', end); b.addEventListener('pointercancel', end);
  });
  stage.addEventListener('keydown', e => {
    if (!on() || !sel || e.target.closest('.ml-panel')) return;
    const step = (e.shiftKey ? 10 : 2) / CM.pz.z, d = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
    if (d) { e.preventDefault(); e.stopPropagation(); sel.x = clamp(sel.x + d[0] / W, 0, 1); sel.y = clamp(sel.y + d[1] / H, 0, 1); later(); }
    if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); panel.querySelector('[data-act=del]').click(); }
  }, true);
  let over = false;                                           // Escape сначала закрывает окно «Шрифт», панель — следующим нажатием
  addEventListener('keydown', () => { over = !!document.querySelector('dialog[open]'); }, true);
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && sel && !over) close(); });
  addEventListener('resize', dock);
  CM.moves.push(() => sel && draw());
  addEventListener('pagehide', flush);

  window.CMLabels = {
    rows, undo,
    tap: p => { if (sel) return close(); pick({ ...look, t: 'Надпись', x: p.x, y: p.y, hidden: 0 }, true); },
    mode: () => { if (!on()) close(); else stage.scrollIntoView({ block: 'nearest', behavior: 'instant' }); draw(); },
  };
  CM.draws.push(draw);
  draw();
})();
