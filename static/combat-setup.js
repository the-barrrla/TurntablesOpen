/* Монстры и опыт в бою (turntables/monsters_plus.py): шкала сложности в окнах «Начать бой», «Сравнить Скрытность»,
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
  /* Шкала сложности: пять ступеней с порогами этого отряда, отметка — где стоит этот бой. Данные — VP.scale (turntables/vtt_prep.py);
     рисует окно «Начать бой» на «Отряде» и на поле (static/vtt-tools.js) */
  var RANKS = ['trivial', 'easy', 'medium', 'hard', 'deadly'];
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  window.fightScale = function (box, s) {
    if (!box) return;
    if (!s) { box.hidden = true; box.innerHTML = ''; return; }
    var known = s.total !== '0', h = '<p class="dfc-head"><span class="dfc-cap">Сложность боя</span>';
    box.className = 'setup-difficulty' + (s.word ? ' diff-' + RANKS[s.rank] : '');
    if (s.word) {
      h += '<b class="dfc-word">' + esc(s.word) + '</b><span class="dfc-mean">' + esc(s.mean) + '</span></p><ol class="dfc-scale">' + s.steps.map(function (st, i) {
        var on = i === s.rank;
        return '<li class="' + (on ? 'on' : i < s.rank ? 'past' : '') + '"' + (on ? ' aria-current="true"' : '') + '><i' + (on ? ' style="--at: ' + s.at + '"' : '') + '></i>' +
          '<b>' + esc(st.word) + '</b>' + (i ? '<small>от ' + esc(st.from) + '</small>' : '') + '</li>';
      }).join('') + '</ol>';
    } else h += '<span class="dfc-mean">' + (known ? 'Отметьте героев, и сайт сравнит с ними врагов.' : 'Посчитать нечего: опасность врагов неизвестна.') + '</span></p>';
    if (known) h += '<p class="dfc-calc"><span>Опыт врагов: ' + (s.mult === '1' ? '<b>' + esc(s.total) + '</b>' : esc(s.total) +
      ' <span data-tip="Множитель|За число врагов: чем их больше, тем опаснее бой. Опыт за победу считается без него.">× ' + esc(s.mult) + '</span> = <b>' + esc(s.adjusted) + '</b>') + '</span>' +
      (s.levels.length ? '<span>Уровни отряда: <b>' + s.levels.join(', ') + '</b></span>' : '') + '</p>';
    if (s.unknown.length) h += '<p class="dfc-miss">Не посчитаны, опасность неизвестна: <b>' + s.unknown.map(esc).join(', ') + '</b></p>';
    box.innerHTML = h; box.hidden = false;
  };
  // враги из очереди окна «Начать бой» и отмеченные герои
  var timer = 0, asked = 0;
  function difficulty() {
    var p = document.querySelector('#combat-setup .setup-difficulty'); if (!p) return;
    var dlg = p.closest('form'), enemies = dlg.querySelector('input[name=enemies]').value || '[]';
    var pcs = Array.prototype.map.call(dlg.querySelectorAll('input[name=pc]:checked'), function (i) { return i.value; }).join(',');
    var npcs = Array.prototype.map.call(dlg.querySelectorAll('input[name=npc]:checked'), function (i) { return i.value; }).join(',');      // напарник считается за персонажа
    var n = ++asked;                                       // ответы приходят не по порядку — нужен только последний
    fetch(p.dataset.url + '?enemies=' + encodeURIComponent(enemies) + '&pc=' + pcs + '&npc=' + npcs, {credentials: 'same-origin'})
      .then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { if (n === asked) window.fightScale(p, j && j.scale); }).catch(function () {});
  }
  function later() { clearTimeout(timer); timer = setTimeout(difficulty, 300); }
  document.addEventListener('change', function (e) { if (e.target.closest && e.target.closest('#combat-setup')) later(); });
  document.addEventListener('click', function (e) { if (e.target.closest && e.target.closest('#combat-setup [data-pick-all], [data-dialog="combat-setup"]')) later(); });
  document.addEventListener('setup-enemies', later);       // очередь врагов изменилась (static/live.js), в том числе пришла по ссылке из бестиария
})();
