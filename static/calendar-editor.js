/* Редактор календаря мира (templates/calendar_edit.html, сервер — turntables/calendars.py).
   Строки месяцев, сезонов, дней недели и эпох: добавить, убрать, переставить (тянуть за ручку или стрелками на ручке),
   шаги чисел (удержание — быстрее, Shift — по 10), цвет сезона из палитры, сезон месяца — цветной точкой.
   Живьём: кольцо года, пример даты, сезоны по дням, лента эпох с кампаниями и предупреждение, если их даты лягут иначе.
   Форма уходит обычным POST; несохранённые правки — напоминание при уходе со страницы. */
(function () {
  'use strict';
  var form = document.querySelector('[data-ce]');
  if (!form) return;
  var DAY = 1440, SVGNS = 'http://www.w3.org/2000/svg';
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  var PALETTE = window.CE_PALETTE || {};
  var MIN = {month: 1, season: 0, weekday: 1, era: 1}, MAX = {month: 30, season: 12, weekday: 14, era: 12};
  var lists = {};
  form.querySelectorAll('[data-ce-list]').forEach(function (l) { lists[l.dataset.ceList] = l; });
  var ring = form.querySelector('[data-ce-ring]'), tip = form.querySelector('[data-ce-ring-tip]');
  var live = document.createElement('span');
  live.className = 'sr-only'; live.setAttribute('aria-live', 'polite');
  live.style.cssText = 'position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap';
  form.appendChild(live);

  // ---------------------------------------------------------------- чтение формы
  function rows(kind) {
    return Array.prototype.filter.call(lists[kind].children, function (r) { return r.hasAttribute('data-ce-row') && !r.classList.contains('is-out'); });
  }
  function val(row, sel) { var el = row.querySelector(sel); return el ? el.value : ''; }
  function int(v, lo, hi, d) { v = parseInt(v, 10); return isNaN(v) ? d : Math.max(lo, Math.min(hi, v)); }
  function plural(n, a, b, c) {
    n = Math.abs(n) % 100; var k = n % 10;
    if (n > 10 && n < 20) return c;
    return k === 1 ? a : (k > 1 && k < 5 ? b : c);
  }
  function gen(name) {
    var low = name.slice(-1).toLowerCase();
    if (!low) return '';
    if ('бвгджзклмнпрстфхцчшщ'.indexOf(low) >= 0) return name + 'а';
    if (low === 'ь' || low === 'й') return name.slice(0, -1) + 'я';
    if (low === 'а') return name.slice(0, -1) + 'ы';
    if (low === 'я') return name.slice(0, -1) + 'и';
    return name;
  }
  function state() {
    var eraRows = rows('era');
    return {
      seasons: rows('season').map(function (r) { return {key: val(r, '[data-ce-skey]'), name: val(r, '[data-ce-sname]').trim(), color: val(r, '[data-ce-color]')}; }),
      months: rows('month').map(function (r) {
        var name = val(r, '[data-ce-mname]').trim();
        return {name: name, days: int(val(r, '[data-ce-num-in]'), 1, 100, 1), season: val(r, '[data-ce-season]'), gen: val(r, '[data-ce-gen]').trim() || gen(name)};
      }),
      weekdays: rows('weekday').map(function (r) { return val(r, '[data-ce-wd]').trim(); }),
      eras: eraRows.map(function (r, i) {
        return {name: val(r, '[data-ce-ename]').trim(), short: val(r, '[data-ce-eshort]').trim(),
                years: i === eraRows.length - 1 ? 0 : int(val(r, '[data-ce-years] input'), 1, 99999, 1)};
      })
    };
  }
  function total(st) { return st.months.reduce(function (s, m) { return s + m.days; }, 0); }
  function seasonOf(st, key) { for (var i = 0; i < st.seasons.length; i++) if (st.seasons[i].key === key) return st.seasons[i]; return null; }
  function eraOf(st, year) {
    var start = 1;
    for (var i = 0; i < st.eras.length; i++) {
      if (i === st.eras.length - 1 || year < start + st.eras[i].years) return {i: i, y: year - start + 1, start: start};
      start += st.eras[i].years;
    }
    return {i: 0, y: year, start: 1};
  }
  function eraStart(st, i) { var s = 1; for (var k = 0; k < i; k++) s += st.eras[k].years; return s; }
  /* минуты от начала первой эпохи → дата словами (как wcal.date_text) */
  function split(t, st) {
    var yd = total(st); if (!yd) return null;
    var absday = Math.floor(t / DAY), year0 = Math.floor(absday / yd), d = absday - year0 * yd, mi = 0;
    while (mi < st.months.length - 1 && d >= st.months[mi].days) { d -= st.months[mi].days; mi++; }
    var m = st.months[mi], e = eraOf(st, year0 + 1), era = st.eras[e.i] || {short: '', name: ''};
    var week = Math.max(1, st.weekdays.length), wd = absday % week, min = t % DAY;
    return {day: (m.gen ? d + 1 + ' ' + m.gen : d + 1 + '') + ' ' + e.y + (era.short ? ' ' + era.short : ''),
            weekday: st.weekdays[wd] || (wd + 1) + '-й', era: era.name, year: year0 + 1, month: m,
            time: ('0' + Math.floor(min / 60)).slice(-2) + ':' + ('0' + min % 60).slice(-2)};
  }

  // ---------------------------------------------------------------- кольцо года
  var hot = -1;
  function arc(r, a0, a1) {
    var rad = Math.PI / 180, x0 = 50 + r * Math.cos(a0 * rad), y0 = 50 + r * Math.sin(a0 * rad), x1 = 50 + r * Math.cos(a1 * rad), y1 = 50 + r * Math.sin(a1 * rad);
    return 'M' + x0.toFixed(2) + ' ' + y0.toFixed(2) + ' A' + r + ' ' + r + ' 0 ' + (a1 - a0 > 180 ? 1 : 0) + ' 1 ' + x1.toFixed(2) + ' ' + y1.toFixed(2);
  }
  function drawRing(st) {
    var yd = total(st) || 1, a = -90, n = st.months.length;
    while (ring.firstChild) ring.removeChild(ring.firstChild);
    st.months.forEach(function (m, i) {
      var sweep = 360 * m.days / yd, g = n > 1 ? Math.min(1.2, sweep / 3) : 0;
      var p = document.createElementNS(SVGNS, 'path'), s = seasonOf(st, m.season);
      p.setAttribute('d', n > 1 ? arc(42, a + g / 2, a + sweep - g / 2) : 'M50 8 A42 42 0 1 1 49.99 8');
      p.setAttribute('class', 'sc-' + (s ? s.color : 'none') + (i === hot ? ' hot' : ''));
      p.dataset.i = i;
      ring.appendChild(p);
      a += sweep;
    });
    ring.classList.toggle('has-hot', hot >= 0);
  }
  function setHot(i, fromRing) {
    hot = i;
    var st = state();
    rows('month').forEach(function (r, k) { r.classList.toggle('is-hot', k === i); });
    ring.querySelectorAll('path').forEach(function (p, k) { p.classList.toggle('hot', k === i); });
    ring.classList.toggle('has-hot', i >= 0);
    var m = st.months[i];
    if (fromRing && m) {
      var s = seasonOf(st, m.season);
      tip.textContent = (m.name || 'Без названия') + ' (' + m.days + ' ' + plural(m.days, 'день', 'дня', 'дней') + ')' + (s ? ' · ' + s.name : '');
      tip.className = 'ce-ring-tip sc-' + (s ? s.color : 'none');
      tip.hidden = false;
    } else tip.hidden = true;
  }
  ring.addEventListener('pointerover', function (e) { var p = e.target.closest('path'); if (p) setHot(+p.dataset.i, true); });
  ring.addEventListener('pointerleave', function () { setHot(-1); });
  ring.addEventListener('click', function (e) {
    var p = e.target.closest('path'), r = p && rows('month')[+p.dataset.i];
    if (!r) return;
    r.scrollIntoView({block: 'center', behavior: reduce.matches ? 'auto' : 'smooth'});
    r.querySelector('[data-ce-mname]').focus({preventScroll: true});
  });
  lists.month.addEventListener('pointerover', function (e) { var r = e.target.closest('[data-ce-row]'); if (r && !dragging) setHot(rows('month').indexOf(r)); });
  lists.month.addEventListener('pointerleave', function () { if (!dragging) setHot(-1); });
  lists.month.addEventListener('focusin', function (e) { var r = e.target.closest('[data-ce-row]'); if (r) setHot(rows('month').indexOf(r)); });

  // ---------------------------------------------------------------- сезоны: точки у месяцев и палитра
  var seasonSig = '';
  function dotsHtml(st, sel) {
    var has = !!seasonOf(st, sel), h = '';
    st.seasons.forEach(function (s) {
      var label = s.name || 'без названия';
      h += '<button type="button" class="ce-dot sc-' + s.color + '" data-key="' + s.key + '" aria-pressed="' + (s.key === sel) + '" aria-label="Сезон: ' + esc(label) + '" title="' + esc(label) + '"></button>';
    });
    h += '<button type="button" class="ce-dot ce-dot-none" data-key="" aria-pressed="' + !has + '" aria-label="Без сезона" title="Без сезона"></button>';
    return h + '<span class="ce-dots-name" data-ce-sname-out>' + esc(has ? seasonOf(st, sel).name || 'без названия' : 'без сезона') + '</span>';
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function syncSeasons(st) {
    var sig = JSON.stringify(st.seasons);
    rows('month').forEach(function (r) {
      var inp = r.querySelector('[data-ce-season]'), s = seasonOf(st, inp.value);
      if (!s) inp.value = '';
      if (sig !== seasonSig) r.querySelector('[data-ce-dots]').innerHTML = dotsHtml(st, inp.value);
      setClass(r, s ? s.color : 'none');
    });
    seasonSig = sig;
  }
  function setClass(el, color) {
    el.className = el.className.replace(/\bsc-[a-z]+\b/g, '').trim() + ' sc-' + color;
  }
  form.addEventListener('click', function (e) {
    var dot = e.target.closest('[data-ce-dots] .ce-dot');
    if (dot) {
      var r = dot.closest('[data-ce-row]');
      r.querySelector('[data-ce-season]').value = dot.dataset.key;
      r.querySelectorAll('.ce-dot').forEach(function (d) { d.setAttribute('aria-pressed', d === dot ? 'true' : 'false'); });
      var st = state(), s = seasonOf(st, dot.dataset.key);
      r.querySelector('[data-ce-sname-out]').textContent = s ? s.name || 'без названия' : 'без сезона';
      setClass(r, s ? s.color : 'none');
      update();
      return;
    }
    var col = e.target.closest('.ce-palette .ce-dot');
    if (col) {
      var row = col.closest('[data-ce-row]');
      row.querySelector('[data-ce-color]').value = col.dataset.color;
      row.querySelectorAll('.ce-palette .ce-dot').forEach(function (d) { d.setAttribute('aria-pressed', d === col ? 'true' : 'false'); });
      setClass(row, col.dataset.color);
      var det = col.closest('details'); det.open = false; det.querySelector('summary').focus();
      update();
      return;
    }
    // палитра закрывается кликом мимо
    form.querySelectorAll('[data-ce-swatch][open]').forEach(function (d) { if (!d.contains(e.target)) d.open = false; });
  });
  form.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      var d = e.target.closest && e.target.closest('[data-ce-swatch][open]');
      if (d) { e.preventDefault(); d.open = false; d.querySelector('summary').focus(); }
    }
  });
  form.addEventListener('toggle', function (e) {
    var d = e.target;
    if (d.matches && d.matches('[data-ce-swatch]') && d.open) {
      form.querySelectorAll('[data-ce-swatch][open]').forEach(function (o) { if (o !== d) o.open = false; });
      var on = d.querySelector('.ce-palette [aria-pressed="true"]') || d.querySelector('.ce-palette .ce-dot');
      if (on) on.focus();
    }
  }, true);

  // ---------------------------------------------------------------- добавить и убрать
  function newKey() { return 's' + Date.now().toString(36) + Math.random().toString(36).slice(2, 5); }
  function add(kind) {
    if (rows(kind).length >= MAX[kind]) return;
    var tpl = document.getElementById('ce-tpl-' + kind).content.firstElementChild.cloneNode(true), st = state();
    if (kind === 'season') {
      var used = st.seasons.map(function (s) { return s.color; }), keys = Object.keys(PALETTE);
      var color = keys.filter(function (k) { return used.indexOf(k) < 0; })[0] || keys[0];
      tpl.querySelector('[data-ce-skey]').value = newKey();
      tpl.querySelector('[data-ce-color]').value = color;
      tpl.querySelectorAll('.ce-palette .ce-dot').forEach(function (d) { d.setAttribute('aria-pressed', d.dataset.color === color ? 'true' : 'false'); });
      setClass(tpl, color);
    }
    if (kind === 'month') {
      var last = st.months[st.months.length - 1];
      if (last) {
        tpl.querySelector('[data-ce-num-in]').value = last.days;
        tpl.querySelector('[data-ce-season]').value = last.season;
      }
      tpl.querySelector('[data-ce-dots]').innerHTML = dotsHtml(st, last ? last.season : '');
    }
    if (kind === 'era') {
      // прежняя последняя эпоха получает длину: по умолчанию — до самого позднего года кампаний в ней (их даты не сдвинутся)
      var prev = rows('era').pop(), y = 0, ps = eraStart(st, st.eras.length - 1);
      camps().forEach(function (c) { var s = split(c.t, st); if (s && s.year >= ps) y = Math.max(y, s.year - ps + 1); });
      if (prev) prev.querySelector('[data-ce-years] input').value = y || 1000;
    }
    var anchor = kind === 'weekday' ? lists.weekday.querySelector('.ce-wd-add') : null;
    lists[kind].insertBefore(tpl, anchor);
    if (!reduce.matches) { tpl.classList.add('is-in'); tpl.addEventListener('animationend', function () { tpl.classList.remove('is-in'); }, {once: true}); }
    update();
    var first = tpl.querySelector('input:not([type=hidden])');
    if (first) first.focus();
  }
  function remove(row) {
    var kind = row.parentNode.dataset.ceList;
    if (rows(kind).length <= MIN[kind]) return;
    var next = row.nextElementSibling, prev = row.previousElementSibling;
    function gone() {
      row.remove(); update();
      var f = (next && next.hasAttribute('data-ce-row') ? next : prev) || form.querySelector('[data-ce-add="' + kind + '"]');
      f = f && (f.querySelector('[data-ce-del]') || f);
      if (f) f.focus();
    }
    if (reduce.matches) { gone(); return; }
    row.classList.add('is-out');
    update();
    row.addEventListener('animationend', gone, {once: true});
  }
  form.addEventListener('click', function (e) {
    var a = e.target.closest('[data-ce-add]'); if (a) { add(a.dataset.ceAdd); return; }
    var d = e.target.closest('[data-ce-del]'); if (d) remove(d.closest('[data-ce-row]'));
  });

  // ---------------------------------------------------------------- шаги чисел: − 30 +
  var hold = null;
  function step(btn, big) {
    var inp = btn.closest('[data-ce-step]').querySelector('input');
    var v = int(inp.value, +inp.min, +inp.max, +inp.min) + (btn.hasAttribute('data-ce-inc') ? 1 : -1) * (big ? 10 : 1);
    inp.value = Math.max(+inp.min, Math.min(+inp.max, v));
    update();
  }
  form.addEventListener('pointerdown', function (e) {
    var b = e.target.closest('[data-ce-inc], [data-ce-dec]'); if (!b || e.button) return;
    e.preventDefault(); step(b, e.shiftKey);
    var big = e.shiftKey;
    hold = setTimeout(function rep() { step(b, big); hold = setTimeout(rep, 70); }, 420);
  });
  ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (t) { form.addEventListener(t, function () { clearTimeout(hold); }, true); });
  form.addEventListener('keydown', function (e) {
    var b = e.target.closest && e.target.closest('[data-ce-inc], [data-ce-dec]');
    if (b && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); step(b, e.shiftKey); }
  });

  // ---------------------------------------------------------------- перестановка: тянуть за ручку, стрелки на ручке
  var dragging = null;
  function flip(items, change) {
    var before = items.map(function (el) { return el.getBoundingClientRect(); });
    change();
    if (reduce.matches) return;
    items.forEach(function (el, i) {
      var r = el.getBoundingClientRect(), dx = before[i].left - r.left, dy = before[i].top - r.top;
      if (!dx && !dy) return;
      el.style.transition = 'none'; el.style.transform = 'translate(' + dx + 'px,' + dy + 'px)';
      el.getBoundingClientRect();
      el.style.transition = ''; el.style.transform = '';
    });
  }
  function moveTo(row, before) {
    var list = row.parentNode, kind = list.dataset.ceList;
    var anchor = before || (kind === 'weekday' ? list.querySelector('.ce-wd-add') : null);
    if (anchor === row || row.nextElementSibling === anchor) return false;
    var sibs = rows(kind).filter(function (r) { return r !== row; });
    flip(sibs, function () { list.insertBefore(row, anchor); });
    return true;
  }
  form.addEventListener('pointerdown', function (e) {
    var g = e.target.closest('[data-ce-grip]'); if (!g || e.button || dragging) return;
    var row = g.closest('[data-ce-row]'), list = row.parentNode, kind = list.dataset.ceList, flat = kind === 'weekday', id = e.pointerId;
    e.preventDefault();
    try { g.setPointerCapture(id); } catch (er) { /* ничего */ }
    var ox = e.clientX, oy = e.clientY;
    dragging = row; row.classList.add('is-drag'); list.classList.add('is-sorting');
    function onMove(ev) {
      if (ev.pointerId !== id) return;
      if (ev.pointerType === 'mouse' && !(ev.buttons & 1)) { onUp(); return; }   // кнопку отпустили за окном — строка не тянется дальше
      var px = ev.clientX, py = ev.clientY, sibs = rows(kind).filter(function (r) { return r !== row; }), before = null;
      for (var i = 0; i < sibs.length; i++) {
        var r = sibs[i].getBoundingClientRect();
        if (flat ? (py < r.top || (py < r.bottom && px < r.left + r.width / 2)) : py < r.top + r.height / 2) { before = sibs[i]; break; }
      }
      row.style.transform = '';
      var r0 = row.getBoundingClientRect();
      if (moveTo(row, before)) { var r1 = row.getBoundingClientRect(); ox += r1.left - r0.left; oy += r1.top - r0.top; }
      row.style.transform = 'translate(' + (flat ? px - ox : 0) + 'px,' + (py - oy) + 'px)';
      if (py < 70) window.scrollBy(0, -12); else if (py > window.innerHeight - 90) window.scrollBy(0, 12);
    }
    function onUp(ev) {
      if (ev && ev.pointerId !== undefined && ev.pointerId !== id) return;
      document.removeEventListener('pointermove', onMove); document.removeEventListener('pointerup', onUp);
      document.removeEventListener('pointercancel', onUp); window.removeEventListener('blur', onUp);
      row.style.transform = '';
      row.classList.remove('is-drag'); list.classList.remove('is-sorting');
      dragging = null;
      update();
    }
    // Строка переезжает в списке (insertBefore), и браузер при этом отпускает захват указателя: дальше события идут
    // тому, что под курсором. Слушая только ручку, отпускание мимо неё терялось — строка оставалась сдвинутой
    // и прыгала за мышью. Поэтому движение и отпускание ловим на всём документе.
    document.addEventListener('pointermove', onMove); document.addEventListener('pointerup', onUp);
    document.addEventListener('pointercancel', onUp); window.addEventListener('blur', onUp);
  });
  form.addEventListener('keydown', function (e) {
    var g = e.target.closest && e.target.closest('[data-ce-grip]'); if (!g) return;
    var back = e.key === 'ArrowUp' || e.key === 'ArrowLeft', fwd = e.key === 'ArrowDown' || e.key === 'ArrowRight';
    if (!back && !fwd) return;
    e.preventDefault();
    var row = g.closest('[data-ce-row]'), kind = row.parentNode.dataset.ceList, all = rows(kind), i = all.indexOf(row);
    if (back && i > 0) moveTo(row, all[i - 1]);
    else if (fwd && i < all.length - 1) moveTo(row, all[i + 2] || null);
    else return;
    g.focus();
    update();
    var n = rows(kind).indexOf(row) + 1, name = (row.querySelector('input:not([type=hidden])') || {}).value || '';
    live.textContent = (name ? name + ': ' : '') + n + '-е место из ' + all.length;
  });

  // ---------------------------------------------------------------- всё, что видно справа
  function camps() {
    return Array.prototype.map.call(form.querySelectorAll('[data-ce-camp]'), function (c) {
      return {el: c, on: c.checked, t: c.dataset.t === '' ? null : +c.dataset.t, name: c.dataset.name, was: c.dataset.day};
    }).filter(function (c) { return c.on && c.t !== null; });
  }
  function q(sel) { return form.querySelector(sel); }
  function update() {
    var st = state(), yd = total(st), n = st.months.length, wk = st.weekdays.length;
    syncSeasons(st);
    // номера, подсказки, кнопки
    rows('month').forEach(function (r, i) {
      r.querySelector('[data-ce-idx]').textContent = i + 1;
      var g = r.querySelector('[data-ce-gen]'); g.placeholder = gen(st.months[i].name) || '…';
    });
    rows('era').forEach(function (r, i, all) {
      r.querySelector('[data-ce-idx]').textContent = i + 1;
      var last = i === all.length - 1;
      r.querySelector('[data-ce-years]').hidden = last;
      r.querySelector('[data-ce-now]').hidden = !last;
    });
    rows('weekday').forEach(function (r, i) { var inp = r.querySelector('input'); inp.placeholder = (i + 1) + '-й'; inp.setAttribute('aria-label', 'День недели ' + (i + 1)); });
    Object.keys(lists).forEach(function (k) {
      var all = rows(k);
      all.forEach(function (r) { var d = r.querySelector('[data-ce-del]'); if (d) d.disabled = all.length <= MIN[k]; });
      var a = form.querySelector('[data-ce-add="' + k + '"]'); if (a) a.disabled = all.length >= MAX[k];
    });
    var empty = form.querySelector('[data-ce-empty="season"]'); if (empty) empty.hidden = st.seasons.length > 0;
    form.querySelectorAll('[data-ce-step]').forEach(function (s) {
      var inp = s.querySelector('input'), v = int(inp.value, +inp.min, +inp.max, +inp.min);
      s.querySelector('[data-ce-dec]').disabled = v <= +inp.min;
      s.querySelector('[data-ce-inc]').disabled = v >= +inp.max;
      var u = s.querySelector('[data-ce-unit]');
      if (u && u.dataset.ceUnit === 'лет') u.textContent = plural(v, 'год', 'года', 'лет');
    });
    // счётчики
    q('[data-ce-mcount]').textContent = n + ' ' + plural(n, 'месяц', 'месяца', 'месяцев') + ' | ' + yd + ' ' + plural(yd, 'день', 'дня', 'дней');
    q('[data-ce-scount]').textContent = st.seasons.length ? st.seasons.length + ' ' + plural(st.seasons.length, 'сезон', 'сезона', 'сезонов') : '';
    q('[data-ce-wcount]').textContent = wk + ' ' + plural(wk, 'день', 'дня', 'дней');
    q('[data-ce-ecount]').textContent = st.eras.length + ' ' + plural(st.eras.length, 'эпоха', 'эпохи', 'эпох');
    q('[data-ce-summary]').textContent = n + ' ' + plural(n, 'месяц', 'месяца', 'месяцев') + ' | ' + yd + ' ' + plural(yd, 'день', 'дня', 'дней') +
      ' в году | неделя ' + wk + ' ' + plural(wk, 'день', 'дня', 'дней');
    q('[data-ce-total]').textContent = yd;
    q('[data-ce-total-w]').textContent = plural(yd, 'день', 'дня', 'дней') + ' в году';
    drawRing(st);
    // сезоны: дни и легенда
    var sd = {}, none = 0;
    st.months.forEach(function (m) { if (seasonOf(st, m.season)) sd[m.season] = (sd[m.season] || 0) + m.days; else none += m.days; });
    rows('season').forEach(function (r, i) {
      var k = st.seasons[i].key, d = sd[k] || 0, mm = st.months.filter(function (m) { return m.season === k; }).length;
      r.querySelector('[data-ce-sdays]').textContent = d + ' ' + plural(d, 'день', 'дня', 'дней') + (mm ? ' · ' + mm + ' ' + plural(mm, 'месяц', 'месяца', 'месяцев') : '');
    });
    var lg = q('[data-ce-legend]'), lh = '';
    st.seasons.forEach(function (s) {
      var d = sd[s.key] || 0;
      lh += '<li class="sc-' + s.color + '"><i></i><em>' + esc(s.name || 'без названия') + '</em><span>' + d + ' ' + plural(d, 'день', 'дня', 'дней') + '</span></li>';
    });
    if (none && st.seasons.length) lh += '<li class="sc-none"><i></i><em>без сезона</em><span>' + none + ' ' + plural(none, 'день', 'дня', 'дней') + '</span></li>';
    lg.innerHTML = lh;
    // пример даты: «сегодня» первой отмеченной кампании или середина года
    var cs = camps(), sample = q('[data-ce-sample]');
    if (cs.length) {
      var s0 = split(cs[0].t, st);
      sample.innerHTML = 'Сегодня в «' + esc(cs[0].name) + '»<b>' + esc(s0.day) + '</b>' + esc(s0.weekday + ', ' + s0.time);
    } else if (yd) {
      var mi = Math.min(n - 1, Math.floor(n / 3)), doy = st.months.slice(0, mi).reduce(function (s, m) { return s + m.days; }, 0) + Math.min(14, st.months[mi].days) - 1;
      var s1 = split(((eraStart(st, st.eras.length - 1) + 99) - 1) * yd * DAY + doy * DAY + 19 * 60 + 30, st);
      sample.innerHTML = 'Так выглядит дата<b>' + esc(s1.day) + '</b>' + esc(s1.weekday);
    }
    // даты кампаний: где лягут иначе
    var warn = q('[data-ce-warn]'), wl = [];
    form.querySelectorAll('[data-ce-camp]').forEach(function (c) {
      var out = c.closest('label').querySelector('[data-ce-cdate]');
      if (c.dataset.t === '') return;
      if (!c.checked) { if (!c.disabled) out.textContent = c.dataset.day ? 'уйдёт на основной календарь' : 'по другому календарю'; return; }
      var s = split(+c.dataset.t, st);
      out.textContent = s.day + ', ' + s.time;
      if (!c.dataset.day) wl.push('«' + esc(c.dataset.name) + '» перейдёт сюда: станет <b>' + esc(s.day) + '</b>');
      else if (c.dataset.day !== s.day) wl.push('«' + esc(c.dataset.name) + '»: ' + esc(c.dataset.day) + ' → <b>' + esc(s.day) + '</b>');
    });
    warn.hidden = !wl.length;
    warn.innerHTML = wl.length ? '<b>Даты кампаний лягут иначе</b><ul><li>' + wl.join('</li><li>') + '</li></ul>' : '';
    drawEras(st, cs);
    dirty();
  }

  // лента эпох: длина — по годам, последняя открыта вправо; флажки — где сейчас кампании
  function drawEras(st, cs) {
    var line = q('[data-ce-eraline]'); if (!line) return;
    var yd = total(st) || 1, known = 0, lastStart = eraStart(st, st.eras.length - 1);
    st.eras.forEach(function (e, i) { if (i < st.eras.length - 1) known += e.years; });
    var pins = cs.map(function (c) { return {name: c.name, year: Math.floor(Math.floor(c.t / DAY) / yd) + 1}; });
    var reach = pins.reduce(function (m, p) { return Math.max(m, p.year - lastStart + 1); }, 0);
    var open = Math.max(reach * 1.3, known * .3, 60), span = known + open, h = '';
    st.eras.forEach(function (e, i) {
      var last = i === st.eras.length - 1, len = last ? open : e.years, label = e.short || e.name || '—';
      h += '<span class="ce-eraseg' + (last ? ' is-open' : '') + '" style="flex-grow:' + len + ';--k:' + i % 4 + '" title="' + esc((e.name || label) + (last ? ' — идёт сейчас' : ' — ' + e.years + ' ' + plural(e.years, 'год', 'года', 'лет'))) + '"><span>' + esc(label) + '</span></span>';
    });
    pins.forEach(function (p) {
      var x = Math.max(2, Math.min(98, (p.year - .5) / span * 100));
      h += '<span class="ce-erapin" style="left:' + x.toFixed(2) + '%"><span>' + esc(p.name) + '</span></span>';
    });
    line.innerHTML = h;
  }

  // ---------------------------------------------------------------- несохранённые правки
  var start = null, sent = false;
  function snap() { return new URLSearchParams(new FormData(form)).toString(); }
  function dirty() {
    if (start === null) return;
    var d = snap() !== start;
    q('[data-ce-dirty]').hidden = !d;
    form.classList.toggle('is-dirty', d);
  }
  /* подпись эпохи в дате по названию: «Эпоха Пепла» → «Э.П.» (не длиннее поля) */
  function initials(name) {
    var s = '';
    name.split(/[\s\-–—]+/).forEach(function (w) {
      var c = (w.match(/[0-9A-Za-zА-Яа-яЁё]/) || [''])[0].toUpperCase();
      if (c && (s + c + '.').length <= 12) s += c + '.';
    });
    return s;
  }
  // подпись идёт за названием, пока её не вписали вручную (стёртую до пустой — тоже не трогаем)
  rows('era').forEach(function (r) { r.dataset.ceAuto = initials(val(r, '[data-ce-ename]').trim()); });
  form.addEventListener('input', function (e) {
    var t = e.target;
    if (t.matches('[data-ce-sname]')) seasonSig = '';          // название сезона — в подсказках точек
    if (t.matches('[data-ce-ename]')) {
      var row = t.closest('[data-ce-row]'), sh = row.querySelector('[data-ce-eshort]'), auto = initials(t.value.trim());
      if (sh.value.trim() === (row.dataset.ceAuto || '')) sh.value = auto;
      row.dataset.ceAuto = auto;
    }
    update();
  });
  form.addEventListener('change', function (e) { if (e.target.matches('[data-ce-num-in]')) { var i = e.target; i.value = int(i.value, +i.min, +i.max, +i.min); } update(); });
  form.addEventListener('submit', function () { sent = true; });
  window.addEventListener('beforeunload', function (e) {
    if (!sent && start !== null && snap() !== start) { e.preventDefault(); e.returnValue = ''; }
  });
  var revert = q('[data-ce-revert]');
  if (revert) revert.addEventListener('click', function () { start = snap(); });

  update();
  // форма, вернувшаяся с ошибками, уже несёт правки: напоминание — от того, что было до них
  start = document.querySelector('.ce-errors') ? '' : snap();
  dirty();
})();
