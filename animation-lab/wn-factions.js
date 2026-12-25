/* Лаборатория, «Что нового»: фракции на телевизоре (25.12.2026). Плашки — static/faction-note.js в виде для телевизора, «Новое звание» — static/faction-tv.js,
   план — общие «Часы беды». Гербы (wn-crest-*.svg) нарисованы самим сайтом: turntables/crests.py. Показанное сайт помнит в браузере — свои записи здесь стираем. */
(function () {
  'use strict';
  var host = document.querySelector('#wn-factions'); if (!host || !window.WnStage) return;
  var C = function (n) { return 'wn-crest-' + n + '.svg'; }, n = 0, wait = 0, actx = null;
  var NEWS = [['Орден Ключа', 1], ['Братство Тихого Черепа', 2], ['Дом Оленя', 3], ['Круг Ока', 4], ['Вольные шкиперы', 5]];
  var NOTES = {
    known: [{f: 1, kind: 'known', name: 'Орден Ключа', crest: C(1), who: '', t: 0, word: 'Нейтрально'}],
    many: NEWS.map(function (x) { return {f: x[1], kind: 'known', name: x[0], crest: C(x[1]), who: '', t: 0, word: 'Нейтрально'}; }),
    up: [{f: 1, kind: 'change', dir: 1, was: 0, t: 2, word: 'Дружба', name: 'Орден Ключа', crest: C(1), who: ''}],
    down: [{f: 2, kind: 'change', dir: -1, was: -1, t: -3, word: 'Вражда', name: 'Братство Тихого Черепа', crest: C(2), who: ''}],
    unmask: [{f: 4, kind: 'unmask', name: 'Круг Ока', old: 'Гильдия переписчиков', crest: C(4), who: ''}],
    plan: [{f: 2, kind: 'plan', name: 'Братство Тихого Черепа', crest: C(2), who: '', say: 'Поднять короля под горой', size: 6, was: 3, now: 4}]
  };
  var STAGES = {
    rank: {kind: 'rank', data: {who: 'Торин', rank: 'Хранитель врат', name: 'Орден Ключа', crest: C(1), colors: ['#2f5fa8', '#c9ccd2']}},
    dark: {kind: 'rank', data: {who: 'Элара', rank: 'Голос совета', name: 'Дом Оленя', crest: C(3), colors: ['#3f7a4a', '#dcab3c']}},
    done: {kind: 'doom', data: {title: 'Поднять короля под горой', what: 'Мёртвые вышли из ворот Подгорья', size: 6, filled: 6, was: 5}}
  };
  var ready = null;                                     // вид для телевизора плашка выбирает при загрузке, по window.TV
  function load() {
    return ready || (ready = new Promise(function (ok, no) {
      var s = document.createElement('script'), had = window.TV; s.src = '../static/faction-note.js'; window.TV = had || {};
      function back() { if (!had) delete window.TV; } s.onload = function () { back(); ok(); }; s.onerror = function () { back(); ready = null; no(); }; document.head.appendChild(s);
    }));
  }
  function forget() { try { localStorage.setItem('fac-seen', JSON.stringify((JSON.parse(localStorage.getItem('fac-seen')) || []).filter(function (k) { return String(k).indexOf('lab-') !== 0; }))); } catch (e) { /* хранилища нет */ } }
  function note(rows) {
    clearInterval(wait); n++;
    var up = document.querySelector('.fcp'), d = {hold: false, rows: rows.map(function (r, i) { return Object.assign({key: 'lab-' + n + '-' + i}, r); })}, tries = 0;
    if (up) up.click();
    var AC = window.AudioContext || window.webkitAudioContext;
    if (AC && window.FX) { if (!actx) actx = new AC(); if (actx.resume) actx.resume(); FX.onSound = function (key, tier) { if (FX.TUNES && FX.TUNES[key]) FX.TUNES[key](actx, tier); }; }
    function go() { if (FactionNote.update(d) || ++tries > 30) { clearInterval(wait); forget(); return true; } }          // прежняя плашка ещё уходит — подождать
    if (!go()) wait = setInterval(go, 120);
  }
  host.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    if (b.dataset.fac) load().then(function () { note(NOTES[b.dataset.fac]); }, function () { });
    else if (b.dataset.facStage) WnStage.play(JSON.parse(JSON.stringify(STAGES[b.dataset.facStage])), b);
  });
})();
