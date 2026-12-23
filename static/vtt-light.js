/* Поле, фаза 5 — свет и зрение в браузере (вызывается из static/vtt.js как VTTLight(api), после стен):
   у Мастера — инструмент «Свет» (общий свет поля, источники на поле, предел обзора), блок «Свет и зрение» в инспекторе фишки
   (зажечь готовый источник, чувства), выбор «чьими глазами смотрит телевизор»; у игрока — «Зажечь факел / Погасить» на своей фишке.
   Игрокам источники не приходят: что освещено и что видно, решает сервер (turntables/vtt_vision.py), туман рисует static/vtt-fog.js. */
var ME = document.currentScript;
window.VTTLight = function (api) {
  'use strict';
  var G = window.VTTGeom, S = api.S, root = api.root, stage = api.stage, U = api.urls, ic = api.ic, esc = api.esc, toast = api.toast, over = api.over;
  var GM = api.mode === 'gm', VIEW = api.mode === 'tv' || root.dataset.as === 'tv', EDIT = GM && !VIEW;
  var PRESETS = [['torch', 'Факел (20 + 20 фт.)'], ['candle', 'Свеча (5 + 5 фт.)'], ['lamp', 'Лампа (15 + 30 фт.)'], ['lantern', 'Фонарь (30 + 30 фт.)'], ['light', '«Свет» (20 + 20 фт.)'],
    ['flame', '«Сотворение пламени» (10 + 10 фт.)'], ['dancing', '«Пляшущие огоньки» (тусклый 10 фт.)'], ['daylight', '«Дневной свет» (60 + 60 фт.)'], ['eternal', '«Вечный огонь» (20 + 20 фт.)'], ['darkness', '«Тьма» (магическая, 15 фт.)']];
  var radii = JSON.parse((ME && ME.dataset.radii) || '{}');            // радиусы по числам кампании (turntables/vtt_vision.py, light_radii)
  PRESETS.forEach(function (p) { var r = radii[p[0]]; if (r && /\(\d+ \+ \d+/.test(p[1])) p[1] = p[1].replace(/\(.*\)/, '(' + r[0] + ' + ' + r[1] + ' фт.)'); });
  function post(f) { return api.post(U.light, f); }
  function fog() { return S.fog || {}; }
  function ids(list) { return JSON.stringify(list); }
  function options(cur) { return PRESETS.map(function (p) { return '<option value="' + p[0] + '"' + (p[0] === cur ? ' selected' : '') + '>' + p[1] + '</option>'; }).join(''); }

  /* ---------- игрок: свет на своей фишке ---------- */
  if (!GM && !VIEW) {
    var prevCard = api.cardExtra;
    api.cardExtra = function (t) {
      var h = prevCard ? prevCard(t) : '';
      if (!t.mine) return h;
      return h + '<span class="vc-btns">' + (t.light ? '<span class="chip on">' + ic('u-torch') + ' ' + esc(t.light.name) + '</span><button type="button" class="btn btn-small btn-ghost" data-lt="off">Погасить</button>'
        : '<button type="button" class="btn btn-small btn-ghost" data-lt="torch">' + ic('u-torch') + ' Зажечь факел</button><button type="button" class="btn btn-small btn-ghost" data-lt="lantern">Фонарь</button>') + '</span>';
    };
    root.addEventListener('click', function (e) {
      var b = e.target.closest('.vtt-card [data-lt]'), t = b && api.mine(); if (!t) return;
      post(b.dataset.lt === 'off' ? {action: 'token', ids: ids([t.id]), off: '1'} : {action: 'token', ids: ids([t.id]), preset: b.dataset.lt});
    });
    return;
  }
  if (!EDIT) return;

  /* ================= дальше — только Мастер ================= */
  var NS = 'http://www.w3.org/2000/svg', preset = 'torch', sel = null, drag = null, viPreset = 'torch', viOpen = false, lkey = '';
  var box = document.createElement('div'); box.className = 'vtt-lights'; over.appendChild(box);
  var rings = document.createElementNS(NS, 'g'); rings.setAttribute('class', 'vtt-lrings'); stage.querySelector('.vtt-lines').appendChild(rings);
  function on() { return api.tool && api.tool() === 'light'; }
  function lights() { return fog().lights || []; }
  function byId(id) { return lights().filter(function (l) { return l.id === id; })[0] || null; }
  function ftpx(ft) { var g = api.grid(); return ft / (g.ft || 5) * (g.type === 'none' ? 70 : g.px); }
  function vision() { return fog().mode === 'vision' || fog().mode === 'both'; }
  function sub() { if (api.redrawSub && !root.querySelector('[data-vtt-sub] :focus')) api.redrawSub(); }
  function ring(l, r, cls) { if (r <= 0) return; var c = document.createElementNS(NS, 'circle'); c.setAttribute('cx', l.x); c.setAttribute('cy', l.y); c.setAttribute('r', r); c.setAttribute('class', cls); rings.appendChild(c); }
  function draw(force) {
    var list = lights(), key = JSON.stringify([list, on(), sel, api.grid().px]);
    if ((key === lkey && !force) || drag) return; lkey = key;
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
  function note(t) { return '<span class="btn btn-small btn-ghost" style="cursor: default">' + t + '</span>'; }
  api.subFor = function (tool) {
    if (tool !== 'light') return prevSub ? prevSub(tool) : null;
    var L = fog().light || {ambient: 'bright', now: 'bright', limit: 0}, l = sel != null ? byId(sel) : null;
    var h = seg([['bright', 'Ярко'], ['dim', 'Сумрак'], ['dark', 'Темно'], ['calendar', 'По календарю']], L.ambient, 'data-la');
    if (L.ambient === 'calendar') h += note('сейчас: ' + ({bright: 'ярко', dim: 'сумрак', dark: 'темно'})[L.now]);
    if (l) h += note(esc(l.name || 'Свет') + (l.dark ? ' (' + l.b + ' фт.)' : ' (' + l.b + ' + ' + l.d + ' фт.)')) + '<button type="button" class="btn btn-small" data-l="toggle">' + (l.lit ? 'Погасить' : 'Зажечь') + '</button>' +
      '<button type="button" class="btn btn-small btn-ghost" data-l="del">' + ic('u-trash') + ' Убрать</button>';
    else h += '<label class="vtt-sel">Источник <select data-lpreset>' + options(preset) + '</select></label>' + note('Коснитесь поля, чтобы поставить источник; его можно перетащить');
    h += '<label class="vtt-sel">Предел обзора, фт. <input type="number" min="0" max="2000" step="5" inputmode="numeric" data-llimit placeholder="нет" value="' + (L.limit || '') + '"></label>';
    if (!vision()) h += '<button type="button" class="btn btn-small" data-l="vision">' + ic('u-eye') + ' Включить туман «По зрению»</button>' + note('Свет и тьму игроки видят только при тумане «По зрению»');
    return h;
  };
  api.extTap = function (tool, pt, e, dbl) {
    if (tool !== 'light') return prevTap ? prevTap(tool, pt, e, dbl) : false;
    if (sel != null) { sel = null; draw(); if (api.redrawSub) api.redrawSub(); return true; }
    var g = api.grid(), p = g.type === 'none' || e.shiftKey ? [pt.x, pt.y] : G.cellCenter(g, G.cellOf(g, pt.x, pt.y));
    post({action: 'add', x: p[0], y: p[1], preset: preset}).then(function (j) { if (j && j.ok) { sel = j.id; draw(true); if (api.redrawSub) api.redrawSub(); } });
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
      else if (d.l === 'toggle' && byId(sel)) post({action: 'edit', id: sel, lit: byId(sel).lit ? '0' : '1'});
      else if (d.l === 'del' && sel != null) { var id = sel; sel = null; post({action: 'del', id: id}); }
      else if (d.l === 'vision') api.post(U.fog, {action: 'mode', mode: 'vision'}).then(function (j) { if (j && j.ok) toast('ok', 'Туман «По зрению» включён: игроки видят то, что видят их герои.'); });
      return;
    }
    b = e.target.closest('[data-vl]'); if (!b) return;               // инспектор: свет выбранной фишки
    var list = api.selected(); if (!list.length) return;
    b.blur();                      // иначе инспектор не перерисуется: он бережёт поле, в котором стоит курсор
    post(b.dataset.vl === 'off' ? {action: 'token', ids: ids(list), off: '1'} : {action: 'token', ids: ids(list), preset: viPreset});
  });
  root.addEventListener('change', function (e) {
    var t = e.target, list = api.selected();
    if (t.matches('[data-lpreset]')) { preset = t.value; return; }
    if (t.matches('[data-llimit]')) { post({action: 'global', limit: t.value || '0'}); return; }
    if (t.matches('[data-vl-preset]')) { viPreset = t.value; return; }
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
      (t.light ? '<div class="row"><span class="chip on">' + ic('u-torch') + ' ' + esc(t.light.name) + ' (' + (t.light.dark ? 'тьма ' + t.light.b : t.light.b + ' + ' + t.light.d) + ' фт.)</span><button type="button" class="btn btn-small btn-ghost" data-vl="off">Погасить</button></div>'
        : '<div class="row"><select data-vl-preset aria-label="Источник света">' + options(viPreset) + '</select><button type="button" class="btn btn-small" data-vl="on">' + ic('u-torch') + ' Зажечь</button></div>') +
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
  api.on('tool', function () { sel = null; draw(true); });
  draw(true);
};
