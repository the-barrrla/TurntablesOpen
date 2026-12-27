/* Поле, фаза 6б — рисунки, надписи и метки в браузере (вызывается из static/vtt.js как VTTDraw(api)):
   рисунки видят те, кому они адресованы (всем, только мне, только Мастеру) — и телевизор, если «всем»; «на минуту» гаснут сами.
   Режим «Рисунок»: перо, стрелка, круг, надпись, метка, ластик; четыре цвета чернил, толщина. Игроку рисование доступно, если
   Мастер разрешил; метки игрок ставит всегда. Метка — значок с карточкой: заметка, начало статьи вики, «Открыть статью».
   У фишки НПС в панели Мастера — «В сцену». Сервер — turntables/vtt_draw.py; линии — static/sketch.js. */
window.VTTDraw = function (api) {
  'use strict';
  var K = window.Sketch, S = api.S, root = api.root, stage = api.stage, U = api.urls, ic = api.ic, esc = api.esc, toast = api.toast, over = api.over;
  var GM = api.mode === 'gm', TV = api.mode === 'tv', VIEW = TV || root.dataset.as === 'tv', EDIT = GM && !VIEW;
  var NS = 'http://www.w3.org/2000/svg';
  var INK = {gold: '#ffd24a', red: '#ff5d4a', blue: '#55c2ff', white: '#ffffff'};
  var ICONS = [['place', 'Место', 'u-pin'], ['star', 'Важное', 'u-flag'], ['danger', 'Опасность', 'u-skull'], ['question', 'Загадка', 'u-question'], ['loot', 'Добыча', 'u-chest'], ['note', 'Заметка', 'u-quill'], ['door', 'Проход', 'u-door'], ['camp', 'Привал', 'u-home']];
  var layer = document.createElementNS(NS, 'svg'); layer.setAttribute('class', 'vtt-draws'); layer.setAttribute('aria-hidden', 'true');
  var tokens = stage.querySelector('.vtt-tokens'); tokens.parentNode.insertBefore(layer, tokens);
  var pinBox = document.createElement('div'); pinBox.className = 'vtt-pins'; over.appendChild(pinBox);
  var card = document.createElement('div'); card.className = 'vtt-ui vtt-pincard'; card.hidden = true; stage.appendChild(card);
  var bar = document.createElement('div'); bar.className = 'vtt-ui vtt-drawbar'; bar.hidden = true; stage.appendChild(bar);
  var mode = false, tool = 'pen', color = 'gold', width = 4, vis = 'all', ttl = '0', text = '', font = '', pd = null, live = null, got = Date.now(), key = '', openPin = null;
  function post(f) { return api.post(U.draw, f); }
  function draws() { return S.draws || []; }
  function pins() { return S.pins || []; }
  function canDraw() { return EDIT || (!GM && !VIEW && (S.field.rules || {}).draw); }
  function on() { return mode && !VIEW; }
  function el(tag, attrs) { var e = document.createElementNS(NS, tag); Object.keys(attrs).forEach(function (k) { e.setAttribute(k, attrs[k]); }); return e; }
  function shapeEl(d) {
    var a = {'class': 'vd' + (d.vis && d.vis !== 'all' ? ' private' : ''), stroke: INK[d.color] || INK.gold, 'stroke-width': d.w || 4, 'data-id': d.id || ''};
    if (d.t === 'path') { a.d = K.pathD(d.g.p); return el('path', a); }
    if (d.t === 'arrow') { a.d = K.arrowD(d.g.a, d.g.b, 10 + (d.w || 4) * 3); return el('path', a); }
    if (d.t === 'circle') { a.cx = d.g.x; a.cy = d.g.y; a.r = d.g.r; return el('circle', a); }
    var t = el('text', {'class': 'vd-text' + (d.vis && d.vis !== 'all' ? ' private' : ''), x: d.g.x, y: d.g.y, fill: INK[d.color] || INK.gold, 'font-size': 14 + (d.w || 4) * 3, 'data-id': d.id || ''}); t.textContent = d.text || '';
    if (d.font && window.MapFonts) { MapFonts.add([d.font]); MapFonts.load([d.font.id]); t.style.fontFamily = MapFonts.stack(d.font.id); if (!d.font.b) t.style.fontWeight = 400; }        // жирного в шрифте нет — подделка грязная
    return t;
  }
  function alive(d) { return d.left == null || d.left - (Date.now() - got) / 1000 > 0; }
  function draw(force) {
    var list = draws().filter(alive), k = JSON.stringify([list.map(function (d) { return d.id; }), pins(), live, openPin, on()]);
    if (k === key && !force) return; key = k;
    layer.setAttribute('viewBox', '0 0 ' + S.field.w + ' ' + S.field.h);
    layer.innerHTML = '';
    list.forEach(function (d) { layer.appendChild(shapeEl(d)); });
    if (live) layer.appendChild(shapeEl(live));
    pinBox.innerHTML = pins().map(function (p) {
      return '<button type="button" class="vpin k-' + p.ik + (p.vis === 'gm' ? ' hid' : p.vis === 'self' ? ' own' : '') + (openPin === p.id ? ' sel' : '') + '" style="left:' + p.x + 'px;top:' + p.y + 'px" data-pin="' + p.id + '" aria-label="' + esc(p.title) + '"' + (TV ? ' disabled' : '') + '>' +
        ic(p.icon) + '<span>' + esc(p.title) + '</span></button>';
    }).join('');
    root.classList.toggle('vtt-draw-on', on());
  }
  setInterval(function () { if (draws().some(function (d) { return d.left != null; })) draw(); }, 1000);

  /* ---------- карточка метки ---------- */
  function pinCard() {
    var p = openPin != null ? pins().filter(function (x) { return x.id === openPin; })[0] : null;
    card.hidden = !p; if (!p) { card.innerHTML = ''; return; }
    var own = EDIT || p.mine;
    card.innerHTML = '<div class="va-head"><b>' + ic(p.icon) + ' ' + esc(p.title) + '</b>' + (p.vis === 'gm' ? '<span class="chip">скрыта от игроков</span>' : p.vis === 'self' ? '<span class="chip">только мне</span>' : '') +
      '<button type="button" class="icon-btn" data-pc="x" aria-label="Закрыть">×</button></div>' +
      (p.note ? '<p>' + esc(p.note) + '</p>' : '') + (p.excerpt ? '<p class="vtt-muted">' + esc(p.excerpt) + '…</p>' : '') +
      (p.who && !p.mine && (GM || p.who !== 'Мастер') ? '<p class="vtt-muted">Поставил: ' + esc(p.who) + '</p>' : '') +
      '<div class="row">' + (p.href ? '<a class="btn btn-small" href="' + esc(p.href) + '">' + ic('u-book') + ' Открыть статью</a>' : '') +
      (p.handout ? '<a class="btn btn-small" href="' + esc(p.handout.url) + '">' + ic('u-scroll') + ' Показать материал «' + esc(p.handout.title) + '»…</a>' : '') +
      (own ? '<button type="button" class="btn btn-small btn-ghost" data-pc="edit">' + ic('u-edit') + ' Изменить</button><button type="button" class="btn btn-small btn-ghost" data-pc="del">' + ic('u-trash') + ' Убрать</button>' : '') + '</div>';
  }
  var dlg = document.createElement('dialog'); dlg.className = 'modal vtt-secdlg'; document.body.appendChild(dlg);
  var pinAt = null, pinEdit = null;
  function pinDialog(p, at) {
    pinEdit = p || null; pinAt = at || null;
    var v = p ? p.vis : (EDIT ? 'all' : 'all');
    dlg.innerHTML = '<h2>' + ic('u-pin') + ' ' + (p ? 'Метка' : 'Новая метка') + '</h2><form class="vtt-secform">' +
      '<label>Название <input name="title" maxlength="75" value="' + esc(p ? p.title : '') + '" placeholder="Алтарь"></label>' +
      '<label>Заметка <textarea name="note" rows="2" maxlength="500">' + esc(p ? p.note : '') + '</textarea></label>' +
      '<label>Значок <select name="icon">' + ICONS.map(function (i) { return '<option value="' + i[0] + '"' + (p && p.ik === i[0] ? ' selected' : '') + '>' + i[1] + '</option>'; }).join('') + '</select></label>' +
      '<label>Статья вики (точное название, необязательно) <input name="article" maxlength="150" value="' + esc(p && p.article ? p.article : '') + '"></label>' +
      (EDIT ? '<label>Материал (необязательно) <select name="handout"><option value="0">— нет —</option>' + (S.mats || []).map(function (h) { return '<option value="' + h.id + '"' + (p && p.handout && p.handout.id === h.id ? ' selected' : '') + '>' + esc(h.title) + '</option>'; }).join('') + '</select></label>' : '') +
      '<label>Кому видна <select name="vis">' + (EDIT ? '<option value="all">Всем</option><option value="gm"' + (v === 'gm' ? ' selected' : '') + '>Только мне (скрыта от игроков)</option>' : '<option value="all">Всем</option><option value="self"' + (v === 'self' ? ' selected' : '') + '>Только мне</option>') + '</select></label>' +
      '</form><div class="row" style="justify-content: flex-end; margin-top: .8em"><button type="button" class="btn btn-ghost" data-pd="x">Отмена</button><button type="button" class="btn" data-pd="ok">' + (p ? 'Сохранить' : 'Поставить') + '</button></div>';
    dlg.showModal(); dlg.querySelector('[name=title]').focus();
  }
  dlg.addEventListener('click', function (e) {
    var b = e.target.closest('[data-pd]'); if (!b) return;
    if (b.dataset.pd === 'x') { dlg.close(); return; }
    var f = dlg.querySelector('form'), d = {title: f.title.value, note: f.note.value, icon: f.icon.value, article: f.article.value, vis: f.vis.value};
    if (f.handout) d.handout = f.handout.value;
    if (pinEdit) { d.action = 'pin_edit'; d.id = pinEdit.id; } else { d.action = 'pin_add'; d.x = pinAt[0]; d.y = pinAt[1]; }
    post(d).then(function (j) { if (j && j.ok) { dlg.close(); if (j.id) openPin = j.id; draw(true); pinCard(); } });
  });

  /* ---------- плашка режима ---------- */
  function seg(items, curv, attr) { return '<div class="seg">' + items.map(function (i) { return '<button type="button" ' + attr + '="' + i[0] + '" aria-pressed="' + (String(i[0]) === String(curv)) + '"' + (i[2] ? ' style="' + i[2] + '"' : '') + '>' + i[1] + '</button>'; }).join('') + '</div>'; }
  function drawBar() {
    bar.hidden = !on(); if (bar.hidden) { bar.innerHTML = ''; return; }
    if (bar.contains(document.activeElement) && document.activeElement.matches('input')) return;
    var tools = canDraw() ? [['pen', 'Перо'], ['arrow', 'Стрелка'], ['circle', 'Круг'], ['text', 'Надпись'], ['pin', 'Метка'], ['erase', 'Ластик']] : [['pin', 'Метка']];
    if (!canDraw()) tool = 'pin';
    var h = '<div class="va-head"><b>' + ic('u-brush') + ' Рисунок</b><button type="button" class="icon-btn" data-db="off" aria-label="Выйти из рисования">×</button></div>' + seg(tools, tool, 'data-dt');
    if (canDraw() && tool !== 'pin' && tool !== 'erase') {
      h += '<div class="row">' + seg(Object.keys(INK).map(function (k) { return [k, '●', 'color:' + INK[k]]; }), color, 'data-dc') + seg([[2, 'тонко'], [4, 'средне'], [8, 'жирно']], width, 'data-dw') + '</div>' +
        '<div class="row">' + seg([['all', 'Всем'], [EDIT ? 'gm' : 'self', 'Только мне']], vis, 'data-dv') + seg([['60', 'На минуту'], ['0', 'Насовсем']], ttl, 'data-dl') + '</div>';
      if (tool === 'text') h += '<div class="vd-words"><label>Надпись <input data-dtext maxlength="100" value="' + esc(text) + '" placeholder="Обрыв 30 фт."></label>' + (EDIT && window.MapFontPick ? '<div class="ml-l"><span>Шрифт</span>' + MapFontPick.button(font, 'Как на сайте') + '</div>' : '') + '</div><p class="vtt-muted">Впишите текст и коснитесь поля.</p>';
    }
    if (tool === 'pin') h += '<p class="vtt-muted">Коснитесь поля, чтобы поставить метку с названием и заметкой.</p>';
    if (tool === 'erase') h += '<p class="vtt-muted">Коснитесь рисунка, чтобы убрать его' + (EDIT ? ' (любой)' : ' (свой)') + '.</p>';
    if (canDraw()) h += '<div class="row"><button type="button" class="btn btn-small btn-ghost" data-db="mine">Убрать мои рисунки</button>' + (EDIT ? '<button type="button" class="btn btn-small btn-ghost" data-db="all">Убрать все рисунки</button>' : '') + '</div>';
    bar.innerHTML = h;
  }
  function setMode(v) {
    mode = v; pd = null; live = null;
    root.querySelectorAll('[data-vtt-act=draw]').forEach(function (b) { b.setAttribute('aria-pressed', v ? 'true' : 'false'); });
    draw(true); drawBar();
  }
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-pin], [data-pc], [data-db], [data-dt], [data-dc], [data-dw], [data-dv], [data-dl], [data-vtt-act=draw], [data-npc-scene]'); if (!b || TV) return;
    var d = b.dataset;
    if (d.vttAct) { setMode(!mode); if (mode && api.rulerOn && api.rulerOn()) api.setRuler(false); return; }
    if (d.npcScene) {                 // «В сцену» у фишки НПС: существующий маршрут сайта
      var fd = new FormData(); fd.set('csrf_token', root.dataset.csrf); fd.set('place', d.place);
      fetch('/npc/' + d.npcScene + '/scene', {method: 'POST', body: fd, credentials: 'same-origin', redirect: 'manual', headers: {'X-Requested-With': 'fetch'}})
        .then(function () { toast('ok', d.place === 'scene' ? 'НПС в сцене: он на «Отряде» и на телевизоре «Сцена».' : 'НПС убран из сцены.'); api.poll(); }).catch(function () { toast('error', 'Не получилось. Проверьте связь.'); });
      return;
    }
    if (d.pin) { if (on() && tool === 'erase') return; openPin = openPin === +d.pin ? null : +d.pin; draw(true); pinCard(); return; }
    if (d.pc) {
      var p = pins().filter(function (x) { return x.id === openPin; })[0];
      if (d.pc === 'x') openPin = null;
      else if (d.pc === 'edit' && p) pinDialog(p);
      else if (d.pc === 'del' && p) { openPin = null; post({action: 'del', id: p.id}); }
      draw(true); pinCard(); return;
    }
    if (d.dt) tool = d.dt; else if (d.dc) color = d.dc; else if (d.dw) width = +d.dw; else if (d.dv) vis = d.dv; else if (d.dl) ttl = d.dl;
    else if (d.db === 'off') { setMode(false); if (EDIT && api.setTool) api.setTool('select'); return; }
    else if (d.db === 'mine' || d.db === 'all') post({action: 'clear', scope: d.db});
    drawBar();
  });
  bar.addEventListener('input', function (e) { if (e.target.matches('[data-dtext]')) text = e.target.value; });
  bar.addEventListener('click', function (e) { if (e.target.closest('[data-mf-font]')) MapFontPick.open({value: font, text: text, none: 'Как на сайте', done: function (id) { font = id; drawBar(); }}); });

  /* ---------- рисование ---------- */
  function mp(e) { var p = api.toMap(e.clientX, e.clientY); return [Math.round(p.x * 10) / 10, Math.round(p.y * 10) / 10]; }
  function nearest(p) {
    var lim = 14 / api.pz.z, best = null;
    draws().filter(alive).forEach(function (d) {
      if (!(EDIT || d.mine)) return;
      var dist = d.t === 'path' ? K.dist(p, d.g.p) : d.t === 'arrow' ? K.segDist(p, d.g.a, d.g.b) : d.t === 'circle' ? Math.abs(Math.hypot(p[0] - d.g.x, p[1] - d.g.y) - d.g.r) : Math.hypot(p[0] - d.g.x, p[1] - d.g.y) / 2;
      if (dist < lim) { lim = dist; best = d; }
    });
    return best;
  }
  stage.addEventListener('pointerdown', function (e) {
    if (!on() || e.button > 0 || e.target.closest('.vtt-ui, .vtt-over button, .vt')) return;
    if (pd) { pd.two = true; live = null; draw(true); return; }
    var p = mp(e);
    pd = {pid: e.pointerId, a: p, pts: [p], moved: false};
    if (tool === 'pen' && canDraw()) { live = {t: 'path', g: {p: [p, p]}, color: color, w: width}; draw(true); }
  });
  stage.addEventListener('pointermove', function (e) {
    if (!pd || pd.pid !== e.pointerId || pd.two || !canDraw()) return;
    var p = mp(e); pd.moved = pd.moved || Math.hypot(p[0] - pd.a[0], p[1] - pd.a[1]) > 4 / api.pz.z;
    if (tool === 'pen') { var last = pd.pts[pd.pts.length - 1]; if (Math.hypot(p[0] - last[0], p[1] - last[1]) > 2 / api.pz.z) pd.pts.push(p); live = {t: 'path', g: {p: pd.pts}, color: color, w: width}; }
    else if (tool === 'arrow') live = {t: 'arrow', g: {a: pd.a, b: p}, color: color, w: width};
    else if (tool === 'circle') live = {t: 'circle', g: {x: pd.a[0], y: pd.a[1], r: Math.hypot(p[0] - pd.a[0], p[1] - pd.a[1])}, color: color, w: width};
    else return;
    draw(true);
  });
  function pEnd(e) {
    if (!pd || pd.pid !== e.pointerId) return;
    var d = pd, l = live; pd = null; live = null;
    if (d.two || e.type !== 'pointerup') { draw(true); return; }
    var f = null;
    if (tool === 'pin') { pinDialog(null, d.a); draw(true); return; }
    if (tool === 'erase') { var hit = nearest(d.a); if (hit) post({action: 'del', id: hit.id}); draw(true); return; }
    if (!canDraw()) { draw(true); return; }
    if (tool === 'text') { if (!text.trim()) { toast('info', 'Сначала впишите текст надписи.'); draw(true); return; } f = {t: 'text', g: JSON.stringify({x: d.a[0], y: d.a[1]}), text: text, font: font}; }
    else if (l && d.moved) f = {t: l.t, g: JSON.stringify(l.t === 'path' ? {p: K.simplify(d.pts, 1.5 / api.pz.z).slice(0, 400)} : l.g)};
    if (!f) { draw(true); return; }
    f.action = 'add'; f.color = color; f.w = width; f.vis = vis; f.ttl = ttl;
    S.draws = draws().concat([Object.assign({id: 'tmp', mine: true, vis: vis}, l || {t: 'text', g: {x: d.a[0], y: d.a[1]}, text: text, color: color, w: width, font: font ? MapFonts.get(font) : null})]);        // сразу на экране; сервер подтвердит
    draw(true);
    post(f).then(function (j) { if (!j || !j.ok) api.poll('full'); });
  }
  stage.addEventListener('pointerup', pEnd); stage.addEventListener('pointercancel', pEnd);
  if (!VIEW) {
    var prevPan = api.canPan, prevLong = api.noLongPress;
    api.canPan = function (e) { return !on() && (!prevPan || prevPan(e)); };
    api.noLongPress = function () { return on() || (prevLong ? prevLong() : false); };
  }
  if (EDIT) {
    api.on('tool', function (t) { if ((t === 'draw') !== mode) setMode(t === 'draw'); });
    var prevIns = api.inspectExtra;
    api.inspectExtra = function (t) {             // фишка НПС: «В сцену» — существующее «нигде / в сцене / в отряде»
      var h = prevIns ? prevIns(t) : '';
      if (t.kind !== 'npc' || !t.key) return h;
      var id = t.key.split(':')[1];
      return h + '<div class="row"><button type="button" class="btn btn-small btn-ghost" data-npc-scene="' + id + '" data-place="scene">' + ic('u-users') + ' В сцену</button><button type="button" class="btn btn-small btn-ghost" data-npc-scene="' + id + '" data-place="none">Из сцены</button></div>';
    };
  }
  api.on('state', function () { got = Date.now(); if (openPin != null && !pins().some(function (p) { return p.id === openPin; })) openPin = null; draw(); pinCard(); });
  api.on('field', function () { draw(true); drawBar(); });
  draw(true); drawBar(); pinCard();
};
