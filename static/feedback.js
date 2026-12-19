/* Обратная связь интерфейса: всплывающие сообщения (готово / ошибка), анимированные ошибки, баннер потери связи,
   индикатор «отправляю…» на кнопках, смена иконки у переключателей. Идеи — из каталога ui-motion-prompts.pages.dev
   (Check Draw, Cross Draw, Alert Pop, Message Drop, Red Echo, Zigzag Underline, Offline, Load & Success, Icon Morph),
   код свой. Стили — static/feedback.css. */
(function () {
  'use strict';
  var root = document.documentElement;
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || root.classList.contains('fx-reduced'); }

  var CHECK = '<svg class="fb-ic fb-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.5" pathLength="1"/><path d="M7.5 12.5l3 3 6-6.5" pathLength="1"/></svg>';
  var CROSS = '<svg class="fb-ic fb-cross" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.5" pathLength="1"/><path d="M8.5 8.5l7 7M15.5 8.5l-7 7" pathLength="1"/></svg>';
  var WARN = '<svg class="fb-ic fb-tri" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3.5L2.8 19.5h18.4L12 3.5z" pathLength="1"/><path d="M12 10v4.5M12 17.2v.1" pathLength="1"/></svg>';
  var WIFI = '<svg class="fb-ic fb-wifi" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 9a15 15 0 0 1 19 0M5.5 12.5a10.5 10.5 0 0 1 13 0M8.8 16a5.6 5.6 0 0 1 6.4 0"/><path d="M12 19.6v.1"/><path class="fb-slash" d="M3 3l18 18"/></svg>';

  /* ---------- всплывающие сообщения: все в одном месте — сверху по центру, выезжают из-под шапки (Island Expand) ----------
     Очередь: сверху — самое старое, новое встаёт ниже. Отсчёт (полоска внизу) идёт только
     у верхнего из исчезающих сами — «Готово» 4 с, остальные 5 с; нижние ждут и начинают свой отсчёт, когда верхнее ушло.
     Пока указатель или фокус на сообщении — отсчёт на паузе. Предупреждение и ошибка висят, пока их не закроют, и очередь
     не держат. Та же стопка #toasts, что у уведомлений от других игроков (live.js). */
  var box = null;
  function measureTop() {
    var bar = document.querySelector('.topbar');
    root.style.setProperty('--toast-top', (bar ? Math.max(0, Math.round(bar.getBoundingClientRect().bottom)) : 0) + 'px');
  }
  window.addEventListener('resize', measureTop);
  measureTop();
  window.addEventListener('scroll', function () { if (box && box.children.length) measureTop(); }, {passive: true});
  function stack() {
    measureTop();
    if (box && box.isConnected) return box;
    // стопку унесли со страницы вместе с окном, внутри которого она стояла (static/layers.js), — вернуть, а не заводить вторую
    if (box && box.id === 'toasts' && !document.getElementById('toasts')) { document.body.appendChild(box); return box; }
    box = document.getElementById('toasts');
    if (!box) { box = document.createElement('div'); box.className = 'toasts fb-toasts'; box.setAttribute('aria-live', 'polite'); document.body.appendChild(box); }
    return box;
  }
  // очередь: отсчёт — только у верхнего (самого старого) из сообщений с таймером
  function pump() {
    if (!box) return;
    var next = box.querySelector('.fb-toast[data-life]:not(.out)');
    if (next && next._run) next._run();   // ещё не запущено — запустить
  }
  function toast(text, kind, ms) {
    kind = kind || 'info';
    var stay = ms === 0 || (ms === undefined && (kind === 'error' || kind === 'warn'));
    var life = stay ? 0 : (ms || (kind === 'ok' ? 4000 : 5000));
    var t = document.createElement('div'); t.className = 'fb-toast fb-' + kind; t.setAttribute('role', kind === 'error' ? 'alert' : 'status');
    var ic = kind === 'ok' ? CHECK : kind === 'error' ? CROSS : kind === 'warn' ? WARN : '';
    t.innerHTML = ic + '<span class="fb-msg"></span><button type="button" class="fb-x" aria-label="Закрыть">×</button>' +
      (life ? '<i class="fb-life" style="animation-duration:' + life + 'ms" aria-hidden="true"></i>' : '');
    t.querySelector('.fb-msg').textContent = text;
    stack().appendChild(t);
    if (window.FX && FX.ui && /^(ok|error|warn)$/.test(kind)) FX.ui(kind === 'ok' ? 'ui-success' : 'ui-' + kind);   // звук нового набора (static/fx-picks.js)
    var timer = null, left = life, started = 0;
    function close() {
      if (t.classList.contains('out')) return;
      clearTimeout(timer); t.classList.add('out');
      setTimeout(function () { t.remove(); pump(); }, reduced() ? 0 : 320);
    }
    function pause() { if (!timer) return; clearTimeout(timer); timer = null; left -= Date.now() - started; t.classList.add('fb-paused'); }
    function resume() { if (timer || !t._running || t.classList.contains('out')) return; started = Date.now(); timer = setTimeout(close, Math.max(0, left)); t.classList.remove('fb-paused'); }
    t.querySelector('.fb-x').onclick = close;
    if (life) {
      t.setAttribute('data-life', life);
      t._run = function () { t._run = null; t._running = true; t.classList.add('fb-running'); resume(); };
      t.addEventListener('pointerenter', pause); t.addEventListener('pointerleave', resume);
      t.addEventListener('focusin', pause); t.addEventListener('focusout', resume);
    }
    var all = box.querySelectorAll('.fb-toast'); for (var i = 0; i < all.length - 4; i++) all[i].remove();
    pump();
    return t;
  }
  /* ---------- маленький праздник: горсть золотых искр из уведомления (герой согласован, новый уровень) ---------- */
  function confetti(from) {
    if (reduced() || !from || !from.getBoundingClientRect) return;
    var r = from.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    var cols = ['var(--accent)', 'var(--accent2)', 'var(--green)', 'var(--secret)', '#fff'];
    for (var i = 0; i < 36; i++) {
      var c = document.createElement('i'); c.className = 'fb-confetti'; c.style.left = cx + 'px'; c.style.top = cy + 'px'; c.style.background = cols[i % cols.length];
      document.body.appendChild(c);
      var a = Math.PI / 2 + (Math.random() - 0.5) * 2.4, v = 90 + Math.random() * 140;
      c.animate([{transform: 'translate(-50%,-50%) rotate(0)', opacity: 1},
                 {transform: 'translate(' + (Math.cos(a) * v) + 'px,' + (Math.sin(a) * v) + 'px) rotate(' + (Math.random() * 540) + 'deg)', opacity: 1, offset: 0.6},
                 {transform: 'translate(' + (Math.cos(a) * v * 1.2) + 'px,' + (Math.sin(a) * v + 140) + 'px) rotate(' + (Math.random() * 720) + 'deg)', opacity: 0}],
                {duration: 1200 + Math.random() * 500, easing: 'cubic-bezier(.15,.7,.3,1)', fill: 'forwards'}).onfinish = (function (el) { return function () { el.remove(); }; })(c);
    }
  }
  window.Toast = {celebrate: function (m) { var t = toast(m, 'ok', 5000); setTimeout(function () { confetti(t); }, 250); return t; }, ok: function (m, ms) { return toast(m, 'ok', ms); }, error: function (m, ms) { return toast(m, 'error', ms); },
                  warn: function (m, ms) { return toast(m, 'warn', ms); }, info: function (m, ms) { return toast(m, 'info', ms); }};
  // системные alert() заменяются красивой ошибкой: ничего не блокируют и не выбивают из игры
  var nativeAlert = window.alert;
  window.alert = function (m) { try { toast(String(m), /не удалось|ошиб|нельзя|нет связи|недоступ/i.test(String(m)) ? 'error' : 'warn'); } catch (e) { nativeAlert.call(window, m); } };

  /* ---------- сообщения сервера (flash): галочка/крест рисуются, ошибка «выскакивает» ---------- */
  function enhanceFlash(el) {
    if (el.dataset.fb) return; el.dataset.fb = '1';
    var err = el.classList.contains('flash-error'), ok = el.classList.contains('flash-ok');
    if (!err && !ok) return;
    el.insertAdjacentHTML('afterbegin', err ? CROSS : CHECK);
    el.classList.add('fb-flash', err ? 'fb-flash-error' : 'fb-flash-ok');
    if (ok) setTimeout(function () { el.classList.add('fb-flash-out'); setTimeout(function () { el.style.display = 'none'; }, 500); }, 7000);
  }
  function scanFlash() {
    // сообщения сервера (Flask flash) — туда же, где все уведомления: сверху по центру
    document.querySelectorAll('.flash[data-server-flash]:not([data-fb])').forEach(function (el) {
      el.dataset.fb = '1';
      // ошибка у поля (аудит доступности, п. 9): сервер назвал поле — сообщение под ним, поле в фокусе; иначе — уведомление
      var fld = el.dataset.field && document.querySelector('main [name="' + el.dataset.field + '"]:not([type=hidden])');
      if (fld && window.fieldError) {
        window.fieldError(fld, el.textContent.trim()); el.remove();
        var hid = fld.closest('[hidden][id]'); if (hid) location.hash = '#' + hid.id;     // поле в скрытом разделе (пульт Мастера) — открыть его
        setTimeout(function () { if (fld.offsetParent) { fld.focus({preventScroll: true}); fld.scrollIntoView({block: 'center'}); } }, 250);
        return;
      }
      var party = el.classList.contains('flash-celebrate');
      var kind = el.classList.contains('flash-error') ? 'error' : (el.classList.contains('flash-ok') || party) ? 'ok' : el.classList.contains('flash-warn') ? 'warn' : 'info';
      var t = toast(el.textContent.trim(), kind, party ? 5000 : undefined); el.remove();
      if (party) setTimeout(function () { confetti(t); }, 250);
    });
    document.querySelectorAll('.flash:not([data-fb])').forEach(enhanceFlash);
  }

  /* ---------- ошибка у поля: покачивание (motion.js), красное эхо и зигзаг под полем ---------- */
  document.addEventListener('invalid', function (e) {
    var el = e.target; if (!el.classList || reduced()) return;
    el.classList.remove('fb-bad'); void el.offsetWidth; el.classList.add('fb-bad');
    setTimeout(function () { el.classList.remove('fb-bad'); }, 1600);
  }, true);

  /* ---------- баннер потери связи (Offline) ---------- */
  (function conn() {
    var bar = null, fails = 0, down = false, hideTimer = 0;
    function make() {
      if (bar && bar.isConnected) return bar;
      bar = document.createElement('div'); bar.className = 'fb-conn'; bar.setAttribute('role', 'status'); bar.hidden = true;
      document.body.appendChild(bar); return bar;
    }
    function lost() {
      if (down) return; down = true; clearTimeout(hideTimer);
      if (window.FX && FX.ui) FX.ui('ui-offline'); var b = make(); b.className = 'fb-conn bad'; b.innerHTML = WIFI + '<span>Нет связи с сервером. Пробую снова<span class="fb-dots"><i></i><i></i><i></i></span></span>'; b.hidden = false;
    }
    function back() {
      fails = 0; if (!down) return; down = false;
      if (window.FX && FX.ui) FX.ui('ui-online'); var b = make(); b.className = 'fb-conn good'; b.innerHTML = CHECK + '<span>Связь восстановлена</span>'; b.hidden = false;
      hideTimer = setTimeout(function () { b.classList.add('out'); setTimeout(function () { b.hidden = true; }, 400); }, 1800);
    }
    document.addEventListener('live:offline', function () { if (++fails >= 2) lost(); });
    document.addEventListener('live:online', back);
    window.addEventListener('offline', lost);
    window.addEventListener('online', function () { setTimeout(function () { if (navigator.onLine) back(); }, 300); });
  })();

  /* ---------- «отправляю…» на кнопках форм (Load & Success): после ответа страница покажет галочку ---------- */
  var SKIP_ACTION = /export|download|backup|\.txt|\.pdf|\.json|restart/i;
  document.addEventListener('submit', function (e) {
    var f = e.target, b = e.submitter;
    setTimeout(function () {
      if (e.defaultPrevented || !b || !f.isConnected || b.hasAttribute('data-hold') || f.hasAttribute('data-no-sending') || f.target === '_blank') return;
      if (SKIP_ACTION.test(f.getAttribute('action') || '')) return;
      b.style.setProperty('--fb-ink', getComputedStyle(b).color);
      b.classList.add('fb-sending');
      setTimeout(function () { b.classList.remove('fb-sending'); }, 12000);
    }, 0);
  });
  window.addEventListener('pageshow', function () { document.querySelectorAll('.fb-sending').forEach(function (b) { b.classList.remove('fb-sending'); }); });

  /* ---------- Удалённое можно вернуть: <form data-undo="li" data-undo-text="Заметка удалена">
     Строка рассыпается пылью и прячется, в уведомлении — «Вернуть». Сервер ничего не узнаёт, пока уведомление не закрылось
     (само через 6 с или крестиком) — тогда форма уходит фоном. Чтобы удаление не потерялось при уходе со страницы, оно
     записано в localStorage: переход по ссылке сначала досылает его, а при закрытии вкладки (или другом уходе) его дошлёт
     следующая загрузка любой страницы сайта — в этой вкладке сразу, в других — когда окно «Вернуть» уже прошло. ---------- */
  (function undoDelete() {
    var KEY = 'fb-undo-pending', LIFE = 6000, pending = [];
    var tab = (function () { try { var t = sessionStorage.getItem('fb-tab'); if (!t) { t = String(Math.random()).slice(2); sessionStorage.setItem('fb-tab', t); } return t; } catch (e) { return ''; } })();
    function recs() { try { return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (e) { return []; } }
    function save(list) { try { if (list.length) localStorage.setItem(KEY, JSON.stringify(list)); else localStorage.removeItem(KEY); } catch (e) { /* без хранилища — только в памяти */ } }
    function forget(id) { save(recs().filter(function (r) { return r.id !== id; })); }
    function post(r) {
      var fd = new FormData(); r.fields.forEach(function (kv) { fd.append(kv[0], kv[1]); });
      return fetch(r.url, {method: 'POST', body: fd, credentials: 'same-origin', keepalive: true});
    }
    function drop(p) { var i = pending.indexOf(p); if (i >= 0) pending.splice(i, 1); }
    // прячем встроенным стилем: атрибут hidden перебивается display у строк (.gallery figure, .log-full li…)
    function show(row) { row.style.removeProperty('display'); row.classList.remove('fb-dusting'); }
    function commit(p) {
      if (p.done) return p.sent || Promise.resolve(); p.done = true; drop(p);
      p.sent = post(p.rec)
        .then(function (r) { forget(p.rec.id); if (!r.ok) throw r; p.row.remove(); })
        .catch(function () { forget(p.rec.id); undust(p.row); toast('Не удалось удалить. Обновите страницу и попробуйте ещё раз.', 'error'); });
      return p.sent;
    }
    // пыль: строка стирается слева направо, и с края стирания волной разлетаются крупинки в цветах темы;
    // при «Вернуть» — наоборот: крупинки слетаются обратно, строка проступает из дымки и вспыхивает рамкой
    var WIPE = 1100, GRAIN = ['var(--accent)', 'var(--muted)', 'var(--accent2)', 'var(--border)'];
    function grains(row, back) {
      var r = row.getBoundingClientRect(), n = Math.min(72, 22 + Math.round(r.width * r.height / 1100)), col = getComputedStyle(row).color;
      for (var i = 0; i < n; i++) {
        var x = Math.random() * r.width, y = Math.random() * r.height, s = 3 + Math.random() * 4;
        var d = document.createElement('i'); d.className = 'fb-dust';
        d.style.left = (r.left + x) + 'px'; d.style.top = (r.top + y) + 'px'; d.style.width = d.style.height = s.toFixed(1) + 'px';
        d.style.background = i % 5 ? GRAIN[i % 4] : col;
        document.body.appendChild(d);
        var far = {opacity: 0, transform: 'translate(' + (40 + Math.random() * 150) + 'px,' + (-30 - Math.random() * 90) + 'px) rotate(' + Math.round(Math.random() * 540 - 270) + 'deg) scale(.2)'};
        var near = {opacity: 1, transform: 'none'};
        d.animate(back ? [far, near] : [near, far], back
          ? {duration: 520 + Math.random() * 260, delay: (1 - x / r.width) * 220 + Math.random() * 120, easing: 'cubic-bezier(.5, 0, .7, .4)', fill: 'both'}
          : {duration: 850 + Math.random() * 650, delay: (x / r.width) * (WIPE - 350) + Math.random() * 120, easing: 'cubic-bezier(.2, .6, .3, 1)', fill: 'both'}
        ).onfinish = (function (el) { return function () { el.remove(); }; })(d);
      }
    }
    function dust(row, done) {
      if (reduced()) { done(); return; }
      grains(row, false);
      row.classList.add('fb-dusting');
      setTimeout(done, WIPE);
    }
    // соседи съезжают на место строки (и расступаются перед вернувшейся) плавно, а не прыжком
    function glide(row, change) {
      var sibs = reduced() || !row.parentElement ? [] : Array.prototype.filter.call(row.parentElement.children, function (el) {
        if (el === row) return false; var b = el.getBoundingClientRect(); return b.height && b.bottom > -200 && b.top < innerHeight + 200;
      });
      var was = sibs.map(function (el) { return el.getBoundingClientRect(); });
      change();
      sibs.forEach(function (el, i) {
        var b = el.getBoundingClientRect(), dx = was[i].left - b.left, dy = was[i].top - b.top;
        if (Math.abs(dx) + Math.abs(dy) > 1) el.animate([{transform: 'translate(' + dx + 'px,' + dy + 'px)'}, {transform: 'none'}], {duration: 520, easing: 'cubic-bezier(.3, 1.25, .5, 1)'});
      });
    }
    function undust(row) {
      glide(row, function () { show(row); });
      if (reduced()) return;
      grains(row, true);
      row.animate([{opacity: 0, filter: 'blur(8px)', transform: 'translateX(-28px) scale(.97)'}, {opacity: 1, filter: 'none', transform: 'none'}],
                  {duration: 800, delay: 260, easing: 'cubic-bezier(.3, 1.35, .5, 1)', fill: 'backwards'});
      row.classList.remove('fb-undusted'); void row.offsetWidth; row.classList.add('fb-undusted');
      setTimeout(function () { row.classList.remove('fb-undusted'); }, 1900);
    }
    document.addEventListener('submit', function (e) {
      var f = e.target, sel = f.getAttribute && f.getAttribute('data-undo');
      if (!sel || e.defaultPrevented) return;
      var row = f.closest(sel); if (!row) return;
      e.preventDefault(); e.stopImmediatePropagation();
      var fields = [];
      new FormData(f).forEach(function (v, k) { if (typeof v === 'string') fields.push([k, v]); });
      if (e.submitter && e.submitter.name) fields.push([e.submitter.name, e.submitter.value]);
      // адрес — из атрибута: у формы может быть поле с именем «action», и тогда form.action — это поле
      var rec = {id: Date.now() + '-' + String(Math.random()).slice(2, 8), tab: tab, until: Date.now() + LIFE + 4000, fields: fields,
                 url: new URL(f.getAttribute('action') || location.href, location.href).href.split('#')[0]};
      save(recs().concat([rec]));
      var p = {form: f, row: row, rec: rec};
      pending.push(p);
      if (window.FX && FX.ui) FX.ui('ui-delete'); 
      dust(row, function () { if (!p.undone) glide(row, function () { row.style.display = 'none'; }); });
      var t = toast(f.getAttribute('data-undo-text') || 'Удалено', 'info', LIFE);
      var b = document.createElement('button'); b.type = 'button'; b.className = 'btn btn-small btn-ghost fb-undo'; b.textContent = 'Вернуть';
      t.insertBefore(b, t.querySelector('.fb-x'));
      b.onclick = function () {
        p.done = p.undone = true; drop(p); forget(rec.id); undust(row); if (window.FX && FX.ui) FX.ui('ui-undo'); 
        t.querySelector('.fb-x').click();
        var focus = row.querySelector('a, button, input, [tabindex]'); if (focus) focus.focus({preventScroll: true});
      };
      new MutationObserver(function () { if (t.classList.contains('out')) commit(p); }).observe(t, {attributes: true, attributeFilter: ['class']});
    }, true);
    // переход по ссылке внутри сайта: сначала дослать удаления (не дольше 2,5 с)
    document.addEventListener('click', function (e) {
      if (!pending.length || e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      var a = e.target.closest && e.target.closest('a[href]');
      if (!a || a.target === '_blank' || a.hasAttribute('download') || a.origin !== location.origin) return;
      if (a.pathname === location.pathname && a.search === location.search && a.hash) return;     // якорь на этой же странице
      e.preventDefault();
      var go = function () { location.href = a.href; };
      Promise.race([Promise.all(pending.slice().map(commit)), new Promise(function (ok) { setTimeout(ok, 2500); })]).then(go, go);
    });
    // следующая загрузка: дослать то, что осталось от прошлой страницы этой вкладки, и просроченное из других вкладок
    var now = Date.now(), left = [];
    recs().forEach(function (r) {
      if (r.tab === tab || r.until < now) post(r).catch(function () { /* нет связи — запись уже снята: повторно не шлём, чтобы не держать её вечно */ });
      else left.push(r);
    });
    save(left);
  })();

  /* ---------- смена иконки у переключателей (Icon Morph): <label class="switch" data-morph="u-lock,u-edit"> ---------- */
  function initMorph(sw) {
    if (sw.dataset.morphed || !window.ic) return;
    var ids = (sw.dataset.morph || '').split(','); if (ids.length < 2) return;
    var slider = sw.querySelector('.slider'); if (!slider) return;
    sw.dataset.morphed = '1';
    var wrap = document.createElement('span'); wrap.className = 'sw-morph'; wrap.setAttribute('aria-hidden', 'true');
    wrap.innerHTML = '<span class="a">' + window.ic(ids[0]) + '</span><span class="b">' + window.ic(ids[1]) + '</span>';
    slider.appendChild(wrap);
  }
  function scanMorph() { document.querySelectorAll('.switch[data-morph]:not([data-morphed])').forEach(initMorph); }

  function scan() { scanFlash(); scanMorph(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', scan); else scan();
  var timer = 0;
  new MutationObserver(function () { clearTimeout(timer); timer = setTimeout(scan, 80); }).observe(document.documentElement, {childList: true, subtree: true});
})();
