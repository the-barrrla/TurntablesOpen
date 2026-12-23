/* «Отряд → Герой»: инвентарь героя (templates/_hero_inventory.html) — те же предметы, что на листе, остаток один.
   Кнопки блока и окно «+ Предмет» отправляются без перезагрузки страницы: сервер отвечает JSON (item_back в app.py),
   число на кнопке меняется сразу, а блок потом перерисовывает живое обновление (static/live.js, #live-root).
   Подтверждение «Убрать …?» (data-sure) показывает base.html до этого обработчика. */
(function () {
  'use strict';

  function ours(f) { return f.closest && (f.closest('#hero-inv') || f.closest('#item-dialog')); }

  // мгновенный отклик: остаток или заряды меняются сразу, сервер подтверждает перерисовкой блока
  function optimistic(b) {
    if (b && b.matches('.day-chip')) { b.classList.toggle('is-used'); return; }
    var step = b && b.closest('.hi-step'), n = step && step.querySelector('.hi-n');
    if (!n) return;
    var d = b.name === 'd' ? +b.value : +(b.form.elements.delta.value || 0);
    var max = n.dataset.max ? +n.dataset.max : Infinity, v = Math.max(0, Math.min(max, (+n.textContent || 0) + d));
    n.textContent = v;
    n.classList.remove('hi-bump'); void n.offsetWidth; n.classList.add('hi-bump');
    var li = step.closest('.hi-item'), pips = li && li.querySelectorAll('.hi-pips i');
    if (b.name === 'd' && pips) pips.forEach(function (p, i) { p.classList.toggle('on', i < v); });
  }

  function refresh() { if (window.liveRefreshNow) window.liveRefreshNow(); else location.reload(); }

  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (e.defaultPrevented || !ours(f)) return;
    e.preventDefault();
    var b = e.submitter, li = f.closest('.hi-item') || (b && b.closest('.hi-item'));
    if (li && li.classList.contains('is-busy')) return;          // ещё отправляется: второй щелчок не уйдёт вторым запросом
    var fd = new FormData(f);
    if (b && b.name) fd.set(b.name, b.value);
    // адрес — из атрибута: у формы есть кнопки name="action", и свойство f.action — это они, а не адрес
    var url = b && b.hasAttribute('formaction') ? b.formAction : f.getAttribute('action');
    var menu = (b || f).closest('details.menu[open]');
    if (menu) menu.open = false;
    var dlg = f.closest('dialog'), save = dlg && f.querySelector('button[value=save]');
    if (li) li.classList.add('is-busy');
    if (save) save.disabled = true;
    optimistic(b);
    fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) {
        if (r.status === 403) throw 'forbidden';
        if (!r.ok) throw r.status;
        return r.json();
      })
      .then(function (j) {
        if (j.error) { if (window.Toast) Toast.error(j.error); }
        else {
          if (j.message && window.Toast) Toast.ok(j.message);
          document.dispatchEvent(new CustomEvent('item:saved', {detail: j}));   // разложенный набор подсвечивает static/packs.js
          if (dlg && dlg.open) dlg.close();
        }
      })
      .catch(function (err) {
        if (!window.Toast) return;
        Toast.error(err === 'forbidden' ? 'Сейчас менять нельзя.'
          : err === 400 ? 'Инвентарь изменился — проверьте и повторите.'
          : 'Не удалось сохранить — проверьте связь и повторите.');
      })
      .then(function () {
        if (save) save.disabled = false;
        refresh();
      });
  });
})();
