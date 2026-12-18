/* Мост к приложению Turntables для Android (clients/android-player). Приложение показывает этот сайт во встроенном
   окне (WebView) и до запуска скриптов страницы добавляет объект window.TurntablesApp. Здесь — то, что во встроенном
   окне работает иначе, чем в браузере телефона:
   - вибрация идёт через телефон и не ждёт касания страницы (сигнал «Ваш ход!» приходит и на нетронутую вкладку);
   - «Не гасить экран» работает и по HTTP: экран держит само приложение;
   - печать листа героя и копирование текста;
   - цвет системных полос телефона повторяет тему оформления;
   - кнопка «Назад» телефона: TurntablesBack() даёт приложению «снимок» открытых окон, по нему видно, закрыл ли Escape окно.
   В обычном браузере файл ничего не делает. */
(function () {
  'use strict';
  var app = window.TurntablesApp;
  if (!app) return;
  var doc = document;

  function define(obj, name, value) {
    try { Object.defineProperty(obj, name, {configurable: true, writable: true, value: value}); } catch (e) { /* старый движок — как есть */ }
  }

  /* ---------- вибрация: navigator.vibrate(200) и navigator.vibrate([200, 100, 200]) ---------- */
  define(navigator, 'vibrate', function (pattern) {
    var list = Array.isArray(pattern) ? pattern : [pattern];
    list = list.slice(0, 32).map(function (n) { n = Number(n); return isFinite(n) && n > 0 ? Math.min(Math.round(n), 10000) : 0; });
    try { app.vibrate(JSON.stringify(list)); return true; } catch (e) { return false; }
  });

  /* ---------- «не гасить экран»: navigator.wakeLock.request('screen'), как в браузере ---------- */
  var held = [];
  function syncWake() { try { app.keepAwake(held.length > 0); } catch (e) { /* ничего */ } }
  function sentinel() {
    var s;
    try { s = new EventTarget(); } catch (e) { s = doc.createElement('span'); }
    s.type = 'screen'; s.released = false; s.onrelease = null;
    s.release = function () {
      if (!s.released) {
        s.released = true;
        held = held.filter(function (x) { return x !== s; });
        syncWake();
        var ev = new Event('release');
        s.dispatchEvent(ev);
        if (typeof s.onrelease === 'function') s.onrelease(ev);
      }
      return Promise.resolve();
    };
    return s;
  }
  function releaseAll() { held.slice().forEach(function (s) { s.release(); }); }
  define(navigator, 'wakeLock', {
    request: function (type) {
      if (type && type !== 'screen') return Promise.reject(new TypeError('Поддерживается только wakeLock «screen»'));
      if (doc.hidden) return Promise.reject(new DOMException('Страница скрыта', 'NotAllowedError'));
      var s = sentinel(); held.push(s); syncWake();
      return Promise.resolve(s);
    }
  });
  // браузер отпускает экран, когда вкладка скрыта; сайт сам просит снова, когда она видна (live.js, ritual-player.js)
  doc.addEventListener('visibilitychange', function () { if (doc.hidden) releaseAll(); });
  window.addEventListener('pagehide', releaseAll);

  /* ---------- печать (лист героя, ведомость) ---------- */
  define(window, 'print', function () { try { app.print(doc.title || ''); } catch (e) { /* ничего */ } });

  /* ---------- копирование: по HTTP браузерного буфера обмена нет ---------- */
  if (!navigator.clipboard || !window.isSecureContext) {
    define(navigator, 'clipboard', {
      writeText: function (text) {
        try { app.copy(String(text)); return Promise.resolve(); } catch (e) { return Promise.reject(e); }
      },
      readText: function () { return Promise.reject(new DOMException('Чтение буфера обмена недоступно', 'NotAllowedError')); }
    });
  }

  /* ---------- цвет системных полос по теме: meta theme-color и акцент темы ---------- */
  function rgb(value) {
    value = String(value || '').trim();
    if (!value) return -1;
    var probe = doc.createElement('i');
    probe.style.display = 'none'; probe.style.color = value;
    if (!probe.style.color) return -1;
    (doc.body || doc.documentElement).appendChild(probe);
    var c = getComputedStyle(probe).color;
    probe.remove();
    var m = /rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)/.exec(c), k = 1;
    if (!m) { m = /color\(srgb\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)/.exec(c); k = 255; }
    if (!m) return -1;
    var px = [m[1], m[2], m[3]].map(function (v) { return Math.max(0, Math.min(255, Math.round(parseFloat(v) * k))); });
    return (px[0] << 16) | (px[1] << 8) | px[2];
  }
  var sent = '', timer = 0;
  function reportTheme() {
    timer = 0;
    var meta = doc.querySelector('meta[name="theme-color"]');
    var bg = rgb(meta && meta.content), accent = rgb(getComputedStyle(doc.documentElement).getPropertyValue('--accent'));
    if (bg < 0 && doc.body) bg = rgb(getComputedStyle(doc.body).backgroundColor);
    var key = bg + ':' + accent;
    if (bg < 0 || key === sent) return;
    sent = key;
    try { app.theme(bg, accent); } catch (e) { /* ничего */ }
  }
  function soon() { if (!timer) timer = setTimeout(reportTheme, 60); }
  function watchTheme() {
    reportTheme();
    // смена темы в «Оформлении» меняет meta theme-color и атрибуты <html> без перезагрузки
    var mo = new MutationObserver(soon);
    mo.observe(doc.documentElement, {attributes: true});
    mo.observe(doc.head || doc.documentElement, {subtree: true, childList: true, attributes: true, attributeFilter: ['content']});
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', watchTheme); else watchTheme();

  /* ---------- «Назад»: снимок открытых окон, меню и панелей ----------
     Приложение берёт снимок, посылает странице Escape и через четверть секунды берёт снимок снова: если он изменился,
     Escape закрыл окно сайта и уходить со страницы не нужно. В снимке только признаки окон и плавающих панелей —
     живые обновления отряда, боя и чата их почти не трогают. */
  function floating() {     // видимые элементы с position: fixed — чат, музыка, сцены, всплывающие листы
    var all = doc.body ? doc.body.getElementsByTagName('*') : [], count = 0;
    for (var i = 0; i < all.length; i++) {
      if (getComputedStyle(all[i]).position === 'fixed' && all[i].getClientRects().length) count++;
    }
    return count;
  }
  window.TurntablesBack = function () {
    function n(sel) { try { return doc.querySelectorAll(sel).length; } catch (e) { return 0; } }
    return [n('dialog[open]'), n(':popover-open'), n('[aria-expanded="true"]'), n('details[open]'),
      n('.open,.is-open,[data-open]'), floating(), doc.fullscreenElement ? 1 : 0, location.href].join('|');
  };
})();
