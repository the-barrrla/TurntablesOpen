/* Поле, фаза 2 — измерение и движение в браузере (для Мастера, игрока и ТВ; вызывается из static/vtt.js как VTTPlay(api)):
   слой труднопроходимой местности, путь и его стоимость при перетаскивании, ход игрока своей фишкой, линейки (общие, «только мне»,
   закреплённые), «призраки» заявок на ход, кольца дальности, движение в карточке своей фишки, плашка паузы.
   Расчёты — static/vtt-geom.js (та же геометрия, что на сервере); решает сервер (turntables/vtt_play.py). */
window.VTTPlay = function (api) {
  'use strict';
  var G = window.VTTGeom, S = api.S, root = api.root, stage = api.stage, pz = api.pz, U = api.urls, esc = api.esc, ic = api.ic, toast = api.toast;
  var GM = api.mode === 'gm', TV = api.mode === 'tv', AS_TV = root.dataset.as === 'tv', VIEW = TV || AS_TV;
  var terr = stage.querySelector('.vtt-terrain'), lines = stage.querySelector('.vtt-lines'), over = api.over;
  var NS = 'http://www.w3.org/2000/svg';
  function grid() { return api.grid(); }
  function rules() { return S.field.rules || {diag: '555', dd: 'x2', moves: 'self', ruler_gm: false, ruler_pl: true}; }
  function svg(tag, attrs, parent) { var el = document.createElementNS(NS, tag); Object.keys(attrs || {}).forEach(function (k) { el.setAttribute(k, attrs[k]); }); if (parent) parent.appendChild(el); return el; }
  function fitSvg() { [terr, lines].forEach(function (s) { s.setAttribute('viewBox', '0 0 ' + S.field.w + ' ' + S.field.h); }); }
  function cellPoly(g, c) {            // контур клетки — для закраски местности
    var p = G.cellCenter(g, c);
    if (!G.isHex(g)) { var w = g.px / 2, h = (g.py || g.px) / 2; return [[p[0] - w, p[1] - h], [p[0] + w, p[1] - h], [p[0] + w, p[1] + h], [p[0] - w, p[1] + h]]; }
    var s = g.px / Math.sqrt(3), out = [];
    for (var i = 0; i < 6; i++) { var a = Math.PI / 180 * (60 * i + (g.type === 'hex_pointy' ? 30 : 0)); out.push([p[0] + s * Math.cos(a), p[1] + s * Math.sin(a)]); }
    return out;
  }

  /* ---------- местность: труднопроходимая, вода, лёд, обрыв, переход, стартовая зона ---------- */
  var terrKey = '';
  function zones() { var t = S.terrain || {}; return t.zones || (t.cells && t.cells.length ? {difficult: {cells: t.cells, vis: t.vis || 'all'}} : {}); }
  api.zoneCells = function (k) { return (zones()[k] || {}).cells || []; };
  function drawTerrain() {
    var z = zones(), g = grid(), key = JSON.stringify([z, g.px, g.ox, g.oy, g.type]);
    if (key === terrKey) return; terrKey = key;
    terr.innerHTML = '<defs><pattern id="vtt-hatch" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="10" height="10" class="th-bg"/><rect width="4" height="10" class="th-line"/></pattern></defs>';
    Object.keys(z).forEach(function (k) {
      var box = svg('g', {'class': 'tz tz-' + k + (z[k].vis === 'gm' ? ' gm-only' : '')}, terr);
      (z[k].cells || []).forEach(function (c) {
        var at = {points: cellPoly(g, c).map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ')};
        if (k === 'difficult') at.fill = 'url(#vtt-hatch)';
        svg('polygon', at, box);
      });
    });
  }
  api.terrainHas = function (c, k) { return api.zoneCells(k || 'difficult').some(function (x) { return x[0] === c[0] && x[1] === c[1]; }); };

  /* ---------- путь и стоимость ---------- */
  api.level = function (o) { return o.air === 'fly' || o.air === 'burrow' ? o.air : ''; };      // над землёй и под ней стоящие не мешают
  api.slowZones = function (t) {       // клетки местности, что стоят вдвое, для того, кто идёт: труднопроходимая, вода, лёд; летящему — ни одной
    var m = (t && t.mv) || {}, set = {};
    if (m.over) return set;
    (m.easy ? [] : ['difficult', 'ice'].concat(m.mode === 'swim' ? [] : ['water'])).concat(m.swim ? [] : ['deep']).forEach(function (k) { api.zoneCells(k).forEach(function (c) { set[G.key(c)] = 1; }); });
    return set;
  };
  api.spaces = function (t) {          // пространства других существ на той же высоте
    var g = grid(), set = {}, lift = t.mv && t.mv.over ? t.mv.mode : '';
    Object.keys(S.tokens).forEach(function (id) {
      var o = S.tokens[id]; if (+id === t.id || o.id === t.rider || o.id === t.on || (t.clings || []).indexOf(o.id) >= 0 || (o.live && o.live.dead) || api.level(o) !== lift || G.rise(g, t.elev, t.size, o.elev, o.size)) return;
      G.spaceCells(g, o.x, o.y, o.size).forEach(function (c) { set[G.key(c)] = 1; });
    });
    return set;
  };
  api.pathInfo = function (t, pts, free) {
    var g = grid(), mv = t.mv || {}, cells = g.type === 'none' ? [] : G.pathCells(g, pts);
    var hard = api.slowZones(t), near = mv.easy ? {} : api.spaces(t), wall = null;
    Object.keys(near).forEach(function (k) { hard[k] = 1; });
    if (api.wallSegs && cells.length > 1) {             // стены знает только Мастер: игроку путь «сквозь стену» остановит сервер
      var offs = G.spaceOffs(g, pts[0][0], pts[0][1], t.size), lows = api.lowSegs();
      wall = G.pathWall(g, cells, api.wallSegs(), offs);
      if (lows.length && !mv.over && !mv.easy) for (var i = 1; i < cells.length; i++) if (G.stepWall(g, cells[i - 1], cells[i], lows, offs) >= 0) hard[G.key(cells[i])] = 1;
    }
    var cost = G.pathCost(g, cells, {diag: rules().diag, dd: rules().dd, used_diag: mv.diag || 0, difficult: hard, extra: mv.extra || 0});
    var counting = !!(mv.fight && mv.turn) && !free;
    return {cells: cells, ft: cost.ft, counting: counting, left: counting ? mv.left - cost.ft : null, has: mv.left, wall: !!wall && !free};
  };
  api.exits = function (t, cells, free) {          // из чьей досягаемости выходит путь: [{o: фишка врага, at: последняя клетка, где достают}]
    var g = grid(), mv = t.mv || {}, out = [];
    var side = t.side === 'neutral' && t.rider && S.tokens[t.rider] ? S.tokens[t.rider].side : t.side;          // лошадь под героем для врагов — враг
    if (free || !mv.fight || !mv.turn || mv.dis || rules().aoo === 'off' || side === 'neutral' || cells.length < 2) return out;
    var base = G.spaceCells(g, t.x, t.y, t.size), c0 = cells[0];
    Object.keys(S.tokens).forEach(function (id) {
      var o = S.tokens[id];
      if (+id === t.id || o.side === side || o.side === 'neutral' || o.kind === 'obj' || (o.live && (o.live.dead || o.live.down))) return;
      var sp = G.spaceCells(g, o.x, o.y, o.size), was = null, up = G.rise(g, t.elev, t.size, o.elev, o.size);
      for (var i = 0; i < cells.length; i++) {
        var d = G.feet(g, G.gap(g, base.map(function (b) { return [b[0] + cells[i][0] - c0[0], b[1] + cells[i][1] - c0[1]]; }), sp, '555', up));
        if (was !== null && was <= (o.reach || 5) && d > (o.reach || 5)) { out.push({o: o, at: cells[i - 1]}); return; }
        was = d;
      }
    });
    return out;
  };
  var pathEl = null, pathLabel = null, exitEls = [];
  api.pathShow = function (t, pts, free) {
    var g = grid(), info = api.pathInfo(t, pts, free), end = pts[pts.length - 1];
    if (!pathEl) { pathEl = svg('polyline', {'class': 'vtt-path'}, lines); pathLabel = document.createElement('div'); pathLabel.className = 'vtt-pathlabel'; over.appendChild(pathLabel); }
    pathEl.setAttribute('points', info.cells.map(function (c) { var p = G.cellCenter(g, c); return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '));
    var bad = info.counting && info.left < 0;
    pathEl.classList.toggle('over', bad || info.wall); pathLabel.classList.toggle('over', bad || info.wall);
    pathLabel.style.left = end[0] + 'px'; pathLabel.style.top = (end[1] - (t.cells || 1) * g.px / 2) + 'px';
    pathLabel.textContent = g.type === 'none' ? '' : !info.counting ? info.ft + ' фт.' + (free ? ' (без счёта)' : '') : bad ? 'нужно ' + info.ft + ', есть ' + info.has : info.ft + ' фт. (осталось ' + info.left + ')';
    if (info.wall && pathLabel.textContent) pathLabel.textContent += ', сквозь стену';
    if (pathLabel.textContent && t.mv && t.mv.mode !== 'walk') pathLabel.insertAdjacentHTML('afterbegin', ic(way(t.mv).icon) + ' ');
    pathLabel.hidden = !pathLabel.textContent;
    var ex = api.exits(t, info.cells, free), seen = {};
    exitEls.forEach(function (e) { e.remove(); }); exitEls = [];
    ex.forEach(function (x) {
      var k = G.key(x.at), p = G.cellCenter(g, x.at), e = document.createElement('i'); if (seen[k]) return;
      seen[k] = 1; e.className = 'vtt-exit'; e.textContent = '⚠'; e.style.left = p[0] + 'px'; e.style.top = p[1] + 'px'; over.appendChild(e); exitEls.push(e);
    });
    if (ex.length) pathLabel.insertAdjacentHTML('beforeend', '<br>⚠ ударить вслед может: ' + ex.map(function (x) { return esc(x.o.name); }).join(', '));
    return info;
  };
  api.pathHide = function () { if (pathEl) { pathEl.remove(); pathLabel.remove(); pathEl = pathLabel = null; } exitEls.forEach(function (e) { e.remove(); }); exitEls = []; };

  /* ---------- игрок тянет свою фишку ---------- */
  var pd = null;
  function inField(p) { return {x: Math.max(0, Math.min(S.field.w - .01, p.x)), y: Math.max(0, Math.min(S.field.h - .01, p.y))}; }
  if (!GM && !VIEW) {
    api.layer.addEventListener('pointerdown', function (e) {
      var el = e.target.closest('.vt'), t = el && S.tokens[el.dataset.id], tap = t && t.id;
      if (!t || !(t.mine || t.own) || rulerOn || e.button > 0) return;
      e.stopPropagation();
      try { el.setPointerCapture(e.pointerId); } catch (_) {}
      if (api.lead && api.lead(t) !== t) { t = api.lead(t); el = api.els[t.id]; }          // верхом: идёт скакун
      pd = {id: t.id, tap: tap, el: el, x: e.clientX, y: e.clientY, pid: e.pointerId, moved: false, pts: [[t.x, t.y]], ox: t.x, oy: t.y};
    });
    api.layer.addEventListener('pointermove', function (e) {
      if (!pd || e.pointerId !== pd.pid) return;
      var t = S.tokens[pd.id]; if (!t) { pd = null; return; }
      if (!pd.moved) {
        if (Math.abs(e.clientX - pd.x) + Math.abs(e.clientY - pd.y) <= 6) return;
        var why = api.offline() ? 'Нет связи, фишка не двигается.' : S.field.pause ? 'Мастер поставил паузу. Фишки пока не двигаются.' : rules().moves === 'gm' ? 'Фишки двигает Мастер. Скажите ему, куда идёте.' :
          (t.live && (t.live.down || t.live.dead)) ? (t.own ? 'Существо повержено, фишка не двигается.' : 'Герой без сознания, фишка не двигается.') : '';
        if (why) { toast('info', why); pd = null; return; }
        pd.moved = true; if (window.FX && FX.ui) FX.ui('ui-pickup'); pd.el.classList.add('dragging'); api.hold = true; api.closeCard();
      }
      var p = inField(api.toMap(e.clientX, e.clientY)), g = grid(), s = G.snap(g, p.x, p.y, t.size);
      var last = pd.pts[pd.pts.length - 1], c = G.cellOf(g, p.x, p.y), lc = G.cellOf(g, last[0], last[1]);
      if (g.type !== 'none' && (c[0] !== lc[0] || c[1] !== lc[1])) pd.pts.push([p.x, p.y]);
      pd.to = s; pd.el.style.left = s[0] + 'px'; pd.el.style.top = s[1] + 'px'; api.carry(t.id, s[0], s[1]);
      api.pathShow(t, pd.pts.concat([s]));
    });
    var end = function (e) {
      if (!pd || e.pointerId !== pd.pid) return;
      var d = pd, t = S.tokens[d.id]; pd = null;
      if (!d.moved) { t = S.tokens[d.tap]; if (e.type === 'pointerup' && t) api.openCard(t); return; }
      api.hold = false; api.pathHide(); d.el.classList.remove('dragging');
      if (e.type === 'pointerup' && window.FX && FX.ui) FX.ui('ui-place');
      if (!t || e.type !== 'pointerup' || !d.to || (d.to[0] === d.ox && d.to[1] === d.oy)) { api.draw(d.id); return; }
      if (api.dropOn && api.dropOn(t, d.pts, d.to, false)) { api.draw(d.id); return; }          // поставили на скакуна: «Сесть верхом?»
      var to = {}; to[d.id] = d.to; t.x = d.to[0]; t.y = d.to[1]; api.draw(d.id); api.dragged[d.id] = Date.now();
      api.post(U.token, {action: 'move', ids: JSON.stringify([d.id]), to: JSON.stringify(to), path: JSON.stringify(d.pts.slice(1)), base: t.rev}).then(function (j) {
        var cur = S.tokens[d.id];
        if (j && j.ok) {
          if (j.request) { if (cur) { cur.x = d.ox; cur.y = d.oy; api.draw(d.id); } myReq[j.request] = {id: d.id, to: d.to}; toast('info', 'Заявка отправлена. Ждём, примет ли Мастер.'); }
          if (j.move && j.move.behind) toast('info', 'Вас пометили, и вы вышли из досягаемости. Вслед бьёт: ' + j.move.behind.join(', ') + '.');
          if (j.move && j.move.aoo && j.move.aoo.length) toast('info', 'Вы вышли из досягаемости: ' + j.move.aoo.join(', ') + '. Возможна атака по возможности.');
          ((j.move && j.move.zones) || []).forEach(function (z) { if (z.dmg) toast('info', z.name + ': ' + z.dmg + '.'); });          // спасбросок спросит своё окно
          if (j.move && j.move.trap) { toast('error', 'Ловушка «' + j.move.trap + '»! Фишка остановилась. Ждите, что скажет Мастер.'); api.draw(d.id); }
          return;
        }
        if (cur) { cur.x = j && j.x != null ? j.x : d.ox; cur.y = j && j.y != null ? j.y : d.oy; api.draw(d.id); }       // отказ: фишка возвращается
        if (j && j.code === 'conflict') api.poll('full');
      });
    };
    api.layer.addEventListener('pointerup', end); api.layer.addEventListener('pointercancel', end);
  }

  /* ---------- линейки ---------- */
  var rulerOn = false, rShare = null, rPin = false, cur = null, got = {};
  api.rulerOn = function () { return rulerOn; };
  function rulerFt(pts) {
    var g = grid(), cells = pts.map(function (p) { return G.cellOf(g, p[0], p[1]); }), segs = [], total = 0;
    if (pts.length === 2) {            // от фишки до фишки — «от края до края»
      var a = tokenAt(cells[0]), b = tokenAt(cells[1]);
      if (a && b && a.id !== b.id) { var v = api.farFt(a, b); return {total: v, segs: [v], edge: true}; }
    }
    for (var i = 1; i < cells.length; i++) { var f = G.feet(g, G.cellsDist(g, cells[i - 1], cells[i], rules().diag)); segs.push(f); total += f; }
    return {total: total, segs: segs};
  }
  function tokenAt(c) {
    var g = grid(), hit = null;
    Object.keys(S.tokens).forEach(function (id) { var t = S.tokens[id]; if (G.spaceCells(g, t.x, t.y, t.size).some(function (x) { return x[0] === c[0] && x[1] === c[1]; })) hit = t; });
    return hit;
  }
  var rulerBox = svg('g', {'class': 'vtt-rulers'}, lines), rulerLabels = document.createElement('div');
  rulerLabels.className = 'vtt-rlabels'; over.appendChild(rulerLabels);
  function drawRulers() {
    var list = (S.rulers || []).filter(function (r) { return r.pin || (Date.now() - (got[r.id] || 0)) / 1000 + r.age < 10; });
    if (cur) list = list.filter(function (r) { return !(r.mine && !r.pin); }).concat([{pts: cur.pts, mine: true, live: true, c: 0, who: ''}]);
    rulerBox.innerHTML = ''; rulerLabels.innerHTML = '';
    if (grid().type === 'none') return;
    list.forEach(function (r) {
      if (!r.pts || r.pts.length < 2) return;
      var d = rulerFt(r.pts), pts = r.pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ');
      svg('polyline', {'class': 'vr-halo', points: pts}, rulerBox); svg('polyline', {'class': 'vr-line c' + r.c + (r.pin ? ' pin' : ''), points: pts}, rulerBox);
      r.pts.forEach(function (p) { svg('circle', {'class': 'vr-dot', cx: p[0], cy: p[1], r: 5}, rulerBox); });
      if (d.segs.length > 1) d.segs.forEach(function (f, i) {
        var a = r.pts[i], b = r.pts[i + 1], el = document.createElement('span'); el.className = 'vr-seg'; el.style.left = (a[0] + b[0]) / 2 + 'px'; el.style.top = (a[1] + b[1]) / 2 + 'px'; el.textContent = f; rulerLabels.appendChild(el);
      });
      var e = r.pts[r.pts.length - 1], lab = document.createElement('span');
      lab.className = 'vr-total' + (r.mine ? ' mine' : ''); lab.style.left = e[0] + 'px'; lab.style.top = e[1] + 'px';
      lab.innerHTML = '<b>' + (d.segs.length > 1 ? 'итого ' : '') + d.total + ' фт.</b>' + (d.edge ? '<small>от края до края</small>' : '') + (r.who && !r.mine ? '<small>' + esc(r.who) + '</small>' : '') +
        (r.pin && (r.mine || GM) && !VIEW ? '<button type="button" class="vtt-ui-btn" data-ruler-del="' + r.id + '" aria-label="Убрать линейку">×</button>' : '');
      rulerLabels.appendChild(lab);
    });
  }
  function rulerPoint(e) { var p = api.toMap(e.clientX, e.clientY), g = grid(); return g.type === 'none' ? [p.x, p.y] : G.cellCenter(g, G.cellOf(g, p.x, p.y)); }
  function setRuler(on) {
    rulerOn = on; cur = null;
    if (rShare === null) rShare = GM ? !!rules().ruler_gm : rules().ruler_pl !== false;
    root.classList.toggle('vtt-ruler', on);
    root.querySelectorAll('[data-vtt-act=ruler]').forEach(function (b) { b.setAttribute('aria-pressed', on ? 'true' : 'false'); });
    drawBar(); drawRulers(); api.emit('ruler', on);
  }
  api.setRuler = setRuler;
  var bar = root.querySelector('[data-vtt-rulerbar]');
  function drawBar() {
    if (!bar) return;
    bar.hidden = !rulerOn;
    if (rulerOn) bar.innerHTML = '<span>' + ic('u-ruler') + ' Линейка: ведите по полю</span><div class="seg"><button type="button" data-rb="all" aria-pressed="' + !!rShare + '">Всем</button><button type="button" data-rb="me" aria-pressed="' + !rShare + '">Только мне</button></div>' +
      '<button type="button" class="btn btn-small' + (rPin ? '' : ' btn-ghost') + '" data-rb="pin" aria-pressed="' + rPin + '">' + ic('u-pin') + ' Закрепить</button>' +
      '<button type="button" class="btn btn-small btn-ghost" data-rb="clear">Убрать мои</button><button type="button" class="icon-btn" data-rb="off" aria-label="Выйти из линейки">×</button>';
  }
  function sendRuler(pts) {
    var fd = {pts: JSON.stringify(pts), share: rShare ? '1' : '0', pin: rPin ? '1' : '0'};
    api.post(U.ruler, fd, true).then(function (j) { if (j && j.ok) { S.rulers = j.rulers; S.rl = j.rl; stamp(); drawRulers(); } });
  }
  function stamp() { (S.rulers || []).forEach(function (r) { got[r.id] = Date.now(); }); }       // возраст линейки считаем от момента, когда её прислал сервер
  if (!VIEW) {
    stage.addEventListener('pointerdown', function (e) {
      if (!rulerOn || e.target.closest('.vtt-ui, .vtt-rlabels')) return;
      if (cur && cur.pid != null) { cur = null; drawRulers(); return; }             // второй палец — это масштаб, линейку бросаем
      var p = rulerPoint(e);
      cur = {pts: [p, p], pid: e.pointerId};
      drawRulers();
    });
    stage.addEventListener('pointermove', function (e) {
      if (!cur || cur.pid !== e.pointerId) return;
      var p = rulerPoint(e), last = cur.pts[cur.pts.length - 1];
      if (p[0] === last[0] && p[1] === last[1]) return;
      cur.pts[cur.pts.length - 1] = p;
      clearTimeout(cur.hold);
      cur.hold = setTimeout(function () { if (cur && cur.pid != null && cur.pts.length < 12) { cur.pts.push(cur.pts[cur.pts.length - 1].slice()); if (navigator.vibrate) try { navigator.vibrate(10); } catch (_) {} drawRulers(); } }, 550);    // пауза пальца — изгиб
      drawRulers();
    });
    var rEnd = function (e) {
      if (!cur || cur.pid !== e.pointerId) return;
      clearTimeout(cur.hold);
      var pts = cur.pts.filter(function (p, i, a) { return !i || p[0] !== a[i - 1][0] || p[1] !== a[i - 1][1]; });
      cur = null;
      if (pts.length >= 2 && e.type === 'pointerup') { S.rulers = (S.rulers || []).filter(function (r) { return !(r.mine && !r.pin); }).concat([{id: 'me', pts: pts, mine: true, pin: rPin, c: 0, age: 0, who: ''}]); got.me = Date.now(); sendRuler(pts); }
      drawRulers();
    };
    stage.addEventListener('pointerup', rEnd); stage.addEventListener('pointercancel', rEnd);
    var prevPan = api.canPan, prevLong = api.noLongPress;
    api.canPan = function (e) { return !rulerOn && (!prevPan || prevPan(e)); };
    api.noLongPress = function () { return rulerOn || !!pd || (prevLong ? prevLong() : false); };
    root.addEventListener('click', function (e) {
      var b = e.target.closest('[data-rb], [data-ruler-del], [data-vtt-act=ruler]'); if (!b) return;
      if (b.dataset.vttAct) { setRuler(!rulerOn); return; }
      if (b.dataset.rulerDel) { api.post(U.ruler, {action: 'clear', id: b.dataset.rulerDel}, true).then(function (j) { if (j && j.ok) { S.rulers = j.rulers; S.rl = j.rl; drawRulers(); } }); return; }
      var k = b.dataset.rb;
      if (k === 'all') rShare = true; else if (k === 'me') rShare = false; else if (k === 'pin') rPin = !rPin; else if (k === 'off') { setRuler(false); return; }
      else if (k === 'clear') api.post(U.ruler, {action: 'clear', all: '1'}, true).then(function (j) { if (j && j.ok) { S.rulers = j.rulers; S.rl = j.rl; drawRulers(); } });
      drawBar();
    });
  }
  setInterval(function () { if ((S.rulers || []).some(function (r) { return !r.pin; })) drawRulers(); }, 1000);

  /* ---------- заявки на ход: «призраки» ---------- */
  var myReq = {}, ghosts = document.createElement('div');
  ghosts.className = 'vtt-ghosts'; over.appendChild(ghosts);
  function drawRequests() {
    var list = S.requests || [], g = grid(), live = {};
    ghosts.innerHTML = '';
    list.forEach(function (r) {
      var t = S.tokens[r.token]; if (!t) return;
      live[r.id] = 1;
      var d = (t.cells || 1) * g.px * .88, el = document.createElement('div');
      if (r.door) {                   // игрок пробует запертую дверь: Мастер решает
        el.className = 'vtt-ghost door'; el.style.left = r.x + 'px'; el.style.top = r.y + 'px';
        el.innerHTML = '<span class="vg-label"><b>' + esc(r.who || t.name) + '</b> пробует дверь: заперто <button type="button" class="vtt-ui-btn ok" data-req-ok="' + r.id + '" aria-label="Открыть дверь" data-tip="Открыть дверь">✓</button>' +
          '<button type="button" class="vtt-ui-btn no" data-req-no="' + r.id + '" aria-label="Оставить запертой" data-tip="Оставить запертой">✗</button></span>';
        ghosts.appendChild(el); return;
      }
      el.className = 'vtt-ghost s-' + t.side; el.style.left = r.x + 'px'; el.style.top = r.y + 'px'; el.style.width = d + 'px'; el.style.height = d + 'px';
      el.innerHTML = '<span class="vg-label"><b>' + esc(r.who || t.name) + '</b> хочет сюда' + (r.ft ? ' (' + r.ft + ' фт.)' : '') +
        (GM && !VIEW ? ' <button type="button" class="vtt-ui-btn ok" data-req-ok="' + r.id + '" aria-label="Принять">✓</button><button type="button" class="vtt-ui-btn no" data-req-no="' + r.id + '" aria-label="Отклонить">✗</button>' :
          r.mine ? ' <button type="button" class="vtt-ui-btn no" data-req-cancel="' + r.id + '" aria-label="Отозвать заявку">×</button>' : '') + '</span>';
      ghosts.appendChild(el);
    });
    Object.keys(myReq).forEach(function (id) {          // своя заявка пропала: Мастер принял или отклонил
      if (live[id]) return;
      var to = myReq[id].to, mine = S.tokens[myReq[id].id]; delete myReq[id];
      if (mine) toast(Math.abs(mine.x - to[0]) < 1 && Math.abs(mine.y - to[1]) < 1 ? 'ok' : 'info', Math.abs(mine.x - to[0]) < 1 && Math.abs(mine.y - to[1]) < 1 ? 'Мастер принял ход.' : 'Мастер отклонил ход.');
    });
  }
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-req-ok], [data-req-no], [data-req-cancel]'); if (!b) return;
    var d = b.dataset, id = d.reqOk || d.reqNo || d.reqCancel;
    if (d.reqCancel) delete myReq[id];
    api.post(U.request, {action: d.reqOk ? 'ok' : d.reqNo ? 'no' : 'cancel', id: id});
  });

  /* ---------- атака по возможности: фишка стоит на краю досягаемости и ждёт ответа (turntables/vtt_aoo.py) ---------- */
  var aooBar = document.createElement('div'), aooGhosts = document.createElement('div'), aooWas = '';
  aooBar.className = 'vtt-ui vtt-aoo'; aooBar.hidden = true; if (GM && !VIEW) aooBar.dataset.map = S.field.id; aooBar.setAttribute('role', 'status'); api.root.querySelector('.vtt-stage').appendChild(aooBar);
  aooGhosts.className = 'vtt-ghosts'; over.appendChild(aooGhosts);
  function drawAoo() {
    var list = VIEW ? [] : S.aoo || [], key = JSON.stringify(list), g = grid();
    aooGhosts.innerHTML = '';
    list.forEach(function (w) {          // куда фишка пойдёт дальше
      var t = S.tokens[w.token]; if (!t) return;
      var d = (t.cells || 1) * g.px * .88, el = document.createElement('div');
      el.className = 'vtt-ghost s-' + t.side; el.style.left = w.x + 'px'; el.style.top = w.y + 'px'; el.style.width = d + 'px'; el.style.height = d + 'px'; aooGhosts.appendChild(el);
      if (!GM) el.innerHTML = '<span class="vg-label">Ждём: ' + w.asks.map(function (q) { return esc(q.n); }).join(', ') + '</span>';
    });
    if (!GM || key === aooWas) return;
    aooWas = key; aooBar.hidden = !list.length;
    aooBar.innerHTML = list.map(function (w) {
      return '<div class="va-w" data-aoo-id="' + w.id + '"><div class="va-h"><b>' + esc(w.name) + '</b> уходит из досягаемости<span class="va-end">' +
        '<button type="button" class="linkbtn" data-aoo="stop">Остаётся здесь</button>' + (w.asks.length > 1 ? '<button type="button" class="linkbtn" data-aoo="go">Никто не бьёт</button>' : '') + '</span></div>' +
        w.asks.map(function (q) {
          return '<div class="va-q" data-aoo-pid="' + q.pid + '"><span>' + esc(q.n) + (q.hero ? ' <small>у игрока открыто окно</small>' : '') + '</span>' +
            '<a class="btn btn-small' + (q.hero ? ' btn-ghost' : '') + '" href="' + esc(q.go) + '">Ударить</a><button type="button" class="btn btn-small btn-ghost" data-aoo="skip">Пропустить</button></div>';
        }).join('') + '</div>';
    }).join('');
  }
  aooBar.addEventListener('click', function (e) {
    var b = e.target.closest('[data-aoo]'); if (!b) return;
    var q = b.closest('[data-aoo-pid]'); b.disabled = true;
    api.post(U.aoo, {action: b.dataset.aoo, id: b.closest('[data-aoo-id]').dataset.aooId, pid: q ? q.dataset.aooPid : ''}).then(function () { b.disabled = false; });
  });
  api.on('state', drawAoo); drawAoo();

  /* ---------- кольца дальности (у себя) ---------- */
  var rings = svg('g', {'class': 'vtt-rings'}, lines), ringOf = null;
  api.rings = function (t, ft) {
    rings.innerHTML = ''; ringOf = t && ft ? {id: t.id, ft: ft} : null;
    if (!ringOf) return;
    var g = grid(), half = (t.cells || 1) * g.px / 2, r = half + ft / (g.ft || 5) * g.px;
    svg('circle', {cx: t.x, cy: t.y, r: r, 'class': 'vr-halo'}, rings); svg('circle', {cx: t.x, cy: t.y, r: r, 'class': 'vring'}, rings);
    var lab = svg('text', {x: t.x, y: t.y - r - 6, 'class': 'vring-t', 'text-anchor': 'middle'}, rings); lab.textContent = ft + ' фт.';
  };
  function ringChips(t) { return '<span class="vtt-chips" data-ring="' + t.id + '">' + [5, 10, 30, 60, 120].map(function (f) { return '<button type="button" class="chip' + (ringOf && ringOf.id === t.id && ringOf.ft === f ? ' on' : '') + '" data-ring-ft="' + f + '">' + f + '</button>'; }).join('') + '</span>'; }
  api.ringChips = ringChips;
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-ring-ft]'); if (!b) return;
    var t = S.tokens[b.closest('[data-ring]').dataset.ring], ft = +b.dataset.ringFt; if (!t) return;
    api.rings(t, ringOf && ringOf.id === t.id && ringOf.ft === ft ? 0 : ft);
    b.parentNode.querySelectorAll('.chip').forEach(function (c) { c.classList.toggle('on', !!ringOf && +c.dataset.ringFt === ringOf.ft); });
  });

  /* ---------- движение в карточке своей фишки (игрок) ---------- */
  var DEAR = {2: 'два', 3: 'три', 4: 'четыре', 5: 'пять'};
  function way(m) { return (m.ways || []).filter(function (w) { return w.k === m.mode; })[0] || {icon: 'u-footprints', cost: 1}; }
  api.wayIcon = function (t) { return way(t.mv || {}).icon; };
  api.moveText = function (t) {
    var m = t.mv; if (!m) return '';
    var turn = m.fight && m.turn, c = way(m).cost, tail = (m.prone && m.max ? ', ползком вдвое дороже' : c > 1 ? ', фут за ' + DEAR[c] : '') + (m.reason ? ', ' + m.reason : '');
    return (turn ? 'Осталось ' + m.left + ' из ' + m.max : 'Скорость ' + m.speed) + ' фт.' + tail;
  };
  // скорости фишки: значок и число у каждой, выбранная подсвечена; сначала свои, потом «фут за два» — приглушённо
  api.waysBlock = function (t) {
    var m = t.mv || {}, turn = m.fight && m.turn, W = (m.ways || []).slice().sort(function (a, b) { return a.cost - b.cost; });
    if (!W.length) return '';
    return (m.fall && !(t.elev > 0) ? '<span class="vtt-fall">' + ic('u-warning') + ' Падает: ' + esc(m.fall) + '<button type="button" class="btn btn-small btn-ghost" data-mv-mode="walk">Уже на земле</button></span>' : '') +
      '<span class="vtt-ways" role="group" aria-label="Чем двигается">' + W.map(function (w) {
        var n = turn ? w.left : Math.floor(w.ft / w.cost), on = w.k === m.mode;
        return '<button type="button" class="vtt-way' + (on ? ' on' : '') + (w.cost > 1 ? ' dear' : '') + '" data-mv-mode="' + w.k + '" aria-pressed="' + on + '" title="' + esc(w.name + ': ' + n + (turn ? ' из ' + Math.floor(w.max / w.cost) : '') + ' фт.' +
          (w.hover ? ', парит' : '') + (w.cost > 1 ? ', фут за ' + DEAR[w.cost] : '')) + '">' + ic(w.icon) + '<b>' + n + '</b><small>' + esc(w.name) + '</small></button>'; }).join('') + '</span>' + (api.highBlock ? api.highBlock(t) : '');
  };
  api.cardExtra = function (t) {
    if (!(t.mine || t.own) || !t.mv || VIEW) return '';
    var L = api.lead ? api.lead(t) : t; if (!L.mv) L = t;          // верхом: движение — скакуна
    if (t.buck) return api.mountBlock(t);                          // скакун падает: сперва ответ, остальное потом
    var m = L.mv, turn = m.fight && m.turn, h = (api.mountBlock ? api.mountBlock(t) : '') + '<span class="vc-move">' + esc(api.moveText(L)) + '</span>' + api.waysBlock(L) + '<span class="vc-btns">';
    if (turn) h += '<button type="button" class="btn btn-small' + (m.prone ? ' btn-ghost' : '') + '" data-mv="dash">' + ic('u-dash') + ' Рывок</button>' + (m.dis ? '<span class="chip on">Отход</span>' : '<button type="button" class="btn btn-small btn-ghost" data-mv="disengage">Отход</button>');
    h += m.prone ? '<button type="button" class="btn btn-small' + (m.fall ? ' btn-ghost' : '') + '" data-mv="stand">Встать' + (turn && m.stand ? ' (' + m.stand + ' фт.)' : '') + '</button>' : '<button type="button" class="btn btn-small btn-ghost" data-mv="prone">Упасть ничком</button>';
    h += '<button type="button" class="btn btn-small btn-ghost" data-mv="undo">' + ic('u-undo') + ' Отменить шаг</button></span>';
    h += '<span class="vc-move">Дальность, фт.: ' + ringChips(t) + '</span>';
    return h + '<small class="vtt-muted">Тяните свою фишку: сайт покажет путь и футы' + (rules().moves === 'request' ? '; ход подтверждает Мастер' : '') + '.</small>';
  };
  if (!GM) root.addEventListener('click', function (e) {
    var b = e.target.closest('.vtt-card [data-mv], .vtt-card [data-mv-mode]'); if (!b) return;
    var t = api.cardToken(); if (!t) return;
    if (api.lead && api.lead(t).mv) t = api.lead(t);
    if (b.dataset.mvMode) { api.post(U.token, {action: 'mode', ids: JSON.stringify([t.id]), mode: b.dataset.mvMode}); return; }
    if (b.dataset.mv === 'undo') api.post(U.undo, {}).then(function (j) { if (j && j.ok) toast('info', 'Шаг отменён.'); });
    else api.post(U.token, {action: b.dataset.mv, ids: JSON.stringify([t.id])});
  });

  /* ---------- обновление ---------- */
  function refresh(j) {
    fitSvg(); drawTerrain();
    if (j && j.rulers) stamp();
    drawRulers(); drawRequests();
    root.classList.toggle('vtt-paused', !!S.field.pause);
    if (ringOf && S.tokens[ringOf.id]) api.rings(S.tokens[ringOf.id], ringOf.ft); else if (ringOf) api.rings(null);
  }
  api.on('state', function (ch, j) { refresh(j); spent(); });
  var spentWas = null;
  function spent() {          // панель «Мой ход» считает те же футы
    var now = S.tokens ? Object.keys(S.tokens).map(function (k) { var t = S.tokens[k]; return (t.mine || t.own) && t.mv ? [t.id, t.mv.used, t.mv.max, t.mv.mode].join(':') : ''; }).join('|') : '';
    if (spentWas !== null && now !== spentWas) document.dispatchEvent(new CustomEvent('field-move'));
    spentWas = now;
  }
  api.on('field', function () { terrKey = ''; refresh(); });
  refresh({rulers: S.rulers}); spent();
};
