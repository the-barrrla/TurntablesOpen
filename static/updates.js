/* Обновления (templates/_updates.html, templates/updates_full.html): переключатель версий, окно «Что нового»
   и полный патчноут — ролики без звука, слайдер «было / стало», картинка крупно.
   Переключатель: стрелки ‹ › и список версий; видна одна версия, по умолчанию самая новая. На странице /updates
   выбранная версия пишется в адрес (?v=…), чтобы ссылкой можно было поделиться.
   Окно показывается один раз на каждую новую версию: какую человек уже видел, браузер помнит в localStorage. */
(function () {
  'use strict';
  var KEY = 'tt-updates-seen';

  function setup(box) {
    var vers = Array.prototype.slice.call(box.querySelectorAll('[data-upd-ver]'));
    var sel = box.querySelector('[data-upd-select]');
    var steps = box.querySelectorAll('[data-upd-step]');
    if (!vers.length || !sel) return;
    box.classList.add('upd-on');
    function index() { return Math.max(0, vers.findIndex(function (v) { return v.dataset.updVer === sel.value; })); }
    function show(push) {
      var i = index();
      vers.forEach(function (v, k) { v.classList.toggle('upd-cur', k === i); });
      steps.forEach(function (b) { var j = i + Number(b.dataset.updStep); b.disabled = j < 0 || j >= vers.length; });
      if (push && box.closest('.upd-page')) {
        var u = new URL(location.href); u.searchParams.set('v', sel.value); history.replaceState(null, '', u);
      }
    }
    sel.addEventListener('change', function () { show(true); });
    steps.forEach(function (b) {
      b.addEventListener('click', function () {
        var j = index() + Number(b.dataset.updStep);
        if (j < 0 || j >= vers.length) return;
        sel.value = vers[j].dataset.updVer;
        sel.dispatchEvent(new Event('change', {bubbles: true}));
      });
    });
    box.addEventListener('keydown', function (e) {
      if (e.target.closest('select, .ps')) return;
      var d = e.key === 'ArrowLeft' ? 1 : e.key === 'ArrowRight' ? -1 : 0;
      var b = d && box.querySelector('[data-upd-step="' + d + '"]');
      if (b && !b.disabled) { e.preventDefault(); b.click(); }
    });
    show(false);
  }

  // номера версий бывают с точкой: 16 < 16.1 < 16.9 < 16.10 < 17, поэтому сравниваются по частям, а не как дроби
  function newer(a, b) {
    var x = String(a || '').split('.'), y = String(b || '').split('.');
    for (var i = 0; i < Math.max(x.length, y.length); i++) {
      var d = (parseInt(x[i], 10) || 0) - (parseInt(y[i], 10) || 0);
      if (d) return d > 0;
    }
    return false;
  }

  function popup() {
    var dlg = document.getElementById('updates-dialog');
    if (!dlg || typeof dlg.showModal !== 'function') return;
    var now = dlg.dataset.updVersion || '', seen = '';
    try { seen = localStorage.getItem(KEY) || ''; } catch (e) { /* без хранилища — покажем, как в первый раз */ }
    if (!newer(now, seen)) return;
    if (document.querySelector('.upd-page')) { try { localStorage.setItem(KEY, now); } catch (e) { /* ничего */ } return; }   // уже на странице «Обновления»
    function done() { try { localStorage.setItem(KEY, now); } catch (e) { /* ничего */ } }
    dlg.addEventListener('close', done);
    dlg.querySelectorAll('[data-close-dialog]').forEach(function (b) { b.addEventListener('click', function () { dlg.close(); }); });
    dlg.querySelectorAll('.upd-all, .upd-cta').forEach(function (a) { a.addEventListener('click', done); });
    // другое окно (приветствие, материал Мастера) не перебиваем: ждём, пока его закроют
    function tryShow() { if (document.querySelector('dialog[open]')) setTimeout(tryShow, 1000); else dlg.showModal(); }
    setTimeout(tryShow, 600);
  }

  // ролик в пояснении пункта: играет, пока пункт открыт; при «уменьшить движение» — только по кнопке
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced'); }
  function videos() {
    document.addEventListener('toggle', function (e) {
      var d = e.target;
      if (!d.classList || !d.classList.contains('upd-about')) return;
      d.querySelectorAll('video').forEach(function (v) {
        if (!d.open) { v.pause(); return; }
        if (reduced()) { v.controls = true; return; }
        var p = v.play(); if (p && p.catch) p.catch(function () { v.controls = true; });   // браузер не дал — пусть будет кнопка
      });
    }, true);
  }

  // полный патчноут: ролики играют, пока их видно (без звука, по кругу); при «уменьшить движение» — только по кнопке
  function clips(root) {
    var vids = Array.prototype.slice.call(root.querySelectorAll('video[data-upd-clip]'));
    if (!vids.length) return;
    if (reduced() || !('IntersectionObserver' in window)) { vids.forEach(function (v) { v.controls = true; v.preload = 'metadata'; }); return; }
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        var v = e.target;
        if (e.isIntersecting) { var p = v.play(); if (p && p.catch) p.catch(function () { v.controls = true; }); } else v.pause();
      });
    }, {threshold: .45});
    vids.forEach(function (v) { v.preload = 'auto'; io.observe(v); });
  }

  // «было / стало»: черта идёт за ползунком (он во всю картинку и прозрачный — тянуть можно где угодно, стрелки тоже работают)
  function compares(root) {
    root.querySelectorAll('[data-cmp]').forEach(function (f) {
      var box = f.querySelector('.updp-cmp-box'), r = f.querySelector('.updp-cmp-range');
      if (!box || !r) return;
      function upd() { box.style.setProperty('--pos', r.value + '%'); }
      // пузырёк со значением у ползунков (motion.js) слушает документ: тут черта сама показывает, где «было» и «стало»
      r.addEventListener('input', function (e) { upd(); e.stopPropagation(); });
      r.addEventListener('pointerdown', function (e) { e.stopPropagation(); }, {passive: true});
      upd();
    });
  }

  // картинка крупно: нажатие на снимок открывает его во весь экран
  function zoom(root) {
    var dlg = document.getElementById('updp-zoom');
    if (!dlg || typeof dlg.showModal !== 'function') return;
    var img = dlg.querySelector('img');
    root.addEventListener('click', function (e) {
      var t = e.target.closest('.updp-fig img');
      if (!t) return;
      img.src = t.currentSrc || t.src; img.alt = t.alt || '';
      dlg.showModal();
    });
    dlg.addEventListener('click', function (e) { if (e.target === dlg || e.target.closest('[data-close-dialog]') || e.target === img) dlg.close(); });
  }

  function init() {
    videos();
    document.querySelectorAll('[data-updates]').forEach(setup);
    document.querySelectorAll('[data-updp]').forEach(function (p) { clips(p); compares(p); zoom(p); });
    popup();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
