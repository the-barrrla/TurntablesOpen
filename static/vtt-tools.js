/* Поле — инструменты Мастера (грузится только Мастеру, после static/vtt.js вызывается как VTTTools(api)):
   выбор и перетаскивание фишек (строем, с привязкой к клеткам), рамка выделения, клавиши, панель «Инспектор · Фишки · Поля · ТВ · История»,
   отмена и повтор поля, бой на поле, рамка ТВ, мастер выравнивания сетки. Шаблон — templates/vtt_field.html, сервер — turntables/vtt.py. */
window.VTTTools = function (api) {
  'use strict';
  var root = api.root, stage = api.stage, S = api.S, pz = api.pz, U = api.urls, ic = api.ic, esc = api.esc, toast = api.toast, layer = api.layer, over = api.over;
  var meta = JSON.parse(root.querySelector('[data-vtt-meta]').textContent);
  var side = root.querySelector('[data-vtt-side]'), sub = root.querySelector('[data-vtt-sub]'), hint = root.querySelector('[data-vtt-hint]');
  var panes = {}; root.querySelectorAll('[data-vtt-pane]').forEach(function (p) { panes[p.dataset.vttPane] = p; });
  var tool = 'select', marquee = false, pingLook = false, pending = null, wiz = null, drag = null, tab = 'inspector', palette = null, palTab = 'party', palQ = '', counts = {};
  var ZONE = {difficult: 'Трудная', water: 'Вода', deep: 'Глубоко', ice: 'Лёд', pit: 'Обрыв', portal: 'Переход', start: 'Старт'}, zkind = 'difficult';
  var ZNOTE = {difficult: 'клетка стоит вдвое', water: 'по колено: клетка стоит вдвое', deep: 'плавание: вдвое тем, кто не умеет плавать', ice: 'вдвое; Акробатика Сл 10, иначе ничком',
    pit: 'шаг в зону вызовет подсказку «падает?»', portal: 'ведёт на другое поле', start: 'игроки сами ставят сюда свои фишки'};
  function drawing() { return tool === 'terrain' || tool === 'fog' || tool === 'walls' || tool === 'light' || tool === 'sound' || tool === 'secret' || tool === 'aoe' || tool === 'draw'; }
  var free = false, erase = false, paint = null, goTo = null;          // «без счёта», ластик местности, мазок кисти, «идти сюда» (умный путь)
  var G = window.VTTGeom;
  var phone = matchMedia('(max-width: 820px)');
  var SPEED = {walk: '', fly: 'летая ', swim: 'плавая ', climb: 'лазая ', burrow: 'копая '}, SENSE = {darkvision: 'тёмное зрение', blindsight: 'слепое зрение', truesight: 'истинное зрение', tremorsense: 'чувство вибраций'};
  var KIND = {pc: 'Герой', npc: 'НПС', en: 'Участник боя', mon: 'Существо'};
  function $(sel, el) { return (el || root).querySelector(sel); }
  function sure(text, yes) { return window.sure ? window.sure(text, yes) : Promise.resolve(confirm(text)); }
  function ids(list) { return JSON.stringify(list); }
  function busy(e) { return (e.target.closest && e.target.closest('input, textarea, select, [contenteditable]')) || document.querySelector('dialog[open]'); }
  function turnForm(k) { return {action: k, seen: JSON.stringify({turn: S.combat && S.combat.seen || ''})}; }      // чей ход на экране: сменившийся второй раз не передаётся
  function raw(url, fields) {            // запрос к существующим страницам сайта (бой, трекер): ответ не нужен, поле обновится опросом
    var fd = new FormData(); fd.set('csrf_token', root.dataset.csrf);
    Object.keys(fields).forEach(function (k) { fd.set(k, fields[k] == null ? '' : fields[k]); });
    var sig = window.RK ? RK.put(url, fd) : null;      // номер запроса (static/live.js): повтор после обрыва не запишет урон дважды
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', redirect: 'manual', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { if (r.status >= 400) throw r.status; if (sig) RK.done(sig); api.poll(); if (r.status === 200) r.json().then(function (j) { if (j && j.note) toast('info', j.note); }).catch(function () {}); return true; })
      .catch(function (e) { if (sig && !(e >= 400 && e < 500)) RK.lost(sig, fd); toast('error', 'Не получилось. Проверьте связь.'); return false; });
  }

  /* ---------- инструменты и подпанель ---------- */
  function setTool(t, keepRuler) {
    tool = t; marquee = false; goTo = null;
    if (!keepRuler && api.rulerOn && api.rulerOn()) api.setRuler(false);
    api.emit('tool', t);
    root.querySelectorAll('[data-vtt-tool]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.vttTool === t ? 'true' : 'false'); });
    drawSub();
  }
  function drawSub() {
    var n = api.selected().length, h = '';
    if (wiz) h = '';
    else if (tool === 'select') h = '<button type="button" class="btn btn-small' + (marquee ? '' : ' btn-ghost') + '" data-sub="marq" aria-pressed="' + marquee + '">' + ic('u-shape') + ' Рамка</button>' +
      '<button type="button" class="btn btn-small' + (free ? '' : ' btn-ghost') + '" data-sub="free" aria-pressed="' + free + '" data-tip="Переставить без счёта движения: расстановка, телепорт, толчок (или тяните с Alt)">' + ic('u-move') + ' Без счёта</button>' +
      (n > 1 ? '<span class="btn btn-small btn-ghost" style="cursor: default">Выбрано: ' + n + ', тяните строем</span>' : '');
    else if (tool === 'terrain') {
      var zz = ((S.terrain || {}).zones || {})[zkind] || {};
      h = '<div class="seg vtt-zk">' + Object.keys(ZONE).map(function (k) { return '<button type="button" data-zk="' + k + '" class="zk-' + k + '" aria-pressed="' + (k === zkind) + '">' + ZONE[k] + '</button>'; }).join('') + '</div>' +
        '<div class="seg"><button type="button" data-sub="brush" aria-pressed="' + !erase + '">' + ic('u-brush') + ' Кисть</button><button type="button" data-sub="eraser" aria-pressed="' + erase + '">' + ic('u-eraser') + ' Ластик</button></div>' +
        (zkind === 'start' ? '' : '<label class="switch"><input type="checkbox" data-sub-vis' + ((zz.vis || (zkind === 'pit' ? 'gm' : 'all')) === 'gm' ? '' : ' checked') + '><span class="slider"></span> Видна игрокам</label>') +
        (zkind === 'pit' ? '<label class="vtt-sel">Глубина, фт. <input type="number" min="0" max="5000" step="5" inputmode="numeric" data-zdepth value="' + (zz.depth || '') + '"></label>' : '') +
        (zkind === 'portal' ? '<label class="vtt-sel">Куда <select data-zto><option value="0">— поле —</option>' + meta.fields.filter(function (x) { return x.id !== S.field.id; }).map(function (x) { return '<option value="' + x.id + '"' + (zz.to === x.id ? ' selected' : '') + '>' + esc(x.title) + '</option>'; }).join('') + '</select></label>' : '') +
        '<button type="button" class="btn btn-small btn-ghost" data-sub="tclear">Очистить</button><span class="btn btn-small btn-ghost" style="cursor: default">' + ZNOTE[zkind] + '</span>';
    }
    else if (tool === 'ping') h = '<div class="seg"><button type="button" data-sub="ping" aria-pressed="' + !pingLook + '">Указка</button><button type="button" data-sub="look" aria-pressed="' + pingLook + '">Смотрите сюда</button></div>';
    if (!wiz && api.subFor) { var ext = api.subFor(tool); if (ext != null) h = ext; }          // подпанель инструмента из другого файла (туман)
    sub.innerHTML = h;
    stage.classList.toggle('picking', !!(pending || marquee || tool === 'ping' || drawing() || wiz || goTo));
    hint.hidden = !(pending || goTo);
    if (goTo) hint.innerHTML = 'Коснитесь клетки, и ' + esc((S.tokens[goTo] || {}).name || 'фишка') + ' пойдёт туда кратчайшим путём <button type="button" class="linkbtn" data-sub="nogo">Отмена</button>';
    if (pending) hint.innerHTML = 'Коснитесь поля, чтобы поставить ' + pending.n + ' ' + plural(pending.n, 'фишку', 'фишки', 'фишек') + ' <button type="button" class="linkbtn" data-sub="nopend">Отмена</button>';
  }
  function plural(n, a, b, c) { return n % 10 === 1 && n % 100 !== 11 ? a : (n % 10 >= 2 && n % 10 <= 4 && !(n % 100 >= 12 && n % 100 <= 14)) ? b : c; }
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-vtt-tool]'); if (b) { setPending(null); setTool(b.dataset.vttTool); return; }
    b = e.target.closest('[data-zk]'); if (b) { zkind = b.dataset.zk; drawSub(); return; }
    b = e.target.closest('[data-sub]'); if (!b) return;
    var k = b.dataset.sub;
    if (k === 'marq') marquee = !marquee; else if (k === 'ping') pingLook = false; else if (k === 'look') pingLook = true; else if (k === 'nopend') setPending(null);
    else if (k === 'free') free = !free; else if (k === 'brush') erase = false; else if (k === 'eraser') erase = true; else if (k === 'nogo') goTo = null;
    else if (k === 'tclear') sure('Убрать с поля всю местность «' + ZONE[zkind] + '»? Это можно вернуть отменой поля.', 'Убрать').then(function (ok) { if (ok) api.post(U.shape, {action: 'terrain', kind: zkind, clear: '1'}); });
    drawSub();
  });
  api.canPan = function (e) { return !(wiz || marquee || e.shiftKey || tool === 'terrain' || (api.toolBlocksPan && api.toolBlocksPan(tool))); };
  api.noLongPress = function () { return !!(wiz || marquee || drag || pending || goTo || drawing()); };
  api.tool = function () { return tool; };
  api.setTool = setTool;
  api.onTap = function (pt, e, dbl) {
    if (wiz || tool === 'terrain') return true;
    if (api.extTap && api.extTap(tool, pt, e, dbl)) return true;
    if (goTo) { smartGo(pt); return true; }
    if (pending) { placePending(pt); return true; }
    if (tool === 'ping') { api.ping(pt, pingLook ? 'look' : 'ping'); return true; }
    if (dbl) { api.ping(pt, 'look'); toast('info', 'Смотрите сюда: камера ТВ и игроков летит к точке.'); return true; }
    api.select([]);
    if (phone.matches) closeSide();
    return true;
  };

  /* ---------- фишки: выбор, перетаскивание, долгое нажатие ---------- */
  layer.addEventListener('pointerdown', function (e) {
    var el = e.target.closest('.vt'); if (!el || wiz || e.button > 0 || drawing() || (api.rulerOn && api.rulerOn())) return;
    var id = +el.dataset.id; if (!S.tokens[id]) return;
    try { el.setPointerCapture(e.pointerId); } catch (_) {}
    drag = {id: id, el: el, x: e.clientX, y: e.clientY, pid: e.pointerId, moved: false, held: false, add: e.shiftKey || e.ctrlKey || e.metaKey};
    drag.long = setTimeout(function () {
      if (!drag || drag.moved) return;
      drag.held = true; api.select([id]); openTab('inspector', true);
      if (navigator.vibrate) try { navigator.vibrate(15); } catch (_) {}
    }, 500);
  });
  layer.addEventListener('pointermove', function (e) {
    if (!drag || e.pointerId !== drag.pid) return;
    var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.moved) {
      if (Math.abs(dx) + Math.abs(dy) <= 6 || drag.held) return;
      clearTimeout(drag.long);
      if (api.offline()) { toast('error', 'Нет связи с сервером, фишки не двигаются.'); drag = null; return; }
      var t = S.tokens[drag.id];
      if (api.lead(t).locked) { toast('info', 'Фишка заперта. Снимите замок в её панели.'); drag = null; return; }
      var list = api.selected().indexOf(drag.id) >= 0 ? api.selected() : [drag.id];
      if (list.length === 1 && api.selected().indexOf(drag.id) < 0) api.select([drag.id]);
      drag.id = api.lead(t).id;             // верхом: идёт скакун, всадник едет с ним
      list = list.map(function (i) { return api.lead(S.tokens[i]).id; }).filter(function (i, k, a) { return a.indexOf(i) === k; });
      drag.group = list.filter(function (i) { return !S.tokens[i].locked; }).map(function (i) { return {id: i, el: api.els[i], x: S.tokens[i].x, y: S.tokens[i].y}; });
      drag.group.forEach(function (g) { g.el.classList.add('dragging'); });
      if (window.FX && FX.ui) FX.ui('ui-pickup'); 
      drag.moved = true; api.hold = true; drag.pts = [[S.tokens[drag.id].x, S.tokens[drag.id].y]]; drag.free = free || e.altKey;
    }
    var main = S.tokens[drag.id], nx = main.x + dx / pz.z, ny = main.y + dy / pz.z;
    var p = e.shiftKey ? {x: nx, y: ny} : api.snap(nx, ny, main.size);
    drag.dx = p.x - main.x; drag.dy = p.y - main.y;
    drag.group.forEach(function (g) { g.el.style.left = (g.x + drag.dx) + 'px'; g.el.style.top = (g.y + drag.dy) + 'px'; api.carry(g.id, g.x + drag.dx, g.y + drag.dy); });
    var gr = api.grid(), last = drag.pts[drag.pts.length - 1];
    if (gr.type !== 'none') {             // путь идёт по клеткам, через которые прошёл палец
      var c = G.cellOf(gr, nx, ny), lc = G.cellOf(gr, last[0], last[1]);
      if (c[0] !== lc[0] || c[1] !== lc[1]) drag.pts.push([nx, ny]);
      if (drag.group.length === 1) api.pathShow(main, drag.pts.concat([[p.x, p.y]]), drag.free);
    }
  });
  function endDrag(e) {
    if (!drag || e.pointerId !== drag.pid) return;
    var d = drag; drag = null; clearTimeout(d.long);
    if (!d.moved) {
      if (e.type !== 'pointerup' || d.held) return;
      if (d.add) { var cur = api.selected(), i = cur.indexOf(d.id); if (i >= 0) cur.splice(i, 1); else cur.push(d.id); api.select(cur); }
      else api.select([d.id]);
      openTab('inspector', true);
      if (phone.matches) {            // шторка не должна закрывать выбранную фишку: сдвигаем поле вверх
        var er = d.el.getBoundingClientRect(), top = side.getBoundingClientRect().top;
        if (er.bottom > top - 12) { pz.ty -= er.bottom - top + 44; pz.apply(true); }
      }
      return;
    }
    api.hold = false; api.pathHide(); drawSub();
    d.group.forEach(function (g) { g.el.classList.remove('dragging'); });
    if (e.type === 'pointerup' && window.FX && FX.ui) FX.ui('ui-place');
    if (e.type !== 'pointerup' || (!d.dx && !d.dy)) { d.group.forEach(function (g) { api.draw(g.id); }); return; }
    var t0 = S.tokens[d.id], end = [t0.x + d.dx, t0.y + d.dy], go = function () { drop(d); };
    if (d.group.length === 1 && api.dropOn && api.dropOn(t0, d.pts, end, d.free, go)) { api.draw(d.id); return; }          // поставили на скакуна: «Сесть верхом?»
    go();
  }
  function drop(d) {
    var to = {};
    d.group.forEach(function (g) { var t = S.tokens[g.id]; t.x = g.x + d.dx; t.y = g.y + d.dy; to[g.id] = [t.x, t.y]; api.draw(g.id); api.dragged[g.id] = Date.now(); });
    moveTokens({ids: ids(Object.keys(to).map(Number)), to: JSON.stringify(to), free: d.free ? '1' : '0',
      path: d.group.length === 1 ? JSON.stringify(d.pts.slice(1)) : null}).then(function (j) {
      if (j && j.ok) { moveNotes(j.move); return; }
      d.group.forEach(function (g) { var t = S.tokens[g.id]; if (t) { t.x = g.x; t.y = g.y; api.draw(g.id); } });      // сервер отказал — фишки возвращаются
      if (j && j.code === 'gone') api.poll('full');
    });
  }
  // «Пометка» (turntables/marking.py): помеченный уходит — сервер сперва спрашивает, что это: ход под удар, «Отход» или ошибка
  var markBar = null;
  function moveTokens(fields) {
    return api.post(U.token, Object.assign({action: 'move'}, fields), true).then(function (j) {
      if (j && !j.ok && j.code === 'mark') return askMark(j.who || []).then(function (v) { return v ? moveTokens(Object.assign({}, fields, {mark: v})) : j; });
      if (j && !j.ok && !j.offline) toast('error', j.error || 'Не получилось.');
      return j;
    });
  }
  function askMark(who) {
    if (markBar) markBar.no();
    return new Promise(function (done) {
      var el = document.createElement('div'); el.className = 'vtt-ui vtt-rulerbar vtt-markbar'; el.setAttribute('role', 'alertdialog'); el.setAttribute('aria-label', 'Удар вслед');
      el.innerHTML = '<p>' + ic('u-warning') + ' <span><b>' + esc(who.join(', ')) + (who.length > 1 ? '</b> ударят вслед: ' : '</b> ударит вслед: ') + '▲ преимущество, реакция не тратится</span></p>' +
        '<div class="vmb-acts"><button type="button" class="btn btn-small" data-mb="go">Вести</button><button type="button" class="btn btn-small btn-ghost" data-mb="dis" data-tip="Действие «Отход»: удара вслед нет">Это Отход</button>' +
        '<button type="button" class="btn btn-small btn-ghost" data-mb="">Вернуть</button></div>';
      stage.appendChild(el);
      var end = function (v) { if (!markBar) return; markBar = null; el.remove(); done(v); };
      markBar = {no: function () { end(''); }};
      el.addEventListener('click', function (e) { var b = e.target.closest('[data-mb]'); if (b) end(b.dataset.mb); });
      el.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.stopPropagation(); end(''); } });
      el.querySelector('button').focus();
    });
  }
  function moveNotes(mv) {            // что Мастеру стоит знать о ходе: сверх скорости, сквозь стену, лёд, обрыв
    if (!mv) return;
    if (mv.saddle && api.askThrown) api.askThrown(mv.saddle);
    if (mv.over) toast('info', 'Сверх скорости: +' + mv.over + ' фт. Фишка всё равно встала.');
    if (mv.wall) toast('info', 'Путь шёл сквозь ' + mv.wall + ', но фишка всё равно встала.');
    (mv.hints || []).forEach(function (h) { toast('info', 'На пути: ' + h + '.'); });
    if (mv.behind) toast('info', 'Удар вслед: ' + mv.behind.join(', ') + '. Окно открыто.');
    if (mv.aoo && mv.aoo.length) toast('info', 'Атака по возможности при выходе из досягаемости: ' + mv.aoo.join(', ') + '.');
  }
  api.on('state', function (ch, j) { (j && j.alerts || []).forEach(function (a) { toast('info', a); }); });        // ходы игроков: лёд, обрыв, переход
  layer.addEventListener('pointerup', endDrag); layer.addEventListener('pointercancel', endDrag);
  layer.addEventListener('dblclick', function (e) {
    var el = e.target.closest('.vt'), t = el && S.tokens[el.dataset.id];
    if (t && t.links && (t.links.sheet || t.links.statblock)) location.href = t.links.sheet || t.links.statblock;
  });

  /* ---------- рамка выделения ---------- */
  var mq = null;
  stage.addEventListener('pointerdown', function (e) {
    if (wiz) { wizDown(e); return; }
    if (!(marquee || e.shiftKey) || pending || e.target.closest('.vtt-ui, .vt')) return;
    var a = api.toMap(e.clientX, e.clientY), el = document.createElement('div');
    el.className = 'vtt-marq'; over.appendChild(el);
    mq = {a: a, b: a, el: el, pid: e.pointerId, add: e.shiftKey && marquee};
  });
  stage.addEventListener('pointermove', function (e) {
    if (wiz) { wizMove(e); return; }
    if (!mq || e.pointerId !== mq.pid) return;
    mq.b = api.toMap(e.clientX, e.clientY);
    var x = Math.min(mq.a.x, mq.b.x), y = Math.min(mq.a.y, mq.b.y);
    mq.el.style.left = x + 'px'; mq.el.style.top = y + 'px'; mq.el.style.width = Math.abs(mq.a.x - mq.b.x) + 'px'; mq.el.style.height = Math.abs(mq.a.y - mq.b.y) + 'px';
  });
  function mqUp(e) {
    if (wiz) { wizUp(e); return; }
    if (!mq || e.pointerId !== mq.pid) return;
    var m = mq; mq = null; m.el.remove();
    var x0 = Math.min(m.a.x, m.b.x), x1 = Math.max(m.a.x, m.b.x), y0 = Math.min(m.a.y, m.b.y), y1 = Math.max(m.a.y, m.b.y);
    if (x1 - x0 < 4 && y1 - y0 < 4) return;
    var hit = Object.keys(S.tokens).map(Number).filter(function (i) { var t = S.tokens[i]; return t.x >= x0 && t.x <= x1 && t.y >= y0 && t.y <= y1; });
    api.select(hit, m.add); marquee = false; drawSub();
    if (hit.length) openTab('inspector', !phone.matches);
  }
  stage.addEventListener('pointerup', mqUp); stage.addEventListener('pointercancel', mqUp);

  /* ---------- кисть труднопроходимой местности ---------- */
  function paintAt(e) {
    var g = api.grid(); if (g.type === 'none') return;
    var p = api.toMap(e.clientX, e.clientY), c = G.cellOf(g, p.x, p.y), k = G.key(c);
    if (paint.seen[k]) return; paint.seen[k] = 1;
    var has = api.terrainHas(c, zkind);
    if (erase ? has : !has) {
      paint.cells.push(c);
      S.terrain = S.terrain || {cells: [], vis: 'all'}; S.terrain.zones = S.terrain.zones || {};
      var z = S.terrain.zones[zkind] = S.terrain.zones[zkind] || {cells: [], vis: zkind === 'pit' ? 'gm' : 'all'};
      z.cells = erase ? z.cells.filter(function (x) { return x[0] !== c[0] || x[1] !== c[1]; }) : z.cells.concat([c]);
      api.emit('field', S.field);
    }
  }
  stage.addEventListener('pointerdown', function (e) {
    if (tool !== 'terrain' || wiz || e.target.closest('.vtt-ui')) return;
    if (paint) { paint.two = true; return; }             // второй палец — масштаб: мазок не отправляем
    paint = {pid: e.pointerId, cells: [], seen: {}, erase: erase, kind: zkind}; paintAt(e);
  });
  stage.addEventListener('pointermove', function (e) { if (paint && paint.pid === e.pointerId && !paint.two) paintAt(e); });
  function paintEnd(e) {
    if (!paint || paint.pid !== e.pointerId) return;
    var d = paint; paint = null;
    if (d.two || !d.cells.length) { api.poll('full'); return; }
    var f = {action: 'terrain', kind: d.kind}; f[d.erase ? 'remove' : 'add'] = JSON.stringify(d.cells);
    api.post(U.shape, f).then(function (j) { if (!j || !j.ok) api.poll('full'); });
  }
  stage.addEventListener('pointerup', paintEnd); stage.addEventListener('pointercancel', paintEnd);
  sub.addEventListener('change', function (e) {
    var t = e.target;
    if (t.matches('[data-sub-vis]')) api.post(U.shape, {action: 'terrain', kind: zkind, vis: t.checked ? 'all' : 'gm'});
    else if (t.matches('[data-zdepth]')) api.post(U.shape, {action: 'terrain', kind: 'pit', depth: t.value || '0'});
    else if (t.matches('[data-zto]')) api.post(U.shape, {action: 'terrain', kind: 'portal', to: t.value});
  });

  /* ---------- умный путь Мастера: кратчайший в обход труднопроходимого и занятого ---------- */
  function smartGo(pt) {
    var t = S.tokens[goTo], g = api.grid(); if (t) t = api.lead(t); goTo = null; drawSub();
    if (!t || g.type === 'none') return;
    var hard = api.slowZones(t), taken = api.spaces(t);
    var segs = api.wallSegs ? api.wallSegs() : [], offs = G.spaceOffs(g, t.x, t.y, t.size);
    var ft = g.ft || 5, start = G.cellOf(g, t.x, t.y), goal = G.cellOf(g, pt.x, pt.y);
    var path = G.astar(g, start, goal, function (a, b) { var k = G.key(b); if (segs.length && G.stepWall(g, a, b, segs, offs) >= 0) return null; return (taken[k] && k !== G.key(goal)) ? ft * 2 + 1 : hard[k] ? ft * 2 : ft; }, 20000);
    if (!path) { toast('info', 'Путь не нашёлся (стены или слишком далеко). Переставьте фишку вручную.'); return; }
    var pts = path.map(function (c) { return G.cellCenter(g, c); }), end = api.snap(pt.x, pt.y, t.size), to = {};
    to[t.id] = [end.x, end.y];
    moveTokens({ids: ids([t.id]), to: JSON.stringify(to), path: JSON.stringify(pts.slice(1, -1)), free: free ? '1' : '0'}).then(function (j) {
      if (j && j.ok && j.move) { if (!j.move.wait) toast('info', t.name + ': ' + j.move.ft + ' фт.' + (j.move.over ? ' (сверх скорости +' + j.move.over + ')' : j.move.left != null ? ' (осталось ' + j.move.left + ')' : '')); (j.move.hints || []).forEach(function (h) { toast('info', 'На пути: ' + h + '.'); }); }
    });
  }

  /* ---------- пауза движения ---------- */
  var pauseBtn = $('[data-vtt-pause]');
  if (pauseBtn) pauseBtn.addEventListener('click', function () {
    var on = !S.field.pause;
    api.post(U.edit, {action: 'pause', on: on ? '1' : '0'}).then(function (j) { if (j && j.ok) toast('info', on ? 'Пауза: фишки игроков замерли. Вы двигаете что угодно.' : 'Пауза снята.'); });
  });
  api.on('field', function (f) { if (pauseBtn) { pauseBtn.setAttribute('aria-pressed', f.pause ? 'true' : 'false'); pauseBtn.classList.toggle('btn-ghost', !f.pause); } });

  /* ---------- клавиши ---------- */
  document.addEventListener('keydown', function (e) {
    if (busy(e)) return;
    var mod = e.ctrlKey || e.metaKey, sel = api.selected(), k = e.code;
    if (mod && k === 'KeyZ') { e.preventDefault(); undo(e.shiftKey); return; }
    if (mod && k === 'Enter') { e.preventDefault(); if (S.combat && S.combat.map === S.field.id) raw(U.combat_form, turnForm('next')); return; }
    if (mod || e.altKey) return;
    if (k === 'Escape') { if (wiz) wizEnd(); else if (goTo) { goTo = null; drawSub(); } else if (api.rulerOn()) api.setRuler(false); else if (pending) setPending(null); else if (sel.length) api.select([]); else setTool('select'); }
    else if (k === 'KeyV') setTool('select'); else if (k === 'KeyP') setTool('ping'); else if (k === 'KeyN') openTab('tokens', true);
    else if (k === 'KeyT') setTool('terrain'); else if (k === 'KeyR') api.setRuler(!api.rulerOn()); else if (k === 'KeyF') setTool('fog'); else if (k === 'KeyW') setTool('walls'); else if (k === 'KeyL') setTool('light'); else if (k === 'KeyX') setTool('secret'); else if (k === 'KeyA') setTool('aim'); else if (k === 'KeyO') setTool('aoe'); else if (k === 'KeyD') setTool('draw');
    else if (k === 'KeyG') toast('info', api.toggleGrid() ? 'Сетка у вас показана.' : 'Сетка у вас спрятана (игроков это не касается).');
    else if (k === 'KeyH' && sel.length) edit(sel, {hidden: S.tokens[sel[0]].hidden ? '0' : '1'});
    else if ((k === 'Delete' || k === 'Backspace') && sel.length) removeTokens(sel);
    else if (e.key === '?') document.getElementById('vtt-keys').showModal();
    else if (k === 'Tab') {
      var all = Object.keys(S.tokens).map(Number).sort(function (a, b) { return a - b; }); if (!all.length) return;
      var i = all.indexOf(sel[0]), nx = all[(i + (e.shiftKey ? -1 : 1) + all.length) % all.length], t = S.tokens[nx];
      api.select([nx]); api.flyTo(t.x, t.y, pz.z, true); openTab('inspector', !phone.matches);
    } else if (k.indexOf('Arrow') === 0 && sel.length) {
      var g = api.grid(), n = e.shiftKey ? 5 : 1, dx = (k === 'ArrowLeft' ? -1 : k === 'ArrowRight' ? 1 : 0) * g.px * n, dy = (k === 'ArrowUp' ? -1 : k === 'ArrowDown' ? 1 : 0) * (g.py || g.px) * n, to = {};
      sel.forEach(function (i) { var t = S.tokens[i]; if (!t.locked) to[i] = [t.x + dx, t.y + dy]; });
      if (Object.keys(to).length) moveTokens({ids: ids(Object.keys(to).map(Number)), to: JSON.stringify(to)});
    } else return;
    e.preventDefault();
  });

  /* ---------- правки фишек ---------- */
  function edit(list, fields) { return api.post(U.token, Object.assign({action: 'edit', ids: ids(list)}, fields)); }
  function removeTokens(list) {
    var names = list.slice(0, 3).map(function (i) { return S.tokens[i].name; }).join(', ') + (list.length > 3 ? '…' : '');
    var inFight = list.some(function (i) { return S.tokens[i].cb; });
    sure('Убрать с поля: ' + names + '?' + (inFight ? ' Участник останется в бою без фишки (вернуть её можно во вкладке «Фишки → Бой»).' : ''), 'Убрать').then(function (ok) {
      if (ok) api.post(U.token, {action: 'del', ids: ids(list)});
    });
  }
  function undo(redo) {
    api.post(redo ? U.redo : U.undo, {}).then(function (j) { if (j && j.ok) { toast(j.warn ? 'error' : 'info', j.warn || (redo ? 'Повторено: ' : 'Отменено: ') + j.label); if (tab === 'history') loadHistory(); } });
  }
  $('[data-vtt-undo]').onclick = function () { undo(false); };
  $('[data-vtt-redo]').onclick = function () { undo(true); };
  function setHp(t, value) {
    var v = String(value).trim().replace('−', '-');
    if (!/^[+-]?\d{1,5}$/.test(v)) { toast('error', 'Хиты: «-7» снимает, «+5» лечит, просто число ставит точное значение.'); return Promise.resolve(false); }
    if (t.kind === 'mon') return edit([t.id], {hp: v}).then(function (j) { return j && j.ok; });
    if (t.cb && t.kind !== 'pc') { var f = {action: 'save'}; f['hp_' + t.cb] = v; return raw(U.combat_form, f); }
    if (t.links && t.links.track) return raw(t.links.track, {op: v[0] === '-' ? 'damage' : v[0] === '+' ? 'heal' : 'set_hp', n: v.replace(/^[+-]/, '')});
    return Promise.resolve(false);
  }

  /* ---------- панель: вкладки ---------- */
  function openTab(name, show) {
    tab = name;
    root.querySelectorAll('[role=tab][data-vtt-tab]').forEach(function (b) { b.setAttribute('aria-selected', b.dataset.vttTab === name ? 'true' : 'false'); });
    Object.keys(panes).forEach(function (k) { panes[k].classList.toggle('on', k === name); });
    if (show !== false) side.classList.remove('closed');
    side.classList.toggle('tall', name === 'tokens' || name === 'history');
    if (name === 'inspector') drawInspector(); else if (name === 'tokens') loadPalette(); else if (name === 'tv') drawTv(); else if (name === 'history') loadHistory(); else if (name === 'fields') drawFields();
  }
  function closeSide() { side.classList.add('closed'); }
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-vtt-tab]');
    if (b) { if (b.classList.contains('vtt-tool') && !side.classList.contains('closed') && tab === b.dataset.vttTab && phone.matches) closeSide(); else openTab(b.dataset.vttTab, true); return; }
    if (e.target.closest('[data-vtt-side-x]')) closeSide();
  });

  /* ---------- инспектор ---------- */
  function speedText(sp) { return Object.keys(SPEED).filter(function (k) { return sp && sp[k]; }).map(function (k) { return (SPEED[k] || '') + sp[k] + ' фт.'; }).join(', '); }
  function senseText(sn) { return Object.keys(sn || {}).map(function (k) { return k === 'devil' ? '«Дьявольское зрение»' : (SENSE[k] || k) + ' ' + sn[k] + ' фт.'; }).join(', '); }
  function face(t) { return '<span class="vi-face">' + (t.img ? '<img src="' + esc(t.img) + '" alt="">' : esc(((t.letter || t.name || '?')[0] || '?').toUpperCase())) + '</span>'; }
  function inFight(t) { return S.combat.order.some(function (o) { return o.key === t.key; }); }
  function drawInspector() {
    var box = panes.inspector, sel = api.selected(), n = Object.keys(S.tokens).length, g = S.field.grid;
    if (!sel.length) {
      box.innerHTML = '<h3>' + esc(S.field.title) + '</h3><dl class="vi-stats"><dt>Размер</dt><dd>' + (g.type === 'none' ? S.field.w + ' × ' + S.field.h + ' px' : Math.round(S.field.w / g.px) + ' × ' + Math.round(S.field.h / (g.py || g.px)) + ' клеток по ' + g.ft + ' фт.') +
        '</dd><dt>Фишек</dt><dd>' + n + '</dd></dl><p class="vtt-muted">Коснитесь фишки, и здесь появятся её хиты и действия. Тяните фишку, чтобы переставить; несколько выбранных едут строем. ' +
        'Фишки в полосе вокруг карты (закулисье) не видны игрокам и телевизору.</p>' +
        '<div class="row"><button type="button" class="btn btn-small" data-vtt-tab="tokens">' + ic('u-users') + ' Поставить фишки</button></div>';
      return;
    }
    if (sel.length > 1) {
      var out = S.combat && S.combat.map === S.field.id ? sel.filter(function (i) { return !inFight(S.tokens[i]); }) : null;      // бой уже идёт: кто из выбранных не в нём
      box.innerHTML = '<h3>Выбрано: ' + sel.length + '</h3>' + (api.manyBlock ? api.manyBlock(sel) : '') +
        '<div class="row"><button type="button" class="btn btn-small btn-ghost" data-vi="hide">' + ic('u-eye-off') + ' Спрятать</button><button type="button" class="btn btn-small btn-ghost" data-vi="show">' + ic('u-eye') + ' Показать</button></div>' +
        '<label>Сторона<div class="seg">' + Object.keys(meta.sides).map(function (k) { return '<button type="button" data-vi-side="' + k + '">' + meta.sides[k] + '</button>'; }).join('') + '</div></label>' +
        '<div class="row">' + (S.combat ? out && out.length ? '<button type="button" class="btn btn-small" data-vtt-fight="join">' + ic('u-combat') + ' Добавить в бой' + (out.length < sel.length ? ': ' + out.length : '') + '</button>' : '' :
          '<button type="button" class="btn btn-small" data-vtt-fight="start">' + ic('u-combat') + ' Начать бой с ними</button>') + '<button type="button" class="btn btn-small btn-danger" data-vi="del">' + ic('u-trash') + ' Убрать</button></div>' +
        '<p class="vtt-enc" data-vtt-enc hidden></p>';
      encounterLine(sel);
      return;
    }
    var t = S.tokens[sel[0]], l = t.live || {}, own = t.kind === 'mon' || t.kind === 'en';
    var hp = l.max ? (l.hp + ' / ' + l.max + (l.temp ? ' (+' + l.temp + ' врем.)' : '')) : (l.hp != null ? l.hp : '—');
    var rows = [['Хиты', l.dead ? 'повержен' : hp]];
    if (t.of) rows.push(['Хозяин', t.of]);
    if (t.ac != null) rows.push(['КД', t.ac]);
    if (t.ini != null) rows.push(['Инициатива', t.ini]);
    if (!t.mv && speedText(t.speed)) rows.push(['Скорость', speedText(t.speed)]);
    if (senseText(t.sense || t.senses)) rows.push(['Чувства', senseText(t.sense || t.senses)]);
    if (l.conds && l.conds.length) rows.push(['Состояния', l.conds.map(function (c) { return c.n; }).join(', ')]);
    if (l.exh) rows.push(['Истощение', l.exh]);
    if (l.conc) rows.push(['Концентрация', l.conc]);
    var lk = t.links || {};
    box.innerHTML = '<div class="vi-head s-' + t.side + '">' + face(t) + '<div><b>' + esc(t.name) + '</b><small>' + KIND[t.kind] + ' · ' + meta.sizes[t.real || t.size] + (t.hidden ? ' · спрятан' : '') + (t.wait ? ' · номер при появлении' : '') + '</small></div></div>' +
      '<form class="vi-hp" data-vi-hp><input name="hp" placeholder="−7 урон · +5 лечение · 12" aria-label="Хиты: -7 снимает, +5 лечит, 12 ставит точное значение" autocomplete="off" inputmode="text"><button class="btn">Ок</button></form>' +
      '<dl class="vi-stats">' + rows.map(function (r) { return '<dt>' + r[0] + '</dt><dd>' + esc(r[1]) + '</dd>'; }).join('') + '</dl>' +
      (api.inspectTop ? api.inspectTop(t) : '') + (api.mountBlock ? api.mountBlock(t) : '') + moveBlock(api.lead(t)) + (api.condBlock ? api.condBlock(t) : '') + (api.inspectExtra ? api.inspectExtra(t) : '') +
      (t.note ? '<p class="vtt-muted">' + ic('u-quill') + ' ' + esc(t.note) + '</p>' : '') +
      '<div class="row">' + (lk.action ? '<a class="btn btn-small" href="' + esc(lk.action) + '">' + ic('u-action') + ' Действие</a>' : '') +
      (lk.sheet ? '<a class="btn btn-small btn-ghost" href="' + esc(lk.sheet) + '">' + ic('u-scroll') + ' ' + (t.kind === 'pc' ? 'Лист' : 'Карточка') + '</a>' : '') +
      (lk.statblock ? '<a class="btn btn-small btn-ghost" href="' + esc(lk.statblock) + '">' + ic('u-book') + ' Статблок</a>' : '') + api.tokBtn(t) + '</div>' +
      '<div class="row"><button type="button" class="btn btn-small btn-ghost" data-vi="' + (t.hidden ? 'show' : 'hide') + '">' + ic(t.hidden ? 'u-eye' : 'u-eye-off') + (t.hidden ? ' Показать' : ' Спрятать') + '</button>' +
      '<button type="button" class="btn btn-small btn-ghost" data-vi="lock" aria-pressed="' + !!t.locked + '">' + ic('u-lock') + (t.locked ? ' Снять замок' : ' Замок') + '</button>' +
      '<button type="button" class="btn btn-small btn-ghost" data-vi="notv" aria-pressed="' + !!t.tv_hide + '">' + ic('u-tv') + (t.tv_hide ? ' Вернуть на ТВ' : ' Не на ТВ') + '</button></div>' +
      '<details' + (drawInspector.more ? ' open' : '') + ' data-vi-more><summary class="vtt-muted" style="cursor: pointer; min-height: 2.4rem; display: flex; align-items: center">Ещё: сторона, размер, заметка, удалить</summary>' +
      '<label>Сторона<div class="seg">' + Object.keys(meta.sides).map(function (k) { return '<button type="button" data-vi-side="' + k + '" aria-pressed="' + (t.side === k) + '">' + meta.sides[k] + '</button>'; }).join('') + '</div></label>' +
      (api.highBlock ? api.highBlock(t, true) : '') +
      '<label>Размер<select data-vi-size>' + Object.keys(meta.sizes).map(function (k) { return '<option value="' + k + '"' + ((t.real || t.size) === k ? ' selected' : '') + '>' + meta.sizes[k] + '</option>'; }).join('') + '</select></label>' +
      (own ? '<div class="row"><label style="flex: 2 1 8rem">Имя<input type="text" data-vi-name maxlength="60" value="' + esc(t.letter || t.name) + '"></label><label style="flex: 1 1 4rem">Номер<input type="text" data-vi-label maxlength="4" value="' + esc(t.label || '') + '"></label></div>' : '') +
      '<label>Заметка Мастера <span class="vtt-muted">игроки её не видят</span><textarea data-vi-note rows="2" maxlength="500">' + esc(t.note || '') + '</textarea></label>' +
      '<div class="row"><button type="button" class="btn btn-small" data-vi="save">Сохранить</button><button type="button" class="btn btn-small btn-danger" data-vi="del">' + ic('u-trash') + ' Убрать с поля</button></div></details>';
  }
  function moveBlock(t) {
    var m = t.mv; if (!m) return '';
    var turn = m.fight && m.turn, h = '<div class="vi-move"><b>' + ic(api.wayIcon(t)) + ' ' + esc(api.moveText(t)) + '</b>' + api.waysBlock(t) + '<div class="row">';
    if (turn) h += '<button type="button" class="btn btn-small' + (m.prone ? ' btn-ghost' : '') + '" data-mv="dash">' + ic('u-dash') + ' Рывок</button>' + (m.dis ? '<span class="chip on">Отход</span>' : '<button type="button" class="btn btn-small btn-ghost" data-mv="disengage">Отход</button>');
    if (t.kind !== 'mon') h += m.prone ? '<button type="button" class="btn btn-small' + (m.fall ? ' btn-ghost' : '') + '" data-mv="stand">Встать' + (turn && m.stand ? ' (' + m.stand + ' фт.)' : '') + '</button>' : '<button type="button" class="btn btn-small btn-ghost" data-mv="prone">Упасть ничком</button>';
    h += '<button type="button" class="btn btn-small btn-ghost" data-mv="goto" data-tip="Умный путь: кратчайший в обход труднопроходимого и занятого">' + ic('u-compass') + ' Идти сюда…</button>';
    if (m.fight && !m.turn && t.kind === 'pc') h += '<button type="button" class="btn btn-small btn-ghost" data-mv="allow" aria-pressed="' + !!m.allow + '">' + (m.allow ? 'Ход вне очереди разрешён' : 'Разрешить ход сейчас') + '</button>';
    h += '</div>';
    return h + '<div class="row vtt-muted">Дальность, фт.: ' + api.ringChips(t) + '</div></div>';
  }
  panes.inspector.addEventListener('click', function (e) {
    var b = e.target.closest('[data-mv], [data-mv-mode]'), sel = api.selected(); if (!b || sel.length !== 1) return;
    var t = api.lead(S.tokens[sel[0]]); sel = [t.id];          // верхом: движение — скакуна
    if (b.dataset.mvMode) { api.post(U.token, {action: 'mode', ids: ids(sel), mode: b.dataset.mvMode}); return; }
    var k = b.dataset.mv;
    if (k === 'goto') { goTo = t.id; setPending(null); if (phone.matches) closeSide(); drawSub(); }
    else if (k === 'allow') edit(sel, {allow: t.mv && t.mv.allow ? '0' : '1'});
    else api.post(U.token, {action: k, ids: ids(sel)});
  });
  panes.inspector.addEventListener('toggle', function (e) { if (e.target.matches('[data-vi-more]')) drawInspector.more = e.target.open; }, true);
  panes.inspector.addEventListener('submit', function (e) {
    var f = e.target.closest('[data-vi-hp]'); if (!f) return;
    e.preventDefault();
    var t = S.tokens[api.selected()[0]]; if (!t || !f.hp.value.trim()) return;
    setHp(t, f.hp.value).then(function (ok) { if (ok) f.hp.value = ''; });
  });
  panes.inspector.addEventListener('click', function (e) {
    var sel = api.selected(), b = e.target.closest('[data-vi], [data-vi-side]'); if (!b || !sel.length) return;
    var t = S.tokens[sel[0]];
    if (b.dataset.viSide) { edit(sel, {side: b.dataset.viSide}); return; }
    var k = b.dataset.vi;
    if (k === 'hide') edit(sel, {hidden: '1'}); else if (k === 'show') edit(sel, {hidden: '0'});
    else if (k === 'lock') edit(sel, {locked: t.locked ? '0' : '1'}); else if (k === 'notv') edit(sel, {tv_hide: t.tv_hide ? '0' : '1'});
    else if (k === 'del') removeTokens(sel);
    else if (k === 'save') {
      var f = {note: $('[data-vi-note]', panes.inspector).value}, nm = $('[data-vi-name]', panes.inspector), lb = $('[data-vi-label]', panes.inspector);
      if (nm) { f.name = nm.value; f.label = lb.value; }
      edit(sel, f).then(function (j) { if (j && j.ok) toast('ok', 'Сохранено.'); });
    }
  });
  panes.inspector.addEventListener('change', function (e) { if (e.target.matches('[data-vi-size]')) edit(api.selected(), {size: e.target.value}); });
  api.on('select', function () { drawSub(); if (tab === 'inspector') drawInspector(); });
  api.redrawInsp = function () { if (tab === 'inspector' && !panes.inspector.contains(document.activeElement)) drawInspector(); };
  api.on('state', function () {
    api.redrawInsp();
    $('[data-vtt-undo]').disabled = !S.undo; $('[data-vtt-redo]').disabled = !S.redo;
    drawFrame();
  });

  /* ---------- вкладка «Фишки»: отряд, НПС, бестиарий, участники боя ---------- */
  function loadPalette() {
    if (!palette) panes.tokens.innerHTML = '<p class="vtt-muted">Загружаем список…</p>';
    fetch(U.palette, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) { palette = j; drawPalette(); })
      .catch(function () { panes.tokens.innerHTML = '<p class="vtt-muted">Не получилось загрузить список. Проверьте связь.</p>'; });
  }
  function mini(o) { return '<span class="mini">' + (o.img ? '<img src="' + esc(o.img) + '" alt="">' : esc((o.name || '?')[0].toUpperCase())) + '</span>'; }
  function where(o) { return o.here ? 'уже на этом поле, можно переставить' : o.else ? 'сейчас на другом поле, можно перевести сюда' : 'ещё не на поле'; }
  function drawPalette() {
    var p = palette, box = panes.tokens; if (!p) return;
    var tabs = [['party', 'Отряд'], ['npc', 'НПС'], ['mon', 'Бестиарий'], ['grp', 'Группы'], ['fight', 'Бой' + (p.combat.length ? ' (' + p.combat.length + ')' : '')]];
    var h = '<div class="seg">' + tabs.map(function (t) { return '<button type="button" data-pal-tab="' + t[0] + '" aria-pressed="' + (palTab === t[0]) + '">' + t[1] + '</button>'; }).join('') + '</div>';
    if (palTab === 'party') {
      var away = p.heroes.filter(function (x) { return !x.here; });
      h += (p.heroes.length ? '<div class="row"><button type="button" class="btn btn-small" data-pal="party">' + ic('u-users') + ' Поставить отряд строем' + (away.length && away.length < p.heroes.length ? ' (' + away.length + ')' : '') + '</button></div>' : '') +
        '<ul class="vtt-list">' + (p.heroes.map(function (x) { return '<li>' + mini(x) + '<span class="nm"><b>' + esc(x.name) + '</b><small>' + where(x) + '</small></span><button type="button" class="btn btn-small btn-ghost" data-pal-one="pc:' + x.id + '">Поставить</button></li>'; }).join('') ||
        '<li class="vtt-muted">В кампании пока нет героев.</li>') + '</ul>';
    } else if (palTab === 'npc') {
      h += '<ul class="vtt-list">' + (p.npcs.map(function (x) { return '<li>' + mini(x) + '<span class="nm"><b>' + esc(x.name) + '</b><small>' + where(x) + '</small></span><button type="button" class="btn btn-small btn-ghost" data-pal-one="npc:' + x.id + '">Поставить</button></li>'; }).join('') ||
        '<li class="vtt-muted">НПС в кампании пока нет.</li>') + '</ul>';
    } else if (palTab === 'mon') {
      var q = palQ.trim().toLowerCase(), list = p.monsters.filter(function (m) { return counts[m.ref] || !q || m.name.toLowerCase().indexOf(q) >= 0; });
      list.sort(function (a, b) { return (counts[b.ref] ? 1 : 0) - (counts[a.ref] ? 1 : 0); });
      h += '<input type="search" placeholder="Найти существо: гоблин, волк…" aria-label="Найти существо" data-pal-q value="' + esc(palQ) + '">' +
        '<ul class="vtt-list">' + list.slice(0, 40).map(function (m) {
          return '<li><span class="nm"><b>' + esc(m.name) + '</b><small>' + esc(m.size) + '. · ОП ' + esc(m.cr) + (m.xp ? ' · ' + m.xp + ' оп.' : '') + '</small></span><span class="vtt-step"><button type="button" data-pal-dec="' + esc(m.ref) + '" aria-label="Меньше">−</button><output>' +
            (counts[m.ref] || 0) + '</output><button type="button" data-pal-inc="' + esc(m.ref) + '" aria-label="Больше">+</button></span></li>';
        }).join('') + (list.length > 40 ? '<li class="vtt-muted">…ещё ' + (list.length - 40) + ', уточните поиск</li>' : '') + (list.length ? '' : '<li class="vtt-muted">Ничего не нашлось.</li>') + '</ul>' +
        '<label class="switch sw-line"><input type="checkbox" data-pal-hidden' + (drawPalette.hidden ? ' checked' : '') + '><span class="slider"></span> Поставить спрятанными (засада)</label>' +
        '<label class="switch sw-line"><input type="checkbox" data-pal-wait' + (drawPalette.wait === false ? '' : ' checked') + '><span class="slider"></span> Номер при появлении</label>';
    } else if (palTab === 'fight') {
      h += (p.combat.length ? '<div class="row"><button type="button" class="btn btn-small" data-pal="fight">' + ic('u-combat') + ' Поставить всех (' + p.combat.length + ')</button></div>' : '') +
        '<ul class="vtt-list">' + (p.combat.map(function (x) { return '<li><span class="nm"><b>' + esc(x.name) + '</b><small>участник боя без фишки</small></span><button type="button" class="btn btn-small btn-ghost" data-pal-one="cb:' + x.id + '">Поставить</button></li>'; }).join('') ||
        '<li class="vtt-muted">' + (S.combat ? 'У всех участников боя есть фишки.' : 'Бой не идёт.') + '</li>') + '</ul>';
    }
    if (palTab === 'grp') {            // группы врагов: сохранённый состав ставится одним касанием на любом поле кампании
      var nsel = api.selected().length;
      h += '<div class="row"><input type="text" maxlength="60" class="grow" data-grp-title placeholder="Название: «Засада у моста»"><button type="button" class="btn btn-small" data-grp="save"' + (nsel ? '' : ' disabled') + ' data-tip="Существа из выделенных фишек; герои и НПС в группу не входят">Сохранить выделенные' + (nsel ? ' (' + nsel + ')' : '') + '</button></div>' +
        '<ul class="vtt-list">' + ((p.groups || []).map(function (x) { return '<li><span class="nm"><b>' + esc(x.title) + '</b><small>' + esc(x.text) + (x.hidden ? ' · спрятанными' : '') + '</small></span>' +
          '<button type="button" class="btn btn-small btn-ghost" data-grp="place" data-id="' + x.id + '"' + (x.n ? '' : ' disabled') + '>Поставить</button><button type="button" class="icon-btn" data-grp="del" data-id="' + x.id + '" aria-label="Удалить группу">×</button></li>'; }).join('') ||
        '<li class="vtt-muted">Групп пока нет. Выделите на поле фишки существ и нажмите «Сохранить выделенные». Потом эту группу можно поставить одним касанием на любом поле.</li>') + '</ul>';
    }
    var total = Object.keys(counts).reduce(function (s, k) { return s + counts[k]; }, 0);
    h += '<div class="vtt-place' + (palTab === 'mon' && total ? ' on' : '') + '"><span>Выбрано: ' + total + '</span><button type="button" class="btn btn-small" data-pal="mons">Поставить на поле</button></div>';
    var keepQ = document.activeElement && document.activeElement.matches && document.activeElement.matches('[data-pal-q]');
    box.innerHTML = h;
    if (keepQ) { var i = $('[data-pal-q]', box); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }
  }
  panes.tokens.addEventListener('input', function (e) { if (e.target.matches('[data-pal-q]')) { palQ = e.target.value; drawPalette(); } });
  panes.tokens.addEventListener('change', function (e) {
    if (e.target.matches('[data-pal-hidden]')) drawPalette.hidden = e.target.checked; else if (e.target.matches('[data-pal-wait]')) drawPalette.wait = e.target.checked;
  });
  panes.tokens.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    var d = b.dataset;
    if (d.palTab) { palTab = d.palTab; drawPalette(); }
    else if (d.grp === 'save') { var ti = $('[data-grp-title]', panes.tokens); api.post(U.group, {action: 'save', ids: JSON.stringify(api.selected()), title: ti ? ti.value : ''}).then(function (j) { if (j && j.ok) { palette.groups = j.groups; drawPalette(); toast('ok', 'Группа сохранена.'); } }); }
    else if (d.grp === 'del') sure('Удалить группу? Фишки на полях останутся.', 'Удалить').then(function (ok) { if (ok) api.post(U.group, {action: 'del', id: d.id}).then(function (j) { if (j && j.ok) { palette.groups = j.groups; drawPalette(); } }); });
    else if (d.grp === 'place') { var gr = (palette.groups || []).filter(function (x) { return x.id === +d.id; })[0]; if (gr) setPending({items: gr.items.map(function (i) { return ['mon', i[0], i[1]]; }), n: gr.n, hidden: gr.hidden, wait: drawPalette.wait !== false, mons: true}); }
    else if (d.palInc) { counts[d.palInc] = Math.min(20, (counts[d.palInc] || 0) + 1); drawPalette(); }
    else if (d.palDec) { counts[d.palDec] = Math.max(0, (counts[d.palDec] || 0) - 1); if (!counts[d.palDec]) delete counts[d.palDec]; drawPalette(); }
    else if (d.palOne) { var a = d.palOne.split(':'); setPending({items: [[a[0], +a[1]]], n: 1}); }
    else if (d.pal === 'party') { var hs = palette.heroes.filter(function (x) { return !x.here; }); if (!hs.length) hs = palette.heroes; setPending({items: hs.map(function (x) { return ['pc', x.id]; }), n: hs.length}); }
    else if (d.pal === 'fight') setPending({items: palette.combat.map(function (x) { return ['cb', x.id]; }), n: palette.combat.length});
    else if (d.pal === 'mons') {
      var items = Object.keys(counts).map(function (r) { return ['mon', r, counts[r]]; }), n = items.reduce(function (s, i) { return s + i[2]; }, 0);
      setPending({items: items, n: n, hidden: !!drawPalette.hidden, wait: drawPalette.wait !== false, mons: true});
    }
  });
  function setPending(p) {
    pending = p; drawSub();
    if (p && phone.matches) closeSide();
  }
  function placePending(pt) {
    var p = pending; pending = null; drawSub();
    api.post(U.token, {action: 'add', items: JSON.stringify(p.items), x: pt.x.toFixed(1), y: pt.y.toFixed(1), hidden: p.hidden ? '1' : '0', wait: p.wait ? '1' : '0'}).then(function (j) {
      if (!j || !j.ok) return;
      if (p.mons) counts = {};
      api.select(j.ids || []);
      if (tab === 'tokens') loadPalette(); else openTab('inspector', !phone.matches);
    });
  }

  /* ---------- вкладки «Поля» и «История» ---------- */
  function drawFields() {
    panes.fields.innerHTML = '<h3>Поля кампании</h3><ul class="vtt-list">' + meta.fields.map(function (x) {
      return '<li' + (x.id === S.field.id ? ' style="background: var(--accent-faint)"' : '') + '><img class="thumb" src="' + esc(x.thumb) + '" alt="" loading="lazy"><a class="nm" href="' + esc(x.url) + '"><b>' + esc(x.title) + '</b><small>' +
        [x.folder, x.tv ? 'LIVE · ТВ' : '', x.published ? 'видят игроки' : 'скрыто', x.combat ? 'идёт бой' : ''].filter(Boolean).map(esc).join(' · ') + '</small></a></li>';
    }).join('') + '</ul><div class="row"><a class="btn btn-small btn-ghost" href="' + esc(U.library) + '">' + ic('u-grid') + ' Библиотека и новое поле</a></div>';
  }
  function loadHistory() {
    fetch(U.history, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) {
      panes.history.innerHTML = '<h3>История поля <small>последние ' + j.ops.length + '</small></h3><p class="vtt-muted">Это отмена поля: фишки и их места. Хиты и бой отменяются в логе кампании.</p><ul class="vtt-list vtt-hist">' +
        (j.ops.map(function (o) { return '<li class="' + (o.undone ? 'undone' : '') + '"><span class="nm"><b>' + esc(o.label) + '</b><small>' + esc(o.at) + (o.who ? ' · ' + esc(o.who) : '') + (o.undone ? ' · отменено' : '') + '</small></span>' +
          (o.undone ? '' : '<button type="button" class="btn btn-small btn-ghost" data-hist="' + o.id + '" data-tip="Отменить это действие и все после него">Вернуть</button>') + '</li>'; }).join('') || '<li class="vtt-muted">Пока ничего не происходило.</li>') + '</ul>';
    }).catch(function () {});
  }
  panes.history.addEventListener('click', function (e) {
    var b = e.target.closest('[data-hist]'); if (!b) return;
    sure('Вернуть поле к состоянию до этого действия? Отменятся оно и все действия после него.', 'Вернуть').then(function (ok) {
      if (ok) api.post(U.undo, {to: b.dataset.hist}).then(function (j) { if (j && j.ok) toast('info', 'Отменено действий: ' + j.count + '.'); loadHistory(); });
    });
  });

  /* ---------- вкладка «ТВ» и рамка ТВ ---------- */
  function tvPost(fields) { return api.post(U.tv, fields).then(function (j) { if (j && j.ok && j.tv) api.apply({tv: j.tv}); return j; }); }
  function drawTv() {
    var t = S.tv || {}, v = t.view || {}, cam = v.camera || 'auto', box = panes.tv;
    box.innerHTML = '<h3>' + ic('u-tv') + ' Телевизор</h3>' +
      (t.on ? '<p><b style="color: var(--red)">● LIVE</b>: это поле сейчас на телевизоре. ТВ показывает его глазами отряда, без спрятанного и закулисья.</p>' : '<p class="vtt-muted">Этого поля на телевизоре сейчас нет.</p>') +
      '<div class="row"><button type="button" class="btn' + (t.on ? ' btn-ghost' : '') + '" data-tv="' + (t.on ? 'off' : 'show') + '">' + ic('u-tv') + (t.on ? ' Убрать с ТВ' : ' Показать на ТВ') + '</button>' +
      '<button type="button" class="btn btn-ghost" data-tv="blackout" aria-pressed="' + !!t.blackout + '">' + ic(t.blackout ? 'u-eye' : 'u-eye-off') + (t.blackout ? ' Снять затемнение' : ' Затемнить ТВ') + '</button></div>' +
      (t.on ? '<div class="row"><button type="button" class="btn" data-tv="mine">' + ic('u-shape') + ' Показать мою область на ТВ</button></div>' +
        '<label>Камера<div class="seg"><button type="button" data-tv-cam="auto" aria-pressed="' + (cam === 'auto') + '">За ходом</button><button type="button" data-tv-cam="gm" aria-pressed="' + (cam === 'gm') + '">За мной</button><button type="button" data-tv-cam="fixed" aria-pressed="' + (cam === 'fixed') + '">Стоять</button></div></label>' +
        '<p class="vtt-muted">«За ходом»: в бою камера сама плывёт к тому, чей ход, а вне боя стоит там, где вы показали. «За мной»: камера держит рамку ТВ, тяните её за ярлычок «ТВ» или нажмите «Показать мою область на ТВ». Двойное касание поля включает «Смотрите сюда».</p>' +
        '<div class="row"><button type="button" class="btn btn-small btn-ghost" data-tv="closer">Ближе</button><button type="button" class="btn btn-small btn-ghost" data-tv="farther">Дальше</button><button type="button" class="btn btn-small btn-ghost" data-tv="whole">Всё поле</button></div>' + (api.tvExtra ? api.tvExtra() : '') : '') +
      '<div class="row"><a class="btn btn-small btn-ghost" href="' + esc(U.page) + '&as=tv">' + ic('u-eye') + ' Глазами игрока</a><a class="btn btn-small btn-ghost" href="' + esc(U.remote) + '">Пульт телевизора</a></div>';
  }
  function tvRect() {             // что сейчас в кадре телевизора: {cx, cy, w, h} в пикселях карты
    var t = S.tv || {}, v = t.view || {}, a = t.aspect || 16 / 9;
    if (!t.on) return null;
    if (v.mode === 'table' && t.table) {            // ТВ на столе: кадр — целые клетки от угла (ox, oy)
      var g = S.field.grid, tw = t.table.cols * g.px, th = t.table.rows * (g.py || g.px);
      return {cx: g.ox + (v.ox || 0) * g.px + tw / 2, cy: g.oy + (v.oy || 0) * (g.py || g.px) + th / 2, w: tw, h: th, table: true};
    }
    var cam = v.camera || 'auto';
    if (cam === 'auto' && S.combat && S.combat.map === S.field.id) { var c = VTT.turnCamera(S.tokens, S.combat, S.field.grid, 1080 * a, 1080); if (c) return {cx: c.x, cy: c.y, w: 1080 * a / c.z, h: 1080 / c.z}; }
    if (!v.w) return null;
    var w = v.w, h = v.h; if (w / h < a) w = h * a; else h = w / a;
    return {cx: v.cx, cy: v.cy, w: w, h: h};
  }
  var frame = null;
  function drawFrame() {
    var r = tvRect();
    if (!r) { if (frame) { frame.remove(); frame = null; } return; }
    if (!frame) { frame = document.createElement('div'); frame.className = 'vtt-tvframe'; frame.innerHTML = '<b>' + ic('u-tv') + ' ТВ</b>'; over.appendChild(frame); bindFrame(); }
    if (frame._drag) return;
    frame.style.left = (r.cx - r.w / 2) + 'px'; frame.style.top = (r.cy - r.h / 2) + 'px'; frame.style.width = r.w + 'px'; frame.style.height = r.h + 'px'; frame._r = r;
  }
  function bindFrame() {
    var h = frame.querySelector('b');
    h.addEventListener('pointerdown', function (e) { e.stopPropagation(); h.setPointerCapture(e.pointerId); frame._drag = {x: e.clientX, y: e.clientY, r: frame._r}; });
    h.addEventListener('pointermove', function (e) {
      var d = frame._drag; if (!d) return;
      d.cx = d.r.cx + (e.clientX - d.x) / pz.z; d.cy = d.r.cy + (e.clientY - d.y) / pz.z;
      frame.style.left = (d.cx - d.r.w / 2) + 'px'; frame.style.top = (d.cy - d.r.h / 2) + 'px';
    });
    h.addEventListener('pointerup', function () {
      var d = frame._drag; frame._drag = null; if (!d || d.cx == null) return;
      if (d.r.table) {                             // на столе рамка встаёт по целым клеткам
        var g = S.field.grid, dx = Math.round((d.cx - d.r.cx) / g.px), dy = Math.round((d.cy - d.r.cy) / (g.py || g.px));
        if (dx || dy) tvPost({action: 'shift', dx: dx, dy: dy}).then(drawFrame); else drawFrame();
        return;
      }
      tvPost({action: 'view', cx: d.cx.toFixed(1), cy: d.cy.toFixed(1), w: d.r.w.toFixed(1), h: d.r.h.toFixed(1), camera: 'gm'});
    });
  }
  panes.tv.addEventListener('click', function (e) {
    var b = e.target.closest('[data-tv], [data-tv-cam]'); if (!b) return;
    var t = S.tv || {}, k = b.dataset.tv, r = tvRect() || {cx: S.field.w / 2, cy: S.field.h / 2, w: S.field.w, h: S.field.h};
    if (b.dataset.tvCam) tvPost({action: 'camera', camera: b.dataset.tvCam});
    else if (k === 'show' || k === 'off') tvPost({action: k}).then(function (j) { if (j && j.ok) toast('ok', k === 'show' ? 'Поле на телевизоре.' : 'Поле убрано с телевизора.'); });
    else if (k === 'blackout') tvPost({action: 'blackout', on: t.blackout ? '0' : '1'});
    else if (k === 'mine') { var v = api.viewRect(); tvPost({action: 'view', cx: v.cx.toFixed(1), cy: v.cy.toFixed(1), w: v.w.toFixed(1), h: v.h.toFixed(1), camera: 'gm'}).then(function (j) { if (j && j.ok) toast('ok', 'ТВ показывает вашу область.'); }); }
    else if (k === 'closer' || k === 'farther') { var f = k === 'closer' ? .8 : 1.25; tvPost({action: 'view', cx: r.cx.toFixed(1), cy: r.cy.toFixed(1), w: (r.w * f).toFixed(1), h: (r.h * f).toFixed(1), camera: 'gm'}); }
    else if (k === 'whole') tvPost({action: 'view', cx: (S.field.w / 2).toFixed(1), cy: (S.field.h / 2).toFixed(1), w: S.field.w, h: S.field.h, camera: 'fixed'});
  });
  api.on('tv', function () { if (tab === 'tv') drawTv(); drawFrame(); });

  /* ---------- сложность встречи (turntables/vtt_prep.py): строка под выбранными фишками и в «Проверить поле» ---------- */
  var encKey = '';
  function encHtml(j) {
    if (!j || !j.ok || j.off || !j.text) return '';
    var who = (j.enemies || []).map(function (e) { return esc(e.name) + (e.n > 1 ? ' × ' + e.n : '') + ' (' + e.xp + ')'; }).join(', ');
    return '<b>' + ic('u-combat') + ' ' + esc(j.text) + '</b>' + (j.count ? '<small>' + who + (j.skipped ? '; без опыта: ' + j.skipped : '') + (j.heroes ? '; герои' + (j.on_field ? ' на поле' : ' кампании') + ': ' + j.heroes + ' (ур. ' + j.levels.join(', ') + ')' : '') +
      (j.heroes ? '; пороги: ' + j.thresholds.join(' / ') : '') + '</small>' : '');
  }
  function encounterLine(ids) {
    if (!ids.some(function (i) { var t = S.tokens[i]; return t && t.side === 'enemy'; })) return;
    var key = encKey = ids.slice().sort().join(',');
    fetch(U.encounter + '?ids=' + encodeURIComponent(JSON.stringify(ids)), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) {
      var el = $('[data-vtt-enc]', panes.inspector); if (!el || key !== encKey) return;
      var h = encHtml(j); el.innerHTML = h; el.hidden = !h;
    }).catch(function () {});
  }

  /* ---------- «Проверить поле» (turntables/vtt_prep.py) ---------- */
  function checkField() {
    var d = document.getElementById('vtt-check'), box = d.querySelector('[data-vtt-check]');
    box.innerHTML = '<p class="vtt-muted">Проверяем…</p>'; d.showModal();
    fetch(U.check, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) {
      var li = function (cls) { return function (s) { return '<li class="' + cls + '">' + esc(s) + '</li>'; }; };
      box.innerHTML = (j.warn.length ? '<h3>Стоит поправить <small>' + j.warn.length + '</small></h3><ul class="vtt-check warn">' + j.warn.map(li('w')).join('') + '</ul>' : '<p class="vtt-check-ok">' + ic('u-shield') + ' Замечаний нет, поле готово к игре.</p>') +
        (j.info.length ? '<h3>Полезно знать</h3><ul class="vtt-check">' + j.info.map(li('i')).join('') + '</ul>' : '') +
        (j.encounter && j.encounter.count ? '<h3>Встреча</h3><p class="vtt-enc">' + encHtml(j.encounter) + '</p>' : '') +
        '<p class="vtt-muted">На поле: фишек ' + j.counts.tokens + ', героев ' + j.counts.heroes + ', стен и дверей ' + j.counts.walls + ', источников света ' + j.counts.lights + '. Проверка ничего не меняет. «Глазами игрока» покажет поле так, как его увидят за столом.</p>';
    }).catch(function () { box.innerHTML = '<p class="vtt-muted">Не получилось проверить: нет связи.</p>'; });
  }

  /* ---------- верхняя полоса и меню «⋯» ---------- */
  var pub = $('[data-vtt-publish]');
  function publish(on) {
    api.post(U.edit, {action: 'publish', on: on ? '1' : '0'}).then(function (j) { if (j && j.ok) toast('ok', on ? 'Игроки теперь видят это поле.' : 'Поле скрыто от игроков.'); });
  }
  pub.addEventListener('change', function () { publish(pub.checked); });
  api.on('field', function (f) {
    pub.checked = !!f.published;
    var l = $('[data-vtt-publabel]'); if (l) l.textContent = f.published ? 'Скрыть от игроков' : 'Показать игрокам';
  });
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-vtt-menu]'); if (!b) return;
    var k = b.dataset.vttMenu, f = S.field, dm = b.closest('details'); if (dm) dm.open = false;
    if (k === 'publish') publish(!f.published);
    else if (k === 'wizard') wizStart();
    else if (k === 'gridcheck') { var g0 = f.grid; wizStart({px: g0.px, py: g0.py !== g0.px ? g0.py : null, ox: g0.ox, oy: g0.oy}); }
    else if (k === 'gridok') api.post(U.edit, {action: 'grid_ok'}).then(function (j) { if (j && j.ok) toast('ok', 'Сетка подтверждена.'); });
    else if (k === 'pause') pauseBtn.click();
    else if (k === 'keys') document.getElementById('vtt-keys').showModal();
    else if (k === 'check') checkField();
    else if (k === 'rename') { var d = document.getElementById('vtt-rename'), fm = d.querySelector('form'); fm.title.value = f.title; fm.folder.value = f.folder || ''; fm.hide.checked = f.veil != null; fm.alias.value = f.veil || ''; fm.hide.onchange = function () { fm.querySelector('[data-vtt-alias]').hidden = !fm.hide.checked; }; fm.hide.onchange(); d.showModal(); fm.title.focus(); }
    else if (k === 'grid') openGrid();
    else if (k === 'duplicate') sure('Сделать копию поля «' + f.title + '» с фишками существ? Герои и НПС останутся на этом поле.', 'Дублировать').then(function (ok) {
      if (ok) api.post(U.edit, {action: 'duplicate', tokens: '1'}).then(function (j) { if (j && j.url) location.href = j.url; }); });
    else if (k === 'reset') sure('Убрать с поля все фишки? Это можно вернуть отменой поля.', 'Убрать все').then(function (ok) { if (ok) api.post(U.edit, {action: 'reset'}); });
    else if (k === 'delete') sure('Удалить поле «' + f.title + '»? Фишки и история поля пропадут. Это не отменить.', 'Удалить').then(function (ok) {
      if (ok) api.post(U.edit, {action: 'delete'}).then(function (j) { if (j && j.url) location.href = j.url; }); });
  });
  $('[data-vtt-rename-go]', document).addEventListener('click', function () {
    var d = document.getElementById('vtt-rename'), fm = d.querySelector('form');
    if (!fm.title.value.trim()) { fm.title.focus(); return; }
    api.post(U.edit, {action: 'rename', title: fm.title.value, veil: 1, hide: fm.hide.checked ? 1 : 0, alias: fm.alias.value}).then(function () { return api.post(U.edit, {action: 'folder', folder: fm.folder.value}); }).then(function () { d.close(); });
  });

  /* ---------- сетка: окно «вручную» ---------- */
  function openGrid() {
    var d = document.getElementById('vtt-grid'), fm = d.querySelector('form'), g = S.field.grid, sh = S.field.grid_show || {};
    fm.type.value = g.type === 'none' ? 'none' : 'square'; fm.px.value = +g.px.toFixed(2); fm.ox.value = +g.ox.toFixed(2); fm.oy.value = +g.oy.toFixed(2); fm.ft.value = g.ft;
    fm.cols.value = Math.round(S.field.w / g.px);
    ['gm', 'pl', 'tv'].forEach(function (k) { fm['show_' + k].checked = sh[k] !== false; });
    d.showModal();
  }
  $('[data-vtt-grid-cols]', document).addEventListener('click', function () {
    var fm = document.getElementById('vtt-grid').querySelector('form'), n = +fm.cols.value;
    if (n >= 2) { fm.px.value = +(S.field.w / n).toFixed(2); fm.ox.value = 0; fm.oy.value = 0; }
  });
  $('[data-vtt-grid-go]', document).addEventListener('click', function () {
    var d = document.getElementById('vtt-grid'), fm = d.querySelector('form');
    api.post(U.edit, {action: 'grid', type: fm.type.value, px: fm.px.value, ox: fm.ox.value, oy: fm.oy.value, ft: fm.ft.value,
      show_gm: fm.show_gm.checked ? '1' : '0', show_pl: fm.show_pl.checked ? '1' : '0', show_tv: fm.show_tv.checked ? '1' : '0'}).then(function (j) { if (j && j.ok) { d.close(); toast('ok', 'Сетка сохранена.'); } });
  });

  /* ---------- мастер выравнивания сетки: угол → три клетки по диагонали → точнее;
     «Найти на картинке» (turntables/vtt_autogrid.py) сразу ведёт к шагу «точнее» с найденной сеткой ---------- */
  var loupe = $('[data-vtt-loupe]'), wizText = $('[data-vtt-wiztext]');
  var WIZ = ['', '<b>Шаг 1 из 3: угол.</b> Поставьте перекрестие на угол любой нарисованной клетки: коснитесь карты и ведите, лупа покажет точно.',
    '<b>Шаг 2 из 3: размер.</b> Отметьте угол через три клетки по диагонали от первого (квадрат 3 × 3).',
    '<b>Шаг 3 из 3: точнее.</b> Сетка легла на карту. Проверьте дальний угол: если линии ушли, потяните ближайшее пересечение на место.'];
  var WIZ_FOUND = '<b>Сетка найдена по картинке.</b> Проверьте дальний угол: если линии ушли, потяните ближайшее пересечение на место.';
  function cross(cls) { var el = document.createElement('div'); el.className = 'vtt-cross ' + cls; over.appendChild(el); return el; }
  function wizStart(found) {
    if (wiz) return;
    api.select([]); closeSide(); setPending(null);
    wiz = {step: 1, a: null, b: null, px: null, py: null, ea: cross('a'), eb: cross('b'), n: 0};
    wiz.ea.hidden = wiz.eb.hidden = true;
    root.classList.add('vtt-wiz');
    if (found) wizFound(found); else wizShow();
  }
  function wizFound(g) {           // сетка с картинки: сразу шаг 3 — Мастер проверяет дальний угол
    wiz.a = {x: g.ox, y: g.oy}; wiz.b = null; wiz.px = g.px; wiz.py = g.py || null; wiz.found = true; wiz.step = 3;
    wizShow();
  }
  function wizFind(btn) {
    btn.disabled = true; btn.textContent = 'Ищу сетку…';
    api.post(U.edit, {action: 'grid_find'}).then(function (j) {
      btn.disabled = false; btn.textContent = 'Найти на картинке';
      if (wiz && j && j.ok) wizFound(j.grid);
    });
  }
  function wizEnd() {
    if (!wiz) return;
    wiz.ea.remove(); wiz.eb.remove(); wiz = null; loupe.style.display = 'none';
    root.classList.remove('vtt-wiz'); api.setLocalGrid(null); drawSub();
  }
  function wizGrid() {
    if (wiz.step < 3) { api.setLocalGrid({type: 'none', px: api.S.field.grid.px, ox: 0, oy: 0}); return; }
    var px = wiz.px, py = wiz.py || px, mod = function (v, c) { return ((v % c) + c) % c; };
    api.setLocalGrid({type: 'square', px: px, py: py, ox: mod(wiz.a.x, px), oy: mod(wiz.a.y, py), ft: S.field.grid.ft});
  }
  function wizShow() {
    var cell = wiz.step === 3 ? wiz.px.toFixed(1).replace('.', ',') + (wiz.py ? ' × ' + wiz.py.toFixed(1).replace('.', ',') : '') : '';
    wizText.innerHTML = (wiz.step === 3 && wiz.found ? WIZ_FOUND : WIZ[wiz.step]) + (wiz.step === 3 ? ' <b>Клетка: ' + cell + ' px.</b>' : '');
    $('[data-vtt-wiz=back]').hidden = wiz.step === 1;
    $('[data-vtt-wiz=find]').hidden = wiz.step !== 1;
    $('[data-vtt-wiz=next]').textContent = wiz.step === 3 ? 'Сохранить сетку' : 'Готово';
    $('[data-vtt-wiz=next]').disabled = (wiz.step === 1 && !wiz.a) || (wiz.step === 2 && !wiz.b);
    wiz.ea.hidden = !wiz.a; wiz.eb.hidden = !wiz.b || wiz.step === 3;
    if (wiz.a) { wiz.ea.style.left = wiz.a.x + 'px'; wiz.ea.style.top = wiz.a.y + 'px'; }
    if (wiz.b) { wiz.eb.style.left = wiz.b.x + 'px'; wiz.eb.style.top = wiz.b.y + 'px'; }
    wizGrid(); drawSub();
  }
  function wizPoint(e) {
    var p = api.toMap(e.clientX, e.clientY), r = stage.getBoundingClientRect(), img = stage.querySelector('.vtt-img'), k = 3;
    p.x = Math.max(0, Math.min(S.field.w, p.x)); p.y = Math.max(0, Math.min(S.field.h, p.y));
    loupe.style.display = 'block'; loupe.style.left = (e.clientX - r.left) + 'px'; loupe.style.top = Math.max(175, e.clientY - r.top) + 'px';
    loupe.style.backgroundImage = 'url("' + (img.currentSrc || img.src) + '")';
    loupe.style.backgroundSize = (S.field.w * pz.z * k) + 'px ' + (S.field.h * pz.z * k) + 'px';
    loupe.style.backgroundPosition = (66 - p.x * pz.z * k) + 'px ' + (66 - p.y * pz.z * k) + 'px';
    if (wiz.step === 1) wiz.a = p;
    else if (wiz.step === 2) wiz.b = p;
    else {            // тянем ближайшее пересечение: размер клетки подстраивается так, чтобы оно легло под палец
      var nx = Math.round((p.x - wiz.a.x) / wiz.px), ny = Math.round((p.y - wiz.a.y) / (wiz.py || wiz.px));
      if (wiz.drag == null) wiz.drag = Math.abs(nx) >= Math.abs(ny) ? {ax: 'x', n: nx} : {ax: 'y', n: ny};
      if (Math.abs(wiz.drag.n) >= 2) {
        var v = (p[wiz.drag.ax] - wiz.a[wiz.drag.ax]) / wiz.drag.n;
        if (v >= 4 && v <= 2000) { if (wiz.py && wiz.drag.ax === 'y') wiz.py = v; else wiz.px = v; }      // у растянутой картинки клетка по осям своя
      }
    }
    wizShow();
  }
  function wizDown(e) {
    if (e.target.closest('.vtt-ui')) return;
    wiz.n++; if (wiz.n > 1) { wiz.pid = null; loupe.style.display = 'none'; return; }       // второй палец — это масштаб, не точка
    wiz.pid = e.pointerId; wiz.drag = null; wizPoint(e);
  }
  function wizMove(e) { if (wiz.pid === e.pointerId) wizPoint(e); }
  function wizUp(e) { wiz.n = Math.max(0, wiz.n - 1); if (wiz.pid === e.pointerId) { wiz.pid = null; loupe.style.display = 'none'; } }
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-vtt-wiz]'); if (!b || !wiz) return;
    var k = b.dataset.vttWiz;
    if (k === 'cancel') { wizEnd(); return; }
    if (k === 'find') { wizFind(b); return; }
    if (k === 'back') {
      if (wiz.found) { wiz.step = 1; wiz.a = wiz.b = wiz.py = null; wiz.found = false; }        // найденная сетка: назад — к ручному выравниванию
      else { wiz.step--; if (wiz.step === 1) wiz.b = null; }
      wizShow(); return;
    }
    if (wiz.step === 1 && wiz.a) wiz.step = 2;
    else if (wiz.step === 2 && wiz.b) {
      var px = (Math.abs(wiz.b.x - wiz.a.x) + Math.abs(wiz.b.y - wiz.a.y)) / 6;
      if (px < 4) { toast('error', 'Точки слишком близко. Отметьте угол через три клетки по диагонали.'); return; }
      wiz.px = px; wiz.step = 3;
    } else if (wiz.step === 3) {
      var a = wiz.a, p = wiz.px, py = wiz.py; wizEnd();
      api.post(U.edit, {action: 'grid', type: 'square', px: p.toFixed(3), py: py ? py.toFixed(3) : null, ox: a.x.toFixed(2), oy: a.y.toFixed(2)}).then(function (j) {
        if (j && j.ok) toast('ok', 'Сетка выровнена: клетка ' + p.toFixed(1).replace('.', ',') + ' px.');
      });
      return;
    }
    wizShow();
  });

  /* ---------- бой на поле ---------- */
  var fightDlg = document.getElementById('vtt-fight');
  function fightOpen() {
    var sel = api.selected(), list = (sel.length ? sel : Object.keys(S.tokens).map(Number)).map(function (i) { return S.tokens[i]; }).filter(function (t) { return !(t.live && t.live.dead); });
    if (!list.length) { toast('info', 'На поле нет фишек. Сначала поставьте отряд и врагов («Фишки»).'); return; }
    var order = {pc: 0, npc: 1};
    list.sort(function (a, b) { return (order[a.kind] != null ? order[a.kind] : 2) - (order[b.kind] != null ? order[b.kind] : 2) || a.id - b.id; });
    $('[data-vtt-fight-list]', fightDlg).innerHTML = list.map(function (t) {
      return '<li><label class="switch" style="flex: 1"><input type="checkbox" value="' + t.id + '" checked><span class="slider"></span> <span class="nm"><b>' + esc(t.name) + '</b><small>' + KIND[t.kind] +
        (t.live && t.live.max ? ' · хиты ' + t.live.hp + ' / ' + t.live.max : '') + (t.hidden ? ' (спрятан: игроки не увидят его в порядке ходов)' : '') + '</small></span></label></li>';
    }).join('');
    fightDlg.showModal(); fightScale();
  }
  // шкала сложности (static/combat-setup.js): отмеченные в окне враги против отмеченных героев
  var fightAsk = 0;
  function fightScale() {
    var n = ++fightAsk, box = $('[data-vtt-fight-diff]', fightDlg), on = [].map.call(fightDlg.querySelectorAll('[data-vtt-fight-list] input:checked'), function (i) { return +i.value; });
    fetch(U.encounter + '?fight=1&ids=' + encodeURIComponent(JSON.stringify(on)), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) {
      if (n === fightAsk && window.fightScale) window.fightScale(box, j && j.scale);
    }).catch(function () {});
  }
  $('[data-vtt-fight-list]', fightDlg).addEventListener('change', fightScale);
  $('[data-vtt-fight-go]', fightDlg).addEventListener('click', function () {
    var list = [].map.call(fightDlg.querySelectorAll('[data-vtt-fight-list] input:checked'), function (i) { return +i.value; });
    if (!list.length) { toast('error', 'Отметьте хотя бы одного участника.'); return; }
    api.post(U.combat, {action: 'start', ids: ids(list), turn_limit: fightDlg.querySelector('[name=turn_limit]').value}).then(function (j) {
      if (j && j.ok) { fightDlg.close(); api.select([]); toast('ok', 'Бой начат. Игроки вписывают свою инициативу, вы вписываете врагам («Отряд → Бой»).'); }
    });
  });
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-vtt-fight]'); if (!b) return;
    var k = b.dataset.vttFight;
    if (k === 'start') fightOpen();
    else if (k === 'join') { b.disabled = true; api.post(U.combat, {action: 'join', ids: ids(api.selected())}).then(function (j) { b.disabled = false; if (j && j.ok) api.redrawInsp(); }); }           // окно «Инициатива» откроется само
    else if (k === 'place') { var v = api.viewRect(); api.post(U.combat, {action: 'place', x: v.cx.toFixed(1), y: v.cy.toFixed(1)}).then(function (j) { if (j && j.ok) toast('ok', 'Бой идёт на этом поле: участники получили фишки.'); }); }
    else if (k === 'next' || k === 'prev') { b.disabled = true; raw(U.combat_form, turnForm(k)).then(function () { setTimeout(function () { b.disabled = false; }, 400); }); }
  });
  api.on('combat', function (c) {
    var here = c && c.map === S.field.id;
    $('[data-vtt-fight=start]').hidden = !!c && !here; $('[data-vtt-fight=place]').hidden = !c || here;
    var idle = $('[data-vtt-idle]'); if (idle) idle.textContent = c && !here ? 'Бой идёт без этого поля.' : 'Выделите фишки участников или начните бой со всеми на поле.';
    if (c && c.waiting && here) { var s = $('[data-vtt-strip] .vs-round'); if (s) s.insertAdjacentHTML('beforeend', '<span class="hide-s">&emsp;</span><a href="' + esc(U.party) + '#combat">ждём инициативу: ' + c.waiting + '</a>'); }
    drawFrame();
  });
  api.on('refused', function (j) { if (j && j.code === 'gone') api.poll('full'); });
  api.on('ruler', function (on) { if (on && tool !== 'select') setTool('select', true); });
  api.on('view', function () {});

  /* ---------- запуск ---------- */
  api.redrawSub = drawSub;
  setTool('select');
  if (!phone.matches) openTab('inspector', true);
  api.emit('combat', S.combat); api.emit('field', S.field); api.emit('tv', S.tv || {});
  $('[data-vtt-undo]').disabled = !S.undo; $('[data-vtt-redo]').disabled = !S.redo;
  try {
    if (!localStorage.getItem('vtt-tips')) { localStorage.setItem('vtt-tips', '1'); toast('info', 'Тяните фишку, чтобы переставить. Долгое нажатие на поле ставит указку, двойное включает «Смотрите сюда».'); }
  } catch (_) {}
};
