/* Монстры и опыт в бою (turntables/monsters_plus.py): подсказка сложности в окне «Начать бой», «Сравнить Скрытность»,
   счётчики «ЛД/ЛС», легендарные действия и действия логова в таблице боя у Мастера. */
(function () {
  'use strict';
  function csrf() { var i = document.querySelector('input[name=csrf_token]'); return (window.LIVE && window.LIVE.csrf) || (i && i.value) || ''; }
  function cidUrl(path) { var m = location.pathname.match(/\/campaign\/(\d+)/); return m ? '/campaign/' + m[1] + path : null; }
  function post(url, data) {
    var fd = new FormData(); fd.set('csrf_token', csrf());
    Object.keys(data).forEach(function (k) { fd.set(k, data[k]); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}});
  }
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-legend], [data-legend-use], [data-lair], [data-compare-stealth], [data-mount]'); if (!b) return;
    if (b.dataset.mount) {                                   // скакун: сесть, слезть, «сдвинули / сбили»
      e.preventDefault();
      var pick = b.parentNode.querySelector('.mount-pick');
      post(cidUrl('/combat/mount'), {cb: b.dataset.cb, action: b.dataset.mount, mount: pick ? pick.value : ''}).then(function () { location.reload(); });
      return;
    }
    if (b.hasAttribute('data-compare-stealth')) {          // Скрытность врагов против пассивного Восприятия героев
      var dlg = b.closest('dialog, form'), v = +dlg.querySelector('.enemy-stealth').value;
      if (!v) return;
      dlg.querySelectorAll('input[name=surprised][data-pp]').forEach(function (i) { if (!i.disabled) i.checked = +i.dataset.pp < v; });
      return;
    }
    e.preventDefault();
    if (b.dataset.legend) {
      post(cidUrl('/combat/legend'), {cb: b.dataset.cb, what: b.dataset.legend, d: b.dataset.d}).then(function () { if (window.livePoll) window.livePoll(true); location.reload(); });
    } else if (b.dataset.legendUse !== undefined) {
      fetch(cidUrl('/combat/legend'), {method: 'POST', body: (function () { var fd = new FormData(); fd.set('csrf_token', csrf()); fd.set('cb', b.dataset.cb); fd.set('use', b.dataset.legendUse); return fd; })(),
        credentials: 'same-origin'}).then(function (r) { location.href = r.url; });
    } else if (b.dataset.lair !== undefined) {
      fetch(cidUrl('/combat/lair'), {method: 'POST', body: (function () { var fd = new FormData(); fd.set('csrf_token', csrf()); fd.set('cb', b.dataset.cb); fd.set('idx', b.dataset.lair); return fd; })(),
        credentials: 'same-origin'}).then(function (r) { location.href = r.url; });
    }
  });
  // сложность встречи: враги из очереди окна «Начать бой» и отмеченные герои
  var timer = 0;
  function difficulty() {
    var p = document.querySelector('.setup-difficulty'); if (!p) return;
    var dlg = p.closest('form'), enemies = dlg.querySelector('input[name=enemies]').value || '[]';
    var pcs = Array.prototype.map.call(dlg.querySelectorAll('input[name=pc]:checked'), function (i) { return i.value; }).join(',');
    fetch(p.dataset.url + '?enemies=' + encodeURIComponent(enemies) + '&pc=' + pcs, {credentials: 'same-origin'})
      .then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        if (!j || !j.text) { p.hidden = true; return; }
        // плашка сложности: цвет по ступени (не только цвет — первое слово крупно)
        var lvl = /^Смерт/.test(j.text) ? 'deadly' : /^Сложн/.test(j.text) ? 'hard' : /^Средн/.test(j.text) ? 'medium' : 'easy';
        p.className = 'setup-difficulty small diff-' + lvl;
        p.innerHTML = '<b>' + j.text.replace(/[&<>]/g, '') + '</b>' + (j.thresholds ? '<br><span class="muted">' + j.thresholds.replace(/[&<>]/g, '') + '</span>' : '');
        p.hidden = false;
      }).catch(function () {});
  }
  function later() { clearTimeout(timer); timer = setTimeout(difficulty, 300); }
  document.addEventListener('change', function (e) { if (e.target.closest && e.target.closest('#combat-setup')) later(); });
  document.addEventListener('DOMContentLoaded', function () {
    var list = document.querySelector('#combat-setup .setup-enemies');
    if (list && window.MutationObserver) new MutationObserver(later).observe(list, {childList: true});
  });
})();
