/* Путешествие по карте мира: в окне «Отряд сюда» — расчёт перехода от места, где отряд сейчас:
   мили, темп, часов в день, труднопроходимая местность, высокогорье → дни пути, прибытие по календарю и подсказки правил.
   Отметка «Перевести время мира» отправляет расчёт вместе с шагом пути. Сервер: turntables/travel.py (/map/<id>/travel).
   Подключается на странице карты (templates/campaign_map.html); вызывается из static/campmap.js: CMTravel.open / fields. */
(function () {
  'use strict';
  var seq = 0;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function args(fs) { return {pace: fs.pace.value, hours: fs.hours.value, difficult: fs.difficult.checked ? '1' : '0', high: fs.high.checked ? '1' : '0'}; }
  function load(fs) {
    var box = fs.querySelector('[data-cm-travel]'); if (!box || !fs._tp) return;
    var n = ++seq, a = args(fs), p = fs._tp;
    var url = fs._tu + '?x=' + p.x + '&y=' + p.y + '&pace=' + a.pace + '&hours=' + encodeURIComponent(a.hours) + '&difficult=' + a.difficult + '&high=' + a.high;
    fetch(url, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (j) {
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
    open: function (fs, p, urls) { if (!urls.travel) return; fs._tp = p; fs._tu = urls.travel; var box = fs.querySelector('[data-cm-travel]'); if (box) { box.hidden = true; box._ok = false; } load(fs); },
    fields: function (fs) {
      var box = fs.querySelector('[data-cm-travel]');
      if (!box || !box._ok || !fs.travel.checked) return {};
      var a = args(fs); a.travel = '1'; return a;
    }
  };
  document.addEventListener('change', function (e) {
    var fs = e.target.closest && e.target.closest('[data-cm-step-form]');
    if (fs && fs._tp && ['pace', 'hours', 'difficult', 'high'].indexOf(e.target.name) >= 0) load(fs);
  });
})();
