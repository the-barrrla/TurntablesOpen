/* Длинные формы (data-unsaved): счётчик несохранённых изменений и предупреждение при уходе со страницы.
   data-unsaved="селектор кнопки сохранения" — её нажимает кнопка «Сохранить» в плашке.
   Плашка стоит у кнопки сохранения формы, а не поверх шапки; если кнопка ушла за край
   экрана — плашка с кнопкой «Сохранить» ждёт внизу, над нижней панелью телефона (static/layers.css). */
(function () {
  'use strict';
  var forms = Array.prototype.slice.call(document.querySelectorAll('form[data-unsaved]'));
  if (!forms.length) return;
  var submitting = false;

  // слепок полей: ключ — имя (или id) и номер среди одноимённых, значение — то, что уйдёт на сервер
  function snapshot(f) {
    var out = {}, seen = {}, json = f.querySelector('[data-unsaved-json]');
    Array.prototype.forEach.call(f.elements, function (el) {
      if (!el.name && !el.id || el.hasAttribute('data-unsaved-skip')) return;     // поиск и фильтры списка — не настройка
      if (json && el !== json && (el.hasAttribute('data-bind') || !el.name)) return;   // уже учтено в состоянии конструктора
      if (el.name === 'csrf_token' || /^(button|submit|reset|fieldset)$/.test(el.type) || el.tagName === 'BUTTON') return;
      var base = el.name || '#' + el.id, n = seen[base] = (seen[base] || 0) + 1, key = base + '|' + n, v;
      if (el.type === 'checkbox' || el.type === 'radio') v = el.checked ? '1' : '';
      else if (el.type === 'file') v = el.files && el.files.length ? 'file:' + el.files.length : '';
      else if (el.tagName === 'SELECT' && el.multiple) v = Array.prototype.filter.call(el.options, function (o) { return o.selected; }).map(function (o) { return o.value; }).join(',');
      else v = el.value;
      if (el.hasAttribute('data-unsaved-json')) {     // состояние конструктора: каждое поле — отдельно
        try { var o = JSON.parse(v || '{}'); Object.keys(o).forEach(function (k) { out[key + '.' + k] = JSON.stringify(o[k]); }); return; } catch (e) { /* как строка */ }
      }
      out[key] = v;
    });
    return out;
  }
  function changed(a, b) {
    var n = 0, keys = {};
    Object.keys(a).concat(Object.keys(b)).forEach(function (k) { keys[k] = 1; });
    Object.keys(keys).forEach(function (k) { if ((a[k] || '') !== (b[k] || '')) n++; });
    return n;
  }
  function plural(n) {
    var d = n % 10, h = n % 100;
    return d === 1 && h !== 11 ? 'поле' : d >= 2 && d <= 4 && (h < 12 || h > 14) ? 'поля' : 'полей';
  }

  var pill = document.createElement('div');
  pill.className = 'unsaved-pill'; pill.hidden = true; pill.setAttribute('role', 'status');
  pill.innerHTML = '<span class="up-dot"></span><span class="up-text"></span><button type="button" class="btn btn-small up-save">Сохранить</button>';
  document.body.appendChild(pill);
  var dirty = 0, active = null;

  forms.forEach(function (f) {
    f._base = snapshot(f);
    f.addEventListener('submit', function () { submitting = true; setTimeout(function () { submitting = false; }, 4000); });
  });
  function check() {
    dirty = 0; active = null;
    forms.forEach(function (f) {
      if (!document.body.contains(f)) return;
      // форма с автосохранением черновика (data-autosave): всё уже лежит на сайте, тревожим, только если сохранить не удалось
      if (f.hasAttribute('data-autosave') && f.dataset.draftFail !== '1') return;
      var n = changed(f._base, snapshot(f));
      if (n) { dirty += n; active = active || f; }
    });
    pill.hidden = !dirty;
    if (dirty) { pill.querySelector('.up-text').textContent = 'Не сохранено: ' + dirty + ' ' + plural(dirty); place(); }
  }
  // кнопка сохранения формы: из data-unsaved, из панели действий формы или первая отправляющая
  var GENERIC = 'button:not([type=button]):not([value=preview]):not([formnovalidate])';
  function saveButton(f) {
    var sel = f.dataset.unsaved, b = sel ? f.querySelector(sel) : null;
    var bar = f.querySelector('.charwin-actions, .cs-actions, .prep-actions');
    return b || (bar && bar.querySelector(GENERIC)) || f.querySelector(GENERIC);
  }
  function place() {
    if (!dirty || !active) return;
    var b = saveButton(active), seen = false;
    if (b && b.getClientRects().length) {
      var r = b.getBoundingClientRect();
      seen = r.bottom > 0 && r.top < window.innerHeight;
    }
    if (seen) {
      if (pill.nextElementSibling !== b) b.parentNode.insertBefore(pill, b);
      pill.classList.add('docked'); pill.classList.remove('float');
    } else {
      if (pill.parentNode !== document.body) document.body.appendChild(pill);
      pill.classList.add('float'); pill.classList.remove('docked');
    }
  }
  var placing = 0;
  window.addEventListener('scroll', function () { if (dirty && !placing) placing = requestAnimationFrame(function () { placing = 0; place(); }); }, {passive: true});
  window.addEventListener('resize', function () { if (dirty) place(); });
  ['input', 'change', 'click', 'keyup'].forEach(function (ev) { document.addEventListener(ev, function () { setTimeout(check, 30); }, true); });
  setInterval(function () { if (!document.hidden) check(); }, 1000);   // поля, которые меняет сам скрипт страницы

  pill.querySelector('.up-save').addEventListener('click', function () {
    if (!active) return;
    var b = saveButton(active);
    if (active.requestSubmit) active.requestSubmit(b || undefined); else active.submit();
  });
  window.addEventListener('beforeunload', function (e) {
    if (!submitting && dirty) { e.preventDefault(); e.returnValue = ''; }
  });
})();
