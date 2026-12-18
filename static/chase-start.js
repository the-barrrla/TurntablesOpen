/* «Начать погоню»: существа ищутся в бестиарии тем же списком подсказок, что и везде (static/suggest.js).
   Выбрали — существо встаёт строкой ниже (сколько, сторона, ✕); то же существо ещё раз — «Сколько» +1.
   Enter на своём названии (нет в бестиарии) — тоже строка. Сколько существ — столько строк, без пустых полей. */
(function () {
  'use strict';
  function add(wrap, o) {
    var list = wrap.querySelector('[data-chase-list]'), name = String(o.v || '').trim().slice(0, 60);
    if (!name) return;
    var same = [].filter.call(list.querySelectorAll('.chase-foe-row'), function (r) {
      return r.querySelector('[name=foe_name]').value.toLowerCase() === name.toLowerCase();
    })[0];
    if (same) {
      var n = same.querySelector('[name=foe_count]'); n.value = Math.min(10, (+n.value || 1) + 1);
      same.classList.remove('cf-bump'); void same.offsetWidth; same.classList.add('cf-bump');
      return;
    }
    var row = wrap.querySelector('template[data-chase-row]').content.firstElementChild.cloneNode(true);
    row.querySelector('.cf-name').textContent = name;
    row.querySelector('.cf-note').textContent = o.ref ? (o.note || '') : 'нет в бестиарии, скорость 30 фт.';
    row.querySelector('[name=foe_name]').value = name;
    row.querySelector('[name=foe_ref]').value = o.ref || '';
    list.appendChild(row);
  }
  document.addEventListener('suggest-pick', function (e) {
    var inp = e.target.closest && e.target.closest('[data-chase-find]');
    if (!inp) return;
    add(inp.closest('[data-chase-foes]'), e.detail || {});
    inp.value = '';
  });
  // своё название: Enter, когда подсказок нет (если подсказки есть, Enter берёт первую — suggest.js)
  document.addEventListener('keydown', function (e) {
    var inp = e.target.closest && e.target.closest('[data-chase-find]');
    if (!inp || e.key !== 'Enter' || e.defaultPrevented) return;
    e.preventDefault();
    if (inp.value.trim()) { add(inp.closest('[data-chase-foes]'), {v: inp.value}); inp.value = ''; }
  });
  // вписали и сразу «Начать погоню» — вписанное не теряется
  document.addEventListener('submit', function (e) {
    var inp = e.target.querySelector && e.target.querySelector('[data-chase-find]');
    if (inp && inp.value.trim()) { add(inp.closest('[data-chase-foes]'), {v: inp.value}); inp.value = ''; }
  }, true);
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-chase-del]');
    if (b) b.closest('.chase-foe-row').remove();
  });
})();
