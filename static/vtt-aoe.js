/* Поле, фаза 6 — шаблоны областей в браузере (вызывается из static/vtt.js как VTTAoe(api)):
   сфера, конус, куб, линия, цилиндр. Шаблоны видят все (и телевизор): подсвечены задетые клетки и контур фигуры.
   Режим «Область»: протянуть по полю — точка начала и направление; плашка внизу — форма, размер, цвет, «огибает углы».
   У выбранной области — кто задет (Мастеру — все, игроку — видимые) и действия: Мастер — «Открыть действие»,
   «Оставить зоной», «Принять»; игрок — предлагает («Мастер применяет»). Считает сервер (turntables/vtt_aoe.py);
   предпросмотр при перетаскивании — static/vtt-geom.js (без стен: их знает только сервер). */
window.VTTAoe = function (api) {
  'use strict';
  var G = window.VTTGeom, S = api.S, root = api.root, stage = api.stage, U = api.urls, ic = api.ic, esc = api.esc, toast = api.toast, over = api.over;
  var GM = api.mode === 'gm', TV = api.mode === 'tv', VIEW = TV || root.dataset.as === 'tv', EDIT = GM && !VIEW;
  var NS = 'http://www.w3.org/2000/svg';
  var SHAPE = {sphere: 'Сфера', cone: 'Конус', cube: 'Куб', line: 'Линия', cylinder: 'Цилиндр'};
  var SIZES = {sphere: [5, 10, 15, 20, 30], cylinder: [5, 10, 20, 40], cone: [15, 30, 60], line: [30, 60, 100], cube: [5, 10, 15, 20]};
  var COLOR = {fire: 'огонь', cold: 'холод', acid: 'кислота', lightning: 'молния', poison: 'яд', necrotic: 'некротика', radiant: 'излучение', force: 'сила', thunder: 'звук', psychic: 'психика'};
  var layer = document.createElementNS(NS, 'svg'); layer.setAttribute('class', 'vtt-aoe'); layer.setAttribute('aria-hidden', 'true');
  var tokens = stage.querySelector('.vtt-tokens'); tokens.parentNode.insertBefore(layer, tokens);
  var labels = document.createElement('div'); labels.className = 'vtt-aoelabels'; over.appendChild(labels);
  var bar = document.createElement('div'); bar.className = 'vtt-ui vtt-aoebar'; bar.hidden = true; stage.appendChild(bar);
  var mode = false, draft = {t: 'sphere', size: 20, w: 5, a: 0, color: 'fire', wrap: false, name: ''}, cur = null, pd = null, prev = null, hitsOf = null, hits = [], key = '', moreOpen = false;
  function grid() { return api.grid(); }
  function list() { return S.aoes || []; }
  function byId(id) { return list().filter(function (o) { return o.id === id; })[0] || null; }
  function post(f) { return api.post(U.aoe, f); }
  function on() { return mode && !VIEW; }
  function px(ft) { var g = grid(); return ft / (g.ft || 5) * (g.type === 'none' ? 70 : g.px); }
  function outline(s) {               // контур фигуры в пикселях карты
    var a = (s.a || 0) * Math.PI / 180, dx = Math.cos(a), dy = Math.sin(a), L = px(s.size), el;
    if (s.t === 'sphere' || s.t === 'cylinder') { el = document.createElementNS(NS, 'circle'); el.setAttribute('cx', s.x); el.setAttribute('cy', s.y); el.setAttribute('r', L); return el; }
    var hw = s.t === 'line' ? px(s.w || 5) / 2 : L / 2, ex = s.x + dx * L, ey = s.y + dy * L;
    var pts = s.t === 'cone' ? [[s.x, s.y], [ex - dy * hw, ey + dx * hw], [ex + dy * hw, ey - dx * hw]] : [[s.x - dy * hw, s.y + dx * hw], [ex - dy * hw, ey + dx * hw], [ex + dy * hw, ey - dx * hw], [s.x + dy * hw, s.y - dx * hw]];
    el = document.createElementNS(NS, 'polygon'); el.setAttribute('points', pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ')); return el;
  }
  function cellsPath(cells) {
    var g = grid(), w = g.px, h = g.py || g.px;
    return cells.map(function (c) { return 'M' + (g.ox + c[0] * w) + ' ' + (g.oy + c[1] * h) + 'h' + w + 'v' + h + 'h' + (-w) + 'z'; }).join('');
  }
  function drawOne(o, cls) {
    var gEl = document.createElementNS(NS, 'g'); gEl.setAttribute('class', 'va c-' + (o.color || 'fire') + ' ' + cls);
    if (o.cells && o.cells.length && grid().type === 'square') { var p = document.createElementNS(NS, 'path'); p.setAttribute('d', cellsPath(o.cells)); p.setAttribute('class', 'va-cells'); gEl.appendChild(p); }
    var out = outline(o.s); out.setAttribute('class', 'va-out'); gEl.appendChild(out);
    var dot = document.createElementNS(NS, 'circle'); dot.setAttribute('cx', o.s.x); dot.setAttribute('cy', o.s.y); dot.setAttribute('r', 5); dot.setAttribute('class', 'va-dot'); gEl.appendChild(dot);
    layer.appendChild(gEl);
  }
  function draw(force) {
    var k = JSON.stringify([list(), grid().px, grid().ox, grid().oy, cur, prev, on()]);
    if (k === key && !force) return; key = k;
    layer.setAttribute('viewBox', '0 0 ' + S.field.w + ' ' + S.field.h);
    layer.innerHTML = ''; var h = '';
    list().forEach(function (o) {
      if (prev && prev.id === o.id) return;                     // её сейчас тянут — рисуем предпросмотр
      drawOne(o, (o.proposed ? 'proposed' : '') + (cur === o.id ? ' sel' : '') + (o.zone ? ' zone' : ''));
      var name = (o.name || SHAPE[o.s.t] + ' ' + o.s.size + ' фт.') + (function (x) { x = x.filter(Boolean); return x.length ? ' (' + x.join(', ') + ')' : ''; })([o.proposed ? 'предлагает ' + (o.who || 'игрок') : '', o.zone ? 'зона' : '']);
      h += '<button type="button" class="vaoe-label c-' + (o.color || 'fire') + (cur === o.id ? ' sel' : '') + '" style="left:' + o.s.x + 'px;top:' + o.s.y + 'px" data-aoe="' + o.id + '"' + (VIEW ? ' disabled' : '') + '>' + esc(name) + '</button>';
    });
    if (prev) drawOne(prev, 'prev');
    labels.innerHTML = h;
    root.classList.toggle('vtt-aoe-on', on());
  }
  function glow() {
    Object.keys(api.els).forEach(function (id) { api.els[id].classList.toggle('aoe-hit', cur != null && hitsOf === cur && hits.some(function (x) { return x.id === +id; })); });
  }
  function loadHits() {
    var id = cur; if (id == null) { hits = []; hitsOf = null; glow(); drawBar(); return; }
    post({action: 'targets', id: id}).then(function (j) { if (cur !== id) return; hits = (j && j.ok && j.hits) || []; hitsOf = id; glow(); drawBar(); });
  }
  function select(id) { cur = id; hits = []; hitsOf = null; draw(true); drawBar(); if (id != null) loadHits(); else glow(); }

  /* ---------- плашка ---------- */
  function seg(items, curv, attr) { return '<div class="seg">' + items.map(function (i) { return '<button type="button" ' + attr + '="' + i[0] + '" aria-pressed="' + (String(i[0]) === String(curv)) + '">' + i[1] + '</button>'; }).join('') + '</div>'; }
  function drawBar() {
    var o = cur != null ? byId(cur) : null;
    bar.hidden = !(on() || o);
    if (bar.hidden) { bar.innerHTML = ''; return; }
    if (bar.contains(document.activeElement) && document.activeElement.matches('input, select')) return;         // не сбиваем ввод
    var s = o ? o.s : draft, h = '';
    if (o) {
      var own = EDIT || o.mine;
      h += '<div class="va-head"><b>' + esc(o.name || SHAPE[s.t] + ' ' + s.size + ' фт.') + '</b>' + (function (x) { x = x.filter(Boolean); return x.length ? ' (' + x.join(', ') + ')' : ''; })([o.proposed ? 'предлагает ' + esc(o.who || 'игрок') : '', o.zone ? 'зона' : '']) +
        '<button type="button" class="icon-btn" data-ab="none" aria-label="Снять выбор">×</button></div>';
      h += '<p class="va-hits">' + (hitsOf !== o.id ? 'Считаю, кто задет…' : hits.length ? 'Задеты: ' + hits.map(function (x) {
        return '<span class="' + (x.ally ? 'ally' : '') + (x.hidden ? ' hid' : '') + '">' + esc(x.name) + (x.self ? ' (сам)' : x.ally ? ' (союзник!)' : '') + (x.cover ? ' · укрытие ' + x.cover.name + (x.cover.ac ? ' (+' + x.cover.ac + ' к спасброску ЛОВ)' : '') : '') + (x.hidden ? ' · спрятан' : '') + '</span>'; }).join(', ') : 'Никто не задет.') + '</p>';
      h += '<div class="row">';
      if (EDIT) {
        h += '<button type="button" class="btn btn-small" data-ab="apply">' + ic('u-action') + ' Открыть действие</button>' +
          (o.proposed ? '<button type="button" class="btn btn-small" data-ab="accept">Принять</button>' : '') +
          '<button type="button" class="btn btn-small btn-ghost" data-ab="zone" aria-pressed="' + !!o.zone + '">' + (o.zone ? 'Зона ✓' : 'Оставить зоной') + '</button>';
      } else if (o.mine) h += '<span class="chip on">Мастер применяет</span>';
      if (own) h += '<button type="button" class="btn btn-small btn-ghost" data-ab="del">' + ic('u-trash') + ' Убрать</button>';
      h += '</div>';
      if (EDIT && o.zone) h += '<label class="va-zone">Что происходит в зоне (подсказка вам, когда фишка войдёт) <input data-ab-ztext maxlength="200" value="' + esc(o.zone.text || '') + '" placeholder="4к4 рубящего при входе и в начале хода"></label>';
      if (own && on()) h += '<details class="va-more"' + (moreOpen ? ' open' : '') + '><summary class="vtt-muted">Форма, размер, цвет (или протяните по полю заново)</summary>';
    } else {
      h += '<div class="va-head"><b>' + ic('u-aoe') + ' Область</b><button type="button" class="icon-btn" data-ab="off" aria-label="Выйти из режима «Область»">×</button></div>';
    }
    if (on() && (!o || EDIT || o.mine)) {
      h += seg(Object.keys(SHAPE).map(function (k) { return [k, SHAPE[k]]; }), s.t, 'data-ab-t') +
        '<div class="row">' + seg(SIZES[s.t].map(function (v) { return [v, v]; }), s.size, 'data-ab-size') + '<label class="vtt-sel">фт. <input type="number" min="5" max="500" step="5" inputmode="numeric" data-ab-sizein value="' + s.size + '"></label>' +
        (s.t === 'line' ? seg([[5, 'ширина 5'], [10, '10']], s.w || 5, 'data-ab-w') : '') + '</div>' +
        '<div class="row"><label class="vtt-sel">Цвет <select data-ab-color>' + Object.keys(COLOR).map(function (k) { return '<option value="' + k + '"' + (k === ((o && o.color) || draft.color) ? ' selected' : '') + '>' + COLOR[k] + '</option>'; }).join('') + '</select></label>' +
        '<label class="switch"><input type="checkbox" data-ab-wrap' + ((o ? o.wrap : draft.wrap) ? ' checked' : '') + '><span class="slider"></span> Огибает углы</label>' +
        '<label class="vtt-sel">Название <input data-ab-name maxlength="40" value="' + esc((o && o.name) || draft.name) + '" placeholder="Огненный шар"></label></div>';
      if (o) h += '</details>';
      if (!o) h += '<p class="vtt-muted">Протяните по полю от точки начала в нужную сторону. ' + (EDIT ? 'Чтобы «Открыть действие» знало заклинателя, сначала выделите его фишку.' : 'Область увидят все; применяет её Мастер.') + '</p>';
    }
    bar.innerHTML = h;
  }
  function setMode(v) {
    mode = v; if (!v) { prev = null; pd = null; }
    root.querySelectorAll('[data-vtt-act=aoe]').forEach(function (b) { b.setAttribute('aria-pressed', v ? 'true' : 'false'); });
    draw(true); drawBar();
  }
  function shapeFields(s) { return {t: s.t, x: s.x, y: s.y, size: s.size, w: s.w || 5, a: s.a || 0}; }
  function change(patch) {            // правка формы: у выбранной своей области — сразу на сервер, иначе — в заготовку
    var o = cur != null ? byId(cur) : null;
    if (o && (EDIT || o.mine)) { var f = shapeFields(Object.assign({}, o.s, patch.s || {})); f.action = 'edit'; f.id = o.id; ['color', 'wrap', 'name'].forEach(function (k) { if (patch[k] != null) f[k] = patch[k]; }); post(f).then(function () { loadHits(); }); return; }
    Object.assign(draft, patch.s || {}); ['color', 'name'].forEach(function (k) { if (patch[k] != null) draft[k] = patch[k]; }); if (patch.wrap != null) draft.wrap = patch.wrap === '1';
    if (SIZES[draft.t].indexOf(draft.size) < 0 && patch.s && patch.s.t) draft.size = SIZES[draft.t][Math.min(1, SIZES[draft.t].length - 1)];
    drawBar();
  }
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-aoe], [data-ab], [data-ab-t], [data-ab-size], [data-ab-w], [data-vtt-act=aoe]'); if (!b || VIEW) return;
    var d = b.dataset, o = cur != null ? byId(cur) : null;
    if (d.vttAct) { setMode(!mode); if (mode && api.rulerOn && api.rulerOn()) api.setRuler(false); return; }
    if (d.aoe) { select(cur === +d.aoe ? null : +d.aoe); return; }
    if (d.abT) { change({s: {t: d.abT}}); return; }
    if (d.abSize) { change({s: {size: +d.abSize}}); return; }
    if (d.abW) { change({s: {w: +d.abW}}); return; }
    var k = d.ab;
    if (k === 'off') { setMode(false); if (EDIT && api.setTool) api.setTool('select'); }
    else if (k === 'none') select(null);
    else if (!o) return;
    else if (k === 'del') { var id = o.id; select(null); post({action: 'del', id: id}); }
    else if (k === 'accept') post({action: 'edit', id: o.id, accept: '1'}).then(function () { drawBar(); });
    else if (k === 'zone') post({action: 'edit', id: o.id, zone: o.zone ? '0' : '1'}).then(function () { drawBar(); });
    else if (k === 'apply') {
      var selTok = api.selected().length === 1 ? S.tokens[api.selected()[0]] : null;
      post({action: 'apply', id: o.id, actor: selTok && selTok.actor ? selTok.actor : ''}).then(function (j) { if (j && j.ok) location.href = j.url; });
    }
  });
  bar.addEventListener('toggle', function (e) { if (e.target.matches && e.target.matches('.va-more')) moreOpen = e.target.open; }, true);
  bar.addEventListener('change', function (e) {
    var t = e.target, o = cur != null ? byId(cur) : null;
    if (t.matches('[data-ab-sizein]')) change({s: {size: Math.max(5, Math.min(500, Math.round((+t.value || 5) / 5) * 5))}});
    else if (t.matches('[data-ab-color]')) change({color: t.value});
    else if (t.matches('[data-ab-wrap]')) change({wrap: t.checked ? '1' : '0'});
    else if (t.matches('[data-ab-name]')) change({name: t.value});
    else if (t.matches('[data-ab-ztext]') && o) post({action: 'edit', id: o.id, zone: '1', text: t.value});
  });

  /* ---------- постановка протяжкой ---------- */
  function origin(e) {                // точка начала: к половинкам клеток (пересечения, середины сторон, центры); Shift — свободно
    var p = api.toMap(e.clientX, e.clientY), g = grid();
    if (e.shiftKey || g.type !== 'square') return [Math.round(p.x), Math.round(p.y)];
    var hx = g.px / 2, hy = (g.py || g.px) / 2;
    return [g.ox + Math.round((p.x - g.ox) / hx) * hx, g.oy + Math.round((p.y - g.oy) / hy) * hy];
  }
  function preview(e) {
    var p = api.toMap(e.clientX, e.clientY), s = pd.s, round = s.t === 'sphere' || s.t === 'cylinder';
    if (round) { var c = origin(e); s.x = c[0]; s.y = c[1]; }
    else if (Math.hypot(p.x - s.x, p.y - s.y) > 6) { var a = Math.atan2(p.y - s.y, p.x - s.x) * 180 / Math.PI; s.a = ((e.shiftKey ? Math.round(a) : Math.round(a / 45) * 45) + 360) % 360; }
    var g = grid(), o = cur != null ? byId(cur) : null;
    prev = {id: pd.id, s: s, color: (o && o.color) || draft.color, cells: g.type === 'square' ? G.aoeCells(g, s, (S.field.rules || {}).aoe || 'half') : []};
    draw(true);
  }
  stage.addEventListener('pointerdown', function (e) {
    if (!on() || e.button > 0 || e.target.closest('.vtt-ui, .vtt-over button, .vt')) return;
    if (pd) { pd.two = true; prev = null; draw(true); return; }          // второй палец — масштаб
    var o = cur != null ? byId(cur) : null, mineSel = o && (EDIT || o.mine), base = mineSel ? o.s : draft, c = origin(e);
    pd = {pid: e.pointerId, id: mineSel ? o.id : null, s: {t: base.t, size: base.size, w: base.w || 5, a: base.a || 0, x: c[0], y: c[1]}};
    preview(e);
  });
  stage.addEventListener('pointermove', function (e) { if (pd && pd.pid === e.pointerId && !pd.two) preview(e); });
  function pEnd(e) {
    if (!pd || pd.pid !== e.pointerId) return;
    var d = pd; pd = null;
    if (d.two || e.type !== 'pointerup') { prev = null; draw(true); return; }
    var f = shapeFields(d.s), sel = api.selected && api.selected().length === 1 ? S.tokens[api.selected()[0]] : null;
    if (d.id) { f.action = 'edit'; f.id = d.id; }
    else { f.action = 'add'; f.color = draft.color; f.wrap = draft.wrap ? '1' : '0'; f.name = draft.name; if (EDIT && sel && sel.actor) f.actor = sel.actor; }
    post(f).then(function (j) {
      prev = null;
      if (j && j.ok) { if (j.id) cur = j.id; draw(true); loadHits(); if (!EDIT && j.id) toast('info', 'Область предложена, её видят все. Применяет Мастер.'); }
      else draw(true);
    });
  }
  stage.addEventListener('pointerup', pEnd); stage.addEventListener('pointercancel', pEnd);
  if (!VIEW) {
    var prevPan = api.canPan, prevLong = api.noLongPress;
    api.canPan = function (e) { return !on() && (!prevPan || prevPan(e)); };
    api.noLongPress = function () { return on() || (prevLong ? prevLong() : false); };
  }
  if (EDIT) api.on('tool', function (t) { if ((t === 'aoe') !== mode) setMode(t === 'aoe'); });
  document.addEventListener('keydown', function (e) { if (on() && e.code === 'Escape' && !document.querySelector('dialog[open]') && cur != null) { select(null); e.preventDefault(); e.stopImmediatePropagation(); } }, true);
  var lkey = '';
  api.on('state', function () {
    if (cur != null && !byId(cur)) { cur = null; hits = []; hitsOf = null; glow(); }
    draw();
    var k = JSON.stringify([list(), Object.keys(S.tokens).map(function (i) { return [i, S.tokens[i].x, S.tokens[i].y]; })]);
    if (k !== lkey) { lkey = k; if (cur != null) loadHits(); else drawBar(); }
  });
  api.on('field', function () { draw(true); });
  draw(true); drawBar();
};
