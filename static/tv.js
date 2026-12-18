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
    if (!a || a.state !== 'running' || !fn) return;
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

  function fitHeroes() {
    var box = root.querySelector('.tv-heroes'); if (!box) return;
    var cards = box.querySelectorAll('.tv-hero'), n = cards.length; if (!n) return;
    var calm = !!box.closest('.tv-grid:not(.has-combat):not(.has-scene)');
    var w = box.clientWidth, h = box.clientHeight;
    if (!w || !h) return;
    var best = {cols: 1, factor: .5, score: -1};
    for (var cols = 1; cols <= Math.min(n, calm ? 8 : 4); cols++) {
      var rows = Math.ceil(n / cols), cellW = (w - (cols - 1) * 8) / cols, cellH = (h - (rows - 1) * 8) / rows;
      var baseW = calm ? 250 : 230, baseH = calm ? 135 : 105;
      var factor = Math.min(calm ? 1.7 : 1.15, cellW / baseW, cellH / baseH);
      if (factor > best.score + .01 || (Math.abs(factor - best.score) <= .01 && cols > best.cols))
        best = {cols: cols, factor: Math.max(.2, factor), score: factor};
    }
    box.style.setProperty('--party-cols', best.cols);
    box.style.setProperty('--hero-factor', best.factor.toFixed(2));
    var factor = best.factor;
    while (factor > .2 && Array.from(cards).some(function (card) {
      return card.scrollHeight > card.clientHeight + 2 || card.scrollWidth > card.clientWidth + 2;
    })) {
      factor = Math.max(.2, factor * .9);
      box.style.setProperty('--hero-factor', factor.toFixed(2));
    }
  }
  window.addEventListener('resize', fitHeroes);

  /* ---------- часы ---------- */
  function clock() {
    var d = new Date(), t = ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2);
    doc.querySelectorAll('.tv-clock').forEach(function (el) { el.textContent = t; });
  }
  setInterval(clock, 10000);

  /* ---------- раскладка, масштаб, прокрутка — с пульта, без перерисовки ---------- */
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
    h.dataset.theme = l.theme;
    delete h.dataset.themeBase;
    h.style.cssText = h.style.cssText.replace(/--custom-[\w-]+:[^;]+;?/g, '');
    doc.querySelector('meta[name="theme-color"]').content = l.bg;
    doc.querySelector('meta[name="color-scheme"]').content = l.scheme;
    themeMenu.querySelectorAll('button').forEach(function (x) { x.setAttribute('aria-pressed', x.dataset.themeId === l.theme ? 'true' : 'false'); });
    return swapped;
  }

  function applyScreen(s) {
    applyLook(s.look);
    if (window.TVScenes && s.look) TVScenes.set(s.look.saver);      // заставка перерыва и простоя: костёр или ночные сцены (static/tv-scenes.js)
    var b = doc.body;
    var layoutChanged = !b.classList.contains('layout-' + s.layout);
    var previous = {};
    if (layoutChanged) root.querySelectorAll('.tv-hero[data-fx-key]').forEach(function (el) { previous[el.dataset.fxKey] = rectOf(el); });
    b.className = b.className.replace(/\b(layout|page)-[\w-]+/g, '').trim() + ' layout-' + s.layout + ' page-' + s.page;
    doc.documentElement.style.setProperty('--tvz', (s.zoom || 100) / 100);
    if (layoutChanged) requestAnimationFrame(function () {
      fitHeroes();
      if (!reduced()) root.querySelectorAll('.tv-hero[data-fx-key]').forEach(function (el) {
        var old = previous[el.dataset.fxKey]; if (!old) return;
        var next = rectOf(el), dx = old.left - next.left, dy = old.top - next.top;
        if (Math.abs(dx) + Math.abs(dy) > 12) el.animate([{transform: 'translate(' + dx + 'px,' + dy + 'px)', opacity: .75}, {transform: 'none', opacity: 1}], {duration: 700, easing: 'cubic-bezier(.2,.8,.2,1)'});
      });
    });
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
  function refresh(keyChanged) {
    if (loading) { again = true; return; }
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
      fitHeroes();
      if (window.HeroCards) HeroCards.dress();                       // ячейки, чьи карточки ещё не прилетели (static/hero-cards.js)
      document.dispatchEvent(new CustomEvent('live:refreshed'));     // для плавной смены чисел (static/motion.js)
      if (selected && !selected.isConnected) selectControl(root.querySelector('[data-tv-action="' + selectedAction + '"]') || themeTrigger);
      if (selectedTheme && !themeMenu.hidden) selectControl(themeMenu.querySelector('[data-theme-id="' + selectedTheme + '"]'));
      if (!pageChanged && !reduced()) root.querySelectorAll('.tv-hero[data-fx-key]').forEach(function (el) {
        var before = oldCards[el.getAttribute('data-fx-key')]; if (!before) return;
        var after = rectOf(el), dx = before.left - after.left, dy = before.top - after.top;
        if (Math.abs(dx) + Math.abs(dy) > 15) el.animate([{transform: 'translate(' + dx + 'px,' + dy + 'px) scale(' + (before.width / Math.max(after.width, 1)) + ')', opacity: .7}, {transform: 'none', opacity: 1}], {duration: 700, easing: 'cubic-bezier(.2,.8,.2,1)'});
      });
      readTimer();
      clock();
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
      if (window.Break) Break.tv(j.brk || null);       // перерыв: экран у костра (static/break.js)
      if (window.PartyVote && PartyVote.tv(j.vote || null)) changed();       // голосование отряда: столбики (static/vote.js)
      var zeroUp = !!(window.ZeroTV && ZeroTV.update(j.zero || null));       // нулевая сессия: сцена записок (static/zero-tv.js)
      if (zeroUp) changed();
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
      if (j.handout && (!ho || ho.key !== j.handout.key)) changed();
      showHandout(j.handout);
      if (window.Intro) { if (j.intro && !Intro.active()) changed(); Intro.update(j.intro || null, 'tv'); }   // вступление сессии: static/intro.js
      if (window.Music) Music.update(j.music || null, 'tv');     // фоновая музыка: static/music.js (Мастер в предпросмотре — без звука)
    }).catch(function (e) {
      if (e !== 'reload' && ++failures > 2) doc.body.classList.add('tv-offline');
    }).then(function () { setTimeout(poll, POLL); });
  }

  clock();
  applyScreen(CFG.screen || {layout: 'table', page: 'party', zoom: 100, scroll: 0, key: cur.key});
  fitHeroes();
  selectControl(themeTrigger);
  if (window.FX) FX.scan(root);          // запомнить, как всё выглядит сейчас: дальше анимируются только изменения
  poll();
})();
