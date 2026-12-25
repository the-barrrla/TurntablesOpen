/* Лаборатория, «Что нового»: договор на телевизоре (25.12.2026). Настоящие сцены и лист сайта — static/contract-paper.js и contracts-tv.js —
   на заготовках сайта: тексты лежат в wn-contract-data.js (собраны из turntables/contracts_data.py). Картинки кнопок — папка contract. */
(function () {
  'use strict';
  var host = document.querySelector('#wn-contract'), D = window.WN_CONTRACTS; if (!host || !D || !window.CtrPaper) return;
  var KINDS = [['seal', 'Печать'], ['broken', 'Нарушен'], ['done', 'Исполнен'], ['fine', 'Мелкий шрифт'], ['void', 'Расторгнут']], kind = 'seal';
  var esc = CtrPaper.esc, mine = [], live = null, bye = null, from = null, actx = null, timers = [], n = 0;
  function scrawl(seed, loops) {                         // росчерк в поле 1000 × 300: петли и черта под ними
    var a = [], b = [], i, k;
    for (i = 0; i <= 90; i++) { k = i / 90; a.push(Math.round(110 + k * 640 + Math.sin(k * loops * 6.28 + seed) * 46), Math.round(140 + Math.cos(k * loops * 6.28 + seed * 2) * (84 - k * 44)), Math.round(70 + 34 * Math.sin(k * 21 + seed))); }
    for (i = 0; i <= 34; i++) { k = i / 34; b.push(Math.round(180 + k * 690), Math.round(262 - Math.sin(k * 3.1) * 34 - k * 26), Math.round(110 - k * 74)); }
    return [a, b];
  }
  var WHO = [['Торин', scrawl(1.1, 7)], ['Элара', scrawl(2.7, 5)], ['Мирра', scrawl(4.2, 9)]];
  function sheet(look, status, signed) {
    var p = D.filter(function (x) { return x.look === look; })[0], id = 0, row = function (t) { return {id: 'r' + (++id), t: t, st: ''}; };
    return {id: 7 + D.indexOf(p), v: ++n, rev: 1, status: status, look: look, title: p.title, party: p.party, intro: p.intro, gives: p.gives.map(row), takes: p.takes.map(row), breach: p.breach, term: p.term, chg: [], cut: [],
      fine: status === 'broken' || status === 'fine' ? [Object.assign(row(p.fine), {fired: true})] : [], day: '', role: 'party',
      signers: WHO.map(function (w, i) { var on = i < signed; return {id: i + 1, name: w[0], state: on ? 'signed' : 'wait', ink: !on ? [] : !i && mine.length ? mine : w[1], me: false}; })};
  }
  function stop() {
    timers.splice(0).forEach(clearTimeout); if (live) { live.stop(300); live = null; } if (window.ContractTV) ContractTV.update(null);
    if (bye) { bye.remove(); bye = null; } document.documentElement.style.overflow = ''; if (from) { from.focus({preventScroll: true}); from = null; }
  }
  function begin(btn) {
    stop(); from = btn; var AC = window.AudioContext || window.webkitAudioContext;
    if (AC && window.FX) { if (!actx) actx = new AC(); if (actx.resume) actx.resume(); FX.onSound = function (key, tier) { if (FX.TUNES && FX.TUNES[key]) FX.TUNES[key](actx, tier); }; }
    document.documentElement.style.overflow = 'hidden';
    bye = document.createElement('button'); bye.type = 'button'; bye.className = 'btn wn-dt-x'; bye.textContent = 'Закрыть'; bye.onclick = stop; document.body.appendChild(bye); bye.focus({preventScroll: true});
  }
  function play(look, btn) {
    begin(btn);
    live = CtrPaper.scene(document.body, sheet(look, kind === 'seal' ? 'signed' : kind, 3), kind, {tv: true, done: function () { if (live) stop(); }});
  }
  function table(look, btn) {                           // лист на столе: подписи появляются по одной, потом падает печать
    begin(btn);
    [[0, 0], [2600, 1], [5200, 2], [7800, 3]].forEach(function (s) {
      timers.push(setTimeout(function () {
        var d = sheet(look, 'open', s[1]), url = URL.createObjectURL(new Blob([JSON.stringify(d)], {type: 'application/json'}));
        ContractTV.update({key: 'lab', kind: 'table', v: d.v, age: 0, url: url}); setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
      }, s[0]));
    });
    timers.push(setTimeout(function () { ContractTV.update(null); live = CtrPaper.scene(document.body, sheet(look, 'signed', 3), 'seal', {tv: true, done: function () { if (live) stop(); }}); }, 10600));
  }
  var GROUPS = []; D.forEach(function (p) { var g = GROUPS.filter(function (x) { return x[0] === p.group; })[0]; if (!g) GROUPS.push(g = [p.group, []]); g[1].push(p); });
  host.innerHTML = '<div class="pp-bar"><button class="btn" type="button" data-ct-table="guild">▶ Договор на столе: подписи и печать</button></div>' +
    '<div class="pp-bar wn-ct-bar"><span id="wn-ct-k">Что показать</span><div class="seg" role="group" aria-labelledby="wn-ct-k">' + KINDS.map(function (k) { return '<button type="button" data-ct-kind="' + k[0] + '" aria-pressed="' + (k[0] === kind) + '">' + k[1] + '</button>'; }).join('') + '</div></div>' +
    GROUPS.map(function (g) { return '<h4 class="wn-hit-h">' + esc(g[0]) + '</h4><div class="wn-st">' + g[1].map(function (p) {
      return '<button class="wn-st-b" type="button" data-ct="' + p.look + '"><img src="contract/' + p.look + '.webp" width="320" height="180" alt="" loading="lazy"><span>' + esc(p.name) + '</span></button>'; }).join('') + '</div>'; }).join('') +
    '<h4 class="wn-hit-h">Экран игрока: подпись пальцем</h4><p class="wn-lead muted">Распишитесь: ваша подпись встанет первой на всех листах выше.</p>' +
    '<div class="wn-ct-pad"></div><div class="pp-bar"><button class="btn btn-ghost" type="button" data-ct-clear>Стереть</button></div>';
  var pad = CtrPaper.pad(host.querySelector('.wn-ct-pad'), {look: 'guild', ink: [], change: function (ink) { mine = ink; }});
  host.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return; var d = b.dataset;
    if (d.ctKind) { kind = d.ctKind; host.querySelectorAll('[data-ct-kind]').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); }
    else if (d.ct) { pad.look(d.ct); play(d.ct, b); }
    else if (d.ctTable) table(d.ctTable, b);
    else if ('ctClear' in d) pad.clear();
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && bye) stop(); });
})();
