/* Панель «Мой ход» (turntables/turn_panel.py): в свой ход — закреплённая полоса «Действие 1 · Бонусное 1 · Реакция 1 · Движение 30 фт.».
   Нажатие показывает только то, что тратит этот ресурс; недоступное — серым с причиной; выбор открывает «⚡ Действие» уже заполненным.
   «Закончить ход» — если игроки вносят данные. На телефоне панель сворачивается в полоску «Д Б Р 30».
   В окне «Действие» ([data-turn-slot="line"]) это тонкая строка из четырёх кнопок «Действие · Бонусное · Реакция · Перемещение»:
   потраченное и пустое заштриховано, список открывается сбоку, у правого края, и не закрывает бросок. На остальных страницах
   панель стоит у нижнего края сама. */
(function () {
  'use strict';
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  var el = null, data = null, turnKey = null, lastFetch = 0, open = '', busy = false, animate = false, prevH = 0;
  var NAMES = {action: 'Действие', bonus: 'Бонусное', reaction: 'Реакция', move: 'Движение'};
  // отметка рядом с именем: в свой ход светится и переливается, в чужой — тусклая (панель видна весь бой: реакцию тратят и в чужой ход)
  var STATES = {turn: 'Ваш ход!', wait: 'Не ваш ход', skip: 'Пропускает ход', done: 'Ход закончен'};
  var last = null;
  function fmtT(s) { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
  function ic(n) {      // значки — из общего набора сайта, а не эмодзи (разные на разных устройствах)
    var u = document.querySelector('svg use[href*="icons.svg"]'), base = u ? u.getAttribute('href').split('#')[0] : '/static/icons.svg';
    return '<svg class="ic" aria-hidden="true"><use href="' + base + '#' + n + '"></use></svg>';
  }
  function tick() {
    var span = lines.length ? document.querySelector('[data-turn-state] .tp-timer') : el && el.querySelector('.tp-timer'); if (!span || !data || !data.timer) return;
    var tm = data.timer, left = tm.paused ? tm.left : Math.max(0, tm.left - (Date.now() - tm.at) / 1000);
    span.innerHTML = ic(tm.paused ? 'u-pause' : 'u-timer') + ' ' + fmtT(left);
    span.parentNode.classList.toggle('late', left <= 0);
  }
  setInterval(tick, 500);
  // отметка о ходе приходит с каждым опросом; панель перерисовываем, только если она изменилась
  function sync(t) {
    last = t;
    if (!data) return;
    var sig = [t.p_state, t.mine, t.can_end, !!t.timer, t.p_name].join('|'), was = data.sig;
    data.state = t.p_state; data.can_end = t.can_end; data.name = t.p_name || data.name; data.sig = sig;
    data.timer = t.timer ? {left: t.timer.left, paused: t.timer.paused, at: Date.now()} : null;
    if (was !== sig) render(); else tick();
  }
  function gone() { turnKey = null; if (data) { data = null; render(); document.body.classList.remove('has-turn-panel'); pad(); } }
  function small() { return window.matchMedia && window.matchMedia('(max-width: 640px)').matches; }
  function minimized() { var v = ''; try { v = localStorage.getItem('tp:min') || ''; } catch (e) { /* по умолчанию */ } return v ? v === '1' : small(); }
  function setMin(v) { try { localStorage.setItem('tp:min', v ? '1' : '0'); } catch (e) { /* ничего */ } }
  function csrf() { var i = document.querySelector('input[name=csrf_token]'); return (window.LIVE && window.LIVE.csrf) || (i && i.value) || ''; }

  // ---------- окно «Действие»: строка вместо панели, список — сбоку ----------
  var LINE = [['action', 'Действие'], ['bonus', 'Бонусное'], ['reaction', 'Реакция'], ['move', 'Перемещение']];
  var TITLE = {action: 'Действие', bonus: 'Бонусное действие', reaction: 'Реакция', move: 'Перемещение'};
  var lines = document.querySelectorAll('[data-turn-slot="line"]'), side = null;
  function left(g) { var e = data.econ; return g === 'move' ? (e.move || {}).ft || 0 : e[g].left; }
  function empty(g) { return g !== 'move' && !(data.groups[g] || []).some(function (x) { return x.ok; }); }
  function lineHtml() {
    return '<div class="aw-tl" role="group" aria-label="Что ещё можно в этот ход">' + LINE.map(function (x) {
      var g = x[0], n = left(g), off = !n || empty(g), e = data.econ[g] || {};
      return '<button type="button" data-g="' + g + '" class="' + (off ? 'off' : '') + '" aria-expanded="' + (open === g) + '"><small>' + x[1] + '</small><b>' +
        (g === 'move' ? n + ' фт.' : !n ? '0' : empty(g) ? 'нет' : n + (e.total > 1 ? ' из ' + e.total : '')) + '</b></button>';
    }).join('') + '</div>';
  }
  function item(x) {
    var in_ = '<b>' + esc(x.name) + '</b>' + (x.ok ? x.sub ? '<small>' + esc(x.sub) + '</small>' : '' : '<small>' + esc(x.why) + '</small>');
    if (!x.ok) return '<span class="off">' + in_ + '</span>';
    return x.post ? '<button type="button" class="tp-post" data-post="' + esc(JSON.stringify(x.post)) + '">' + in_ + '</button>' : '<a href="' + esc(x.href) + '">' + in_ + '</a>';
  }
  function renderLine() {
    var form = document.getElementById('action-form'), box = document.getElementById('aw-turnbox'), st = document.querySelector('[data-turn-state]');
    if (!data) { lines.forEach(function (l) { l.innerHTML = ''; }); if (box) box.hidden = true; if (side) { side.remove(); side = null; } return; }
    if (box) box.hidden = false;
    if (st) {
      var mine = data.state === 'turn'; st.classList.toggle('is-wait', !mine);
      st.innerHTML = (form && form.hasAttribute('data-gm') ? (mine ? 'Ходит' : 'Ждёт хода') : {turn: 'Ваш ход', wait: 'Не ваш ход', skip: 'Пропускает ход', done: 'Ход закончен'}[data.state] || 'Не ваш ход') + (mine && data.timer ? ' <span class="tp-timer"></span>' : '');
    }
    var html = lineHtml(); lines.forEach(function (l) { if (l.dataset.h !== html) { l.innerHTML = html; l.dataset.h = html; } });
    if (!open) { if (side) { side.remove(); side = null; } tick(); return; }
    var g = open, mv = data.econ.move || {}, L = data.groups[g] || [], n = left(g), top = side ? side.lastChild.scrollTop : 0, body;
    if (g === 'move') {
      body = '<p class="aw-text">Осталось пройти ' + n + ' фт.: ' + Math.floor(n / 5) + ' ' + cells(Math.floor(n / 5)) + ' поля.</p><ul>' + (mv.lines || []).map(function (l) { return '<li>' + esc(l) + '</li>'; }).join('') + '</ul>' +
        (mv.other || []).map(function (o) { return '<p>' + esc(o[0]) + ': ' + o[1] + ' фт.</p>'; }).join('') + '<p class="aw-note">Без поля пройденные футы сайт не считает, следите за ними сами.</p>';
    } else {
      body = (!n ? '<p class="aw-note">Уже потрачено' + (g === 'reaction' ? ' в этом раунде' : ' в этот ход') + '.</p>' : '') +
        (g === 'action' && data.attacks && data.attacks.max > 1 ? '<p class="aw-note">Действием «Атака» — ' + data.attacks.max + ' атаки' + (data.attacks.n ? ', сделано ' + data.attacks.n : '') + '.</p>' : '') +
        (L.length ? '<div class="aw-pl">' + L.map(item).join('') + '</div>' : '<p class="aw-note">Сейчас ничего нет.</p>');
    }
    if (!side) {
      side = document.createElement('div'); side.className = 'aw-side-list'; side.addEventListener('click', click);
      (form || document.body).appendChild(side);
    }
    side.innerHTML = '<button type="button" class="aw-shade" data-shut aria-label="Закрыть список"></button><aside class="aw-pan" aria-label="' + TITLE[g] + '"><header><b>' + TITLE[g] + '</b><button type="button" class="aw-rm" data-shut aria-label="Закрыть">' + ic('u-close') + '</button></header>' +
      lineHtml() + body + (data.can_end ? '<button type="button" class="btn btn-ghost tp-end">Закончить ход</button>' : '') + '</aside>';
    side.lastChild.scrollTop = top; tick();
  }
  function cells(n) { var d = n % 10, h = n % 100; return d === 1 && h !== 11 ? 'клетка' : d > 1 && d < 5 && (h < 12 || h > 14) ? 'клетки' : 'клеток'; }
  lines.forEach(function (l) { l.addEventListener('click', click); });

  function render() {
    if (lines.length) { renderLine(); return; }
    if (!data) { if (el) el.hidden = true; return; }
    if (!el) {
      el = document.createElement('div'); el.id = 'turn-panel'; el.className = 'tp'; el.setAttribute('role', 'region'); el.setAttribute('aria-label', 'Мой ход');
      document.body.appendChild(el);
      el.addEventListener('click', click);
    }
    var e = data.econ, mv = e.move || {};
    // ресурс: подпись мелко, число крупно; потраченный — блёклый и зачёркнутый, выбранный — подсвечен
    var pill = function (k, val, left) {
      return '<button type="button" class="tp-res' + (left === 0 ? ' spent' : '') + (open === k ? ' on' : '') + '" data-g="' + k + '" aria-expanded="' + (open === k) + '"' +
        (left === 0 ? ' title="' + NAMES[k] + ': потрачено"' : '') + '><small>' + NAMES[k] + '</small> <b>' + val + '</b></button>';
    };
    var strip = function (letter, left) { return '<span class="tp-l' + (left === 0 ? ' spent' : '') + '">' + letter + left + '</span>'; };
    var st = STATES[data.state] ? data.state : 'wait';
    var state = '<span class="tp-state s-' + st + '" role="status">' + STATES[st] + (st === 'turn' && data.timer ? ' <span class="tp-timer"></span>' : '') + '</span>';
    var bar = '<div class="tp-bar"><span class="tp-who">' + (window.ic ? window.ic('u-combat') : '') + '<span class="tp-name" title="' + esc(data.name) + '">' + esc(data.name) + '</span>' + state + '</span>' +
      '<div class="tp-row">' + pill('action', e.action.left + (e.action.total > 1 ? '/' + e.action.total : ''), e.action.left) +
      pill('bonus', e.bonus.left, e.bonus.left) + pill('reaction', e.reaction.left, e.reaction.left) +
      pill('move', (mv.ft || 0) + ' фт.', mv.ft) + '</div>' +
      (data.can_end ? '<button type="button" class="btn btn-small tp-end">Закончить ход</button>' : '') +
      '<button type="button" class="tp-min" aria-label="Свернуть панель хода" title="Свернуть">▾</button></div>' +
      '<button type="button" class="tp-strip" aria-label="Панель хода: действие ' + e.action.left + ', бонусное ' + e.bonus.left + ', реакция ' + e.reaction.left +
      ', движение ' + (mv.ft || 0) + ' футов. Развернуть">' + strip('Д', e.action.left) + strip('Б', e.bonus.left) + strip('Р', e.reaction.left) +
      (st === 'turn' ? '<span class="tp-l tp-now">Ваш ход!</span>' : '') + '<span class="tp-l">' + (mv.ft || 0) + ' фт.</span><span class="tp-up" aria-hidden="true">▴</span></button>';
    var sheet = '';
    if (open === 'move') {
      sheet = '<div class="tp-sheet"><b>Движение: ' + (mv.ft || 0) + ' фт.</b><ul>' + (mv.lines || []).map(function (l) { return '<li>' + esc(l) + '</li>'; }).join('') + '</ul>' +
        (mv.other || []).map(function (o) { return '<p class="small">' + esc(o[0]) + ': ' + o[1] + ' фт.</p>'; }).join('') +
        '<p class="muted small">Без поля потраченные футы не считаются, следите за ними сами.</p></div>';
    } else if (open) {
      var list = data.groups[open] || [];
      if (open === 'action' && data.attacks && data.attacks.max > 1) sheet += '<p class="small tp-note">Действие «Атака»: ' + data.attacks.max + ' атаки' + (data.attacks.n ? ' · сделано ' + data.attacks.n : '') + '</p>';
      sheet = '<div class="tp-sheet">' + sheet + (list.length ? list.map(function (x) {
        if (x.ok && x.post) return '<button type="button" class="tp-item tp-post" data-post="' + esc(JSON.stringify(x.post)) + '"><b>' + esc(x.name) + '</b><small>' + esc(x.sub) + '</small></button>';
        return x.ok ? '<a class="tp-item" href="' + esc(x.href) + '"><b>' + esc(x.name) + '</b><small>' + esc(x.sub) + '</small></a>'
          : '<span class="tp-item off" title="' + esc(x.why) + '"><b>' + esc(x.name) + '</b><small>' + esc(x.why) + '</small></span>';
      }).join('') : '<p class="muted small">Нечего выбрать.</p>') + '</div>';
    }
    if (sheet && animate) sheet = sheet.replace('class="tp-sheet"', 'class="tp-sheet tp-in"');
    animate = false;
    el.innerHTML = sheet + bar;    // список — над полосой: имя и кнопки остаются на месте у нижнего края
    el.classList.toggle('min', minimized());
    el.classList.toggle('now', st === 'turn');
    tick();
    el.hidden = false;
    document.body.classList.add('has-turn-panel');
    pad();
    var sh = el.querySelector('.tp-sheet.tp-in');
    if (sh && sh.animate && !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) {
      // окно раскрывается по высоте: полоса остаётся внизу, список вырастает вверх
      var h = sh.offsetHeight, mb = parseFloat(getComputedStyle(sh).marginBottom) || 0;
      sh.style.overflow = 'hidden';
      var from = prevH; prevH = 0;      // переключение между списками: меняем высоту с прежней, а не с нуля
      var a = sh.animate([{height: from + 'px', marginBottom: (from ? mb : 0) + 'px', opacity: from ? 1 : 0}, {height: h + 'px', marginBottom: mb + 'px', opacity: 1}],
        {duration: 280, easing: 'cubic-bezier(.2,.9,.25,1)'});
      a.onfinish = a.oncancel = function () { sh.style.overflow = ''; };
    }
  }
  // отступ страницы снизу — по настоящей высоте панели (без открытого списка), чтобы она не закрывала кнопки форм.
  // Считается от своего места панели, без подъёма над панелью кнопок (lift): иначе страница росла бы, пока панель поднята
  function pad() {
    if (!el || el.hidden) { document.body.style.removeProperty('--tp-pad'); place(); return; }
    var sheet = el.querySelector('.tp-sheet'), r = el.getBoundingClientRect(), h = r.height - (sheet ? sheet.offsetHeight : 0);
    document.body.style.setProperty('--tp-pad', Math.ceil(window.innerHeight - (r.bottom + lift) + h + 12) + 'px');
    place();
  }
  // липкая панель кнопок формы у нижнего края («Записать действие» в окне «Действие», «Сохранить» в конструкторе, отдыхе, подготовке):
  // если панель хода на своём месте легла бы на её кнопки, она встаёт над панелью кнопок с зазором. Сдвиг — свойством translate:
  // bottom из CSS не меняется, и на страницах без таких панелей («Отряд», лист героя) всё стоит как раньше
  var lift = 0, liftRaf = 0, GAP = 8;
  function place() {
    liftRaf = 0;
    if (!el || el.hidden) { if (el && lift) { lift = 0; el.style.translate = ''; } return; }
    var vh = window.innerHeight, sheet = el.querySelector('.tp-sheet'), r = el.getBoundingClientRect();
    var bottom = r.bottom + lift, top = bottom - (r.height - (sheet ? sheet.offsetHeight : 0)), need = 0;
    document.querySelectorAll('.charwin-actions, .prep-actions').forEach(function (b) {
      if (!b.getClientRects().length) return;
      var br = b.getBoundingClientRect();
      if (br.bottom <= 0 || br.top >= vh) return;
      // мешают именно кнопки панели: поля рамки по краю — не повод прыгать
      var hit = [].some.call(b.children, function (k) {
        var kr = k.getBoundingClientRect();
        return kr.width && kr.height && kr.top < bottom + GAP && kr.bottom > top - GAP && kr.left < r.right && kr.right > r.left;
      });
      if (hit) need = Math.max(need, Math.ceil(bottom - br.top + GAP));
    });
    if (need === lift) return;
    lift = need; el.style.translate = lift ? '0 ' + (-lift) + 'px' : '';
    if (window.Layers && window.Layers.layout) window.Layers.layout();     // значки нижнего угла встают над панелью хода по её новому месту
  }
  window.addEventListener('resize', function () { if (data) pad(); });
  window.addEventListener('scroll', function () { if (data && !liftRaf) liftRaf = requestAnimationFrame(place); }, {passive: true});
  setInterval(function () { if (data) place(); }, 500);     // панель кнопок могла сменить высоту (другая главная кнопка, перенос строк)
  // пункт, который записывается сразу, без окна «Действие» («Источник магии»): итог — строкой под списком, панель обновляется
  function postItem(b) {
    var p = JSON.parse(b.dataset.post), fd = new FormData(), sheet = b.closest('.tp-sheet, .aw-pan');
    Object.keys(p).forEach(function (k) { if (k !== 'url') fd.set(k, p[k]); });
    fd.set('csrf_token', csrf());
    b.disabled = true;
    fetch(p.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json().catch(function () { return {ok: false, error: 'Не удалось записать.'}; }); })
      .then(function (j) {
        var msg = document.createElement('p'); msg.className = 'small tp-msg ' + (j.ok ? 'ok' : 'bad'); msg.setAttribute('role', 'status');
        msg.textContent = j.ok ? '✓ ' + (j.text || 'Записано') : (j.error || 'Не удалось записать.');
        if (sheet) sheet.appendChild(msg);
        if (!j.ok) { b.disabled = false; return; }
        setTimeout(function () { lastFetch = 0; if (last) load(last); if (window.livePoll) window.livePoll(true); }, 900);
      }).catch(function () { b.disabled = false; });
  }
  function click(ev) {
    var b = ev.target.closest('button'); if (!b) return;
    if (b.hasAttribute('data-shut')) { shut(); return; }
    if (lines.length && b.dataset.g) {
      var g = b.dataset.g, from = side && side.contains(b); open = open === g && !from ? '' : g; render();
      var t = side && side.querySelector(from ? '[data-g="' + g + '"]' : '.aw-rm'); if (t) t.focus({preventScroll: true});
      return;
    }
    if (b.dataset.post) { postItem(b); return; }
    if (b.dataset.g) {
      var cur = el.querySelector('.tp-sheet'), curH = cur ? cur.offsetHeight : 0;
      open = open === b.dataset.g ? '' : b.dataset.g; animate = !!open; prevH = open ? curH : 0;
      if (!open && cur && cur.animate && !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) {
        // закрытие: окно уменьшается до нуля, потом перерисовка
        var mb0 = parseFloat(getComputedStyle(cur).marginBottom) || 0;
        cur.style.overflow = 'hidden';
        var c = cur.animate([{height: curH + 'px', marginBottom: mb0 + 'px', opacity: 1}, {height: '0px', marginBottom: '0px', opacity: 0}], {duration: 220, easing: 'cubic-bezier(.4,0,.6,1)', fill: 'forwards'});
        c.onfinish = function () { render(); };
        return;
      }
      render(); return;
    }
    if (b.classList.contains('tp-min')) { setMin(true); open = ''; render(); return; }
    if (b.classList.contains('tp-strip')) { setMin(false); render(); return; }
    if (b.classList.contains('tp-end')) {
      b.disabled = true;
      var fd = new FormData(); fd.set('csrf_token', csrf()); fd.set('cb', data.cb);
      fetch(data.end_url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .then(function () { lastFetch = 0; if (window.livePoll) window.livePoll(true); });    // панель остаётся: отметка сменится на «Не ваш ход»
    }
  }
  function load(t) {
    if (busy) return;
    busy = true; lastFetch = Date.now();
    fetch(t.p_url + '?actor=' + encodeURIComponent(t.p_actor), {credentials: 'same-origin'})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { busy = false; if (j && j.ok) { data = j; data.sig = ''; data.cb = t.p_cb || j.cb; sync(last || t); } })
      .catch(function () { busy = false; });
  }
  /* В окне «Действие» строка — про того, чьё это окно: и гоблина у Мастера, и второго героя или спутника у игрока.
     Ход, таймер и «Закончить ход» берутся из опроса, если опрос о нём же. */
  function own(list) {
    var fm = lines.length && document.getElementById('action-form'); if (!fm || !fm.dataset.panel) return list[0];
    var t = list.filter(function (x) { return x.p_actor === fm.actor.value; })[0], mine = fm.dataset.mine === '1';
    return Object.assign({}, t || {p_state: mine ? 'turn' : 'wait', can_end: mine && fm.hasAttribute('data-gm'), timer: null, mine: mine}, {key: 'form', p_url: fm.dataset.panel, p_actor: fm.actor.value});
  }
  if (lines.length) { var t0 = own([]); if (t0) { last = t0; turnKey = t0.key + '|' + t0.p_actor; load(t0); } }       // строка нужна сразу, а не после первого опроса
  document.addEventListener('live-data', function (e) {
    var t = own((e.detail.turns || []).filter(function (x) { return x.p_url && x.p_actor; }));
    if (!t) { last = null; gone(); return; }
    last = t;
    var key = t.key + '|' + t.p_actor;
    if (key !== turnKey) { turnKey = key; open = ''; load(t); return; }
    sync(t);
    if (Date.now() - lastFetch > (t.mine ? 5000 : 8000)) load(t);       // траты действий видны без перезагрузки страницы
  });
  function shut() { var g = open; open = ''; render(); if (lines.length) { var b = Array.prototype.filter.call(document.querySelectorAll('[data-turn-slot="line"] [data-g="' + g + '"]'), function (x) { return x.offsetParent; })[0]; if (b) b.focus({preventScroll: true}); } }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && open) shut(); });
})();
