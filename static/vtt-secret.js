/* Поле, фаза 8 — скрытое и предметы в браузере (вызывается из static/vtt.js как VTTSecret(api), после света):
   ловушки, тайники, улики и рычаги на поле. Игрок видит только показанное всем и то, что заметил его герой (мягкая обводка);
   рычаг и тайник рядом со своей фишкой он может нажать и открыть. У Мастера — инструмент «Тайное»: провести по клеткам —
   поставить объект, касание значка — карточка (Сл, текст для заметивших, эффект ловушки, содержимое тайника, связи рычага,
   «кто заметил», «Показать всем»), «Засада». Сервер — turntables/vtt_secret.py. */
window.VTTSecret = function (api) {
  'use strict';
  var G = window.VTTGeom, S = api.S, root = api.root, stage = api.stage, U = api.urls, ic = api.ic, esc = api.esc, toast = api.toast, over = api.over;
  var GM = api.mode === 'gm', TV = api.mode === 'tv', VIEW = TV || root.dataset.as === 'tv', EDIT = GM && !VIEW;
  var NS = 'http://www.w3.org/2000/svg';
  var KIND = {trap: 'Ловушка', cache: 'Тайник', clue: 'Улика', lever: 'Рычаг'}, ICON = {trap: 'u-trap', cache: 'u-chest', clue: 'u-search', lever: 'u-lever'};
  var WORD = {armed: 'взведена', sprung: 'сработала', off: 'разряжена', closed: 'закрыт', open: 'открыт', up: 'не нажат', down: 'нажат'};
  var COINS = [['pp', 'пм'], ['gp', 'зм'], ['ep', 'эм'], ['sp', 'см'], ['cp', 'мм']];
  var zones = document.createElementNS(NS, 'g'); zones.setAttribute('class', 'vtt-seczones'); stage.querySelector('.vtt-lines').appendChild(zones);
  var box = document.createElement('div'); box.className = 'vtt-secrets'; over.appendChild(box);
  function post(f) { return api.post(U.secret, f); }
  function list() { return S.secrets || []; }
  function byId(id) { return list().filter(function (o) { return o.id === id; })[0] || null; }
  function grid() { return api.grid(); }
  function center(o) { var g = grid(), x = 0, y = 0; o.cells.forEach(function (c) { var p = G.cellCenter(g, c); x += p[0]; y += p[1]; }); return [x / o.cells.length, y / o.cells.length]; }
  function cellPath(g, c) { var p = G.cellCenter(g, c), w = g.px / 2, h = (g.py || g.px) / 2; return 'M' + (p[0] - w) + ' ' + (p[1] - h) + 'h' + (2 * w) + 'v' + (2 * h) + 'h' + (-2 * w) + 'z'; }
  var key = '', paint = null;
  function draw(force) {
    var g = grid(), k = JSON.stringify([list(), g.px, g.ox, g.oy, g.type, paint && paint.cells.length]);
    if (k === key && !force) return; key = k;
    zones.innerHTML = '';
    var h = '';
    if (g.type !== 'none') list().forEach(function (o) {
      var hid = EDIT && o.vis === 'gm', cls = 'k-' + o.k + (hid ? ' hid' : '') + (o.mine ? ' mine' : '') + (o.state ? ' st-' + o.state : '');
      var el = document.createElementNS(NS, 'path'); el.setAttribute('d', o.cells.map(function (c) { return cellPath(g, c); }).join('')); el.setAttribute('class', 'vsz ' + cls); zones.appendChild(el);
      var p = center(o), tip = esc((o.name || KIND[o.k]) + (function (x) { x = x.filter(Boolean); return x.length ? ' (' + x.join(', ') + ')' : ''; })([WORD[o.state] || '', hid ? 'игроки не видят' : '', o.mine ? 'видите только вы' : '']));
      h += '<button type="button" class="vsec ' + cls + '" style="left:' + p[0] + 'px;top:' + p[1] + 'px" data-sec="' + o.id + '" aria-label="' + tip + '" data-tip="' + tip + '"' + (VIEW ? ' disabled' : '') + '>' + ic(ICON[o.k]) + '</button>';
    });
    if (paint && paint.cells.length) { var pe = document.createElementNS(NS, 'path'); pe.setAttribute('d', paint.cells.map(function (c) { return cellPath(g, c); }).join('')); pe.setAttribute('class', 'vsz prev'); zones.appendChild(pe); }
    box.innerHTML = h;
  }

  /* ---------- игрок: касание значка ---------- */
  if (!GM && !VIEW) root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-sec]'), o = b && byId(+b.dataset.sec); if (!o) return;
    if (o.k === 'lever') post({action: 'pull', id: o.id}).then(function (j) { if (j && j.ok) toast('ok', 'Рычаг «' + o.name + '»: ' + ((j.words || []).join(', ') || 'ничего не произошло') + '.'); });
    else if (o.k === 'cache' && o.state !== 'open') post({action: 'open', id: o.id}).then(function (j) { if (j && j.ok) toast(j.locked ? 'info' : 'ok', j.locked ? 'Заперто. Мастер видит, что вы пробуете открыть.' : 'Открыто. Найденное лежит в общей добыче отряда.'); });
    else toast('info', (o.name || KIND[o.k]) + (WORD[o.state] ? ' (' + WORD[o.state] + ')' : '') + (o.text ? ': ' + o.text : '') + '.');
  });
  if (!EDIT) { api.on('state', function () { draw(); }); api.on('field', function () { draw(true); }); draw(true); return; }

  /* ================= дальше — только Мастер: инструмент «Тайное» ================= */
  var kind = 'trap', linking = null, cur = null, preset = null;      // preset — ловушка с карточки ширмы: осталось провести по клеткам
  function on() { return api.tool && api.tool() === 'secret'; }
  function sure(text, yes) { return window.sure ? window.sure(text, yes) : Promise.resolve(confirm(text)); }
  var dlg = document.createElement('dialog'); dlg.className = 'modal vtt-secdlg'; dlg.id = 'vtt-secret'; document.body.appendChild(dlg);
  function field(label, html) { return '<label>' + label + ' ' + html + '</label>'; }
  function seenText(o) {
    var yes = (o.seen || []).filter(function (x) { return x.ok; }), no = (o.seen || []).filter(function (x) { return !x.ok; });
    if (!yes.length && !no.length) return o.id ? 'Пока никто не проверялся. Проверка пройдёт, когда герой впервые увидит это место не дальше 30 футов.' : '';
    return (yes.length ? 'Заметили: ' + yes.map(function (x) { return esc(x.n) + ' (' + x.v + ')'; }).join(', ') + '. ' : '') + (no.length ? 'Не заметили: ' + no.map(function (x) { return esc(x.n) + ' (' + x.v + ')'; }).join(', ') + '.' : '');
  }
  function openDlg(o) {                 // o — существующий объект или заготовка нового ({k, cells})
    cur = o;
    var isNew = !o.id, k = o.k, st = o.state || '';
    var h = '<h2>' + ic(ICON[k]) + ' ' + KIND[k] + (isNew ? ': новая запись' : '') + '</h2><form class="vtt-secform">' +
      field('Название', '<input name="name" maxlength="75" value="' + esc(o.name || '') + '" placeholder="' + KIND[k] + '">') +
      '<div class="row">' + field('Сл заметить', '<input name="dc" type="number" min="0" max="40" inputmode="numeric" value="' + (o.dc || '') + '" placeholder="не проверять">') +
      field('Чем', '<select name="find"><option value="per">пассивное Восприятие</option><option value="inv"' + (o.find === 'inv' ? ' selected' : '') + '>пассивный Анализ</option></select>') +
      '<label class="switch sw-line"><input type="checkbox" name="vis"' + (o.vis === 'all' ? ' checked' : '') + '><span class="slider"></span> Видят все</label></div>' +
      field('Что видит заметивший (уйдёт ему тайным посланием)', '<textarea name="text" rows="2" maxlength="750" placeholder="Плита чуть выше соседних">' + esc(o.text || '') + '</textarea>');
    if (k === 'trap') h += field('Эффект (подсказка вам, когда сработает)', '<textarea name="effect" rows="2" maxlength="360" placeholder="спасбросок Ловкости Сл 15, 2к10 колющего">' + esc(o.effect || '') + '</textarea>') +
      field('Что происходит (видите только вы)', '<textarea name="note" rows="' + (o.note ? 4 : 2) + '" maxlength="1450" placeholder="Плита опускается, из стен летят дротики">' + esc(o.note || '') + '</textarea>') +
      '<div class="row">' + field('Сл обезвредить', '<input name="dc_disarm" type="number" min="0" max="40" inputmode="numeric" value="' + (o.dc_disarm || '') + '">') +
      '<label class="switch sw-line"><input type="checkbox" name="stop"' + (o.stop === false ? '' : ' checked') + '><span class="slider"></span> Останавливает фишку</label></div>' +
      '<p class="muted small">Сл и урон по опасности (Руководство Мастера): помеха — Сл 10–11, 1к10 на 1–4 уровнях; опасная — 12–15, 2к10; смертельная — 16–20, 4к10.</p>';
    if (k === 'cache') h += '<div class="row"><label class="switch sw-line"><input type="checkbox" name="locked"' + (o.locked ? ' checked' : '') + '><span class="slider"></span> Заперт</label>' +
      field('Сл взлома', '<input name="dc_pick" type="number" min="0" max="40" inputmode="numeric" value="' + (o.dc_pick || '') + '">') + '</div>' +
      '<div class="row vtt-coins">' + COINS.map(function (c) { return field(c[1], '<input name="c_' + c[0] + '" type="number" min="0" inputmode="numeric" value="' + (((o.coins || {})[c[0]]) || '') + '">'); }).join('') + '</div>' +
      field('Предметы, по одному в строке («Зелье лечения ×2»)', '<textarea name="items" rows="3" data-max-rows="30" placeholder="Зелье лечения ×2">' + esc((o.items || []).map(function (i) { return i[0] + (i[1] > 1 ? ' ×' + i[1] : ''); }).join('\n')) + '</textarea>') +
      '<p class="muted small">При открытии содержимое уходит в общую «Добычу» отряда.</p>';
    if (k === 'lever' && !isNew) h += '<div class="vtt-links"><b>Связи рычага</b>' + ((o.links || []).length ? '<ul>' + o.links.map(function (l, i) { return '<li>' + esc(l.text || l.t) + ' <button type="button" class="linkbtn danger" data-sd="unlink" data-i="' + i + '">убрать</button></li>'; }).join('') + '</ul>' : '<p class="muted small">Связей пока нет.</p>') +
      '<div class="row"><button type="button" class="btn btn-small btn-ghost" data-sd="link">Связать: показать на поле…</button>' + (api.selected().length ? '<button type="button" class="btn btn-small btn-ghost" data-sd="linktok">Показать выбранные фишки (' + api.selected().length + ')</button>' : '') + '</div></div>';
    if (k === 'lever' && isNew) h += '<p class="muted small">Связи (дверь, свет, комната тумана, спрятанные фишки, ловушка) добавляются после сохранения, в карточке рычага.</p>';
    if (!isNew) {
      var states = {trap: ['armed', 'sprung', 'off'], cache: ['closed', 'open'], lever: ['up', 'down']}[k] || [];
      if (states.length) h += '<div class="row"><div class="seg">' + states.map(function (s) { return '<button type="button" data-sd-state="' + s + '" aria-pressed="' + (s === st) + '">' + WORD[s] + '</button>'; }).join('') + '</div>' +
        (k === 'lever' ? '<button type="button" class="btn btn-small" data-sd="pull">Нажать рычаг</button>' : k === 'cache' && st !== 'open' ? '<button type="button" class="btn btn-small" data-sd="open">Открыть — в добычу</button>' : '') + '</div>';
      h += '<p class="muted small">' + seenText(o) + '</p><div class="row"><button type="button" class="btn btn-small btn-ghost" data-sd="check">Проверить сейчас</button><button type="button" class="btn btn-small btn-ghost" data-sd="forget">Забыть, кто заметил</button>' +
        '<button type="button" class="btn btn-small btn-danger" data-sd="del">' + ic('u-trash') + ' Удалить</button></div>';
    }
    h += '</form><div class="row" style="justify-content: flex-end; margin-top: .8em"><button type="button" class="btn btn-ghost" data-sd="close">Закрыть</button><button type="button" class="btn" data-sd="save">' + (isNew ? 'Поставить' : 'Сохранить') + '</button></div>';
    dlg.innerHTML = h;
    if (!dlg.open) dlg.showModal();
  }
  function formData() {
    var f = dlg.querySelector('form'), d = {};
    ['name', 'dc', 'find', 'text', 'effect', 'note', 'dc_disarm', 'dc_pick', 'items'].forEach(function (n) { if (f.elements[n]) d[n] = f.elements[n].value; });
    COINS.forEach(function (c) { var el = f.elements['c_' + c[0]]; if (el) d['c_' + c[0]] = el.value || '0'; });
    ['stop', 'locked'].forEach(function (n) { if (f.elements[n]) d[n] = f.elements[n].checked ? '1' : '0'; });
    d.vis = f.elements.vis.checked ? 'all' : 'gm';
    return d;
  }
  dlg.addEventListener('click', function (e) {
    var b = e.target.closest('[data-sd], [data-sd-state]'); if (!b || !cur) return;
    var a = b.dataset.sd, o = cur, done = function (j) { if (j && j.ok) { var fresh = byId(o.id); if (fresh && dlg.open) openDlg(fresh); } };
    if (b.dataset.sdState) { post({action: 'edit', id: o.id, state: b.dataset.sdState}).then(done); return; }
    if (a === 'close') { dlg.close(); cur = null; }
    else if (a === 'save') {
      var d = formData();
      if (o.id) { d.action = 'edit'; d.id = o.id; } else { d.action = 'add'; d.kind = o.k; d.cells = JSON.stringify(o.cells); }
      post(d).then(function (j) { if (j && j.ok) { dlg.close(); cur = null; preset = null; if (api.redrawSub) api.redrawSub(); toast('ok', o.id ? 'Сохранено.' : KIND[o.k] + ': на поле. Игроки её не видят, пока не заметят или вы не покажете.'); } });
    }
    else if (a === 'del') sure('Убрать «' + (o.name || KIND[o.k]) + '» с поля? Это можно вернуть отменой поля.', 'Убрать').then(function (ok) { if (ok) post({action: 'del', id: o.id}).then(function (j) { if (j && j.ok) { dlg.close(); cur = null; } }); });
    else if (a === 'check') post({action: 'check', id: o.id}).then(done);
    else if (a === 'forget') post({action: 'forget', id: o.id}).then(done);
    else if (a === 'pull') post({action: 'pull', id: o.id}).then(function (j) { if (j && j.ok) toast('ok', 'Рычаг: ' + ((j.words || []).join(', ') || 'ничего не произошло') + '.'); done(j); });
    else if (a === 'open') post({action: 'open', id: o.id}).then(function (j) { if (j && j.ok) toast('ok', 'Открыто, содержимое ушло в общую добычу.'); done(j); });
    else if (a === 'unlink') post({action: 'link_del', id: o.id, i: b.dataset.i}).then(done);
    else if (a === 'linktok') post({action: 'link_add', id: o.id, t: 'tokens', ids: JSON.stringify(api.selected())}).then(done);
    else if (a === 'link') { linking = o.id; dlg.close(); cur = null; if (api.redrawSub) api.redrawSub(); toast('info', 'Коснитесь двери, источника света, комнаты тумана или ловушки, чтобы связать с ними рычаг.'); }
  });
  dlg.addEventListener('close', function () { cur = null; });

  /* подпанель и касания (цепочка: туман → стены → свет → тайное) */
  var prevSub = api.subFor, prevPan = api.toolBlocksPan, prevTap = api.extTap;
  api.subFor = function (tool) {
    if (tool !== 'secret') return prevSub ? prevSub(tool) : null;
    if (linking != null) return '<span class="btn btn-small btn-ghost" style="cursor: default">Связь рычага: коснитесь двери, света, комнаты тумана или ловушки</span><button type="button" class="btn btn-small" data-sx="nolink">Готово</button>';
    var n = api.selected().length;
    if (preset) return '<span class="btn btn-small btn-ghost" style="cursor: default">' + ic('u-trap') + ' «' + esc(preset.name) + '»: проведите по клеткам, где она спрятана</span><button type="button" class="btn btn-small btn-ghost" data-sx="nopreset">Не ставить</button>';
    return '<div class="seg">' + Object.keys(KIND).map(function (k) { return '<button type="button" data-sk="' + k + '" aria-pressed="' + (k === kind) + '">' + ic(ICON[k]) + ' ' + KIND[k] + '</button>'; }).join('') + '</div>' +
      '<span class="btn btn-small btn-ghost" style="cursor: default">Проведите по клеткам, чтобы поставить; коснитесь значка, чтобы открыть карточку</span>' +
      (n ? '<button type="button" class="btn btn-small" data-sx="ambush">Засада: Скрытность выбранных (' + n + ')</button>' : '<span class="btn btn-small btn-ghost" style="cursor: default">Засада: сначала выделите спрятанные фишки («Выбор»)</span>');
  };
  api.toolBlocksPan = function (tool) { return tool === 'secret' ? linking == null : (prevPan ? prevPan(tool) : false); };
  api.extTap = function (tool, pt, e, dbl) {
    if (tool !== 'secret') return prevTap ? prevTap(tool, pt, e, dbl) : false;
    if (linking == null) return true;
    var g = grid(), lim = (g.type === 'none' ? 70 : g.px) * .5, f = null, best = lim;
    (S.walls || []).forEach(function (w) { if (w.k !== 'door' && w.k !== 'secret') return; var d = G.segDist(pt.x, pt.y, w.s[0], w.s[1], w.s[2], w.s[3]); if (d < best) { best = d; f = {t: 'door', target: w.id}; } });
    ((S.fog || {}).lights || []).forEach(function (l) { var d = Math.hypot(l.x - pt.x, l.y - pt.y); if (d < best) { best = d; f = {t: 'light', target: l.id}; } });
    if (!f) { var c = G.cellOf(g, pt.x, pt.y); list().forEach(function (o) { if (o.k === 'trap' && o.cells.some(function (x) { return x[0] === c[0] && x[1] === c[1]; })) f = {t: 'trap', target: o.id}; }); }
    if (!f) ((S.fog || {}).rooms || []).forEach(function (r) { if (G.inShape(r.s, pt.x, pt.y)) f = {t: 'room', target: r.id}; });
    if (!f) { toast('info', 'Здесь не с чем связать: нужна дверь, источник света, комната тумана или ловушка.'); return true; }
    f.action = 'link_add'; f.id = linking;
    post(f).then(function (j) { if (j && j.ok) toast('ok', 'Связь добавлена. Можно коснуться следующего или нажать «Готово».'); });
    return true;
  };
  stage.addEventListener('pointerdown', function (e) {
    if (!on() || linking != null || e.target.closest('.vtt-ui, .vtt-over button, .vt')) return;
    if (paint) { paint.two = true; draw(true); return; }
    paint = {pid: e.pointerId, cells: [], seen: {}}; paintAt(e);
  });
  function paintAt(e) {
    var g = grid(); if (g.type === 'none') return;
    var p = api.toMap(e.clientX, e.clientY), c = G.cellOf(g, p.x, p.y), k = G.key(c);
    if (paint.seen[k] || paint.cells.length >= 60) return; paint.seen[k] = 1; paint.cells.push(c); draw(true);
  }
  stage.addEventListener('pointermove', function (e) { if (paint && paint.pid === e.pointerId && !paint.two) paintAt(e); });
  function pEnd(e) {
    if (!paint || paint.pid !== e.pointerId) return;
    var d = paint; paint = null; draw(true);
    if (d.two || e.type !== 'pointerup' || !d.cells.length) return;
    openDlg(Object.assign({k: preset ? 'trap' : kind, cells: d.cells, vis: 'gm', stop: true}, preset));
  }
  stage.addEventListener('pointerup', pEnd); stage.addEventListener('pointercancel', pEnd);
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-sec]');
    if (b) { var o = byId(+b.dataset.sec); if (o) openDlg(o); return; }
    b = e.target.closest('[data-sk], [data-sx]'); if (!b || !on()) return;
    if (b.dataset.sk) kind = b.dataset.sk;
    else if (b.dataset.sx === 'nolink') linking = null;
    else if (b.dataset.sx === 'nopreset') preset = null;
    else if (b.dataset.sx === 'ambush') { post({action: 'ambush', ids: JSON.stringify(api.selected())}).then(function (j) {
      if (!j || !j.ok) return;
      cur = null; dlg.innerHTML = '<h2>' + ic('u-eye-off') + ' Засада</h2><p>' + esc(j.report.text) + '</p><p class="muted small">Скрытность каждого сравнивается с пассивным Восприятием героя: если прошла хотя бы половина засады, герой застигнут врасплох (в первом раунде не действует и не реагирует). Отметьте это в бою сами.</p>' +
        '<div class="row" style="justify-content: flex-end"><button type="button" class="btn" data-sd="close">Понятно</button></div>';
      cur = {}; dlg.showModal();
    }); return; }
    if (api.redrawSub) api.redrawSub();
  });
  document.addEventListener('keydown', function (e) { if (on() && e.code === 'Escape' && linking != null && !document.querySelector('dialog[open]')) { linking = null; if (api.redrawSub) api.redrawSub(); e.preventDefault(); e.stopImmediatePropagation(); } }, true);
  api.on('state', function () { draw(); });
  api.on('field', function () { draw(true); });
  api.on('tool', function () { linking = null; paint = null; draw(true); });
  api.on('select', function () { if (on() && api.redrawSub) api.redrawSub(); });
  draw(true);
  try {      // «На поле» с карточки ловушки (static/screen-traps.js): инструмент уже выбран, поля заполнены
    var put = JSON.parse(sessionStorage.getItem('trap:field') || 'null');
    if (put && put.f === S.field.id) { sessionStorage.removeItem('trap:field'); preset = put.trap; if (api.setTool) api.setTool('secret'); }
  } catch (e) { /* хранилище закрыто — Мастер выберет инструмент сам */ }
};
