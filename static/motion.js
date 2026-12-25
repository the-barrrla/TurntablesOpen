/* Микроанимации сайта (стили — static/motion.css). Идеи — из каталога ui-motion-prompts.pages.dev, код свой.
   Каждый приём независим; при «уменьшении движения» остаётся только то, что нужно для работы (позиция ползунка, удержание кнопки). */
(function () {
  'use strict';
  var root = document.documentElement;
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || root.classList.contains('fx-reduced'); }
  function raf(fn) { return requestAnimationFrame(fn); }

  /* ---------- Прокрутка числа (Odometer Roll) ---------- */
  // Заменяет число в узле node на «барабан» и возвращает обычный текст после анимации.
  function rollNumber(node, from, to, prefix, suffix) {
    if (reduced() || !node.parentNode || from === to) return;
    var up = to > from, box = document.createElement('span');
    box.className = 'mroll';
    var inner = document.createElement('span'); inner.className = 'mroll-in';
    var a = document.createElement('i'), b = document.createElement('i');
    a.textContent = up ? from : to; b.textContent = up ? to : from;
    inner.appendChild(a); inner.appendChild(b); box.appendChild(inner);
    var frag = document.createDocumentFragment();
    if (prefix) frag.appendChild(document.createTextNode(prefix));
    frag.appendChild(box);
    if (suffix) frag.appendChild(document.createTextNode(suffix));
    node.parentNode.replaceChild(frag, node);
    var anim = inner.animate(up ? [{transform: 'translateY(0)'}, {transform: 'translateY(-50%)'}] : [{transform: 'translateY(-50%)'}, {transform: 'translateY(0)'}],
      {duration: 520, easing: 'cubic-bezier(.2, .9, .3, 1)', fill: 'forwards'});
    function done() { if (box.parentNode) box.parentNode.replaceChild(document.createTextNode(String(to)), box); }
    anim.onfinish = anim.oncancel = done;
    setTimeout(done, 700);      // запасной путь: во вкладке в фоне события анимации не приходят
  }

  /* ---------- Вкладки «Отряда»: ползунок и прыжок значка ---------- */
  (function tabs() {
    var nav = document.getElementById('party-tabs');
    if (!nav) return;
    var pill = null, last = null, badges = {}, queued = false;
    function ensure() {
      if (pill && pill.parentNode === nav) return pill;
      pill = document.createElement('i'); pill.className = 'ptab-pill'; pill.setAttribute('aria-hidden', 'true'); pill.hidden = true;
      nav.insertBefore(pill, nav.firstChild);
      return pill;
    }
    function place() {
      queued = false;
      var p = ensure(), act = nav.querySelector('.ptab.active');
      nav.classList.toggle('has-pill', !!act);
      // значки: число выросло или появилась новая точка — значок подпрыгивает
      var seen = {};
      nav.querySelectorAll('.ptab').forEach(function (t) {
        var k = t.getAttribute('href'), b = t.querySelector('.ptab-badge'), v = b ? (b.classList.contains('dot') ? '•' : b.textContent.trim()) : '';
        seen[k] = v;
        if (b && k in badges && badges[k] !== v && (v === '•' || +v > +badges[k] || !badges[k]) && !reduced()) {
          b.classList.add('hop'); b.addEventListener('animationend', function () { b.classList.remove('hop'); }, {once: true});
        }
      });
      badges = seen;
      if (!act || nav.hidden || !nav.clientWidth) { p.hidden = true; last = null; return; }
      var left = act.offsetLeft, right = nav.clientWidth - left - act.offsetWidth;
      p.style.top = act.offsetTop + 'px'; p.style.bottom = (nav.clientHeight - act.offsetTop - act.offsetHeight) + 'px';
      p.style.borderRadius = getComputedStyle(act).borderRadius;
      if (last && last.left === left && last.right === right) return;
      var first = p.hidden || !last;
      if (!first && !reduced()) {      // ближний к цели край бежит быстро, дальний тянется следом — ползунок «растягивается»
        var toRight = left > last.left;
        p.style.setProperty('--pl', toRight ? '.46s' : '.28s'); p.style.setProperty('--pr', toRight ? '.28s' : '.46s');
      }
      p.classList.toggle('snap', first || reduced());
      p.hidden = false;
      p.style.left = left + 'px'; p.style.right = right + 'px';
      if (first) { void p.offsetWidth; p.classList.remove('snap'); }
      last = {left: left, right: right};
    }
    function queue() { if (!queued) { queued = true; setTimeout(place, 0); } }
    new MutationObserver(queue).observe(nav, {childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'hidden']});
    if (window.ResizeObserver) new ResizeObserver(function () { last = null; queue(); }).observe(nav);
    window.addEventListener('resize', function () { last = null; queue(); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { last = null; queue(); });
    queue();
  })();

  /* ---------- Хиты и раунд: перетекание полоски и прокрутка числа после живого обновления ---------- */
  var HP = {}, ROUND = null;
  function parseHp(el) { var p = (el.getAttribute('data-fx') || '').split(';'); return p[0] === '' ? null : {hp: +p[0], max: +p[1] || 0}; }
  function roundEl() { return document.querySelector('.round-badge') || document.querySelector('.tv-combat-head .tv-pill b'); }
  function snapshotHp() {
    var map = {};
    document.querySelectorAll('.member-tile[data-fx-key], .tv-hero[data-fx-key]').forEach(function (el) { var s = parseHp(el); if (s) map[el.getAttribute('data-fx-key')] = s; });
    HP = map;
    var rb = roundEl(), m = rb && /(\d+)/.exec(rb.textContent);
    ROUND = m ? +m[1] : null;
  }
  function animateHp() {
    if (reduced()) { snapshotHp(); return; }
    document.querySelectorAll('.member-tile[data-fx-key], .tv-hero[data-fx-key]').forEach(function (el) {
      var old = HP[el.getAttribute('data-fx-key')], now = parseHp(el);
      if (!old || !now || old.hp === now.hp) return;
      var bar = el.querySelector('.hpbar > span'), target = bar && bar.style.width;
      if (bar && old.max) {
        var w = Math.max(0, Math.min(100, old.hp / old.max * 100));
        bar.style.transition = 'none'; bar.style.width = w + '%'; void bar.offsetWidth; bar.style.transition = ''; bar.style.width = target;
      }
      var box = el.querySelector('.mt-hp, .tv-hp');
      if (el.querySelector('.hp-n') && window.FX && FX.odometer) FX.odometer(el, old.hp, now.hp);      // плитка «Отряда»: цифры катятся по одной
      else if (box) {
        var walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT), n;
        while ((n = walker.nextNode())) {
          var m = /^(\s*)(\d+)(\/\d+\s*)?$/.exec(n.nodeValue);
          if (m) { rollNumber(n, old.hp, +m[2], m[1], m[3] || ''); break; }
        }
      }
    });
    var rb = roundEl(), m2 = rb && /(\d+)/.exec(rb.textContent);
    if (m2 && ROUND != null && ROUND !== +m2[1]) {
      var w2 = document.createTreeWalker(rb, NodeFilter.SHOW_TEXT), t;
      while ((t = w2.nextNode())) { var mm = /^(.*?)(\d+)(\D*)$/.exec(t.nodeValue); if (mm) { rollNumber(t, ROUND, +mm[2], mm[1], mm[3]); break; } }
    }
    snapshotHp();
  }
  document.addEventListener('live:refreshed', animateHp);
  snapshotHp();

  /* ---------- Концентрация: фиолетовая кромка плитки проявляется и угасает плавно (плитка после живого обновления — новая) ---------- */
  var CONC = {};
  function concSnap() {
    var m = {};
    document.querySelectorAll('.member-tile[data-fx-key]').forEach(function (el) {
      m[el.getAttribute('data-fx-key')] = el.classList.contains('concentrating') && !el.classList.contains('down') && !el.classList.contains('bloodied');
    });
    return m;
  }
  document.addEventListener('live:refreshed', function () {
    var now = concSnap();
    if (!reduced()) document.querySelectorAll('.member-tile[data-fx-key]').forEach(function (el) {
      var k = el.getAttribute('data-fx-key'); if (!(k in CONC) || now[k] === CONC[k]) return;
      var cls = now[k] ? 'conc-in' : 'conc-out';
      el.classList.add(cls); setTimeout(function () { el.classList.remove(cls); }, 1400);
    });
    CONC = now;
  });
  CONC = concSnap();

  /* ---------- Дыхание не сбрасывается при перерисовке ----------
     Живое обновление и панель «Мой ход» пересоздают элементы целиком — бесконечная анимация каждый раз стартует с нуля,
     и свечение «моргает». Привязываем фазу к общим часам страницы (startTime = 0): после перерисовки дыхание идёт с того же места. */
  var BREATH = {'mo-glow': 1, 'tp-pulse': 1, 'tp-shine': 1}, BREATH_SEL = '.concentrating, .s-turn';
  function syncBreath() {
    if (!document.getAnimations) return;
    document.getAnimations().forEach(function (a) {
      if (BREATH[a.animationName] && a.startTime !== 0 && a.effect && a.effect.target && a.effect.target.closest(BREATH_SEL)) a.startTime = 0;
    });
  }
  new MutationObserver(function (muts) {
    for (var i = 0; i < muts.length; i++) for (var j = 0; j < muts[i].addedNodes.length; j++) {
      var n = muts[i].addedNodes[j];
      if (n.nodeType === 1 && (n.matches(BREATH_SEL) || n.querySelector(BREATH_SEL))) { syncBreath(); return; }
    }
  }).observe(document.documentElement, {childList: true, subtree: true});
  syncBreath();

  /* ---------- Свет под курсором на плитках (Spotlight) ---------- */
  if (matchMedia('(hover: hover)').matches) {
    var pend = null;
    document.addEventListener('pointermove', function (e) {
      var t = e.target.closest && e.target.closest('.member-tile');
      if (!t || pend) return;
      pend = raf(function () {
        pend = null;
        var r = t.getBoundingClientRect();
        t.style.setProperty('--mx', (e.clientX - r.left) + 'px'); t.style.setProperty('--my', (e.clientY - r.top) + 'px');
      });
    }, {passive: true});
  }

  /* ---------- Переключатель «Классическая / Новая» с ползунком (Sliding Thumb) ---------- */
  function thumbInit(seg) {
    if (seg.querySelector('.seg-thumb')) return;
    var th = document.createElement('i'); th.className = 'seg-thumb snap'; th.setAttribute('aria-hidden', 'true');
    seg.insertBefore(th, seg.firstChild); seg.classList.add('has-thumb');
    function put(btn, animate) {
      if (!btn) return;
      th.classList.toggle('snap', !animate || reduced());
      th.style.width = btn.offsetWidth + 'px'; th.style.height = btn.offsetHeight + 'px'; th.style.bottom = 'auto'; th.style.transform = 'translate(' + btn.offsetLeft + 'px, ' + btn.offsetTop + 'px)';
    }
    put(seg.querySelector('button[aria-pressed="true"]'), false);
    void th.offsetWidth; th.classList.remove('snap');
    window.addEventListener('resize', function () { put(seg.querySelector('button[aria-pressed="true"]'), false); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { put(seg.querySelector('button[aria-pressed="true"]'), false); });
    seg.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b || b.getAttribute('aria-pressed') === 'true' || reduced()) return;
      e.preventDefault();
      seg.querySelectorAll('button').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      put(b, true);
      setTimeout(function () { if (seg.form || seg.tagName === 'FORM') (seg.form || seg).requestSubmit(b); }, 300);
    });
  }
  // Переключатели в меню «Оформление»: ползунок следует за нажатой кнопкой (её выставляют скрипты меню)
  function thumbFollow(seg) {
    if (seg.querySelector('.seg-thumb')) return;
    var th = document.createElement('i'); th.className = 'seg-thumb snap'; th.setAttribute('aria-hidden', 'true');
    seg.insertBefore(th, seg.firstChild); seg.classList.add('has-thumb');
    var shown = false;
    function put() {
      var b = seg.querySelector('button[aria-pressed="true"]');
      if (!b || !b.offsetWidth) { shown = false; return; }
      th.classList.toggle('snap', !shown || reduced());
      th.style.width = b.offsetWidth + 'px'; th.style.height = b.offsetHeight + 'px'; th.style.bottom = 'auto'; th.style.transform = 'translate(' + b.offsetLeft + 'px, ' + b.offsetTop + 'px)';
      if (!shown) { void th.offsetWidth; th.classList.remove('snap'); }
      shown = true;
    }
    new MutationObserver(put).observe(seg, {subtree: true, attributes: true, attributeFilter: ['aria-pressed']});
    // ширина кнопок может поменяться уже после нажатия (шрифт, значки, перестройка ряда) — ползунок догоняет
    if (window.ResizeObserver) { var ro = new ResizeObserver(function () { put(); }); seg.querySelectorAll('button').forEach(function (b) { ro.observe(b); }); }
    var det = seg.closest('details'); if (det) det.addEventListener('toggle', function () { shown = false; setTimeout(put, 0); });
    window.addEventListener('resize', function () { shown = false; put(); });
    put();
  }
  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.appearance-panel .seg:not(.sig-seg), .seg[data-thumb]').forEach(thumbFollow);
  });

  /* ---------- Удержание для подтверждения (Hold to Confirm) ---------- */
  var HOLD_MS = 1300;
  (function hold() {
    var cur = null;
    function start(b) {
      if (cur || b.disabled) return;
      var fill = b.querySelector('.hold-fill');
      if (!fill) { fill = document.createElement('span'); fill.className = 'hold-fill'; b.insertBefore(fill, b.firstChild); }
      var ms = reduced() ? 600 : HOLD_MS;
      var anim = fill.animate([{transform: 'scaleX(0)'}, {transform: 'scaleX(1)'}], {duration: ms, easing: 'linear', fill: 'forwards'});
      b.classList.add('holding');
      cur = {b: b, anim: anim, ms: ms, timer: setTimeout(function () {
        if (!cur || cur.b !== b) return;
        b._swallow = true; setTimeout(function () { b._swallow = false; }, 700);
        b.dataset.holdOk = '1';
        if (navigator.vibrate) { try { navigator.vibrate(40); } catch (e) { /* ничего */ } }
        cur = null; b.classList.remove('holding');
        b.click();
        fill.getAnimations().forEach(function (a) { a.cancel(); });
      }, ms)};
    }
    function stop() {
      if (!cur) return;
      var a = cur.anim, fill = cur.b.querySelector('.hold-fill'), p = Math.min(1, (a.currentTime || 0) / cur.ms);
      clearTimeout(cur.timer); cur.b.classList.remove('holding'); cur = null;
      a.cancel();
      // отпустили раньше — заливка стекает обратно с того места, докуда дошла
      if (fill && p > .02) fill.animate([{transform: 'scaleX(' + p.toFixed(3) + ')'}, {transform: 'scaleX(0)'}], {duration: 120 + p * 330, easing: 'ease-out'});
    }
    document.addEventListener('pointerdown', function (e) { var b = e.target.closest && e.target.closest('[data-hold]'); if (b && e.button === 0) start(b); });
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (ev) { document.addEventListener(ev, function (e) { if (cur && (ev !== 'pointerleave' || e.target === cur.b)) stop(); }, true); });
    document.addEventListener('keydown', function (e) {
      var b = e.target.closest && e.target.closest('[data-hold]');
      if (b && (e.key === 'Enter' || e.key === ' ') && !e.repeat) { e.preventDefault(); start(b); }
    });
    document.addEventListener('keyup', function (e) { if (cur && (e.key === 'Enter' || e.key === ' ')) stop(); });
    document.addEventListener('contextmenu', function (e) { if (e.target.closest && e.target.closest('[data-hold]')) e.preventDefault(); });
    document.addEventListener('click', function (e) {
      var b = e.target.closest && e.target.closest('[data-hold]'); if (!b) return;
      if (b.dataset.holdOk) { delete b.dataset.holdOk; return; }
      e.preventDefault(); e.stopImmediatePropagation();
      if (b._swallow || b._hinted) return;
      b._hinted = true;
      var label = b.querySelector('.hold-label') || b, old = label.textContent;
      label.textContent = 'Удерживайте…';
      setTimeout(function () { label.textContent = old; b._hinted = false; }, 1300);
    }, true);
  })();

  /* ---------- Потянуть вниз, чтобы обновить (Pull to Refresh): только телефоны и только живые страницы ---------- */
  (function ptr() {
    if (!('ontouchstart' in window) || !document.getElementById('live-root')) return;
    root.classList.add('mo-ptr');
    var ind = document.createElement('div'); ind.className = 'mo-ptr-ind'; ind.setAttribute('aria-hidden', 'true');
    ind.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M20 12a8 8 0 1 1-2.6-5.9"/><path d="M20 4v4h-4"/></svg>';
    document.body.appendChild(ind);
    var y0 = null, pull = 0, busy = false, LIMIT = 64;
    function show(p) {
      ind.style.opacity = Math.min(1, p / LIMIT);
      ind.style.transform = 'translateY(' + (Math.min(p, LIMIT * 1.4) - 40) + 'px) rotate(' + (p * 4) + 'deg)';
    }
    document.addEventListener('touchstart', function (e) {
      y0 = null;
      if (busy || e.touches.length !== 1 || window.scrollY > 0 || e.target.closest('dialog, input, textarea, select, [data-no-ptr]')) return;
      y0 = e.touches[0].clientY; pull = 0; ind.style.transition = 'none';
    }, {passive: true});
    document.addEventListener('touchmove', function (e) {
      if (y0 == null) return;
      var d = (e.touches[0].clientY - y0) * .5;
      if (d <= 0) { pull = 0; show(0); return; }
      pull = d; show(pull);
    }, {passive: true});
    document.addEventListener('touchend', function () {
      if (y0 == null) return; y0 = null;
      ind.style.transition = 'transform .25s ease, opacity .25s';
      if (pull < LIMIT) { ind.style.opacity = 0; ind.style.transform = 'translateY(-3rem)'; pull = 0; return; }
      busy = true; ind.classList.add('spin'); ind.style.opacity = 1; ind.style.transform = 'translateY(' + (LIMIT * .5) + 'px)';
      var end = function () {
        if (!busy) return; busy = false; ind.classList.remove('spin'); ind.style.opacity = 0; ind.style.transform = 'translateY(-3rem)';
        document.removeEventListener('live:refreshed', end);
      };
      document.addEventListener('live:refreshed', end);
      setTimeout(end, 4000);
      if (window.liveRefreshNow) window.liveRefreshNow(); else location.reload();
    }, {passive: true});
  })();


  /* ---------- «Раздача карточек» при открытии страницы (Card Deal): плитки героев выезжают по очереди.
     До этого они — полупрозрачный скелет (класс mo-pre ставит _deal_pre.html ещё до отрисовки); раздача начинается,
     когда подгрузятся портреты (но не позже чем через 0,7 с), — карточки не появляются дважды. ---------- */
  document.addEventListener('DOMContentLoaded', function () {
    var root = document.documentElement;
    var grids = [].slice.call(document.querySelectorAll('.member-tiles, [data-deal]'));
    if (!grids.length || reduced()) { root.classList.remove('mo-pre'); return; }
    var imgs = [];
    grids.forEach(function (g) { g.querySelectorAll('img').forEach(function (im) { if (im.getBoundingClientRect().top < innerHeight) imgs.push(im); }); });
    var ready = Promise.all(imgs.map(function (im) {
      if (im.complete) return Promise.resolve();
      return new Promise(function (r) { im.addEventListener('load', r, {once: true}); im.addEventListener('error', r, {once: true}); });
    }));
    Promise.race([ready, new Promise(function (r) { setTimeout(r, 700); })]).then(function () {
      var n = 0;
      grids.forEach(function (grid) {
        var cards = grid.querySelectorAll(':scope > .member-tile, :scope > .charcard');
        cards.forEach(function (t) { t.style.setProperty('--i', Math.min(n++, 12)); });
        grid.classList.add('mo-dealing');
        setTimeout(function () { grid.classList.remove('mo-dealing'); cards.forEach(function (t) { t.style.removeProperty('--i'); }); }, 1700);
      });
      root.classList.remove('mo-pre');
    });
  });

  /* ---------- «Отряд»: блоки ниже первого экрана появляются при прокрутке (Scroll Reveal) — один раз за заход на страницу.
     Живое обновление заменяет блоки новыми — уже показанные больше не анимируются. ---------- */
  (function reveal() {
    var seen = {}, io = null;
    function blocks() { return document.querySelectorAll('#live-root > section.party-section, #live-root > details.party-section, #live-root > .party-lower-grid > *, #live-root > .party-roster > .party-section'); }
    function key(el) { return el.id || (el.className.split(' ')[0] + ':' + [].indexOf.call(el.parentNode.children, el)); }
    function arm(first) {
      if (!document.getElementById('live-root') || !document.querySelector('.member-tiles') || reduced() || !window.IntersectionObserver) return;
      if (io) io.disconnect();
      io = new IntersectionObserver(function (list) {
        list.forEach(function (e) {
          if (!e.isIntersecting) return;
          var el = e.target; seen[key(el)] = 1; io.unobserve(el);
          el.classList.remove('rv-wait'); el.classList.add('rv-in');
          setTimeout(function () { el.classList.remove('rv-in'); }, 900);
        });
      }, {rootMargin: '0px 0px -6% 0px', threshold: .06});
      blocks().forEach(function (el) {
        var k = key(el); if (seen[k]) return;
        if (first && el.getBoundingClientRect().top < innerHeight * .9) { seen[k] = 1; return; }   // видно сразу — показываем как есть
        el.classList.add('rv-wait'); io.observe(el);
      });
    }
    document.addEventListener('DOMContentLoaded', function () { arm(true); });
    document.addEventListener('live:refreshed', function () { arm(false); });
  })();

  /* ---------- Покачивание поля с ошибкой (Shake Input) ---------- */
  document.addEventListener('invalid', function (e) {
    var el = e.target; if (reduced() || !el.classList) return;
    el.classList.remove('mo-shake'); void el.offsetWidth; el.classList.add('mo-shake');
    setTimeout(function () { el.classList.remove('mo-shake'); }, 600);
  }, true);

  /* ---------- Кнопки «+/−»: число подпрыгивает (Qty Stepper) ---------- */
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('.stepper button'); if (!b || reduced()) return;
    var inp = b.parentNode.querySelector('input'); if (!inp) return;
    inp.classList.remove('bump'); void inp.offsetWidth; inp.classList.add('bump');
    setTimeout(function () { inp.classList.remove('bump'); }, 400);
  });

  /* ---------- Конструктор героя: раздел «готов» — отметка вспыхивает (Check Pop) ---------- */
  (function editorPop() {
    var form = document.getElementById('charform'), rail = document.getElementById('cw-rail');
    if (!form || !rail) return;
    function pop(el, cls) { if (reduced()) return; el.classList.add(cls); setTimeout(function () { el.classList.remove(cls); }, 900); }
    new MutationObserver(function (list) {
      list.forEach(function (m) {
        var it = m.target, now = it.dataset && it.dataset.state;
        if (m.oldValue && m.oldValue !== 'ok' && now === 'ok') pop(it, 'mo-ok');
      });
    }).observe(form, {subtree: true, attributes: true, attributeFilter: ['data-state'], attributeOldValue: true});
    var known = null;
    function scan() {
      var ok = {}; rail.querySelectorAll('.rl-ok').forEach(function (a) { ok[a.dataset.go] = a; });
      if (known) Object.keys(ok).forEach(function (k) { if (!known[k]) pop(ok[k], 'mo-ok'); });
      known = {}; Object.keys(ok).forEach(function (k) { known[k] = 1; });
    }
    new MutationObserver(scan).observe(rail, {childList: true});
    scan();
  })();

  /* ---------- Окна на телефоне как шторка: смахнуть вниз за верхнюю часть (Bottom Sheet: Drag to Close) ---------- */
  (function sheet() {
    if (!('ontouchstart' in window)) return;
    var dlg = null, y0 = 0, dy = 0, on = false;
    document.addEventListener('touchstart', function (e) {
      dlg = e.target.closest && e.target.closest('dialog.modal:not(.sure-dlg)');
      if (!dlg || !matchMedia('(max-width: 560px)').matches || e.touches.length !== 1) { dlg = null; return; }
      var top = dlg.getBoundingClientRect().top, y = e.touches[0].clientY;
      if (y - top > 64 || e.target.closest('input, textarea, select, button, a')) { dlg = null; return; }   // только «ручка» и заголовок
      y0 = y; dy = 0; on = false; dlg.style.transition = 'none';
    }, {passive: true});
    document.addEventListener('touchmove', function (e) {
      if (!dlg) return;
      dy = e.touches[0].clientY - y0;
      if (dy > 6) { on = true; dlg.style.transform = 'translateY(' + dy + 'px)'; }
    }, {passive: true});
    document.addEventListener('touchend', function () {
      if (!dlg) return;
      var d = dlg; dlg = null;
      if (!on) { d.style.transition = ''; return; }
      d.style.transition = 'transform .22s ease';
      if (dy > 110) {
        d.style.transform = 'translateY(100%)';
        setTimeout(function () { d.close(); d.style.transform = ''; d.style.transition = ''; }, 200);
      } else { d.style.transform = ''; setTimeout(function () { d.style.transition = ''; }, 240); }
    }, {passive: true});
  })();


  /* ---------- Меню (details.menu): анимация раскрытия — при каждом открытии, а не только при первом.
     Браузер держит содержимое закрытого details отрисованным, и CSS-анимация сама не перезапускается. ---------- */
  document.addEventListener('toggle', function (e) {
    var d = e.target;
    if (!d.matches || !d.matches('details.menu') || !d.open || reduced()) return;
    var dd = d.querySelector(':scope > .dropdown'); if (!dd) return;
    var els = [dd].concat([].slice.call(dd.children));
    els.forEach(function (x) { x.style.animation = 'none'; });
    void dd.offsetWidth;
    els.forEach(function (x) { x.style.animation = ''; });
  }, true);

  /* ---------- Раскрывающиеся блоки: плавная высота там, где браузер не умеет анимировать
     ::details-content (motion.css, interpolate-size) — Safari, Firefox. Меню (details.menu) раскрываются своей анимацией. ---------- */
  if (!(window.CSS && CSS.supports && CSS.supports('interpolate-size', 'allow-keywords')) && Element.prototype.animate) {
    document.addEventListener('click', function (e) {
      var sum = e.target.closest && e.target.closest(':is(main, dialog) details:not(.menu) > summary');
      if (!sum || reduced() || e.defaultPrevented) return;
      var d = sum.parentNode;
      if (d._anim) { d._anim.finish(); }
      e.preventDefault();
      var cs = getComputedStyle(d), closed = sum.offsetHeight + parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom) +
        parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth);
      var opening = !d.open, from = d.offsetHeight;
      if (opening) d.open = true;
      var to = opening ? d.offsetHeight : closed;
      d.style.overflow = 'hidden';
      var a = d._anim = d.animate({height: [from + 'px', to + 'px']}, {duration: 280, easing: 'ease'});
      a.onfinish = a.oncancel = function () { d._anim = null; d.style.overflow = ''; if (!opening) d.open = false; };
    });
  }

  /* ---------- Волна от нажатия (Ripple) на кнопках и пунктах выбора ---------- */
  document.addEventListener('pointerdown', function (e) {
    if (reduced() || e.button !== 0) return;
    var b = e.target.closest && e.target.closest('.btn, .picker-list button, .theme-btn, .seg button');
    if (!b || b.disabled || b.hasAttribute('data-hold') || b.classList.contains('seg-thumb')) return;
    var r = b.getBoundingClientRect(), size = Math.max(r.width, r.height) * 2;
    var dot = document.createElement('span'); dot.className = 'mo-ripple';
    dot.style.cssText = 'width:' + size + 'px;height:' + size + 'px;left:' + (e.clientX - r.left - size / 2) + 'px;top:' + (e.clientY - r.top - size / 2) + 'px';
    // волна обрезается своим слоем: у самой кнопки ничего не меняем (overflow: hidden у кнопки во flex-ряду меняет её ширину)
    var clip = document.createElement('span'); clip.className = 'mo-ripple-clip'; clip.appendChild(dot);
    var pos = getComputedStyle(b).position;
    if (pos === 'static') b.style.position = 'relative';
    b.appendChild(clip);
    setTimeout(function () { clip.remove(); if (pos === 'static') b.style.position = ''; }, 620);
  }, {passive: true});

  /* ---------- Пузырёк со значением у ползунков (Value Bubble) ---------- */
  (function bubble() {
    var bub = null, timer = 0;
    function show(inp) {
      if (inp.type !== 'range') return;
      if (!bub) { bub = document.createElement('div'); bub.className = 'mo-bubble'; document.body.appendChild(bub); }
      var r = inp.getBoundingClientRect(), min = +inp.min || 0, max = +inp.max || 100, k = (inp.value - min) / ((max - min) || 1);
      var unit = inp.hasAttribute('data-sig-volume') ? '%' : '';
      bub.textContent = (inp.getAttribute('aria-valuetext') || inp.value) + unit;   // у шагов-подписей (опасность «1/4») — подпись
      bub.style.left = (r.left + 10 + k * Math.max(0, r.width - 20)) + 'px'; bub.style.top = (r.top - 8) + 'px';
      bub.classList.add('on'); clearTimeout(timer);
      timer = setTimeout(function () { bub && bub.classList.remove('on'); }, 900);
    }
    document.addEventListener('input', function (e) { show(e.target); });
    document.addEventListener('pointerdown', function (e) { if (e.target.type === 'range') show(e.target); }, {passive: true});
  })();

  /* Живой фон («Аврора», «Точки», «Свет») теперь живёт в static/livebg.js. */


  /* ---------- Ползунок у переключателей на радиокнопках (режим броска, вид послания, отдых, журнал…) ---------- */
  (function radioThumbs() {
    var SEL = '.seg.radio-seg:not(.has-thumb), .seg.seg-radio:not(.has-thumb), .action-form .seg:not(.has-thumb)';
    function init(seg) {
      if (!seg.querySelector('input[type=radio]')) return;
      var th = document.createElement('i'); th.className = 'seg-thumb snap'; th.setAttribute('aria-hidden', 'true');
      seg.insertBefore(th, seg.firstChild); seg.classList.add('has-thumb');
      var shown = false;
      function put() {
        var inp = seg.querySelector('input[type=radio]:checked'), lab = inp && inp.closest('label');
        if (!lab || !lab.offsetWidth) { th.style.opacity = 0; shown = false; return; }
        th.style.opacity = '';
        th.classList.toggle('snap', !shown || reduced());
        th.style.width = lab.offsetWidth + 'px'; th.style.height = lab.offsetHeight + 'px'; th.style.bottom = 'auto';
        th.style.transform = 'translate(' + lab.offsetLeft + 'px, ' + lab.offsetTop + 'px)';
        if (!shown) { void th.offsetWidth; th.classList.remove('snap'); }
        shown = true;
      }
      seg.addEventListener('change', put);
      if (window.ResizeObserver) new ResizeObserver(function () { shown = false; put(); }).observe(seg);
      put();
    }
    function scan() { document.querySelectorAll(SEL).forEach(init); }
    // сразу, до первого кадра: с задержкой окно броска успевало мигнуть сплошной заливкой, а при быстром нажатии золотыми были две кнопки
    function fresh(r) {
      if (r.target.closest && r.target.closest(SEL)) return true;
      return [].some.call(r.addedNodes, function (n) { return n.nodeType === 1 && (n.matches(SEL) || n.querySelector(SEL)); });
    }
    new MutationObserver(function (list) { if (list.some(fresh)) scan(); }).observe(document.documentElement, {childList: true, subtree: true});
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', scan); else scan();
  })();


  /* ---------- Окно «вырастает» из того, что его открыло (Card Expand / Button to Panel): из плитки героя, из кнопки
     «+ В добычу», «+ Новый материал» и любой другой с data-dialog; закрыли крестиком или Esc — сжимается обратно в кнопку.
     Портрет перелетает на лист героя (Shared Element). На телефоне окна — шторки снизу, там без этого. ---------- */
  (function expand() {
    var last = null;
    function off() { return reduced() || matchMedia('(max-width: 560px)').matches; }
    function morph(d, rect) {
      var r = d.getBoundingClientRect(); if (!r.width || !rect || !rect.width) return null;
      var dx = (rect.left + rect.width / 2) - (r.left + r.width / 2), dy = (rect.top + rect.height / 2) - (r.top + r.height / 2);
      return 'translate(' + dx + 'px, ' + dy + 'px) scale(' + Math.max(.08, rect.width / r.width) + ', ' + Math.max(.06, rect.height / r.height) + ')';
    }
    document.addEventListener('click', function (e) {
      var t = e.target.closest && e.target.closest('[data-dialog]');
      last = t ? {el: t, id: t.getAttribute('data-dialog'), rect: t.getBoundingClientRect(), at: Date.now()} : null;
    }, true);
    new MutationObserver(function (list) {
      list.forEach(function (m) {
        var d = m.target;
        if (!d.matches || !d.matches('dialog[open]') || !last || Date.now() - last.at > 800 || off()) return;
        if (last.id !== d.id && !d.matches('.member-dialog')) return;
        var l = last; last = null;
        var from = morph(d, l.rect); if (!from) return;
        d._opener = l.el;
        d.animate([{transform: from, opacity: .15}, {transform: 'none', opacity: 1}],
          {duration: 420, easing: 'cubic-bezier(.2, .9, .3, 1)'});
      });
    }).observe(document.documentElement, {subtree: true, attributes: true, attributeFilter: ['open']});
    // закрыть — сжать обратно в кнопку, которая открыла окно (если она ещё на месте и видна)
    function shrink(d) {
      var op = d._opener, rect = op && op.isConnected && op.getBoundingClientRect();
      if (off() || !rect || !rect.width || rect.bottom < 0 || rect.top > innerHeight || d._closing) return false;
      var to = morph(d, rect); if (!to) return false;
      d._closing = true;
      try { d.querySelectorAll(':popover-open').forEach(function (x) { x.hidePopover(); }); } catch (x) { /* старый браузер */ }
      var a = d.animate([{transform: 'none', opacity: 1}, {transform: to, opacity: 0}], {duration: 260, easing: 'cubic-bezier(.5, 0, .7, .4)'});
      var done = function () { d._closing = false; if (d.open) d.close(); };
      a.onfinish = a.oncancel = done; setTimeout(done, 400);
      return true;
    }
    document.addEventListener('click', function (e) {
      var c = e.target.closest && e.target.closest('[data-close-dialog]');
      var d = c && c.type === 'button' && c.closest('dialog');
      if (d && d._opener && shrink(d)) { e.preventDefault(); e.stopImmediatePropagation(); }
    }, true);
    document.addEventListener('cancel', function (e) {
      var d = e.target;
      if (d && d.tagName === 'DIALOG' && d._opener && shrink(d)) e.preventDefault();
    }, true);

    document.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('.member-dialog .md-head a[href*="/character/"]'); if (!a || reduced()) return;
      var id = (/\/character\/(\d+)/.exec(a.getAttribute('href')) || [])[1], pic = a.closest('.md-head').querySelector('.md-portrait');
      if (id && pic) pic.style.viewTransitionName = 'hero-' + id;
    });
    // Переход на телевизор (/tv) — без проявления: браузер не доводит его до страницы телевизора и обрывает с ошибкой
    // в консоли «Transition was aborted because of invalid state. ViewTransition opt-in disabled» (наблюдатель после
    // входа, Мастер по ссылке «Телевизор»). Телевизор — отдельный экран, переход туда не нужен: пропускаем его сами.
    window.addEventListener('pageswap', function (e) {
      try {
        var vt = e.viewTransition, to = e.activation && e.activation.entry && e.activation.entry.url;
        if (!vt || !to || new URL(to).pathname !== '/tv') return;
        [vt.ready, vt.finished, vt.updateCallbackDone].forEach(function (p) { if (p && p.catch) p.catch(function () {}); });
        vt.skipTransition();
      } catch (x) { /* старый браузер */ }
    });
    window.addEventListener('pagereveal', function (e) {
      try {
        if (!e.viewTransition) return;
        var m = /^\/character\/(\d+)/.exec(location.pathname), pic = m && document.querySelector('.portrait-box .portrait');
        if (pic) pic.style.viewTransitionName = 'hero-' + m[1];
      } catch (x) { /* без перехода портрета */ }
    });
  })();

  window.Motion = {roll: rollNumber};
})();
