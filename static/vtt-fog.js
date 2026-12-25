/* Поле, фаза 3 — ручной туман в браузере (для Мастера, игрока и ТВ; вызывается из static/vtt.js как VTTFog(api)).
   Туман — список операций «открыть / закрыть фигуру» (S.fog.ops): рисуется на холсте внутри карты — под фишками, над картинкой.
   У игроков и на ТВ — сплошной, с мягким краем; у Мастера — полупрозрачный со штриховкой, черновик — золотой штриховкой.
   Инструмент «Туман» (только Мастер): комнаты, прямоугольник, многоугольник, круг, кисть; «Открыть игрокам · N», «Как увидят».
   Сервер — turntables/vtt_fog.py; фигуры — static/vtt-geom.js (inShape, fogClosed). */
window.VTTFog = function (api) {
  'use strict';
  var G = window.VTTGeom, S = api.S, root = api.root, stage = api.stage, U = api.urls, esc = api.esc, ic = api.ic, toast = api.toast;
  var GM = api.mode === 'gm', VIEW = api.mode === 'tv' || root.dataset.as === 'tv';
  var cv = stage.querySelector('canvas.vtt-fog'), cvd = stage.querySelector('canvas.vtt-fogd'), lines = stage.querySelector('.vtt-lines'), over = api.over;
  var NS = 'http://www.w3.org/2000/svg', k = 1, preview = false, lastKey = '';
  function fog() { return S.fog || {mode: 'none', ops: []}; }
  function grid() { return api.grid(); }
  function sure(text, yes) { return window.sure ? window.sure(text, yes) : Promise.resolve(confirm(text)); }

  /* ---------- отрисовка ---------- */
  function path(ctx, s) {
    ctx.beginPath();
    if (s.t === 'all') ctx.rect(-10, -10, S.field.w + 20, S.field.h + 20);
    else if (s.t === 'rect') ctx.rect(s.x, s.y, s.w, s.h);
    else if (s.t === 'circle') ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
    else if (s.t === 'poly') { s.p.forEach(function (q, i) { if (i) ctx.lineTo(q[0], q[1]); else ctx.moveTo(q[0], q[1]); }); ctx.closePath(); }
    else if (s.t === 'cells') s.c.forEach(function (c) { ctx.rect(s.ox + c[0] * s.px, s.oy + c[1] * s.py, s.px, s.py); });
  }
  function paint(c, ops, fill) {          // закрытое — закрашено, открытое — прозрачно
    var ctx = c.getContext('2d');
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = 'source-over'; ctx.clearRect(0, 0, c.width, c.height);
    ctx.fillStyle = fill; ctx.fillRect(0, 0, c.width, c.height);
    ctx.setTransform(k, 0, 0, k, 0, 0);
    ops.forEach(function (o) {
      ctx.globalCompositeOperation = o.op === 'show' ? 'destination-out' : 'source-over';
      ctx.fillStyle = o.op === 'show' ? '#000' : fill; path(ctx, o.s); ctx.fill();
    });
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = 'source-over';
  }
  function hatch(color, bg) {
    var p = document.createElement('canvas'); p.width = p.height = 16;
    var x = p.getContext('2d');
    if (bg) { x.fillStyle = bg; x.fillRect(0, 0, 16, 16); }
    x.strokeStyle = color; x.lineWidth = 3; x.beginPath(); x.moveTo(-4, 12); x.lineTo(12, -4); x.moveTo(4, 20); x.lineTo(20, 4); x.stroke();
    return cv.getContext('2d').createPattern(p, 'repeat');
  }
  /* туман «по зрению»: готовая картинка с сервера (прозрачно — видно, полупрозрачно — сумрак и исследованное, черно — не видели) */
  var visImg = null, visUrl = '', visWant = '';
  function loadVis(url) {
    if (!url || url === visWant) return; visWant = url;
    var im = new Image();
    im.onload = function () { if (visWant === url) { visImg = im; visUrl = url; draw(true); } };       // пока новая не пришла — на экране прежняя
    im.onerror = function () { if (visWant === url) visWant = ''; };
    im.src = url;
  }
  function isVision(f) { return f.mode === 'vision' || f.mode === 'both'; }
  function draw(force) {
    var f = fog(), w = S.field.w, h = S.field.h, key = JSON.stringify([f.mode, f.ops, w, h, preview, (f.vis || {}).url, visUrl]);
    if (key === lastKey && !force) return; lastKey = key;
    k = Math.min(1, 2048 / Math.max(w, h));
    [cv, cvd].forEach(function (c) { var cw = Math.ceil(w * k), ch = Math.ceil(h * k); if (c.width !== cw || c.height !== ch) { c.width = cw; c.height = ch; } });
    var on = f.mode !== 'none';
    cv.style.display = on ? '' : 'none'; cvd.style.display = on && GM && !VIEW && !preview ? '' : 'none';
    root.classList.toggle('vtt-fogged', on);
    if (!on) return;
    var solid = !GM || VIEW || preview;
    cv.classList.toggle('solid', solid);
    cv.style.filter = solid && !api.reduced() ? 'blur(' + (grid().px / 5).toFixed(1) + 'px)' : '';
    if (isVision(f)) {
      loadVis((f.vis || {}).url);
      var ctx = cv.getContext('2d');
      ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalCompositeOperation = 'source-over'; ctx.clearRect(0, 0, cv.width, cv.height);
      if (visImg) { ctx.imageSmoothingEnabled = true; ctx.globalAlpha = solid ? 1 : .5; ctx.drawImage(visImg, 0, 0, cv.width, cv.height); ctx.globalAlpha = 1; }
      else if (solid) { ctx.fillStyle = '#07060a'; ctx.fillRect(0, 0, cv.width, cv.height); }           // сначала туман, потом картинка
      cv.style.filter = solid && !api.reduced() ? 'blur(' + (grid().px / 12).toFixed(1) + 'px)' : '';
      if (solid || f.mode === 'vision') { cvd.getContext('2d').clearRect(0, 0, cvd.width, cvd.height); return; }
    } else if (solid) { paint(cv, f.ops, '#07060a'); return; }
    else paint(cv, f.ops, hatch('rgba(190, 170, 230, .28)', 'rgba(22, 14, 34, .52)'));
    // черновик: там, где вид у Мастера и у игроков различается, — золотая штриховка
    var pub = document.createElement('canvas'); pub.width = cv.width; pub.height = cv.height;
    paint(pub, f.ops.filter(function (o) { return !o.draft; }), '#000');
    var all = document.createElement('canvas'); all.width = cv.width; all.height = cv.height;
    paint(all, f.ops, '#000');
    var d = cvd.getContext('2d');
    d.globalCompositeOperation = 'source-over'; d.clearRect(0, 0, cvd.width, cvd.height); d.drawImage(pub, 0, 0);
    d.globalCompositeOperation = 'xor'; d.drawImage(all, 0, 0);
    d.globalCompositeOperation = 'source-in'; d.fillStyle = hatch('rgba(240, 198, 116, .95)', 'rgba(240, 198, 116, .2)'); d.fillRect(0, 0, cvd.width, cvd.height);
    d.globalCompositeOperation = 'source-over';
  }
  api.fogClosed = function (x, y, pub) { var f = fog(); return f.mode !== 'none' && G.fogClosed(pub ? f.ops.filter(function (o) { return !o.draft; }) : f.ops, x, y); };

  if (!GM || VIEW) { api.on('state', function () { draw(); }); api.on('field', function () { draw(true); }); draw(true); return; }

  /* ================= дальше — только Мастер ================= */
  var shape = 'rooms', act = 'show', size = 2, asRoom = false, cur = null, poly = null;
  var bar = root.querySelector('[data-vtt-fogbar]'), roomBox = document.createElementNS(NS, 'g'), roomLabels = document.createElement('div'), prev = document.createElementNS(NS, 'g');
  roomBox.setAttribute('class', 'vtt-rooms'); prev.setAttribute('class', 'vtt-fogprev'); lines.appendChild(roomBox); lines.appendChild(prev);
  roomLabels.className = 'vtt-roomlabels'; over.appendChild(roomLabels);
  function post(fields) { return api.post(U.fog, fields); }
  function on() { return api.tool && api.tool() === 'fog'; }
  function shapeEl(s, cls) {
    var el;
    if (s.t === 'rect') { el = document.createElementNS(NS, 'rect'); el.setAttribute('x', s.x); el.setAttribute('y', s.y); el.setAttribute('width', s.w); el.setAttribute('height', s.h); }
    else if (s.t === 'circle') { el = document.createElementNS(NS, 'circle'); el.setAttribute('cx', s.x); el.setAttribute('cy', s.y); el.setAttribute('r', s.r); }
    else if (s.t === 'cells') { el = document.createElementNS(NS, 'path'); el.setAttribute('d', s.c.map(function (c) { return 'M' + (s.ox + c[0] * s.px) + ' ' + (s.oy + c[1] * s.py) + 'h' + s.px + 'v' + s.py + 'h' + (-s.px) + 'z'; }).join('')); }
    else { el = document.createElementNS(NS, s.open ? 'polyline' : 'polygon'); el.setAttribute('points', s.p.map(function (q) { return q[0] + ',' + q[1]; }).join(' ')); }
    el.setAttribute('class', cls); return el;
  }
  function drawRooms() {
    var f = fog(), show = f.mode !== 'none' && (on() || root.classList.contains('vtt-rooms-on'));
    roomBox.innerHTML = ''; roomLabels.innerHTML = '';
    if (!show) return;
    (f.rooms || []).forEach(function (r) {
      var c = G.shapeCenter(r.s), closed = G.fogClosed(f.ops, c[0], c[1]), pub = G.fogClosed(f.ops.filter(function (o) { return !o.draft; }), c[0], c[1]);
      roomBox.appendChild(shapeEl(r.s, 'vroom' + (closed ? '' : ' open') + (closed !== pub ? ' draft' : '')));
      var lab = document.createElement('span'); lab.className = 'vroom-label' + (closed ? '' : ' open'); lab.style.left = c[0] + 'px'; lab.style.top = c[1] + 'px';
      lab.innerHTML = '<b>' + esc(r.name) + '</b><small>' + (closed !== pub ? 'черновик: ' : '') + (closed ? 'закрыта' : 'открыта') + '</small>' +
        (on() && shape === 'rooms' ? '<button type="button" class="vtt-ui-btn" data-room-del="' + r.id + '" aria-label="Убрать комнату «' + esc(r.name) + '»">×</button>' : '');
      roomLabels.appendChild(lab);
    });
  }
  function drawBar() {
    var f = fog(), n = f.drafts || 0;
    if (!bar) return;
    bar.hidden = !(n && f.mode !== 'none');
    if (!n) bar.innerHTML = '';
    if (n) bar.innerHTML = '<button type="button" class="btn" data-fog="send">' + ic('u-eye') + ' Открыть игрокам (' + n + ')</button>' +
      '<button type="button" class="btn btn-ghost" data-fog="look" aria-pressed="' + preview + '">' + (preview ? 'Так увидят игроки' : 'Как увидят') + '</button>' +
      '<button type="button" class="btn btn-ghost" data-fog="discard">Отменить черновик</button>';
  }
  /* подпанель инструмента — её рисует static/vtt-tools.js, спрашивая api.subFor */
  api.subFor = function (tool) {
    if (tool !== 'fog') return null;
    var f = fog(), L = f.light || {};
    var modeSel = '<label class="vtt-sel">' + ic('u-fog') + ' Туман <select data-fog-mode>' + [['none', 'Нет'], ['manual', 'Ручной'], ['vision', 'По зрению'], ['both', 'По зрению + ручной']].map(function (o) {
      return '<option value="' + o[0] + '"' + (o[0] === f.mode ? ' selected' : '') + '>' + o[1] + '</option>'; }).join('') + '</select></label>';
    var memory = '<label class="switch"><input type="checkbox" data-fog-explore' + (L.explore === false ? '' : ' checked') + '><span class="slider"></span> Помнить исследованное</label>' +
      '<button type="button" class="btn btn-small btn-ghost" data-fog="forget">Сбросить исследованное</button>';
    if (f.mode === 'none') return modeSel + '<span class="btn btn-small btn-ghost" style="cursor: default">Поле видно целиком</span>';
    if (f.mode === 'vision') return modeSel + memory + '<span class="btn btn-small btn-ghost" style="cursor: default">Открывается то, что видят герои. Свет и чувства настраиваются в инструменте «Свет»</span>';
    var seg = function (items, curv, attr) { return '<div class="seg">' + items.map(function (i) { return '<button type="button" ' + attr + '="' + i[0] + '" aria-pressed="' + (i[0] === curv) + '">' + i[1] + '</button>'; }).join('') + '</div>'; };
    var h = modeSel + seg([['rooms', 'Комнаты'], ['rect', 'Прямоуг.'], ['poly', 'Многоуг.'], ['circle', 'Круг'], ['brush', 'Кисть']], shape, 'data-fog-shape');
    if (shape !== 'rooms') h += seg([['show', 'Открывать'], ['hide', 'Закрывать']], act, 'data-fog-act');
    if (shape === 'brush') h += '<span class="vtt-step"><button type="button" data-fog="smaller" aria-label="Кисть меньше">−</button><output>' + size + '</output><button type="button" data-fog="bigger" aria-label="Кисть больше">+</button></span>';
    if (shape === 'rect' || shape === 'poly') h += '<label class="switch"><input type="checkbox" data-fog-room' + (asRoom ? ' checked' : '') + '><span class="slider"></span> Как комнату</label>';
    if (poly) h += '<button type="button" class="btn btn-small" data-fog="polydone">Готово (' + poly.length + ')</button><button type="button" class="btn btn-small btn-ghost" data-fog="polyno">Отмена</button>';
    h += '<button type="button" class="btn btn-small btn-ghost" data-fog="all">Открыть всё</button><button type="button" class="btn btn-small btn-ghost" data-fog="none">Закрыть всё</button>' +
      ((f.rooms || []).length ? '<label class="switch" data-tip="Герой вошёл в обведённую комнату, и она открылась целиком. Закрытую рукой комнату сайт сам не откроет, пока герой в ней стоит"><input type="checkbox" data-fog-auto' + (f.auto ? ' checked' : '') + '><span class="slider"></span> Открывать, когда вошли</label>' : '') +
      '<label class="switch"><input type="checkbox" data-fog-instant' + (f.instant ? ' checked' : '') + '><span class="slider"></span> Открывать сразу</label>' + (f.mode === 'both' ? memory : '');
    if (shape === 'rooms') h += '<span class="btn btn-small btn-ghost" style="cursor: default">' + ((f.rooms || []).length ? 'Коснитесь комнаты, чтобы открыть или закрыть её' : 'Комнат пока нет: обведите «Прямоуг.» или «Многоуг.» с галочкой «Как комнату»') + '</span>';
    return h;
  };
  api.toolBlocksPan = function (tool) { return tool === 'fog' && shape !== 'rooms' && (fog().mode === 'manual' || fog().mode === 'both'); };
  function refresh() { draw(); drawRooms(); drawBar(); if (api.redrawSub) api.redrawSub(); }

  /* ---------- рисование фигур ---------- */
  function corner(e, free) {             // точка привязывается к пересечению линий сетки
    var p = api.toMap(e.clientX, e.clientY), g = grid();
    if (free || g.type !== 'square') return [Math.round(p.x), Math.round(p.y)];
    return [g.ox + Math.round((p.x - g.ox) / g.px) * g.px, g.oy + Math.round((p.y - g.oy) / (g.py || g.px)) * (g.py || g.px)];
  }
  function showPrev(s) { prev.innerHTML = ''; if (s) prev.appendChild(shapeEl(s, 'vfog-prev ' + (asRoom && shape !== 'brush' && shape !== 'circle' ? 'room' : act))); }
  function brushCells(e) {
    var g = grid(), p = api.toMap(e.clientX, e.clientY), px = g.type === 'none' ? 70 : g.px, py = g.type === 'none' ? 70 : (g.py || g.px), ox = g.type === 'none' ? 0 : g.ox, oy = g.type === 'none' ? 0 : g.oy;
    var cx = Math.floor((p.x - ox) / px - (size - 1) / 2 + .0001), cy = Math.floor((p.y - oy) / py - (size - 1) / 2 + .0001);
    cur.px = px; cur.py = py; cur.ox = ox; cur.oy = oy;
    for (var i = 0; i < size; i++) for (var j = 0; j < size; j++) { var key = (cx + i) + ',' + (cy + j); if (!cur.seen[key]) { cur.seen[key] = 1; cur.cells.push([cx + i, cy + j]); } }
    showPrev({t: 'cells', px: px, py: py, ox: ox, oy: oy, c: cur.cells});
  }
  function finish(s) {
    showPrev(null);
    if (asRoom && (s.t === 'rect' || s.t === 'poly')) { askRoom(s); return; }
    post({action: 'op', op: act, shape: JSON.stringify(s)});
  }
  var roomDlg = document.getElementById('vtt-room'), pendingRoom = null;
  function askRoom(s) {
    pendingRoom = s;
    var f = roomDlg.querySelector('form'); f.name.value = 'Комната ' + ((fog().rooms || []).length + 1);
    roomDlg.showModal(); f.name.focus(); f.name.select();
  }
  if (roomDlg) roomDlg.querySelector('[data-vtt-room-go]').addEventListener('click', function () {
    var f = roomDlg.querySelector('form'); if (!pendingRoom) return;
    post({action: 'room_add', name: f.name.value, shape: JSON.stringify(pendingRoom)}).then(function (j) { if (j && j.ok) { roomDlg.close(); pendingRoom = null; shape = 'rooms'; refresh(); toast('ok', 'Комната обведена. Коснитесь её, чтобы открыть.'); } });
  });
  stage.addEventListener('pointerdown', function (e) {
    if (!on() || fog().mode === 'none' || fog().mode === 'vision' || e.target.closest('.vtt-ui, .vtt-over button') || shape === 'rooms' || shape === 'poly') return;
    if (cur) { cur.two = true; showPrev(null); return; }             // второй палец — масштаб: фигуру бросаем
    cur = {pid: e.pointerId, a: corner(e, e.shiftKey), cells: [], seen: {}};
    if (shape === 'brush') brushCells(e);
  });
  stage.addEventListener('pointermove', function (e) {
    if (!cur || cur.pid !== e.pointerId || cur.two) return;
    if (shape === 'brush') { brushCells(e); return; }
    var b = corner(e, e.shiftKey || shape === 'circle');
    cur.s = shape === 'rect' ? {t: 'rect', x: Math.min(cur.a[0], b[0]), y: Math.min(cur.a[1], b[1]), w: Math.abs(b[0] - cur.a[0]), h: Math.abs(b[1] - cur.a[1])}
      : {t: 'circle', x: cur.a[0], y: cur.a[1], r: Math.round(Math.hypot(b[0] - cur.a[0], b[1] - cur.a[1]))};
    showPrev(cur.s);
  });
  function up(e) {
    if (!cur || cur.pid !== e.pointerId) return;
    var d = cur; cur = null;
    if (d.two || e.type !== 'pointerup') { showPrev(null); return; }
    if (shape === 'brush') { if (d.cells.length) finish({t: 'cells', px: d.px, py: d.py, ox: d.ox, oy: d.oy, c: d.cells}); return; }
    if (d.s && ((d.s.t === 'rect' && d.s.w >= 4 && d.s.h >= 4) || (d.s.t === 'circle' && d.s.r >= 4))) finish(d.s); else showPrev(null);
  }
  stage.addEventListener('pointerup', up); stage.addEventListener('pointercancel', up);
  function polyDone() {
    var p = poly; poly = null; showPrev(null);
    if (p && p.length >= 3) finish({t: 'poly', p: p}); else if (p) toast('info', 'Многоугольнику нужны хотя бы три точки.');
    if (api.redrawSub) api.redrawSub();
  }
  api.extTap = function (tool, pt, e, dbl) {
    if (tool !== 'fog') return false;
    var f = fog(); if (f.mode === 'none' || f.mode === 'vision') return true;
    if (shape === 'poly') {
      var c = corner(e, e.shiftKey);
      if (poly && poly.length >= 3 && (dbl || Math.hypot(c[0] - poly[0][0], c[1] - poly[0][1]) < grid().px * .4)) { polyDone(); return true; }
      poly = (poly || []).concat([c]);
      showPrev({t: 'poly', p: poly, open: true}); if (api.redrawSub) api.redrawSub();
      return true;
    }
    if (shape === 'rooms') {
      var hit = (f.rooms || []).filter(function (r) { return G.inShape(r.s, pt.x, pt.y); }).pop();
      if (hit) post({action: 'room', id: hit.id}); else toast('info', (f.rooms || []).length ? 'Здесь нет комнаты.' : 'Комнат пока нет: обведите «Прямоуг.» или «Многоуг.» с галочкой «Как комнату».');
    }
    return true;
  };
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-fog], [data-fog-shape], [data-fog-act], [data-room-del]'); if (!b) return;
    var d = b.dataset;
    if (d.roomDel) { sure('Убрать комнату? Туман при этом не изменится.', 'Убрать').then(function (ok) { if (ok) post({action: 'room_del', id: d.roomDel}); }); return; }
    if (d.fogShape) { shape = d.fogShape; poly = null; showPrev(null); }
    else if (d.fogAct) act = d.fogAct;
    else if (d.fog === 'smaller') size = Math.max(1, size - 1); else if (d.fog === 'bigger') size = Math.min(5, size + 1);
    else if (d.fog === 'polydone') { polyDone(); return; } else if (d.fog === 'polyno') { poly = null; showPrev(null); }
    else if (d.fog === 'forget') sure('Сбросить исследованное? Всё, что отряд видел раньше и не видит сейчас, снова закроется.', 'Сбросить').then(function (ok) { if (ok) api.post(U.light, {action: 'reset_explored'}); });
    else if (d.fog === 'all' || d.fog === 'none') {
      var live = fog().instant && (S.tv || {}).on, go = function () { post({action: d.fog}); };
      if (d.fog === 'all' && live) sure('Открыть всё поле? Оно сейчас на телевизоре, игроки сразу увидят всю карту.', 'Открыть всё').then(function (ok) { if (ok) go(); }); else go();
    }
    else if (d.fog === 'send') { preview = false; post({action: 'send'}).then(function (j) { if (j && j.ok) toast('ok', 'Туман открыт игрокам.'); }); }
    else if (d.fog === 'discard') { preview = false; post({action: 'discard'}); }
    else if (d.fog === 'look') { preview = !preview; draw(true); if (preview) setTimeout(function () { if (preview) { preview = false; refresh(); } }, 5000); }
    refresh();
  });
  root.addEventListener('change', function (e) {
    if (e.target.matches('[data-fog-room]')) { asRoom = e.target.checked; }
    else if (e.target.matches('[data-fog-explore]')) api.post(U.light, {action: 'global', explore: e.target.checked ? '1' : '0'});
    else if (e.target.matches('[data-fog-mode]')) {
      var mode = e.target.value, go = function () { post({action: 'mode', mode: mode}).then(function (j) { if (j && j.ok) toast('ok', {none: 'Туман выключен: поле видно целиком.', manual: 'Ручной туман: открываете вы.', vision: 'Туман по зрению: открывается то, что видят герои.', both: 'Туман по зрению, и вы можете открывать вручную.'}[mode]); refresh(); }); };
      if (mode === 'none') sure('Выключить туман на этом поле? Игроки и телевизор увидят поле целиком. Открытое и закрытое запомнится.', 'Выключить').then(function (ok) { if (ok) go(); else refresh(); }); else go();
    }
    else if (e.target.matches('[data-fog-auto]')) post({action: 'auto', on: e.target.checked ? '1' : '0'});
    else if (e.target.matches('[data-fog-instant]')) post({action: 'instant', on: e.target.checked ? '1' : '0'});
  });
  document.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && e.code === 'KeyS' && !document.querySelector('dialog[open]')) { e.preventDefault(); if ((fog().drafts || 0) > 0) post({action: 'send'}).then(function (j) { if (j && j.ok) toast('ok', 'Туман открыт игрокам.'); }); }
    else if (e.code === 'Escape' && poly) { poly = null; showPrev(null); if (api.redrawSub) api.redrawSub(); }
  });
  api.on('state', refresh); api.on('field', function () { draw(true); drawRooms(); }); api.on('tool', function () { poly = null; cur = null; showPrev(null); drawRooms(); });
  draw(true); drawRooms(); drawBar();
};
