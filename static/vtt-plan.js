/* Поле, построенное по плану (static/plan, turntables/plan_map.py): этажи ссылками под названием и бросок бродячих чудовищ.
   Грузится только у Мастера и только на таком поле. Подключается из static/vtt.js: VTTPlan(api). */
(function () {
  'use strict';
  var box = document.querySelector('[data-vtt-plan]'), root = document.querySelector('[data-vtt]');
  if (!box || !root) return;
  var plan = JSON.parse(box.textContent), esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); };
  window.VTTPlan = function (api) {
    if (plan.floors.length > 1 || plan.home) {
      var bar = document.createElement('nav'); bar.className = 'vtt-ui vtt-planbar'; bar.setAttribute('aria-label', 'Этажи');
      bar.innerHTML = (plan.home ? '<a href="' + esc(plan.home.url) + '">← ' + esc(plan.home.title) + '</a>' : '') + plan.floors.map(function (f) { return f.n === plan.n ? '<b aria-current="page">' + esc(f.name) + '</b>' : '<a href="' + esc(f.url) + '">' + esc(f.name) + '</a>'; }).join('');
      api.stage.appendChild(bar);
    }
    function roam(force) {
      return api.post(plan.roam, force ? {force: 1} : {}).then(function (j) {
        if (!j || !j.ok) return;
        if (j.came) { api.toast('ok', (j.roll ? 'На к20 выпало ' + j.roll + '. ' : '') + 'По ходу идут: ' + j.came + '.'); if (j.at) api.flyTo(j.at[0], j.at[1], null, true); }
        else tell(j.roll);
      });
    }
    var dlg = null;
    function tell(roll) {               // тихо: число видно, рядом кнопка поставить всё равно
      if (!dlg) {
        dlg = document.createElement('dialog'); dlg.className = 'modal vtt-dlg'; dlg.setAttribute('aria-label', 'Бродячие чудовища'); root.appendChild(dlg);
        dlg.addEventListener('click', function (e) { var b = e.target.closest('[data-r]'); if (!b) return; dlg.close(); if (b.dataset.r === 'again') roam(); if (b.dataset.r === 'force') roam(1); });
      }
      dlg.innerHTML = '<h2>Бродячие чудовища</h2><p class="vtt-roam"><b>' + roll + '</b> на к20. В ходах тихо, кто-то приходит при ' + plan.dc + ' и выше.</p><div class="row cm-dlg-foot"><button type="button" class="btn btn-ghost" data-r="force">Пусть придут</button><button type="button" class="btn btn-ghost" data-r="again">Ещё бросок</button><button type="button" class="btn" data-r="no">Хорошо</button></div>';
      dlg.showModal();
    }
    root.addEventListener('click', function (e) { if (e.target.closest('[data-plan-roam]')) { var m = e.target.closest('details'); if (m) m.open = false; roam(); } });
  };
})();
