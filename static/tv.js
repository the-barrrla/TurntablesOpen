/* Экран на телевизоре (режим наблюдателя): templates/tv.html.
   Раз в 1,5 с спрашивает /tv/state. Если в кампании что-то изменилось или Мастер переключил экран пультом —
   подгружает новое содержимое (/tv/frame) без перезагрузки страницы, чтобы не выйти из полноэкранного режима.
   Анимации — общая библиотека static/fx.js: урон, лечение, состояния (FX.scan), заставки (FX.scene). */
(function () {
  'use strict';
  var CFG = window.TV || {}, doc = document;
  var root = doc.getElementById('tv-root'), main = doc.getElementById('tv-main');
  var cur = {key: root.dataset.key, v: null, seq: null, scroll: 0, logMinute: null};
  var POLL = 1500, IDLE_AFTER = 10 * 60 * 1000;
  var lastChange = Date.now(), loading = false, again = false, failures = 0, lastNavId = CFG.navId || 0;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches; }
  function seen(key) {           // показать один раз на этом телевизоре
    try { if (localStorage.getItem('tv:' + key)) return true; localStorage.setItem('tv:' + key, '1'); } catch (e) { /* без памяти */ }
    return false;
  }

  /* ---------- звук ---------- */
  var actx = null;
  function audio() {
    if (!actx) { var A = window.AudioContext || window.webkitAudioContext; if (A) try { actx = new A(); } catch (e) { actx = null; } }
    return actx;
  }
  var MY = {
    turn: function (a) { FX.tone(a, 523, 0, .14, 'triangle', .14); FX.tone(a, 659, .12, .14, 'triangle', .14); FX.tone(a, 784, .24, .32, 'triangle', .2); },
    ping: function (a) { FX.tone(a, 880, 0, .18, 'sine', .15); FX.tone(a, 1320, .1, .22, 'sine', .1); }
  };
  function sound(kind, tier) {
    var a = actx, fn = (window.FX && FX.TUNES && FX.TUNES[kind]) || MY[kind];
    if (!a || a.state !== 'running' || !fn || (window.Calm && Calm.on()) || (window.DowntimeTV && DowntimeTV.mutes(kind))) return;
    try { fn(a, tier); } catch (e) { /* без звука */ }
  }
  if (window.FX) { FX.onSound = sound; FX.bigScreen = true; }   // гибель и воскрешение — сценой, даже если плитки героя не видно

  /* ---------- начало показа: весь экран, звук, экран не гаснет ---------- */
  var lock = null;
  function wake() {
    if (!navigator.wakeLock || lock || doc.visibilityState !== 'visible') return;
    navigator.wakeLock.request('screen').then(function (l) { lock = l; l.addEventListener('release', function () { lock = null; }); }).catch(function () {});
  }
  doc.addEventListener('visibilitychange', wake);
  function start() {
    var a = audio(); if (a && a.resume) a.resume().catch(function () {});
    var el = doc.documentElement, fs = el.requestFullscreen || el.webkitRequestFullscreen;
    if (fs && !doc.fullscreenElement) try { var p = fs.call(el); if (p && p.catch) p.catch(function () {}); } catch (e) { /* не дали */ }
    wake();
    doc.getElementById('tv-start').hidden = true;
    try { sessionStorage.setItem('tv:started', '1'); } catch (e) { /* ничего */ }
  }
  var startBtn = doc.getElementById('tv-start-btn');
  startBtn.addEventListener('click', start);
  doc.getElementById('tv-start').addEventListener('click', function (e) { if (e.target === this) start(); });
  // после перезагрузки страницы не мешаем картинке: звук включится от первого нажатия на пульте
  try { if (sessionStorage.getItem('tv:started')) doc.getElementById('tv-start').hidden = true; } catch (e) { /* ничего */ }
  // приложение для ТВ (clients/android-tv) разрешает звук без нажатия и уже на весь экран — показ начинается сам
  if (/\bTurntablesTV\//.test(navigator.userAgent)) { doc.documentElement.classList.add('tv-app'); start(); }
  ['pointerdown', 'keydown'].forEach(function (ev) {
    doc.addEventListener(ev, function () { var a = audio(); if (a && a.state === 'suspended') a.resume().catch(function () {}); }, {passive: true});
  });

  /* ---------- курсор и кнопка «Выйти» прячутся, если мышью не двигают ---------- */
  var hideT = null;
  function nudge() {
    doc.body.classList.add('tv-pointer');
    clearTimeout(hideT);
    hideT = setTimeout(function () { doc.body.classList.remove('tv-pointer'); }, 3000);
  }
  doc.addEventListener('mousemove', nudge, {passive: true});

  /* ---------- кнопки телевизора и выбор темы ---------- */
  var selected = null, olderOpen = false, themeTrigger = doc.getElementById('tv-theme-trigger');
  var themeMenu = doc.getElementById('tv-theme-menu');
  function controls() { return Array.from(doc.querySelectorAll('[data-tv-action]')).filter(function (b) { return b.getClientRects().length && !b.closest('[hidden]'); }); }
  function selectControl(b) {
    if (selected) selected.classList.remove('tv-active');
    selected = b;
    if (b) { b.classList.add('tv-active'); b.scrollIntoView({block: 'nearest', inline: 'nearest', behavior: reduced() ? 'instant' : 'smooth'}); }
  }
  function navigate(dir) {
    var list = controls(); if (!list.length) return;
    if (dir === 'press') { (selected && list.includes(selected) ? selected : list[0]).click(); return; }
    if (!selected || !list.includes(selected)) { selectControl(list[0]); return; }
    var a = selected.getBoundingClientRect(), ax = a.left + a.width / 2, ay = a.top + a.height / 2;
    var best = null, score = Infinity;
    list.forEach(function (b) {
      if (b === selected) return;
      var r = b.getBoundingClientRect(), dx = r.left + r.width / 2 - ax, dy = r.top + r.height / 2 - ay;
      if ((dir === 'left' && dx >= -2) || (dir === 'right' && dx <= 2) || (dir === 'up' && dy >= -2) || (dir === 'down' && dy <= 2)) return;
      var primary = dir === 'left' || dir === 'right' ? Math.abs(dx) : Math.abs(dy);
      var cross = dir === 'left' || dir === 'right' ? Math.abs(dy) : Math.abs(dx);
      var value = primary + cross * 2;
      if (value < score) { score = value; best = b; }
    });
    if (best) selectControl(best);
  }
  function setOlder(open, animate) {
    var list = root.querySelector('.tv-log-old'), button = root.querySelector('.tv-old-toggle');
    olderOpen = !!(open && list && button);
    if (!list || !button) return;
    button.setAttribute('aria-expanded', olderOpen ? 'true' : 'false');
    button.firstChild.textContent = olderOpen ? 'Скрыть старые события этой сессии ' : 'Показать старые события этой сессии ';
    list.classList.remove('tv-opening', 'tv-closing');
    if (olderOpen) { list.hidden = false; if (animate && !reduced()) { void list.offsetWidth; list.classList.add('tv-opening'); setTimeout(function () { if (list.isConnected) list.classList.remove('tv-opening'); }, 560); } }
    else if (animate && !reduced() && !list.hidden) {
      list.classList.add('tv-closing');
      setTimeout(function () { if (!olderOpen && list.isConnected) { list.hidden = true; list.classList.remove('tv-closing'); } }, 400);
    } else list.hidden = true;
    var wrap = root.querySelector('.tv-log-wrap');
    if (wrap && animate) wrap.scrollTo({top: 0, behavior: reduced() ? 'instant' : 'smooth'});
  }
  doc.addEventListener('click', function (e) {
    var b = e.target.closest('[data-tv-action]'); if (!b) return;
    selectControl(b);
    if (b.dataset.tvAction === 'older') setOlder(!olderOpen, true);
    if (b.dataset.tvAction === 'theme') {
      themeMenu.hidden = !themeMenu.hidden;
      themeTrigger.setAttribute('aria-expanded', themeMenu.hidden ? 'false' : 'true');
      if (!themeMenu.hidden) selectControl(themeMenu.querySelector('[aria-pressed="true"]') || themeMenu.querySelector('button'));
    }
    if (b.dataset.tvAction === 'theme-option') {
      var fd = new FormData(); fd.set('csrf_token', CFG.csrf); fd.set('theme', b.dataset.themeId);
      fetch(CFG.theme, {method: 'POST', body: fd, credentials: 'same-origin'}).then(function (r) { if (!r.ok) throw r.status; return r.json(); }).then(function (j) {
        applyLook(j.look);
        themeMenu.hidden = true; themeTrigger.setAttribute('aria-expanded', 'false'); selectControl(themeTrigger);
      }).catch(function () { /* прежняя тема остаётся */ });
    }
  });
  doc.addEventListener('keydown', function (e) {
    var dir = {ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right'}[e.key];
    if (dir) { e.preventDefault(); navigate(dir); }
    else if (e.key === 'Enter' && selected && doc.activeElement === doc.body) { e.preventDefault(); navigate('press'); }
  });

  /* ---------- «Отряд» под экран: сколько героев, НПС и строк боя (static/tv.css → .tv-view-*) ----------
     Подбор — десятки замеров, поэтому итог запоминается: пока имена, число карточек и размер экрана те же,
     при новых хитах раскладка ставится сразу, а замер лишь проверяет, что всё влезло. */
  var memo = {};
  function px(v) { return parseFloat(v) || 0; }
  function remPx() { return px(getComputedStyle(doc.documentElement).fontSize) || 16; }
  function narrow() { return matchMedia('(max-aspect-ratio: 1/1)').matches; }     // предпросмотр на телефоне: колонки друг под другом
  function lineH(t) { var cs = getComputedStyle(t); return px(cs.lineHeight) || px(cs.fontSize) * 1.2; }
  // текст не длиннее lines строк и не вылезает вбок: длинное слово не рвётся по буквам — тогда текст чуть мельче
  function textOK(t, lines) { return t.scrollWidth <= t.clientWidth + 1 && t.scrollHeight <= lineH(t) * (lines + .4); }
  function fitTexts(list, lines, min, out) {     // все разом: на шаг один замер, уменьшается только то, что не влезло
    list.forEach(function (t) { t.style.fontSize = ''; });
    var base = list.map(function (t) { return px(getComputedStyle(t).fontSize); }), scale = out || [];
    list.forEach(function (t, i) { scale[i] = 1; });     // out — сюда же доля уменьшения каждого текста
    var bad = list.map(function (t, i) { return i; }).filter(function (i) { return !textOK(list[i], lines); });
    while (bad.length) {
      bad = bad.filter(function (i) { return scale[i] > min + .001; });
      bad.forEach(function (i) { scale[i] -= .05; list[i].style.fontSize = (base[i] * scale[i]).toFixed(1) + 'px'; });
      bad = bad.filter(function (i) { return !textOK(list[i], lines); });
    }
    return list.every(function (t) { return textOK(t, lines); });
  }
  function q(el, sel) { return Array.from(el.querySelectorAll(sel)); }
  function text(el, sel) { var t = el.querySelector(sel); return t ? t.textContent : ''; }
  function keyOf(parts) { return [innerWidth, innerHeight, remPx(), doc.documentElement.dataset.style].concat(parts).join('|'); }

  // спокойно: герои ровной сеткой по центру; перебираем число столбцов и вид ячейки (портрет слева или сверху),
  // берём, где портрет крупнее, а пустых мест меньше
  function fitCalm(grid) {
    var box = grid.querySelector('.tv-heroes'), cards = box ? q(box, '.tv-hero') : [], n = cards.length;
    if (!n || !box.clientWidth || !box.clientHeight) return;
    var w = box.clientWidth, h = box.clientHeight, gap = px(getComputedStyle(box).columnGap);
    var texts = q(box, '.tv-hero-name, .tv-hero-sub'), names = q(box, '.tv-hero-name'), subs = q(box, '.tv-hero-sub');
    var key = keyOf([w, h].concat(cards.map(function (c) {
      return c.className + ':' + text(c, '.tv-hero-name') + '/' + text(c, '.tv-hero-sub') + '/' + c.querySelectorAll('.tv-chips > *, .tv-down, .tv-hero-shape').length;
    })));
    function set(m) {
      box.style.setProperty('--party-cols', m.cols); box.style.setProperty('--party-rows', Math.ceil(n / m.cols));
      box.classList.toggle('tall', m.tall);
      box.style.setProperty('--hero-factor', m.f.toFixed(2));
      if (m.tall) box.style.setProperty('--tall-av', Math.round(m.av) + 'px'); else box.style.removeProperty('--tall-av');
    }
    function fits() {
      var ok = fitTexts(names, 2, .76);
      fitTexts(subs, 2, .76);                          // подпись длиннее двух строк обрежется многоточием
      return ok && cards.every(function (c) {
        return c.scrollHeight <= c.clientHeight + 2 && c.scrollWidth <= c.clientWidth + 2 &&
          q(c, '.tv-hp').every(function (t) { return t.scrollWidth <= t.clientWidth + 1; });
      });
    }
    var m = memo.calm;
    if (m && m.key === key) {
      set(m);
      texts.forEach(function (t, i) { t.style.fontSize = m.fs[i] || ''; });
      if (cards.every(function (c) { return c.scrollHeight <= c.clientHeight + 2 && c.scrollWidth <= c.clientWidth + 2; })) return;
    }
    function run(cols, f0, tall) {
      var mm = {cols: cols, tall: tall, f: f0, av: 0};
      set(mm);
      var cell = cards[0], base = tall ? Math.min(cell.clientWidth * .6, cell.clientHeight * .5) : 0;
      mm.av = base;
      set(mm);
      while (mm.f > .2 && !fits()) { mm.f = Math.max(.2, mm.f * .92); mm.av = base * mm.f / f0; set(mm); }
      var av = box.querySelector('.tv-avatar');
      mm.size = av ? av.offsetWidth : 0;
      return mm;
    }
    var best = null, lastRows = 0;
    for (var cols = 1; cols <= Math.min(n, 8); cols++) {
      var rows = Math.ceil(n / cols);
      if (rows === lastRows) continue;                 // столько же рядов, но больше пустых ячеек — хуже
      lastRows = rows;
      var cw = (w - (cols - 1) * gap) / cols, ch = (h - (rows - 1) * gap) / rows, f0 = Math.min(1.7, cw / 250, ch / 135);
      if (f0 < .3) continue;
      [false, true].forEach(function (tall) {
        if (tall ? ch < cw * .6 : ch > cw * 2.5) return;
        var r = run(cols, f0, tall);
        r.score = r.size * (1 - .04 * (rows * cols - n));
        if (!best || r.score > best.score) best = r;
      });
    }
    if (!best) return;
    set(best);
    fits();
    best.key = key;
    best.fs = texts.map(function (t) { return t.style.fontSize; });
    memo.calm = best;
  }

  // сцена и погоня: герои полосой внизу — поровну в каждом ряду (8 = 4 + 4, а не 6 + 2)
  function fitStrip(grid) {
    var box = grid.querySelector('.tv-heroes'), n = box ? box.querySelectorAll('.tv-hero').length : 0;
    if (!n) return;
    var rem = remPx(), gap = px(getComputedStyle(box).columnGap), per = Math.max(1, Math.floor((box.clientWidth + gap) / (10 * rem + gap)));
    box.style.setProperty('--strip-cols', Math.ceil(n / Math.ceil(n / per)));
  }

  // бой: строй в 1–3 столбца и крупнее, пока влезает; не влез и плотным — очередь с текущего хода, хвост — «и ещё N»
  function fitOrder(grid) {
    var ord = grid.querySelector('.tv-order'), center = grid.querySelector('.tv-center');
    if (!ord || !center) return;
    q(ord, '.tv-round-sep, .tv-more').forEach(function (li) { li.remove(); });       // прошлая очередь (замер при смене размера)
    var rows = q(ord, ':scope > .tv-cb-row'), names = q(ord, '.tv-cb-name');
    if (!rows.length) return;
    rows.forEach(function (li, i) { if (li.dataset.ord === undefined) li.dataset.ord = i; li.style.display = ''; });
    var sorted = rows.slice().sort(function (a, b) { return a.dataset.ord - b.dataset.ord; });
    if (sorted.some(function (li, i) { return li !== rows[i]; })) { sorted.forEach(function (li) { ord.appendChild(li); }); rows = sorted; }
    function avail() { return center.getBoundingClientRect().bottom - ord.getBoundingClientRect().top - 4; }
    function tall() { return ord.getBoundingClientRect().height; }
    function fitsNow() { return tall() <= avail() + 1; }
    function shownCount() { return Array.from(ord.children).filter(function (li) { return li.style.display !== 'none'; }).length; }
    function setCols(c) { ord.classList.add('flow'); ord.classList.toggle('stack', c >= 3); ord.style.setProperty('--order-cols', c); ord.style.setProperty('--order-rows', Math.ceil(shownCount() / c)); }
    function setZoom(z) { ord.style.setProperty('--cb-zoom', z.toFixed(3)); }
    var key = keyOf([center.clientWidth, center.clientHeight, Math.round(ord.getBoundingClientRect().top - center.getBoundingClientRect().top)].concat(rows.map(function (li) {
      return li.dataset.cb + ':' + li.className.replace(/\b(current|tv-arriving)\b/g, '') + ':' + text(li, '.tv-cb-name') + ':' + li.querySelectorAll('.tv-chips > *, .tv-down').length;
    })));
    var m = memo.order;
    if (m && m.key === key) {
      ord.classList.toggle('tight', m.mode !== 'cols');
      setZoom(m.zoom); setCols(m.cols);
      names.forEach(function (t, i) { t.style.fontSize = m.fs[i] || ''; });
      if (m.mode === 'queue') { queue(); return; }
      if (fitsNow()) return;
    }
    m = {key: key, mode: 'cols', cols: 0, zoom: 1};
    ord.classList.remove('tight'); setZoom(1);
    for (var c = 1; c <= 3; c++) { setCols(c); fitTexts(names, 2, .8); if (fitsNow()) { m.cols = c; break; } }
    if (!m.cols) {                                     // плотнее и чуть мельче, до 0,9
      m.cols = 3; m.mode = 'tight'; ord.classList.add('tight'); setCols(3);
      var z = 1;
      fitTexts(names, 2, .8);
      while (!fitsNow() && z > .9) { z -= .05; setZoom(z); fitTexts(names, 2, .8); }
      m.zoom = z;
      if (!fitsNow()) m.mode = 'queue';
    }
    if (m.mode === 'cols') {      // место есть — крупнее (до 1,5), пока имена в две строки и не мельче, чем при обычном размере
      var s0 = [], s1 = [];
      fitTexts(names, 2, .8, s0);
      var zz = Math.max(1, Math.min(1.5, avail() / tall()));
      var same = function () {
        fitTexts(names, 2, .8, s1);
        return s1.every(function (v, i) { return v * zz >= s0[i] - .001; }) && names.every(function (t) { return textOK(t, 2); }) && fitsNow();
      };
      setZoom(zz);
      while (zz > 1 && !same()) { zz = Math.max(1, zz - .05); setZoom(zz); }
      fitTexts(names, 2, .8);
      m.zoom = zz;
    }
    m.fs = names.map(function (t) { return t.style.fontSize; });
    memo.order = m;
    if (m.mode === 'queue') queue();

    function queue() {
      var cur = Math.max(0, rows.findIndex(function (li) { return li.classList.contains('current'); }));
      var turn = rows.slice(cur).concat(rows.slice(0, cur));
      turn.forEach(function (li) { ord.appendChild(li); });
      if (cur > 0) {
        var sep = doc.createElement('li'); sep.className = 'tv-round-sep'; sep.textContent = 'следующий раунд';
        ord.insertBefore(sep, rows[0]);
      }
      var more = doc.createElement('li'); more.className = 'tv-more'; ord.appendChild(more);
      var items = Array.from(ord.children).filter(function (li) { return li !== more; });
      function show(k) {
        items.forEach(function (li, i) { li.style.display = i >= k ? 'none' : ''; });
        var left = items.slice(k).filter(function (li) { return li.classList.contains('tv-cb-row'); }).length;
        more.style.display = left ? '' : 'none';
        more.textContent = 'и ещё ' + left + ' — дальше по кругу';
        setCols(3);
        return fitsNow();
      }
      var lo = Math.min(3, items.length), hi = items.length;      // больше всего строк, которые влезают
      if (show(hi)) return;
      while (hi - lo > 1) { var mid = (lo + hi) >> 1; if (show(mid)) lo = mid; else hi = mid; }
      if (items[lo - 1] && items[lo - 1].classList.contains('tv-round-sep')) lo--;      // черта раунда не висит последней
      show(lo);
    }
  }

  // погоня: дорожка и список во весь центр, участники в два столбца
  function fitChase(grid) {
    var chase = grid.querySelector('#chase'), center = grid.querySelector('.tv-center');
    if (!chase || !center) return;
    var list = chase.querySelector('.chase-list');
    if (list) list.style.setProperty('--chase-rows', Math.ceil(list.children.length / 2));
    chase.style.setProperty('--chase-zoom', 1);
    var room = center.clientHeight, z = Math.max(.8, Math.min(1.6, room / Math.max(1, chase.getBoundingClientRect().height)));
    chase.style.setProperty('--chase-zoom', z.toFixed(3));
    // крупнее — уже строки (ширина та же), подписи переносятся сильнее: уменьшаем, пока не влезет
    while (z > .8 && chase.getBoundingClientRect().height > room) { z -= .04; chase.style.setProperty('--chase-zoom', z.toFixed(3)); }
  }

  // НПС в сцене: один — «досье»; больше — ровный ряд карточек одной высоты; перебираем столбцы, форму портрета и
  // «портрет слева», берём, где портрет крупнее, а ряд полнее
  function fitScene(grid) {
    var npcs = grid.querySelector('.tv-npcs'), cards = npcs ? Array.from(npcs.children) : [], n = cards.length;
    if (!n) return;
    var names = q(npcs, '.tv-npc-name');
    npcs.classList.remove('solo', 'side'); npcs.style.maxWidth = '';
    cards.forEach(function (c) { c.style.height = ''; });
    var W = npcs.clientWidth, H = npcs.clientHeight, rem = remPx(), gap = Math.round(rem * .85);
    if (!W || !H) return;
    var key = keyOf([W, H].concat(cards.map(function (c) { return text(c, '.tv-npc-name') + ':' + c.textContent.length + ':' + c.children[0].tagName; })));
    var m = memo.scene;
    function set(t) {
      npcs.classList.toggle('solo', !!t.solo); npcs.classList.toggle('side', !!t.side);
      npcs.style.setProperty('--npc-gap', gap + 'px');
      npcs.style.setProperty('--npc-fs', t.fs.toFixed(1) + 'px');
      if (t.solo) { npcs.style.setProperty('--npc-h', Math.floor(t.h) + 'px'); npcs.style.setProperty('--solo-text', Math.floor(t.text) + 'px'); return; }
      npcs.style.setProperty('--npc-w', t.w + 'px'); npcs.style.setProperty('--npc-ar', t.ar);
    }
    if (m && m.key === key) {
      set(m);
      names.forEach(function (t, i) { t.style.fontSize = m.nfs[i] || ''; });
      if (!m.solo) { npcs.style.maxWidth = m.maxW + 'px'; cards.forEach(function (c) { c.style.height = m.cardH + 'px'; }); }
      return;
    }
    if (n === 1) {
      var hh = Math.max(8 * rem, Math.min(H - 8, (W - 20 * rem) * 1.25));
      m = {solo: true, h: hh, text: Math.min(W - hh * .8 - 4, 33 * rem), fs: 3 * rem};
      set(m); fitTexts(names, 2, .6);
      while (cards[0].offsetHeight > H + 1 && m.fs > 1.3 * rem) { m.fs *= .92; set(m); fitTexts(names, 2, .6); }    // длинное описание — текст мельче
    } else {
      var fsFor = function (w) { return Math.max(1.15 * rem, Math.min(2 * rem, w * .085)); };
      var tryOne = function (cols, w, ar, side) {
        set({w: w, ar: ar, side: side, fs: fsFor(side ? w * .62 : w)});
        fitTexts(names, 2, .7);
        var hMax = Math.max.apply(null, cards.map(function (c) { return c.offsetHeight; })), r = Math.ceil(n / cols);
        return r * hMax + (r - 1) * gap;               // все карточки одной высоты — по самой высокой
      };
      var best = null, lastRows = 0;
      for (var cols = 1; cols <= n; cols++) {
        var rws = Math.ceil(n / cols);
        if (rws > 3 || rws === lastRows) continue;
        lastRows = rws;
        var wMax = Math.floor((W - (cols - 1) * gap) / cols - 2), wMin = Math.min(wMax, Math.round(6 * rem));
        [1.5, 1.25, 1].forEach(function (ar) {
          [false, true].forEach(function (side) {
            if (side && cols > 2) return;
            var w = wMax;
            if (tryOne(cols, w, ar, side) > H) {           // самая широкая, при которой ряды влезают по высоте
              var lo = wMin, hi = wMax;
              while (hi - lo > 4) { var mid = Math.round((lo + hi) / 2); if (tryOne(cols, mid, ar, side) <= H) lo = mid; else hi = mid; }
              w = lo;
            }
            var k = Math.min(cols, n), pw = side ? w * .55 : w, fill = Math.min(1, (k * w + (k - 1) * gap) / W);
            var score = pw * Math.sqrt(ar) * (1 - .04 * (rws * cols - n)) * (.85 + .15 * fill);
            if (!best || score > best.score) best = {cols: cols, w: w, ar: ar, side: side, score: score, fs: fsFor(side ? w * .62 : w)};
          });
        });
      }
      m = best;
      set(m); fitTexts(names, 2, .7);
      m.maxW = m.cols * m.w + (m.cols - 1) * gap + 2;          // ширина ровно под столбцы: 5 = 3 + 2, неполный ряд по центру
      npcs.style.maxWidth = m.maxW + 'px';
      m.cardH = Math.max.apply(null, cards.map(function (c) { return c.offsetHeight; }));
      cards.forEach(function (c) { c.style.height = m.cardH + 'px'; });
    }
    m.key = key;
    m.nfs = names.map(function (t) { return t.style.fontSize; });
    memo.scene = m;
  }

  // чтение: широкая таблица или код не вылезают за край — тогда текст мельче (не меньше обычного)
  function fitRead() {
    var r = root.querySelector('.tv-read');
    if (!r) return;
    r.style.removeProperty('--read-z');
    if (narrow()) return;
    var z = px(getComputedStyle(r).zoom) || 1, over = 1;
    [r].concat(q(r, '.xs-wrap, pre, table')).forEach(function (el) { if (el.clientWidth) over = Math.max(over, el.scrollWidth / el.clientWidth); });
    if (over > 1.01 && z > 1) r.style.setProperty('--read-z', Math.max(1, z / over).toFixed(3));
  }

  function fit() {
    fitRead();
    var grid = root.querySelector('.tv-grid'), view = grid && (grid.className.match(/\btv-view-(\w+)/) || [])[1];
    if (!view || narrow()) return;
    if (view === 'calm') fitCalm(grid);
    else if (view === 'combat') fitOrder(grid);
    else { fitStrip(grid); if (view === 'scene') fitScene(grid); else fitChase(grid); }
  }
  window.addEventListener('resize', fit);
  if (doc.fonts && doc.fonts.ready) doc.fonts.ready.then(function () { memo = {}; fit(); });      // замер со шрифтом стиля, а не запасным

  /* ---------- время суток в мире: фон экрана за содержимым (шапка несёт data-sky) ---------- */
  var skyEl = doc.getElementById('tv-sky');
  function sky() {
    if (!skyEl) return;
    var s = root.querySelector('[data-sky]');
    skyEl.dataset.part = s ? s.dataset.sky : '';
  }

  /* ---------- часы ---------- */
  function clock() {
    var d = new Date(), t = ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2);
    doc.querySelectorAll('.tv-clock').forEach(function (el) { el.textContent = t; });
  }
  setInterval(clock, 10000);

  /* ---------- масштаб и прокрутка — с пульта, без перерисовки ---------- */
  /* Стиль и тема экрана — с пульта Мастера: меняются на лету, без перезагрузки
     (после перезагрузки телевизор снова ждал бы «Начать показ»). Темы всех стилей — в tokens.css, подписи стиля — в своём файле. */
  /* Смена стиля или темы проявляется кругом из центра экрана, как смена темы на сайте (_appearance_script.html).
     Новый вид показывается, когда загрузились файл стиля и его шрифты (не дольше 2,5 с). */
  var lookBusy = false;
  function applyLook(l) {
    var h = doc.documentElement;
    if (!l || lookBusy || (h.dataset.style === l.style && h.dataset.theme === l.theme)) return;
    if (!doc.startViewTransition || reduced() || doc.hidden) { changeLook(l); return; }
    lookBusy = true;
    var vt = doc.startViewTransition(function () {
      var loads = changeLook(l).map(function (link) {
        return new Promise(function (ok) { link.addEventListener('load', ok, {once: true}); link.addEventListener('error', ok, {once: true}); });
      });
      var ready = Promise.all(loads).then(function () { return doc.fonts && doc.fonts.ready; });
      return Promise.race([ready, new Promise(function (ok) { setTimeout(ok, 2500); })]);
    });
    vt.ready.then(function () {
      var w = innerWidth, hh = innerHeight, r = Math.hypot(w / 2, hh / 2), at = ' at ' + w / 2 + 'px ' + hh / 2 + 'px)';
      var ease = 'cubic-bezier(.65, 0, .25, 1)';
      h.animate({clipPath: ['circle(0px' + at, 'circle(' + r + 'px' + at]}, {duration: 1100, easing: ease, pseudoElement: '::view-transition-new(root)'});
    }).catch(function () {});
    vt.finished.catch(function () {}).then(function () { lookBusy = false; });
  }
  // меняет вид сразу; возвращает подменённые файлы стиля, чтобы переход дождался их загрузки
  function changeLook(l) {
    var h = doc.documentElement, swapped = [];
    if (h.dataset.style !== l.style) {
      var link = doc.getElementById('tv-style-css');
      if (link && link.getAttribute('href') !== l.css) { link.href = l.css; swapped.push(link); }
      var fl = doc.getElementById('tv-font-css');   // шрифты нового стиля
      if (fl && l.fonts && fl.getAttribute('href') !== l.fonts) { fl.href = l.fonts; swapped.push(fl); }
      h.dataset.style = l.style; h.dataset.font = l.font;
      var title = themeMenu.querySelector('.tv-theme-title');
      themeMenu.textContent = ''; if (title) themeMenu.appendChild(title);
      l.themes.forEach(function (t) {
        var o = doc.createElement('button'); o.type = 'button'; o.className = 'tv-theme-option';
        o.dataset.tvAction = 'theme-option'; o.dataset.themeId = t.id; o.dataset.scheme = t.scheme; o.dataset.bg = t.bg;
        var sw = doc.createElement('span'); sw.className = 'tv-theme-swatch'; sw.style.background = t.bg; sw.style.borderColor = t.accent;
        o.appendChild(sw); o.appendChild(doc.createTextNode(t.name)); themeMenu.appendChild(o);
      });
    }
    swapped.forEach(function (link) { link.addEventListener('load', function () { memo = {}; fit(); }, {once: true}); });   // у стиля свои шрифты
    h.dataset.theme = l.theme;
    delete h.dataset.themeBase;
    h.style.cssText = h.style.cssText.replace(/--custom-[\w-]+:[^;]+;?/g, '');
    doc.querySelector('meta[name="theme-color"]').content = l.bg;
    doc.querySelector('meta[name="color-scheme"]').content = l.scheme;
    themeMenu.querySelectorAll('button').forEach(function (x) { x.setAttribute('aria-pressed', x.dataset.themeId === l.theme ? 'true' : 'false'); });
    return swapped;
  }

  var tvz = null;
  function applyScreen(s) {
    applyLook(s.look);
    if (window.TVScenes && s.look) TVScenes.set(s.look.saver);      // заставка перерыва и простоя (static/tv-scenes.js)
    var b = doc.body;
    b.className = b.className.replace(/\b(layout|page)-[\w-]+/g, '').replace(/\s+/g, ' ').trim() + ' page-' + s.page;
    var z = (s.zoom || 100) / 100;
    if (z !== tvz) {                 // масштаб с пульта меняет rem — раскладку «Отряда» подбираем заново
      var first = tvz === null;
      tvz = z; doc.documentElement.style.setProperty('--tvz', z);
      if (!first) requestAnimationFrame(fit);
    }
    if (s.scroll !== cur.scroll || s.key !== cur.key) {
      cur.scroll = s.scroll;
      var step = Math.round(main.clientHeight * 0.6);
      main.scrollTo({top: s.scroll * step, behavior: reduced() ? 'auto' : 'smooth'});
    }
  }

  /* ---------- перерисовка содержимого ---------- */
  function rectOf(el) { var r = el.getBoundingClientRect(); return {left: r.left, top: r.top, width: r.width, height: r.height}; }
  function place(el, r) { el.style.left = r.left + 'px'; el.style.top = r.top + 'px'; el.style.width = r.width + 'px'; el.style.height = r.height + 'px'; }
  function glide(from, toEl) {    // подсветка хода «перелетает» к следующему участнику
    if (reduced() || !from || !toEl) return;
    var g = doc.createElement('div');
    g.className = 'tv-glide';
    place(g, from);
    doc.body.appendChild(g);
    toEl.classList.add('tv-arriving');
    void g.offsetWidth;
    place(g, rectOf(toEl));
    setTimeout(function () { g.classList.add('out'); toEl.classList.remove('tv-arriving'); }, 650);
    setTimeout(function () { g.remove(); }, 1100);
  }
  function maxLogId(box) {
    var m = 0;
    box.querySelectorAll('.tv-log [data-id]').forEach(function (li) { m = Math.max(m, +li.dataset.id || 0); });
    return m;
  }
  // Эффект на карточке ещё играет — перерисуем после него, как на сайте (static/live.js): новая разметка обрывает анимацию.
  // Мастер переключил экран — сразу; дольше шести секунд подряд не ждём, иначе в гуще боя хиты отстанут
  var heldAt = 0, heldT = null;
  function refresh(keyChanged) {
    if (loading) { again = true; return; }
    clearTimeout(heldT);
    if (!keyChanged && window.FX && FX.cardsBusy && FX.cardsBusy()) {
      if (!heldAt) heldAt = Date.now();
      if (Date.now() - heldAt < 6000) { heldT = setTimeout(refresh, 150); return; }
    }
    heldAt = 0;
    loading = true;
    fetch(CFG.frame, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) {
      if (r.status === 401 || r.redirected) { location.reload(); throw 'reload'; }
      if (!r.ok) throw r.status;
      return r.json();
    }).then(function (j) {
      var oldRow = root.querySelector('.tv-cb-row.current'), oldRect = oldRow ? rectOf(oldRow) : null, oldCb = oldRow ? oldRow.dataset.cb : null;
      var oldTurn = root.querySelector('.tv-turn'), oldTurnKey = oldTurn ? oldTurn.dataset.turn : null;
      var oldLog = maxLogId(root), pageChanged = j.key !== root.dataset.key;
      var oldCards = {};
      root.querySelectorAll('.tv-hero[data-fx-key]').forEach(function (el) { oldCards[el.getAttribute('data-fx-key')] = rectOf(el); });
      var selectedAction = selected && selected.dataset.tvAction, selectedTheme = selected && selected.dataset.themeId;
      root.innerHTML = j.html;
      root.dataset.key = j.key;
      setOlder(olderOpen && !pageChanged, false);
      fit();
      if (window.HeroCards) HeroCards.dress();                       // ячейки, чьи карточки ещё не прилетели (static/hero-cards.js)
      document.dispatchEvent(new CustomEvent('live:refreshed'));     // для плавной смены чисел (static/motion.js)
      if (selected && !selected.isConnected) selectControl(root.querySelector('[data-tv-action="' + selectedAction + '"]') || themeTrigger);
      if (selectedTheme && !themeMenu.hidden) selectControl(themeMenu.querySelector('[data-theme-id="' + selectedTheme + '"]'));
      if (!pageChanged && !reduced()) root.querySelectorAll('.tv-hero[data-fx-key]').forEach(function (el) {
        var before = oldCards[el.getAttribute('data-fx-key')]; if (!before || !before.width) return;     // из боя (карточки были скрыты) — без полёта
        var after = rectOf(el); if (!after.width) return;
        var dx = before.left - after.left, dy = before.top - after.top;
        if (Math.abs(dx) + Math.abs(dy) > 15) el.animate([{transform: 'translate(' + dx + 'px,' + dy + 'px) scale(' + (before.width / Math.max(after.width, 1)) + ')', opacity: .7}, {transform: 'none', opacity: 1}], {duration: 700, easing: 'cubic-bezier(.2,.8,.2,1)'});
      });
      readTimer();
      clock();
      sky();
      if (window.FX) FX.scan(root);
      if (pageChanged) {
        main.scrollTop = 0;
        if (!reduced()) { root.classList.remove('tv-swap'); void root.offsetWidth; root.classList.add('tv-swap'); }
        return;
      }
      var newRow = root.querySelector('.tv-cb-row.current');
      if (oldRow && newRow && newRow.dataset.cb !== oldCb) glide(oldRect, newRow);
      var t = root.querySelector('.tv-turn');
      if (t && t.dataset.turn !== oldTurnKey) { sound('turn'); if (!reduced()) t.classList.add('pulse'); }
      if (oldLog) root.querySelectorAll('.tv-log [data-id]').forEach(function (li) { if (+li.dataset.id > oldLog) li.classList.add('tv-new'); });
      var log = root.querySelector('.tv-log-wrap'); if (log) log.scrollTop = 0;
    }).catch(function () { /* в следующий раз */ }).then(function () {
      loading = false;
      if (again) { again = false; refresh(); }
    });
  }

  /* ---------- таймер хода: отсчитываем на телевизоре сами, пока сервер не пришлёт новое состояние ---------- */
  var turnTimer = null;
  function readTimer() {
    var t = root.querySelector('.tv-turn[data-left]');
    turnTimer = t ? {key: t.dataset.turn, left: +t.dataset.left, limit: +t.dataset.limit, paused: t.dataset.paused === '1', at: Date.now(), beeped: false} : null;
    if (turnTimer && turnTimer.left <= 0) turnTimer.beeped = true;     // уже истекло до обновления — не пищим
  }
  setInterval(function () {
    var t = root.querySelector('.tv-turn[data-left]'); if (!t || !turnTimer) return;
    var left = turnTimer.paused ? turnTimer.left : Math.max(0, turnTimer.left - (Date.now() - turnTimer.at) / 1000);
    var txt = t.querySelector('.tv-timer-text'), bar = t.querySelector('.tv-timer-bar i');
    if (txt) txt.textContent = (turnTimer.paused ? '⏸ ' : '') + fmtSec(left);
    if (bar) bar.style.width = (turnTimer.limit ? 100 * left / turnTimer.limit : 0).toFixed(1) + '%';
    t.classList.toggle('low', !turnTimer.paused && left > 0 && left <= 10);
    t.classList.toggle('late', left <= 0);
    if (left <= 0 && !turnTimer.beeped) { turnTimer.beeped = true; sound('ping'); }
  }, 250);

  /* ---------- материал, показанный всем ---------- */
  var ho = null;
  function fmtSec(s) { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
  function hoTick() {
    if (!ho) return;
    if (ho.endAt) {
      var left = (ho.endAt - Date.now()) / 1000, p = Math.max(0, Math.min(100, 100 * left / ho.total));
      ho.el.style.setProperty('--p', p.toFixed(2));
      var d = ho.el.querySelector('.ho-digits'); if (d) d.textContent = fmtSec(left);
      ho.el.classList.toggle('ending', left <= 5);
      if (left <= 0) { hoClose(); return; }
    }
    ho.raf = requestAnimationFrame(hoTick);
  }
  function hoClose() {
    if (!ho) return;
    var el = ho.el;
    cancelAnimationFrame(ho.raf);
    ho = null;
    el.classList.add('out');
    setTimeout(function () { el.remove(); }, 380);
  }
  var hoWait = null, hoQuiet = '';          // материал, чья сцена (конверт, лист на булавке) сейчас идёт; после неё окно открывается без звука
  if (window.FX) FX.onIdle(function () { var i = hoWait; if (i) { hoWait = null; hoQuiet = i.key; showHandout(i); } });
  function showHandout(info) {
    if (hoWait && (!info || info.key !== hoWait.key)) hoWait = null;        // Мастер убрал или сменил материал, пока шла сцена
    if (!info) { if (ho) hoClose(); return; }
    if (ho && ho.key === info.key) {
      if (info.left !== null && ho.endAt && Math.abs((ho.endAt - Date.now()) / 1000 - info.left) > 1.5) ho.endAt = Date.now() + info.left * 1000;
      return;
    }
    if (ho) hoClose();
    var timed = info.left !== null && info.left !== undefined, m = '';
    if (hoWait && hoWait.key === info.key) return;                          // идёт сцена — окно следом
    if (window.FX && FX.SCENES_NEXT.handout && info.kind !== 'video' && info.kind !== 'audio' && !(timed && info.left < 20) && !FX.busy() && !seen('ho-fx:' + info.key)) {
      hoWait = info;
      FX.scene('handout', {title: info.title, img: info.kind === 'image' ? info.src : ''});
      return;
    }
    if (info.kind === 'image' && info.src) m = '<img src="' + esc(info.src) + '" alt="' + esc(info.title) + '">';
    else if (info.kind === 'video' && info.src) m = '<video src="' + esc(info.src) + '" playsinline autoplay></video>';
    else if (info.kind === 'audio' && info.src) m = '<div class="ho-audio">' + window.ic('u-bell') + '<audio src="' + esc(info.src) + '" autoplay></audio></div>';
    if (info.html) m += '<div class="wiki ho-text' + (m ? ' caption' : '') + '">' + info.html + '</div>';
    var el = doc.createElement('div');
    el.className = 'ho-overlay tv-ho' + (timed && info.countdown ? ' timed' : '') + (hoQuiet === info.key ? ' after-fx' : '');
    el.innerHTML = '<div class="ho-stage"><div class="ho-frame kind-' + esc(info.kind) + '"><div class="ho-media">' + (m || '<p>' + esc(info.title) + '</p>') + '</div></div>' +
      '<div class="ho-bar"><b class="ho-title">' + esc(info.title) + '</b>' +
      (timed && info.countdown ? '<span class="ho-timer"><i class="ho-dial"></i><span class="ho-digits"></span></span>' : '') + '</div></div>';
    doc.body.appendChild(el);
    ho = {key: info.key, el: el, total: info.total || info.left || 1, endAt: timed ? Date.now() + info.left * 1000 : null};
    var media = el.querySelector('video, audio');
    if (media && media.play) media.play().catch(function () { /* браузер не дал включить звук сам */ });
    if (hoQuiet !== info.key) sound(FX.TUNES && FX.TUNES.handout ? 'handout' : 'ping');
    hoTick();
  }

  /* ---------- заставка, если долго ничего не происходит ---------- */
  var idleEl = doc.getElementById('tv-idle');
  function changed() {
    lastChange = Date.now();
    if (!idleEl.hidden) { idleEl.classList.add('out'); setTimeout(function () { idleEl.hidden = true; idleEl.classList.remove('out'); }, 900); if (window.TVScenes) TVScenes.want('idle', false); }
  }
  setInterval(function () {
    if (idleEl.hidden && !ho && Date.now() - lastChange > IDLE_AFTER && !(window.FX && FX.busy())) { idleEl.hidden = false; if (window.TVScenes) TVScenes.want('idle', true); }
  }, 10000);

  /* ---------- опрос ---------- */
  var waiting = {fight: null, camp: null};      // «Бой!» и привал висят, пока ждут людей (static/fx-table.js)
  function poll() {
    fetch(CFG.state, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) {
      if (r.redirected || r.status === 401 || r.status === 403) { location.reload(); throw 'reload'; }
      if (!r.ok) throw r.status;
      return r.json();
    }).then(function (j) {
      failures = 0;
      if (window.Calm) Calm.tv(j.calm);          // «Тихая сессия»: сцены этого же опроса уже станут сообщениями
      doc.body.classList.remove('tv-offline');
      var s = j.screen, keyChanged = s.key !== cur.key, vChanged = cur.v !== null && j.v !== cur.v;
      var minuteChanged = cur.logMinute !== null && j.log_minute !== cur.logMinute;
      if (keyChanged || vChanged || (cur.seq !== null && s.seq !== cur.seq)) changed();
      applyScreen(s);
      // поле (static/vtt.js) обновляет себя само, по своим ревизиям: при изменениях кампании экран не перерисовываем — иначе камера и фишки дёргались бы
      var field = !keyChanged && root.querySelector('[data-vtt][data-keep]');
      if (field) { if (vChanged) document.dispatchEvent(new CustomEvent('vtt:poke')); }
      else if (keyChanged || vChanged || (minuteChanged && s.page === 'party')) refresh(keyChanged);
      (j.nav_commands || []).forEach(function (command) {
        if (command.id > lastNavId) { navigate(command.direction); lastNavId = command.id; }
      });
      cur.key = s.key; cur.v = j.v; cur.seq = s.seq; cur.logMinute = j.log_minute;
      if (window.TVWeather) TVWeather.update(j.brk || !idleEl.hidden ? null : j.sky || null, s.page);       // погода кампании за карточками и поверх карты (static/tv-weather.js)
      if (window.Break) Break.tv(j.brk || null);       // перерыв: экран у костра (static/break.js)
      if (window.BookTV && BookTV.update(j.book || null, (s.zoom || 100) / 100)) changed();       // книга: листает Мастер (static/books-tv.js)
      if (window.TavernTV && TavernTV.update(j.tavern || null)) changed();       // игры в таверне: круглый стол (static/tavern-games-tv.js)
      if (window.PartyVote && PartyVote.tv(j.vote || null)) changed();       // голосование отряда: столбики (static/vote.js)
      if (window.ShopTV && ShopTV.update(j.shop || null)) changed();       // лавка: витрина и покупки (static/shop-tv.js)
      if (window.AuctionTV && AuctionTV.update(j.auction || null)) changed();       // аукцион: зал, лот, молоток (static/auction-tv.js)
      if (window.DowntimeTV && DowntimeTV.update(j.downtime || null)) changed();       // простой: город, броски, итог (static/downtime-tv.js)
      if (window.ContractTV && ContractTV.update(j.contract || null)) changed();       // договор: лист на столе, печать, расплата (static/contracts-tv.js)
      if (window.BoonTV && BoonTV.update(j.boon || null)) changed();       // дар герою: общая сцена (static/boon-scene.js)
      if (window.TornTV && TornTV.update(j.torn || null)) changed();       // «Карта по кускам»: стол и сборка (static/torn-tv.js)
      if (window.Stage && Stage.tv(j.stage || null)) changed();       // «Сцены за столом»: их показывает Мастер (static/tv-stage.js)
      var zeroUp = !!(window.ZeroTV && ZeroTV.update(j.zero || null));       // нулевая сессия: сцена записок (static/zero-tv.js)
      if (zeroUp) changed();
      if (window.BossTV) BossTV.update(j.boss);       // полоса босса (static/boss-tv.js)
      // карточки героев (static/hero-cards.js) — раньше «Бой!»: бой раскрывает своих участников до заставки
      if (window.HeroCards && HeroCards.tv(j.cards || null, zeroUp)) changed();
      if (window.FX) {
        if (FX.tableSync) FX.tableSync(waiting, j, seen);
        (j.combat_start || []).forEach(function (c) {
          if (seen(c.key)) return;
          changed();
          if (c.order) seen(c.key + '-order');          // вписали заранее: порядок ходов покажет эта же сцена
          FX.scene('combat-start', waiting.fight = {key: c.key, rows: c.rows, order: c.order, tv: true});
        });
        (j.fx || []).forEach(function (e) {
          if (seen(e.key)) return;
          changed();
          var d = e.data || {}, x = e.kind === 'short-rest' && (j.rest || []).filter(function (q) { return q.id === d.rid; })[0];
          if (x) d = waiting.camp = {key: x.key, rid: x.id, from: d.from, to: d.to, heroes: x.heroes, tv: true};          // привал ждёт, пока все потратят кости хитов
          if (!d.key) d.key = e.key;                     // по ключу сцена выбирает запись звука — ту же, что у игроков (FX.take)
          FX.scene(e.kind.replace(/^tv-/, ''), d);      // tv-level — только здесь
        });
      }
      // плашка фракции (static/faction-note.js) ждёт показов, голосования, торгов и сцен
      if (window.FactionNote && FactionNote.update(j.factions, !!(j.brk || j.handout || j.vote || j.intro || j.auction || j.contract || j.torn || j.boon || zeroUp || window.Stage && Stage.busy()))) changed();
      if (j.handout && (!ho || ho.key !== j.handout.key)) changed();
      showHandout(j.handout);
      if (window.Intro) { if (j.intro && !Intro.active()) changed(); Intro.update(j.intro || null, 'tv'); }   // вступление сессии: static/intro.js
      if (window.Music) Music.update(j.music || null, 'tv');     // фоновая музыка: static/music.js (Мастер в предпросмотре — без звука)
    }).catch(function (e) {
      if (e !== 'reload' && ++failures > 2) doc.body.classList.add('tv-offline');
    }).then(function () { setTimeout(poll, POLL); });
  }

  clock();
  sky();
  applyScreen(CFG.screen || {page: 'party', zoom: 100, scroll: 0, key: cur.key});
  fit();
  selectControl(themeTrigger);
  if (window.FX) FX.scan(root);          // запомнить, как всё выглядит сейчас: дальше анимируются только изменения
  poll();
})();
