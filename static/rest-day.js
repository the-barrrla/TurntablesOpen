/* «Что дал отдых»: окно игрока после отдыха (turntables/rest_day.py → /live → rest_days; стили — static/rest-day.css).

   Открывается само после общей сцены: после долгого отдыха — на утреннем пейзаже, после короткого — у вечернего костра и только
   если есть что выбрать. Сверху — что вернулось, ниже — «На сегодня»: заклинания, заряды предметов, спасбросок от болезни и
   выборы героя (их рисует static/rest-picks.js), под ними «Можно сменить». Кнопка внизу: пока что-то осталось — «Сделаю позже»
   (окно прячется, на «Отряде» остаётся строка с кнопкой «Открыть», data-rest-day), когда всё готово — «В путь».
   Окно стоит в общей очереди слоёв (static/layers.js, morning): броски и заставки идут поверх, потом оно возвращается.
   Героев несколько — окна по очереди. После простоя окно идёт за его итогом: на странице простоя — по кнопке «Дальше», в других местах
   открывается само и показывает итоги первыми строками. На странице подготовки заклинаний молчит: за выбором туда и ушли. */
(function () {
  'use strict';
  var doc = document, LY = window.Layers, FX = window.FX;
  if (!LY || !FX || !FX.h) return;
  var esc = FX.h.esc, OUT = 200, GONE = 6000;
  var OK = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4.5 12.5l5 5 10-11"/></svg>';
  var RP = window.RestPicks;
  var DT = !!doc.getElementById('dt-root');          // страница простоя: итоги уже на ней
  var days = [], cur = null, gone = {};          // gone — закрытые нажатием: ответ, ушедший раньше, их уже не откроет

  function ic(n) { return window.ic ? window.ic(n) : ''; }
  function csrf() { return (window.LIVE || {}).csrf || ''; }
  function times(n, fn) { var s = ''; for (var i = 0; i < n; i++) s += fn(i); return s; }
  function post(url, fields) {
    var fd = new FormData(); fd.set('csrf_token', csrf());
    Object.keys(fields).forEach(function (k) { [].concat(fields[k]).forEach(function (v) { fd.append(k, v); }); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok || j.ok === false) throw new Error(j.error || 'Не удалось сохранить. Попробуйте ещё раз.');
        return j;
      });
    });
  }

  /* ---------- вид ---------- */
  function row(r) {
    if (r.k === 'hp') {
      var up = r.b - r.a, p = function (n) { return (n / r.max * 100).toFixed(1); };
      return '<li class="rsm-row hp' + (up ? '' : ' off') + '">' + ic('u-heart') + '<span class="rsm-l">Хиты <span>' + (up ? r.a + ' → ' : '') + r.b + ' из ' + r.max + '</span></span>' +
        '<b class="rsm-d' + (up ? '">+' + up : ' txt">как было') + '</b><span class="rsm-bar" style="--a:' + p(r.a) + ';--b:' + p(r.b) + '"><i class="gain"></i><i class="base"></i></span></li>';
    }
    if (r.k === 'slots') {
      return '<li class="rsm-row">' + ic('u-gem') + '<span class="rsm-l">Ячейки <span>по кругам</span></span><b class="rsm-d">+' + r.s.reduce(function (n, x) { return n + x[2]; }, 0) + '</b><span class="rsm-pips">' +
        r.s.map(function (x) {
          return '<span aria-label="' + x[0] + ' круг: вернулось ' + x[2] + ', всего ' + x[1] + '">' + x[0] + ' ' + times(x[1], function (i) { return '<i' + (i >= x[1] - x[2] ? ' class="new"' : '') + '></i>'; }) + '</span>';
        }).join('') + '</span></li>';
    }
    return '<li class="rsm-row' + (r.off ? ' off' : '') + '">' + ic(r.i) + '<span class="rsm-l">' + esc(r.n) + (r.s ? ' <span>' + esc(r.s) + '</span>' : '') + '</span>' +
      (r.d ? '<b class="rsm-d' + (r.txt ? ' txt' : '') + '">' + esc(r.d) + '</b>' : '') + '</li>';
  }
  function act(t) {
    if (t.ok) return '';
    if (t.k === 'hd') {      // мультикласс: какого вида кости хитов вернулись
      return '<div class="rsm-opts" style="--n:' + t.dice.length + '" role="group" aria-label="' + esc(t.n) + '">' + t.dice.map(function (x) {
        return '<button type="button" class="rsm-opt" data-hd="' + x.die + '"' + (x.off ? ' disabled' : '') + ' aria-label="к' + x.die + ': вернулось ' + x.got + ' из ' + x.was + (x.off ? '' : ', вернуть ещё одну') + '"><b>' + (x.off ? '' : '+ ') + 'к' + x.die + '</b><small>' + x.got + ' из ' + x.was + '</small></button>';
      }).join('') + '</div><div class="rsm-act"><button type="button" class="rsm-btn" data-hd-done>Готово</button></div>';
    }
    if (t.k === 'prep') return '<div class="rsm-act"><a class="rsm-btn main" href="' + esc(t.url) + '">Выбрать</a>' + (t.same ? '<button type="button" class="rsm-btn" data-same>Как вчера</button>' : '') + '</div>';
    if (t.k === 'roll') return '<div class="rsm-act"><button type="button" class="rsm-btn main" data-open-roll="' + esc(t.key) + '">Вписать бросок</button></div>';
    return '<form class="rsm-act" data-item="' + t.id + '" action="' + esc(t.url) + '" novalidate><label class="rsm-f"><span>Вернулось' + (t.f ? ' (' + esc(t.f) + ')' : '') + '</span>' +
      '<input name="value" type="number" min="0" max="99" inputmode="numeric" autocomplete="off" value="' + esc(t.v) + '"></label><button class="rsm-btn">Записать</button></form>';
  }
  function todo(t) {
    var r = RP.has(t) ? RP.row(t, cur.ui) : {sub: t.s, body: act(t)}, b = r.btn;
    return '<div class="rsm-todo' + (t.ok ? ' ok' : '') + (t.more ? ' more' : '') + '" data-k="' + esc(t.k + (t.id || t.key || '')) + '" data-row="' + esc(t.id || '') + '"><div class="rsm-t' + (r.face ? ' fc' : '') + '">' + (r.face || (t.ok ? OK : ic(t.i))) +
      '<div><b>' + RP.soft(t.n) + '</b>' + (r.sub ? '<small>' + esc(r.sub) + '</small>' : '') + '</div>' +
      (b ? '<button type="button" class="rsm-btn sm" data-fold data-f="fold" aria-expanded="' + b.open + '" aria-label="' + esc(b.t + ': ' + t.n) + '">' + esc(b.t) + '</button>' : '') + '</div>' +
      r.body + '<p class="rsm-err" role="alert" hidden></p></div>';
  }
  function body(d) {
    return '<div class="rsm-head"><div class="rsm-kick">' + (d.days ? 'Простой · ' + esc(d.days) : d.short ? 'Короткий отдых' : 'Долгий отдых') + (d.from ? ' · ' + esc(d.from) + '<i>→</i>' + esc(d.to) : '') + '</div>' +
      '<h2 class="rsm-title' + (d.name.length > 24 ? ' long two' : d.name.length > 12 ? ' long' : '') + '"><span class="rsm-av">' + (d.av ? '<img src="' + esc(d.av) + '" alt="">' : '<u>' + esc(d.name.charAt(0)) + '</u>') + '</span>' + esc(d.name) + '</h2></div>' +
      (d.back.length || d.why.length ? '<section class="rsm-card">' + (d.why.length ? '<div class="rsm-why">' + ic('u-warning') + '<div><b>Силы не вернулись</b>' + d.why.map(function (w) { return '<p>' + esc(w) + '</p>'; }).join('') + '</div></div>' : '') +
      '<ul class="rsm-rows">' + (DT ? [] : d.res).concat(d.back).map(row).join('') + '</ul></section>' : '') +
      (d.todo.length || d.more.length ? '<div class="rsm-side">' + (d.todo.length ? '<section class="rsm-card"><h3 class="rsm-sec">' + (d.short ? 'После отдыха' : 'На сегодня') + '<small aria-live="polite">' + (d.left ? 'осталось ' + d.left : 'всё готово') + '</small></h3>' + d.todo.map(todo).join('') + '</section>' : '') +
        (d.more.length ? '<section class="rsm-card"><h3 class="rsm-sec">Можно сменить</h3>' + d.more.map(todo).join('') + '</section>' : '') + '</div>' : '') +
      '<div class="rsm-end"><button type="button" class="rsm-btn' + (d.left ? '' : ' main') + '" data-end>' + (d.left ? 'Сделаю позже' : 'В путь') + '</button></div>';
  }
  function scenery(d) {     // пейзаж общей сцены: уже рассвело, а после короткого отдыха — вечер у костра; без надписи и без движения
    var box = doc.createElement('div'), dusk = d.short && (FX.SCENES_NEXT || {})['rest-done']; box.className = 'rsm-bg'; box.setAttribute('aria-hidden', 'true');
    box.innerHTML = (dusk ? dusk.build({heroes: []}) : FX.SCENES['long-rest'].build({})).html;
    box.querySelectorAll('.fxs-center, .fxs-skip').forEach(function (n) { n.remove(); });
    return box;
  }
  function settle(box) {
    if (!box.getAnimations) return;
    box.getAnimations({subtree: true}).forEach(function (a) { try { a.finish(); } catch (e) { a.pause(); a.currentTime = 900; } });
  }

  /* ---------- окно ---------- */
  function keyOf(el) {      // куда вернуть фокус после перерисовки
    if (!el || !cur || !cur.col.contains(el)) return '';
    var t = el.closest('.rsm-todo');
    return (t ? '[data-k="' + t.dataset.k + '"] ' : '') + (el.dataset.f ? '[data-f="' + el.dataset.f + '"]' : el.dataset.hd ? '[data-hd="' + el.dataset.hd + '"]:not(:disabled)' : el.name ? '[name="' + el.name + '"]' : el.hasAttribute('data-end') ? '[data-end]' : '.rsm-btn');
  }
  function render(d) {
    var at = keyOf(doc.activeElement), typed = {}, li = cur.col.querySelector('.rsm-list'), y = li ? li.scrollTop : 0;
    function each(fn) { cur.col.querySelectorAll('form input[name]').forEach(function (i) { fn(i, i.closest('.rsm-todo').dataset.k + i.name); }); }
    each(function (i, k) { typed[k] = i.value; });
    cur.day = d; cur.sig = JSON.stringify(d); cur.busy = false;
    cur.el.classList.toggle('solo', !(d.todo.length + d.more.length && d.back.length + d.why.length));
    cur.col.innerHTML = body(d);
    each(function (i, k) { if (typed[k]) { i.value = typed[k]; named(i); } });
    li = cur.col.querySelector('.rsm-list'); if (li && y) li.scrollTop = y;
    if (at) focus(cur.col.querySelector(at) || cur.col.querySelector('.rsm-todo:not(.ok) :is(.rsm-btn, .rsm-sel, .rsm-opt, input)') || cur.col.querySelector('[data-end]'));
  }
  function named(i) {       // эликсир: по выпавшему сразу видно, что в склянке
    var el = i.closest('.rsm-die') && i.closest('.rsm-die').querySelector('.rsm-el');
    if (el) el.innerHTML = RP.elixir(+i.value, JSON.parse(el.dataset.names));
  }
  function focus(el) { if (el) el.focus({preventScroll: true}); }
  function show(d) {
    var el = doc.createElement('div'), col = doc.createElement('div'), bg = scenery(d);
    el.className = 'fxs fxs-long-rest rsm enter' + (d.short ? ' fxs-nx-rest nxr-late short' : '');
    el.setAttribute('role', 'dialog'); el.setAttribute('aria-modal', 'true'); el.setAttribute('aria-label', 'Что дал отдых: ' + d.name); el.tabIndex = -1;
    col.className = 'rsm-col';
    el.append(bg, col);
    cur = {el: el, col: col, id: d.id, back: doc.activeElement, ui: {open: {}, off: {}, list: null}};
    render(d);
    doc.body.appendChild(el); settle(bg);
    setTimeout(function () { el.classList.remove('enter'); }, 1600);          // перерисовка после ответа — уже без выхода строк
    focus(el);
    LY.show('morning', {el: el, label: 'итог отдыха',
      'yield': function () { el.hidden = true; }, resume: function () { el.hidden = false; focus(el); }});
  }
  function close() {
    if (!cur) return;
    var c = cur; cur = null;
    c.el.classList.add('out');
    setTimeout(function () { c.el.remove(); }, OUT);
    if (c.back && c.back.isConnected && c.back !== doc.body) focus(c.back);
    LY.hide('morning');
    setTimeout(pump, OUT);
  }
  function fail(at, e) {
    if (cur) cur.busy = false;
    var p = at && at.isConnected && at.querySelector('.rsm-err');
    if (p) { p.textContent = e instanceof TypeError ? 'Нет связи. Попробуйте ещё раз.' : e.message; p.hidden = false; }
  }
  function send(fields, at, then) {
    if (!cur || cur.busy) return;
    var c = cur; c.busy = true;
    post(c.day.url, fields).then(function (j) { if (cur === c && then) then(c.ui, j.day); if (cur === c) { if (j.day) render(j.day); else close(); } if (window.livePoll) window.livePoll(true); }, function (e) { fail(at, e); });
  }
  /* ---------- выборы (static/rest-picks.js) ---------- */
  function rowOf(id) { return cur.day.todo.concat(cur.day.more).filter(function (t) { return t.id === id; })[0]; }
  function openList(at, part) {
    var c = cur, id = at.dataset.row, l = c.ui.list;
    if (l && l.row === id && l.part === part) { c.ui.list = null; render(c.day); return; }
    l = c.ui.list = {row: id, part: part, opts: null, q: ''};
    render(c.day);
    fetch(c.day.url + '/list?row=' + encodeURIComponent(id) + '&part=' + encodeURIComponent(part), {credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) { if (!r.ok) throw new Error('Не удалось загрузить список. Попробуйте ещё раз.'); return r.json(); })
      .then(function (j) {
        if (cur !== c || c.ui.list !== l) return;
        l.opts = j.opts; render(c.day);
        var box = c.col.querySelector('.rsm-part .rsm-list, .rsm-part .rsm-opts'); if (box) box.scrollIntoView({block: 'nearest', behavior: 'auto'});
      }, function (e) { if (cur === c && c.ui.list === l) { c.ui.list = null; render(c.day); fail(c.col.querySelector('[data-row="' + id + '"]'), e); } });
  }
  function picked(b, at) {
    var id = at.dataset.row, t = rowOf(id), part = b.dataset.part || '';
    if (b.getAttribute('aria-pressed') === 'true' && t.k === 'pick') return;
    send({'do': 'set', row: id, part: part, v: b.dataset.v}, at, function (ui, day) {
      ui.list = null;
      if (t.k === 'pick') { delete ui.open[id]; return; }
      // список из нескольких полей не складывается, пока не заполнен до конца
      var now = day && day.todo.concat(day.more).filter(function (x) { return x.id === id; })[0], left = now && now.parts && now.parts.some(function (p) { return !p.v; });
      if (left && now.parts.length > 1) ui.open[id] = true; else delete ui.open[id];
    });
  }

  function end() {          // кнопка внизу и Escape
    if (!cur) return;
    var d = cur.day;
    gone[d.id] = Date.now();
    post(d.url, {'do': d.left ? 'later' : 'done'}).catch(function () { /* вернётся со следующим опросом */ }).then(function () { gone[d.id] = Date.now(); if (window.livePoll) window.livePoll(true); });
    close();
  }

  doc.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-rest-day]');
    if (b) {                // строка на «Отряде»
      b.disabled = true;
      post(b.dataset.restDay, {'do': 'open'}).then(function (j) { b.disabled = false; if (j.day) { delete gone[j.day.id]; if (!cur && LY.may('morning')) show(j.day); } else if (window.liveRefreshNow) window.liveRefreshNow(); },
        function (err) { b.disabled = false; if (window.Toast) window.Toast.error(err instanceof TypeError ? 'Нет связи. Попробуйте ещё раз.' : err.message); });
      return;
    }
    if (!cur || !cur.el.contains(e.target)) return;
    var at = e.target.closest('.rsm-todo');
    if (e.target.closest('[data-end]')) end();
    else if ((b = e.target.closest('[data-hd], [data-hd-done]'))) send(b.dataset.hd ? {'do': 'hd', die: b.dataset.hd} : {'do': 'hd', done: 1}, at);
    else if (e.target.closest('[data-same]')) send({'do': 'same'}, at);
    else if (!at || cur.busy) return;
    else if ((b = e.target.closest('[data-set]'))) picked(b, at);
    else if ((b = e.target.closest('[data-list]'))) openList(at, b.dataset.list);
    else if (e.target.closest('[data-same-row]')) send({'do': 'set', row: at.dataset.row, same: 1}, at, function (ui) { ui.list = null; });
    else if (e.target.closest('[data-fold]')) { cur.ui.open[at.dataset.row] = !cur.ui.open[at.dataset.row]; if (cur.ui.list && cur.ui.list.row === at.dataset.row) cur.ui.list = null; render(cur.day); }
    else if ((b = e.target.closest('[data-man]'))) { var o = cur.ui.off[at.dataset.row] = cur.ui.off[at.dataset.row] || {}; o[b.dataset.man] = b.getAttribute('aria-pressed') === 'true'; render(cur.day); }
    else if (e.target.closest('[data-give]')) send({'do': 'set', row: at.dataset.row, to: [].map.call(at.querySelectorAll('[data-man][aria-pressed="true"]'), function (x) { return x.dataset.man; })}, at);
  });
  doc.addEventListener('input', function (e) {
    var i = e.target;
    if (!cur || !cur.el.contains(i)) return;
    if (i.matches('[data-find]')) {
      var l = cur.ui.list, at = i.closest('.rsm-todo'), p = l && rowOf(at.dataset.row).parts.filter(function (x) { return x.id === l.part; })[0];
      if (p) { l.q = i.value; at.querySelector('.rsm-list').innerHTML = RP.lines(p, l); }
    } else if (i.closest('.rsm-die')) named(i);
  });
  doc.addEventListener('toolwork:go', function (e) {          // «Чем заняться на привале» (static/tool-uses.js)
    var at = cur && cur.el.contains(e.target) && e.target.closest('.rsm-todo');
    if (at) send(Object.assign({'do': 'set', row: at.dataset.row}, e.detail), at, function (ui) { delete ui.open[at.dataset.row]; });
  });
  doc.addEventListener('submit', function (e) {
    var f = e.target.closest && e.target.closest('.rsm form');
    if (!f || !cur) return;
    e.preventDefault();
    var at = f.closest('.rsm-todo'), c = cur;
    if (f.hasAttribute('data-dice')) {
      var put = {'do': 'set', row: at.dataset.row}, bad = null;
      f.querySelectorAll('input').forEach(function (i) { put[i.name] = i.value.trim(); if (!bad && !(+i.value >= 1 && +i.value <= +i.max)) bad = i; });
      if (bad) { fail(at, new Error('Впишите число от 1 до ' + bad.max + '.')); focus(bad); return; }
      send(put, at, function (ui) { delete ui.open[put.row]; });
      return;
    }
    var v = f.elements.value.value.trim();
    if (!/^\d{1,2}$/.test(v)) { fail(at, new Error('Впишите, сколько вернулось.')); focus(f.elements.value); return; }
    if (c.busy) return;
    c.busy = true;
    post(f.getAttribute('action'), {value: v}).then(function () { return fetch(c.day.url, {credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}); })
      .then(function (r) { return r.json(); }).then(function (j) { if (cur === c) { if (j.day) render(j.day); else close(); } if (window.livePoll) window.livePoll(true); }, function (err) { fail(at, err); });
  });
  doc.addEventListener('keydown', function (e) {
    if (!cur || cur.el.hidden) return;
    if (e.key === 'Escape' && !e.defaultPrevented) { e.preventDefault(); if (cur.ui.list) { cur.ui.list = null; render(cur.day); } else end(); return; }
    if (e.key !== 'Tab') return;          // Tab не уходит на страницу под окном
    var list = [].filter.call(cur.el.querySelectorAll('a[href], button:not([disabled]), input'), function (x) { return x.getClientRects().length; });
    var first = list[0], last = list[list.length - 1], a = doc.activeElement;
    if (!first) return;
    if (e.shiftKey ? a === first || a === cur.el : a === last) { e.preventDefault(); focus(e.shiftKey ? last : first); }
  });

  /* ---------- когда показать ---------- */
  function pump() {
    if (cur || !days.length || doc.hidden || /\/prepare$/.test(location.pathname)) return;
    var d = days.filter(function (x) { return !(Date.now() - gone[x.id] < GONE) && !(DT && x.days); })[0];
    if (!d || FX.busy()) return;          // общая сцена ещё идёт — позовёт FX.onIdle
    if (!LY.may('morning') || LY.dialog() || LY.typing()) { LY.wait('morning', 'итог отдыха'); return; }
    show(d);
  }
  function update(list) {
    days = list || [];
    if (cur && !cur.busy) {
      var d = days.filter(function (x) { return x.id === cur.id; })[0];
      if (!d) { close(); return; }          // отдых отменили или окно закрыли на другом устройстве
      if (JSON.stringify(d) !== cur.sig) render(d);
    }
    pump();
  }
  doc.addEventListener('live-data', function (e) { var j = e.detail || {}; setTimeout(function () { update(j.rest_days); }, 0); });      // сначала сцены этого же ответа (static/live.js)
  doc.addEventListener('layers:free', pump);
  FX.onIdle(pump);
  window.RestDay = {show: show, close: close, update: update};
})();
