/* Поиск в шапке: по нажатию поле «переезжает» вверх по центру экрана, остальное затемняется, есть кнопка «Отмена».
   Под полем: недавние запросы (чипы), живые подсказки, «ничего не найдено», индикатор загрузки, очистка поля.
   Горячие клавиши: «/» или Ctrl+K открывают, Esc закрывает, стрелки выбирают, Enter — перейти или искать везде.
   Идеи — Recent Chips, Live Suggestions, Clear Field, No Results, Search Loading, Focus Morph из каталога
   ui-motion-prompts.pages.dev, код свой. Стили — static/search.css. */
(function () {
  'use strict';
  var form = document.querySelector('form.searchbox');
  var input = form && form.querySelector('input[name="q"]');
  if (!input || !input.dataset.suggestUrl) return;
  var URL_ = input.dataset.suggestUrl;
  input.removeAttribute('data-suggest-url');            // старые подсказки (static/suggest.js) для этого поля отключаем
  var root = document.documentElement;
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || root.classList.contains('fx-reduced'); }
  var MAGN = '<svg class="sq-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/></svg>';

  /* ---------- память: недавние запросы ---------- */
  var KEY = 'sq:recent';
  function recent() { try { return JSON.parse(localStorage.getItem(KEY) || '[]').filter(Boolean).slice(0, 6); } catch (e) { return []; } }
  function remember(q) {
    q = (q || '').trim(); if (!q) return;
    var r = recent().filter(function (x) { return x.toLowerCase() !== q.toLowerCase(); }); r.unshift(q);
    try { localStorage.setItem(KEY, JSON.stringify(r.slice(0, 6))); } catch (e) { /* ничего */ }
  }
  function forget(q) {
    try { localStorage.setItem(KEY, JSON.stringify(recent().filter(function (x) { return x !== q; }))); } catch (e) { /* ничего */ }
  }

  /* ---------- разметка внутри формы ---------- */
  var clear = document.createElement('button'); clear.type = 'button'; clear.className = 'sq-clear'; clear.setAttribute('aria-label', 'Очистить поле'); clear.innerHTML = '×'; clear.hidden = true;
  var spin = document.createElement('i'); spin.className = 'sq-spin'; spin.setAttribute('aria-hidden', 'true');
  var cancel = document.createElement('button'); cancel.type = 'button'; cancel.className = 'sq-cancel'; cancel.textContent = 'Отмена';
  var panel = document.createElement('div'); panel.className = 'sq-panel'; panel.hidden = true; panel.setAttribute('role', 'listbox');
  var dim = document.createElement('div'); dim.className = 'sq-dim'; dim.hidden = true;
  form.appendChild(clear); form.appendChild(spin); form.appendChild(cancel); form.appendChild(panel);
  var host = form.closest('.topbar') || document.body;      // затемнение живёт в том же слое, что и поле
  host.insertBefore(dim, host.firstChild);
  form.classList.add('sq');

  var isOpen = false, ghost = null, rows = [], active = -1, timer = 0, ctrl = null, seq = 0;

  /* ---------- открыть / закрыть с «переездом» ---------- */
  function open() {
    if (isOpen) return; isOpen = true;
    var first = form.getBoundingClientRect(), cs = getComputedStyle(form);
    ghost = document.createElement('div'); ghost.className = 'sq-ghost';
    ghost.style.cssText = 'width:' + first.width + 'px;height:' + first.height + 'px;flex:' + cs.flex + ';margin:' + cs.margin + ';grid-row:' + cs.gridRowStart + ';grid-column:' + cs.gridColumnStart + '/' + cs.gridColumnEnd + ';order:' + cs.order + ';max-width:' + cs.maxWidth;
    form.parentNode.insertBefore(ghost, form);
    host.classList.add('sq-host');
    form.classList.add('sq-open'); dim.hidden = false; void dim.offsetWidth; dim.classList.add('on'); document.body.classList.add('sq-lock');
    if (!reduced()) {
      var last = form.getBoundingClientRect();
      form.animate([{transform: 'translate(' + (first.left - last.left) + 'px,' + (first.top - last.top) + 'px) scale(' + (first.width / last.width) + ',1)', transformOrigin: 'top left'}, {transform: 'none', transformOrigin: 'top left'}],
        {duration: 320, easing: 'cubic-bezier(.2, .9, .3, 1)'});
    }
    render();
  }
  function close() {
    if (!isOpen) return; isOpen = false;
    clearTimeout(timer); if (ctrl) ctrl.abort();
    var first = form.getBoundingClientRect();
    form.classList.remove('sq-open'); panel.hidden = true; spin.classList.remove('on');
    if (ghost) { ghost.remove(); ghost = null; }
    dim.classList.remove('on'); setTimeout(function () { if (!isOpen) { dim.hidden = true; host.classList.remove('sq-host'); } }, 220); document.body.classList.remove('sq-lock');
    if (!reduced()) {
      var last = form.getBoundingClientRect();
      form.animate([{transform: 'translate(' + (first.left - last.left) + 'px,' + (first.top - last.top) + 'px) scale(' + (first.width / last.width) + ',1)', transformOrigin: 'top left'}, {transform: 'none', transformOrigin: 'top left'}],
        {duration: 240, easing: 'ease-out'});
    }
    input.blur();
  }

  /* ---------- содержимое панели ---------- */
  function hl(text, q) {
    var i = text.toLowerCase().indexOf(q.toLowerCase());
    return i < 0 ? esc(text) : esc(text.slice(0, i)) + '<mark>' + esc(text.slice(i, i + q.length)) + '</mark>' + esc(text.slice(i + q.length));
  }
  function setRows() { rows = [].slice.call(panel.querySelectorAll('.sq-row')); active = -1; }
  function mark(i) {
    if (!rows.length) return;
    active = (i + rows.length) % rows.length;
    rows.forEach(function (r, k) { r.classList.toggle('active', k === active); });
    rows[active].scrollIntoView({block: 'nearest'});
  }
  function footer(q) {
    return '<a class="sq-row sq-all" href="' + esc(form.action) + '?q=' + encodeURIComponent(q) + '&amp;go=1">' + MAGN + '<span>Искать «' + esc(q) + '» везде</span><kbd>↵</kbd></a>';
  }
  function render() {
    var q = input.value.trim();
    clear.hidden = !input.value;
    if (!q) {
      var r = recent();
      if (!r.length) { panel.hidden = true; rows = []; return; }
      panel.innerHTML = '<div class="sq-head"><span>Недавние</span><button type="button" class="sq-wipe">Очистить</button></div><div class="sq-chips">' +
        r.map(function (x) { return '<span class="sq-chip"><button type="button" class="sq-row" data-q="' + esc(x) + '">' + esc(x) + '</button><button type="button" class="sq-x" data-forget="' + esc(x) + '" aria-label="Убрать из недавних">×</button></span>'; }).join('') + '</div>';
      panel.hidden = false; setRows(); return;
    }
    // пока идёт загрузка — мерцающий скелет, если показать нечего
    if (!panel.querySelector('.sq-list') && !panel.querySelector('.sq-empty')) {
      panel.innerHTML = '<div class="sq-skel"><span class="skel"></span><span class="skel" style="width:70%"></span><span class="skel" style="width:85%"></span></div>';
      panel.hidden = false; rows = [];
    }
  }
  function show(list, q) {
    if (!list.length) {
      panel.innerHTML = '<div class="sq-empty"><svg class="sq-ic big" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/><path class="q" d="M8.4 9.2a2.2 2.2 0 1 1 3.1 2c-.6.3-1 .7-1 1.4M10.5 14.6v.1"/></svg><b>Ничего не найдено</b><span>по запросу «' + esc(q) + '» нет ни статей, ни героев, ни НПС</span></div>' + footer(q);
    } else {
      panel.innerHTML = '<ul class="sq-list">' + list.map(function (it) {
        return '<li><a class="sq-row" href="' + esc(it.href) + '" data-title="' + esc(it.title) + '"><span class="sq-t">' + hl(it.title, q) + '</span><em class="sq-k">' + esc(it.kind) + '</em></a></li>';
      }).join('') + '</ul>' + footer(q);
    }
    panel.hidden = false; setRows();
  }
  function query() {
    var q = input.value.trim(); render();
    clearTimeout(timer); if (ctrl) ctrl.abort();
    if (!q) { spin.classList.remove('on'); return; }
    var my = ++seq;
    spin.classList.add('on');
    timer = setTimeout(function () {
      ctrl = window.AbortController ? new AbortController() : null;
      fetch(URL_ + '?q=' + encodeURIComponent(q), {credentials: 'same-origin', signal: ctrl && ctrl.signal})
        .then(function (r) { return r.ok ? r.json() : []; })
        .then(function (list) { if (my !== seq) return; spin.classList.remove('on'); show(list, q); })
        .catch(function (e) { if (e && e.name === 'AbortError') return; if (my !== seq) return; spin.classList.remove('on'); show([], q); });
    }, 180);
  }

  /* ---------- события ---------- */
  input.addEventListener('focus', function () { open(); });
  input.addEventListener('click', function () { open(); });
  input.addEventListener('input', query);
  clear.addEventListener('click', function () { input.value = ''; input.focus(); query(); });
  cancel.addEventListener('click', function () { close(); });
  dim.addEventListener('click', function () { close(); });
  form.addEventListener('submit', function () { remember(input.value); });
  panel.addEventListener('mousedown', function (e) { e.preventDefault(); });          // фокус остаётся в поле
  panel.addEventListener('click', function (e) {
    var wipe = e.target.closest('.sq-wipe'), fg = e.target.closest('[data-forget]'), chip = e.target.closest('button.sq-row[data-q]'), a = e.target.closest('a.sq-row');
    if (wipe) { try { localStorage.removeItem(KEY); } catch (x) { /* ничего */ } render(); return; }
    if (fg) { forget(fg.dataset.forget); render(); return; }
    if (chip) { input.value = chip.dataset.q; input.focus(); query(); return; }
    if (a && a.dataset.title) remember(a.dataset.title);
  });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); mark(active + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); mark(active - 1); }
    else if (e.key === 'Enter' && active >= 0) {
      var r = rows[active]; if (!r) return;
      e.preventDefault();
      if (r.dataset.q) { input.value = r.dataset.q; query(); } else { if (r.dataset.title) remember(r.dataset.title); location.href = r.getAttribute('href'); }
    }
  });
  form.addEventListener('focusout', function (e) {
    var to = e.relatedTarget;
    if (isOpen && to && !form.contains(to)) setTimeout(close, 0);
  });
  document.addEventListener('keydown', function (e) {
    var typing = /^(INPUT|TEXTAREA|SELECT)$/.test((e.target.tagName || '')) || e.target.isContentEditable;
    if ((e.key === '/' && !typing && !e.ctrlKey && !e.metaKey) || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k')) {
      if (document.querySelector('dialog[open]')) return;
      e.preventDefault(); input.focus(); input.select();
    }
  });
  window.addEventListener('pageshow', function () { if (isOpen) close(); });
})();
