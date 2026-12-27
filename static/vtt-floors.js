/* Поле, фаза 12: переходы между полями.
   У Мастера: когда выделенные фишки стоят в зоне «Переход», у которой выбрано поле, над полем появляется кнопка
   «Перевести на поле „…“». После перевода — ссылка «Открыть „…“». Сервер: turntables/vtt_floors.py (/map/<id>/travel).
   Подключается из static/vtt.js: VTTFloors(api). */
(function () {
  'use strict';
  window.VTTFloors = function (api) {
    var S = api.S, root = api.root, U = api.urls, G = window.VTTGeom, esc = api.esc;
    if (api.mode !== 'gm' || root.dataset.as === 'tv' || !G) return;
    var bar = document.createElement('div'); bar.className = 'vtt-ui vtt-floorbar'; bar.hidden = true; api.stage.appendChild(bar);
    var link = null, linkTimer = 0;
    function portals() {              // переход может вести на несколько полей: у каждой лестницы свои клетки (план подземелья)
      var z = ((S.terrain || {}).zones || {}).portal; if (!z || !z.cells || !z.cells.length) return [];
      return z.ways && z.ways.length ? z.ways : z.to ? [z] : [];
    }
    function standing(z) {
      var set = {}; z.cells.forEach(function (c) { set[c[0] + ',' + c[1]] = 1; });
      var g = S.field.grid;
      return api.selected().filter(function (id) { var t = S.tokens[id], c = G.cellOf(g, t.x, t.y); return set[c[0] + ',' + c[1]]; });
    }
    // На одно поле может вести несколько лестниц (замок: десять со двора на стены). Кнопка — одна на поле, а переводятся
    // выделенные фишки со всех лестниц, ведущих туда: → [{to, title, stairs: [[номера фишек одной лестницы], …]}]
    function groups() {
      var by = {}, out = [];
      portals().forEach(function (z) {
        var ids = standing(z), k = String(z.to); if (!ids.length) return;
        if (!by[k]) { by[k] = {to: z.to, title: z.title || '', stairs: []}; out.push(by[k]); }
        by[k].stairs.push(ids);
      });
      return out;
    }
    var busy = false;
    function draw() {
      var h = groups().map(function (g) {
        var n = g.stairs.reduce(function (s, ids) { return s + ids.length; }, 0);
        return '<button type="button" class="btn btn-small" data-floor-go="' + g.to + '"' + (busy ? ' disabled' : '') + '>⇅ Перевести на поле «' + esc(g.title) + '»' + (n > 1 ? ' (' + n + ')' : '') + '</button>';
      }).join('');
      if (link) h += '<a class="btn btn-small btn-ghost" href="' + esc(link.url) + '">Открыть «' + esc(link.to) + '»</a>';
      bar.innerHTML = h; bar.hidden = !h;
    }
    bar.addEventListener('click', function (e) {
      var b = e.target.closest('[data-floor-go]'); if (!b || busy) return;
      var g = groups().filter(function (q) { return String(q.to) === b.dataset.floorGo; })[0];
      if (!g) { api.toast('error', 'Выделенные фишки уже не стоят на переходе.'); draw(); return; }
      // сервер за один запрос переводит фишки одной лестницы (у каждой своё место прибытия) — идём по лестницам по очереди
      var count = 0, last = null;
      function done() {
        busy = false;
        if (last) {
          api.toast('ok', (count > 1 ? 'Фишки переведены' : 'Фишка переведена') + ' на поле «' + last.to + '».');
          link = {url: last.url, to: last.to}; clearTimeout(linkTimer); linkTimer = setTimeout(function () { link = null; draw(); }, 20000);
        }
        draw();
      }
      function step(i) {
        if (i >= g.stairs.length) { done(); return; }
        api.post(U.travel, {ids: JSON.stringify(g.stairs[i]), to: g.to}).then(function (j) {
          if (!j || !j.ok) { done(); return; }                           // отказ сервер объяснил сам (api.post показывает его)
          count += j.count || g.stairs[i].length; last = j; step(i + 1);
        });
      }
      busy = true; draw(); step(0);
    });
    api.on('select', draw); api.on('state', draw);
    draw();
  };
})();
