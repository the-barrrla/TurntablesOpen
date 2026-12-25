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
    function draw() {
      var h = portals().map(function (z) {
        var n = standing(z).length;
        return n ? '<button type="button" class="btn btn-small" data-floor-go="' + z.to + '">⇅ Перевести на поле «' + esc(z.title || '') + '»' + (n > 1 ? ' (' + n + ')' : '') + '</button>' : '';
      }).join('');
      if (link) h += '<a class="btn btn-small btn-ghost" href="' + esc(link.url) + '">Открыть «' + esc(link.to) + '»</a>';
      bar.innerHTML = h; bar.hidden = !h;
    }
    bar.addEventListener('click', function (e) {
      var b = e.target.closest('[data-floor-go]'); if (!b) return;
      var z = portals().filter(function (q) { return String(q.to) === b.dataset.floorGo; })[0], ids = z ? standing(z) : []; if (!ids.length) return;
      api.post(U.travel, {ids: JSON.stringify(ids), to: z.to}).then(function (j) {
        if (!j || !j.ok) return;
        api.toast('ok', (j.count > 1 ? 'Фишки переведены' : 'Фишка переведена') + ' на поле «' + j.to + '».');
        link = {url: j.url, to: j.to}; clearTimeout(linkTimer); linkTimer = setTimeout(function () { link = null; draw(); }, 20000);
        draw();
      });
    });
    api.on('select', draw); api.on('state', draw);
    draw();
  };
})();
