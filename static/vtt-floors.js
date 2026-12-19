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
    function portal() { var z = ((S.terrain || {}).zones || {}).portal; return z && z.to && z.cells && z.cells.length ? z : null; }
    function standing() {
      var z = portal(); if (!z) return [];
      var set = {}; z.cells.forEach(function (c) { set[c[0] + ',' + c[1]] = 1; });
      var g = S.field.grid;
      return api.selected().filter(function (id) { var t = S.tokens[id], c = G.cellOf(g, t.x, t.y); return set[c[0] + ',' + c[1]]; });
    }
    function draw() {
      var ids = standing(), z = portal();
      var h = ids.length ? '<button type="button" class="btn btn-small" data-floor-go>⇅ Перевести на поле «' + esc(z.title || '') + '»' + (ids.length > 1 ? ' (' + ids.length + ')' : '') + '</button>' : '';
      if (link) h += '<a class="btn btn-small btn-ghost" href="' + esc(link.url) + '">Открыть «' + esc(link.to) + '»</a>';
      bar.innerHTML = h; bar.hidden = !h;
    }
    bar.addEventListener('click', function (e) {
      if (!e.target.closest('[data-floor-go]')) return;
      var ids = standing(); if (!ids.length) return;
      api.post(U.travel, {ids: JSON.stringify(ids)}).then(function (j) {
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
