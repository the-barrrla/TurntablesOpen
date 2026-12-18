/* Итоги боя: по нажатию на раунд (столбик графика или плитку) открывается разбор этого раунда по ходам. Только просмотр. */
(function () {
  'use strict';
  var panels = document.querySelectorAll('.cr-panel'), current = null;
  function pick(n, scroll) {
    var same = current === n;
    current = same ? null : n;
    panels.forEach(function (p) { p.hidden = String(p.dataset.panel) !== String(current); });
    document.querySelectorAll('[data-round]').forEach(function (el) { el.classList.toggle('on', String(el.dataset.round) === String(current)); });
    if (current && scroll) {
      var p = document.getElementById('cr-round-' + current);
      if (p) p.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start'});
    }
    try { history.replaceState(null, '', current ? '#round-' + current : location.pathname + location.search); } catch (e) { /* ничего */ }
  }
  document.addEventListener('click', function (e) { var t = e.target.closest('[data-round]'); if (t) pick(t.dataset.round, true); });
  document.addEventListener('keydown', function (e) {
    var t = e.target.closest && e.target.closest('.cr-col[data-round]');
    if (t && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); pick(t.dataset.round, true); }
  });
  var m = /^#round-(\d+)$/.exec(location.hash);
  if (m && document.getElementById('cr-round-' + m[1])) pick(m[1], false);
})();
