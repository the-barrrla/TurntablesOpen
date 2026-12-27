/* Предел длины у полей: сайт предупреждает о нём, а не обрезает текст молча. Один скрипт на все страницы.
   Предел берётся из самого поля, и он тот же, что на сервере:
     maxlength="4000"                          — знаков в поле;
     data-max-rows="40"                        — непустых строк («одно действие — одна строка»);
     data-max-items="20" data-max-item="30"    — значений через запятую и знаков в каждом (метки).
   Что видит человек у поля:
     «Осталось знаков: 312»                    — занято больше девяти десятых;
     «Предел — 4 000 знаков»                   — место кончилось;
     «Не поместилось знаков: 1 200»            — вставили или дописывают больше, чем входит;
     «Лишних знаков: 35»                       — длинный текст поставил сам сайт: такую форму не отправить, пока не сократят.
   Подсказка одна на страницу, висит у поля поверх остального и вёрстку не двигает. Новое поле с пределом — просто maxlength. */
(function () {
  'use strict';
  var FIELD = 'textarea, input[type=text], input[type=search], input[type=url], input[type=email], input[type=tel], input:not([type])';
  var QUIET = 40;                     // короче — про остаток молчим («18», «+2», «1к6»), говорим, только когда не влезло
  var lost = new WeakMap(), tip = null, cur = null, drag = null, raf = 0, again = 0;

  function num(n) { return String(n).replace(/\B(?=(\d{3})+$)/g, '\u00a0'); }
  function attr(el, k) { return Math.max(0, parseInt(el.getAttribute(k), 10) || 0); }
  function max(el) { return el.maxLength > 0 ? el.maxLength : 0; }
  function field(t) { return t && t.matches && t.matches(FIELD) && !t.readOnly && !t.disabled && (max(t) || attr(t, 'data-max-rows') || attr(t, 'data-max-items')) ? t : null; }
  function free(el) {                 // сколько знаков войдёт вместо выделенного
    var sel = 0;
    try { sel = el.selectionEnd - el.selectionStart; } catch (e) { /* у этого вида поля выделения нет */ }
    return Math.max(0, max(el) - el.value.length + sel);
  }

  /* что сказать о поле: {t: текст, bad: красным, over: так отправлять нельзя} */
  function state(el) {
    var m = max(el), n = el.value.length, rows = attr(el, 'data-max-rows'), items = attr(el, 'data-max-items'), each = attr(el, 'data-max-item'), k;
    if (m && n > m) return {t: 'Лишних знаков: ' + num(n - m) + '. Предел — ' + num(m), bad: 1, over: 1};
    if (rows) {
      k = el.value.split('\n').filter(function (x) { return x.trim(); }).length;
      if (k > rows) return {t: 'Лишних строк: ' + num(k - rows) + '. Предел — ' + num(rows), bad: 1, over: 1};
    }
    if (items) {
      var list = el.value.split(/[,;\n]/).map(function (x) { return x.trim(); }).filter(Boolean);
      var big = each && list.filter(function (x) { return x.length > each; })[0];
      if (list.length > items) return {t: 'Лишних значений: ' + num(list.length - items) + '. Предел — ' + num(items), bad: 1, over: 1};
      if (big) return {t: '«' + big.slice(0, 16) + '…» длиннее ' + num(each) + ' знаков', bad: 1, over: 1};
    }
    if (!m) return null;
    if (n < m) lost.delete(el);
    if (lost.has(el)) return {t: (lost.get(el) ? 'Не поместилось знаков: ' + num(lost.get(el)) + '. ' : '') + 'Предел — ' + num(m), bad: 1};
    if (m < QUIET) return null;
    if (n === m) return {t: 'Предел — ' + num(m) + ' знаков', bad: 1};
    return n >= m * .9 ? {t: 'Осталось знаков: ' + num(m - n)} : null;
  }

  /* ---------- подсказка у поля ---------- */
  function hide() { cur = null; if (tip) tip.hidden = true; }
  function bar(x, y) {                // в этой точке — закреплённая панель, кнопки которой закрывать нельзя
    for (var el = document.elementFromPoint(x, y); el && !el.contains(cur); el = el.parentElement) if (/fixed|sticky/.test(getComputedStyle(el).position)) return true;
    return false;
  }
  function place() {
    raf = 0;
    if (!cur || !tip) return;
    var r = cur.getBoundingClientRect(), vv = window.visualViewport, top = vv ? vv.offsetTop : 0, bottom = top + (vv ? vv.height : innerHeight), w = document.documentElement.clientWidth;
    if (!cur.isConnected || !r.width || r.bottom < top || r.top > bottom) { tip.style.visibility = 'hidden'; return; }
    var h = tip.offsetHeight, right = Math.min(r.right, w - 4), low = Math.min(r.bottom, bottom), y;
    // край поля может уходить под закреплённую панель с кнопками: ищем самый низ, где подсказка ляжет на само поле
    while (low > Math.max(r.top, top) + h + 12 && [3, h / 2 + 8, h + 8].some(function (k) { return document.elementFromPoint(right - 14, low - k) !== cur; })) low -= 6;
    // под полем с подсказками открывается список — там встаём над полем; длинное поле ниже края — внутри него, у видимого низа
    var up = cur.hasAttribute('list') || Object.keys(cur.dataset).some(function (k) { return k.indexOf('suggest') === 0; });
    if (low < r.bottom - 1) y = low - h - 8;
    else if (cur.tagName === 'TEXTAREA' && r.height > h * 2 && r.bottom + h / 2 < bottom && !bar(right - 14, r.bottom + h / 2)) y = r.bottom - h / 2;      // ярлычком на рамке: под полем бывают кнопки соседнего
    else if (up || r.bottom + 8 + h > bottom || bar(right - 14, r.bottom + 4 + h)) y = r.top - h - 4;
    else y = r.bottom + 4;
    tip.style.visibility = '';
    tip.style.top = Math.round(Math.max(top + 4, y)) + 'px';
    tip.style.left = Math.round(Math.max(4, right - tip.offsetWidth)) + 'px';
  }
  function later() { if (cur && !raf) raf = requestAnimationFrame(place); }
  function show(el, s) {
    if (!tip) { tip = document.createElement('div'); tip.className = 'lim-tip'; tip.setAttribute('role', 'status'); }
    var home = el.closest('dialog[open], [popover]') || document.body;      // окно лежит поверх страницы: подсказка — внутри него
    if (tip.parentNode !== home) home.appendChild(tip);
    if (tip.textContent !== s.t) tip.textContent = s.t;
    tip.classList.toggle('bad', !!s.bad);
    tip.hidden = false; cur = el; place();
    clearTimeout(again); again = setTimeout(later, 250);                     // от правки могла вырасти панель с кнопками («Не сохранено»)
  }
  function check(el) {
    var s = state(el);
    if (s) show(el, s); else if (cur === el) hide();
    return s;
  }

  /* ---------- вставили, дописали, перетащили ---------- */
  function incoming(el, text) {
    text = String(text || '');
    text = el.tagName === 'TEXTAREA' ? text.replace(/\r\n?/g, '\n') : text.replace(/[\r\n]+/g, '');
    return text.length;
  }
  function spill(e, text) {
    var el = field(e.target);
    if (!el || !max(el)) return;
    var over = incoming(el, text) - free(el);
    setTimeout(function () {          // сначала поле примет, что вошло; картинку или таблицу могла забрать сама страница
      if (e.defaultPrevented) return;
      if (over > 0) lost.set(el, over);
      check(el);
    }, 0);
  }
  document.addEventListener('paste', function (e) { spill(e, e.clipboardData && e.clipboardData.getData('text')); });
  document.addEventListener('dragstart', function (e) { drag = e.target; });
  document.addEventListener('dragend', function () { drag = null; });
  document.addEventListener('drop', function (e) { if (drag !== e.target) spill(e, e.dataTransfer && e.dataTransfer.getData('text')); });
  document.addEventListener('beforeinput', function (e) {
    var el = field(e.target);
    if (!el || !max(el) || !/^insert(Text|LineBreak|CompositionText|ReplacementText)$/.test(e.inputType)) return;
    if ((e.data == null ? 1 : e.data.length) > free(el)) { if (!lost.has(el)) lost.set(el, 0); check(el); }
  });
  document.addEventListener('input', function (e) { var el = field(e.target); if (el) check(el); });
  document.addEventListener('focusin', function (e) { var el = field(e.target); if (el) { if (!check(el) && cur) hide(); } });
  document.addEventListener('focusout', function (e) { if (cur === e.target && !tip.classList.contains('bad')) hide(); });
  document.addEventListener('close', hide, true);
  document.addEventListener('reset', hide);
  addEventListener('scroll', later, {capture: true, passive: true});
  addEventListener('resize', later);
  if (window.visualViewport) { visualViewport.addEventListener('resize', later); visualViewport.addEventListener('scroll', later); }

  /* ---------- лишнее не отправляем: сервер отрезал бы хвост ---------- */
  addEventListener('submit', function (e) {
    if (e.submitter && e.submitter.formNoValidate) return;
    var bad = Array.prototype.filter.call(e.target.elements || [], function (el) { var f = field(el), s = f && state(f); return s && s.over; })[0];
    if (!bad) return;
    e.preventDefault(); e.stopImmediatePropagation();
    for (var d = bad.closest('details:not([open])'); d; d = d.parentElement && d.parentElement.closest('details:not([open])')) d.open = true;
    bad.scrollIntoView({block: 'center'}); bad.focus({preventScroll: true}); check(bad);
  }, true);
})();
