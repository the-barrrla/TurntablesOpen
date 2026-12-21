/* Обновления (templates/_updates.html): переключатель версий и окно «Что нового».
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

  function popup() {
    var dlg = document.getElementById('updates-dialog');
    if (!dlg || typeof dlg.showModal !== 'function') return;
    var now = Number(dlg.dataset.updVersion) || 0, seen = 0;
    try { seen = Number(localStorage.getItem(KEY)) || 0; } catch (e) { /* без хранилища — покажем, как в первый раз */ }
    if (seen >= now) return;
    if (document.querySelector('.upd-page')) { try { localStorage.setItem(KEY, String(now)); } catch (e) { /* ничего */ } return; }   // уже на странице «Обновления»
    function done() { try { localStorage.setItem(KEY, String(now)); } catch (e) { /* ничего */ } }
    dlg.addEventListener('close', done);
    dlg.querySelectorAll('[data-close-dialog]').forEach(function (b) { b.addEventListener('click', function () { dlg.close(); }); });
    dlg.querySelector('.upd-all').addEventListener('click', done);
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
        if (!reduced()) { var p = v.play(); if (p && p.catch) p.catch(function () { /* браузер не дал — есть кнопка */ }); }
      });
    }, true);
  }

  function init() {
    videos();
    document.querySelectorAll('[data-updates]').forEach(setup);
    popup();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
