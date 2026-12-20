/* Путешествие по карте мира: в окне «Отряд сюда» — расчёт перехода от места, где отряд сейчас:
   мили, способ перемещения (пешком: темп, труднопроходимая местность, высокогорье; транспорт: своя скорость в милях в час),
   часов пути в день → дни пути, прибытие по календарю и подсказки правил. Способ, темп, скорость и часы в день сайт
   запоминает для каждой карты (localStorage). Отметка «Перевести время мира» отправляет расчёт вместе с шагом пути.
   Сервер: turntables/travel.py (/map/<id>/travel). Подключается на странице карты (templates/campaign_map.html);
   вызывается из static/campmap.js: CMTravel.open / fields. */
(function () {
  'use strict';
  var seq = 0, timer = 0, KEEP = ['mode', 'pace', 'speed', 'hours'];
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function el(fs, n) { return fs.elements.namedItem(n); }
  function args(fs) {
    return {mode: el(fs, 'mode').value, pace: el(fs, 'pace').value, speed: el(fs, 'speed').value, hours: el(fs, 'hours').value,
      difficult: el(fs, 'difficult').checked ? '1' : '0', high: el(fs, 'high').checked ? '1' : '0'};
  }
  function key(fs) { return 'cm-travel:' + fs._tu; }
  function save(fs) {
    var a = args(fs), o = {};
    KEEP.forEach(function (k) { o[k] = a[k]; });
    try { localStorage.setItem(key(fs), JSON.stringify(o)); } catch (e) { /* приватный режим — просто не запомним */ }
  }
  function restore(fs) {
    var o = null;
    try { o = JSON.parse(localStorage.getItem(key(fs)) || 'null'); } catch (e) { o = null; }
    if (!o || typeof o !== 'object') return;
    KEEP.forEach(function (k) {
      var f = el(fs, k); if (!f || o[k] == null || o[k] === '') return;
      if (f.tagName === 'SELECT' && !Array.prototype.some.call(f.options, function (op) { return op.value === String(o[k]); })) return;
      f.value = String(o[k]);
      if (f.tagName === 'SELECT') f.dispatchEvent(new Event('change', {bubbles: true}));   // свой список сайта (selects.js) обновит подпись
    });
  }
  function sync(fs) {          // пешком — темп и местность; транспорт — своя скорость
    var ride = el(fs, 'mode').value === 'vehicle';
    fs.querySelectorAll('[data-tr-walk]').forEach(function (x) { x.hidden = ride; });
    fs.querySelectorAll('[data-tr-ride]').forEach(function (x) { x.hidden = !ride; });
  }
  function load(fs) {
    var box = fs.querySelector('[data-cm-travel]'); if (!box || !fs._tp) return;
    var n = ++seq, a = args(fs), p = fs._tp, q = new URLSearchParams({x: p.x, y: p.y});
    Object.keys(a).forEach(function (k) { q.set(k, a[k]); });
    fetch(fs._tu + '?' + q.toString(), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) {
      if (n !== seq) return;
      if (!j || !j.ok) { box.hidden = true; box._ok = false; return; }
      var calc = !!(j.scale && !j.first);
      box.hidden = false; box._ok = !!(calc && j.minutes && j.clock);
      box.querySelector('[data-tr-ctl]').hidden = !calc;
      box.querySelector('[data-tr-go]').hidden = !box._ok;
      box.querySelector('[data-tr-sum]').innerHTML = '<b>' + esc(j.text) + '</b>' + (calc && !j.clock && j.minutes ? ' <span class="muted small">Время мира не задано, поэтому прибытие не посчитать.</span>' : '') +
        ((j.notes || []).length ? '<ul>' + j.notes.map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('') + '</ul>' : '');
    }).catch(function () { box.hidden = true; box._ok = false; });
  }
  window.CMTravel = {
    open: function (fs, p, urls) {
      if (!urls.travel) return;
      fs._tp = null; fs._tu = urls.travel;          // пока _tp пуст, восстановление полей не запускает пересчёт
      restore(fs); sync(fs);
      fs._tp = p;
      var box = fs.querySelector('[data-cm-travel]'); if (box) { box.hidden = true; box._ok = false; }
      load(fs);
    },
    fields: function (fs) {
      var box = fs.querySelector('[data-cm-travel]');
      if (!box || !box._ok || !el(fs, 'travel').checked) return {};
      var a = args(fs); a.travel = '1'; return a;
    }
  };
  function form(e) { var fs = e.target.closest && e.target.closest('[data-cm-step-form]'); return fs && fs._tp ? fs : null; }
  document.addEventListener('change', function (e) {
    var fs = form(e); if (!fs || ['mode', 'pace', 'speed', 'hours', 'difficult', 'high'].indexOf(e.target.name) < 0) return;
    clearTimeout(timer);
    if (e.target.name === 'mode') {
      sync(fs);
      var sp = el(fs, 'speed'); if (e.target.value === 'vehicle' && !sp.value) sp.focus();
    }
    save(fs); load(fs);
  });
  document.addEventListener('input', function (e) {          // скорость и часы пересчитываются, пока их вписывают
    var fs = form(e); if (!fs || ['speed', 'hours'].indexOf(e.target.name) < 0) return;
    clearTimeout(timer);
    timer = setTimeout(function () { save(fs); load(fs); }, 350);
  });
})();
