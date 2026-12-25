/* Поле, фаза 5 — свет и зрение в браузере (вызывается из static/vtt.js как VTTLight(api), после стен):
   у Мастера — инструмент «Свет» (общий свет поля, источники на поле, предел обзора), блок «Свет и зрение» в инспекторе фишки
   (зажечь готовый источник, чувства), выбор «чьими глазами смотрит телевизор»; у игрока — «Зажечь факел / Погасить» на своей фишке.
   Игрокам источники не приходят: что освещено и что видно, решает сервер (turntables/vtt_vision.py), туман рисует static/vtt-fog.js. */
var ME = document.currentScript;
window.VTTLight = function (api) {
  'use strict';
  var G = window.VTTGeom, S = api.S, root = api.root, stage = api.stage, U = api.urls, ic = api.ic, esc = api.esc, toast = api.toast, over = api.over;
  var GM = api.mode === 'gm', VIEW = api.mode === 'tv' || root.dataset.as === 'tv', EDIT = GM && !VIEW;
  var PRESETS = [['torch', 'Факел (20 + 20 фт.)'], ['candle', 'Свеча (5 + 5 фт.)'], ['lamp', 'Лампа (15 + 30 фт.)'], ['lantern', 'Фонарь с заслонкой (30 + 30 фт.)'], ['shut', 'Фонарь прикрыт (тусклый 5 фт.)'], ['bullseye', 'Фонарь «бычий глаз» (60 + 60 фт., конус)'], ['light', '«Свет» (20 + 20 фт.)'],
    ['flame', '«Сотворение пламени» (10 + 10 фт.)'], ['dancing', '«Пляшущие огоньки» (тусклый 10 фт.)'], ['daylight', '«Дневной свет» (60 + 60 фт.)'], ['eternal', '«Вечный огонь» (20 + 20 фт.)'], ['darkness', '«Тьма» (магическая, 15 фт.)']];
  var radii = JSON.parse((ME && ME.dataset.radii) || '{}');            // радиусы по числам кампании (turntables/vtt_vision.py, light_radii)
  PRESETS.forEach(function (p) { var r = radii[p[0]]; if (r && /\(\d+ \+ \d+/.test(p[1])) p[1] = p[1].replace(/\((\d+) \+ (\d+) фт\./, '(' + r[0] + ' + ' + r[1] + ' фт.'); });
  function post(f) { return api.post(U.light, f); }
  function fog() { return S.fog || {}; }
  function ids(list) { return JSON.stringify(list); }
  function options(cur) { return PRESETS.map(function (p) { return '<option value="' + p[0] + '"' + (p[0] === cur ? ' selected' : '') + '>' + p[1] + '</option>'; }).join(''); }

  function lid(l, btn) { return l.lid ? btn(l.lid === 'open' ? 'shut' : 'lantern', l.lid === 'open' ? 'Прикрыть' : 'Открыть заслонку') : ''; }      // фонарь с заслонкой: 30 + 30 фт. или тусклые 5

  /* ---------- луч: сектор на поле и ручка, за которую его поворачивают ----------
     Луч есть у фонаря «бычий глаз» и у источника со своей формой «Конус» или «Полукруг». Идёт фишка — луч смотрит вперёд сам
     (turntables/vtt_vision.py, light_turn); стоит — ручку тянут вокруг неё: у игрока — на своей фишке, у Мастера — у выбранной фишки
     или у выбранного источника инструмента «Свет». Стрелки на ручке поворачивают на 15°. */
  var NS = 'http://www.w3.org/2000/svg', aimEl = null, aim = null, aimDrag = null, wedge = null;
  function wedgePath(x, y, r, wide, dir) {
    var a = (dir - wide / 2) * Math.PI / 180, b = (dir + wide / 2) * Math.PI / 180;
    return 'M' + x + ' ' + y + 'L' + (x + r * Math.cos(a)) + ' ' + (y + r * Math.sin(a)) + 'A' + r + ' ' + r + ' 0 ' + (wide > 180 ? 1 : 0) + ' 1 ' + (x + r * Math.cos(b)) + ' ' + (y + r * Math.sin(b)) + 'Z';
  }
  function ftpx(ft) { var g = api.grid(); return ft / (g.ft || 5) * (g.type === 'none' ? 70 : g.px); }
  function aimPlace(dir) {
    var a = dir * Math.PI / 180;
    aimEl.style.left = (aim.x + aim.r * Math.cos(a)) + 'px'; aimEl.style.top = (aim.y + aim.r * Math.sin(a)) + 'px';
  }
  function aimLines(dir) {
    if (dir == null) { if (wedge) { wedge.remove(); wedge = null; } return; }
    if (!wedge) { wedge = document.createElementNS(NS, 'g'); wedge.setAttribute('class', 'vtt-lrings'); wedge.innerHTML = '<path class="vlr"></path><path class="vlr dim"></path>'; stage.querySelector('.vtt-lines').appendChild(wedge); }
    wedge.children[0].setAttribute('d', aim.b ? wedgePath(aim.x, aim.y, ftpx(aim.b), aim.cone, dir) : ''); wedge.children[1].setAttribute('d', wedgePath(aim.x, aim.y, ftpx(aim.b + aim.d), aim.cone, dir));
  }
  function aimSend(dir) { var a = aim; a.dir = dir; post(a.kind === 'token' ? {action: 'aim', ids: ids([a.id]), dir: dir} : {action: 'edit', id: a.id, dir: dir}); }
  function aimDraw(o) {              // o — {kind, id, x, y, r, b, d, cone, dir} или null
    if (aimDrag) return;
    aim = o; aimLines(null);
    if (!o) { if (aimEl) aimEl.hidden = true; return; }
    if (!aimEl) {
      aimEl = document.createElement('button'); aimEl.type = 'button'; aimEl.className = 'vlight vaim'; aimEl.innerHTML = ic('u-torch'); aimEl.setAttribute('aria-label', 'Повернуть луч фонаря'); aimEl.dataset.tip = 'Тяните: повернуть луч';
      over.appendChild(aimEl);
      aimEl.addEventListener('pointerdown', function (e) { e.preventDefault(); e.stopPropagation(); try { aimEl.setPointerCapture(e.pointerId); } catch (_) {} aimDrag = {pid: e.pointerId, dir: null}; api.hold = true; });
      aimEl.addEventListener('pointermove', function (e) {
        if (!aimDrag || e.pointerId !== aimDrag.pid) return;
        var p = api.toMap(e.clientX, e.clientY); if (Math.hypot(p.x - aim.x, p.y - aim.y) < 4) return;
        aimDrag.dir = Math.round(Math.atan2(p.y - aim.y, p.x - aim.x) * 180 / Math.PI + 360) % 360; aimPlace(aimDrag.dir); aimLines(aimDrag.dir);
      });
      var end = function (e) {
        if (!aimDrag || e.pointerId !== aimDrag.pid) return;
        var d = aimDrag.dir; aimDrag = null; api.hold = false; aimLines(null);
        if (e.type === 'pointerup' && d != null) aimSend(d); else aimPlace(aim.dir);
      };
      aimEl.addEventListener('pointerup', end); aimEl.addEventListener('pointercancel', end);
      aimEl.addEventListener('keydown', function (e) {
        var k = e.code === 'ArrowRight' || e.code === 'ArrowDown' ? 15 : e.code === 'ArrowLeft' || e.code === 'ArrowUp' ? -15 : 0; if (!k || !aim) return;
        e.preventDefault(); e.stopPropagation(); aimSend((aim.dir + k + 360) % 360); aimPlace(aim.dir);
      });
    }
    aimEl.hidden = false; aimPlace(o.dir);
  }
  function cell() { var g = api.grid(); return g.type === 'none' ? 70 : g.px; }
  function aimSpot(x, y, from, dir, me) {          // ручка встаёт по лучу там, где не закрывает соседнюю фишку: её тоже нужно нажимать
    var px = cell(), a = dir * Math.PI / 180;
    for (var r = from; r < from + 5; r += .25) {
      var cx = x + r * px * Math.cos(a), cy = y + r * px * Math.sin(a);
      if (!Object.keys(S.tokens).some(function (id) { var t = S.tokens[id]; return +id !== me && Math.hypot(t.x - cx, t.y - cy) < ((t.cells || 1) / 2 + .3) * px; })) return r * px;
    }
    return from * px;
  }
  function aimToken(t) { return t && t.light && t.light.cone ? {kind: 'token', id: t.id, x: t.x, y: t.y, r: aimSpot(t.x, t.y, (t.cells || 1) / 2 + .6, t.light.dir || 0, t.id), b: t.light.b, d: t.light.d, cone: t.light.cone, dir: t.light.dir || 0} : null; }

  /* ---------- игрок: свет на своей фишке ---------- */
  if (!GM && !VIEW) {
    var prevCard = api.cardExtra;
    api.cardExtra = function (t) {
      var h = prevCard ? prevCard(t) : '';
      if (!t.mine) return h;
      function b(k, label) { return '<button type="button" class="btn btn-small btn-ghost" data-lt="' + k + '">' + label + '</button>'; }
      return h + '<span class="vc-btns">' + (t.light ? '<span class="chip on">' + ic('u-torch') + ' ' + esc(t.light.name) + '</span>' + lid(t.light, b) + b('off', 'Погасить')
        : b('torch', ic('u-torch') + ' Зажечь факел') + b('lantern', 'Фонарь') + b('bullseye', '«Бычий глаз»')) + '</span>';
    };
    root.addEventListener('click', function (e) {
      var b = e.target.closest('.vtt-card [data-lt]'), t = b && api.mine(); if (!t) return;
      post(b.dataset.lt === 'off' ? {action: 'token', ids: ids([t.id]), off: '1'} : {action: 'token', ids: ids([t.id]), preset: b.dataset.lt});
    });
    var mineAim = function () { aimDraw(aimToken(api.mine())); };
    api.on('state', mineAim); api.on('field', mineAim); mineAim();
    return;
  }
  if (!EDIT) return;

  /* ================= дальше — только Мастер ================= */
  var own = {b: 20, d: 20, cone: 0}, preset = 'torch', sel = null, drag = null, viPreset = 'torch', viOpen = false, lkey = '';
  var box = document.createElement('div'); box.className = 'vtt-lights'; over.appendChild(box);
  var rings = document.createElementNS(NS, 'g'); rings.setAttribute('class', 'vtt-lrings'); stage.querySelector('.vtt-lines').appendChild(rings);
  function on() { return api.tool && api.tool() === 'light'; }
  function lights() { return fog().lights || []; }
  function byId(id) { return lights().filter(function (l) { return l.id === id; })[0] || null; }
  function vision() { return fog().mode === 'vision' || fog().mode === 'both'; }
  function sub() { if (api.redrawSub && !root.querySelector('[data-vtt-sub] :focus')) api.redrawSub(); }
  function ring(l, r, cls) {
    if (r <= 0) return;
    if (l.cone) { var w = document.createElementNS(NS, 'path'); w.setAttribute('d', wedgePath(l.x, l.y, r, l.cone, l.dir)); w.setAttribute('class', cls); rings.appendChild(w); return; }
    var c = document.createElementNS(NS, 'circle'); c.setAttribute('cx', l.x); c.setAttribute('cy', l.y); c.setAttribute('r', r); c.setAttribute('class', cls); rings.appendChild(c); }
  function draw(force) {
    var list = lights(), key = JSON.stringify([list, on(), sel, api.grid().px, api.selected().map(function (id) { var t = S.tokens[id]; return [id, t.x, t.y, t.light]; })]);
    if ((key === lkey && !force) || drag) return; lkey = key;
    var l1 = sel != null && on() ? byId(sel) : null, one = api.selected();
    aimDraw(l1 ? (l1.cone && l1.lit ? {kind: 'light', id: l1.id, x: l1.x, y: l1.y, r: aimSpot(l1.x, l1.y, 1.25, l1.dir, 0), b: l1.b, d: l1.d, cone: l1.cone, dir: l1.dir} : null) : one.length === 1 && !on() ? aimToken(S.tokens[one[0]]) : null);
    box.classList.toggle('on', on());
    box.innerHTML = list.map(function (l) {
      var tip = esc(l.name || 'Свет') + ': ' + (l.dark ? 'магическая тьма ' + l.b + ' фт.' : 'яркий ' + l.b + ' + тусклый ещё ' + l.d + ' фт.') + (l.lit ? '' : ' (погашен)');
      return '<button type="button" class="vlight' + (l.dark ? ' dark' : '') + (l.lit ? '' : ' off') + (sel === l.id ? ' sel' : '') + '" style="left:' + l.x + 'px;top:' + l.y + 'px" data-light="' + l.id + '" aria-label="' + tip + '" data-tip="' + tip + '">' + ic(l.dark ? 'u-moon' : 'u-torch') + '</button>';
    }).join('');
    rings.innerHTML = '';
    list.forEach(function (l) {
      if (!(on() || sel === l.id) || !l.lit) return;
      if (l.dark) { ring(l, ftpx(l.b), 'vlr dark'); return; }
      ring(l, ftpx(l.b), 'vlr bright'); ring(l, ftpx(l.b + l.d), 'vlr dim');
    });
  }

  /* подпанель инструмента «Свет» (цепочка api.subFor: туман → стены → свет) */
  var prevSub = api.subFor, prevTap = api.extTap;
  function seg(items, curv, attr) { return '<div class="seg">' + items.map(function (i) { return '<button type="button" ' + attr + '="' + i[0] + '" aria-pressed="' + (i[0] === curv) + '">' + i[1] + '</button>'; }).join('') + '</div>'; }
  /* свои радиусы и форма: у выбранного источника, у «Своего» и в инспекторе фишки */
  function num(k, label, v, attr) { return '<label class="vtt-sel">' + label + ' <input type="number" min="0" max="1000" step="5" inputmode="numeric" ' + attr + '="' + k + '" value="' + (v || 0) + '"></label>'; }
  function shapeRow(l, attr) {
    return num('b', 'Яркий, фт.', l.b, attr) + num('d', 'Тусклый ещё, фт.', l.d, attr) + '<label class="vtt-sel">Форма <select ' + attr + '="cone">' + [[0, 'Круг'], [53, 'Конус'], [180, 'Полукруг']].map(function (x) { return '<option value="' + x[0] + '"' + (x[0] === (l.cone || 0) ? ' selected' : '') + '>' + x[1] + '</option>'; }).join('') + '</select></label>';
  }
  function source(p) { return p === 'own' ? {b: own.b, d: own.d, cone: own.cone, name: 'Свет'} : {preset: p}; }
  api.subFor = function (tool) {
    if (tool !== 'light') return prevSub ? prevSub(tool) : null;
    var L = fog().light || {ambient: 'bright', now: 'bright', limit: 0}, l = sel != null ? byId(sel) : null;
    var h = '<div class="snd-card"><div class="snd-row">' + seg([['bright', 'Ярко'], ['dim', 'Сумрак'], ['dark', 'Темно'], ['calendar', 'По календарю']], L.ambient, 'data-la') +
      '<label class="vtt-sel">Предел обзора, фт. <input type="number" min="0" max="2000" step="5" inputmode="numeric" data-llimit placeholder="нет" value="' + (L.limit || '') + '"></label></div>';
    if (L.ambient === 'calendar') h += '<p>Сейчас: ' + ({bright: 'ярко', dim: 'сумрак', dark: 'темно'})[L.now] + '.</p>';
    if (l) h += '<div class="snd-row"><b>' + esc(l.name || 'Свет') + '</b>' + (l.dark ? num('b', 'Радиус, фт.', l.b, 'data-lnum') : shapeRow(l, 'data-lnum')) + '</div><div class="snd-row">' +
      '<label class="switch"><input type="checkbox" data-llit' + (l.lit ? ' checked' : '') + '><span class="slider"></span> Горит</label><button type="button" class="btn btn-small btn-ghost" data-l="del">' + ic('u-trash') + ' Убрать</button></div>';
    else h += '<div class="snd-row"><label class="vtt-sel">Источник <select data-lpreset>' + options(preset) + '<option value="own"' + (preset === 'own' ? ' selected' : '') + '>Свой…</option></select></label>' + (preset === 'own' ? shapeRow(own, 'data-lown') : '') + '</div>' +
      '<p>Коснитесь поля, чтобы поставить источник.</p>';
    if (!vision()) h += '<div class="snd-row"><button type="button" class="btn btn-small" data-l="vision">' + ic('u-eye') + ' Включить туман «По зрению»</button></div><p>Свет и тьму игроки видят только при таком тумане.</p>';
    h += '</div>';
    return h;
  };
  api.extTap = function (tool, pt, e, dbl) {
    if (tool !== 'light') return prevTap ? prevTap(tool, pt, e, dbl) : false;
    if (sel != null) { sel = null; draw(); if (api.redrawSub) api.redrawSub(); return true; }
    var g = api.grid(), p = g.type === 'none' || e.shiftKey ? [pt.x, pt.y] : G.cellCenter(g, G.cellOf(g, pt.x, pt.y));
    post(Object.assign({action: 'add', x: p[0], y: p[1]}, source(preset))).then(function (j) { if (j && j.ok) { sel = j.id; draw(true); if (api.redrawSub) api.redrawSub(); } });
    return true;
  };

  /* источник: касание — выбрать, протяжка — передвинуть */
  box.addEventListener('pointerdown', function (e) {
    var b = e.target.closest('[data-light]'); if (!b || !on()) return;
    e.preventDefault(); e.stopPropagation();
    try { b.setPointerCapture(e.pointerId); } catch (_) {}
    drag = {el: b, id: +b.dataset.light, pid: e.pointerId, x: e.clientX, y: e.clientY, moved: false, to: null};
  });
  box.addEventListener('pointermove', function (e) {
    if (!drag || e.pointerId !== drag.pid) return;
    if (!drag.moved && Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y) <= 6) return;
    var pt = api.toMap(e.clientX, e.clientY), g = api.grid();
    drag.to = g.type === 'none' || e.shiftKey ? [pt.x, pt.y] : G.cellCenter(g, G.cellOf(g, pt.x, pt.y));
    drag.moved = true; api.hold = true; drag.el.style.left = drag.to[0] + 'px'; drag.el.style.top = drag.to[1] + 'px';
  });
  function dEnd(e) {
    if (!drag || e.pointerId !== drag.pid) return;
    var d = drag; drag = null; api.hold = false;
    if (!d.moved) { sel = sel === d.id ? null : d.id; draw(true); if (api.redrawSub) api.redrawSub(); return; }
    if (e.type === 'pointerup' && d.to) post({action: 'edit', id: d.id, x: d.to[0], y: d.to[1]}).then(function () { draw(true); }); else draw(true);
  }
  box.addEventListener('pointerup', dEnd); box.addEventListener('pointercancel', dEnd);

  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-la], [data-l]');
    if (b && on()) {
      var d = b.dataset;
      if (d.la) post({action: 'global', ambient: d.la});
      else if (d.l === 'del' && sel != null) { var id = sel; sel = null; post({action: 'del', id: id}); }
      else if (d.l === 'vision') api.post(U.fog, {action: 'mode', mode: 'vision'}).then(function (j) { if (j && j.ok) toast('ok', 'Туман «По зрению» включён: игроки видят то, что видят их герои.'); });
      return;
    }
    b = e.target.closest('[data-vl]'); if (!b) return;               // инспектор: свет выбранной фишки
    var list = api.selected(); if (!list.length) return;
    b.blur();                      // иначе инспектор не перерисуется: он бережёт поле, в котором стоит курсор
    post(Object.assign({action: 'token', ids: ids(list)}, b.dataset.vl === 'off' ? {off: '1'} : source(b.dataset.vl === 'on' ? viPreset : b.dataset.vl)));
  });
  root.addEventListener('change', function (e) {
    var t = e.target, list = api.selected();
    if (t.matches('[data-lpreset]')) { preset = t.value; t.blur(); sub(); return; }
    if (t.matches('[data-lown]')) { own[t.dataset.lown] = Math.max(0, +t.value || 0); return; }
    if (t.matches('[data-lnum]') && byId(sel)) {
      var L1 = byId(sel), n = {b: L1.b, d: L1.d, cone: L1.cone || 0}; n[t.dataset.lnum] = Math.max(0, +t.value || 0);
      if (n.b || n.d) post(Object.assign({action: 'edit', id: sel, name: L1.name, dark: L1.dark ? '1' : '0'}, n)); else sub(); return;
    }
    if (t.matches('[data-llit]') && sel != null) { t.blur(); post({action: 'edit', id: sel, lit: t.checked ? '1' : '0'}); return; }
    if (t.matches('[data-llimit]')) { post({action: 'global', limit: t.value || '0'}); return; }
    if (t.matches('[data-vl-preset]')) { viPreset = t.value; if (document.activeElement) document.activeElement.blur(); if (api.redrawInsp) api.redrawInsp(); return; }
    if (t.matches('[data-tv-vision]')) { api.post(U.tv, {action: 'vision', who: t.value}).then(function (j) { if (j && j.ok) { S.tv = j.tv; toast('info', t.value === 'party' ? 'Телевизор смотрит глазами всего отряда.' : 'Телевизор смотрит глазами одного героя.'); } }); return; }
    if (!list.length) return;
    var f = {action: 'senses', ids: ids(list)};
    if (t.matches('[data-vs]')) f[t.dataset.vs] = t.value || '0';
    else if (t.matches('[data-vs-devil]')) f.devil = t.checked ? '1' : '0';
    else if (t.matches('[data-vs-eyes]')) f.eyes = t.checked ? '1' : '0';
    else return;
    post(f);
  });
  root.addEventListener('toggle', function (e) { if (e.target.matches && e.target.matches('[data-vi-light]')) viOpen = e.target.open; }, true);

  /* инспектор фишки: «Свет и зрение» (вставляет static/vtt-tools.js) */
  api.inspectExtra = function (t) {
    var s = t.sense || {}, lum = {dim: 'Сейчас в сумраке: помеха на Восприятие по зрению.', dark: 'Сейчас во тьме: без тёмного зрения фактически ослеплён.'}[t.lum] || '';
    var num = function (k, label) { return '<label>' + label + ' <input type="number" min="0" max="1000" step="5" inputmode="numeric" data-vs="' + k + '" value="' + (s[k] || '') + '" placeholder="нет"> фт.</label>'; };
    return '<details class="vi-light"' + (viOpen ? ' open' : '') + ' data-vi-light><summary class="vtt-muted">' + ic('u-torch') + ' Свет и зрение' + (function (x) { x = x.filter(Boolean); return x.length ? ' (' + x.join(', ') + ')' : ''; })([t.light ? esc(t.light.name) : '', s.darkvision ? 'тёмное зрение ' + s.darkvision : '']) + '</summary>' +
      (lum ? '<p class="vtt-muted">' + lum + '</p>' : '') +
      (t.light ? '<div class="row"><span class="chip on">' + ic('u-torch') + ' ' + esc(t.light.name) + ' (' + (t.light.dark ? 'тьма ' + t.light.b : t.light.b + ' + ' + t.light.d) + ' фт.)</span>' +
        lid(t.light, function (k, label) { return '<button type="button" class="btn btn-small btn-ghost" data-vl="' + k + '">' + label + '</button>'; }) + '<button type="button" class="btn btn-small btn-ghost" data-vl="off">Погасить</button></div>'
        : '<div class="row"><select data-vl-preset aria-label="Источник света">' + options(viPreset) + '<option value="own"' + (viPreset === 'own' ? ' selected' : '') + '>Свой…</option></select><button type="button" class="btn btn-small" data-vl="on">' + ic('u-torch') + ' Зажечь</button></div>' +
          (viPreset === 'own' ? '<div class="vi-senses vi-own">' + shapeRow(own, 'data-lown') + '</div>' : '')) +
      '<div class="vi-senses">' + num('darkvision', 'Тёмное зрение') + num('blindsight', 'Слепое зрение') + num('truesight', 'Истинное зрение') +
      '<label class="check small"><input type="checkbox" data-vs-devil' + (s.devil ? ' checked' : '') + '> «Дьявольское зрение» (120 фт., и в магической тьме)</label>' +
      (t.kind !== 'pc' ? '<label class="check small"><input type="checkbox" data-vs-eyes' + (t.eyes ? ' checked' : '') + '> Видит за отряд (союзник, фамильяр)</label>' : '') + '</div></details>';
  };
  /* вкладка «ТВ»: чьими глазами смотрит телевизор при тумане «по зрению» */
  api.tvExtra = function () {
    if (!vision()) return '';
    var v = ((S.tv || {}).view || {}).vision || 'party';
    var heroes = Object.keys(S.tokens).map(function (id) { return S.tokens[id]; }).filter(function (t) { return t.kind === 'pc'; });
    return '<label>Чьими глазами смотрит ТВ<select data-tv-vision><option value="party">Весь отряд</option>' + heroes.map(function (t) { return '<option value="' + esc(t.key) + '"' + (v === t.key ? ' selected' : '') + '>Только ' + esc(t.name) + '</option>'; }).join('') + '</select></label>';
  };
  document.addEventListener('keydown', function (e) {
    if (!on() || document.querySelector('dialog[open]') || (e.target.closest && e.target.closest('input, textarea, select'))) return;
    if ((e.code === 'Delete' || e.code === 'Backspace') && sel != null) { var id = sel; sel = null; post({action: 'del', id: id}); e.preventDefault(); e.stopImmediatePropagation(); }
    else if (e.code === 'Escape' && sel != null) { sel = null; draw(true); if (api.redrawSub) api.redrawSub(); e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);

  var fkey = '';
  api.on('state', function () {
    if (sel != null && !byId(sel)) sel = null;
    draw();
    var key = JSON.stringify([fog().light, fog().mode, lights().length, sel]);
    if (key !== fkey) { fkey = key; if (on()) sub(); }
  });
  api.on('field', function () { draw(true); });
  api.on('select', function () { draw(); });
  api.on('tool', function () { sel = null; draw(true); });
  draw(true);
};
